"""Pencatat ruang disk: apa yang bertambah, kapan penuh, dan apa yang aman dibersihkan."""
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.test_bridge import load

ruang = load("chino_ruang", "chino_ruang.py")
MB, GB, DAY = 2 ** 20, 2 ** 30, 86400


class GrowthTest(unittest.TestCase):
    def test_names_the_folder_that_explains_it(self):
        old = {"/": 50 * GB, "/home/a": 10 * GB, "/home/a/.cache": 2 * GB, "/home/a/.cache/go-build": 1 * GB, "/usr": 20 * GB}
        new = {"/": 54 * GB, "/home/a": 13 * GB, "/home/a/.cache": 5 * GB, "/home/a/.cache/go-build": 4 * GB, "/usr": 21 * GB}
        self.assertEqual(ruang.growth(old, new), [("/home/a/.cache/go-build", 3 * GB), ("/usr", 1 * GB)])

    def test_many_small_ones_are_told_together(self):
        old = {"/": 0, "/d": 0, "/d/besar": 0}
        new = {"/": 400 * MB, "/d": 400 * MB, "/d/besar": 100 * MB, **{f"/d/{i}": 30 * MB for i in range(10)}}
        self.assertEqual(ruang.growth(old, new), [("/d", 300 * MB), ("/d/besar", 100 * MB)])

    def test_new_and_shrunk_folders(self):
        self.assertEqual(ruang.growth({"/": 5 * GB, "/a": 4 * GB}, {"/": 3 * GB, "/a": 1 * GB, "/b": 1 * GB}), [("/b", 1 * GB)])
        self.assertEqual(ruang.growth({"/": 5 * GB}, {"/": 5 * GB}), [])

    def test_days_left(self):
        notes = [{"waktu": d * DAY, "total": 100 * GB, "terpakai": (80 + d) * GB, "bebas": (15 - d) * GB} for d in range(8)]
        self.assertEqual(ruang.days_left(notes), 8)
        self.assertIsNone(ruang.days_left(notes[:3]))  # terlalu sedikit untuk ditebak
        self.assertIsNone(ruang.days_left([{**n, "terpakai": 5} for n in notes]))


class NoteTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.multiple(ruang, HOME=self.home, NOTES=self.home / "catatan"))

    def fill(self, name, size):
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(os.urandom(size))
        return path

    def test_scan_measures_real_folders(self):
        self.fill("besar/dalam/isi", 6 * MB)
        self.fill("kecil/isi", 10)
        found = ruang.scan(self.home)
        self.assertGreaterEqual(found[str(self.home / "besar/dalam")], 6 * MB)
        self.assertNotIn(str(self.home / "kecil"), found)

    def test_daily_note_and_comparison(self):
        for ago in (70, 9, 8, 3):
            ruang.save({"waktu": time.time() - ago * DAY, "total": 1, "terpakai": 1, "bebas": 1, "folder": {}})
        ruang.save({"waktu": time.time(), "total": 1, "terpakai": 2, "bebas": 1, "folder": {}})
        ruang.save({"waktu": time.time(), "total": 1, "terpakai": 3, "bebas": 1, "folder": {}})  # hari yang sama ditimpa
        notes = ruang.load()
        self.assertEqual(len(notes), 4)
        self.assertEqual(notes[-1]["terpakai"], 3)
        self.assertAlmostEqual((time.time() - ruang.before(notes, 7)["waktu"]) / DAY, 8, 1)
        self.assertAlmostEqual((time.time() - ruang.before(notes[-2:], 7)["waktu"]) / DAY, 3, 1)
        self.assertIsNone(ruang.before(notes[-1:], 7))
        (self.home / "catatan/2020-01-01.json").write_text("{rusak")
        self.assertEqual(len(ruang.load()), 4)

    def test_warning_only_when_needed(self):
        now = {"waktu": time.time(), "total": 100 * GB, "terpakai": 80 * GB, "bebas": 15 * GB, "folder": {}}
        self.assertEqual(ruang.warning([now]), "")
        self.assertIn("6,0 GB", ruang.warning([{**now, "bebas": 6 * GB}]))

    def test_only_known_caches_are_cleaned(self):
        kept = self.fill(".cache/chromium/penting", 9 * MB)
        self.fill(".cache/go-build/aa/isi", 9 * MB)
        self.fill(".npm/_cacache/isi", 1000)
        self.assertEqual([(i["id"], i["ukuran"] // MB) for i in ruang.cleanable()], [("go", 9)])  # npm terlalu kecil
        self.assertGreaterEqual(ruang.clean("go"), 9 * MB)
        self.assertTrue(kept.exists())
        self.assertEqual(list((self.home / ".cache/go-build").iterdir()), [])
        with self.assertRaises(KeyError):
            ruang.clean("../..")

    def test_link_is_not_followed(self):
        kept = self.fill("dokumen/isi", 9 * MB)
        (self.home / ".cache").mkdir()
        (self.home / ".cache/go-build").symlink_to(self.home / "dokumen")
        self.assertEqual(ruang.cleanable(), [])
        ruang.clean("go")
        self.assertTrue(kept.exists())

    def test_report_reads_well(self):
        ruang.save({"waktu": time.time() - 7 * DAY, "total": 98 * GB, "terpakai": 70 * GB, "bebas": 22 * GB, "folder": {"/": 70 * GB}})
        ruang.save({"waktu": time.time(), "total": 98 * GB, "terpakai": 74 * GB, "bebas": 18 * GB, "folder": {"/": 74 * GB, str(self.home / "go"): 4 * GB}})
        text = ruang.report(7)
        self.assertIn("sisa 18,0 GB", text)
        self.assertIn("+4,0 GB  ~/go", text)


if __name__ == "__main__":
    unittest.main()
