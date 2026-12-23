"""Tes `chino apply` dan `chino sync` dengan repo dan home sementara."""
import json
import os
import random
import shutil
import string
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from chinolib import files, manifest
from chinolib.errors import ChinoError

ROOT = Path(__file__).resolve().parent.parent
PLASMOIDS = ".local/share/plasma/plasmoids"
MANIFEST = """
mirror = [".local/share/plasma/plasmoids/*"]

[[rule]]
path = ".config/rpc.json"
mode = "once"

[[rule]]
path = ".config/Code - OSS/User/settings.json"
keep = [["workbench.colorTheme"], ["nested", "warna"]]

[[rule]]
path = ".local/share/applications/*.desktop"
template = true

[[link]]
src = "assets/wallpapers"
dst = "Pictures/Wallpapers"

[[link]]
src = "assets/icon.svg"
dst = ".local/share/icons/a.svg"

[[link]]
src = "assets/icon.svg"
dst = ".local/share/icons/b.svg"
mode = "oneway"

[[link]]
src = "assets/wallpapers/satu.png"
dst = "usr/share/sddm/latar.png"
root = "system"
"""
CODE = """{
  // komentar pengguna
  "editor.fontSize": 13,
  "workbench.colorTheme": "Mocha",
  "nested": { "warna": "biru", "lain": [1, 2] },
}
"""


class FilesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.repo, self.home = self.tmp / "repo", self.tmp / "rumah saya"
        self.home.mkdir()
        self.put(self.repo / "home/.zshrc", "alias a=b\n")
        self.put(self.repo / "home/.local/bin/alat", "#!/bin/sh\n", 0o755)
        self.put(self.repo / "home/.config/rpc.json", "{}\n")
        self.put(self.repo / "home/.config/Code - OSS/User/settings.json", CODE)
        self.put(self.repo / "home/.local/share/applications/x.desktop", "Exec=@HOME@/.local/bin/alat\n")
        self.put(self.repo / f"home/{PLASMOIDS}/local.a/main.qml", "Item {}\n")
        self.put(self.repo / "assets/wallpapers/satu.png", "png")
        self.put(self.repo / "assets/icon.svg", "<svg/>")
        self.put(self.repo / "manifest.toml", MANIFEST)
        self.put(self.repo / ".gitignore", (ROOT / ".gitignore").read_text())
        shutil.copy2(ROOT / "chino", self.repo / "chino")
        shutil.copytree(ROOT / "chinolib", self.repo / "chinolib", ignore=shutil.ignore_patterns("__pycache__"))
        for cmd in (["init", "-q"], ["add", "-A"],
                    ["-c", "user.name=uji", "-c", "user.email=uji@localhost", "commit", "-qm", "awal"]):
            subprocess.run(["git", "-C", self.repo, *cmd], check=True, env={**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null"})
        self.settings = self.home / ".config/Code - OSS/User/settings.json"

    @staticmethod
    def put(path, text, mode=0o644):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(mode)

    def chino(self, *args, answer=""):
        env = {"PATH": os.environ["PATH"], "HOME": str(self.home), "LANG": "C.UTF-8",
               "XDG_STATE_HOME": str(self.home / ".local/state"), "PYTHONDONTWRITEBYTECODE": "1"}
        return subprocess.run([self.repo / "chino", *args], env=env, input=answer, capture_output=True, text=True)

    def ok(self, *args, **kw):
        r = self.chino(*args, **kw)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def apply(self):
        return self.ok("apply", "--yes", "--only", "files")

    def changes(self):
        return [(c.kind, str(c.entry.dst.relative_to(self.home)))
                for c in files.diff(manifest.load(self.repo).entries(self.home))]

    def backups(self, rel):
        return list((self.home / ".local/state/chino/backup").glob(f"*/{rel}"))

    def repo_status(self):
        return subprocess.run(["git", "-C", self.repo, "status", "--porcelain"], capture_output=True, text=True).stdout

    # --- apply ---
    def test_apply_then_diff_is_empty(self):
        self.apply()
        self.assertEqual(self.changes(), [])
        self.assertEqual((self.home / "Pictures/Wallpapers/satu.png").read_text(), "png")
        self.assertFalse((self.home / "usr").exists())  # tautan system tidak dipasang ke home

    def test_dry_run_writes_nothing(self):
        out = self.ok("apply", "--dry-run", "--only", "files")
        self.assertIn(".zshrc", out)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_declined_prompt_writes_nothing(self):
        for answer in ("n\n", "\n", ""):
            with self.subTest(answer=answer):
                self.chino("apply", "--only", "files", answer=answer)
                self.assertEqual(list(self.home.iterdir()), [])
        self.ok("apply", "--only", "files", answer="y\n")
        self.assertTrue((self.home / ".zshrc").is_file())

    def test_overwritten_file_is_in_backup(self):
        self.put(self.home / ".zshrc", "milik saya\n")
        out = self.apply()
        (copy,) = self.backups(".zshrc")
        self.assertEqual(copy.read_text(), "milik saya\n")
        self.assertIn(str(copy.parent), out)

    def test_removed_mirror_file_is_in_backup(self):
        self.put(self.home / PLASMOIDS / "local.a/lama.qml", "lama")
        self.put(self.home / PLASMOIDS / "local.a/__pycache__/x.pyc", "x")
        self.apply()
        self.assertFalse((self.home / PLASMOIDS / "local.a/lama.qml").exists())
        self.assertEqual(self.backups(f"{PLASMOIDS}/local.a/lama.qml")[0].read_text(), "lama")
        self.assertTrue((self.home / PLASMOIDS / "local.a/__pycache__/x.pyc").exists())

    def test_foreign_plasmoid_kept(self):
        foreign = self.home / PLASMOIDS / "local.chino.dailyscrum/main.qml"
        self.put(foreign, "scrum")
        self.apply()
        self.ok("sync")
        self.assertEqual(foreign.read_text(), "scrum")
        self.assertFalse((self.repo / f"home/{PLASMOIDS}/local.chino.dailyscrum").exists())

    def test_unlisted_files_untouched(self):
        other = self.home / ".config/lain/rahasia.conf"
        self.put(other, "x", 0o600)
        before = other.stat()
        out = self.apply() + self.ok("sync")
        self.assertNotIn("rahasia.conf", out)
        self.assertEqual((other.read_text(), other.stat().st_mtime_ns), ("x", before.st_mtime_ns))

    def test_failed_copy_leaves_old_file(self):
        self.put(self.home / ".zshrc", "milik saya\n")
        entries = manifest.load(self.repo).entries(self.home)
        with mock.patch("os.replace", side_effect=OSError(28, "No space left on device")):
            with self.assertRaisesRegex(ChinoError, "No space left"):
                files.apply(files.diff(entries), self.tmp / "cadangan")
        self.assertEqual((self.home / ".zshrc").read_text(), "milik saya\n")
        self.assertEqual([p for p in self.home.rglob("*chino-tmp*")], [])
        self.apply()  # menjalankan ulang menyelesaikan sisanya
        self.assertEqual(self.changes(), [])

    def test_nothing_overwritten_when_backup_fails(self):
        self.put(self.home / ".zshrc", "milik saya\n")
        blocked = self.tmp / "berkas"
        blocked.write_text("bukan folder")
        with self.assertRaises(ChinoError):
            files.apply(files.diff(manifest.load(self.repo).entries(self.home)), blocked / "cadangan")
        self.assertEqual((self.home / ".zshrc").read_text(), "milik saya\n")

    def test_executable_bit_kept(self):
        self.apply()
        tool = self.home / ".local/bin/alat"
        self.assertTrue(os.access(tool, os.X_OK))
        tool.chmod(0o644)
        self.assertEqual(self.changes(), [("beda", ".local/bin/alat")])
        self.apply()
        self.assertTrue(os.access(tool, os.X_OK))

    def test_private_mode_kept(self):
        self.put(self.home / ".zshrc", "milik saya\n", 0o600)
        self.apply()
        self.assertEqual((self.home / ".zshrc").stat().st_mode & 0o777, 0o600)

    def test_secret_in_widget_or_kde_setting_is_refused(self):
        rng = random.Random(1)
        key = "AKIA" + "".join(rng.choices(string.ascii_uppercase + "234567", k=16))
        panel = ("[Containments][1]\nactivityId=a\nlastScreen=0\nlocation=0\nplugin=org.kde.plasma.folder\n\n"
                 "[Containments][1][Applets][2]\nplugin=widget.lain\n\n"
                 "[Containments][1][Applets][2][Configuration][General]\nserverPassword=abc\nurl=%s\n")
        conf = self.home / ".config/plasma-org.kde.plasma.desktop-appletsrc"
        self.apply()
        self.put(self.repo / "layout/plasma.json", '{"desktops": [], "panels": []}')
        self.put(conf, panel % f"https://x/?aws={key}")
        self.put(self.home / ".zshrc", "export LAIN=1\n")
        before = self.repo_status()
        r = self.chino("sync")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("layout/plasma.json", r.stderr)
        self.assertNotIn(key, r.stdout + r.stderr)
        self.assertEqual(self.repo_status(), before)
        self.put(conf, panel % "https://x/")
        self.ok("sync")
        saved = (self.repo / "layout/plasma.json").read_text()
        self.assertIn("https://x/", saved)
        self.assertNotIn("serverPassword", saved)

    def test_layout_in_apply_and_sync(self):
        conf = self.home / ".config/plasma-org.kde.plasma.desktop-appletsrc"
        self.put(conf, "[Containments][1]\nItemGeometriesHorizontal=Applet-2:0,0,160,160,0;\nactivityId=a\nlastScreen=0\n"
                       "location=0\nplugin=org.kde.plasma.folder\nwallpaperplugin=org.kde.image\n\n"
                       "[Containments][1][Applets][2]\nimmutability=1\nplugin=org.kde.plasma.clearclock\n")
        self.put(self.repo / "layout/plasma.json", '{"desktops": [], "panels": []}')
        self.ok("sync")
        saved = json.loads((self.repo / "layout/plasma.json").read_text())
        self.assertEqual(saved["desktops"][0]["widgets"][0]["plugin"], "org.kde.plasma.clearclock")
        self.assertIn("Tidak ada perbedaan", self.ok("apply", "--dry-run", "--only", "layout"))
        saved["desktops"][0]["widgets"][0]["geometry"] = [16, 16, 160, 160]
        self.put(self.repo / "layout/plasma.json", json.dumps(saved))
        self.assertIn("ubah org.kde.plasma.clearclock", self.ok("apply", "--dry-run", "--only", "layout"))
        self.assertIn("Applet-2:0,0,160,160", conf.read_text())
        self.ok("layout", "apply", "--yes")
        self.assertIn("Applet-2:16,16,160,160", conf.read_text())

    @unittest.skipUnless(shutil.which("kwriteconfig6"), "butuh KDE")
    def test_kde_settings_in_apply_and_sync(self):
        row = '[{"file": "kwinrc", "group": ["Plugins"], "key": "blurEnabled", "value": "%s"}]'
        self.put(self.repo / "layout/kde.json", row % "false")
        self.assertIn("blurEnabled", self.ok("apply", "--dry-run"))
        self.assertFalse((self.home / ".config/kwinrc").exists())
        self.ok("apply", "--yes")
        self.assertIn("blurEnabled=false", (self.home / ".config/kwinrc").read_text())
        self.assertIn("Tidak ada perbedaan", self.ok("apply", "--yes"))
        (self.home / ".config/kwinrc").write_text("[Plugins]\nblurEnabled=true\n")
        self.ok("sync")
        self.assertEqual(json.loads((self.repo / "layout/kde.json").read_text())[0]["value"], "true")

    # --- aturan ---
    def test_once_keeps_existing(self):
        self.apply()
        rpc = self.home / ".config/rpc.json"
        self.assertEqual(rpc.read_text(), "{}\n")
        rpc.write_text('{"client_id": "pribadi"}\n')
        self.apply()
        self.ok("sync")
        self.assertIn("pribadi", rpc.read_text())
        self.assertEqual(self.repo_status(), "")

    def test_keep_paths_survive_apply_and_sync(self):
        self.apply()
        self.settings.write_text(CODE.replace("Mocha", "Latte").replace("biru", "merah"))
        self.assertEqual(self.changes(), [])
        self.settings.write_text(self.settings.read_text().replace("13", "15"))
        self.ok("sync")
        self.assertEqual((self.repo / "home/.config/Code - OSS/User/settings.json").read_text(), CODE.replace("13", "15"))
        self.put(self.repo / "home/.config/Code - OSS/User/settings.json", CODE.replace("13", "17"))
        self.apply()
        text = self.settings.read_text()
        for part in ("17", "Latte", "merah", "// komentar pengguna"):
            self.assertIn(part, text)

    def test_keep_ignores_formatting(self):
        self.apply()
        self.settings.write_text(json.dumps({"nested": {"lain": [1, 2], "warna": "x"}, "editor.fontSize": 13,
                                             "workbench.colorTheme": "Latte"}))
        self.assertEqual(self.changes(), [])

    def test_invalid_json_stops_with_filename(self):
        self.put(self.settings, "{ rusak")
        r = self.chino("apply", "--yes", "--only", "files")
        self.assertEqual(r.returncode, 1)
        self.assertIn("settings.json", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(self.settings.read_text(), "{ rusak")

    def test_template_roundtrip(self):
        self.apply()
        desktop = self.home / ".local/share/applications/x.desktop"
        self.assertEqual(desktop.read_text(), f"Exec={self.home}/.local/bin/alat\n")
        desktop.write_text(desktop.read_text() + "Terminal=false\n")
        self.ok("sync")
        self.assertEqual((self.repo / "home/.local/share/applications/x.desktop").read_text(),
                         "Exec=@HOME@/.local/bin/alat\nTerminal=false\n")

    # --- sync ---
    def test_sync_then_diff_is_empty(self):
        self.apply()
        (self.home / ".zshrc").write_text("alias c=d\n")
        self.put(self.home / PLASMOIDS / "local.a/baru.qml", "baru")
        (self.home / "Pictures/Wallpapers/satu.png").write_text("png2")
        self.ok("sync")
        self.assertEqual(self.changes(), [])
        self.assertEqual((self.repo / "home/.zshrc").read_text(), "alias c=d\n")
        self.assertEqual((self.repo / f"home/{PLASMOIDS}/local.a/baru.qml").read_text(), "baru")
        self.assertEqual((self.repo / "assets/wallpapers/satu.png").read_text(), "png2")

    def test_sync_keeps_repo_version_in_backup(self):
        self.apply()
        (self.repo / "home/.zshrc").write_text("belum di-commit\n")
        self.ok("sync")
        self.assertEqual(self.backups("repo/home/.zshrc")[0].read_text(), "belum di-commit\n")

    def test_sync_does_not_delete_from_repo(self):
        self.apply()
        (self.home / ".zshrc").unlink()
        out = self.ok("sync")
        self.assertTrue((self.repo / "home/.zshrc").is_file())
        self.assertIn(".zshrc", out)

    def test_oneway_link_is_not_synced(self):
        self.apply()
        (self.home / ".local/share/icons/b.svg").write_text("diubah tema lain")
        self.ok("sync")
        self.assertEqual((self.repo / "assets/icon.svg").read_text(), "<svg/>")

    def test_sync_adds_new_path(self):
        self.apply()
        self.put(self.home / ".config/baru dir/a.conf", "a")
        self.put(self.home / "Pictures/Wallpapers/dua.png", "dua")
        self.put(self.home / "Pictures/Wallpapers/token.txt", "x")
        out = self.ok("sync")
        self.assertIn("dua.png", out)  # disebutkan, belum disimpan
        self.assertNotIn("token.txt", out)  # diabaikan .gitignore
        self.assertFalse((self.repo / "assets/wallpapers/dua.png").exists())
        self.ok("sync", str(self.home / ".config/baru dir"), str(self.home / "Pictures/Wallpapers/dua.png"))
        self.assertEqual((self.repo / "home/.config/baru dir/a.conf").read_text(), "a")
        self.assertEqual((self.repo / "assets/wallpapers/dua.png").read_text(), "dua")
        self.assertEqual(self.changes(), [])

    def test_sync_refuses_bad_paths(self):
        self.put(self.home / ".config/chino/bridge-token", "x")
        self.put(self.home / ".config/chino/restic-password", "x")
        self.put(self.tmp / "luar.txt", "x")
        for path in (self.home / ".config/chino/restic-password", self.home / ".config/chino/bridge-token", self.tmp / "luar.txt", self.home / "tidak-ada"):
            with self.subTest(path=path.name):
                r = self.chino("sync", str(path))
                self.assertEqual(r.returncode, 1)
                self.assertIn(path.name, r.stderr)
        self.assertEqual(self.repo_status(), "")

    def test_sync_refuses_secret(self):
        self.apply()
        rng = random.Random(1)
        key = "AKIA" + "".join(rng.choices(string.ascii_uppercase + "234567", k=16))
        (self.home / ".zshrc").write_text(f"export AWS_ACCESS_KEY_ID={key}\n")
        (self.home / ".local/bin/alat").write_text("#!/bin/sh\necho\n")
        r = self.chino("sync")
        self.assertEqual(r.returncode, 1)
        self.assertIn(".zshrc", r.stderr)
        self.assertNotIn(key, r.stdout + r.stderr)
        self.assertEqual(self.repo_status(), "")


if __name__ == "__main__":
    unittest.main()
