"""Uji chino-brankas dengan age + sops sungguhan di HOME sementara."""
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/bin/chino-brankas"


class BrankasTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.env = {
            "HOME": str(self.home),
            "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8",
            "CHINO_BRANKAS_NO_KEYRING": "1",
        }

    def run_cmd(self, *args, input_text=None):
        return subprocess.run(
            ["python3", "-B", str(SCRIPT), *args],
            env=self.env,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=20,
        )

    def test_init_set_get_list_import_run_and_del(self):
        r = self.run_cmd("init", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        meta = json.loads(r.stdout)
        self.assertTrue(meta["initialized"])
        self.assertTrue(meta["publicKey"].startswith("age1"))

        key_mode = stat.S_IMODE((self.home / ".config/sops/age/keys.txt").stat().st_mode)
        self.assertEqual(key_mode, 0o600)

        self.assertEqual(self.run_cmd("set", "API_TOKEN", "rahasia-123").returncode, 0)
        enc_file = self.home / ".local/share/chino/brankas/umum.sops.json"
        self.assertTrue(enc_file.is_file())
        self.assertNotIn("rahasia-123", enc_file.read_text(encoding="utf-8"))
        self.assertEqual(stat.S_IMODE(enc_file.stat().st_mode), 0o600)

        got = self.run_cmd("get", "API_TOKEN", "--raw")
        self.assertEqual(got.returncode, 0, got.stderr)
        self.assertEqual(got.stdout, "rahasia-123")

        listed = self.run_cmd("list", "--json")
        self.assertEqual(json.loads(listed.stdout)["keys"], ["API_TOKEN"])

        dotenv = self.tmp / "sample.env"
        dotenv.write_text("# komentar\nexport DB_PASS='sandi spasi'\nREDIS_URL=redis://127.0.0.1:6379\n")
        imp = self.run_cmd("import-env", str(dotenv), "--profil", "laravel")
        self.assertEqual(imp.returncode, 0, imp.stderr)

        run_out = self.run_cmd(
            "run",
            "laravel",
            "--",
            "python3",
            "-c",
            "import os; print(os.environ['DB_PASS'], os.environ['REDIS_URL'])",
        )
        self.assertEqual(run_out.returncode, 0, run_out.stderr)
        self.assertEqual(run_out.stdout.strip(), "sandi spasi redis://127.0.0.1:6379")

        deleted = self.run_cmd("del", "API_TOKEN")
        self.assertEqual(deleted.returncode, 0, deleted.stderr)
        self.assertEqual(json.loads(self.run_cmd("list", "--json").stdout)["keys"], [])


if __name__ == "__main__":
    unittest.main()
