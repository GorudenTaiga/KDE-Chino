"""Kabar dari maskot: kapan muncul, lewat balon atau notifikasi, dan kapan diam."""
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from tests import plasma_session
from tools import ukur_widget

UI = Path(__file__).resolve().parent.parent / "home/.local/share/plasma/plasmoids/local.chino.mascot/contents/ui"
RUNNER = Path("/usr/lib/qt6/bin/qmltestrunner")

RULES = """
import QtQuick
import QtTest
import "file://%s"
Item {
    Reminders { id: r; active: false }
    SignalSpy { id: sent; target: r; signalName: "notify" }
    TestCase {
        name: "Kabar"
        readonly property int m: 60
        function facts(o) {
            return { ram: { low: !!o.ram, text: o.ram ? "RAM tersisa 8%%." : "" },
                     backup: { bad: !!o.backup, text: o.backup || "" }, activeMinutes: o.minutes || 0 }
        }
        function at(now, o, mode, pomodoro) { r.update(facts(o), mode || "", pomodoro || null, now); return r.text }
        function init() {
            r.reset(); sent.clear()
            r.covered = false; r.primary = true
            r.remindRam = r.remindBackup = true; r.breakMinutes = 90
        }

        function test_open_desktop_uses_the_bubble() {
            verify(at(1000, { ram: true }).startsWith("RAM tersisa 8%%."))
            compare(at(1015, {}), "")  // sudah pulih
            verify(at(5000, { minutes: 90 }).includes("90 menit"))
            compare(at(5015, { minutes: 0 }), "")  // sudah istirahat
            compare(sent.count, 0)
        }
        function test_covered_desktop_uses_notifications() {
            r.covered = true
            at(1000, { ram: true, minutes: 95, backup: "Belum pernah ada backup." })
            compare(sent.count, 2)
            compare(sent.signalArguments[0][0], "ram")
            compare(sent.signalArguments[1][0], "break")
            at(1015, { ram: true, minutes: 95, backup: "Belum pernah ada backup." })
            compare(sent.count, 2)
        }
        function test_backup_never_uses_a_notification() {
            r.covered = true
            at(1000, { backup: "Belum pernah ada backup." }); at(90000, { backup: "Belum pernah ada backup." })
            compare(sent.count, 0)
            r.covered = false
            compare(at(90015, { backup: "Belum pernah ada backup." }), "Belum pernah ada backup.")
        }
        function test_only_one_screen_sends_notifications() {
            r.covered = true; r.primary = false
            at(1000, { ram: true, minutes: 95 })
            compare(sent.count, 0)
        }
        function test_ram_again_after_recovery_and_fifteen_minutes() {
            r.covered = true
            at(0, { ram: true }); at(20 * m, { ram: true }); compare(sent.count, 1)  // belum pulih
            at(21 * m, {}); at(22 * m, { ram: true }); compare(sent.count, 2)
            at(23 * m, {}); at(24 * m, { ram: true }); compare(sent.count, 2)  // terlalu cepat
            at(37 * m, { ram: true }); compare(sent.count, 3)  // masih menipis setelah 15 menit
        }
        function test_break_repeats_every_thirty_minutes() {
            r.covered = true
            for (var i = 0; i <= 160; i++) at(i * m, { minutes: i })
            compare(sent.count, 3)  // 90, 120, 150
            verify(sent.signalArguments[2][1].includes("150 menit"))
            for (i = 0; i <= 90; i++) at((161 + i) * m, { minutes: i })
            compare(sent.count, 4)
        }
        function test_quiet_modes_only_let_ram_through() {
            ["fokus", "gaming"].forEach(mode => {
                init()
                compare(at(1000, { minutes: 200, backup: "x" }, mode), "")
                verify(at(1015, { ram: true, minutes: 200, backup: "x" }, mode).startsWith("RAM"))
                verify(r.quiet)
            })
            ;["", "ngoding", "hemat"].forEach(mode => {
                init()
                verify(at(1000, { minutes: 200 }, mode) !== "")
                verify(!r.quiet)
            })
        }
        function test_break_comes_after_the_quiet_mode_ends() {
            r.covered = true
            at(1000, { minutes: 100 }, "fokus"); compare(sent.count, 0)
            at(1015, { minutes: 100 }); compare(sent.count, 1)
        }
        function test_running_pomodoro_holds_the_break() {
            var running = { running: true, endEpoch: 2000 }
            compare(at(1000, { minutes: 100 }, "", running), "")
            verify(at(1015, { minutes: 100 }, "", { running: false, endEpoch: 2000 }) !== "")
            init()
            verify(at(9000, { minutes: 100 }, "", running) !== "")  // file sisa kemarin
        }
        function test_click_dismisses_only_what_is_shown() {
            var all = { ram: true, minutes: 95, backup: "Belum pernah ada backup." }
            verify(at(1000, all).startsWith("RAM")); r.dismiss()
            verify(r.text.includes("95 menit")); r.dismiss()
            compare(r.text, "Belum pernah ada backup."); r.dismiss()
            compare(at(1015, all), "")
            compare(at(1000 + 23 * 3600, { backup: "Belum pernah ada backup." }), "")
            compare(at(1000 + 25 * 3600, { backup: "Belum pernah ada backup." }), "Belum pernah ada backup.")
        }
        function test_fixed_backup_that_breaks_again_is_told() {
            at(1000, { backup: "a" }); r.dismiss(); at(1015, {})
            compare(at(1030, { backup: "b" }), "b")
        }
        function test_each_setting_turns_its_news_off() {
            var all = { ram: true, minutes: 200, backup: "x" }
            at(1000, all)
            r.remindRam = false; verify(!at(1015, all).startsWith("RAM"))
            r.breakMinutes = 0; compare(at(1030, all), "x")
            r.remindBackup = false; compare(at(1045, all), "")
            r.covered = true; at(9000, all); compare(sent.count, 0)
        }
        function test_missing_or_broken_files_mean_silence() {
            at(1000, { ram: true, minutes: 200, backup: "x" })
            ;[null, "rusak", 5, [], {}, { ram: null }, { ram: { low: true }, activeMinutes: "x" }].forEach(bad => {
                r.update(bad, "", null, 1015)
                compare(r.text, "", JSON.stringify(bad))
            })
        }
    }
}
"""


@unittest.skipUnless(RUNNER.exists(), "butuh qmltestrunner")
class RulesTest(unittest.TestCase):
    def test_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tst_kabar.qml"
            path.write_text(RULES % UI)
            r = subprocess.run([RUNNER, "-input", path], capture_output=True, text=True, timeout=40,
                               env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"})
        self.assertEqual(r.returncode, 0, r.stdout[-3500:] + r.stderr[-1500:])
        self.assertNotIn("QWARN", r.stdout)


@unittest.skipUnless(plasma_session.available(), "butuh Plasma")
class MascotNewsTest(unittest.TestCase):
    def test_covered_desktop_gets_a_real_notification(self):
        def tools(home):
            b = home / ".local/bin"
            b.mkdir(parents=True, exist_ok=True)
            (b / "notify-send").write_text('#!/bin/sh\nfor a; do echo "$a"; done >> "$HOME/notif"\n')
            (b / "notify-send").chmod(0o755)
        with ukur_widget.session(ukur_widget.arrangement(lambda n: "mascot" in n), prepare=tools) as s:
            s.open_window("Maximized")
            time.sleep(2)
            (s.run / "chino").mkdir(exist_ok=True)
            (s.run / "chino/mode").write_text("gaming\n")
            (s.run / "chino/kabar.json").write_text(json.dumps({
                "ram": {"low": True, "text": "RAM tersisa 8%. Pemakai terbesar: It's <b> & $HOME, 3,1 GB."},
                "backup": {"bad": True, "text": "x"}, "activeMinutes": 200}))
            log, end = s.home / "notif", time.monotonic() + 20
            while time.monotonic() < end and not log.exists():
                time.sleep(0.2)
            time.sleep(0.5)
            text = log.read_text() if log.exists() else s.output()[-2000:]
            self.assertIn("--urgency=critical", text)  # yang biasa ditahan saat Gaming
            self.assertIn("It's &lt;b&gt; &amp; $HOME", text)
            self.assertEqual(text.count("--app-name=Chino"), 1)


if __name__ == "__main__":
    unittest.main()
