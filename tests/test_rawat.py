"""Kata ram, ruang, versi, dan update di KRunner."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_bridge import load

rawat = load("chino_rawat", "chino_rawat.py")
GB = 2 ** 30


class RawatTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.ran = []
        self.enterContext(mock.patch.object(rawat, "launch", lambda *a: self.ran.append([os.path.basename(a[0]), *a[1:]])))
        self.enterContext(mock.patch.object(rawat, "RAM_NOTE", self.tmp / "ram.json"))
        self.enterContext(mock.patch.multiple(rawat.ruang, NOTES=self.tmp / "ruang"))
        self.enterContext(mock.patch.multiple(rawat.versi, STORE=self.tmp / "versi", ROOTS=[self.tmp / "Documents"]))
        (self.tmp / "Documents").mkdir()

    def found(self, query):
        return {r[0]: (r[1], r[5]["subtext"]) for r in rawat.matches(query)}

    def test_ram(self):
        self.assertEqual(list(self.found("ram")), ["rawat:ram:sekarang"])
        (self.tmp / "ram.json").write_text(json.dumps({"dijeda": ["Obsidian", "Dolphin"]}))
        self.assertIn("Obsidian, Dolphin", self.found("RAM")["rawat:ram:lanjutkan"][1])
        rawat.run("rawat:ram:lanjutkan")
        self.assertEqual(self.ran, [["chino-ram-guard.py", "lanjutkan"]])

    def test_disk(self):
        self.assertIn("rawat:ruang:laporan", self.found("ruang"))
        now = 1_800_000_000
        rawat.ruang.save({"waktu": now - 7 * 86400, "total": 100 * GB, "terpakai": 50 * GB, "bebas": 50 * GB, "folder": {"/": 50 * GB, "/a": 1 * GB}})
        rawat.ruang.save({"waktu": now, "total": 100 * GB, "terpakai": 54 * GB, "bebas": 46 * GB, "folder": {"/": 54 * GB, "/a": 5 * GB}})
        found = self.found("ruang")
        self.assertIn("4,0 GB", found["rawat:ruang:laporan"][1])
        self.assertIn("+4,0 GB", found["rawat:folder:/a"][0])
        rawat.run("rawat:folder:/a")
        rawat.run("rawat:ruang:laporan")
        self.assertEqual(self.ran, [["dolphin", "--", "/a"], ["kitty", "--hold", str(rawat.BIN / "chino-ruang")]])

    def test_cleaning_names_only_known_caches(self):
        self.assertEqual({k.split(":")[2] for k in self.found("ruang bersih")}, set(rawat.ruang.CACHES))
        rawat.run("rawat:bersih:../..")
        self.assertEqual(self.ran, [])

    def test_versions(self):
        store = rawat.versi.Store()
        path = self.tmp / "Documents/Laporan Akhir.odt"
        path.write_text("x")
        store.add(path)
        store.close()
        self.assertEqual(list(self.found("versi")), ["rawat:versi:"])
        self.assertEqual(list(self.found("versi laporan")), [f"rawat:versi:{path}"])
        self.assertEqual(self.found("versi 100%"), {})
        rawat.run(f"rawat:versi:{path}")
        self.assertEqual(self.ran, [["chino-versi", str(path)]])

    def test_versions_before_anything_is_stored(self):
        self.assertEqual(self.found("versi laporan"), {})
        self.assertFalse((self.tmp / "versi").exists())

    def test_update(self):
        self.assertEqual(list(self.found("update")), ["rawat:update:", "rawat:update:lihat", "rawat:update:kembali"])
        rawat.run("rawat:update:kembali")
        rawat.run("rawat:update:; rm")
        self.assertEqual(self.ran, [["kitty", "--hold", str(rawat.BIN / "chino-update"), "kembali"]])

    def test_other_words(self):
        for query in ("rambut", "ruangan", "versinya", "updated", "ramah", "x"):
            self.assertEqual(self.found(query), {}, query)

    def test_krunner_uses_it(self):
        krunner = load("chino_krunner_rawat", "chino-krunner-service.py")
        runner = next(c for c in vars(krunner).values() if isinstance(c, type) and hasattr(c, "Run"))
        with mock.patch.object(krunner.chino_rawat, "run") as run:
            self.assertIn("rawat:update:", [r[0] for r in runner.Match(None, "update")])
            runner.Run(None, "rawat:update:", "")
        run.assert_called_once_with("rawat:update:")


if __name__ == "__main__":
    unittest.main()
