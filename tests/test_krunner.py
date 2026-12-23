"""Mode kerja dari KRunner dan dari Meta+Shift+M."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

from tests.test_bridge import HOME, load

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/bin/chino-mode"
CODE = ".local/share/plasma/plasmoids/local.chino.devdock/contents/code"
MODES = ["biasa", "fokus", "ngoding", "gaming", "hemat"]
HELPER = """import json, os, pathlib, sys, time
log = pathlib.Path(os.environ["LOG"])
with log.open("a") as f: f.write("helper " + " ".join(sys.argv[1:]) + "\\n")
time.sleep(float(os.environ.get("LAMA", "0")))
run = pathlib.Path(os.environ["XDG_RUNTIME_DIR"]) / "chino"; run.mkdir(exist_ok=True)
(run / "mode").write_text(sys.argv[2])
gagal = os.environ.get("GAGAL")
print("rusak" if gagal == "json" else json.dumps({"ok": not gagal, "message": "⚠ gagal: layar" if gagal else "Mode"}))
"""


class KRunnerModeTest(unittest.TestCase):
    def setUp(self):
        self.krunner = load("chino_krunner", "chino-krunner-service.py")
        self.calls = []
        self.krunner.subprocess = types.SimpleNamespace(Popen=lambda args, **k: self.calls.append(args))
        self.runner = next(c for c in vars(self.krunner).values() if isinstance(c, type) and hasattr(c, "Run"))

    def found(self, query):
        return [r[0] for r in self.runner.Match(None, query) if r[0].startswith("mode:")]

    def test_name_finds_and_sets_the_mode(self):
        for mode in MODES:
            for query in (mode, mode.upper(), f"mode {mode}"):
                self.assertEqual(self.found(query), [f"mode:{mode}"], query)
            self.calls.clear()
            self.runner.Run(None, f"mode:{mode}", "")
            self.assertEqual(self.calls, [[str(HOME / ".local/bin/chino-mode"), mode]])

    def test_mode_lists_all(self):
        self.assertEqual(self.found("mode"), [f"mode:{m}" for m in MODES])

    def test_other_words_do_not_match(self):
        for query in ("fokuskan jendela", "biasanya", "game", "modern"):
            self.assertEqual(self.found(query), [], query)

    def test_only_known_modes_run(self):
        self.runner.Run(None, "mode:--help; rm", "")
        self.assertEqual(self.calls, [])


class ModeScriptTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        code = self.tmp / "home" / CODE
        code.mkdir(parents=True)
        (code / "devdock-helper.py").write_text(HELPER)
        shutil.copy(ROOT / "home" / CODE / "work_mode.py", code)
        (self.tmp / "bin").mkdir()
        self.log = self.tmp / "log"
        self.log.touch()
        for name in ("busctl", "notify-send"):
            f = self.tmp / "bin" / name
            f.write_text(f'#!/bin/sh\necho "{name} $*" >> "$LOG"\n')
            f.chmod(0o755)
        (self.tmp / "run/chino").mkdir(parents=True)
        self.env = {**os.environ, "HOME": str(self.tmp / "home"), "XDG_RUNTIME_DIR": str(self.tmp / "run"), "LOG": str(self.log),
                    "PATH": f"{self.tmp}/bin:{os.environ['PATH']}", "CHINO_MODE_JEDA": "0.6"}

    def start(self, *args, **env):
        return subprocess.Popen([sys.executable, SCRIPT, *args], env={**self.env, **env}, stderr=subprocess.PIPE, text=True)

    def run_all(self, *procs):
        for p in procs:
            self.assertEqual(p.communicate(timeout=20)[1], "")

    def lines(self, prefix):
        return [l for l in self.log.read_text().splitlines() if l.startswith(prefix)]

    def test_named_mode_is_set_and_shown(self):
        self.run_all(self.start("gaming"))
        self.assertEqual(self.lines("helper"), ["helper mode_set gaming"])
        self.assertIn("Gaming", self.lines("busctl")[0])
        self.assertEqual(self.lines("notify-send"), [])

    def test_next_mode_goes_around(self):
        mode = self.tmp / "run/chino/mode"
        for now, after in zip(MODES, MODES[1:] + MODES[:1]):
            with self.subTest(now=now):
                self.log.write_text("")
                mode.unlink(missing_ok=True) if now == "biasa" else mode.write_text(now)
                self.run_all(self.start("berikut"))
                self.assertEqual(self.lines("helper"), [f"helper mode_set {after}"])

    def wait_for(self, prefix, count):
        deadline = time.time() + 5
        while len(self.lines(prefix)) < count:
            self.assertLess(time.time(), deadline, f"tidak ada {prefix}")
            time.sleep(0.01)

    def press(self, times, **env):
        procs = []
        for n in range(times):
            procs.append(self.start("berikut", **env))
            self.wait_for("busctl", n + 1)
        return procs

    def test_quick_presses_only_run_the_last(self):
        self.run_all(*self.press(3, CHINO_MODE_JEDA="1.5"))
        self.assertEqual(self.lines("helper"), ["helper mode_set gaming"])
        shown = self.lines("busctl")
        self.assertEqual([next(w for w in ("Fokus", "Ngoding", "Gaming") if w in l) for l in shown], ["Fokus", "Ngoding", "Gaming"])
        self.assertEqual(sorted(p.name for p in (self.tmp / "run/chino").iterdir() if p.name != "mode"), ["mode-berikut.lock"])

    def test_press_while_a_mode_is_still_being_set(self):
        first = self.start("fokus", LAMA="2")
        self.wait_for("helper", 1)
        self.run_all(self.start("berikut"), first)
        self.assertEqual(self.lines("helper"), ["helper mode_set fokus", "helper mode_set ngoding"])

    def test_leftover_of_a_dead_press_is_ignored(self):
        (self.tmp / "run/chino/mode-berikut").write_text("hemat 999999999")
        self.run_all(self.start("berikut"))
        self.assertEqual(self.lines("helper"), ["helper mode_set fokus"])

    def test_problems_are_reported_even_when_notifications_are_held(self):
        for kind in ("ya", "json"):
            with self.subTest(kind=kind):
                self.log.write_text("")
                self.run_all(self.start("fokus", GAGAL=kind))
                (line,) = self.lines("notify-send")
                self.assertIn("critical", line)

    def test_unknown_mode_is_refused(self):
        p = self.start("aneh")
        self.assertIn("aneh", p.communicate(timeout=10)[1])
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(self.lines("helper"), [])

    def test_shortcut(self):
        rows = [r for r in json.loads((ROOT / "layout/kde.json").read_text()) if r["group"][-1] == "chino-mode-berikut.desktop"]
        self.assertEqual([(r["key"], r["value"]) for r in rows], [("_launch", "Meta+Shift+M")])
        self.assertIn("Exec=@HOME@/.local/bin/chino-mode berikut\n", (ROOT / "home/.local/share/applications/chino-mode-berikut.desktop").read_text())
        self.assertTrue(os.access(SCRIPT, os.X_OK))


if __name__ == "__main__":
    unittest.main()
