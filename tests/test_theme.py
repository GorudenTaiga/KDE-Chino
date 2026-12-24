"""chino-theme dijalankan di home sementara dengan program desktop palsu."""
import os
import shutil
import subprocess
import tempfile
import unittest
import json
import xml.etree.ElementTree as ET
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

    def preset(self, name, home=None):
        base = home / ".config" if home else ROOT / "home/.config"
        return json.loads((base / f"panel-colorizer/presets/Catppuccin-Chino-{name}/settings.json").read_text())

    def test_attached_panel_differs_only_in_corners(self):
        """Saat ada jendela maksimal panel menempel ke tepi. Sudut bulat akan memperlihatkan wallpaper."""
        self.install()
        for mode in ("latte", "mocha"):
            self.theme(mode)
            floating, attached = self.preset("TopBar", self.home), self.preset("TopBar-Menempel", self.home)
            corners = attached["globalSettings"]["panel"]["normal"].pop("radius")["corner"]
            floating["globalSettings"]["panel"]["normal"].pop("radius")
            self.assertEqual(set(corners.values()), {0})
            self.assertEqual(attached, floating, mode)

    def test_update_recolors_installed_panels(self):
        """Pembaruan mempertahankan warna panel yang terpasang, jadi warna baru harus ditulis lagi sesuai tema."""
        palette = json.loads((ROOT / "theme/palette.json").read_text())
        for mode in ("mocha", "latte"):
            self.install()
            self.theme(mode)
            for name in ("TopBar", "Dock"):
                path = self.home / f".config/panel-colorizer/presets/Catppuccin-Chino-{name}/settings.json"
                old = json.loads(path.read_text())
                old["globalSettings"]["panel"]["normal"]["backgroundColor"]["alpha"] = 0.5
                path.write_text(json.dumps(old, indent=2))
            shutil.rmtree(self.home / ".config/panel-colorizer/presets/Catppuccin-Chino-TopBar-Menempel")
            r = subprocess.run(["python3", ROOT / "chino", "apply", "--yes", "--only", "files"], env=self.env,
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for name in ("TopBar", "TopBar-Menempel", "Dock"):
                color = self.preset(name, self.home)["globalSettings"]["panel"]["normal"]["backgroundColor"]
                self.assertEqual((color["custom"], color["alpha"]), (palette[mode]["panel_bg"], palette[mode]["panel_alpha"]), (mode, name))

    @unittest.skipUnless(shutil.which("qml6"), "butuh qml6")
    def test_theme_switch_keeps_attached_panel_square(self):
        self.install()
        script = self.tmp / "script.js"
        (self.fake / "qdbus6").write_text(f"#!/bin/sh\nfor a; do :; done\nprintf %s \"$a\" > '{script}'\n")
        self.theme("latte")
        now = json.dumps({"panel": {"normal": {"radius": {"corner": {"topLeft": 0}}}}})
        page = self.tmp / "uji.qml"
        page.write_text("""import QtQuick
Item { Component.onCompleted: {
    var saved = {globalSettings: %s}
    var w = {type: "luisbocanegra.panel.colorizer", readConfig: k => saved[k], writeConfig: (k, v) => { saved[k] = v }}
    new Function("panels", "desktops", %s)(() => [{location: "top", widgets: () => [w]}], () => [])
    var n = JSON.parse(saved.globalSettings).panel.normal
    console.warn("HASIL " + n.radius.corner.topLeft + " " + n.backgroundColor.custom)
    Qt.exit(0) } }""" % (json.dumps(now), json.dumps(script.read_text())))
        r = subprocess.run(["qml6", page], env={**self.env, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"},
                           capture_output=True, text=True, timeout=20)
        self.assertIn("HASIL 0 #eff1f5", r.stderr)

    @unittest.skipUnless(shutil.which("qml6"), "butuh qml6")
    def test_theme_switch_keeps_collection_wallpaper(self):
        self.install()
        script = self.tmp / "script.js"
        (self.fake / "qdbus6").write_text(f"#!/bin/sh\nfor a; do :; done\nprintf %s \"$a\" > '{script}'\n")
        self.theme("latte")
        page = self.tmp / "uji.qml"
        page.write_text("""import QtQuick
Item { Component.onCompleted: {
    const ds = ["file:///home/x/Pictures/Koleksi-Chino/a.png", "file:///usr/lama.png"].map(f => ({ saved: f, wallpaperPlugin: "org.kde.image", widgets: () => [],
        readConfig: function (k) { return this.saved }, writeConfig: function (k, v) { this.saved = v } }))
    new Function("panels", "desktops", %s)(() => [], () => ds)
    console.warn("HASIL " + (ds[0].saved === "file:///home/x/Pictures/Koleksi-Chino/a.png") + " " + (ds[1].saved !== "file:///usr/lama.png"))
    Qt.exit(0) } }""" % json.dumps(script.read_text()))
        r = subprocess.run(["qml6", page], env={**self.env, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"},
                           capture_output=True, text=True, timeout=20)
        self.assertIn("HASIL true true", r.stderr)

    def test_panel_text_is_readable_over_white_wallpaper(self):
        mocha = json.loads((ROOT / "theme/palette.json").read_text())["mocha"]

        def rgb(color):
            return [int(color[-6:][i:i + 2], 16) for i in (0, 2, 4)]

        def light(channels):
            linear = [c / 255 / 12.92 if c / 255 <= 0.03928 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in channels]
            return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

        blur = {r["key"]: r["value"] for r in json.loads((ROOT / "layout/kde.json").read_text())
                if r["group"] == ["Effect-better-blur-dx"]}
        self.assertEqual(blur.get("ForceContrastParams"), "true")  # tanpa ini Brightness tidak dipakai
        behind = 255 * int(blur["Brightness"]) / 100
        alpha = mocha["panel_alpha"]
        self.assertLess(alpha, 0.7)  # agak transparan
        panel = [alpha * c + (1 - alpha) * behind for c in rgb(mocha["panel_bg"])]
        self.assertGreaterEqual((light(rgb(mocha["glass_text"])) + 0.05) / (light(panel) + 0.05), 4.5)
        for name in ("TopBar", "TopBar-Menempel", "Dock"):
            self.assertEqual(self.preset(name)["globalSettings"]["panel"]["normal"]["backgroundColor"]["alpha"], alpha, name)

    def test_panels_have_no_outlines(self):
        for name in ("TopBar", "TopBar-Menempel", "Dock"):
            settings = self.preset(name)["globalSettings"]
            for part in ("panel", "widgets", "trayWidgets"):
                for state, style in settings[part].items():
                    if isinstance(style, dict) and style.get("enabled"):
                        self.assertFalse(style["border"]["enabled"] or style["borderSecondary"]["enabled"], (name, part, state))

    def test_whole_panel_is_blurred(self):
        """Panel Colorizer tidak memberi blur ke panel kalau ada satu saja widget di dalamnya yang meminta blur."""
        self.install()
        for mode in ("latte", "mocha"):
            self.theme(mode)
            for name in ("TopBar", "TopBar-Menempel", "Dock"):
                settings = self.preset(name, self.home)["globalSettings"]
                self.assertTrue(settings["panel"]["normal"]["blurBehind"], (mode, name))
                for part in ("widgets", "trayWidgets"):
                    for state, style in settings[part].items():
                        self.assertFalse(isinstance(style, dict) and style.get("enabled") and style["blurBehind"], (mode, name, part, state))

    def test_panel_widgets_light_up_under_the_cursor(self):
        palette = json.loads((ROOT / "theme/palette.json").read_text())
        self.install()
        for mode in ("latte", "mocha"):
            self.theme(mode)
            for part, states in (("widgets", (("normal", False), ("expanded", True))),
                                 ("trayWidgets", (("normal", False), ("hovered", True), ("expanded", True)))):
                for state, filled in states:
                    style = self.preset("TopBar", self.home)["globalSettings"][part][state]
                    self.assertTrue(style["enabled"], (part, state))
                    self.assertEqual(style["backgroundColor"]["enabled"], filled, (part, state))
                    self.assertEqual(style["foregroundColor"]["custom"], palette[mode]["glass_text"], (mode, part, state))
            styles = self.preset("TopBar", self.home)["globalSettings"]["widgets"]
            # Sorotan tidak mepet dengan teks jam, dan isi panel tidak bergeser saat disorot.
            self.assertGreaterEqual(styles["normal"]["margin"]["side"]["left"], 4)
            self.assertEqual(styles["expanded"]["margin"], styles["normal"]["margin"])

    def test_tray_does_not_blink_when_the_cursor_moves(self):
        """Tiap kursor pindah ikon, seluruh area tray dianggap ditinggalkan lalu disentuh lagi.
        Jadi hanya ikonnya yang disorot, dengan transisi."""
        for name in ("TopBar", "TopBar-Menempel"):
            settings = self.preset(name)["globalSettings"]
            self.assertFalse(settings["widgets"]["hovered"]["enabled"], name)
        layout = json.loads((ROOT / "layout/plasma.json").read_text())
        tools = [w["config"]["General"] for p in layout["panels"] if p["location"] == "top"
                 for w in p["widgets"] if w["plugin"] == "luisbocanegra.panel.colorizer"]
        self.assertTrue(tools)
        self.assertEqual({t.get("animatePropertyChanges") for t in tools}, {"true"})

    def test_dock_theme_draws_every_task_state(self):
        """Potongan yang hilang membuat Plasma menggambar penanda yang bolong."""
        names = [r["value"] for r in json.loads((ROOT / "layout/kde.json").read_text()) if r["file"] == "plasmarc"]
        self.assertEqual(names, ["chino"])
        theme = ROOT / "home/.local/share/plasma/desktoptheme/chino"
        self.assertEqual(json.loads((theme / "metadata.json").read_text())["KPlugin"]["Id"], "chino")
        ids = {e.get("id") for e in ET.parse(theme / "widgets/tasks.svg").iter()}
        for state in ("normal", "minimized", "focus", "hover", "attention", "progress"):
            for piece in ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright"):
                self.assertIn(f"{state}-{piece}", ids)

    THEME = ROOT / "home/.local/share/plasma/desktoptheme/chino"

    def surface(self, path):
        """Kepekatan isi, dan apakah bentuknya membulat 12 piksel tanpa garis tepi."""
        root = ET.parse(self.THEME / path).getroot()
        ids = {e.get("id"): e for e in root.iter() if e.get("id")}
        for prefix in ("", "mask-", "shadow-"):
            for piece in ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright"):
                if (prefix, piece) != ("shadow-", "center"):
                    self.assertIn(prefix + piece, ids, path)
        self.assertFalse([e for e in root.iter() if e.get("stroke")], path)
        self.assertRegex(ids["topleft"].find(".//{*}path").get("d"), r"A12 12 ", path)
        alphas = {float(e.get("fill-opacity", 1)) for name in ("center", "top", "topleft") for e in ids[name].iter() if e.get("class")}
        self.assertEqual(len(alphas), 1, path)
        return alphas.pop()

    def test_popups_are_translucent_only_with_blur(self):
        """Plasma memakai folder translucent hanya saat blur menyala; tanpa blur teksnya harus tetap terbaca."""
        for name in ("dialogs/background.svg", "widgets/tooltip.svg"):
            self.assertEqual(self.surface(f"translucent/{name}"), 0.8)
            self.assertGreaterEqual(self.surface(name), 0.96)
            self.assertGreaterEqual(self.surface(f"solid/{name}"), 0.96)

    def test_popup_text_is_readable_over_white_and_black(self):
        def light(channels):
            linear = [c / 255 / 12.92 if c / 255 <= 0.03928 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in channels]
            return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

        mocha = json.loads((ROOT / "theme/palette.json").read_text())["mocha"]
        rgb = {k: [int(mocha[k][-6:][i:i + 2], 16) for i in (0, 2, 4)] for k in ("panel_bg", "glass_text", "glass_subtext")}
        bright = {r["key"]: r["value"] for r in json.loads((ROOT / "layout/kde.json").read_text())}["Brightness"]
        for path, behind in (("translucent/dialogs/background.svg", 255 * int(bright) / 100), ("dialogs/background.svg", 255)):
            alpha = self.surface(path)
            for level in (0, behind):
                back = light([alpha * c + (1 - alpha) * level for c in rgb["panel_bg"]])
                for text in ("glass_text", "glass_subtext"):
                    front = light(rgb[text])
                    self.assertGreaterEqual((max(front, back) + 0.05) / (min(front, back) + 0.05), 4.5, (path, level, text))

    def test_widget_popups_have_one_background(self):
        """Warna sendiri di atas latar popup Plasma terlihat sebagai kotak ganda."""
        for name in ("ai", "devdock", "pomodoro", "sholat", "catatan", "suhu"):
            text = (ROOT / f"home/.local/share/plasma/plasmoids/local.chino.{name}/contents/ui/main.qml").read_text()
            popup = text[text.index("    fullRepresentation: Rectangle {"):][:900]
            self.assertIn('color: Plasmoid.formFactor === PlasmaCore.Types.Planar ? root.bgColor : "transparent"', popup, name)

    def test_palettes_have_same_keys(self):
        palette = json.loads((ROOT / "theme/palette.json").read_text())
        self.assertEqual(set(palette), {"mocha", "latte"})
        self.assertEqual(set(palette["mocha"]), set(palette["latte"]))


if __name__ == "__main__":
    unittest.main()
