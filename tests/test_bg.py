"""Uji chino-bg di home sementara tanpa menyentuh desktop asli."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/bin/chino-bg"


class BgTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.home, self.fake = self.tmp / "home", self.tmp / "bin"
        self.home.mkdir()
        self.fake.mkdir()
        for name in ("pkill", "kwriteconfig6", "qdbus6", "notify-send"):
            (self.fake / name).write_text("#!/bin/sh\nexit 0\n")
            (self.fake / name).chmod(0o755)
        (self.home / "Pictures/Chino-Sprites").mkdir(parents=True)
        (self.home / "Pictures/Wallpapers").mkdir(parents=True)
        (self.home / "Pictures/Chino-Sprites/chino_a.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
        (self.home / "Pictures/Chino-Sprites/chino_b.webp").write_bytes(b"RIFFfakeWEBP")
        (self.home / "Pictures/Wallpapers/wp_mocha.png").write_bytes(b"\x89PNG\r\n\x1a\nwp")
        (self.home / ".config/kitty").mkdir(parents=True)
        (self.home / ".config/Code - OSS/User").mkdir(parents=True)
        (self.home / ".config/Code - OSS/User/settings.json").write_text('{"workbench.colorTheme": "Catppuccin Mocha",}\n')
        (self.home / ".config/vesktop/settings").mkdir(parents=True)
        (self.home / ".config/vesktop/settings/quickCss.css").write_text("/* user css */\n")
        self.env = {"HOME": str(self.home), "PATH": f"{self.fake}:/usr/bin", "LANG": "C.UTF-8"}

    def run_bg(self, *args):
        r = subprocess.run(["python3", SCRIPT, *args], env=self.env, capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_list_and_set_all_modes(self):
        out = self.run_bg("list")
        self.assertIn("chino_a.png", out)
        self.assertIn("wp_mocha.png", out)

        self.run_bg("set", "code", "chino_a.png", "--opacity", "0.16")
        code_cfg = json.loads((self.home / ".config/Code - OSS/User/settings.json").read_text())
        self.assertTrue(code_cfg["background.enabled"])
        self.assertIn("chino_a.png", code_cfg["background.editor"]["images"][0])
        self.assertAlmostEqual(code_cfg["background.editor"]["style"]["opacity"], 0.16)

        self.run_bg("set", "kitty", "wp_mocha.png", "--tint", "0.92")
        kitty_bg = (self.home / ".config/kitty/background.conf").read_text()
        self.assertIn("wp_mocha.png", kitty_bg)
        self.assertIn("background_tint 0.92", kitty_bg)

        self.run_bg("set", "vesktop", "chino_b.webp")
        qcss = (self.home / ".config/vesktop/settings/quickCss.css").read_text()
        self.assertIn("CHINO-BG:START", qcss)
        self.assertIn("/* user css */", qcss)

        # Mode solid mematikan gambar & transparansi dengan bersih
        self.run_bg("mode", "solid")
        self.assertIn("background_opacity 1.00", (self.home / ".config/kitty/background.conf").read_text())
        self.assertIn("background_image none", (self.home / ".config/kitty/background.conf").read_text())
        self.assertFalse(json.loads((self.home / ".config/Code - OSS/User/settings.json").read_text())["background.enabled"])
        self.assertNotIn("CHINO-BG:START", (self.home / ".config/vesktop/settings/quickCss.css").read_text())

        # Mode random kembali ke chino dan mengisi semua target
        self.run_bg("random")
        self.assertEqual(json.loads((self.home / ".config/chino/backgrounds.json").read_text())["mode"], "chino")


if __name__ == "__main__":
    unittest.main()
