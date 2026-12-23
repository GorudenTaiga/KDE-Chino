"""Kontrol Acer dengan folder /sys palsu. Tidak menyentuh kipas atau layanan asli."""
import contextlib
import importlib.util
import io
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

ROOT = Path(__file__).resolve().parent.parent
DEVDOCK = ROOT / "home/.local/share/plasma/plasmoids/local.chino.devdock/contents"
SCRIPT = ROOT / "system/usr/local/lib/chino/acer-control"


class FakeLaptop(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.sys, self.bin, self.log = self.tmp / "sys", self.tmp / "bin", self.tmp / "log"
        self.bin.mkdir()
        self.log.touch()
        self.level = self.tmp / "level"
        self.core = self.hwmon(0, "coretemp", temp1_input=60000)
        self.fan = self.hwmon(3, "acer", temp1_input=60000, fan1_input=3000, fan2_input=3500,
                              pwm1=0, pwm2=0, pwm1_enable=2, pwm2_enable=2)
        self.profile = self.sys / "firmware/acpi/platform_profile"
        self.profile.parent.mkdir(parents=True)
        self.profile.write_text("balanced\n")
        self.fake("systemctl", '#!/bin/sh\necho "systemctl $* level=$(cat "$LEVEL" 2>/dev/null)" >> "$LOG"\n')

    def hwmon(self, n, name, **files):
        d = self.sys / f"class/hwmon/hwmon{n}"
        d.mkdir(parents=True)
        for key, value in {"name": name, **files}.items():
            (d / key).write_text(f"{value}\n")
        return d

    def fake(self, name, text):
        (self.bin / name).write_text(text)
        (self.bin / name).chmod(0o755)

    def env(self):
        return {"PATH": f"{self.bin}:/usr/bin", "LOG": str(self.log), "LEVEL": str(self.level), "LANG": "C.UTF-8"}

    def load_helper(self):
        loader = SourceFileLoader("devdock_helper", str(DEVDOCK / "code/devdock-helper.py"))
        self.helper = importlib.util.module_from_spec(importlib.util.spec_from_loader("devdock_helper", loader))
        sys.modules["devdock_helper"] = self.helper
        loader.exec_module(self.helper)
        self.helper.SYS, self.helper.FAN_LEVEL = self.sys, self.level
        self.helper.ACER_CHOICE, self.helper.BOOT_ID = self.tmp / "state/acer-mode.json", self.tmp / "boot"
        self.helper.BOOT_ID.write_text("satu\n")

    def temp(self, celsius):
        for d in (self.core, self.fan):
            (d / "temp1_input").write_text(f"{celsius * 1000}\n")

    def fans(self):
        return [int((self.fan / f).read_text()) for f in ("pwm1_enable", "pwm2_enable", "pwm1", "pwm2")]


class AcerControlTest(FakeLaptop):
    def setUp(self):
        super().setUp()
        # Letak dan jeda hanya diganti di salinan ini; script asli tidak bisa diarahkan ke tempat lain.
        text = SCRIPT.read_text()
        for old, new in {"SYS=/sys\n": f"SYS={self.sys}\n", "LEVEL=/run/chino-fan-level\n": f"LEVEL={self.level}\n",
                         "LOCK=/run/chino-fan.lock\n": f"LOCK={self.tmp}/lock\n", "INTERVAL=2\n": "INTERVAL=0.02\n"}.items():
            self.assertIn(old, text)
            text = text.replace(old, new)
        self.script = self.tmp / "acer-control"
        self.script.write_text(text)

    def run_it(self, *args):
        r = subprocess.run(["bash", self.script, *args], env=self.env(), capture_output=True, text=True, timeout=10)
        return r.returncode, r.stdout + r.stderr

    def guard(self, level):
        self.level.write_text(f"{level}\n")
        self.assertEqual(self.run_it("apply")[0], 0)
        p = subprocess.Popen(["bash", self.script, "guard"], env=self.env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (p.kill(), p.wait()))
        return p

    def wait_for(self, fans, seconds=5.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end and self.fans() != fans:
            time.sleep(0.02)
        self.assertEqual(self.fans(), fans)

    def test_apply_sets_both_fans(self):
        for level, value in (("50", 127), ("75", 191), ("100", 255)):
            with self.subTest(level=level):
                self.level.write_text(level)
                self.assertEqual(self.run_it("apply"), (0, ""))
                self.assertEqual(self.fans(), [1, 1, value, value])

    def test_reset_returns_to_automatic(self):
        self.level.write_text("100")
        self.run_it("apply")
        self.assertEqual(self.run_it("reset")[0], 0)
        self.assertEqual(self.fans()[:2], [2, 2])
        self.assertFalse(self.level.exists())

    def test_fan_choice_starts_guard(self):
        self.assertEqual(self.run_it("fan", "75"), (0, ""))
        self.assertEqual(self.log.read_text().splitlines(),
                         ["systemctl stop chino-fan.service level=", "systemctl start chino-fan.service level=75"])

    def test_automatic_leaves_nothing_running(self):
        self.level.write_text("75")
        (self.fan / "pwm1_enable").write_text("1")
        self.assertEqual(self.run_it("fan", "auto"), (0, ""))
        self.assertEqual(self.log.read_text().splitlines(), ["systemctl stop chino-fan.service level=75"])
        self.assertEqual(self.fans()[:2], [2, 2])
        self.assertFalse(self.level.exists())

    def test_failed_start_is_reported_and_undone(self):
        self.fake("systemctl", '#!/bin/sh\n[ "$1" = stop ]\n')
        self.assertNotEqual(self.run_it("fan", "50")[0], 0)
        self.assertEqual(self.fans()[:2], [2, 2])
        self.assertFalse(self.level.exists())

    def test_mode(self):
        for mode in ("low-power", "quiet", "balanced", "balanced-performance", "performance"):
            self.assertEqual(self.run_it("mode", mode), (0, ""))
            self.assertEqual(self.profile.read_text().strip(), mode)

    def test_anything_else_is_refused(self):
        for args in ((), ("fan",), ("fan", "0"), ("fan", "20"), ("fan", "75; reboot"), ("fan", "../x"), ("mode", "custom"),
                     ("mode", ""), ("fan", "50", "x"), ("shell",)):
            with self.subTest(args=args):
                self.assertNotEqual(self.run_it(*args)[0], 0)
        self.assertEqual(self.log.read_text(), "")
        self.assertEqual(self.profile.read_text(), "balanced\n")
        self.assertEqual(self.fans(), [2, 2, 0, 0])

    def test_guard_commands_are_not_for_pkexec(self):
        self.level.write_text("50")
        for word in ("apply", "guard", "reset"):
            r = subprocess.run(["bash", self.script, word], env={**self.env(), "PKEXEC_UID": "1000"}, timeout=5)
            self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.fans(), [2, 2, 0, 0])

    def test_damaged_level_is_refused(self):
        self.level.write_text("9 + 9")
        self.assertNotEqual(self.run_it("apply")[0], 0)
        self.assertEqual(self.fans(), [2, 2, 0, 0])

    def test_guard_goes_full_when_hot_and_back_when_cool(self):
        self.guard(50)
        time.sleep(0.3)
        self.assertEqual(self.fans(), [1, 1, 127, 127])
        self.temp(100)
        self.wait_for([1, 1, 255, 255])
        self.temp(92)
        time.sleep(1.2)
        self.assertEqual(self.fans()[2], 255)
        self.temp(80)
        self.wait_for([1, 1, 127, 127])

    def test_guard_counts_throttling_cpu_as_hot(self):
        """CPU yang melambat berayun di bawah 100, dan sensor Intel tidak pernah melewati 100."""
        self.guard(50)
        end = time.monotonic() + 5
        while time.monotonic() < end and self.fans()[2] != 255:
            self.temp(100)
            time.sleep(0.03)
            self.temp(98)
            time.sleep(0.03)
        self.assertEqual(self.fans()[2], 255)

    def test_guard_ignores_short_spike(self):
        self.guard(50)
        self.temp(100)
        time.sleep(0.05)
        self.temp(85)
        time.sleep(0.5)
        self.assertEqual(self.fans()[2], 127)

    def test_guard_stops_when_driver_is_unloaded(self):
        """Sensor Intel masih ada, tetapi kipas tidak bisa dijaga lagi."""
        p = self.guard(50)
        shutil.rmtree(self.fan)
        self.assertNotEqual(p.wait(5), 0)
        self.run_it("reset")
        self.assertFalse(self.level.exists())

    def test_service_always_returns_to_automatic(self):
        text = (ROOT / "system/etc/systemd/system/chino-fan.service").read_text()
        self.assertIn("ExecStopPost=/usr/local/lib/chino/acer-control reset\n", text)
        # Tanpa ini, mengganti pilihan lebih dari 5 kali dalam 10 detik ditolak systemd.
        self.assertIn("StartLimitIntervalSec=0\n", text)
        for line in ("Conflicts=sleep.target", "Before=sleep.target"):  # laptop tidur menghentikannya
            self.assertIn(line + "\n", text)

    @unittest.skipUnless(shutil.which("node"), "butuh node")
    def test_polkit_rule_only_allows_this_script(self):
        rule = (ROOT / "system/usr/local/share/polkit-1/rules.d/49-chino-acer.rules").read_text()
        path = "/usr/local/lib/chino/acer-control"
        ok = {"id": "org.freedesktop.policykit.exec", "program": path, "user": "root", "local": True, "active": True, "group": "wheel"}
        cases = [({}, "YES"),
                 ({"program": "/usr/bin/bash"}, None), ({"program": path + "x"}, None), ({"active": False}, None),
                 ({"local": False}, None), ({"group": "users"}, None), ({"user": "lain"}, None),
                 ({"id": "org.freedesktop.systemd1.manage-units"}, None)]
        code = """const polkit = {Result: {YES: "YES"}, addRule: f => { globalThis.rule = f }}
            %s
            const out = %s.map(c => rule({id: c.id, lookup: k => c[k]},
                {local: c.local, active: c.active, isInGroup: g => g === c.group}) ?? null)
            console.log(JSON.stringify(out))""" % (rule, json.dumps([{**ok, **c} for c, _ in cases]))
        out = subprocess.run(["node", "-e", code], capture_output=True, text=True)
        self.assertEqual(json.loads(out.stdout or "null"), [want for _, want in cases], out.stderr)

    def test_system_files_are_valid(self):
        udev = ROOT / "system/etc/udev/rules.d/60-chino-fan.rules"
        r = subprocess.run(["udevadm", "verify", "--no-summary", udev], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.access(SCRIPT, os.X_OK))


class HelperTest(FakeLaptop):
    """Bagian Acer di devdock-helper.py."""

    def setUp(self):
        super().setUp()
        self.load_helper()
        for name in ("powerprofilesctl", "pkexec"):
            self.fake(name, f'#!/bin/sh\necho "{name} $*" >> "$LOG"\n')
        env = mock.patch.dict(os.environ, self.env())
        env.start()
        self.addCleanup(env.stop)

    def act(self, *args):
        out = io.StringIO()
        with mock.patch.object(self.helper.sys, "argv", ["x", *args]), contextlib.redirect_stdout(out), \
                mock.patch.object(self.helper, "cmd_status", lambda: {"acer": self.helper.get_acer()}):
            self.helper.main()
        return json.loads(out.getvalue())

    def test_status(self):
        self.assertEqual(self.helper.get_acer(),
                         {"available": True, "mode": "balanced", "fan": "auto", "rpm": [3000, 3500]})
        self.level.write_text("75\n")
        self.assertEqual(self.helper.get_acer()["fan"], "75")

    def test_other_laptops_have_no_acer(self):
        shutil.rmtree(self.fan)
        self.assertEqual(self.helper.get_acer(), {"available": False, "mode": "", "fan": "auto", "rpm": []})

    def test_driver_without_fan_control_is_not_offered(self):
        (self.fan / "pwm1").unlink()
        self.assertFalse(self.helper.get_acer()["available"])

    def test_mode_sets_kde_and_acer_together(self):
        for mode, kde in (("low-power", "power-saver"), ("quiet", "power-saver"), ("balanced", "balanced"),
                          ("balanced-performance", "performance"), ("performance", "performance")):
            with self.subTest(mode=mode):
                self.log.write_text("")
                self.assertTrue(self.act("acer_mode", mode)["ok"])
                self.assertEqual(self.log.read_text().splitlines(),
                                 [f"powerprofilesctl set {kde}", f"pkexec {self.helper.ACER_CONTROL} mode {mode}"])

    def after_reboot(self, chosen, found, boot="dua"):
        """Perintah yang dijalankan saat Plasma menyala, jika driver sedang berada di mode `found`."""
        self.helper.BOOT_ID.write_text("satu\n")
        self.act("acer_mode", chosen)
        self.helper.BOOT_ID.write_text(boot + "\n")
        self.profile.write_text(found + "\n")
        self.log.write_text("")
        self.act("acer_restore")
        return self.log.read_text().splitlines()

    def test_choice_survives_reboot(self):
        """Layanan daya KDE hanya mengingat tiga mode, jadi Performa kembali sebagai Turbo."""
        for chosen, found in (("balanced-performance", "performance"), ("quiet", "low-power")):
            with self.subTest(chosen=chosen):
                self.assertEqual(self.after_reboot(chosen, found), [f"pkexec {self.helper.ACER_CONTROL} mode {chosen}"])
                self.log.write_text("")
                self.act("acer_restore")  # hanya sekali per boot
                self.assertEqual(self.log.read_text(), "")

    def test_restore_respects_later_changes(self):
        self.assertEqual(self.after_reboot("balanced-performance", "balanced"), [])  # diganti lewat KDE
        self.assertEqual(self.after_reboot("quiet", "quiet"), [])
        self.assertEqual(self.after_reboot("balanced-performance", "performance", boot="satu"), [])  # tombol di keyboard

    def test_restore_without_choice(self):
        self.act("acer_restore")
        self.assertEqual(self.log.read_text(), "")

    def test_refused_mode_is_not_remembered(self):
        self.fake("pkexec", "#!/bin/sh\nexit 1\n")
        self.act("acer_mode", "quiet")
        self.assertFalse(self.helper.ACER_CHOICE.exists())

    def test_fan(self):
        out = self.act("acer_fan", "75")
        self.assertTrue(out["ok"])
        self.assertIn("75%", out["message"])
        self.assertEqual(self.log.read_text(), f"pkexec {self.helper.ACER_CONTROL} fan 75\n")

    def test_unknown_choice_runs_nothing(self):
        for args in (("acer_mode", "x"), ("acer_fan", "10"), ("acer_fan",)):
            self.assertFalse(self.act(*args)["ok"])
        self.assertEqual(self.log.read_text(), "")

    def test_refusal_is_shown(self):
        self.fake("pkexec", "#!/bin/sh\necho 'Kipas gagal diatur.' >&2\nexit 1\n")
        out = self.act("acer_fan", "50")
        self.assertFalse(out["ok"])
        self.assertIn("Kipas gagal diatur.", out["message"])


@unittest.skipUnless(Path("/usr/lib/qt6/bin/qmltestrunner").exists(), "butuh qmltestrunner")
class CardTest(unittest.TestCase):
    def test_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tst_card.qml"
            path.write_text("""import QtQuick
import QtTest
import "file://%s"
Item {
    width: 400; height: 200
    AcerCard {
        id: card
        width: 400
        surfaceColor: "#313244"; inputBgColor: "#11111b"; accentColor: "#74c7ec"; textColor: "#cdd6f4"; subtextColor: "#a6adc8"
        acer: ({ available: true, mode: "quiet", fan: "75", rpm: [3000, 3500] })
    }
    SignalSpy { id: modes; target: card; signalName: "modeChosen" }
    SignalSpy { id: fans; target: card; signalName: "fanChosen" }
    TestCase {
        name: "Card"; when: windowShown
        function test_choices() {
            var want = { "low-power": "Hemat", "quiet": "Senyap", "balanced": "Seimbang",
                         "balanced-performance": "Performa", "performance": "Turbo" }
            for (var id in want) {
                var b = findChild(card, "mode-" + id)
                compare(b.text, want[id])
                compare(b.active, id === "quiet")
                mouseClick(b)
                compare(modes.signalArguments[modes.count - 1][0], id)
            }
            ;["auto", "50", "75", "100"].forEach(function(id) {
                var b = findChild(card, "fan-" + id)
                compare(b.active, id === "75")
                mouseClick(b)
                compare(fans.signalArguments[fans.count - 1][0], id)
            })
            compare(modes.count, 5); compare(fans.count, 4)
            verify(findChild(card, "rpm").text.indexOf("3000") >= 0)
        }
        function test_hidden_on_other_laptops() {
            var old = card.acer
            card.acer = { available: false, mode: "", fan: "auto", rpm: [] }
            verify(!card.visible)
            card.acer = old
        }
        function test_missing_rpm() {
            var old = card.acer
            card.acer = { available: true, mode: "quiet", fan: "auto", rpm: [] }
            compare(findChild(card, "rpm").text, "")
            card.acer = old
        }
    }
}""" % (DEVDOCK / "ui"))
            r = subprocess.run(["/usr/lib/qt6/bin/qmltestrunner", "-input", path], capture_output=True, text=True, timeout=30,
                               env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"})
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertNotIn("QWARN", r.stdout)

    def test_power_row_gives_way_to_the_card(self):
        qml = (DEVDOCK / "ui/main.qml").read_text()
        row = qml[qml.index("// Power Profile"):qml.index('text: "Power:"')]
        self.assertIn("visible: !root.acer.available", row)


@unittest.skipUnless(shutil.which("qml6"), "butuh qml6")
class HelperQueueTest(unittest.TestCase):
    def test_every_click_runs_and_old_status_is_dropped(self):
        """Klik 50, 75, 50 yang cepat harus berakhir di 50, dan status lama tidak menimpa pilihan baru."""
        with tempfile.TemporaryDirectory() as tmp:
            helper = Path(tmp) / "helper.py"
            helper.write_text("""import json, sys, time
time.sleep(1.2 if sys.argv[1] == "status" else 0.3)
open(%r, "a").write(" ".join(sys.argv[1:]) + "\\n")
print(json.dumps({"dari": " ".join(sys.argv[1:])}))
""" % f"{tmp}/log")
            path = Path(tmp) / "uji.qml"
            path.write_text("""import QtQuick
import "file://%s"
HelperRunner {
    id: runner
    helperPath: "%s"
    onReply: data => console.log("HASIL " + data.dari)
    Component.onCompleted: { run("status", true); run("status", true); later.start() }
    property Timer later: Timer { interval: 200; onTriggered: { runner.run("fan 50"); runner.run("fan 75"); runner.run("fan 50")
        console.log("HASIL sibuk " + runner.busy) } }
    property Timer end: Timer { interval: 2500; running: true; onTriggered: { console.log("HASIL sibuk " + runner.busy); Qt.exit(0) } }
}""" % (DEVDOCK / "ui", helper))
            r = subprocess.run(["qml6", str(path)], capture_output=True, text=True, timeout=20,
                               env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"})
            said = [line.split("HASIL ", 1)[1] for line in r.stderr.splitlines() if "HASIL " in line]
            ran = Path(f"{tmp}/log").read_text().splitlines() if Path(f"{tmp}/log").exists() else []
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(ran), ["fan 50", "fan 50", "fan 75", "status"])
        self.assertEqual(said[0], "sibuk true")
        self.assertEqual(sorted(said[1:-1]), ["fan 50", "fan 50", "fan 75"])
        self.assertEqual(said[-1], "sibuk false")
