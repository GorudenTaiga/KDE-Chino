"""Tes chino-backup memakai restic asli di folder sementara."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/bin/chino-backup"


class BackupTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.home = self.dir / "home"
        self.state = self.dir / "state"
        self.repo = self.dir / "mount/repo"
        self.mounted = self.dir / "mounted"
        self.notes = self.dir / "notes"
        stubs = self.dir / "stubs"
        for d in (self.home / "data", self.state, self.repo.parent, stubs):
            d.mkdir(parents=True)
        (self.home / ".zshrc").write_text("alias halo='echo halo'\n")
        (self.home / "data/catatan ku.txt").write_text("isi penting\n")
        self.password = self.dir / "password"
        self.password.write_text("sandi-uji\n")
        self._stub(stubs / "mountpoint", f'[ -e "{self.mounted}" ]')
        self._stub(stubs / "notify-send", f'printf "%s\\n" "$*" >> "{self.notes}"')
        self.env = {
            "HOME": str(self.home),
            "USER": "uji",
            "PATH": f"{stubs}:{os.environ['PATH']}",
            "CHINO_BACKUP_MOUNT": str(self.repo.parent),
            "CHINO_BACKUP_REPO": str(self.repo),
            "CHINO_BACKUP_STATE": str(self.state),
            "CHINO_BACKUP_SOURCES": f"{self.home / '.zshrc'}:{self.home / 'data'}:{self.home / 'tidak-ada'}",
            "CHINO_BACKUP_EXCLUDES": str(ROOT / "home/.config/chino/backup-excludes.txt"),
            "RESTIC_PASSWORD_FILE": str(self.password),
            "RESTIC_CACHE_DIR": str(self.dir / "cache"),
        }

    def _stub(self, path, body):
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def mount(self, init=True):
        self.mounted.touch()
        if init:
            self.restic("init")

    def restic(self, *args):
        r = subprocess.run(["restic", "-r", str(self.repo), *args], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def chino(self, *args):
        return subprocess.run([str(SCRIPT), *args], env=self.env, capture_output=True, text=True)

    def set_last_success(self, age_seconds):
        value = str(int(time.time()) - age_seconds)
        (self.state / "last-success").write_text(value + "\n")
        return value

    def last_success(self):
        return (self.state / "last-success").read_text().strip()

    def notifications(self):
        return self.notes.read_text().splitlines() if self.notes.exists() else []

    def snapshots(self):
        return self.restic("snapshots", "--json").count('"short_id"')

    def test_run_then_restore(self):
        self.mount()
        before = int(time.time())
        r = self.chino("run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertGreaterEqual(int(self.last_success()), before)
        out = self.dir / "pulih"
        self.restic("restore", "latest", "--target", str(out))
        restored = out / str(self.home / "data/catatan ku.txt").lstrip("/")
        self.assertEqual(restored.read_text(), "isi penting\n")
        self.assertEqual(self.notifications(), [])

    def test_restore_test_command(self):
        self.mount()
        self.chino("run")
        r = self.chino("restore-test")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("restore-test: cocok", r.stdout)

    def test_restore_test_fails_without_backup(self):
        self.mount()
        self.assertNotEqual(self.chino("restore-test").returncode, 0)

    def test_unmounted_skips(self):
        value = self.set_last_success(2 * 86400)
        r = self.chino("run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.repo.exists())
        self.assertEqual(self.last_success(), value)
        self.assertEqual(self.notifications(), [])

    def test_unmounted_warns_after_3_days(self):
        self.set_last_success(4 * 86400)
        self.assertEqual(self.chino("run").returncode, 0)
        self.assertEqual(self.chino("run").returncode, 0)
        self.assertEqual(len(self.notifications()), 1)

    def test_recent_backup_skips(self):
        self.mount()
        self.set_last_success(3600)
        self.assertEqual(self.chino("run").returncode, 0)
        self.assertEqual(self.snapshots(), 0)

    def test_failure_not_recorded(self):
        self.mount()
        value = self.set_last_success(2 * 86400)
        self.password.write_text("salah\n")
        self.assertNotEqual(self.chino("run").returncode, 0)
        self.assertEqual(self.last_success(), value)
        self.assertEqual(len(self.notifications()), 1)

    def test_unreadable_file_is_reported(self):
        self.mount()
        locked = self.home / "data/terkunci"
        locked.write_text("x")
        locked.chmod(0)
        r = self.chino("run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.snapshots(), 1)
        self.assertIn("tidak terbaca", self.chino("status").stdout)

    def listing_after_backup(self, *files):
        self.mount()
        for name in files:
            f = self.home / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x")
        self.env["CHINO_BACKUP_SOURCES"] += f":{self.home / '.config'}:{self.home / '.local/share'}"
        self.chino("run")
        return self.restic("ls", "latest").splitlines()

    def test_excludes_cache(self):
        junk = [
            ".config/app/Cache/x", ".config/app/Profil 1/GPUCache/x", ".config/app/Service Worker/x",
            ".config/app/a/b/CacheStorage/x", ".config/Claude/claude-code/x", ".config/Claude/vm_bundles/x",
            ".local/share/Trash/x", "data/node_modules/x", "data/__pycache__/x",
        ]
        listing = self.listing_after_backup(*junk)
        self.assertIn(str(self.home / "data/catatan ku.txt"), listing)
        for name in junk:
            with self.subTest(file=name):
                self.assertNotIn(str(self.home / name), listing)

    def test_keeps_own_files_that_look_like_cache(self):
        own = ["data/CacheManager.ts", "data/RedisCache", "data/vendor/punyaku.go", "data/Trash/x",
               ".config/Claude/claude-code-sessions/x"]
        listing = self.listing_after_backup(*own)
        for name in own:
            with self.subTest(file=name):
                self.assertIn(str(self.home / name), listing)

    def test_documents_is_a_default_source(self):
        self.mount()
        (self.home / "Documents").mkdir()
        (self.home / "Documents/surat.txt").write_text("x")
        del self.env["CHINO_BACKUP_SOURCES"]
        self.chino("run")
        self.assertIn(str(self.home / "Documents/surat.txt"), self.restic("ls", "latest").splitlines())


if __name__ == "__main__":
    unittest.main()
