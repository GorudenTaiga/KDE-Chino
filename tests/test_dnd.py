"""Jangan ganggu: unit systemd yang menahan notifikasi, dan Pomodoro yang memakainya."""
import configparser
import shlex
import shutil
import subprocess
import time
import unittest
from pathlib import Path

from tests import plasma_session
from tests.fake_mouse import LEFT, MIDDLE

ROOT = Path(__file__).resolve().parent.parent
UNIT = ROOT / "home/.config/systemd/user/chino-dnd@.service"
POMODORO = "local.chino.pomodoro"
NOTIFY = "org.freedesktop.Notifications"


def unit():
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    parser.optionxform = str
    parser.read_string(UNIT.read_text())
    return parser


def wait_for(check, wanted, seconds=10.0):
    end = time.monotonic() + seconds
    while (got := check()) != wanted and time.monotonic() < end:
        time.sleep(0.1)
    return got


class UnitTest(unittest.TestCase):
    def test_follows_plasmashell(self):
        """Tahanan hilang bersama plasmashell, jadi unitnya harus dimulai ulang bersama."""
        section = unit()["Unit"]
        self.assertEqual(section["PartOf"], "plasma-plasmashell.service")
        self.assertEqual(section["After"], "plasma-plasmashell.service")


@unittest.skipUnless(plasma_session.available() and shutil.which("kde-inhibit"), "butuh Plasma")
class HoldTest(unittest.TestCase):
    def inhibited(self, s):
        r = subprocess.run(["busctl", "--user", "get-property", NOTIFY, "/org/freedesktop/Notifications", NOTIFY, "Inhibited"],
                           env=s.env, capture_output=True, text=True, timeout=10)
        return r.stdout.strip().removeprefix("b ")

    def popups(self, s):
        """Jumlah popup notifikasi yang benar-benar tampil, menurut KWin."""
        script = s.tmp / f"jendela-{time.monotonic_ns()}.js"
        script.write_text('print("POPUP " + workspace.windowList().filter(w => w.notification || w.criticalNotification).length)')
        dbus = ["qdbus6", "org.kde.KWin", "/Scripting"]
        seen = s.output().count("POPUP ")
        subprocess.run([*dbus, "org.kde.kwin.Scripting.loadScript", str(script), script.stem], env=s.env, check=True, capture_output=True)
        subprocess.run([*dbus, "org.kde.kwin.Scripting.start"], env=s.env, check=True, capture_output=True)
        self.assertTrue(wait_for(lambda: s.output().count("POPUP ") > seen, True), "KWin tidak menjawab")
        return int(s.output().rsplit("POPUP ", 1)[1].split()[0])

    def test_holds_until_the_last_holder_stops(self):
        command = shlex.split(unit()["Service"]["ExecStart"])
        with plasma_session.PlasmaSession() as s:
            self.assertEqual(wait_for(lambda: self.inhibited(s), "false"), "false")
            first = s._start(*command)
            self.assertEqual(wait_for(lambda: self.inhibited(s), "true"), "true")
            second = s._start(*command)
            time.sleep(1)
            first.terminate()
            first.wait(5)
            time.sleep(1)
            self.assertEqual(self.inhibited(s), "true")

            subprocess.run(["notify-send", "biasa"], env=s.env, check=True, timeout=10)
            time.sleep(1.5)
            self.assertEqual(self.popups(s), 0)
            subprocess.run(["notify-send", "-u", "critical", "genting"], env=s.env, check=True, timeout=10)
            self.assertEqual(wait_for(lambda: self.popups(s), 1), 1)

            second.terminate()
            second.wait(5)
            self.assertEqual(wait_for(lambda: self.inhibited(s), "false"), "false")


@unittest.skipUnless(plasma_session.available(), "butuh Plasma")
class PomodoroTest(unittest.TestCase):
    """Klik tengah di panel memulai dan menjeda. Satu menit dipersingkat menjadi sekitar satu detik."""

    def prepare(self, home):
        widget = home / ".local/share/plasma/plasmoids" / POMODORO
        shutil.copytree(ROOT / "home/.local/share/plasma/plasmoids" / POMODORO, widget)
        qml = widget / "contents/ui/main.qml"
        text = qml.read_text()
        tick = "        interval: 1000\n"
        self.assertEqual(text.count(tick), 1)
        text = text.replace(tick, "        interval: plasmoid.configuration.longBreakMinutes\n")
        qml.write_text(text)
        tools = home / ".local/bin"
        tools.mkdir(parents=True)
        for name in ("systemctl", "notify-send"):
            (tools / name).write_text(f'#!/bin/sh\necho "{name} $*" >> "$HOME/panggilan"\n')
            (tools / name).chmod(0o755)

    def test_holds_only_while_focusing(self):
        start, stop = (f"systemctl --user {verb} chino-dnd@pomodoro.service" for verb in ("start", "stop"))
        with plasma_session.PlasmaSession(prepare=self.prepare) as s:
            s.script(f"""panels().forEach(function(p) {{ p.remove() }})
                var p = new Panel; p.location = 'top'; p.height = 44; p.floating = false; p.lengthMode = 'fill'
                var w = p.addWidget('{POMODORO}'); w.currentConfigGroup = ['General']
                w.writeConfig('focusMinutes', 1); w.writeConfig('longBreakMinutes', 1000)""")
            time.sleep(3)
            calls = lambda: [c for c in (s.home / "panggilan").read_text().splitlines() if c.startswith("systemctl")] \
                if (s.home / "panggilan").exists() else []
            self.assertEqual(wait_for(calls, [stop]), [stop])  # sisa sesi sebelumnya dilepas
            x, width = map(int, s.script("var g = panels()[0].widgets()[0].geometry; print(g.x + ' ' + g.width)").split())
            mouse = s.mouse()
            self.addCleanup(mouse.close)
            expected = [stop]

            def click(*more, at=(x + width / 2, 22), button=MIDDLE):
                mouse.click(*at, button)
                expected.extend(more)
                self.assertEqual(wait_for(calls, expected), expected)

            click(start)  # mulai
            click(stop)   # jeda
            click(start)  # lanjut
            click(button=LEFT)
            time.sleep(1.5)
            click(at=(303, 454), button=LEFT)  # "+ Catat" di popup
            note = s.home / ".local/share/chino-pomodoro/focus-log.jsonl"
            self.assertEqual(wait_for(note.exists, True), True)
            click(stop, at=(214, 116), button=LEFT)  # "Break 5"
            click()  # istirahat berjalan: notifikasi tetap tampil
            time.sleep(1)
            self.assertEqual(calls(), expected)
            # Percepat: istirahat habis, lalu sesi fokus dimulai dan habis.
            s.script("var w = panels()[0].widgets()[0]; w.currentConfigGroup = ['General']; w.writeConfig('longBreakMinutes', 15)")
            done = lambda: (s.home / "panggilan").read_text().count("notify-send") if (s.home / "panggilan").exists() else 0
            self.assertEqual(wait_for(done, 1), 1)
            click(start, stop)
            self.assertEqual(wait_for(done, 2), 2)
            errors = [line for line in s.output().splitlines() if POMODORO in line and "Error" in line]
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
