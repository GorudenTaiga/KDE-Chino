"""Pengaturan KDE lewat kreadconfig6/kwriteconfig6 asli, di folder konfigurasi sementara."""
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from chinolib import kde, shortcuts
from tests import plasma_session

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


    def test_star_deletes_every_leftover_key(self):
        (self.config / "kglobalshortcutsrc").write_text(
            "[kwin]\nKrohnkiteFocusLeft=Meta+H,none,Krohnkite: Focus Left\nkarousel-column-move-end=none,none,x\nOverview=Meta+W,Meta+W,Tinjauan\n"
            "[lain]\nKrohnkiteMilikLain=1\n")
        items = self.items(["kglobalshortcutsrc", ["kwin"], "Krohnkite*", None], ["kglobalshortcutsrc", ["kwin"], "karousel-*", None],
                           ["kwinrc", ["Script-karousel"], "*", None])
        self.assertEqual([c.item.key for c in kde.diff(items)], ["KrohnkiteFocusLeft", "karousel-column-move-end"])
        self.apply(items)
        self.assertEqual((self.config / "kglobalshortcutsrc").read_text(), "[kwin]\nOverview=Meta+W,Meta+W,Tinjauan\n\n[lain]\nKrohnkiteMilikLain=1\n")

    def test_star_survives_sync(self):
        self.items(["kwinrc", ["Script-x"], "*", None])
        (self.config / "kwinrc").write_text("[Script-x]\na=1\n")
        changes, text = kde.collect(self.json, self.home)
        self.assertEqual(changes, [])
        self.assertEqual(json.loads(text), json.loads(self.json.read_text()))

    def test_no_tiling_left_in_the_repo(self):
        rows = json.loads((ROOT / "layout/kde.json").read_text())
        for r in rows:
            if "krohnkite" in str(r).lower() or "karousel" in str(r).lower():
                self.assertIn(r["value"], (None, "false"), r)
        self.assertFalse([l for l in (ROOT / "packages/inti.txt").read_text().splitlines() if "krohnkite" in l or "karousel" in l])
        for name in ("home/.local/bin", "home/.local/share/plasma/plasmoids", "home/.local/share/applications"):
            for f in (ROOT / name).rglob("*"):
                if f.suffix in (".py", ".sh", ".qml", ".json", ".desktop", ".js"):
                    self.assertNotRegex(f.read_text().lower(), "krohnkite|karousel|toggle_tiling|tiling_toggle", f)


class KeyTest(unittest.TestCase):
    def test_key_codes(self):
        self.assertEqual(shortcuts.codes("Ctrl+Alt+T"), [0x0C000054])
        self.assertEqual(shortcuts.codes("Meta+Shift+M"), [0x1200004D])
        self.assertEqual(shortcuts.codes("Alt+Space\tMeta+P"), [0x08000020, 0x10000050])
        self.assertEqual(shortcuts.codes("none"), [])
        with self.assertRaises(kde.ChinoError):
            shortcuts.codes("Meta+Entah")

    def test_repo_shortcuts_are_free_and_known(self):
        """Tidak ada dua hal di repo yang meminta tombol yang sama, dan setiap pintasan punya filenya."""
        rows = [r for r in json.loads((ROOT / "layout/kde.json").read_text())
                if r["file"] == "kglobalshortcutsrc" and r["value"] and r["group"][0] == "services"]
        keys = [code for r in rows for code in shortcuts.codes(r["value"])]
        self.assertEqual(len(keys), len(set(keys)))
        for r in (r for r in rows if r["value"] != "none"):  # yang dimatikan boleh tidak terpasang
            places = (ROOT / "home/.local/share/applications", Path("/usr/share/applications"), Path("/usr/share/kglobalaccel"))
            self.assertTrue(any((p / r["group"][1]).is_file() for p in places), r["group"][1])


@unittest.skipUnless(plasma_session.available() and shutil.which("busctl"), "butuh Plasma")
class LiveShortcutTest(unittest.TestCase):
    def test_shortcuts_change_in_a_running_session(self):
        def prepare(home):
            (home / ".config/kglobalshortcutsrc").write_text("[kwin]\nKrohnkiteFocusRight=Meta+J,none,Krohnkite: Focus Right\n")
            apps = home / ".local/share/applications"
            apps.mkdir(parents=True)
            (apps / "org.kde.konsole.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Konsole\nExec=true\nX-KDE-Shortcuts=Ctrl+Alt+T\n")
            for name in ("uji-turun", "uji-lain"):
                (apps / f"{name}.desktop").write_text(
                    f"[Desktop Entry]\nType=Application\nName={name}\nExec=touch {home}/{name}\n")
        with plasma_session.PlasmaSession(prepare=prepare) as s:
            rows = [("kwin", "Krohnkite*", None), ("org.kde.konsole.desktop", "_launch", "none"),
                    ("uji-turun.desktop", "_launch", "Ctrl+Alt+T"), ("uji-lain.desktop", "_launch", "Meta+Shift+M")]
            path = s.home / "kde.json"
            path.write_text(json.dumps([{"file": "kglobalshortcutsrc", "group": [g] if g == "kwin" else ["services", g], "key": k, "value": v}
                                        for g, k, v in rows]))
            with mock.patch.dict(os.environ, s.env):
                changes = kde.diff(kde.load(path, s.home))
                self.assertEqual(len(changes), 4)
                kde.apply(changes, s.home / "cadangan", s.home)
                shortcuts.push(changes)
                for key, owner in (("Ctrl+Alt+T", ["uji-turun.desktop"]), ("Meta+Shift+M", ["uji-lain.desktop"]), ("Meta+J", [])):
                    self.assertEqual(shortcuts.owners(key), owner, key)
                time.sleep(2)  # layanan pintasan menulis ulang filenya
                self.assertEqual(kde.diff(kde.load(path, s.home)), [])
                subprocess.run(["qdbus6", "org.kde.kglobalaccel", "/component/uji_turun_desktop",
                                "org.kde.kglobalaccel.Component.invokeShortcut", "_launch"], capture_output=True, timeout=10)
                end = time.monotonic() + 8
                while time.monotonic() < end and not (s.home / "uji-turun").exists():
                    time.sleep(0.2)
            self.assertTrue((s.home / "uji-turun").exists(), s.output()[-1500:])

    def test_without_a_session_nothing_happens(self):
        with mock.patch.dict(os.environ, {"DBUS_SESSION_BUS_ADDRESS": "unix:path=/tidak/ada"}):
            shortcuts.push([kde.KdeChange(kde.Item("kglobalshortcutsrc", ("services", "a.desktop"), "_launch", "Meta+Y"), None)])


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
