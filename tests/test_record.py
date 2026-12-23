"""Rekam layar dengan perekam, systemd, dan disk tiruan."""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

from tests import plasma_session
from tests.test_bridge import HOME, load
from tools import ukur_widget

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/bin/chino-rekam"
RECORDER = """#!/usr/bin/python3
import os, pathlib, signal, sys, time
args = sys.argv[1:]
with open(os.environ["LOG"], "a") as f: f.write("perekam " + " ".join(args) + "\\n")
with open(os.environ["LOG"] + ".perekam", "a") as f: f.write(f"{os.getpid()}\\n")
if os.environ.get("BATAL"): sys.exit(60)
if os.environ.get("RUSAK"): print("gsr error: tidak ada encoder", file=sys.stderr); sys.exit(1)
out = pathlib.Path(args[args.index("-o") + 1]); out.write_text("awal")
def stop(*_):
    out.write_text("utuh"); sys.exit(0)
signal.signal(signal.SIGINT, stop)
while True: time.sleep(0.05)
"""
# systemd tiruan: satu unit, PID-nya di file.
RUN = """#!/usr/bin/python3
import os, pathlib, subprocess, sys
args = sys.argv[1:]
with open(os.environ["LOG"], "a") as f: f.write("systemd-run " + " ".join(args) + "\\n")
while args[0].startswith("--"): args.pop(0)
p = subprocess.Popen(args, start_new_session=True, stdout=subprocess.DEVNULL, stderr=open(os.environ["LOG"] + ".err", "a"))
pathlib.Path(os.environ["LOG"] + ".pid").write_text(str(p.pid))
"""
CTL = """#!/usr/bin/python3
import os, pathlib, signal, sys, time
f = pathlib.Path(os.environ["LOG"] + ".pid")
def alive():
    try: return pathlib.Path(f"/proc/{f.read_text()}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError: return False
if "is-active" in sys.argv: sys.exit(0 if alive() else 3)
if "stop" in sys.argv and alive(): os.kill(int(f.read_text()), signal.SIGINT)
"""


class RecordTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.log, self.state = self.tmp / "log", self.tmp / "run/chino/rekam.json"
        self.log.touch()
        (self.tmp / "run").mkdir()
        (self.tmp / "home").mkdir()
        (self.tmp / "bin").mkdir()
        for name, text in (("gpu-screen-recorder", RECORDER), ("systemd-run", RUN), ("systemctl", CTL),
                           ("busctl", '#!/bin/sh\necho "s \\"HDMI-A-1\\""\n'),
                           ("notify-send", '#!/bin/sh\necho "notify-send $*" >> "$LOG"\n')):
            (self.tmp / "bin" / name).write_text(text)
            (self.tmp / "bin" / name).chmod(0o755)
        # sisa disk tiruan untuk setiap python yang dimulai tes ini
        (self.tmp / "sitecustomize.py").write_text(
            f"import shutil, types\nshutil.disk_usage = lambda p: types.SimpleNamespace(free=int(open({str(self.tmp / 'sisa')!r}).read()))\n")
        self.free(50)
        self.env = {**os.environ, "HOME": str(self.tmp / "home"), "XDG_RUNTIME_DIR": str(self.tmp / "run"), "LOG": str(self.log),
                    "PATH": f"{self.tmp}/bin:/usr/bin", "PYTHONPATH": str(self.tmp)}
        self.env.pop("XDG_VIDEOS_DIR", None)
        self.addCleanup(self.kill)

    def kill(self):
        for name in ("pid", "perekam"):  # perekam punya sesi sendiri
            f = Path(f"{self.log}.{name}")
            for pid in f.read_text().split() if f.exists() else []:
                try:
                    os.killpg(int(pid), signal.SIGKILL)
                except OSError:
                    pass

    def free(self, gb):
        new = self.tmp / "sisa.baru"
        new.write_text(str(int(gb * 10**9)))
        new.replace(self.tmp / "sisa")

    def do(self, *args, **env):
        r = subprocess.run([sys.executable, SCRIPT, *args], env={**self.env, **env}, capture_output=True, text=True, timeout=20)
        self.assertNotIn("Traceback", r.stderr)
        return r.returncode

    def wait(self, check, what):
        deadline = time.time() + 8
        while not check():
            self.assertLess(time.time(), deadline, what + "\n" + self.log.read_text() + Path(f"{self.log}.err").read_text())
            time.sleep(0.03)

    def lines(self, prefix):
        return [l for l in self.log.read_text().splitlines() if l.startswith(prefix)]

    def videos(self):
        return sorted((self.tmp / "home/Videos/Rekaman").glob("*"))

    def recording(self):
        self.wait(self.state.exists, "tidak mulai")

    def stopped(self):
        self.wait(lambda: self.lines("notify-send"), "tidak ada kabar")
        self.assertFalse(self.state.exists())

    def test_button_starts_and_stops(self):
        self.assertEqual(self.do("tombol"), 0)
        self.recording()
        state = json.loads(self.state.read_text())
        self.assertAlmostEqual(state["mulai"], time.time(), delta=5)
        (command,) = self.lines("perekam")
        self.assertIn("-w HDMI-A-1", command)  # layar yang sedang dipakai
        self.assertIn("-keyint 1", command)  # dimatikan paksa hanya kehilangan 1-2 detik terakhir
        self.assertIn("-a default_output", command)
        self.assertNotIn("default_input", command)  # mikrofon mati
        self.do("tombol")
        self.stopped()
        (video,) = self.videos()
        self.assertEqual(video.read_text(), "utuh")
        self.assertRegex(video.name, r"^\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d\.mp4$")
        self.assertIn(video.name, self.lines("notify-send")[0])
        self.assertEqual(len(self.lines("perekam")), 1)

    def test_own_unit_that_is_stopped_gently(self):
        self.do("mulai")
        (call,) = self.lines("systemd-run")
        for part in ("--user", "--unit=chino-rekam", "--collect", "KillSignal=SIGINT", "KillMode=mixed"):
            self.assertIn(part, call)

    def test_area_and_microphone(self):
        self.do("mulai", "--area", "--mik")
        self.recording()
        (command,) = self.lines("perekam")
        self.assertIn("-w portal", command)
        self.assertIn("-a default_output|default_input", command)

    def test_start_twice_and_stop_without_recording(self):
        self.do("berhenti")
        self.do("mulai")
        self.recording()
        self.do("mulai")
        self.assertEqual(len(self.lines("systemd-run")), 1)

    def test_cancelled_area_is_silent(self):
        self.do("mulai", "--area", BATAL="1")
        self.wait(lambda: self.lines("perekam"), "perekam tidak jalan")
        time.sleep(0.5)
        self.assertEqual(self.lines("notify-send"), [])
        self.assertFalse(self.state.exists())

    def test_recorder_failure_is_told(self):
        self.do("mulai", RUSAK="1")
        self.stopped()
        self.assertIn("tidak ada encoder", self.lines("notify-send")[0])

    def test_low_disk(self):
        self.free(4.9)
        self.assertNotEqual(self.do("tombol"), 0)
        self.assertEqual(self.lines("systemd-run"), [])
        self.assertIn("5 GB", self.lines("notify-send")[0])

    def test_stops_by_itself_when_disk_fills(self):
        self.do("mulai")
        self.recording()
        self.free(3.5)
        time.sleep(1.2)
        self.assertTrue(self.state.exists())
        self.free(2.9)
        self.stopped()
        self.assertEqual(self.videos()[0].read_text(), "utuh")
        self.assertIn("disk", self.lines("notify-send")[0])

    def test_heartbeat(self):
        self.do("mulai")
        self.recording()
        first = json.loads(self.state.read_text())["denyut"]
        self.wait(lambda: json.loads(self.state.read_text())["denyut"] > first, "tidak berdenyut")

    def test_shortcut_is_taken_from_spectacle(self):
        rows = {(r["group"][-1], r["key"]): r["value"] for r in json.loads((ROOT / "layout/kde.json").read_text()) if r["file"] == "kglobalshortcutsrc"}
        self.assertEqual(rows["chino-rekam.desktop", "_launch"], "Meta+Shift+R")
        self.assertEqual(rows["org.kde.spectacle.desktop", "RecordRegion"], "Meta+R")
        text = (ROOT / "home/.local/share/applications/chino-rekam.desktop").read_text()
        self.assertEqual(re.findall(r"^Exec=@HOME@/.local/bin/chino-rekam (.+)$", text, re.M), ["tombol", "mulai --area", "mulai --mik"])
        self.assertTrue(os.access(SCRIPT, os.X_OK))

    def test_krunner(self):
        krunner = load("chino_krunner", "chino-krunner-service.py")
        calls = []
        krunner.subprocess = types.SimpleNamespace(Popen=lambda args, **k: calls.append(args))
        runner = next(c for c in vars(krunner).values() if isinstance(c, type) and hasattr(c, "Run"))
        found = [r[0] for r in runner.Match(None, "rekam") if r[0].startswith("rekam:")]
        self.assertEqual(found, ["rekam:tombol", "rekam:mulai --area", "rekam:mulai --mik"])
        self.assertEqual([r[0] for r in runner.Match(None, "rekam area") if r[0].startswith("rekam:")], ["rekam:mulai --area"])
        runner.Run(None, "rekam:mulai --area", "")
        runner.Run(None, "rekam:mulai --aneh", "")
        self.assertEqual(calls, [[str(HOME / ".local/bin/chino-rekam"), "mulai", "--area"]])


@unittest.skipUnless(plasma_session.available(), "butuh Plasma")
class IslandRecordTest(unittest.TestCase):
    def red(self, s, out):
        subprocess.run(["spectacle", "-b", "-n", "-f", "-o", out], env=s.env, check=True, capture_output=True, timeout=20)
        text = subprocess.run(["magick", out, "-crop", "1920x60+0+0", "+repage", "-fill", "black", "-fuzz", "12%", "+opaque", "#f38ba8",
                               "-fuzz", "0", "-fill", "white", "+opaque", "black", "-format", "%[fx:mean*w*h]", "info:"],
                              check=True, capture_output=True, text=True).stdout
        return float(text)

    def test_dot_shows_only_while_recording_and_click_stops(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

        def prepare(home):
            (home / ".config/plasma-welcomerc").write_text("[General]\nLastSeenVersion=99.0.0\n")
            tool = home / ".local/bin/chino-rekam"
            tool.parent.mkdir(parents=True, exist_ok=True)
            tool.write_text(f'#!/bin/sh\necho "$*" >> {tmp}/klik\n')
            tool.chmod(0o755)
        with ukur_widget.session(ukur_widget.arrangement(lambda n: "dynamicisland" in n), prepare=prepare) as s:
            state = Path(s.env["XDG_RUNTIME_DIR"]) / "chino/rekam.json"
            state.parent.mkdir(exist_ok=True)
            before = self.red(s, tmp / "a.png")
            state.write_text(json.dumps({"mulai": time.time() - 65, "denyut": time.time() + 60}))
            time.sleep(2.5)
            self.assertGreater(self.red(s, tmp / "b.png"), before + 20)
            if keep := os.environ.get("SIMPAN"):
                shutil.copy(tmp / "b.png", keep)
            # titik merahnya sendiri yang diklik
            box = subprocess.run(["magick", tmp / "b.png", "-crop", "1920x60+0+0", "+repage", "-fill", "black", "-fuzz", "12%", "+opaque",
                                  "#f38ba8", "-trim", "-format", "%[fx:page.x+w/2] %[fx:page.y+h/2]", "info:"], check=True, capture_output=True, text=True).stdout
            mouse = s.mouse()
            x, y = (int(float(v)) for v in box.split())
            mouse.move(x - 3, y)
            time.sleep(0.3)
            mouse.click(x, y)
            time.sleep(1)
            self.assertEqual((tmp / "klik").read_text(), "berhenti\n")
            state.write_text(json.dumps({"mulai": time.time() - 65, "denyut": time.time() - 60}))  # perekam mati mendadak
            time.sleep(2.5)
            self.assertLess(self.red(s, tmp / "c.png"), before + 20)


if __name__ == "__main__":
    unittest.main()
