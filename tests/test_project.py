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


class ProjectCase(unittest.TestCase):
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
        self.env = {**os.environ, "HOME": str(self.home), "LOG": str(self.log), "PATH": f"{self.bin}:/usr/bin",
                    "CHINO_UMUM_DISK": str(self.tmp / "tidak-ada")}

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


class ProjectTest(ProjectCase):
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


class DevTest(ProjectCase):
    """Server pengembangan: dijalankan di terminal proyek, lalu alamatnya dibuka di browser."""

    def setUp(self):
        super().setUp()
        self.path = self.home / "Projects/alpha"

    def package(self, manager="npm", installed=True, name="package.json"):
        (self.path / name).write_text(json.dumps({"scripts": {"dev": "next dev"}}))
        if manager == "pnpm":
            (self.path / "pnpm-lock.yaml").touch()
        if installed:
            (self.path / ("vendor" if name == "composer.json" else "node_modules")).mkdir(exist_ok=True)

    def handed_over(self):
        self.log.write_text("")
        self.run_script("open", "alpha")
        (call,) = self.calls("kitty")
        self.assertEqual(call[:2], ["--directory", str(self.path)])
        if not call[2:]:
            return "", ""
        self.assertEqual(call[2:4], ["kitten", "run-shell"])
        self.assertEqual(len(call), 5)
        _, name, command = call[4].split("=", 2)
        return {"CHINO_JALANKAN": "jalan", "CHINO_SIAPKAN": "tulis"}[name], command

    def test_dev_script_runs(self):
        self.assertEqual(self.handed_over(), ("", ""))
        self.package()
        self.assertEqual(self.handed_over(), ("jalan", "npm run dev"))
        self.package("pnpm")
        self.assertEqual(self.handed_over(), ("jalan", "pnpm run dev"))
        self.package(name="composer.json")
        self.assertEqual(self.handed_over(), ("jalan", "composer run dev"))

    def test_missing_packages_are_only_offered(self):
        self.package(installed=False)
        self.assertEqual(self.handed_over(), ("tulis", "npm install && npm run dev"))

    def test_can_be_changed_or_turned_off(self):
        self.package()
        self.config({"alpha": {"dev": False}})
        self.assertEqual(self.handed_over(), ("", ""))
        self.config({"alpha": {"dev": "make jalan"}})
        self.assertEqual(self.handed_over(), ("jalan", "make jalan"))

    def test_broken_package_file(self):
        (self.path / "package.json").write_text("{rusak")
        self.assertEqual(self.handed_over(), ("", ""))

    def test_browser_opens_the_port_of_this_terminal(self):
        self.package()
        self.fake("xdg-open", LOGGER)
        self.fake("chino-proxy", LOGGER)
        server = "import socket,time; s=socket.socket(); s.bind(('127.0.0.1',0)); s.listen(); open('%s','w').write(str(s.getsockname()[1])); time.sleep(6)" % (self.tmp / "port")
        (self.tmp / "server.py").write_text(server)
        self.fake("kitty", f"#!/bin/sh\n{sys.executable} {self.tmp}/server.py\n")
        self.run_script("open", "alpha", CHINO_PROYEK_PORT_MAKS="65536")
        port = (self.tmp / "port").read_text()
        self.assertEqual(self.calls("xdg-open"), [[f"http://localhost:{port}"]])
        self.assertEqual(self.calls("chino-proxy"), [["add", "alpha", port]])

        # Dengan "https": true di projects.json, langsung buka https://beta.localhost
        beta = self.home / "Projects/beta"
        (beta / "node_modules").mkdir(parents=True)
        (beta / "package.json").write_text(json.dumps({"scripts": {"dev": "next dev"}}))
        self.log.write_text("")
        self.config({"beta": {"https": True}})
        self.run_script("open", "beta", CHINO_PROYEK_PORT_MAKS="65536")
        self.assertEqual(self.calls("xdg-open"), [["https://beta.localhost"]])


class UmumTest(ProjectCase):
    """Partisi Windows yang biasanya tertutup."""

    def setUp(self):
        super().setUp()
        self.mount, self.device, self.mounts = self.tmp / "Umum", self.tmp / "disk", self.tmp / "mounts"
        for name, marker in (("Mardawa/spmb-go", "go.mod"), ("Mardawa/portal", "package.json"), ("RandomProjects/portfolio", ".git"),
                             ("RandomProjects/portfolio/packages/ui", "package.json"), ("toko", "artisan"), ("Mardawa/dokumen", "surat.docx"),
                             ("Mardawa/portal/node_modules/react", "package.json"), ("$RECYCLE.BIN/lama", "go.mod")):
            folder = self.mount / "Projects" / name
            folder.mkdir(parents=True, exist_ok=True)
            (folder / marker).touch()
        self.device.touch()
        self.close()
        self.fake("busctl", LOGGER + f"""[ -n "$DITOLAK" ] && {{ echo "Call failed: $DITOLAK" >&2; exit 1; }}
echo "{self.device} {self.mount} ntfs3 rw 0 0" > {self.mounts}
echo 's "{self.mount}"'
""")
        self.env |= {"CHINO_UMUM_DISK": str(self.device), "CHINO_UMUM_MOUNTS": str(self.mounts)}

    def close(self):
        self.mounts.write_text("/dev/lain / ext4 rw 0 0\n")

    def open(self):
        self.mounts.write_text(f"{self.device} {self.mount} ntfs3 rw 0 0\n")

    ALL = "alpha\ntoko kopi\nUmum/Mardawa/portal\nUmum/Mardawa/spmb-go\nUmum/RandomProjects/portfolio\nUmum/toko\n"

    def test_list(self):
        self.assertEqual(self.run_script("list").stdout, "alpha\ntoko kopi\n")
        self.open()
        self.assertEqual(self.run_script("list").stdout, self.ALL)

    def test_names_are_remembered_while_closed(self):
        self.open()
        self.run_script("list")
        self.close()
        self.assertEqual(self.run_script("list").stdout, self.ALL)
        self.assertEqual(self.calls("busctl"), [])
        self.device.unlink()  # disknya tidak ada sama sekali
        self.assertEqual(self.run_script("list").stdout, "alpha\ntoko kopi\n")

    def test_broken_memory(self):
        self.open()
        self.run_script("list")
        self.close()
        (self.home / ".local/state/chino/proyek-umum.json").write_text("{rusak")
        self.assertEqual(self.run_script("list").stdout, "alpha\ntoko kopi\n")

    def test_opened_only_when_needed(self):
        self.open()
        self.run_script("list")
        self.run_script("open", "Umum/Mardawa/spmb-go")
        self.assertEqual(self.calls("busctl"), [])
        self.close()
        self.run_script("open", "alpha")
        self.assertEqual(self.calls("busctl"), [])
        self.log.write_text("")
        self.assertEqual(self.run_script("open", "Umum/Mardawa/spmb-go").returncode, 0)
        self.assertEqual(len(self.calls("busctl")), 1)
        self.assertEqual(self.calls("code"), [[str(self.mount / "Projects/Mardawa/spmb-go")]])
        self.assertEqual(self.calls("notify-send"), [])

    def test_refused_or_broken_disk_opens_nothing(self):
        self.open()
        self.run_script("list")
        self.close()
        for error, told in (("Not authorized to perform operation", "password"), ("wrong fs type, bad option, bad superblock", "Windows")):
            with self.subTest(error=error):
                self.log.write_text("")
                self.assertEqual(self.run_script("open", "Umum/toko", DITOLAK=error).returncode, 1)
                self.assertEqual(self.calls("code") + self.calls("kitty"), [])
                self.assertIn(told, self.calls("notify-send")[0][-1])
                self.assertEqual(len(self.calls("busctl")), 1)

    def test_project_removed_from_windows(self):
        self.open()
        self.run_script("list")
        self.close()
        shutil.rmtree(self.mount / "Projects/toko")
        self.assertEqual(self.run_script("open", "Umum/toko").returncode, 1)
        self.assertEqual(self.calls("code"), [])
        self.assertIn("tidak ada", self.calls("notify-send")[0][-1])

    def test_only_known_projects_open(self):
        self.open()
        for name in ("Umum/..", "Umum/", "Umum/Mardawa", "Umum/../../etc", "Umum/Mardawa/dokumen"):
            with self.subTest(name=name):
                self.assertNotEqual(self.run_script("open", name).returncode, 0)
        self.assertEqual(self.calls("code"), [])

    def test_first_time(self):
        self.assertEqual(self.run_script("umum").returncode, 0)
        self.assertIn("4 proyek", " ".join(self.calls("notify-send")[0]))
        self.close()
        self.assertEqual(self.run_script("list").stdout, self.ALL)

    def test_settings_by_folder_name(self):
        self.open()
        self.config({"spmb-go": {"editor": "code --baru"}})
        self.run_script("open", "Umum/Mardawa/spmb-go")
        self.assertEqual(self.calls("code")[0][0], "--baru")


class KRunnerProjectTest(unittest.TestCase):
    def setUp(self):
        self.krunner = load("chino_krunner", "chino-krunner-service.py")
        self.disk = Path(self.enterContext(tempfile.TemporaryDirectory()))
        umum = self.krunner.chino_umum
        umum.DEVICE, umum.MOUNTS, umum.CACHE = self.disk / "disk", self.disk / "mounts", self.disk / "ingatan.json"
        umum.MOUNTS.touch()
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
        self.runner.Run(None, "umum:buka", "")
        self.assertEqual(self.started[1:], [[str(HOME / ".local/bin/chino-proyek"), "umum"]])

    def umum(self, query):
        return [(r[0], r[1], r[5]["subtext"]) for r in self.runner.Match(None, query) if "mum" in r[0]]

    def test_umum(self):
        self.assertEqual(self.umum("proyek"), [])  # tidak ada disknya
        (self.disk / "disk").touch()
        self.assertEqual([r[0] for r in self.umum("proyek")], ["umum:buka"])
        repo = self.disk / "Umum/Projects/Mardawa/portal"
        repo.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        (repo / "baru.txt").touch()
        (self.disk / "mounts").write_text(f"{self.disk}/disk {self.disk}/Umum ntfs3 rw 0 0\n")
        self.assertEqual(self.umum("proyek port")[0][:2], ("proyek:Umum/Mardawa/portal", "Buka proyek portal"))
        end = time.time() + 5
        while "1 perubahan" not in self.umum("proyek port")[0][2] and time.time() < end:
            time.sleep(0.05)
        self.assertEqual(self.umum("proyek port")[0][2], "Umum/Mardawa · 1 perubahan belum di-commit")
        (self.disk / "mounts").write_text("")
        self.assertEqual(self.umum("proyek port")[0][2], "Umum/Mardawa · Umum akan dibuka dulu")
        self.assertEqual([r[0] for r in self.umum("proyek entah")], ["umum:buka"])
        self.assertEqual(self.umum("alpha"), [])


if __name__ == "__main__":
    unittest.main()
