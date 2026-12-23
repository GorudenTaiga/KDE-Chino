"""Layar kunci: latar boleh rusak, kolom password tidak boleh hilang."""
import json
import re
import shutil
import subprocess
import time
import unittest
from pathlib import Path

from tests import plasma_session

ROOT = Path(__file__).resolve().parent.parent
NAME = "local.chino.lockscreen"
THEME = ROOT / "home/.local/share/plasma/wallpapers" / NAME
GREETER = Path("/usr/lib/kscreenlocker_greet")
W, H = 1920, 1200


def settings():
    return [r for r in json.loads((ROOT / "layout/kde.json").read_text()) if r["file"] == "kscreenlockerrc"]


class LockScreenTest(unittest.TestCase):
    def rows(self, picture, x, y, w, h):
        raw = subprocess.run(["magick", picture, "-crop", f"{w}x{h}+{x}+{y}", "+repage", "-colorspace", "Gray", "-depth", "8", "GRAY:-"],
                             check=True, capture_output=True).stdout
        return [raw[i * w:(i + 1) * w] for i in range(h)]

    def field(self, picture):
        """Kolom password: dua garis mendatar sepanjang kolom di tengah layar."""
        rows = self.rows(picture, 840, 640, 160, 100)
        lines = [y for y in range(3, len(rows)) if min(abs(a - b) for a, b in zip(rows[y], rows[y - 3])) > 15]
        return bool(lines) and max(lines) - min(lines) > 20

    def lock(self, change=lambda home: None):
        """(gambar saat diam, gambar setelah mouse digerakkan)"""
        def prepare(home):
            shutil.copytree(THEME, home / ".local/share/plasma/wallpapers" / NAME)
            (home / "Pictures").mkdir()
            shutil.copytree(ROOT / "assets/wallpapers", home / "Pictures/Wallpapers", ignore=shutil.ignore_patterns("*.mp4"))
            text = ""
            for r in settings():
                text += "".join(f"[{g}]" for g in r["group"]) + f"\n{r['key']}={r['value'].replace('@HOME@', str(home))}\n"
            (home / ".config/kscreenlockerrc").write_text(text)
            (home / ".config/plasma-welcomerc").write_text("[General]\nLastSeenVersion=99.0.0\n")
            change(home)

        out = []
        with plasma_session.PlasmaSession(prepare=prepare) as s:
            s._start(str(GREETER), "--testing")
            s._wait(lambda: "Locked at" in s.output(), "layar kunci")
            time.sleep(3)
            mouse = s.mouse()
            for name in ("diam", "aktif"):
                path = Path(self.enterContext(plasma_session.tempfile.TemporaryDirectory())) / f"{name}.png"
                subprocess.run(["spectacle", "-b", "-n", "-f", "-o", path], env=s.env, check=True, capture_output=True, timeout=20)
                out.append(path)
                mouse.move(300, 900)
                time.sleep(0.3)
                mouse.move(330, 930)
                time.sleep(2)
            self.log = s.output()
        self.assertFalse(self.field(out[0]))  # pembanding: tanpa gerakan, kolomnya memang belum ada
        return out

    @unittest.skipUnless(plasma_session.available() and GREETER.exists(), "butuh layar kunci KDE")
    def test_clock_is_readable_and_password_works(self):
        idle, active = self.lock()
        self.assertTrue(self.field(active))
        self.assertNotIn(NAME + "/contents", self.log)  # tanpa galat dari latar
        spread = sorted(v for row in self.rows(idle, 700, 130, 520, 200) for v in row)
        self.assertLess(spread[len(spread) // 2], 90)  # di belakang jam tetap gelap
        right = [v for row in self.rows(idle, 1400, 200, 300, 400) for v in row]
        self.assertGreater(sum(right) / len(right), 90)  # Chino ada di kanan

    @unittest.skipUnless(plasma_session.available() and GREETER.exists(), "butuh layar kunci KDE")
    def test_password_survives_a_missing_picture(self):
        self.assertTrue(self.field(self.lock(lambda home: shutil.rmtree(home / "Pictures/Wallpapers"))[1]))

    @unittest.skipUnless(plasma_session.available() and GREETER.exists(), "butuh layar kunci KDE")
    def test_password_survives_a_broken_background(self):
        self.assertTrue(self.field(self.lock(lambda home: (home / f".local/share/plasma/wallpapers/{NAME}/contents/ui/Latar.qml").write_text("rusak {"))[1]))

    @unittest.skipUnless(plasma_session.available() and GREETER.exists(), "butuh layar kunci KDE")
    def test_password_survives_a_missing_theme(self):
        self.assertTrue(self.field(self.lock(lambda home: shutil.rmtree(home / f".local/share/plasma/wallpapers/{NAME}"))[1]))

    def test_entry_file_stays_trivial(self):
        """main.qml yang gagal dimuat membuat layar kunci KDE berhenti, jadi hanya boleh memakai yang juga dipakai KDE."""
        text = (THEME / "contents/ui/main.qml").read_text()
        self.assertEqual(re.findall(r"^import (.+)$", text, re.M), ["QtQuick", "org.kde.plasma.plasmoid"])
        self.assertEqual(set(re.findall(r"^\s*([A-Z]\w+) {", text, re.M)), {"WallpaperItem", "Rectangle", "GradientStop", "Loader"})

    def test_only_the_background_is_replaced(self):
        values = {tuple([*r["group"], r["key"]]): r["value"] for r in settings()}
        self.assertEqual(values["Greeter", "WallpaperPlugin"], NAME)
        self.assertTrue(values["Greeter", "Wallpaper", NAME, "General", "Image"].endswith(".png"))
        self.assertEqual({k[:2] for k in values}, {("Greeter", "WallpaperPlugin"), ("Greeter", "Wallpaper")})
        text = (THEME / "contents/ui/Latar.qml").read_text()
        self.assertNotRegex(text, r"Animat|Timer|Behavior")  # layar kunci bisa menyala lama


if __name__ == "__main__":
    unittest.main()
