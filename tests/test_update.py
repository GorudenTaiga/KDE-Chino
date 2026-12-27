"""Update aman: titik kembali, berita Arch, pemeriksaan sesudah restart. Semua pacman, sudo, dan yay di sini tiruan."""
import io
import json
import os
import subprocess
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from tests.test_bridge import load

ROOT = Path(__file__).resolve().parent.parent
update = load("chino_update", "chino_update.py")

FEED = """<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Zabbix needs manual intervention</title><link>https://archlinux.org/news/z/</link><description>&lt;p&gt;Run &lt;code&gt;pacman -Rdd x&lt;/code&gt; before upgrading&lt;/p&gt;</description><pubDate>Thu, 24 Dec 2026 19:10:55 +0000</pubDate></item>
<item><title>Delays in onboarding</title><link>https://archlinux.org/news/d/</link><description>slow</description><pubDate>Tue, 22 Dec 2026 10:00:00 +0000</pubDate></item>
<item><title>Lama</title><link>https://archlinux.org/news/l/</link><description>x</description><pubDate>Tue, 02 Jun 2026 10:00:00 +0000</pubDate></item>
</channel></rss>"""

FAKE = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
at = Path(os.environ["UJI"]); me = Path(sys.argv[0]).name; args = sys.argv[1:]
with open(at / "log", "a") as f: f.write(" ".join([me, *args]) + "\\n")
db = lambda: json.loads((at / "db.json").read_text())
if me == "sudo":
    me, args = args[0], args[1:]
    if os.environ.get("GAGAL"): sys.exit(1)
    d = db()
    if args[0] == "-Syu": d.update(json.loads((at / "baru.json").read_text()))
    if args[0] == "-U":
        for a in args[1:]:
            name, ver, rel, _ = Path(a).name.rsplit("-", 3); d[name] = ver + "-" + rel
    (at / "db.json").write_text(json.dumps(d)); sys.exit(0)
if me == "pacman" and args == ["-Q"]: print("\\n".join(f"{k} {v}" for k, v in db().items()))
if me == "pacman" and args == ["-Qmq"]: print("klassy")
if me == "checkupdates":
    new, old = json.loads((at / "baru.json").read_text()), db()
    rows = [f"{k} {old[k]} -> {v}" for k, v in new.items() if old.get(k) != v]
    print("\\n".join(rows)); sys.exit(0 if rows else 2)
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.bin, self.cache, self.aur = self.tmp / "bin", self.tmp / "cache", self.tmp / "yay"
        for d in (self.bin, self.cache, self.aur / "klassy"):
            d.mkdir(parents=True)
        for name in ("sudo", "pacman", "checkupdates", "yay"):
            (self.bin / name).write_text(FAKE)
            (self.bin / name).chmod(0o755)
        self.old = {"linux": "7.3.9-1", "kwin": "6.8.4-3", "flac": "1.5.0-1", "klassy": "6.7.4-1"}
        self.db(self.old)
        self.new = {"linux": "7.4.0-1", "kwin": "6.8.5-1"}
        (self.tmp / "baru.json").write_text(json.dumps(self.new))
        for name, version in self.old.items():
            where = self.aur / "klassy" if name == "klassy" else self.cache
            (where / f"{name}-{version}-x86_64.pkg.tar.zst").touch()
        self.good = {"wifi": True, "suara": True, "gpu": True, "layanan": [], "efek": ["blur", "better_blur_dx"], "chino": ["a"], "panel": True, "nvidia": True}
        self.enterContext(mock.patch.dict(os.environ, {"PATH": f"{self.bin}:{os.environ['PATH']}", "UJI": str(self.tmp)}))
        self.enterContext(mock.patch.multiple(update, POINTS=self.tmp / "titik", CACHE=self.cache, AUR_CACHE=self.aur, fetch_news=lambda: FEED, health=lambda: dict(self.good),
                                              boot_id=lambda: self.boot, free_space=lambda: 20 * 2 ** 30))
        self.boot, self.answers = "satu", []
        self.enterContext(mock.patch("builtins.input", lambda q="": self.answers.pop(0)))

    def db(self, data):
        (self.tmp / "db.json").write_text(json.dumps(data))

    def installed(self):
        return json.loads((self.tmp / "db.json").read_text())

    def log(self):
        return (self.tmp / "log").read_text()

    def do(self, call, *answers):
        self.answers[:] = answers
        out = io.StringIO()
        with redirect_stdout(out):
            self.code = call()
        return out.getvalue()


class NewsTest(unittest.TestCase):
    def test_only_what_is_new_and_what_needs_hands(self):
        found = update.news(FEED, update.parse_time("Mon, 21 Dec 2026 00:00:00 +0000"))
        self.assertEqual([(n["judul"], n["penting"]) for n in found], [("Zabbix needs manual intervention", True), ("Delays in onboarding", False)])
        self.assertIn("Run pacman -Rdd x before upgrading", found[0]["isi"])

    def test_foreign_links_and_escape_codes_are_dropped(self):
        found = update.news(FEED.replace("https://archlinux.org/news/z/", "javascript:x").replace("Zabbix", "Zab\u009b31mbix"), 0)
        self.assertEqual(found[0]["tautan"], "https://archlinux.org/news/")
        self.assertNotIn("\u009b", found[0]["judul"])


class UpdateTest(Case):
    def test_whole_road(self):
        text = self.do(update.start, "y", "y", "n")  # berita penting, lanjut, rakit ulang efek
        self.assertEqual(self.code, 0)
        self.assertIn("Zabbix", text)
        self.assertEqual(self.installed()["linux"], "7.4.0-1")
        self.assertIn("sudo pacman -Syu", self.log())
        self.assertIn("restart", text.lower())
        point = update.latest()
        self.assertEqual((point["paket"], point["status"]), (self.old, "menunggu"))
        self.assertTrue((self.tmp / "titik/menunggu").exists())

    def test_effects_are_rebuilt_when_kwin_changes(self):
        self.do(update.start, "y", "y", "y")
        self.assertIn("yay -S --rebuild klassy", self.log())

    def test_saying_no_changes_nothing(self):
        self.do(update.start, "n")
        self.assertNotIn("sudo", self.log())
        self.assertIsNone(update.latest())

    def test_failed_update_leaves_no_false_point(self):
        with mock.patch.dict(os.environ, {"GAGAL": "1"}):
            text = self.do(update.start, "y", "y")
        self.assertEqual(self.code, 1)
        self.assertIn("tidak selesai", text)
        self.assertIsNone(update.latest())

    def test_no_updates(self):
        (self.tmp / "baru.json").write_text("{}")
        self.assertIn("sudah terbaru", self.do(update.start))

    def test_failing_check_is_not_called_up_to_date(self):
        (self.bin / "checkupdates").write_text("#!/bin/sh\necho 'tidak ada jaringan' >&2\nexit 1\n")
        text = self.do(update.start)
        self.assertEqual(self.code, 1)
        self.assertNotIn("sudah terbaru", text)

    def test_little_space_is_refused(self):
        with mock.patch.object(update, "free_space", lambda: 2 ** 30):
            self.assertIn("chino-ruang", self.do(update.start))
        self.assertEqual(self.code, 1)

    def test_check_only_never_updates(self):
        text = self.do(update.look)
        self.assertIn("kwin", text)
        self.assertNotIn("sudo", self.log())
        self.assertIsNone(update.latest())


class AfterTest(Case):
    def setUp(self):
        super().setUp()
        self.do(update.start, "y", "y", "n")

    def test_waits_for_the_restart(self):
        self.assertIsNone(update.after())
        self.boot = "dua"
        self.assertEqual(update.after(), [])
        self.assertEqual(update.latest()["status"], "baik")
        self.assertFalse((self.tmp / "titik/menunggu").exists())

    def test_names_what_broke(self):
        self.boot = "dua"
        self.good.update(wifi=False, layanan=["bluetooth.service"], efek=["blur"])
        self.assertEqual(update.after(), ["Kartu Wi-Fi tidak terdeteksi", "Efek KWin tidak termuat: better_blur_dx", "Layanan gagal: bluetooth.service"])
        self.assertEqual(update.latest()["status"], "rusak")

    def test_going_back(self):
        self.db({**self.installed(), "paket-baru": "1-1"})
        text = self.do(update.back, "y")
        self.assertEqual({k: self.installed()[k] for k in self.old}, self.old)
        self.assertIn("paket-baru", text)
        self.assertNotIn("flac", self.log().split("-U")[1])
        self.assertEqual(update.latest()["status"], "dikembalikan")

    def test_going_back_reaches_aur_and_reports_missing(self):
        self.db({**self.installed(), "klassy": "6.8.0-1", "flac": "2-1"})
        (self.cache / "flac-1.5.0-1-x86_64.pkg.tar.zst").unlink()
        text = self.do(update.back, "y")
        self.assertEqual(self.installed()["klassy"], "6.7.4-1")
        self.assertIn("flac 1.5.0-1", text)

    def test_nothing_to_go_back_to(self):
        self.db(self.old)
        self.assertIn("sudah sama", self.do(update.back))
        self.assertNotIn("-U", self.log())


class RealTest(unittest.TestCase):
    def test_health_of_this_machine_can_be_read(self):
        found = update.health()
        self.assertEqual(set(found), {"wifi", "suara", "gpu", "nvidia", "panel", "chino", "layanan", "efek"})
        self.assertEqual(update.compare(found, found), [])

    def test_timeshift_hook_respects_opt_in_and_core_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "update.json"
            with mock.patch("shutil.which", return_value="/usr/bin/timeshift"), \
                 mock.patch("subprocess.run", return_value=mock.Mock(returncode=0)) as run:
                self.assertFalse(update.maybe_timeshift({"linux": "7.4.0"}, cfg))
                run.assert_not_called()
                cfg.write_text('{"timeshift": true}')
                self.assertFalse(update.maybe_timeshift({"flac": "1.5.0"}, cfg))
                run.assert_not_called()
                self.assertTrue(update.maybe_timeshift({"linux": "7.4.0"}, cfg))
                self.assertIn("timeshift", run.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
