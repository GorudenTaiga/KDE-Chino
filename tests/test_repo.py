"""Aturan susunan repo."""
import collections
import hashlib
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = ROOT / "home"


def tracked():
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z"], check=True, capture_output=True, text=True)
    return [ROOT / f for f in out.stdout.split("\0") if f and (ROOT / f).is_file()]


class RepoTest(unittest.TestCase):
    def test_no_duplicate_assets(self):
        seen = collections.defaultdict(list)
        for f in tracked():
            if f.stat().st_size > 100_000:
                seen[hashlib.sha256(f.read_bytes()).hexdigest()].append(str(f.relative_to(ROOT)))
        self.assertGreater(len(seen), 10)
        self.assertEqual([v for v in seen.values() if len(v) > 1], [])

    def test_units_have_programs(self):
        """Program milik pengguna yang dipanggil service dan pintasan harus ikut tersimpan."""
        starters = [f for f in tracked() if f.suffix in (".service", ".desktop") and f.is_relative_to(HOME)]
        self.assertGreater(len(starters), 5)
        checked, missing = 0, []
        for f in starters:
            for path in re.findall(r"^Exec(?:Start)?=.*?(?:%h|@HOME@)/(\S+)", f.read_text(), re.M):
                checked += 1
                if not (HOME / path).is_file():
                    missing.append((f.name, path))
        self.assertGreater(checked, 5)
        self.assertEqual(missing, [])

    def test_rpc_icons_stay(self):
        """Discord mengambil gambar ini dari GitHub, jadi letaknya tidak boleh berubah."""
        self.assertTrue((ROOT / "assets/rpc-icons/chino-workstation.png").is_file())

    def test_third_party_widgets_have_license(self):
        notes = (ROOT / "docs/pihak-ketiga.md").read_text()
        for d in (HOME / ".local/share/plasma/plasmoids").iterdir():
            if not d.name.startswith("local.chino."):
                with self.subTest(widget=d.name):
                    self.assertIn(d.name, notes)
                    self.assertTrue(list(d.glob("LICENSE*")))


if __name__ == "__main__":
    unittest.main()
