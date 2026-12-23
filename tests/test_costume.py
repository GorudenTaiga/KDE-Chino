"""Kostum maskot: tetap, tiap hari, atau ikut mode kerja."""
import os
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASCOT = ROOT / "home/.local/share/plasma/plasmoids/local.chino.mascot/contents"
RUNNER = Path("/usr/lib/qt6/bin/qmltestrunner")
NS = {"k": "http://www.kde.org/standards/kcfg/1.0"}


@unittest.skipUnless(RUNNER.exists(), "butuh qmltestrunner")
class CostumeTest(unittest.TestCase):
    def run_qml(self, functions):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tst_uji.qml"
            path.write_text(f'''import QtQuick
import QtTest
import "file://{MASCOT}/ui"
Item {{
    Costume {{ id: c; count: 8; onSave: (index, day) => {{ base = index; pickedDay = day }} }}
    SignalSpy {{ id: saved; target: c; signalName: "save" }}
    TestCase {{ name: "Kostum"
        function init() {{ c.style = Costume.Daily; c.base = 2; c.pickedDay = 0; c.workMode = ""; c.day = 20000; saved.clear() }}
{functions}
    }}
}}''')
            r = subprocess.run([RUNNER, "-input", path], capture_output=True, text=True, timeout=40,
                               env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"})
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertNotIn("QWARN", r.stdout)

    def test_fixed(self):
        self.run_qml("""
        function test_never_changes() {
            c.style = Costume.Fixed
            c.day += 3; c.workMode = "gaming"
            compare(c.index, 2)
            c.choose(5); compare(c.index, 5)
            c.day += 1; compare(c.index, 5)
        }""")

    def test_daily(self):
        self.run_qml("""
        function test_same_day_same_costume_and_all_take_a_turn() {
            const seen = new Set()
            for (let i = 0; i < 8; i++) { seen.add(c.index); compare(c.index, c.index); c.day += 1 }
            compare(seen.size, 8)
        }
        function test_two_screens_differ() {
            const first = c.index
            c.base = 1
            verify(c.index !== first)
        }
        function test_choice_wins_until_tomorrow() {
            c.choose(6); compare(c.index, 6); compare(saved.count, 1)
            c.workMode = "fokus"; compare(c.index, 6)
            c.day += 1; verify(c.index !== 6)
        }
        function test_clock_set_back() {
            c.choose(1); c.day -= 11
            verify(c.index >= 0 && c.index < 8)
        }
        function test_broken_setting() {
            c.base = -3; verify(c.index >= 0 && c.index < 8)
            c.base = 99; verify(c.index >= 0 && c.index < 8)
        }""")

    def test_work_mode(self):
        self.run_qml("""
        function test_mode_changes_costume_and_biasa_returns_it() {
            c.style = Costume.WorkMode
            compare(c.index, 2)
            const seen = new Set([2])
            for (const mode of ["fokus", "ngoding", "gaming", "hemat"]) { c.workMode = mode; seen.add(c.index) }
            compare(seen.size, 5)
            c.workMode = "biasa"; compare(c.index, 2)
            c.day += 1; compare(c.index, 2)
        }
        function test_always_different_from_the_usual_one() {
            c.style = Costume.WorkMode
            for (let base = 0; base < 8; base++) {
                c.base = base
                for (const mode of ["fokus", "ngoding", "gaming", "hemat"]) { c.workMode = mode; verify(c.index !== base, mode + " " + base) }
            }
        }
        function test_choice_wins_until_the_mode_changes() {
            c.style = Costume.WorkMode
            c.workMode = "fokus"; const usual = c.index
            c.choose(7); compare(c.index, 7); compare(saved.count, 0)
            c.workMode = "biasa"; compare(c.index, 2)
            c.workMode = "fokus"; compare(c.index, usual)
        }
        function test_unknown_mode_is_biasa() {
            c.style = Costume.WorkMode
            c.workMode = "aneh"; compare(c.index, 2)
        }""")

    def test_settings(self):
        entries = {e.get("name"): e.find("k:default", NS).text for e in ET.parse(MASCOT / "config/main.xml").findall(".//k:entry", NS)}
        self.assertEqual(entries["costumeStyle"], "1")  # tiap hari
        page = (MASCOT / "ui/configGeneral.qml").read_text()
        for text in ("cfg_costumeStyle", "cfg_costumeDay", '"Tetap"', '"Tiap hari"', '"Ikut mode kerja"'):
            self.assertIn(text, page)
        main = (MASCOT / "ui/main.qml").read_text()
        names = re.findall(r'name: "([^"]+)", file: "([^"]+)", line', main)
        self.assertEqual(len(names), 8)
        for _, file in names:
            self.assertTrue((ROOT / "assets/chino-sprites" / file).is_file(), file)


if __name__ == "__main__":
    unittest.main()
