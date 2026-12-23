"""Aturan untuk file widget dan script yang dilacak repo."""
import json
import os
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
                    (n.indexOf('local.chino') || /ai|pomodoro|devdock/.test(n) ? p : d).addWidget(n)
                       .writeConfig('scrumEnabled', true) }})""")
            time.sleep(3)
            errors = {line[:300] for line in s.output().splitlines()
                      if "/plasmoids/" in line and ("Error" in line or "is not a type" in line or "error" in line)}
        self.assertEqual(errors, set())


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

    def test_mascot_stops_when_covered(self):
        with ukur_widget.session(ukur_widget.arrangement(lambda n: "mascot" in n)) as s:
            self.assertGreater(self.cpu(s), self.LIMIT)
            window = s.open_window("Maximized")
            self.assertLess(self.cpu(s), self.LIMIT)
            window.terminate()
            self.assertGreater(self.cpu(s), self.LIMIT)

    def test_mascot_moves_while_showing_desktop(self):
        """"Tampilkan desktop" menyembunyikan jendela tanpa meminimalkannya."""
        with ukur_widget.session(ukur_widget.arrangement(lambda n: "mascot" in n)) as s:
            s.open_window("Maximized")
            self.assertLess(self.cpu(s), self.LIMIT)
            s.toggle_show_desktop()
            self.assertGreater(self.cpu(s), self.LIMIT)
            s.toggle_show_desktop()
            self.assertLess(self.cpu(s), self.LIMIT)

    def test_mascot_stops_under_window_with_busy_title(self):
        with ukur_widget.session(ukur_widget.arrangement(lambda n: "mascot" in n)) as s:
            s.open_window("Maximized", busy_title=True)
            self.assertLess(self.cpu(s), self.LIMIT)

    def test_mascot_ignores_window_on_other_screen(self):
        data = ukur_widget.arrangement(lambda n: "mascot" in n, screens=2)
        first, second = data["desktops"]
        first["widgets"], second["widgets"] = [], first["widgets"]
        with ukur_widget.session(data, screens=2) as s:
            s.open_window("FullScreen")
            self.assertGreater(self.cpu(s), self.LIMIT)

    def island(self, playing):
        media = json.dumps({"title": "Uji", "artist": "Uji", "source": "uji", "bus_name": "uji", "speaker": "",
                            "playing": playing})

        def prepare(home):
            (home / ".cache/dynamic-island-media.json").write_text(media)
        return ukur_widget.session(ukur_widget.arrangement(lambda n: "dynamicisland" in n), prepare=prepare)

    def test_island_is_still_when_idle(self):
        with self.island(playing=False) as s:
            self.assertLess(self.cpu(s), self.LIMIT)

    def test_island_moves_with_media(self):
        with self.island(playing=True) as s:
            self.assertGreater(self.cpu(s), self.LIMIT)


if __name__ == "__main__":
    unittest.main()
