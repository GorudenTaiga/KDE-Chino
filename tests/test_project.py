"""Membuka proyek: editor, terminal, dan container yang tertulis."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

from tests.test_bridge import HOME, load
from tests.test_krunner import CODE

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/bin/chino-proyek"
# Satu baris ditulis sekaligus: editor, terminal, dan pesan berjalan bersamaan.
LOGGER = '#!/bin/sh\nline=${0##*/}\nfor a; do line="$line|$a"; done\nprintf "%s\\n" "$line" >> "$LOG"\n'
HELPER = """import json, os, sys
with open(os.environ["LOG"], "a") as f: f.write("helper|" + "|".join(sys.argv[1:]) + "\\n")
gagal = sys.argv[2] in os.environ.get("GAGAL", "").split()
print(json.dumps({"ok": not gagal, "message": "port terpakai" if gagal else "Started"}))
"""


class ProjectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.home, self.bin = self.tmp / "home", self.tmp / "bin"
        code = self.home / CODE
        code.mkdir(parents=True)
        (code / "devdock-helper.py").write_text(HELPER)
        for name in ("toko kopi", "alpha", ".rahasia"):
            (self.home / "Projects" / name).mkdir(parents=True)
        (self.home / "Projects/catatan.txt").touch()
        self.log = self.tmp / "log"
        self.log.touch()
        self.bin.mkdir()
        for name in ("code", "kitty", "notify-send", "kdotool"):
            self.fake(name, LOGGER)
        # systemd-run tiruan: catat, lalu jalankan perintahnya
        self.fake("systemd-run", LOGGER + 'while [ "${1#--}" != "$1" ]; do shift; done\nexec "$@"\n')
        self.env = {**os.environ, "HOME": str(self.home), "LOG": str(self.log), "PATH": f"{self.bin}:/usr/bin"}

    def fake(self, name, text):
        (self.bin / name).write_text(text)
        (self.bin / name).chmod(0o755)

    def config(self, data):
        f = self.home / ".config/chino/projects.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(data if isinstance(data, str) else json.dumps(data))

    def run_script(self, *args, **env):
        r = subprocess.run([sys.executable, SCRIPT, *args], env={**self.env, **env}, capture_output=True, text=True, timeout=20)
        self.assertNotIn("Traceback", r.stderr)
        time.sleep(0.3)  # editor dan terminal berjalan lepas
        return r

    def calls(self, name):
        return [l.split("|")[1:] for l in self.log.read_text().splitlines() if l.split("|")[0] == name]

    def test_list(self):
        self.assertEqual(self.run_script("list").stdout, "alpha\ntoko kopi\n")

    def test_no_projects_folder(self):
        shutil.rmtree(self.home / "Projects")
        r = self.run_script("list")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_opens_editor_and_terminal_in_the_folder(self):
        self.assertEqual(self.run_script("open", "toko kopi").returncode, 0)
        path = str(self.home / "Projects/toko kopi")
        self.assertEqual(self.calls("code"), [[path]])
        self.assertEqual(self.calls("kitty"), [["--directory", path]])
        self.assertEqual(self.calls("helper"), [])
        self.assertEqual(self.calls("notify-send"), [])

    def test_runs_outside_the_krunner_service(self):
        """Kalau tidak, editor ikut mati saat layanan KRunner dimulai ulang."""
        self.run_script("open", "alpha")
        for call in self.calls("systemd-run"):
            self.assertIn("--scope", call)
            self.assertIn("--slice=app.slice", call)
        self.assertEqual(len(self.calls("systemd-run")), 2)

    def test_only_listed_containers_start(self):
        self.config({"alpha": {"services": ["postgres", "redis"], "editor": "code --new-window"}})
        self.run_script("open", "alpha")
        self.assertEqual(self.calls("helper"), [["docker_up", "postgres"], ["docker_up", "redis"]])
        self.assertEqual(self.calls("code"), [["--new-window", str(self.home / "Projects/alpha")]])
        self.log.write_text("")
        self.run_script("open", "toko kopi")
        self.assertEqual(self.calls("helper"), [])

    def test_failed_container_does_not_stop_the_rest(self):
        self.config({"alpha": {"services": ["postgres", "redis"]}})
        self.run_script("open", "alpha", GAGAL="postgres")
        self.assertEqual(len(self.calls("code")), 1)
        self.assertEqual(self.calls("helper")[-1], ["docker_up", "redis"])
        (note,) = self.calls("notify-send")
        self.assertIn("postgres: port terpakai", note[-1])

    def test_open_terminal_is_focused_instead(self):
        path = self.home / "Projects/alpha"
        self.fake("kitty", "#!/bin/sh\nsleep 5\n")
        other = subprocess.Popen([self.bin / "kitty", "--directory", str(path) + "-lain"], env=self.env)
        self.addCleanup(lambda: (other.kill(), other.wait()))
        self.run_script("open", "alpha")
        self.assertEqual(self.calls("kdotool"), [])
        self.assertEqual(len([c for c in self.calls("systemd-run") if str(self.bin / "kitty") in c]), 1)
        self.run_script("open", "alpha")
        self.assertEqual(len([c for c in self.calls("systemd-run") if str(self.bin / "kitty") in c]), 1)
        (call,) = self.calls("kdotool")
        self.assertEqual((call[:3], call[4:]), (["search", "--all", "--pid"], ["--class", "kitty", "windowactivate"]))

    def test_missing_editor_is_told_and_terminal_still_opens(self):
        self.config({"alpha": {"editor": "editor-tidak-ada"}})
        self.run_script("open", "alpha")
        self.assertEqual(len(self.calls("kitty")), 1)
        self.assertIn("editor-tidak-ada", self.calls("notify-send")[0][-1])

    def test_broken_settings_still_open_the_project(self):
        for bad in ("{rusak", "[]", {"alpha": []}, {"alpha": {"services": "postgres"}}, {"alpha": {"editor": 5}}, {"alpha": {"editor": "a 'b"}}):
            with self.subTest(bad=bad):
                self.log.write_text("")
                self.config(bad)
                self.run_script("open", "alpha")
                self.assertEqual(len(self.calls("code")), 1)
                self.assertEqual(self.calls("helper"), [])
                self.assertIn("projects.json", self.calls("notify-send")[0][-1])

    def test_only_folders_in_projects_open(self):
        for name in ("..", ".", "", ".rahasia", "../../etc", "catatan.txt", "tidak ada"):
            with self.subTest(name=name):
                self.assertNotEqual(self.run_script("open", name).returncode, 0)
        self.assertEqual(self.calls("code") + self.calls("kitty"), [])


class KRunnerProjectTest(unittest.TestCase):
    def setUp(self):
        self.krunner = load("chino_krunner", "chino-krunner-service.py")
        self.started = []
        self.krunner.subprocess = types.SimpleNamespace(Popen=lambda args, **k: self.started.append(args))
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("toko kopi", "alpha", "alpha-web", ".git"):
            (folder / name).mkdir()
        self.krunner.PROJECTS = folder
        self.runner = next(c for c in vars(self.krunner).values() if isinstance(c, type) and hasattr(c, "Run"))

    def found(self, query):
        return [r[0] for r in self.runner.Match(None, query) if r[0].startswith("proyek:")]

    def test_match(self):
        self.assertEqual(self.found("proyek"), ["proyek:alpha", "proyek:alpha-web", "proyek:toko kopi"])
        self.assertEqual(self.found("Proyek KOPI"), ["proyek:toko kopi"])
        self.assertEqual(self.found("proyek alpha"), ["proyek:alpha", "proyek:alpha-web"])
        self.assertEqual(self.found("proyeksi"), [])
        self.assertEqual(self.found("alpha"), [])
        self.krunner.PROJECTS = Path("/tidak/ada")
        self.assertEqual(self.found("proyek"), [])

    def test_run(self):
        self.runner.Run(None, "proyek:toko kopi", "")
        self.assertEqual(self.started, [[str(HOME / ".local/bin/chino-proyek"), "open", "toko kopi"]])


if __name__ == "__main__":
    unittest.main()
