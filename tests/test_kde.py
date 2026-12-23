"""Pengaturan KDE lewat kreadconfig6/kwriteconfig6 asli, di folder konfigurasi sementara."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from chinolib import kde

ROOT = Path(__file__).resolve().parent.parent
FONT = "Nunito,10,-1,5,400,0,0,0,0,0"


@unittest.skipUnless(shutil.which("kwriteconfig6"), "butuh KDE")
class KdeTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home)
        self.config = self.home / ".config"
        self.config.mkdir()
        env = mock.patch.dict(os.environ, {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.config),
                                           "XDG_CONFIG_DIRS": str(self.home / "kosong")})
        env.start()
        self.addCleanup(env.stop)
        self.json = self.home / "kde.json"

    def items(self, *rows):
        self.json.write_text(json.dumps([dict(zip(("file", "group", "key", "value"), r)) for r in rows]))
        return kde.load(self.json, self.home)

    def apply(self, items):
        kde.apply(kde.diff(items), self.home / "cadangan", self.home)
        self.assertEqual(kde.diff(items), [])

    def test_roundtrip_nested_group(self):
        self.apply(self.items(["kscreenlockerrc", ["Greeter", "Wallpaper", "org.kde.image", "General"], "Image",
                               "file://@HOME@/a b.png"]))
        text = (self.config / "kscreenlockerrc").read_text()
        self.assertIn("[Greeter][Wallpaper][org.kde.image][General]\n", text)
        self.assertIn(f"Image=file://{self.home}/a b.png\n", text)

    def test_silent_write_failure_is_reported(self):
        """kwriteconfig6 tidak melapor saat disk penuh."""
        fake = self.home / "bin/kwriteconfig6"
        fake.parent.mkdir()
        fake.write_text("#!/bin/sh\nexit 0\n")
        fake.chmod(0o755)
        items = self.items(["kwinrc", ["Plugins"], "x", "true"])
        with mock.patch.dict(os.environ, {"PATH": f"{fake.parent}:{os.environ['PATH']}"}):
            with self.assertRaisesRegex(kde.ChinoError, "kwinrc.*x"):
                kde.apply(kde.diff(items), self.home / "cadangan", self.home)

    def test_other_keys_untouched(self):
        (self.config / "kwinrc").write_text("[Plugins]\nlain=1\n\n[Milik Saya]\na=b\n")
        self.apply(self.items(["kwinrc", ["Plugins"], "blurEnabled", "false"]))
        text = (self.config / "kwinrc").read_text()
        for part in ("lain=1", "[Milik Saya]\na=b", "blurEnabled=false"):
            self.assertIn(part, text)

    def test_null_deletes_key(self):
        (self.config / "kwinrc").write_text("[org.kde.kdecoration2]\nlibrary=org.kde.klassy\ntheme=Klassy\n")
        self.apply(self.items(["kwinrc", ["org.kde.kdecoration2"], "library", None]))
        self.assertEqual((self.config / "kwinrc").read_text(), "[org.kde.kdecoration2]\ntheme=Klassy\n")

    def test_special_values(self):
        values = {"font": FONT, "spasi": " dua  spasi ", "baris": "kitty\nkitty-scratchpad", "kosong": "",
                  "tab": "Alt+Space\tMeta+P", "json": '[{"class": "(org\\\\.kde\\\\.)?krunner", "tile": false}]', "minus": "-1"}
        items = self.items(*(["ujirc", ["General"], k, v] for k, v in values.items()))
        self.apply(items)

    def test_changed_file_is_in_backup(self):
        (self.config / "kwinrc").write_text("[Plugins]\nblurEnabled=true\n")
        self.apply(self.items(["kwinrc", ["Plugins"], "blurEnabled", "false"]))
        self.assertIn("blurEnabled=true", (self.home / "cadangan/.config/kwinrc").read_text())

    def test_sync_reads_live_values(self):
        items = self.items(["kwinrc", ["Plugins"], "blurEnabled", "true"], ["kwinrc", ["A"], "path", "@HOME@/x"],
                           ["kwinrc", ["A"], "hilang", "1"])
        (self.config / "kwinrc").write_text(f"[Plugins]\nblurEnabled=false\n[A]\npath={self.home}/y\n")
        changes, text = kde.collect(self.json, self.home)
        self.assertEqual(len(changes), 3)
        self.json.write_bytes(text)
        self.assertEqual([i["value"] for i in json.loads(self.json.read_text())], ["false", "@HOME@/y", None])
        self.assertEqual(kde.collect(self.json, self.home), ([], text))

    def test_repo_settings_apply_cleanly(self):
        items = kde.load(ROOT / "layout/kde.json", self.home)
        self.assertGreater(len(items), 40)
        self.apply(items)
        owned_by_theme = {("kdeglobals", "ColorScheme"), ("kdeglobals", "Theme")}
        self.assertFalse(owned_by_theme & {(i.file, i.key) for i in items})


class FontTest(unittest.TestCase):
    def test_fonts_are_not_read_as_black(self):
        """Qt 6 membaca font 10 kolom sebagai format lama: bobot 400 menjadi 900."""
        fonts = {i["key"]: i["value"].split(",") for i in json.loads((ROOT / "layout/kde.json").read_text())
                 if "font" in i["key"].lower() or i["key"] == "fixed"}
        self.assertEqual(len(fonts), 6)
        for key, columns in fonts.items():
            with self.subTest(key):
                self.assertEqual((len(columns), columns[4]), (16, "600" if key == "activeFont" else "400"))
                self.assertGreaterEqual(int(columns[1]), 9)


if __name__ == "__main__":
    unittest.main()
