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
    return [ROOT / f for f in out.stdout.split("\0") if f and (ROOT / f).is_file() and not (ROOT / f).is_symlink()]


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

    def test_terminal_is_kitty(self):
        """Konsole tidak dipakai: tidak dijalankan oleh apa pun di sini dan tidak ikut dipasang."""
        runs = re.compile(r"konsole\s+-|command -v konsole|\[\"konsole\"")
        found = [f"{f.relative_to(ROOT)}: {line.strip()[:80]}" for f in tracked()
                 if f.suffix in (".qml", ".xml", ".py", ".sh", ".desktop", "") and f.is_relative_to(HOME)
                 for line in f.read_text(errors="ignore").splitlines() if runs.search(line)]
        self.assertEqual(found, [])
        packages = [p for f in (ROOT / "packages").glob("*.txt") for p in f.read_text().split()]
        self.assertIn("kitty", packages)
        self.assertEqual([p for p in packages if "konsole" in p], [])

    def test_references_exist(self):
        old = r"\b(?:apply|install|optimize|sync)-[a-z0-9-]+\.(?:py|sh)\b"
        for path in subprocess.run(["git", "grep", "-lE", r"(apply|install|optimize|sync)-[a-z0-9-]+\.(py|sh)", "--", ":!tests"],
                                   cwd=ROOT, capture_output=True, text=True).stdout.split("\n")[:-1]:
            for name in re.findall(old, (ROOT / path).read_text(errors="ignore")):
                self.assertTrue((ROOT / name).is_file(), f"{path} menyebut {name} yang sudah tidak ada")
        readme = (ROOT / "README.md").read_text()
        links = re.findall(r"\]\((?:<([^>]+)>|([^)#]+))\)", readme) + [(s, "") for s in re.findall(r'src="([^"]+)"', readme)]
        for link in (a or b for a, b in links):
            if not link.startswith("http"):
                self.assertTrue((ROOT / link).exists(), f"README menautkan {link}")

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
