"""Mode kerja dengan laptop, Docker, layar, dan Ollama tiruan."""
import contextlib
import http.server
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.test_acer import DEVDOCK, ROOT, FakeLaptop

SCREEN = """#!/usr/bin/python3
import json, os, pathlib, sys
f = pathlib.Path(os.environ["FAKE"]) / "layar.json"
data = json.loads(f.read_text())
if sys.argv[1:] == ["-j"]:
    print(json.dumps(data)); sys.exit()
open(os.environ["LOG"], "a").write("layar " + " ".join(sys.argv[1:]) + "\\n")
for arg in sys.argv[1:]:
    name, mode = arg.removeprefix("output.").split(".mode.")
    for o in data["outputs"]:
        if o["name"] == name: o["currentModeId"] = mode
f.write_text(json.dumps(data))
"""
DOCKER = """#!/usr/bin/python3
import os, pathlib, sys
fake = pathlib.Path(os.environ["FAKE"]); box = fake / "docker"; args = sys.argv[1:]
if (fake / "docker-mati").exists():
    print("Cannot connect to the Docker daemon", file=sys.stderr); sys.exit(1)
if args[0] == "ps":
    for f in sorted(box.iterdir()): print(f"{f.name}\\t{f.read_text()}\\tUp")
elif args[0] == "compose":
    verb = "up" if "up" in args else "stop"
    names = [a for a in args[args.index(verb) + 1:] if not a.startswith("-") and a != "never"]
    open(os.environ["LOG"], "a").write(f"docker {verb} {' '.join(names)}\\n")
    code = 0
    for n in names:
        if verb == "up" and (fake / f"port-{n}").exists():
            print(f"{n}: port is already allocated", file=sys.stderr); code = 1
        else: (box / f"dev-{n}").write_text("running" if verb == "up" else "exited")
    sys.exit(code)
"""


class ModeTest(FakeLaptop):
    def setUp(self):
        super().setUp()
        self.load_helper()
        self.home, self.run_dir = self.tmp / "home", self.tmp / "run"
        (self.home / ".config/chino").mkdir(parents=True)
        shutil.copy(ROOT / "home/.config/chino/modes.json", self.home / ".config/chino/modes.json")
        self.run_dir.mkdir()
        (self.tmp / "docker").mkdir()
        self.helper.HOME = self.home
        self.helper.ENV_FILE = self.tmp / "tidak-ada"
        self.helper.COMPOSE_FILE = self.tmp / "docker-compose.yml"
        self.helper.COMPOSE_FILE.touch()
        self.docker(mysql="running", postgres="exited", redis="exited")
        (self.tmp / "docker/open-webui").write_text("running")
        self.screen(eDP=2, HDMI=2)
        (self.tmp / "daya").write_text("balanced")
        (self.tmp / "sesi").write_text("login-1")
        self.fake("kscreen-doctor", SCREEN)
        self.fake("docker", DOCKER)
        self.fake("systemctl", '#!/bin/sh\ncase "$*" in *show*) cat "$FAKE/sesi";; *) echo "systemctl $*" >> "$LOG";; esac\n')
        self.fake("pkexec", f'#!/bin/sh\n[ -e "$FAKE/acer-gagal" ] && {{ echo ditolak >&2; exit 1; }}\n'
                            f'echo "acer $3" >> "$LOG"\necho "$3" > "{self.profile}"\n')
        self.fake("powerprofilesctl", '#!/bin/sh\nif [ "$1" = get ]; then cat "$FAKE/daya"; else echo "$2" > "$FAKE/daya"; echo "daya $2" >> "$LOG"; fi\n')
        self.serve_ollama(["qwen"])
        env = mock.patch.dict(os.environ, {**self.env(), "FAKE": str(self.tmp), "XDG_RUNTIME_DIR": str(self.run_dir)})
        env.start()
        self.addCleanup(env.stop)

    def docker(self, **states):
        for name, state in states.items():
            (self.tmp / f"docker/dev-{name}").write_text(state)

    def running(self):
        return sorted(f.name.removeprefix("dev-") for f in (self.tmp / "docker").iterdir() if f.read_text() == "running")

    def screen(self, **current):
        size = {"width": 1920, "height": 1200}
        modes = [{"id": "1", "refreshRate": 60.08, "size": size}, {"id": "2", "refreshRate": 165.0, "size": size},
                 {"id": "3", "refreshRate": 48.0, "size": size}, {"id": "4", "refreshRate": 59.9, "size": {"width": 1280, "height": 800}}]
        (self.tmp / "layar.json").write_text(json.dumps({"outputs": [
            {"name": f"{name}-1", "enabled": True, "connected": True, "currentModeId": str(mode), "modes": modes}
            for name, mode in current.items()]}))

    def shown(self):
        return {o["name"]: o["currentModeId"] for o in json.loads((self.tmp / "layar.json").read_text())["outputs"]}

    def serve_ollama(self, models):
        self.models = models
        test = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def reply(self, data):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def do_GET(self):
                self.reply({"models": [{"name": m} for m in test.models]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if body["keep_alive"] == 0:
                    test.models.remove(body["model"])
                self.reply({})

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.helper.OLLAMA = f"http://127.0.0.1:{server.server_port}"

    def act(self, *args):
        self.log.write_text("")
        out = io.StringIO()
        with mock.patch.object(self.helper.sys, "argv", ["x", *args]), contextlib.redirect_stdout(out), \
                mock.patch.object(self.helper, "cmd_status", lambda: {"workMode": self.helper.work_mode.current()}):
            self.helper.main()
        return json.loads(out.getvalue())

    def lines(self, word=""):
        return [line for line in self.log.read_text().splitlines() if line.startswith(word)]

    def mode_file(self):
        f = self.run_dir / "chino/mode"
        return f.read_text() if f.exists() else None

    def test_focus_only_holds_notifications(self):
        out = self.act("mode_set", "fokus")
        self.assertEqual((out["ok"], out["workMode"], self.mode_file()), (True, "fokus", "fokus"))
        self.assertEqual(self.lines(), ["systemctl --user start chino-dnd@mode.service"])
        self.assertEqual(self.models, ["qwen"])

    def test_coding_starts_chosen_containers(self):
        out = self.act("mode_set", "ngoding")
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.lines(), ["systemctl --user stop chino-dnd@mode.service", "docker up postgres", "docker up redis"])
        self.act("mode_set", "biasa")
        self.assertEqual(self.running(), ["mysql", "open-webui"])

    def test_gaming(self):
        self.assertTrue(self.act("mode_set", "gaming")["ok"])
        self.assertEqual(self.profile.read_text(), "performance\n")
        self.assertEqual((self.tmp / "daya").read_text(), "performance\n")
        self.assertEqual(self.running(), ["open-webui"])
        self.assertEqual(self.lines("docker"), ["docker stop mysql"])
        self.assertEqual(self.lines("systemctl"), ["systemctl --user start chino-dnd@mode.service"])
        self.assertEqual(self.models, [])
        self.assertEqual(self.lines("layar"), [])

    def test_saving_lowers_only_the_laptop_screen(self):
        self.assertTrue(self.act("mode_set", "hemat")["ok"])
        self.assertEqual(self.profile.read_text(), "low-power\n")
        self.assertEqual(self.shown(), {"eDP-1": "1", "HDMI-1": "2"})
        self.assertEqual(self.models, [])

    def test_normal_returns_everything(self):
        for name in ("gaming", "hemat"):
            with self.subTest(name):
                self.act("mode_set", name)
                out = self.act("mode_set", "biasa")
                self.assertEqual((out["ok"], out["workMode"], self.mode_file()), (True, "biasa", None))
                self.assertEqual(self.profile.read_text(), "balanced\n")
                self.assertEqual(self.shown()["eDP-1"], "2")
                self.assertEqual(self.running(), ["mysql", "open-webui"])
        self.act("mode_set", "biasa")
        self.assertEqual(self.lines(), ["systemctl --user stop chino-dnd@mode.service"])

    def test_switching_remembers_the_first_state(self):
        self.act("mode_set", "gaming")
        self.act("mode_set", "hemat")
        self.act("mode_set", "fokus")  # tidak mengatur laptop, jadi kembali ke semula
        self.assertEqual((self.profile.read_text(), self.shown()["eDP-1"]), ("balanced\n", "2"))
        self.assertEqual(self.running(), ["mysql", "open-webui"])
        self.act("mode_set", "gaming")
        self.act("mode_set", "ngoding")
        self.assertEqual(self.running(), ["mysql", "open-webui", "postgres", "redis"])
        self.act("mode_set", "biasa")
        self.assertEqual(self.running(), ["mysql", "open-webui"])

    def test_own_changes_are_kept(self):
        self.act("mode_set", "hemat")
        self.assertEqual((self.profile.read_text(), self.shown()["eDP-1"], self.running()), ("low-power\n", "1", ["open-webui"]))
        self.profile.write_text("quiet\n")
        self.screen(eDP=3, HDMI=2)
        self.docker(redis="running")
        self.act("mode_set", "biasa")
        self.assertEqual((self.profile.read_text(), self.shown()["eDP-1"]), ("quiet\n", "3"))
        self.assertEqual(self.running(), ["mysql", "open-webui", "redis"])

    def test_one_failure_does_not_stop_the_rest(self):
        (self.tmp / "acer-gagal").touch()
        out = self.act("mode_set", "hemat")
        self.assertFalse(out["ok"])
        self.assertEqual(out["workMode"], "hemat")
        self.assertIn("mode laptop", out["message"])
        self.assertNotIn("container", out["message"])
        self.assertEqual((self.shown()["eDP-1"], self.running(), self.models), ("1", ["open-webui"], []))

    def test_port_used_by_another_project(self):
        (self.tmp / "port-postgres").touch()
        out = self.act("mode_set", "ngoding")
        self.assertFalse(out["ok"])
        self.assertIn("postgres", out["message"])
        self.assertIn("port is already allocated", out["message"])
        self.assertIn("redis", self.running())

    def test_docker_down(self):
        (self.tmp / "docker-mati").touch()
        out = self.act("mode_set", "gaming")
        self.assertFalse(out["ok"])
        self.assertIn("container", out["message"])
        self.assertEqual(self.profile.read_text(), "performance\n")
        self.assertTrue(self.act("mode_set", "fokus")["ok"])  # tidak butuh Docker

    def test_failed_return_can_be_tried_again(self):
        self.act("mode_set", "gaming")
        (self.tmp / "acer-gagal").touch()
        self.assertFalse(self.act("mode_set", "biasa")["ok"])
        (self.tmp / "acer-gagal").unlink()
        self.assertTrue(self.act("mode_set", "biasa")["ok"])
        self.assertEqual(self.profile.read_text(), "balanced\n")

    def test_failed_return_never_undoes_a_later_choice(self):
        """Percobaan ulang hanya lewat klik: DevDock yang dimuat lagi tidak tahu mana pilihan pengguna."""
        self.act("mode_set", "ngoding")
        (self.tmp / "docker-mati").touch()
        self.assertFalse(self.act("mode_set", "biasa")["ok"])
        (self.tmp / "docker-mati").unlink()
        self.docker(postgres="running")  # dinyalakan sendiri oleh pengguna
        self.act("mode_restore")
        self.assertEqual(self.lines("docker"), [])
        self.assertIn("postgres", self.running())

    def test_interrupted_return_is_finished_after_a_reboot(self):
        self.act("mode_set", "hemat")
        with mock.patch.object(self.helper, "set_acer_mode", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.act("mode_set", "biasa")
        shutil.rmtree(self.run_dir / "chino")
        (self.tmp / "sesi").write_text("login-2")
        self.act("mode_restore")
        self.assertEqual((self.profile.read_text(), self.shown()["eDP-1"]), ("balanced\n", "2"))

    def test_screen_failures_are_named(self):
        self.fake("kscreen-doctor", "#!/bin/sh\necho rusak >&2; exit 1\n")
        out = self.act("mode_set", "hemat")
        self.assertFalse(out["ok"])
        self.assertIn("layar (rusak)", out["message"])
        self.assertEqual((self.profile.read_text(), self.running()), ("low-power\n", ["open-webui"]))
        self.assertTrue(self.act("mode_set", "fokus")["ok"])  # tidak menyentuh layar

    def test_return_while_the_screen_is_off(self):
        self.act("mode_set", "hemat")
        data = json.loads((self.tmp / "layar.json").read_text())
        data["outputs"][0]["enabled"] = False
        (self.tmp / "layar.json").write_text(json.dumps(data))
        out = self.act("mode_set", "biasa")
        self.assertFalse(out["ok"])
        self.assertIn("layar (eDP-1 sedang mati)", out["message"])
        data["outputs"][0]["enabled"] = True
        (self.tmp / "layar.json").write_text(json.dumps(data))
        self.assertTrue(self.act("mode_set", "biasa")["ok"])
        self.assertEqual(self.shown()["eDP-1"], "2")

    def test_other_laptops_use_power_profiles(self):
        shutil.rmtree(self.fan)
        self.act("mode_set", "gaming")
        self.assertEqual(self.lines("daya") + self.lines("acer"), ["daya performance"])
        self.act("mode_set", "hemat")
        self.act("mode_set", "biasa")
        self.assertEqual((self.tmp / "daya").read_text().strip(), "balanced")

    def test_shell_restart_keeps_the_mode(self):
        self.act("mode_set", "gaming")
        self.assertTrue(self.act("mode_restore")["ok"])
        self.assertEqual(self.lines(), ["systemctl --user start chino-dnd@mode.service"])
        self.assertEqual(self.mode_file(), "gaming")
        self.act("mode_set", "hemat")
        self.act("mode_restore")
        self.assertEqual(self.lines(), [])

    def test_new_login_returns_to_normal(self):
        """Folder runtime bisa bertahan jika keluar lalu masuk lagi dengan cepat."""
        self.act("mode_set", "gaming")
        self.assertEqual((self.mode_file(), self.running()), ("gaming", ["open-webui"]))
        (self.tmp / "sesi").write_text("login-2")
        self.act("mode_restore")
        self.assertEqual((self.mode_file(), self.profile.read_text()), (None, "balanced\n"))
        self.assertEqual(self.running(), ["mysql", "open-webui"])

    def test_reboot_returns_to_normal_without_starting_containers(self):
        """Container dev-env tidak menyala sendiri saat boot, jadi mode juga tidak menyalakannya."""
        self.act("mode_set", "gaming")
        self.docker(mysql="exited")
        shutil.rmtree(self.run_dir / "chino")
        (self.tmp / "sesi").write_text("login-2")
        self.helper.BOOT_ID.write_text("dua\n")
        self.act("mode_restore")
        self.assertEqual(self.profile.read_text(), "balanced\n")
        self.assertEqual(self.lines("docker"), [])

    def test_restore_without_history_does_nothing(self):
        self.act("mode_restore")
        self.assertEqual(self.lines(), [])

    def test_restore_does_the_work_mode_first(self):
        self.act("mode_set", "gaming")
        (self.tmp / "sesi").write_text("login-2")
        order = []
        with mock.patch.object(self.helper.work_mode, "restore", lambda h: order.append("mode") or {"ok": True}), \
                mock.patch.object(self.helper, "restore_acer_mode", lambda: order.append("acer") or (0, "", "")):
            self.assertTrue(self.act("restore")["ok"])
        self.assertEqual(order, ["mode", "acer"])

    def test_two_docks_restore_once(self):
        self.act("mode_set", "gaming")
        self.log.write_text("")
        (self.run_dir / "chino/mode").unlink()
        (self.tmp / "sesi").write_text("login-2")
        threads = [threading.Thread(target=self.helper.work_mode.restore, args=(self.helper,)) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(self.lines("acer"), ["acer balanced"])
        self.assertEqual(self.lines("docker"), ["docker up mysql"])

    def test_container_list_can_be_changed(self):
        settings = self.home / ".config/chino/modes.json"
        settings.write_text('{"ngoding": ["mongo", "open-webui"]}')
        out = self.act("mode_set", "ngoding")
        self.assertEqual(self.lines("docker"), ["docker up mongo"])
        self.assertIn("open-webui", out["message"])
        settings.write_text("rusak")
        self.act("mode_set", "ngoding")
        self.assertEqual(self.running(), ["mysql", "open-webui", "postgres", "redis"])

    def test_unknown_mode(self):
        for args in (("mode_set", "x"), ("mode_set",)):
            self.assertFalse(self.act(*args)["ok"])
        self.assertEqual((self.lines(), self.mode_file()), ([], None))

    def test_leaves_no_files_in_the_widget(self):
        self.assertFalse((DEVDOCK / "code/__pycache__").exists())


def run_qml_test(body: str, size="width: 400; height: 300"):
    """Menjalankan TestCase QML dengan komponen DevDock."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "tst_uji.qml"
        path.write_text(f'''import QtQuick
import QtTest
import org.kde.kirigami as Kirigami
import "file://{DEVDOCK}/ui"
import "file://{DEVDOCK}/ui/modes.js" as Modes
Item {{ id: page; {size}
{body}
}}''')
        return subprocess.run(["/usr/lib/qt6/bin/qmltestrunner", "-input", path], capture_output=True, text=True, timeout=40,
                              env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"})


COLORS = 'surfaceColor: "#313244"; inputBgColor: "#11111b"; accentColor: "#74c7ec"; textColor: "#cdd6f4"; subtextColor: "#a6adc8"'


@unittest.skipUnless(Path("/usr/lib/qt6/bin/qmltestrunner").exists(), "butuh qmltestrunner")
class ModeCardTest(unittest.TestCase):
    def check(self, r):
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertNotIn("QWARN", r.stdout)

    def test_choices(self):
        self.check(run_qml_test("""
    WorkModeCard { id: card; width: 396; mode: "gaming"; %s }
    SignalSpy { id: chosen; target: card; signalName: "chosen" }
    TestCase { name: "Card"; when: windowShown
        function init() { chosen.clear(); card.busy = false }
        function test_each_choice_sends_its_id() {
            var want = { biasa: "Biasa", fokus: "Fokus", ngoding: "Ngoding", gaming: "Gaming", hemat: "Hemat" }
            var n = 0
            for (var id in want) {
                var b = findChild(card, "work-" + id)
                compare(b.text, want[id])
                compare(b.active, id === "gaming")
                verify(b.width >= 60)
                card.busy = false
                mouseClick(b)
                compare(chosen.count, ++n)
                compare(chosen.signalArguments[n - 1][0], id)
            }
        }
        function test_waits_while_working() {
            card.busy = true
            mouseClick(findChild(card, "work-fokus"))
            compare(chosen.count, 0)
        }
        function test_second_click_is_ignored_until_the_reply() {
            // busy baru berubah setelah perintah dijalankan; klik ganda tidak boleh lolos
            chosen.target = null; chosen.target = card
            mouseClick(findChild(card, "work-fokus")); card.busy = true
            mouseClick(findChild(card, "work-hemat"))
            compare(chosen.count, 1)
        }
        function test_explains_the_active_mode() {
            var seen = {}
            ;["biasa", "fokus", "ngoding", "gaming", "hemat"].forEach(function(m) {
                card.mode = m
                var text = findChild(card, "penjelasan").text
                verify(text.length > 10); verify(!seen[text]); seen[text] = true
            })
            card.mode = "gaming"
        }
    }""" % COLORS))

    def test_panel_text(self):
        self.check(run_qml_test("""
    TestCase { name: "Panel"
        function test_text() {
            compare(Modes.panelText("biasa", 0), "Dev")
            compare(Modes.panelText("biasa", 2), "Dev 2")
            compare(Modes.panelText("fokus", 0), "Dev · Fokus")
            compare(Modes.panelText("gaming", 1), "Dev 1 · Gaming")
            compare(Modes.panelText("entah", 0), "Dev")
        }
    }"""))

    def test_dock_restores_before_reading_the_acer_mode(self):
        """Dua perintah terpisah berjalan bersamaan, jadi urutannya harus di satu panggilan."""
        text = (DEVDOCK / "ui/main.qml").read_text()
        self.assertIn('runHelper("restore", "restore")', text)
        self.assertNotIn('"acer_restore"', text)


@unittest.skipUnless(Path("/usr/lib/qt6/bin/qmltestrunner").exists(), "butuh qmltestrunner")
class HealthRowTest(unittest.TestCase):
    check = ModeCardTest.check

    def test_sentences(self):
        self.check(run_qml_test("""
    HealthRow { id: row; width: 396; %s }
    TestCase { name: "Health"; when: windowShown
        function c(name, ok, note) { return { name: name, ok: ok, text: "teks " + name, fix: ok ? "" : "perbaiki " + name, note: !!note } }
        function line(checks) { row.health = checks; return findChild(row, "kalimat").text }
        function test_sentence() {
            compare(line([c("Swap", true), c("Backup", true)]), "Sistem sehat · 2 pemeriksaan")
            compare(line([c("Swap", true), c("Backup", false)]), "1 masalah: Backup")
            compare(line([c("Disk /", false), c("Backup", false), c("Repo", false, true)]), "2 masalah: Disk /, Backup")
            compare(line([c("Swap", true), c("Repo", false, true)]), "Sistem sehat · 1 catatan: Repo")
            compare(line(null), "Memeriksa sistem...")
            compare(line([]), "Tidak bisa memeriksa")
        }
        function test_details_open_and_copy() {
            line([c("Swap", true), c("Backup", false)])
            verify(!findChild(row, "rincian").visible)
            mouseClick(findChild(row, "kepala"))
            verify(findChild(row, "rincian").visible)
            var fix = findChild(row, "fix-Backup")
            compare(fix.text, "perbaiki Backup")
            verify(fix.readOnly && fix.selectByMouse)
            verify(findChild(row, "fix-Swap") === null)
            wait(600)  // supaya tidak terbaca sebagai klik ganda
            mouseClick(findChild(row, "kepala"))
            verify(!findChild(row, "rincian").visible)
        }
    }""" % COLORS))


class HealthActionTest(FakeLaptop):
    CHECKS = [{"name": "Swap", "ok": True, "text": "ada", "fix": "", "note": False},
              {"name": "Repo", "ok": False, "text": "x", "fix": "git push", "note": True}]

    def setUp(self):
        super().setUp()
        self.load_helper()
        self.helper.HOME = self.tmp / "home"
        self.tool = self.helper.HOME / ".local/bin/chino"
        self.tool.parent.mkdir(parents=True)
        env = mock.patch.dict(os.environ, {**self.env(), "XDG_RUNTIME_DIR": str(self.tmp)})
        env.start()
        self.addCleanup(env.stop)
        self.chino(f"echo '{json.dumps(self.CHECKS)}'; exit 1")

    def chino(self, body):
        self.tool.write_text(f'#!/bin/sh\necho "chino $*" >> "$LOG"\n{body}\n')
        self.tool.chmod(0o755)

    def act(self, *args):
        out = io.StringIO()
        with mock.patch.object(self.helper.sys, "argv", ["x", *args]), contextlib.redirect_stdout(out):
            self.helper.main()
        return json.loads(out.getvalue())

    def test_checks_at_most_every_five_minutes(self):
        for _ in range(2):
            self.assertEqual(self.act("health"), {"ok": True, "health": self.CHECKS})
        self.assertEqual(self.log.read_text(), "chino doctor --json\n")
        saved = self.tmp / "chino/health.json"
        os.utime(saved, (time.time() - 301,) * 2)
        self.act("health")
        self.assertEqual(self.log.read_text().count("chino"), 2)
        self.act("health", "baru")  # tombol periksa ulang
        self.assertEqual(self.log.read_text().count("chino"), 3)

    def test_failure_is_never_healthy(self):
        for body in ("exit 1", "echo rusak", "echo '[]'", "echo '{}'"):
            self.chino(body)
            self.assertEqual(self.act("health"), {"ok": True, "health": []}, body)
        self.tool.unlink()
        self.assertEqual(self.act("health"), {"ok": True, "health": []})


@unittest.skipUnless(Path("/usr/lib/qt6/bin/qmltestrunner").exists(), "butuh qmltestrunner")
class BrightnessTest(unittest.TestCase):
    check = ModeCardTest.check

    def test_drag_and_wheel_both_change_the_brightness(self):
        self.check(run_qml_test("""
    property int real: 50
    BrightnessRow { id: row; width: 380; label: "eDP-1"; labelColor: "white"; textColor: "white"; level: parent.real; from: 5; onChosen: level => parent.real = level }
    SignalSpy { id: chosen; target: row; signalName: "chosen" }
    TestCase { name: "Brightness"; when: windowShown
        function init() { row.parent.real = 50; chosen.clear() }
        function test_wheel() {
            var s = findChild(row, "slider")
            mouseWheel(s, s.width / 2, s.height / 2, 0, 120)
            mouseWheel(s, s.width / 2, s.height / 2, 0, 120)
            tryCompare(chosen, "count", 1, 2000)  // sekali, setelah roda berhenti
            verify(chosen.signalArguments[0][0] > 50)
            compare(chosen.signalArguments[0][0], row.level)
            row.parent.real = 90  // tombol Fn setelah slider dipakai
            compare(findChild(row, "slider").value, 90)
        }
        function test_keyboard_moves_by_five_without_tick_marks() {
            // Tanpa stepSize satu tekanan tombol hanya menggeser 0,1, jadi kecerahan tidak pernah berubah.
            var s = findChild(row, "slider")
            compare(s.Kirigami.StyleHints.tickMarkStepSize, -1)
            s.forceActiveFocus()
            for (var i = 0; i < 3; i++) keyClick(Qt.Key_Right)
            tryCompare(chosen, "count", 1, 2000)
            compare(chosen.signalArguments[0][0], 65)
        }
        function test_drag() {
            var s = findChild(row, "slider")
            mouseDrag(s, s.width / 2, s.height / 2, s.width / 4, 0)
            tryCompare(chosen, "count", 1, 2000)
            verify(chosen.signalArguments[0][0] >= 65)
        }
        function test_new_reading_moves_the_slider_without_sending() {
            row.parent.real = 80
            compare(findChild(row, "slider").value, 80)
            wait(500)
            compare(chosen.count, 0)
        }
    }"""))
