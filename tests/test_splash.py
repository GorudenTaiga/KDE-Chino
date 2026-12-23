"""Splash: satu gambar setiap login, bergiliran, dan tidak pernah kosong. Memakai gambar buatan."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from tests import plasma_session

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / "home/.local/share/plasma/look-and-feel/Chino-Rabbit-House"
RUNNER = Path("/usr/lib/qt6/bin/qmltestrunner")


def picture(path, color="red"):
    subprocess.run(["magick", "-size", "80x104", f"xc:{color}", path], check=True)


class SplashTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.pool = self.tmp / "data/chino/splash"
        (self.tmp / "cache").mkdir()

    def show(self, times=1, check=""):
        """Memuat Splash.qml seperti ksplashqml dan mengembalikan gambar yang tampil."""
        page = self.tmp / "tst_splash.qml"
        page.write_text(f'''import QtQuick
import QtTest
Item {{ width: 640; height: 400
    Loader {{ id: l; anchors.fill: parent; source: "file://{THEME}/contents/splash/Splash.qml"; onLoaded: item.stage = 3 }}
    TestCase {{ name: "S"; when: windowShown
        function test_show() {{
            tryVerify(() => l.item && findChild(l.item, "gambar").status === Image.Ready, 4000)
            verify(findChild(l.item, "gambar").width > 20)
            console.warn("TAMPIL " + String(l.item.gambar).split("/").pop())
        }} }} }}''')
        out = []
        for _ in range(times):
            r = subprocess.run([RUNNER, "-input", page], capture_output=True, text=True, timeout=30, env={
                **os.environ, "QT_QPA_PLATFORM": "offscreen", "HOME": str(self.tmp), "XDG_DATA_HOME": str(self.tmp / "data"), "XDG_CACHE_HOME": str(self.tmp / "cache")})
            self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-800:])
            out += re.findall(r"TAMPIL (.+)", r.stdout + r.stderr)
        self.assertEqual(len(out), times)
        return out

    def fill(self, *names):
        self.pool.mkdir(parents=True)
        for n in names:
            picture(self.pool / n)

    @unittest.skipUnless(RUNNER.exists(), "butuh qmltestrunner")
    def test_every_picture_gets_its_turn_before_any_repeats(self):
        names = {"a.webp", "b c.webp", "d#1.webp", "e.webp"}
        self.fill(*names)
        seen = [n.replace("%20", " ").replace("%23", "#") for n in self.show(12)]
        for start in (0, 4, 8):
            self.assertEqual(set(seen[start:start + 4]), names, seen)
        for before, after in zip(seen, seen[1:]):
            self.assertNotEqual(before, after)

    @unittest.skipUnless(RUNNER.exists(), "butuh qmltestrunner")
    def test_never_blank(self):
        self.assertEqual(self.show(), ["tippy.svg"])  # folder belum ada
        self.fill()
        self.assertEqual(self.show(), ["tippy.svg"])  # folder kosong
        (self.pool / "rusak.webp").write_bytes(b"bukan gambar")
        self.assertEqual(self.show(), ["tippy.svg"])
        (self.pool / "rusak.webp").unlink()
        picture(self.pool / "satu.webp")
        self.assertEqual(self.show(3), ["satu.webp"] * 3)

    @unittest.skipUnless(plasma_session.available() and shutil.which("ksplashqml"), "butuh Plasma")
    def test_real_splash_shows_one_picture_on_both_screens(self):
        def prepare(home):
            shutil.copytree(THEME, home / ".local/share/plasma/look-and-feel" / THEME.name)
            pool = home / ".local/share/chino/splash"
            pool.mkdir(parents=True)
            for i in range(5):
                picture(pool / f"{i}.webp")
        with plasma_session.PlasmaSession(outputs=2, prepare=prepare) as s:
            start = len(s.output())
            note = s.home / ".cache/chino-splash.ini"
            splash = s._start("ksplashqml", THEME.name, "--test", "--nofork")
            end = time.monotonic() + 10
            while time.monotonic() < end and not note.exists():
                time.sleep(0.1)
            time.sleep(2)
            splash.terminate()
            self.assertEqual(len(re.search(r"^sudah=(.*)$", note.read_text(), re.M)[1].split("/")), 1, note.read_text())
            log = "\n".join(l for l in s.output()[start:].splitlines() if "Splash.qml" in l or "look-and-feel" in l)
            self.assertEqual(log, "")

    def test_repo_has_no_collection_pictures(self):
        pictures = [f.name for f in THEME.rglob("*") if f.suffix in (".png", ".webp", ".jpg", ".svg")]
        self.assertEqual(pictures, ["tippy.svg"])
        rows = {(r["file"], r["key"]): r["value"] for r in json.loads((ROOT / "layout/kde.json").read_text())}
        self.assertEqual(rows["ksplashrc", "Theme"], THEME.name)


if __name__ == "__main__":
    unittest.main()
