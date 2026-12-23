"""Peringatan suhu, dengan sensor, aplikasi, dan notifikasi palsu."""
import importlib.util
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path
from unittest import mock

from tests import plasma_session

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/bin/chino-heat-guard.py"


def load():
    loader = SourceFileLoader("heat_guard", str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("heat_guard", loader))
    with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
        loader.exec_module(module)
    return module


class AlarmTest(unittest.TestCase):
    def setUp(self):
        self.alarm = load().Alarm()

    def feed(self, *readings):
        """Detik tempat peringatan muncul."""
        return [now for now, temp in readings if self.alarm.check(temp, now)]

    def test_needs_ten_seconds(self):
        self.assertEqual(self.feed((0, 100), (2, 100), (4, 100), (6, 100), (8, 100)), [])
        self.assertEqual(self.feed((10, 100)), [10])

    def test_spike_is_ignored(self):
        self.assertEqual(self.feed((0, 100), (4, 95), (8, 100), (12, 100)), [])

    def test_throttling_cpu_still_counts(self):
        self.assertEqual(self.feed((0, 100), (2, 98), (4, 99), (6, 97), (8, 100), (10, 98)), [10])

    def test_below_the_limit_is_quiet(self):
        self.assertEqual(self.feed(*((t, 99) for t in range(0, 600, 2))), [])

    def test_snooze_lasts_three_minutes(self):
        self.feed((0, 100), (10, 100))
        self.alarm.snooze(10, critical=False)
        self.assertEqual(self.feed((100, 101), (188, 101), (190, 101)), [190])

    def test_critical_breaks_through_snooze_once(self):
        self.alarm.snooze(0, critical=False)
        self.assertEqual(self.feed((2, 105), (4, 106)), [4])
        self.alarm.snooze(4, critical=True)
        self.assertEqual(self.feed((6, 106), (8, 106), (100, 107)), [])
        self.assertEqual(self.feed((184, 106)), [184])

    def test_one_wrong_reading_is_not_critical(self):
        self.assertEqual(self.feed((0, 80), (5, 120), (7, 80), (12, 120), (14, 80)), [])


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.heat = load()
        self.heat.SYS = self.tmp / "sys"
        self.heat.APPS = self.tmp / "app.slice"
        self.heat.MEASURE = 0
        self.bin, self.log = self.tmp / "bin", self.tmp / "log"
        self.bin.mkdir()
        self.log.touch()
        self.answer = self.tmp / "jawaban"
        self.fake("notify-send", 'echo "notify-send $*" >> "$LOG"\ntrap "echo ditutup >> $LOG; exit" INT\n'
                                 'while [ ! -e "$ANSWER" ]; do sleep 0.02; done; cat "$ANSWER"; rm "$ANSWER"\n')
        self.fake("busctl", 'echo "busctl $*" >> "$LOG"; echo "i 4"\n')
        apps = self.tmp / "data/applications"
        apps.mkdir(parents=True)
        (apps / "org.chromium.Chromium.desktop").write_text("[Desktop Entry]\nName[id]=Peramban\nName=Chromium\n[Desktop Action x]\nName=Lain\n")
        env = mock.patch.dict(os.environ, {
            "PATH": f"{self.bin}:/usr/bin", "LOG": str(self.log), "ANSWER": str(self.answer),
            "XDG_DATA_HOME": str(self.tmp / "data"), "XDG_DATA_DIRS": "", "XDG_RUNTIME_DIR": str(self.tmp)})
        env.start()
        self.addCleanup(env.stop)
        # Tes yang berjalan di latar belakang mewarisi SIGINT yang diabaikan, lalu notify-send palsu tidak bisa ditutup.
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))
        self.guard = self.heat.Guard()
        self.addCleanup(lambda: self.guard.warning and (self.guard.warning.kill(), self.guard.warning.wait()))

    def fake(self, name, body):
        (self.bin / name).write_text("#!/bin/bash\n" + body)
        (self.bin / name).chmod(0o755)

    def app(self, unit, usec, *pids):
        d = self.heat.APPS / unit
        d.mkdir(parents=True, exist_ok=True)
        (d / "cpu.stat").write_text(f"usage_usec {usec}\nuser_usec 1\n")
        (d / "cgroup.procs").write_text("".join(f"{p}\n" for p in pids))

    def until(self, ready):
        end = time.monotonic() + 5
        while time.monotonic() < end and not ready():
            time.sleep(0.02)
        self.assertTrue(ready(), self.log.read_text())

    def warn(self, now=100):
        for t in (now - 10, now):
            self.guard.tick(101, t)
        self.until(lambda: "notify-send" in self.log.read_text())

    def reply(self, text, now):
        self.answer.write_text(text)
        self.until(lambda: self.guard.warning.poll() is not None)
        self.guard.tick(101, now)

    def test_temperature_is_the_highest_sensor(self):
        for n, name, value in ((0, "nvme", 120000), (1, "coretemp", 100000), (2, "acer", 104000)):
            d = self.heat.SYS / f"class/hwmon/hwmon{n}"
            d.mkdir(parents=True)
            (d / "name").write_text(name + "\n")
            (d / "temp1_input").write_text(f"{value}\n")
        self.assertEqual(self.heat.read_temp(), 104)
        (d / "temp1_input").unlink()
        self.assertEqual(self.heat.read_temp(), 100)

    def test_no_sensor_reads_zero(self):
        self.assertEqual(self.heat.read_temp(), 0)

    def test_heaviest_app(self):
        self.app("app-org.chromium.Chromium-2346374.scope", 1000, 11, 12)
        self.app("app-org.chromium.Chromium@abc.service", 0, 13)
        self.app("app-com.anthropic.Claude-5.scope", 9000, 21)
        self.app("app-org.kde.kdeconnect.daemon@autostart.service", 0, 31)
        before = self.heat.usage()
        self.app("app-org.chromium.Chromium-2346374.scope", 400000, 11, 12)
        self.app("app-com.anthropic.Claude-5.scope", 109000, 21)
        self.app("app-org.kde.kdeconnect.daemon@autostart.service", 900000, 31)
        self.assertEqual(self.heat.heaviest(before, self.heat.usage()), ("Chromium", [11, 12, 13]))

    def test_terminal_owns_what_runs_inside_it(self):
        self.app("app-kitty@1f.service", 0, 500, 501)
        self.app("kitty-500-0.scope", 0, 700)
        self.app("app-com.anthropic.Claude-5.scope", 0, 21)
        before = self.heat.usage()
        self.app("kitty-500-0.scope", 800000, 700)
        self.app("app-com.anthropic.Claude-5.scope", 90000, 21)
        self.assertEqual(self.heat.heaviest(before, self.heat.usage()), ("kitty", [500, 501, 700]))

    def test_only_the_app_that_causes_the_heat_is_offered(self):
        """Docker, Ollama, atau Plasma sendiri bisa jadi penyebabnya; aplikasi lain tidak boleh disalahkan."""
        total = self.tmp / "sys/fs/cgroup/cpu.stat"
        total.parent.mkdir(parents=True)
        for used, want in ((0, None), (240, None), (260, ("Claude", [21]))):
            with self.subTest(used=used):
                total.write_text("usage_usec 5000\n")
                self.app("app-com.anthropic.Claude-5.scope", 100, 21)
                before = self.heat.usage()
                total.write_text("usage_usec 6000\n")
                self.app("app-com.anthropic.Claude-5.scope", 100 + used, 21)
                self.assertEqual(self.heat.heaviest(before, self.heat.usage()), want)

    def test_warning_has_three_choices(self):
        with mock.patch.object(self.heat, "heaviest", return_value=("Chromium", [11])):
            self.warn()
        text = self.log.read_text()
        for word in ("101 °C", "--urgency=critical", "Paling berat: Chromium", "tutup=Tutup app", "tunda=Tunda", "matikan=Matikan"):
            self.assertIn(word, text)
        labels = re.findall(r"--action=\w+=(.*?)(?= --| CPU)", text)
        self.assertEqual([len(x) <= 9 for x in labels], [True] * 3)  # lebih panjang dari ini terpotong di Plasma

    def test_warning_without_a_heavy_app(self):
        self.warn()
        self.assertNotIn("tutup=", self.log.read_text())
        self.assertIn("matikan=", self.log.read_text())

    def test_nothing_happens_without_a_click(self):
        with mock.patch.object(self.heat, "heaviest", return_value=("Chromium", [11])):
            self.warn()
        self.guard.tick(103, 102)
        self.reply("", 104)  # ditutup tanpa memilih
        self.guard.tick(103, 120)
        self.assertNotIn("busctl", self.log.read_text())
        self.assertEqual(self.log.read_text().count("notify-send"), 1)

    def test_shutdown_asks_plasma(self):
        self.warn()
        self.reply("matikan\n", 104)
        self.assertIn("busctl --user call org.kde.LogoutPrompt /LogoutPrompt org.kde.LogoutPrompt promptShutDown",
                      self.log.read_text())

    def test_close_only_touches_the_named_app(self):
        with mock.patch.object(self.heat, "heaviest", return_value=("Chromium", [11, 12])), \
                mock.patch.object(self.heat, "close_windows") as close:
            self.warn()
            self.reply("tutup\n", 104)
        close.assert_called_once_with([11, 12])

    def test_warning_disappears_after_cooling(self):
        self.warn()
        for t in range(102, 160, 2):
            self.guard.tick(80, t)
        self.assertNotIn("ditutup", self.log.read_text())
        self.guard.tick(80, 162)
        self.until(lambda: self.guard.warning.poll() is not None)
        self.assertIn("ditutup", self.log.read_text())
        # Bukan pengguna yang menundanya, jadi panas berikutnya langsung diperingatkan.
        self.assertEqual([self.guard.tick(80, 164), self.guard.warning], [5, None])
        self.guard.tick(101, 170)
        self.guard.tick(101, 180)
        self.assertIsNotNone(self.guard.warning)

    def test_warning_that_never_showed_is_tried_again_soon(self):
        self.fake("notify-send", 'echo "notify-send $*" >> "$LOG"; exit 1\n')
        self.warn()
        self.until(lambda: self.guard.warning.poll() is not None)
        self.guard.tick(101, 102)
        self.assertIsNone(self.guard.warning)
        self.guard.tick(101, 110)
        self.assertIsNone(self.guard.warning)
        self.guard.tick(101, 135)
        self.assertIsNotNone(self.guard.warning)

    def test_missing_notify_send_does_not_stop_the_guard(self):
        with mock.patch.object(self.heat.subprocess, "Popen", side_effect=FileNotFoundError("notify-send")):
            self.guard.tick(101, 90)
            self.guard.tick(101, 100)
        self.assertIsNone(self.guard.warning)

    def test_checks_less_often_when_cool(self):
        self.assertEqual(self.guard.tick(60, 0), 5)
        self.assertEqual(self.guard.tick(95, 5), 2)

    @unittest.skipUnless(plasma_session.available(), "butuh Plasma")
    def test_windows_are_closed_normally(self):
        """Jendela diminta menutup lewat KWin, jadi aplikasinya sendiri yang memutuskan."""
        with plasma_session.PlasmaSession() as s:
            target, other = s.open_window("Maximized"), s.open_window("Windowed")
            time.sleep(2)
            with mock.patch.dict(os.environ, {**s.env, "PATH": "/usr/bin"}, clear=True):
                self.heat.close_windows([target.pid])
            self.assertEqual(target.wait(5), 0)
            time.sleep(0.5)
            self.assertIsNone(other.poll())
