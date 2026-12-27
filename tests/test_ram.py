"""Penjaga RAM: siapa yang dijeda, kapan dilanjutkan, dan uji sungguhan dengan cgroup serta KWin asli."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path
from unittest import mock

from tests import plasma_session

BIN = Path(__file__).resolve().parent.parent / "home/.local/bin"
SCRIPT = BIN / "chino-ram-guard.py"
MB = 2 ** 20


def load():
    loader = SourceFileLoader("chino_ram_guard", str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("chino_ram_guard", loader))
    sys.modules["chino_ram_guard"] = module
    with mock.patch.object(sys, "path", [str(BIN), *sys.path]):
        loader.exec_module(module)
    return module


ram = load()


class PlanTest(unittest.TestCase):
    """Chromium sudah lama tersembunyi, Okular baru saja, Kate kecil."""

    def setUp(self):
        self.apps = {name: ram.App(name, [], {i}, size * MB, 0) for i, (name, size) in enumerate(
            {"Chromium": 2000, "Okular": 900, "Kate": 120, "Gimp": 1500}.items(), 10)}
        self.hidden = {"Chromium": 900, "Okular": 60, "Kate": 900, "Gimp": 700}  # detik tersembunyi

    def plan(self, available, swap=80, **more):
        return ram.plan(self.apps, self.hidden, available, swap, **more)

    def test_nothing_happens_with_enough_ram(self):
        self.assertEqual(self.plan(25), ([], []))

    def test_first_only_squeezed(self):
        self.assertEqual(self.plan(18), (["Chromium", "Gimp"], []))

    def test_then_frozen_biggest_first(self):
        self.assertEqual(self.plan(11), ([], ["Chromium", "Gimp"]))

    def test_urgent_shortens_the_wait(self):
        self.hidden["Okular"] = 200
        self.assertNotIn("Okular", self.plan(11)[1])
        self.assertIn("Okular", self.plan(6)[1])

    def test_visible_and_windowless_are_left_alone(self):
        self.hidden["Chromium"] = 0
        del self.hidden["Gimp"]
        self.assertEqual(self.plan(5), ([], []))

    def test_full_swap_freezes_too(self):
        self.assertEqual(self.plan(30, swap=10), ([], ["Chromium", "Gimp"]))

    def test_busy_apps_are_only_squeezed(self):
        self.assertEqual(self.plan(11, busy={"Chromium"}), (["Chromium"], ["Gimp"]))


class BusyTest(unittest.TestCase):
    def app(self, name="Chromium", pids=(10, 11)):
        return ram.App(name, [], set(pids), 900 * MB, 0)

    def test_reasons(self):
        busy = lambda app, **k: ram.busy(app, **{"sounds": set(), "names": set(), "percent": 0.0, "files": lambda p: [], "command": lambda p: "", "keep": set(), **k})
        self.assertFalse(busy(self.app()))
        self.assertTrue(busy(self.app(), sounds={11}))
        self.assertTrue(busy(self.app(), names={10}))
        self.assertTrue(busy(self.app(), percent=8.0))
        self.assertTrue(busy(self.app(), files=lambda p: ["/home/x/Downloads/film.mkv.crdownload"]))
        self.assertTrue(busy(self.app(), command=lambda p: "chromium --remote-debugging-port=0"))
        self.assertTrue(busy(self.app(), keep={"Chromium"}))
        for name in ("kitty", "Claude", "Antigravity", "Visual Studio Code", "Code - OSS"):
            self.assertTrue(busy(self.app(name)), name)

    def test_only_running_sound_counts(self):
        def fake(args, **k):
            kind = args[-1]
            data = [{"corked": False, "properties": {"application.process.id": "11"}}, {"corked": True, "properties": {"application.process.id": "12"}}] if kind == "sink-inputs" else \
                [{"corked": False, "properties": {"application.process.id": "13"}}, {"corked": False, "properties": {"application.process.id": "14", "stream.monitor": "true"}}]
            return mock.Mock(stdout=json.dumps(data))
        with mock.patch.object(ram.subprocess, "run", fake):
            self.assertEqual(ram.sounds(), {11, 13})


class FreezerTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = self.dir / "app-x-1.scope"
        self.folder.mkdir()
        for name, text in {"cgroup.freeze": "0", "memory.reclaim": "", "memory.stat": f"anon {300 * MB}\nshmem {MB}\nfile 5", "cgroup.procs": "10\n11"}.items():
            (self.folder / name).write_text(text)
        self.app = ram.App("X", [self.folder], {10, 11}, 301 * MB, 0)
        self.f = ram.Freezer(paste=lambda: True)

    def state(self):
        return (self.folder / "cgroup.freeze").read_text()

    def test_freeze_and_thaw(self):
        self.assertTrue(self.f.freeze(self.app))
        self.assertEqual((self.state(), list(self.f.frozen)), ("1", ["X"]))
        self.assertTrue(self.f.thaw("X"))
        self.assertEqual((self.state(), dict(self.f.frozen)), ("0", {}))
        self.assertFalse(self.f.thaw("X"))

    def test_clipboard_owner_is_not_frozen(self):
        """Aplikasi beku tidak bisa menyerahkan isi yang tadi disalin."""
        self.f.paste = lambda: self.state() == "0"
        self.assertFalse(self.f.freeze(self.app))
        self.assertEqual((self.state(), dict(self.f.frozen)), ("0", {}))

    def test_leftovers_are_released(self):
        (self.folder / "cgroup.freeze").write_text("1")
        with mock.patch.object(ram, "APPS", self.dir):
            ram.release_all()
        self.assertEqual(self.state(), "0")


class RealGuardTest(unittest.TestCase):
    """KWin asli di sesi terpisah dan cgroup asli milik tes ini."""

    @unittest.skipUnless(shutil.which("systemd-run") and Path("/sys/fs/cgroup/cgroup.controllers").exists(), "butuh cgroup v2")
    def test_hidden_app_is_frozen_and_returns_when_shown(self):
        unit = f"app-chinouji-{os.getpid()}.scope"
        with plasma_session.PlasmaSession() as s:
            window = s.tmp / "jendela.qml"
            window.write_text("""import QtQuick
Window { id: w; width: 400; height: 300; visible: true; title: "uji"; property var isi: []
  Timer { interval: 100; running: true; repeat: true; property int n: 0
    onTriggered: { n++; var x = new XMLHttpRequest(); x.open("PUT", "file://%s"); x.send(String(n)) } } }""" % (s.tmp / "detak"))
            app = subprocess.Popen(["systemd-run", "--user", "--scope", "--quiet", "--collect", "--slice=app.slice", f"--unit={unit}",
                                    "env", *[f"{k}={v}" for k, v in s.env.items()], "QML_XHR_ALLOW_FILE_WRITE=1", "qml6", str(window)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.addCleanup(lambda: subprocess.run(["systemctl", "--user", "kill", "--signal=KILL", unit], capture_output=True))
            guard = subprocess.Popen([sys.executable, str(SCRIPT)], env={**s.env, "CHINO_RAM_UJI": json.dumps({"tersedia": 5, "ukuran": 1, "sembunyi": 1, "jeda": 0.3, "hanya": "chinouji"})},
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            try:
                folder = ram.APPS / unit
                beat = lambda: (s.tmp / "detak").read_text()
                frozen = lambda: "frozen 1" in (folder / "cgroup.events").read_text()
                self.until(lambda: (s.tmp / "detak").exists(), "jendela uji tidak hidup")
                time.sleep(3)
                self.assertFalse(frozen(), "yang terlihat tidak boleh dijeda")
                self.minimize(s, True)
                self.until(frozen, "tidak dijeda")
                before = beat()
                time.sleep(0.5)
                self.assertEqual(beat(), before)
                self.assertIn("chinouji", (Path(s.env["XDG_RUNTIME_DIR"]) / "chino/ram.json").read_text())
                started = time.monotonic()
                self.minimize(s, False)
                self.until(lambda: not frozen(), "tidak dilanjutkan")
                self.assertLess(time.monotonic() - started, 1.5)
                self.until(lambda: beat() != before, "tidak hidup lagi")
                self.minimize(s, True)
                self.until(frozen, "tidak dijeda lagi")
                guard.terminate()
                guard.wait(10)
                self.assertFalse(frozen(), "penjaga yang berhenti harus melepas semuanya")
            finally:
                if guard.poll() is None:
                    guard.kill()
                error = guard.stderr.read()
                app.terminate()
            self.assertNotIn("Traceback", error, error)

    def until(self, check, message):
        end = time.monotonic() + 12
        while not check():
            self.assertLess(time.monotonic(), end, message)
            time.sleep(0.05)

    def minimize(self, s, on):
        js = s.tmp / "kecil.js"
        js.write_text(f'for (const w of workspace.stackingOrder) if (w.caption.startsWith("uji")) {{ w.minimized = {str(on).lower()}; if (!w.minimized) workspace.activeWindow = w; }}')
        q = lambda *a: subprocess.run(["qdbus6", "org.kde.KWin", *a], env=s.env, capture_output=True, text=True, timeout=5).stdout.strip()
        number = q("/Scripting", "org.kde.kwin.Scripting.loadScript", str(js), "kecil")
        q(f"/Scripting/Script{number}", "org.kde.kwin.Script.run")
        q("/Scripting", "org.kde.kwin.Scripting.unloadScript", "kecil")


if __name__ == "__main__":
    unittest.main()
