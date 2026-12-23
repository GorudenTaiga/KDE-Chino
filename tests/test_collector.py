"""Pengumpul data Dynamic Island dengan home, /proc, dan program palsu."""
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/share/plasma-dynamic-island/scripts/di-v13-collector.sh"


class CollectorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.home, self.bin, self.proc, self.log = (self.tmp / n for n in ("rumah", "bin", "proc", "log"))
        for d in (self.home, self.bin, self.proc / "net"):
            d.mkdir(parents=True)
        self.log.touch()
        for name in ("stat", "meminfo"):
            shutil.copyfile(f"/proc/{name}", self.proc / name)
        (self.proc / "net/tcp").write_text("  sl  local_address rem_address   st\n")
        # Script mengambil home dari getent, bukan dari $HOME.
        self.fake("getent", f'echo "uji:x:1000:1000::{self.home}:/bin/sh"')
        self.fake("curl", "exit 7")
        self.fake("python3", 'exec /usr/bin/python3 "$@"')
        for name in ("playerctl", "wpctl", "pactl", "nvidia-smi", "pgrep"):
            self.fake(name, "exit 1")

    def fake(self, name, body):
        (self.bin / name).write_text(f'#!/bin/sh\necho "{name} $*" >> "{self.log}"\n{body}\n')
        (self.bin / name).chmod(0o755)

    def process(self, pid, name, children=""):
        task = self.proc / str(pid) / "task" / str(pid + 1)
        task.mkdir(parents=True)
        (self.proc / str(pid) / "comm").write_text(name + "\n")
        (task / "children").write_text(children)

    def start(self):
        env = {"PATH": f"{self.bin}:/usr/bin", "HOME": str(self.home), "USER": "uji", "LANG": "C.UTF-8",
               "XDG_RUNTIME_DIR": str(self.tmp), "DBUS_SESSION_BUS_ADDRESS": "unix:path=/tidak-ada", "DI_PROC": str(self.proc)}
        p = subprocess.Popen(["bash", SCRIPT], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        self.addCleanup(p.wait)
        self.addCleanup(os.killpg, p.pid, signal.SIGTERM)

    def calls(self, name):
        return [line for line in self.log.read_text().splitlines() if line.split()[0] == name]

    def cache(self, name):
        return json.loads((self.home / f".cache/dynamic-island-{name}.json").read_text())

    def test_full_disk_keeps_old_file_and_recovers(self):
        """Batas ukuran file 0 membuat setiap penulisan gagal, seperti disk penuh."""
        function = SCRIPT.read_text().split("write_json() {", 1)[1].split("\n}\n", 1)[0]
        path = self.tmp / "status.json"
        code = f"""set -euo pipefail; declare -A WRITTEN=()
write_json() {{{function}
}}
write_json "{path}" lama
trap '' XFSZ; ulimit -S -f 0
write_json "{path}" baru 2>/dev/null
cat "{path}"
ulimit -S -f unlimited
write_json "{path}" baru
cat "{path}"; ls "{self.tmp}" | grep -c status"""
        r = subprocess.run(["bash", "-c", code], capture_output=True, text=True)
        self.assertEqual(r.stdout.split(), ["lama", "baru", "1"], r.stderr)

    def test_ollama_without_model_is_not_called(self):
        self.process(100, "ollama")
        self.process(200, "bash", "300 ")
        self.start()
        time.sleep(5)
        self.assertEqual(self.calls("curl"), [])
        self.assertIs(self.cache("llm")["loaded"], False)

    def test_loaded_model_is_reported(self):
        self.fake("curl", """case "$*" in *11434/api/ps*) echo '{"models": [{"name": "gemma4:e4b", "context_length": 4096}]}';; *) exit 7;; esac""")
        self.process(100, "ollama")
        self.start()
        time.sleep(2)
        self.assertIs(self.cache("llm")["loaded"], False)
        (self.proc / "100/task/101/children").write_text("400 ")
        time.sleep(5)
        self.assertEqual((self.cache("llm")["loaded"], self.cache("llm")["model"]), (True, "gemma4:e4b"))
        (self.proc / "100/task/101/children").write_text("")
        time.sleep(3)
        self.assertIs(self.cache("llm")["loaded"], False)
        # Widget mengabaikan data yang lebih tua dari yang sudah ditampilkannya.
        self.assertLess(time.time() * 1000 - self.cache("llm")["updated_ms"], 4000)

    def test_lm_studio_port_is_noticed(self):
        (self.proc / "net/tcp").write_text("   0: 0100007F:04D2 00000000:0000 0A 00000000:00000000\n")
        self.start()
        time.sleep(2)
        self.assertTrue(any("1234" in c for c in self.calls("curl")))

    def test_idle_starts_few_programs(self):
        (self.home / ".config").mkdir()
        (self.home / ".config/dynamic-island.env").write_text('DI_USER_NAME="Uji \\" Nama"\n')
        self.start()
        time.sleep(10)
        self.assertLessEqual(len(self.calls("python3")), 5)
        self.assertLessEqual(len(self.calls("pgrep")), 5)
        self.assertEqual(self.cache("install")["action"], "none")
        system = self.cache("sys")
        self.assertTrue(0 < system["ram"] < 100, system)
        self.assertEqual(system["user_name"], 'Uji \\" Nama')

    def test_media_change_is_reported(self):
        self.fake("playerctl", "echo Paused")
        self.start()
        time.sleep(2)
        self.assertIs(self.cache("media")["playing"], False)
        self.fake("playerctl", 'case "$*" in status) echo Playing;; *title) echo Lagu;; *) echo x;; esac')
        time.sleep(4)
        self.assertEqual((self.cache("media")["playing"], self.cache("media")["title"]), (True, "Lagu"))

    def test_running_install_is_reported(self):
        self.fake("pgrep", 'case "$*" in "-x pacman"|*pacman*) echo 4242;; *) exit 1;; esac')
        self.fake("ps", 'echo "pacman -S kitty"')
        self.start()
        time.sleep(3)
        self.assertEqual((self.cache("install")["action"], self.cache("install")["package"]), ("installing", "kitty"))


if __name__ == "__main__":
    unittest.main()
