"""Susunan panel dan widget: aturan di file sementara, lalu dibuktikan di sesi Plasma terpisah."""
import json
import re
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from chinolib import layout
from tests import plasma_session

ROOT = Path(__file__).resolve().parent.parent
REPO_LAYOUT = ROOT / "layout/plasma.json"

APPLETS = r"""[ActionPlugins][0]
RightButton;NoModifier=org.kde.contextmenu

[Containments][1]
ItemGeometries-1920x1080=Applet-5:1,2,3,4,0;Applet-6:9,9,9,9,0;
ItemGeometriesHorizontal=Applet-5:16,32,320,160,0;Applet-6:400,32,200,200,0;
activityId=aktivitas-1
formfactor=0
immutability=1
lastScreen=0
location=0
plugin=org.kde.plasma.folder
wallpaperplugin=luisbocanegra.smart.video.wallpaper.reborn

[Containments][1][Wallpaper][luisbocanegra.smart.video.wallpaper.reborn][General]
LastVideoPosition=50
VideoUrls=[{"filename": "file://@HOME@/a.mp4"}]

[Containments][1][Applets][5]
immutability=1
plugin=org.s1dd1.plaintop

[Containments][1][Applets][5][Configuration][General]
blocksJson=[{"id": "cpu", "teks": "a\\nb"}]

[Containments][1][Applets][6]
immutability=1
plugin=local.chino.glassnote

[Containments][1][Applets][6][Configuration]
popupHeight=400

[Containments][1][Applets][6][Configuration][General]
accentColor=#b4befe
noteText=rahasia saya
lastPreset=/tmp/preset
title=Catatan

[Containments][29]
activityId=
formfactor=2
immutability=1
lastScreen=0
location=4
plugin=org.kde.panel
wallpaperplugin=org.kde.image

[Containments][29][Applets][30]
immutability=1
plugin=org.kde.plasma.icontasks

[Containments][29][Applets][30][Configuration][General]
launchers=applications:kitty.desktop,preferred://filemanager

[Containments][29][Applets][31]
immutability=1
plugin=org.kde.plasma.systemtray

[Containments][29][Applets][31][Applets][32]
immutability=1
plugin=org.kde.plasma.vault

[Containments][29][General]
AppletOrder=31;30
"""
VIEWS = """[PlasmaViews][Panel 29]
floating=1
panelLengthMode=1
shell=org.kde.plasma.desktop

[PlasmaViews][Panel 29][Defaults]
thickness=56
"""
FRESH = """[Containments][1]
activityId=aktivitas-baru
formfactor=0
immutability=1
lastScreen=0
location=0
plugin=org.kde.plasma.folder
wallpaperplugin=org.kde.image

[Containments][2]
activityId=
formfactor=2
immutability=1
lastScreen=0
location=4
plugin=org.kde.panel

[Containments][2][Applets][3]
immutability=1
plugin=org.kde.plasma.kickoff

[Containments][2][General]
AppletOrder=3
"""


class LayoutTest(unittest.TestCase):
    def setUp(self):
        self.home = self.new_home(APPLETS, VIEWS)

    def new_home(self, applets, views=""):
        home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, home)
        (home / ".config").mkdir()
        (home / ".config" / layout.APPLETS).write_text(applets.replace("@HOME@", str(home)))
        (home / ".config" / layout.VIEWS).write_text(views)
        return home

    def text(self, home, name=layout.APPLETS):
        return (home / ".config" / name).read_text()

    def test_export_has_no_ids_or_private_text(self):
        data = layout.export(self.home)
        text = json.dumps(data)
        for word in ("rahasia", "noteText", "popupHeight", "LastVideo", "lastPreset", "Applet-", "accentColor", str(self.home), "aktivitas"):
            self.assertNotIn(word, text)
        self.assertIn("@HOME@/a.mp4", text)
        self.assertEqual([w["plugin"] for w in data["panels"][0]["widgets"]],
                         ["org.kde.plasma.systemtray", "org.kde.plasma.icontasks"])
        self.assertEqual(data["desktops"][0]["widgets"][0]["geometry"], [16, 32, 320, 160])

    def test_no_change_leaves_file_identical(self):
        before = self.text(self.home)
        plan = layout.plan(layout.export(self.home), self.home)
        self.assertEqual(plan.messages, [])
        self.assertFalse(plan.changed)
        self.assertEqual(plan.applets_text, before)

    def test_reset_on_fresh_home_matches_json(self):
        data, fresh = layout.export(self.home), self.new_home(FRESH)
        layout.apply(data, fresh, fresh / "cadangan", reset=True)
        self.assertEqual(layout.export(fresh), data)
        text = self.text(fresh)
        self.assertNotIn("kickoff", text)
        self.assertEqual(text.count("activityId=aktivitas-baru"), 1)
        self.assertIn(r'blocksJson=[{"id": "cpu", "teks": "a\\nb"}]', text)
        self.assertIn("launchers=applications:kitty.desktop,preferred://filemanager", text)
        self.assertIn("kickoff", (fresh / "cadangan/.config" / layout.APPLETS).read_text())

    def test_apply_twice_changes_nothing(self):
        data, fresh = layout.export(self.home), self.new_home(FRESH)
        layout.apply(data, fresh, fresh / "cadangan")
        self.assertFalse(layout.plan(data, fresh).changed)

    def test_user_widget_kept(self):
        data, fresh = layout.export(self.home), self.new_home(FRESH)
        messages = layout.apply(data, fresh, fresh / "cadangan")
        self.assertIn("[Containments][2][Applets][3]\nimmutability=1\nplugin=org.kde.plasma.kickoff", self.text(fresh))
        self.assertTrue(any("kickoff" in m and "dibiarkan" in m for m in messages), messages)
        self.assertEqual(self.text(fresh).count("plugin=org.kde.plasma.icontasks"), 1)

    def test_same_kind_of_widget_added_by_user_is_not_overwritten(self):
        data = layout.export(self.home)
        path = self.home / ".config" / layout.APPLETS
        mine = ("\n[Containments][29][Applets][90]\nimmutability=1\nplugin=org.kde.plasma.icontasks\n"
                "\n[Containments][29][Applets][90][Configuration][General]\nlaunchers=applications:punyaku.desktop\n")
        path.write_text(self.text(self.home).replace("AppletOrder=31;30", "AppletOrder=90;31;30") + mine)
        self.assertFalse(layout.plan(data, self.home).changed)
        # Isi repo berubah: yang paling mirip yang diperbarui, bukan milik pengguna.
        data["panels"][0]["widgets"][1]["config"]["General"]["showOnlyCurrentScreen"] = "true"
        layout.apply(data, self.home, self.home / "cadangan")
        ini = layout.Ini.parse(self.text(self.home))
        group = ("Containments", "29", "Applets", "%s", "Configuration", "General")
        self.assertEqual(ini[tuple(x % "90" if "%" in x else x for x in group)], {"launchers": "applications:punyaku.desktop"})
        self.assertEqual(ini[tuple(x % "30" if "%" in x else x for x in group)]["showOnlyCurrentScreen"], "true")

    def test_unusual_line_separators_in_note(self):
        path = self.home / ".config" / layout.APPLETS
        path.write_text(self.text(self.home).replace("rahasia saya", "satu\u2028dua\x85tiga"))
        data = layout.export(self.home)
        data["desktops"][0]["widgets"][0]["geometry"] = [0, 0, 160, 160]
        layout.apply(data, self.home, self.home / "cadangan")
        self.assertIn("noteText=satu\u2028dua\x85tiga\n", self.text(self.home))

    def test_note_text_survives_reset(self):
        data = layout.export(self.home)
        data["desktops"][0]["widgets"][1]["geometry"] = [1, 2, 300, 400]
        layout.apply(data, self.home, self.home / "cadangan", reset=True)
        text = self.text(self.home)
        self.assertIn("noteText=rahasia saya", text)
        self.assertIn("ItemGeometriesHorizontal=Applet-5:16,32,320,160,0;Applet-6:1,2,300,400,0;", text)
        self.assertIn("ItemGeometries-1920x1080=Applet-5:1,2,3,4,0;Applet-6:1,2,300,400,0;", text)

    def test_second_screen_written_even_if_never_seen(self):
        data, fresh = layout.export(self.home), self.new_home(FRESH)
        data["desktops"].append({**data["desktops"][0], "screen": 1})
        messages = layout.apply(data, fresh, fresh / "cadangan", reset=True)
        self.assertEqual(layout.export(fresh), data)
        self.assertEqual(self.text(fresh).count("activityId=aktivitas-baru"), 2)
        self.assertTrue(any("layar 2" in m and "terhubung" in m for m in messages), messages)

    def test_costume_chosen_by_user_survives_apply(self):
        data, home = json.loads(REPO_LAYOUT.read_text()), self.new_home(APPLETS)
        layout.apply(data, home, home / "cadangan", reset=True)
        ini = layout.Ini.parse(self.text(home))
        mascot = next(g for g, kv in ini.items() if kv.get("plugin") == "local.chino.mascot") + ("Configuration", "General")
        self.assertEqual(ini[mascot]["costumeIndex"], "2")  # pemasangan baru tetap mendapat kostum awal
        ini[mascot].update(costumeIndex="5", costumeDay="20810", costumeStyle="2")
        (home / ".config" / layout.APPLETS).write_text(ini.dump())
        self.assertNotIn("costumeDay", json.dumps(layout.export(home)))
        for reset in (False, True):
            plan = layout.plan(data, home, reset=reset)
            self.assertEqual([m for m in plan.messages if "mascot" in m], [])
            after = layout.Ini.parse(plan.applets_text)[mascot]
            self.assertEqual((after["costumeIndex"], after["costumeDay"], after["costumeStyle"]), ("5", "20810", "2"))

    def test_collection_pictures_stay_out_of_repo_and_survive_apply(self):
        data = json.loads(REPO_LAYOUT.read_text())
        home = self.new_home(APPLETS)
        layout.apply(data, home, home / "cadangan", reset=True)
        ini = layout.Ini.parse(self.text(home))
        own = f"file://{home}/Pictures/Koleksi-Chino/rahasia.png"
        card = next(g for g, kv in ini.items() if kv.get("plugin") == "local.chino.photocard") + ("Configuration", "General")
        ini[card]["imagePaths"] = own + ";" + ini[card]["imagePaths"]
        desk = next(g for g, kv in ini.items() if "wallpaperplugin" in kv)
        before = next(d for d in data["desktops"] if d["screen"] == int(ini[desk]["lastScreen"]))["wallpaper"]
        ini[desk]["wallpaperplugin"] = "org.kde.image"
        ini[desk + ("Wallpaper", "org.kde.image", "General")] = {"Image": own, "FillMode": "1", "Blur": "true"}
        (home / ".config" / layout.APPLETS).write_text(ini.dump())
        self.assertNotIn("Koleksi-Chino", json.dumps(layout.export(home)))
        # Yang disimpan ke repo adalah wallpaper sebelum gambar koleksi dipasang.
        for old, want in (({"plugin": before["plugin"]}, before), ({"plugin": "org.kde.image", "Image": "file:///x.png", "FillMode": "2", "Blur": "false"},
                                                                {"plugin": "org.kde.image", "config": {"General": {"FillMode": "2"}}})):
            note = home / ".local/state/chino/wallpaper-lama.json"
            note.parent.mkdir(parents=True, exist_ok=True)
            note.write_text(json.dumps({desk[1]: {"id": int(desk[1]), "Image": "", "FillMode": "2", "Blur": "false", **old}}))
            screen = next(d for d in layout.export(home)["desktops"] if d["screen"] == int(ini[desk]["lastScreen"]))
            self.assertEqual(screen["wallpaper"], want)
        for reset in (False, True):
            result = layout.plan(data, home, reset=reset)
            after = layout.Ini.parse(result.applets_text)
            self.assertTrue(after[card]["imagePaths"].startswith(own + ";"))
            self.assertEqual(after[desk]["wallpaperplugin"], "org.kde.image")
            self.assertEqual([m for m in result.messages if "wallpaper" in m or "photocard" in m], [])

    def test_missing_files_give_clear_error(self):
        home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, home)
        with self.assertRaisesRegex(layout.ChinoError, "login"):
            layout.apply(layout.export(self.home), home, home / "cadangan")

    def test_repo_layout(self):
        data = json.loads(REPO_LAYOUT.read_text())
        self.assertEqual([len(d["widgets"]) for d in data["desktops"]], [8, 2])
        self.assertEqual([(p["screen"], p["location"]) for p in data["panels"]],
                         [(0, "top"), (0, "bottom"), (1, "top"), (1, "bottom")])

    def test_desktop_widgets_line_up(self):
        """48 px dari tepi kiri dan kanan, jarak 16 px, dan pas di kotak 16 px milik Plasma."""
        for desktop in json.loads(REPO_LAYOUT.read_text())["desktops"]:
            rows = {}
            for w in desktop["widgets"]:
                if w["plugin"] != "luisbocanegra.desktop.wallpaper.effects":  # tidak terlihat
                    x, y, width, height = w["geometry"]
                    self.assertEqual([v % 16 for v in w["geometry"]], [0] * 4, w["plugin"])
                    side = "kiri" if x < 480 else "kanan" if x + width > 1440 else "tengah"
                    rows.setdefault(side, {}).setdefault((y, y + height), []).append((x, x + width))
            left, right = (sorted(rows.get(k, {}).items()) for k in ("kiri", "kanan"))
            self.assertGreaterEqual(len(left), 2)
            for column in (left, right):
                for (upper, _), (lower, _) in zip(column, column[1:]):
                    self.assertEqual(lower[0] - upper[1], 16, (desktop["screen"], upper, lower))
            self.assertEqual({min(spans)[0] for _, spans in left}, {48})
            self.assertEqual(len({max(spans)[1] for _, spans in left}), 1, left)
            if right:
                self.assertEqual({max(spans)[1] for _, spans in right}, {1920 - 48})
            for _, spans in left:
                for one, two in zip(sorted(spans), sorted(spans)[1:]):
                    self.assertEqual(two[0] - one[1], 16)

    def test_statistics_use_the_chosen_colors(self):
        """colorMode yang tidak dikenal plaintop diam-diam memakai mode otomatis, yang memucatkan teks."""
        source = ROOT / "home/.local/share/plasma/plasmoids/org.s1dd1.plaintop/contents/ui/AdaptiveColors.js"
        modes = set(re.findall(r'id: "(\w+)"', source.read_text()))
        (config,) = [w["config"]["General"] for d in json.loads(REPO_LAYOUT.read_text())["desktops"]
                     for w in d["widgets"] if w["plugin"] == "org.s1dd1.plaintop"]
        self.assertIn(config["colorMode"], modes)
        self.assertEqual(config["colorMode"], "static")

    def test_panels_read_their_preset_from_file(self):
        """Panel atas bersudut siku saat menempel. Path mengikuti home pengguna."""
        base = "@HOME@/.config/panel-colorizer/presets/Catppuccin-Chino-"
        want = {"top": {"enabled": True, "floating": base + "TopBar", "normal": base + "TopBar-Menempel"},
                "bottom": {"enabled": True, "normal": base + "Dock"}}
        for panel in json.loads(REPO_LAYOUT.read_text())["panels"]:
            for w in panel["widgets"]:
                if w["plugin"] == "luisbocanegra.panel.colorizer":
                    self.assertEqual(json.loads(w["config"]["General"]["presetAutoloading"]), want[panel["location"]])
                    self.assertNotIn("lastPreset", w["config"]["General"])  # berganti setiap jendela dimaksimalkan
        for path in {v for p in want.values() for v in p.values() if v is not True}:
            self.assertTrue((ROOT / path.replace("@HOME@", "home") / "settings.json").is_file(), path)


@unittest.skipUnless(plasma_session.available(), "butuh Plasma")
class LayoutPlasmaTest(unittest.TestCase):
    """Plasma asli membaca susunan dari repo dan tidak mengubahnya."""

    def check(self, outputs):
        data = json.loads(REPO_LAYOUT.read_text())

        def prepare(home):
            shutil.copytree(ROOT / "home/.local/share/plasma", home / ".local/share/plasma")

        with plasma_session.PlasmaSession(outputs=outputs, prepare=prepare) as s:
            time.sleep(1)
            messages = layout.apply(data, s.home, s.home / "cadangan", reset=True, stop=s.stop_shell, start=s.start_shell)
            time.sleep(3)
            shown = s.script("""var n = 0; desktops().forEach(function(d) { n += d.widgets().length });
                                print(n + ' ' + panels().length)""").split()
            s.restart_shell()
            time.sleep(2)
            s.stop_shell()
            self.maxDiff = None
            result = layout.export(s.home)
            again = layout.plan(data, s.home).messages
        self.assertEqual([m for m in again if m.startswith(("tambah", "hapus"))], [])
        # Plasma boleh menggeser widget satu kotak grid supaya tidak menabrak panel. Selain itu harus persis.
        for a, b in zip(result["desktops"], data["desktops"]):
            for x, y in zip(a["widgets"], b["widgets"]):
                got, want = x.pop("geometry"), y.pop("geometry")
                self.assertTrue(all(abs(i - j) <= 16 for i, j in zip(got, want)), (x["plugin"], got, want))
        self.assertEqual(result, data)
        return shown, messages

    def test_two_screens(self):
        shown, _ = self.check(2)
        self.assertEqual(shown, ["10", "4"])

    def test_one_screen_keeps_second_for_later(self):
        _, messages = self.check(1)
        self.assertTrue(any("layar 2" in m for m in messages))


if __name__ == "__main__":
    unittest.main()
