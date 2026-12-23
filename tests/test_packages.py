import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from chinolib import packages

ROOT = Path(__file__).resolve().parent.parent


class PackagesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "inti.txt").write_text("# komentar\nkitty\naur/klassy\naur/tema  ~/tema-ada\n")
        (self.tmp / "aplikasi.txt").write_text("flatpak/org.contoh.App\n")
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        env = mock.patch.dict(os.environ, {"PATH": f"{self.bin}:/usr/bin"})
        env.start()
        self.addCleanup(env.stop)

    def fake(self, name, body):
        (self.bin / name).write_text("#!/bin/sh\n" + body)
        (self.bin / name).chmod(0o755)

    def installed(self, native="kitty", foreign="klassy", flatpak="org.contoh.App"):
        self.fake("pacman", f'case "$1" in -Qqen) printf "%s\\n" {native};; -Qqem) printf "%s\\n" {foreign};; '
                            f'-Qq) printf "%s\\n" {native} {foreign};; esac')
        self.fake("flatpak", f'printf "%s\\n" {flatpak}')

    def test_unlisted_ignores_debug(self):
        self.installed(foreign="klassy klassy-debug")
        self.assertEqual(packages.unlisted(self.tmp), [])

    def test_unlisted_reports_new_package(self):
        self.installed(native="kitty htop", foreign="klassy baru-bin", flatpak="org.contoh.App org.lain.App")
        self.assertEqual(packages.unlisted(self.tmp), ["aur/baru-bin", "flatpak/org.lain.App", "htop"])

    def test_missing(self):
        self.installed(native="bash", flatpak="")
        self.assertEqual([p.name for p in packages.missing(self.tmp, self.tmp)], ["kitty", "org.contoh.App", "tema"])
        (self.tmp / "tema-ada").mkdir()
        self.assertEqual([p.name for p in packages.missing(self.tmp, self.tmp, skip=["aplikasi"])], ["kitty"])

    def test_unknown_group_is_an_error(self):
        with self.assertRaisesRegex(packages.ChinoError, "nvida"):
            packages.listed(self.tmp, skip=["nvida"])

    def test_no_package_listed_twice(self):
        names = [(p.source, p.name) for p in packages.listed(ROOT / "packages")]
        self.assertGreater(len(names), 150)
        self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [])
        self.assertFalse([n for _, n in names if n.endswith("-debug")])


if __name__ == "__main__":
    unittest.main()
