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
