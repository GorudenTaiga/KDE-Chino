"""Aturan untuk file widget dan script yang dilacak repo."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from tests import plasma_session
from tools import ukur_widget

ROOT = Path(__file__).resolve().parent.parent
NS = {"k": "http://www.kde.org/standards/kcfg/1.0"}


def tracked(*patterns):
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z", *patterns], check=True, capture_output=True, text=True)
    return [ROOT / f for f in out.stdout.split("\0") if f and (ROOT / f).is_file()]


class WidgetTest(unittest.TestCase):
    def test_no_hardcoded_home(self):
        home = "/home/" + "gorudentaiga"
        files = tracked("*.qml", "*.py", "*.sh", "*.xml", "*.js", "*.toml", "*.service", "*.desktop")
        self.assertGreater(len(files), 20)
        bad = [str(f.relative_to(ROOT)) for f in files if home in f.read_text(errors="ignore")]
        self.assertEqual(bad, [])

    def test_scrum_flag_declared(self):
        for name in ("local.chino.ai", "local.chino.pomodoro"):
            with self.subTest(widget=name):
                (xml,) = tracked(f"*{name}/contents/config/main.xml")
                entry = ET.parse(xml).find(".//k:entry[@name='scrumEnabled']", NS)
                self.assertIsNotNone(entry)
                self.assertEqual(entry.get("type"), "Bool")
                self.assertEqual(entry.find("k:default", NS).text, "false")
                (qml,) = tracked(f"*{name}/contents/ui/main.qml")
                self.assertIn("configuration.scrumEnabled", qml.read_text())

    def lines(self, pattern, skip=()):
        """(widget, file:baris, angka) untuk setiap angka yang ditulis langsung di QML widget Chino."""
        for f in tracked("*plasmoids/local.chino.*/*.qml"):
            widget = f.relative_to(ROOT / "home/.local/share/plasma/plasmoids").parts[0].removeprefix("local.chino.")
            if widget not in skip and not f.name.startswith("config"):
                # radius milik DropShadow adalah tingkat kabur, bukan sudut
                text = re.sub(r"DropShadow \{[^}]*\}", lambda m: "\n" * m.group().count("\n"), f.read_text())
                for number, line in enumerate(text.splitlines(), 1):
                    for match in re.finditer(pattern, line):
                        for value in re.findall(r"(?<![\w.#\"])\d+(?:\.\d+)?(?![\w\"])", match.group(1)):
                            yield widget, f"{widget}/{f.name}:{number}", float(value)

    def test_hover_buttons_ask_the_right_property(self):
        """HoverHandler memakai `hovered`; `containsMouse` milik MouseArea selalu kosong di sini, jadi tombolnya tidak pernah tampil."""
        bad = []
        for f in tracked("*plasmoids/local.chino.*/*.qml"):
            text = f.read_text()
            for name in re.findall(r"HoverHandler \{\s*id: (\w+)", text):
                bad += [f"{f.name}: {name}"] * text.count(f"{name}.containsMouse")
        self.assertEqual(bad, [])

    def test_wallpaper_video_pauses_on_battery(self):
        data = json.loads((ROOT / "layout/plasma.json").read_text())
        settings = [d["wallpaper"]["config"]["General"] for d in data["desktops"] if "video" in d["wallpaper"]["plugin"]]
        self.assertEqual([s.get("PauseBatteryLevel") for s in settings], ["100"])

    @unittest.skipUnless(Path("/usr/lib/qt6/bin/qmltestrunner").exists(), "butuh qmltestrunner")
    def test_ai_hint_fits_the_smallest_popup(self):
        """Pada lebar minimum 360 px, ruang tulisan di kotak input 198 px."""
        (qml,) = tracked("*local.chino.ai/contents/ui/main.qml")
        hint, size = re.search(r'id: promptInput.*?placeholderText: "([^"]+)".*?font.pixelSize: (\d+)', qml.read_text(), re.S).groups()
        with tempfile.TemporaryDirectory() as tmp:
            test = Path(tmp) / "tst_lebar.qml"
            test.write_text(f'''import QtQuick
import QtTest
TestCase {{ name: "Lebar"
    TextMetrics {{ id: t; font.family: "Nunito"; font.pixelSize: {size}; text: {json.dumps(hint)} }}
    function test_width() {{ verify(t.advanceWidth > 0); verify(t.advanceWidth <= 198, t.advanceWidth) }} }}''')
            r = subprocess.run(["/usr/lib/qt6/bin/qmltestrunner", "-input", test], capture_output=True, text=True,
                               timeout=30, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])

    def test_text_is_large_enough(self):
        found = list(self.lines(r"(?:pixelSize|iconSize):([^;}]*)"))
        self.assertGreater(len(found), 60)
        self.assertEqual([(where, size) for _, where, size in found if size < 12], [])

    def test_borders_are_one_pixel(self):
        """Bingkai foto adalah hiasan, jadi tetap 2 px."""
        found = [(where, width) for widget, where, width in self.lines(r"border\.width:([^;}]*)") if width not in (0, 1)]
        self.assertEqual([f for f in found if "photocard/" not in f[0]], [])

    def test_corners_use_three_sizes(self):
        """12 bingkai, 8 kartu, 6 tombol kecil. Sampai 4 px adalah titik status dan garis."""
        found = self.lines(r"\bradius:([^;}]*)", skip=("photocard",))
        self.assertEqual([(where, r) for _, where, r in found if r > 4 and r not in (6, 8, 12)], [])

    def test_popups_have_no_second_frame(self):
        """Plasma sudah menggambar bingkai popup."""
        for name in ("ai", "devdock", "pomodoro"):
            (qml,) = tracked(f"*local.chino.{name}/contents/ui/main.qml")
            head = re.search(r"fullRepresentation: Rectangle \{(.*?)\n\n", qml.read_text(), re.S).group(1)
            width = re.search(r"border\.width: (.*)", head)
            self.assertIn(width and width.group(1), (None, "imgDropArea.containsDrag ? 1 : 0"), name)

    def test_photo_shadow_is_not_cut(self):
        """Gambar yang dihaluskan harus lebih besar dari bayangannya: offset 4 + kabur 14."""
        (qml,) = tracked("*local.chino.photocard/contents/ui/main.qml")
        text = qml.read_text()
        canvas = re.search(r"id: canvas\n.*?anchors\.margins: -(\d+)", text, re.S)
        frame = re.search(r"id: frame\n.*?anchors\.margins: (\d+)", text, re.S)
        self.assertIsNotNone(canvas)
        self.assertGreaterEqual(int(frame.group(1)), 18)
        self.assertEqual(int(frame.group(1)) - int(canvas.group(1)), 8)  # letak bingkai tidak bergeser

    def test_scrolled_lists_fill_their_width(self):
        """parent.width di dalam ScrollView adalah lebar isinya, sehingga tombol di kanan tidak sejajar."""
        for f in tracked("*plasmoids/local.chino.*/*.qml"):
            for body in re.findall(r"ScrollView \{(.*?)(?:Repeater|ListView)", f.read_text(), re.S):
                self.assertNotIn("width: parent.width", body, f)

    @unittest.skipUnless(plasma_session.available(), "butuh Plasma")
    def test_session_cannot_reach_system_services(self):
        """ksystemstats dan powerdevil di sesi uji pernah mengubah pengaturan NetworkManager dan monitor asli."""
        with plasma_session.PlasmaSession() as s:
            r = subprocess.run(["busctl", "--system", "--no-pager", "list"], env=s.env, capture_output=True, text=True)
        self.assertNotIn("NetworkManager", r.stdout)
        self.assertNotEqual(r.returncode, 0)

    @unittest.skipUnless(plasma_session.available(), "butuh Plasma")
    def test_widgets_load_without_errors(self):
        dirs = [f.parent for f in tracked("*plasmoids/*/metadata.json")]
        self.assertGreater(len(dirs), 5)

        def prepare(home):
            for d in dirs:
                shutil.copytree(d, home / ".local/share/plasma/plasmoids" / d.name)

        with plasma_session.PlasmaSession(prepare=prepare) as s:
            names = json.dumps([d.name for d in dirs])
            s.script(f"""var p = panels()[0], d = desktops()[0];
                {names}.forEach(function(n) {{
                    (n.indexOf('local.chino') || /ai|pomodoro|devdock|catatan|suhu|panduan/.test(n) ? p : d).addWidget(n)
                       .writeConfig('scrumEnabled', true) }})""")
            time.sleep(3)
            errors = {line[:300] for line in s.output().splitlines()
                      if "/plasmoids/" in line and ("Error" in line or "is not a type" in line or "error" in line)}
        self.assertEqual(errors, set())


class PanelButtonTest(unittest.TestCase):
    def test_lights_up_under_the_cursor(self):
        for name in ("devdock", "pomodoro", "ai", "catatan", "suhu", "panduan"):
            text = (ROOT / f"home/.local/share/plasma/plasmoids/local.chino.{name}/contents/ui/main.qml").read_text()
            compact = text[text.index("compactRepresentation:"):text.index("fullRepresentation:")]
            self.assertRegex(compact, r"opacity: \w+\.containsMouse && !root\.expanded \? 0\.12 : 0", name)
            self.assertIn("Behavior on opacity", compact, name)
            self.assertIn("hoverEnabled: true", compact, name)


@unittest.skipUnless(shutil.which("qml6"), "butuh qml6")
class OllamaStarterTest(unittest.TestCase):
    """Teks status di popup AI, dengan bridge palsu yang menjawab saat disuruh."""
    COMPONENT = ROOT / "home/.local/share/plasma/plasmoids/local.chino.ai/contents/ui"

    def run_steps(self, steps):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "uji.qml"
            path.write_text("""import QtQuick
import "file://%s"
Item {
    property var waiting: []
    function reply(i, status, body) { waiting[i]({status: status, responseText: JSON.stringify(body)}) }
    function say(text) { console.log("HASIL " + text) }
    OllamaStarter {
        id: starter
        provider: "ollama"
        request: function(method, path, body, done) { say(method + " " + path); waiting.push(done) }
        onFinished: say("selesai")
    }
    Component.onCompleted: { %s; Qt.exit(0) }
}""" % (self.COMPONENT, "; ".join(steps)))
            env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"}
            r = subprocess.run(["qml6", str(path)], env=env, capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        return [line.split("HASIL ", 1)[1] for line in r.stderr.splitlines() if "HASIL " in line]

    def test_waiting_text_until_started(self):
        self.assertEqual(self.run_steps([
            "starter.start()", "say(starter.status)",
            'reply(0, 200, {ok: true, started: true, error: ""})', 'say("[" + starter.status + "]")',
        ]), ["POST /ollama/start", "Menyalakan Ollama...", "selesai", "[]"])

    def test_refusal_is_shown(self):
        self.assertEqual(self.run_steps([
            "starter.start()", 'reply(0, 200, {ok: false, started: false, error: "Ollama mati"})', "say(starter.status)",
        ]), ["POST /ollama/start", "selesai", "Ollama mati"])

    def test_late_reply_is_ignored_after_switching_provider(self):
        self.assertEqual(self.run_steps([
            "starter.start()", 'starter.provider = "openrouter"', "starter.start()",
            'reply(0, 200, {ok: false, started: false, error: "Ollama mati"})', 'say("[" + starter.status + "]")',
        ]), ["POST /ollama/start", "[]"])


@unittest.skipUnless(plasma_session.available(), "butuh Plasma")
class CpuTest(unittest.TestCase):
    """Widget yang diam tidak boleh terus menggambar. Batasnya longgar: bergerak sekitar 3%, diam 0%."""
    LIMIT = 1.0

    def cpu(self, s):
        time.sleep(1.5)
        return ukur_widget.cpu_percent(s.shell.pid, 3)

    def calm(self, s):
        """Plasma yang masih memuat bisa sibuk sebentar; animasi yang tidak berhenti tetap terukur di setiap percobaan."""
        for _ in range(4):
            used = self.cpu(s)
            if used < self.LIMIT:
                break
        return used

    def test_mascot_stops_when_covered(self):
        with ukur_widget.session(ukur_widget.arrangement(lambda n: "mascot" in n)) as s:
            self.assertGreater(self.cpu(s), self.LIMIT)
            window = s.open_window("Maximized")
            self.assertLess(self.calm(s), self.LIMIT)
            window.terminate()
            self.assertGreater(self.cpu(s), self.LIMIT)

    def test_mascot_moves_while_showing_desktop(self):
        """"Tampilkan desktop" menyembunyikan jendela tanpa meminimalkannya."""
        with ukur_widget.session(ukur_widget.arrangement(lambda n: "mascot" in n)) as s:
            s.open_window("Maximized")
            self.assertLess(self.calm(s), self.LIMIT)
            s.toggle_show_desktop()
            self.assertGreater(self.cpu(s), self.LIMIT)
            s.toggle_show_desktop()
            self.assertLess(self.calm(s), self.LIMIT)

    def test_mascot_stops_under_window_with_busy_title(self):
        with ukur_widget.session(ukur_widget.arrangement(lambda n: "mascot" in n)) as s:
            s.open_window("Maximized", busy_title=True)
            self.assertLess(self.calm(s), self.LIMIT)

    def test_mascot_ignores_window_on_other_screen(self):
        data = ukur_widget.arrangement(lambda n: "mascot" in n, screens=2)
        first, second = data["desktops"]
        first["widgets"], second["widgets"] = [], first["widgets"]
        with ukur_widget.session(data, screens=2) as s:
            s.open_window("FullScreen")
            self.assertGreater(self.cpu(s), self.LIMIT)

    def test_temperature_and_notes_are_light(self):
        with ukur_widget.session(ukur_widget.arrangement(lambda n: n in ("local.chino.suhu", "local.chino.catatan"))) as s:
            self.assertLess(self.calm(s), self.LIMIT)

    def island(self, playing):
        media = json.dumps({"title": "Uji", "artist": "Uji", "source": "uji", "bus_name": "uji", "speaker": "",
                            "playing": playing})

        def prepare(home):
            (home / ".cache/dynamic-island-media.json").write_text(media)
        return ukur_widget.session(ukur_widget.arrangement(lambda n: "dynamicisland" in n), prepare=prepare)

    def test_island_is_still_when_idle(self):
        with self.island(playing=False) as s:
            self.assertLess(self.calm(s), self.LIMIT)

    def test_island_moves_with_media(self):
        with self.island(playing=True) as s:
            self.assertGreater(self.cpu(s), self.LIMIT)


@unittest.skipUnless(plasma_session.available() and shutil.which("kitten"), "butuh Plasma dan Kitty")
class DropDownTerminalTest(unittest.TestCase):
    def test_shows_hides_and_keeps_its_content(self):
        """Terminal turun: selebar layar, sekitar 45% tinggi, di atas jendela, dan shell-nya tidak diganti."""
        command = re.search(r"^Exec=(.+)$", (ROOT / "home/.local/share/applications/chino-kitty-scratchpad.desktop").read_text(), re.M)[1].split()

        def prepare(home):
            shutil.copytree(ROOT / "home/.config/kitty", home / ".config/kitty")
            (home / ".zshrc").write_text("echo mulai >> ~/mulai\n")
        with plasma_session.PlasmaSession(prepare=prepare) as s:
            script = s.tmp / "jendela.js"
            script.write_text('for (const w of workspace.windowList()) if (w.resourceClass == "kitty") '
                              'print("TERMINAL " + w.width + " " + w.height + " " + w.y + " " + (w.layer > 2))')

            def shown():
                seen = len(s.output())
                for args in (("unloadScript", "uji"), ("loadScript", str(script), "uji"), ("start",)):
                    subprocess.run(["qdbus6", "org.kde.KWin", "/Scripting", f"org.kde.kwin.Scripting.{args[0]}", *args[1:]],
                                   env=s.env, capture_output=True, timeout=10)
                time.sleep(0.5)
                return re.findall(r"TERMINAL (\d+) (\d+) (\d+) (\w+)", s.output()[seen:])

            def press(expected):
                s._start(*command)
                end = time.monotonic() + 15
                while time.monotonic() < end and len(found := shown()) != expected:
                    pass
                self.assertEqual(len(found), expected, s.output()[-1500:])
                return found
            s.open_window("Maximized")
            width, height, top, above = press(1)[0]
            self.assertGreater(int(width), 1880)
            self.assertTrue(0.40 < int(height) / 1200 < 0.50, height)
            self.assertLess(int(top), 60)
            self.assertEqual(above, "true")
            press(0)
            press(1)
            self.assertEqual((s.home / "mulai").read_text(), "mulai\n")


if __name__ == "__main__":
    unittest.main()
