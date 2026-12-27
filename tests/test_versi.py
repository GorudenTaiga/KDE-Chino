"""Mesin waktu file: tiap perubahan tersimpan sendiri dan bisa dikembalikan. Memakai inotify dan file asli."""
import json
import os
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from tests.test_bridge import load

ROOT = Path(__file__).resolve().parent.parent
versi = load("chino_versi", "chino_versi.py")
DAY = 86400


class StoreCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.docs = self.tmp / "Documents"
        self.docs.mkdir()
        self.enterContext(mock.patch.multiple(versi, STORE=self.tmp / "versi", ROOTS=[self.docs]))
        self.store = versi.Store()
        self.addCleanup(lambda: self.store.close())

    def put(self, name, text, at=None):
        path = self.docs / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        self.store.add(path, at)
        return path

    def texts(self, path):
        return [self.store.read(v["id"]).decode() for v in self.store.versions(path)]


class PlaceTest(unittest.TestCase):
    def test_versions_live_apart_from_files_the_repo_installs(self):
        """Folder yang dikelola repo ditimpa `chino apply`."""
        inside = versi.STORE.relative_to(Path.home())
        self.assertFalse((ROOT / "home" / inside).exists())


class StoreTest(StoreCase):
    def test_versions_newest_first_without_repeats(self):
        path = self.put("a.txt", "satu")
        self.put("a.txt", "dua")
        self.put("a.txt", "dua")
        self.put("a.txt", "tiga")
        self.assertEqual(self.texts(path), ["tiga", "dua", "satu"])
        self.assertEqual(stat.S_IMODE((self.tmp / "versi").stat().st_mode), 0o700)

    def test_restore_keeps_what_is_there_now(self):
        path = self.put("a.sh", "satu")
        path.chmod(0o755)
        self.put("a.sh", "dua")
        path.write_text("belum sempat tercatat")
        self.store.restore(self.store.versions(path)[-1]["id"])
        self.assertEqual(path.read_text(), "satu")
        self.assertIn("belum sempat tercatat", self.texts(path))
        self.assertEqual(self.store.versions(path)[0]["sidik"], versi.fingerprint(b"satu"))

    def test_deleted_file_comes_back(self):
        path = self.put("map/b.txt", "penting")
        shutil.rmtree(path.parent)
        self.store.gone(path.parent)
        self.assertEqual([(d["path"], d["hapus"]) for d in self.store.recent(self.docs)], [(str(path), True)])
        self.store.restore(self.store.versions(path)[0]["id"])
        self.assertEqual(path.read_text(), "penting")
        self.assertFalse(self.store.recent(self.docs)[0]["hapus"])

    def test_history_follows_a_rename(self):
        old = self.put("lama.txt", "satu")
        self.put("lama.txt", "dua")
        new = self.docs / "baru.txt"
        old.rename(new)
        self.store.moved(old, new)
        self.assertEqual(self.texts(new), ["dua", "satu"])
        self.assertEqual(self.store.versions(old), [])

    def test_folder_with_similar_name_is_untouched(self):
        kept = self.put("map-dua/a.txt", "x")
        self.put("map/a.txt", "x")
        self.store.gone(self.docs / "map")
        self.assertEqual([d["hapus"] for d in self.store.recent(kept.parent)], [False])

    def test_unwanted_files_are_skipped(self):
        for name in ("node_modules/x.js", ".git/HEAD", "vendor/a.php", "a.txt~", ".a.swp", "film.part", "app/__pycache__/x.pyc"):
            self.put(name, "x")
        (self.docs / "tautan").symlink_to("/etc/passwd")
        self.store.add(self.docs / "tautan")
        with mock.patch.object(versi, "LARGEST", 5):
            self.put("besar", "123456")
        outside = self.tmp / "luar.txt"
        outside.write_text("x")
        self.store.add(outside)
        self.assertEqual(self.store.recent(self.tmp), [])

    def test_old_versions_thin_out(self):
        now = 1_800_000_000
        for hour in range(0, 24 * 40):
            self.put("a.txt", f"isi {hour}", now - hour * 3600 - 60) if hour % 5 == 0 else None
        for minute in range(5):
            self.put("a.txt", f"menit {minute}", now - 3 * DAY - minute * 60)
        path = self.put("a.txt", "terbaru", now)
        lama = self.put("jarang.txt", "satu-satunya", now - 90 * DAY)
        self.store.prune(now)
        ages = [(now - v["waktu"]) / DAY for v in self.store.versions(path)]
        self.assertLess(max(ages), 31)
        self.assertEqual(sum(a < 1 for a in ages), 6)
        self.assertLessEqual(sum(3 <= a < 3.03 for a in ages), 2)
        self.assertLessEqual(sum(a > 7 for a in ages), 25)
        self.assertEqual(self.texts(lama), ["satu-satunya"])  # isi sekarang selalu ada
        objects = [p for p in (self.tmp / "versi/isi").rglob("*") if p.is_file()]
        self.assertEqual(len(objects), len(ages) + 1)

    def test_size_limit_drops_oldest_first(self):
        for i in range(10):
            self.put("a.bin", os.urandom(5000).hex(), 1_800_000_000 + i)
        with mock.patch.object(versi, "LIMIT", 20000):
            self.store.prune(1_800_000_020)
        times = [v["waktu"] - 1_800_000_000 for v in self.store.versions(self.docs / "a.bin")]
        self.assertEqual(times[0], 9)
        self.assertLess(len(times), 5)

    def test_difference_shows_what_restoring_changes(self):
        path = self.put("a.txt", "satu\ndua\ntiga\n")
        path.write_text("satu\nDUA\ntiga\nempat\n")
        shown = self.store.compare(self.store.versions(path)[0]["id"])
        self.assertEqual([(b["jenis"], b["teks"]) for b in shown["baris"] if b["jenis"] in "+-"], [("-", "DUA"), ("+", "dua"), ("-", "empat")])
        gambar = self.docs / "a.png"
        gambar.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 20)
        self.store.add(gambar)
        self.assertTrue(self.store.compare(self.store.versions(gambar)[0]["id"])["gambar"])


class WatchTest(StoreCase):
    def setUp(self):
        super().setUp()
        (self.docs / "sudah-ada.txt").write_text("sebelum dipantau")
        self.enterContext(mock.patch.multiple(versi, SETTLE=0.05, BETWEEN=0.05))
        self.store.close()
        self.stop = threading.Event()
        ready = threading.Event()

        def run():
            store = versi.Store()
            versi.Watcher(store).run(self.stop, ready)
            store.close()
        thread = threading.Thread(target=run)
        thread.start()
        self.addCleanup(lambda: (self.stop.set(), thread.join(5)))
        self.assertTrue(ready.wait(5))
        self.store = versi.Store()

    def until(self, check):
        end = time.monotonic() + 5
        while not check():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.02)

    def test_everyday_work(self):
        first = self.docs / "sudah-ada.txt"
        first.write_text("sesudah")
        self.until(lambda: self.texts(first) == ["sesudah", "sebelum dipantau"])
        new = self.docs / "map/dalam/baru.txt"
        new.parent.mkdir(parents=True)
        new.write_text("1")
        self.until(lambda: self.texts(new) == ["1"])
        temp = new.with_name("baru.txt.tmp123")  # cara editor menyimpan
        temp.write_text("2")
        temp.replace(new)
        self.until(lambda: self.texts(new) == ["2", "1"])
        renamed = self.docs / "map/ganti.txt"
        new.rename(renamed)
        self.until(lambda: self.texts(renamed) == ["2", "1"])
        (self.docs / "map").rename(self.docs / "peta")
        self.until(lambda: self.texts(self.docs / "peta/ganti.txt") == ["2", "1"])
        (self.docs / "peta/ganti.txt").write_text("3")
        self.until(lambda: self.texts(self.docs / "peta/ganti.txt")[0] == "3")
        shutil.rmtree(self.docs / "peta")
        self.until(lambda: any(d["hapus"] and d["path"].endswith("peta/ganti.txt") for d in self.store.recent(self.docs)))

    def test_restarting_does_not_copy_again(self):
        path = self.docs / "sudah-ada.txt"
        self.until(lambda: self.texts(path))
        os.utime(path)
        versi.Watcher(self.store).scan(self.docs)
        self.assertEqual(len(self.texts(path)), 1)


class WindowTest(StoreCase):
    def test_server_only_answers_the_window(self):
        path = self.put("a.txt", "satu")
        self.put("a.txt", "dua")
        server = versi.serve(path)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_address[1]}/{server.secret}"
        get = lambda url, body=None, **h: json.loads(urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode() if body else None, h), timeout=5).read())
        shown = get(base + "/daftar")
        self.assertEqual([v["sekarang"] for v in shown["versi"]], [True, False])
        self.assertTrue(get(base + "/aksi", {"aksi": "pulihkan", "id": shown["versi"][1]["id"]})["ok"])
        self.assertEqual(path.read_text(), "satu")
        for url, headers in ((base[:-3] + "xyz/daftar", {}), (base + "/daftar", {"Origin": "http://a"})):
            with self.assertRaises(urllib.error.HTTPError):
                get(url, **headers)

    @unittest.skipUnless(shutil.which("qml6"), "butuh qml6")
    def test_window_opens_without_errors(self):
        path = self.put("laporan.md", "# Laporan\n\nBaris ini lama\nTetap\n", time.time() - 90000)
        self.put("laporan.md", "# Laporan\n\nBaris ini baru dan sengaja dibuat panjang supaya terlihat bagaimana ia dilipat di dalam jendela ini tanpa terpotong\nTetap\n")
        server = versi.serve(path)
        self.addCleanup(server.shutdown)
        run = self.tmp / "run"
        run.mkdir(mode=0o700)
        (run / "chino").mkdir()
        (run / "chino/versi.json").write_text(json.dumps({"alamat": f"http://127.0.0.1:{server.server_address[1]}/{server.secret}"}))
        probe, shot = self.tmp / "uji.qml", self.tmp / "jendela.png"
        probe.write_text("""import QtQuick
QtObject {
    property var j
    property var t: Timer { interval: 100; running: true; repeat: true; onTriggered: {
        if (!j) { const c = Qt.createComponent("file://%s"); j = c.createObject(null); if (!j) { console.log("GAGAL " + c.errorString()); Qt.quit() } return }
        if (!j.banding.baris.length) return
        stop(); console.log("SIAP", j.baris.length, j.terpilih, j.banding.baris.length)
        j.contentItem.grabToImage(r => { r.saveToFile("%s"); Qt.quit() })
    } }
}""" % (ROOT / "home/.local/share/chino/versi/Jendela.qml", shot))
        r = subprocess.run(["qml6", str(probe)], env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "XDG_RUNTIME_DIR": str(run), "QML_XHR_ALLOW_FILE_READ": "1",
                                                      "QT_FORCE_STDERR_LOGGING": "1"}, capture_output=True, text=True, timeout=15)
        self.assertIn("SIAP 2 1 5", r.stderr)  # versi lama langsung terpilih, tiga baris tetap dan dua berbeda
        self.assertNotIn("Jendela.qml:", r.stderr)
        if keep := os.environ.get("CHINO_GAMBAR"):
            shutil.copy(shot, keep)


if __name__ == "__main__":
    unittest.main()
