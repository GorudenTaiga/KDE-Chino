"""Kursor "Kelinci malam": lengkap, terbaca di latar gelap dan terang, dan ujungnya tepat."""
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from chinolib import files
from chinolib.manifest import Entry

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / "home/.local/share/icons/chino-kelinci-malam"
BREEZE = Path("/usr/share/icons/breeze_cursors")
SIZE = 32  # piksel kanvas untuk ukuran 24


def luminance(rgb):
    return sum(k * (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4) for k, c in zip((0.2126, 0.7152, 0.0722), rgb))


def contrast(a, b):
    a, b = sorted((luminance(a), luminance(b)))
    return (b + 0.05) / (a + 0.05)


def pixels(svg):
    raw = subprocess.run(["magick", "-background", "none", "-size", f"{SIZE}x{SIZE}", svg, "-resize", f"{SIZE}x{SIZE}", "-depth", "8", "RGBA:-"],
                         check=True, capture_output=True).stdout
    return [[tuple(v / 255 for v in raw[(y * SIZE + x) * 4:][:4]) for x in range(SIZE)] for y in range(SIZE)]


def shapes():
    return sorted(p for p in (THEME / "cursors_scalable").iterdir() if p.is_dir() and not p.is_symlink())


class CursorTest(unittest.TestCase):
    def frames(self, shape):
        return json.loads((shape / "metadata.json").read_text())

    @unittest.skipUnless(BREEZE.is_dir(), "butuh Breeze")
    def test_every_breeze_name_exists(self):
        """Nama yang hilang membuat kursor berubah gaya di tengah pemakaian."""
        for folder in ("cursors", "cursors_scalable"):
            wanted = {p.name for p in (BREEZE / folder).iterdir()}
            self.assertGreater(len(wanted), 100)
            self.assertEqual(wanted - {p.name for p in (THEME / folder).iterdir()}, set(), folder)
            for p in (THEME / folder).iterdir():
                self.assertTrue(p.exists(), f"tautan putus: {p}")

    def test_shapes_are_vector_only(self):
        for f in (THEME / "cursors_scalable").rglob("*.svg"):
            self.assertNotRegex(f.read_text(), r"<image|data:|https?://(?!www\.w3\.org)", f)
        self.assertLess(sum(f.lstat().st_size for f in THEME.rglob("*")), 3_000_000)

    def test_readable_on_dark_and_white(self):
        for shape in shapes():
            grid = pixels(shape / self.frames(shape)[0]["filename"])
            rows = [y for y in range(SIZE) if any(p[3] > 0.5 for p in grid[y])]
            for name, back in (("gelap", (0x1e / 255, 0x1e / 255, 0x2e / 255)), ("putih", (1, 1, 1))):
                clear = [y for y in rows if any(
                    contrast(tuple(c * p[3] + b * (1 - p[3]) for c, b in zip(p, back)), back) >= 3 for p in grid[y])]
                with self.subTest(shape=shape.name, back=name):
                    self.assertGreaterEqual(len(clear) / len(rows), 0.7)  # sisanya hanya garis luar

    def test_hotspots(self):
        def hot(name):
            f = self.frames(THEME / "cursors_scalable" / name)[0]
            return f["hotspot_x"], f["hotspot_y"], pixels(THEME / "cursors_scalable" / name / f["filename"])
        for name, step in (("default", (-1, -1)), ("copy", (-1, -1)), ("help", (-1, -1)), ("progress", (-1, -1)), ("pointer", (0, -1)),
                           ("up-arrow", (0, -1)), ("pencil", (-1, 1)), ("right_ptr", (1, -1))):
            x, y, grid = hot(name)
            with self.subTest(name):
                self.assertGreater(grid[y][x][3], 0.5)  # titik kliknya di dalam gambar
                self.assertLess(grid[y + 2 * step[1]][x + 2 * step[0]][3], 0.5)  # dan tepat di ujungnya
        for name in ("size_hor", "size_ver", "size_fdiag", "size_bdiag", "fleur", "crosshair", "col-resize", "row-resize", "not-allowed"):
            self.assertEqual(hot(name)[:2], (16, 16), name)

    def test_waiting_moves(self):
        for name in ("wait", "progress"):
            frames = self.frames(THEME / "cursors_scalable" / name)
            self.assertTrue(2 <= len(frames) <= 8)
            self.assertEqual(len({(THEME / "cursors_scalable" / name / f["filename"]).read_text() for f in frames}), len(frames))
            self.assertTrue(all(f["delay"] >= 80 for f in frames))

    def test_old_applications_get_all_sizes(self):
        for name in ("default", "wait", "left_ptr", "size_hor"):
            data = (THEME / "cursors" / name).read_bytes()
            self.assertEqual(data[:4], b"Xcur")
            count = struct.unpack_from("<I", data, 12)[0]
            sizes = {struct.unpack_from("<3I", data, 16 + 12 * i)[1] for i in range(count)}
            self.assertLessEqual({24, 36, 48}, sizes)

    def test_theme_is_used(self):
        text = (THEME / "index.theme").read_text()
        self.assertIn("Inherits=breeze_cursors", text)
        rows = {(r["file"], r["key"]): r["value"] for r in json.loads((ROOT / "layout/kde.json").read_text())}
        self.assertEqual(rows["kcminputrc", "cursorTheme"], THEME.name)


class LinkTest(unittest.TestCase):
    def test_links_are_installed_as_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, home = Path(tmp) / "repo", Path(tmp) / "home"
            (repo / "asli").mkdir(parents=True)
            (repo / "asli/a.svg").write_text("x")
            (repo / "folder").symlink_to("asli")
            (repo / "berkas").symlink_to("asli/a.svg")
            entries = [Entry(repo / n, home / n) for n in ("asli/a.svg", "folder", "berkas")]
            files.apply(files.diff(entries), Path(tmp) / "cadangan", home)
            self.assertEqual(os.readlink(home / "folder"), "asli")
            self.assertEqual(os.readlink(home / "berkas"), "asli/a.svg")
            self.assertEqual(files.diff(entries), [])
            (home / "folder").unlink()
            (home / "folder").symlink_to("lain")
            self.assertEqual([c.kind for c in files.diff(entries)], ["beda"])
            files.apply(files.diff(entries), Path(tmp) / "cadangan", home)
            self.assertEqual(files.diff(entries), [])


if __name__ == "__main__":
    unittest.main()
