"""Pengumpul kabar untuk maskot: RAM, backup, dan lama di depan laptop."""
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
SCRIPT = BIN / "chino-watch.py"


def load():
    loader = SourceFileLoader("chino_watch", str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("chino_watch", loader))
    with mock.patch.object(sys, "path", [str(BIN), *sys.path]):
        loader.exec_module(module)
    return module


class RamTest(unittest.TestCase):
    def setUp(self):
        self.ram = load().Ram(biggest=lambda: "Chromium, 3,1 GB")

    def feed(self, *readings):
        return [self.ram.check(percent, now)["low"] for now, percent in readings]

    def test_needs_thirty_seconds_below_ten_percent(self):
        self.assertEqual(self.feed((0, 9.9), (29, 9), (30, 9)), [False, False, True])

    def test_short_dip_is_ignored(self):
        self.assertEqual(self.feed((0, 9), (20, 10), (25, 9), (50, 9)), [False] * 4)

    def test_stays_until_above_fifteen(self):
        self.feed((0, 5), (30, 5))
        self.assertEqual(self.feed((35, 12), (40, 15), (45, 15.1), (50, 12)), [True, True, False, False])

    def test_text_names_the_biggest_app_and_does_not_flicker(self):
        self.ram.check(8.4, 0)
        first = self.ram.check(8.4, 30)
        self.assertEqual(first["text"], "RAM tersisa 8%. Pemakai terbesar: Chromium, 3,1 GB.")
        self.assertEqual(self.ram.check(7, 60), first)
        self.assertEqual(self.ram.check(20, 90), {"low": False, "text": ""})

    def test_without_apps(self):
        self.ram.biggest = lambda: ""
        self.ram.check(8, 0)
        self.assertEqual(self.ram.check(8, 30)["text"], "RAM tersisa 8%.")


class ActivityTest(unittest.TestCase):
    def setUp(self):
        self.activity = load().Activity(0)

    def run_until(self, start, end, step=30):
        for t in range(start, end + 1, step):
            minutes = self.activity.minutes(t)
        return minutes

    def test_counts_minutes(self):
        self.assertEqual(self.run_until(0, 90 * 60), 90)

    def test_idle_starts_over(self):
        self.run_until(0, 3600)
        self.activity.idle()
        self.assertEqual(self.run_until(3600, 4000), 0)
        self.activity.resume(4000)
        self.assertEqual(self.run_until(4000, 4120), 2)

    def test_two_hours_asleep_is_a_break(self):
        self.run_until(0, 80 * 60)
        wake = 80 * 60 + 7200
        self.assertEqual(self.activity.minutes(wake), 0)
        self.assertEqual(self.run_until(wake, wake + 600), 10)

    def test_a_late_check_is_not_a_break(self):
        self.run_until(0, 3600)
        self.assertEqual(self.activity.minutes(3600 + 240), 64)

    def test_clock_counts_sleep(self):
        with mock.patch("time.clock_gettime", side_effect=lambda c: {time.CLOCK_BOOTTIME: 99.0}[c]):
            self.assertEqual(load().now(), 99.0)


class FactsTest(unittest.TestCase):
    def setUp(self):
        self.watch = load()
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.watch.APPS = self.tmp / "app.slice"
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        apps = self.tmp / "data/applications"
        apps.mkdir(parents=True)
        (apps / "org.chromium.Chromium.desktop").write_text("[Desktop Entry]\nName=Chromium\n")
        env = mock.patch.dict(os.environ, {"PATH": f"{self.bin}:/usr/bin", "XDG_DATA_HOME": str(self.tmp / "data"),
                                           "XDG_DATA_DIRS": "", "XDG_RUNTIME_DIR": str(self.tmp)})
        env.start()
        self.addCleanup(env.stop)

    def app(self, unit, anon, shmem=0, file=0, pids=()):
        d = self.watch.APPS / unit
        d.mkdir(parents=True)
        (d / "memory.stat").write_text(f"anon {anon << 20}\nfile {file << 20}\nshmem {shmem << 20}\nanon_thp 999999999999\n")
        (d / "cgroup.procs").write_text("".join(f"{p}\n" for p in pids))

    def test_biggest_app_counts_real_memory_only(self):
        self.app("app-org.chromium.Chromium-1.scope", 2000, 500)
        self.app("app-org.chromium.Chromium@a.service", 600)
        self.app("app-code-5.scope", 1000, file=9000)  # cache bisa dilepas kapan saja
        self.app("app-org.kde.kdeconnect.daemon@autostart.service", 9000)
        self.assertEqual(self.watch.biggest(), "Chromium, 3,0 GB")

    def test_terminal_owns_what_runs_inside_it(self):
        self.app("app-code-5.scope", 1500)
        self.app("app-kitty@1f.service", 100, pids=[500])
        self.app("kitty-500-0.scope", 2000, pids=[700])
        self.assertEqual(self.watch.biggest(), "kitty, 2,1 GB")

    def test_no_apps(self):
        self.assertEqual(self.watch.biggest(), "")

    def test_ram_percent(self):
        info = self.tmp / "meminfo"
        info.write_text("MemTotal: 16000000 kB\nMemFree: 1 kB\nMemAvailable: 1600000 kB\n")
        self.assertEqual(self.watch.ram_percent(info), 10)

    def tools(self, status, failed=1):
        for name, body in (("chino-backup", status), ("systemctl", f'[ "$*" = "--user --quiet is-failed chino-backup.service" ] && exit {failed}; exit 9')):
            (self.bin / name).write_text(f"#!/bin/sh\n{body}\n")
            (self.bin / name).chmod(0o755)
        return self.watch.backup(self.bin / "chino-backup")

    def test_backup(self):
        self.assertEqual(self.tools("echo 'Backup terakhir: 23-12-2026 14:31'"), {"bad": False, "text": ""})
        late = self.tools("echo 'Backup terakhir: 19-12-2026 14:31'; exit 1")
        self.assertEqual(late, {"bad": True, "text": "Sudah lebih dari 3 hari tanpa backup. Backup terakhir: 19-12-2026 14:31"})
        self.assertEqual(self.tools("echo 'Belum pernah ada backup yang berhasil.'; exit 1"),
                         {"bad": True, "text": "Belum pernah ada backup yang berhasil."})
        failed = self.tools("echo 'Backup terakhir: 23-12-2026 14:31'", failed=0)
        self.assertTrue(failed["bad"])
        self.assertIn("gagal", failed["text"])

    def test_backup_not_installed_is_quiet(self):
        self.assertEqual(self.watch.backup(self.tmp / "tidak-ada"), {"bad": False, "text": ""})

    def test_file_is_replaced_whole_and_only_when_changed(self):
        news = self.watch.News(self.tmp / "chino/kabar.json")
        facts = {"ram": {"low": False, "text": ""}, "activeMinutes": 1}
        news.write(facts)
        path = self.tmp / "chino/kabar.json"
        first = path.stat()
        news.write(dict(facts))
        self.assertEqual(path.stat().st_mtime_ns, first.st_mtime_ns)
        news.write({**facts, "activeMinutes": 2})
        self.assertNotEqual(path.stat().st_ino, first.st_ino)
        self.assertEqual(json.loads(path.read_text())["activeMinutes"], 2)
        self.assertEqual([p.name for p in path.parent.iterdir()], ["kabar.json"])

    def test_power_watcher_triggers_once_on_ac_unplug(self):
        pwr = self.tmp / "power_supply/AC"
        pwr.mkdir(parents=True)
        (pwr / "type").write_text("Mains\n")
        (pwr / "online").write_text("1\n")
        cfg = self.tmp / "auto-mode.json"
        watcher = self.watch.PowerWatcher(self.tmp / "power_supply", cfg)
        with mock.patch("subprocess.Popen") as popen:
            self.assertEqual(watcher.check(10.0), "")
            popen.assert_not_called()
            (pwr / "online").write_text("0\n")
            self.assertEqual(watcher.check(20.0), "prompt")
            self.assertEqual(popen.call_count, 1)
            self.assertEqual(watcher.check(30.0), "")  # tetap baterai: tidak spam
            (pwr / "online").write_text("1\n")
            self.assertEqual(watcher.check(90.0), "")
            cfg.write_text('{"auto_battery": true}')
            (pwr / "online").write_text("0\n")
            self.assertEqual(watcher.check(100.0), "auto")
            self.assertTrue(any("chino-mode" in str(call.args[0]) and "hemat" in call.args[0] for call in popen.call_args_list))


@unittest.skipUnless(plasma_session.available(), "butuh Plasma")
class IdleTest(unittest.TestCase):
    def test_idle_and_back(self):
        with plasma_session.PlasmaSession() as s:
            mouse = s.mouse()
            idle = load().Idle(s.run / "wl-uji", milliseconds=1500)
            mouse.move(50, 50)
            seen, end = [], time.monotonic() + 5
            while time.monotonic() < end and not seen:
                seen += idle.wait(1)
            self.assertEqual(seen, ["idle"])
            self.assertEqual(idle.wait(0.5), [])  # tidak berputar terus
            mouse.move(90, 90)
            self.assertEqual(idle.wait(3), ["resume"])
            s.kwin.kill()
            with self.assertRaises(ConnectionError):  # systemd memulainya lagi
                for _ in range(5):
                    idle.wait(1)

    def test_service_writes_the_news(self):
        def tools(home):
            b = home / ".local/bin"
            b.mkdir(parents=True)
            (b / "chino-backup").write_text("#!/bin/sh\necho 'Belum pernah ada backup yang berhasil.'; exit 1\n")
            (b / "chino-backup").chmod(0o755)
        with plasma_session.PlasmaSession(prepare=tools) as s:
            process = subprocess.Popen(["/usr/bin/python3", SCRIPT], env=s.env, stderr=subprocess.PIPE, text=True)
            path, end = s.run / "chino/kabar.json", time.monotonic() + 8
            while time.monotonic() < end and not path.exists():
                time.sleep(0.1)
            process.terminate()
            errors = process.communicate(timeout=5)[1]
            self.assertTrue(path.exists(), errors)
            news = json.loads(path.read_text())
            self.assertEqual(set(news), {"ram", "backup", "activeMinutes"})
            self.assertTrue(news["backup"]["bad"])
            self.assertEqual(errors, "")


if __name__ == "__main__":
    unittest.main()
