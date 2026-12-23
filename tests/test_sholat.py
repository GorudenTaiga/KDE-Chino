"""Jadwal sholat: pengambilan bulanan, lokasi, dan tampilan di panel. Tanpa internet sungguhan."""
import calendar
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
WIDGET = ROOT / "home/.local/share/plasma/plasmoids/local.chino.sholat"
SCRIPT = WIDGET / "contents/code/chino_sholat.py"
RUNNER = Path("/usr/lib/qt6/bin/qmltestrunner")
CITIES = [{"id": "1301", "lokasi": "KOTA JAKARTA"}, {"id": "1219", "lokasi": "KOTA BANDUNG"}, {"id": "1204", "lokasi": "KAB. BANDUNG"},
          {"id": "1505", "lokasi": "KAB. SLEMAN"}, {"id": "2622", "lokasi": "KOTA MAKASSAR"}, {"id": "0119", "lokasi": "KAB. SIMEULUE"}]
TIMES = {"imsak": "04:04", "subuh": "04:14", "terbit": "05:34", "dhuha": "06:02", "dzuhur": "11:55", "ashar": "15:21",
         "maghrib": "18:09", "isya": "19:25"}


def load():
    spec = importlib.util.spec_from_file_location("chino_sholat", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ScheduleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.app = load()
        self.app.DATA, self.app.CITIES = self.tmp / "data/sholat.json", self.tmp / "cache/kota.json"
        self.app.WHERE = self.tmp / "where-am-i"
        self.urls, self.offline, self.times, self.address = [], False, {}, {"city": "Kota Bandung"}
        self.app.fetch = self.fetch

    def fetch(self, url):
        self.urls.append(url)
        if self.offline:
            raise OSError("jaringan mati")
        if url.endswith("/kota/semua"):
            return {"status": True, "data": CITIES}
        if "nominatim" in url:
            return {"address": self.address}
        city, year, month = re.search(r"/jadwal/(\d+)/(\d+)/(\d+)$", url).groups()
        days = [{**TIMES, **self.times, "tanggal": "x", "date": f"{int(year)}-{int(month):02}-{d:02}"}
                for d in range(1, calendar.monthrange(int(year), int(month))[1] + 1)]
        return {"status": True, "data": {"id": city, "jadwal": days}}

    def gps(self, lat=-6.91746, lon=107.61912, accuracy=40, body=None):
        self.app.WHERE.write_text("#!/bin/sh\n" + (body or f"printf 'Client object: /x\\n\\nNew location:\\nLatitude:    {lat}°\\nLongitude:   {lon}°\\nAccuracy:    {accuracy} meters\\n'; sleep 5\n"))
        self.app.WHERE.chmod(0o755)

    def pick(self, city="1301"):
        self.app.pick(city, date(2026, 12, 23))
        self.urls.clear()

    def schedule_urls(self):
        return [u.split("/jadwal/")[1] for u in self.urls if "/jadwal/" in u]

    def test_month_is_fetched_once(self):
        data = self.app.pick("1301", date(2026, 12, 1))
        self.assertEqual(self.schedule_urls(), ["1301/2026/12"])
        self.assertEqual((data["city"], data["error"]), ("KOTA JAKARTA", ""))
        self.assertEqual(data["days"]["2026-12-23"]["ashar"], "15:21")
        self.assertNotIn("dhuha", data["days"]["2026-12-23"])
        for d in range(2, 29):
            self.app.refresh(date(2026, 12, d))
        self.assertEqual(len(self.schedule_urls()), 1)

    def test_next_month_comes_three_days_early_across_the_year(self):
        self.app.pick("1301", date(2026, 12, 1))
        self.urls.clear()
        self.app.refresh(date(2026, 12, 28))
        self.assertEqual(self.urls, [])
        data = self.app.refresh(date(2026, 12, 29))
        self.assertEqual(self.schedule_urls(), ["1301/2027/1"])
        self.assertEqual((min(data["days"]), max(data["days"])), ("2026-12-29", "2027-01-31"))

    def test_past_days_are_deleted_from_the_file(self):
        self.pick()
        self.app.refresh(date(2026, 12, 25))
        saved = json.loads(self.app.DATA.read_text())["days"]
        self.assertEqual((min(saved), len(saved)), ("2026-12-25", 7))
        self.assertLess(self.app.DATA.stat().st_size, 8000)

    def test_after_a_long_sleep_the_right_month_is_fetched(self):
        self.pick()
        data = self.app.refresh(date(2027, 2, 10))
        self.assertEqual(self.schedule_urls(), ["1301/2027/2"])
        self.assertEqual(min(data["days"]), "2027-02-10")

    def test_offline_keeps_the_saved_schedule(self):
        self.pick()
        self.offline = True
        data = self.app.refresh(date(2026, 12, 30))
        self.assertIn("2026-12-30", data["days"])
        self.assertEqual(data["error"], "")  # hari ini masih benar, jadi tidak ada yang perlu dikeluhkan
        data = self.app.refresh(date(2026, 12, 30), force=True)
        self.assertIn("2026-12-30", data["days"])
        self.assertIn("internet", data["error"])
        self.assertEqual(self.app.refresh(date(2027, 1, 5))["days"], {})  # habis: kosong, bukan jam lama
        self.offline = False
        data = self.app.refresh(date(2027, 1, 5))
        self.assertEqual((min(data["days"]), data["error"]), ("2027-01-05", ""))

    def test_wrong_schedules_are_refused(self):
        self.pick()
        for bad in ({"ashar": "25:10"}, {"ashar": ""}, {"ashar": "11:00"}, {"isya": None}, {"subuh": "04:14 WIB"}):
            with self.subTest(bad=bad):
                self.times = bad
                data = self.app.refresh(date(2026, 12, 29), force=True)
                self.assertIn("tidak masuk akal", data["error"])
                self.assertEqual(max(data["days"]), "2026-12-31")
        self.app.fetch = lambda url: {"status": False, "data": {"jadwal": []}}
        self.assertIn("tidak masuk akal", self.app.refresh(date(2026, 12, 29), force=True)["error"])
        for broken in (None, [], {"data": None}, {"data": {"jadwal": [1]}}):
            self.app.fetch = lambda url: broken
            self.assertTrue(self.app.refresh(date(2026, 12, 29), force=True)["error"])

    def test_broken_file_starts_over(self):
        self.app.DATA.parent.mkdir(parents=True)
        for text in ("rusak", "[]", '{"city": 5, "days": []}'):
            self.app.DATA.write_text(text)
            data = self.app.refresh(date(2026, 12, 23))
            self.assertEqual(data["days"], {})
            self.assertEqual(data["city"], "")

    def test_location_from_the_device(self):
        self.gps()
        data = self.app.use_location(date(2026, 12, 23))
        self.assertEqual((data["city"], data["source"], data["approx"]), ("KOTA BANDUNG", "device", False))
        place = next(u for u in self.urls if "nominatim" in u)
        self.assertIn("lat=-6.92&lon=107.62", place)  # dibulatkan
        saved = self.app.DATA.read_text()
        self.assertNotIn("107.6", saved)
        self.assertNotIn("-6.9", saved)

    def test_city_names(self):
        for address, want in (({"city": "Jakarta Pusat"}, "KOTA JAKARTA"), ({"city": "Kota Administrasi Jakarta Selatan"}, "KOTA JAKARTA"),
                              ({"county": "Kabupaten Bandung"}, "KAB. BANDUNG"), ({"county": "Sleman"}, "KAB. SLEMAN"),
                              ({"town": "X", "city": "Makassar"}, "KOTA MAKASSAR"), ({"state": "Aceh"}, None), ({}, None)):
            with self.subTest(address=address):
                found = self.app.match(address, {c["lokasi"]: c["id"] for c in CITIES})
                self.assertEqual(found, want)

    def test_rough_location_is_marked(self):
        self.gps(accuracy=50000)
        self.assertTrue(self.app.use_location(date(2026, 12, 23))["approx"])

    def test_waits_for_a_better_reading(self):
        self.gps(body="for a in '-7.8 110.3 60000' '-6.9 107.6 300'; do set -- $a\nprintf \"New location:\\nLatitude:    $1°\\nLongitude:   $2°\\nAccuracy:    $3 meters\\n\"; sleep 0.2; done; sleep 9\n")
        self.assertEqual(self.app.read_location(), (-6.9, 107.6, 300))

    def test_location_problems_keep_the_last_city(self):
        data = self.app.refresh(date(2026, 12, 23))
        self.assertEqual((data["city"], data["days"]), ("", {}))
        self.assertIn("geoclue", data["error"])
        self.pick()
        self.gps(body="echo 'Geolocation disabled. Quitting..'; exit 1\n")
        data = self.app.use_location(date(2026, 12, 23))
        self.assertEqual((data["city"], data["source"]), ("KOTA JAKARTA", "manual"))
        self.assertIn("Lokasi", data["error"])
        self.assertIn("2026-12-23", data["days"])
        self.gps()
        self.address = {"country": "Laut"}
        self.assertIn("tidak dikenali", self.app.use_location(date(2026, 12, 23))["error"])

    def test_device_location_is_read_again_only_when_fetching(self):
        self.gps()
        self.app.use_location(date(2026, 12, 1))
        self.urls.clear()
        self.address = {"city": "Makassar"}
        self.app.refresh(date(2026, 12, 20))
        self.assertEqual(self.urls, [])
        data = self.app.refresh(date(2026, 12, 29))
        self.assertEqual(data["city"], "KOTA MAKASSAR")
        self.assertEqual(self.schedule_urls(), ["1219/2027/1", "2622/2026/12", "2622/2027/1"])
        self.assertEqual(len(data["days"]), 34)  # jadwal kota lama tidak dicampur

    def test_missing_next_month_is_retried_quietly(self):
        """Layanan belum punya bulan depan: jangan baca lokasi berulang atau menampilkan galat."""
        self.gps()
        self.app.use_location(date(2026, 12, 1))
        self.urls.clear()
        fetch = self.app.fetch
        self.app.fetch = lambda url: {"status": True, "data": None, **({} if fetch(url) else {})} if "/2027/" in url else fetch(url)
        for _ in range(3):
            data = self.app.refresh(date(2026, 12, 29))
            self.assertEqual((data["error"], data["city"], len(data["days"])), ("", "KOTA BANDUNG", 3))
        self.assertEqual(self.urls, [u for u in self.urls if u.endswith("/jadwal/1219/2027/1")])
        self.assertEqual(len(self.urls), 3)
        self.assertEqual(self.app.refresh(date(2026, 12, 29), force=True)["error"], "")
        self.assertTrue(self.app.refresh(date(2027, 1, 1))["error"])  # sekarang memang tidak ada jadwal

    def test_each_failed_month_is_asked_once(self):
        self.gps()
        self.app.use_location(date(2026, 12, 1))
        self.app.fetch = lambda url: self.fetch(url) if "/jadwal/" not in url else self.fetch(url) and {}
        self.urls.clear()
        self.app.refresh(date(2027, 1, 5))
        self.assertEqual(self.schedule_urls(), ["1219/2027/1"])

    def test_new_city_without_internet_does_not_mix_schedules(self):
        self.pick()
        self.offline = True
        data = self.app.pick("1219", date(2026, 12, 23))
        self.assertEqual(data["city"], "KOTA JAKARTA")
        self.assertIn("2026-12-23", data["days"])
        self.assertTrue(data["error"])

    def test_hand_picked_city_is_never_replaced(self):
        self.pick()
        self.gps()
        self.assertEqual(self.app.refresh(date(2026, 12, 29))["city"], "KOTA JAKARTA")
        self.assertFalse([u for u in self.urls if "nominatim" in u])

    def test_search_happens_on_the_laptop(self):
        self.assertEqual([c["name"] for c in self.app.search("bandung")], ["KAB. BANDUNG", "KOTA BANDUNG"])
        self.assertEqual(self.app.search("  "), [])
        self.assertEqual(self.app.search("jakarta"), [{"id": "1301", "name": "KOTA JAKARTA"}])
        self.assertEqual(self.urls, ["https://api.myquran.com/v2/sholat/kota/semua"])  # sekali, tanpa kata pencarian

    def test_command_line(self):
        def run(*args):
            out = io.StringIO()
            with mock.patch.object(self.app.sys, "argv", ["x", *args]), contextlib.redirect_stdout(out):
                self.app.main()
            return json.loads(out.getvalue())
        self.assertEqual(run("cari", "tidak ada"), {"cities": []})
        self.assertEqual(run("cari", "sleman")["cities"][0]["id"], "1505")
        today = date.today().isoformat()
        self.assertIn(today, run("pilih", "1505")["days"])
        self.assertEqual(run("status")["city"], "KAB. SLEMAN")
        self.assertIn(today, run("perbarui")["days"])


CLOCK = """
import QtQuick
import QtTest
import "file://%s/contents/ui/waktu.js" as Waktu
TestCase {
    name: "Waktu"
    function day(o) { return Object.assign({ imsak: "04:04", subuh: "04:14", terbit: "05:34", dzuhur: "11:55", ashar: "15:21", maghrib: "18:09", isya: "19:25" }, o || {}) }
    readonly property var days: ({ "2026-12-23": day(), "2026-12-24": day({ subuh: "04:15" }), "2026-12-31": day(), "2027-01-01": day({ subuh: "04:18" }) })
    function at(y, m, d, h, min, s) { return Waktu.state(days, new Date(y, m - 1, d, h, min, s || 0)) }

    function test_panel_data() { return [
        { tag: "biasa", h: 14, m: 39, kind: "normal", title: "Ashar 15.21", left: "42 mnt lagi" },
        { tag: "tepat satu jam", h: 14, m: 21, kind: "normal", title: "Ashar 15.21", left: "1 jam lagi" },
        { tag: "berjam-jam", h: 5, m: 0, kind: "normal", title: "Dzuhur 11.55", left: "6 jam 55 mnt lagi" },
        { tag: "11 menit", h: 15, m: 10, kind: "normal", title: "Ashar 15.21", left: "11 mnt lagi" },
        { tag: "10 menit", h: 15, m: 11, kind: "soon", title: "Ashar 15.21", left: "10 mnt lagi" },
        { tag: "detik terakhir", h: 15, m: 20, s: 59, kind: "soon", title: "Ashar 15.21", left: "1 mnt lagi" },
        { tag: "masuk waktu", h: 15, m: 21, kind: "now", title: "Waktunya Ashar", left: "" },
        { tag: "masih waktunya", h: 15, m: 30, s: 59, kind: "now", title: "Waktunya Ashar", left: "" },
        { tag: "sesudahnya", h: 15, m: 31, kind: "normal", title: "Maghrib 18.09", left: "2 jam 38 mnt lagi" },
        { tag: "sebelum subuh", h: 0, m: 14, kind: "normal", title: "Subuh 04.14", left: "4 jam lagi" },
        { tag: "setelah isya", h: 20, m: 15, kind: "normal", title: "Subuh 04.15", left: "8 jam lagi" }] }
    function test_panel(d) {
        var s = at(2026, 12, 23, d.h, d.m, d.s)
        compare([s.kind, s.title, s.left].join("|"), [d.kind, d.title, d.left].join("|"))
    }
    function test_new_year() {
        var s = at(2026, 12, 31, 23, 0)
        compare(s.title + "|" + s.left, "Subuh 04.18|5 jam 18 mnt lagi")
    }
    function test_missing_schedule_is_not_guessed() {
        compare(at(2027, 1, 2, 9, 0).kind, "none")
        compare(at(2026, 12, 24, 21, 0).kind, "none")  // besok belum ada
        ;[null, {}, { "2026-12-23": {} }, { "2026-12-23": null }].forEach(bad =>
            compare(Waktu.state(bad, new Date(2026, 11, 23, 9)).kind, "none"))
    }
    function test_rows() {
        var rows = Waktu.rows(days, new Date(2026, 11, 23, 14, 39))
        compare(rows.map(r => r.name + " " + r.time + " " + r.phase).join(","),
            "Imsak 04.04 past,Subuh 04.14 past,Terbit 05.34 past,Dzuhur 11.55 past,Ashar 15.21 next,Maghrib 18.09 later,Isya 19.25 later")
        compare(rows.filter(r => r.small).map(r => r.name).join(), "Imsak,Terbit")
        compare(Waktu.rows(days, new Date(2026, 11, 23, 15, 25)).filter(r => r.phase === "next").map(r => r.name).join(), "Ashar")
        compare(Waktu.rows(days, new Date(2026, 11, 23, 22)).filter(r => r.phase === "next").length, 0)
        compare(Waktu.rows({}, new Date()).length, 0)
    }
    function test_date_and_city() {
        compare(Waktu.dateText(new Date(2026, 11, 23)), "Rabu, 23 Desember 2026")
        compare(Waktu.cityText("KOTA JAKARTA"), "Jakarta")
        compare(Waktu.cityText("KAB. BANDUNG BARAT"), "Kab. Bandung Barat")
        compare(Waktu.cityText(""), "Pilih kota")
    }
}
"""


class ViewTest(unittest.TestCase):
    @unittest.skipUnless(RUNNER.exists(), "butuh qmltestrunner")
    def test_clock(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tst_waktu.qml"
            path.write_text(CLOCK % WIDGET)
            r = subprocess.run([RUNNER, "-input", path], capture_output=True, text=True, timeout=40,
                               env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "TZ": "Asia/Jakarta"})
        self.assertEqual(r.returncode, 0, r.stdout[-3500:] + r.stderr[-1500:])

    @unittest.skipUnless(RUNNER.exists(), "butuh qmltestrunner")
    def test_city_picker(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tst_kota.qml"
            path.write_text(f'''import QtQuick
import QtTest
import "file://{WIDGET}/contents/ui"
Item {{ width: 320; height: 320
    CityPicker {{ id: p; anchors.fill: parent; inputBgColor: "#11111b"; accentColor: "#74c7ec"; textColor: "white"; subtextColor: "gray" }}
    SignalSpy {{ id: searched; target: p; signalName: "search" }}
    SignalSpy {{ id: chosen; target: p; signalName: "chosen" }}
    TestCase {{ name: "Kota"; when: windowShown
        function test_type_and_choose() {{
            mouseClick(findChild(p, "field"))
            for (const c of "sle") keyClick(c)
            tryCompare(searched, "count", 1, 2000)  // sekali, setelah berhenti mengetik
            compare(searched.signalArguments[0][0], "sle")
            p.cities = [{{ id: "7", name: "KOTA A" }}, {{ id: "1505", name: "KAB. SLEMAN" }}]
            wait(100)
            mouseClick(p, 100, 46 + 36 + 18)
            compare(chosen.count, 1)
            compare(chosen.signalArguments[0][0], "1505")
        }}
    }} }}''')
            r = subprocess.run([RUNNER, "-input", path], capture_output=True, text=True, timeout=40,
                               env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-1500:])

    def test_no_notification_and_no_sound(self):
        files = [f for f in WIDGET.rglob("*") if f.suffix in (".qml", ".js", ".py")]
        self.assertGreater(len(files), 3)
        for f in files:
            self.assertIsNone(re.search(r"notif|MediaPlayer|SoundEffect|QtMultimedia|paplay|pw-play|canberra|\bbeep", f.read_text(), re.I), f.name)


if __name__ == "__main__":
    unittest.main()
