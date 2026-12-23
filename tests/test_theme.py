"""chino-theme dijalankan di home sementara dengan program desktop palsu."""
import os
import shutil
import subprocess
import tempfile
import unittest
import json
from pathlib import Path

from chinolib import files, manifest

ROOT = Path(__file__).resolve().parent.parent
FAKES = ("plasma-apply-colorscheme", "plasma-apply-wallpaperimage", "plasma-apply-cursortheme", "qdbus6", "qdbus",
         "kwriteconfig6", "notify-send", "pkill", "gsettings", "systemctl", "busctl", "dbus-send", "pgrep")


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

    def install(self):
        """Pasang isi repo ke home sementara, tanpa aset besar."""
        entries = [e for e in manifest.load(ROOT).entries(self.home) if not e.src.is_relative_to(ROOT / "assets")]
        files.apply(files.diff(entries), self.tmp / "cadangan", self.home)
        return entries

    def theme(self, *args):
        r = subprocess.run(["python3", self.home / ".local/bin/chino-theme", *args], env=self.env,
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_yazi_theme_comes_from_installed_files(self):
        self.install()
        for mode in ("latte", "mocha"):
            self.theme(mode)
            self.assertEqual((self.home / ".config/yazi/theme.toml").read_text(),
                             (ROOT / f"home/.config/yazi/themes/theme-{mode}.toml").read_text())

    def test_theme_switch_leaves_repo_clean(self):
        entries = self.install()
        for mode in ("latte", "mocha"):
            self.theme(mode)
            self.assertEqual([str(c.entry.dst) for c in files.diff(entries)], [], mode)

    def test_kitty_colors_follow_theme(self):
        self.install()
        palette = json.loads((ROOT / "theme/palette.json").read_text())
        self.assertRegex((self.home / ".config/kitty/kitty.conf").read_text(), r"(?m)^include theme\.conf$")
        for mode in ("latte", "mocha"):
            self.theme(mode)
            text = (self.home / ".config/kitty/theme.conf").read_text()
            for key in ("kitty_bg", "kitty_fg", "kitty_cursor"):
                self.assertIn(palette[mode][key], text)

    def test_code_theme_follows_even_with_trailing_comma(self):
        self.install()
        settings = self.home / ".config/Code - OSS/User/settings.json"
        before = settings.read_text()
        self.assertRegex(before, r",\s*}\s*$")
        self.theme("latte")
        self.assertIn('"workbench.colorTheme": "Catppuccin Latte"', settings.read_text())
        self.assertIn('"workbench.iconTheme": "material-icon-theme"', settings.read_text())  # pilihan pengguna
        self.theme("mocha")
        self.assertEqual(settings.read_text(), before)

    def test_gtk_cursor_follows_kde_cursor(self):
        self.install()
        gtk = self.home / ".config/gtk-3.0/settings.ini"
        self.theme("mocha")
        self.assertIn("gtk-cursor-theme-name=breeze_cursors\n", gtk.read_text())  # bawaan KDE
        (self.home / ".config/kcminputrc").write_text("[Mouse]\ncursorTheme=kursor-saya\n")
        self.theme("latte")
        self.assertIn("gtk-cursor-theme-name=kursor-saya\n", gtk.read_text())

    def test_palettes_have_same_keys(self):
        palette = json.loads((ROOT / "theme/palette.json").read_text())
        self.assertEqual(set(palette), {"mocha", "latte"})
        self.assertEqual(set(palette["mocha"]), set(palette["latte"]))


if __name__ == "__main__":
    unittest.main()
