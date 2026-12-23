"""chino-theme dijalankan di home sementara dengan program desktop palsu."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAKES = ("plasma-apply-colorscheme", "plasma-apply-wallpaperimage", "plasma-apply-cursortheme", "qdbus6", "qdbus",
         "kwriteconfig6", "notify-send", "pkill", "gsettings", "systemctl", "busctl", "dbus-send")


class ThemeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.home, self.fake = self.tmp / "home", self.tmp / "bin"
        self.home.mkdir()
        self.fake.mkdir()
        for name in FAKES:
            (self.fake / name).write_text("#!/bin/sh\nexit 0\n")
            (self.fake / name).chmod(0o755)
        self.env = {"HOME": str(self.home), "PATH": f"{self.fake}:/usr/bin", "LANG": "C.UTF-8",
                    "XDG_RUNTIME_DIR": str(self.tmp), "DBUS_SESSION_BUS_ADDRESS": "unix:path=/tidak/ada"}

    def theme(self, *args):
        r = subprocess.run(["python3", self.home / ".local/bin/chino-theme", *args], env=self.env,
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_yazi_theme_comes_from_installed_files(self):
        for d in (".local/bin", ".config/yazi"):
            shutil.copytree(ROOT / "home" / d, self.home / d)
        for mode in ("latte", "mocha"):
            self.theme(mode)
            self.assertEqual((self.home / ".config/yazi/theme.toml").read_text(),
                             (ROOT / f"home/.config/yazi/themes/theme-{mode}.toml").read_text())


if __name__ == "__main__":
    unittest.main()
