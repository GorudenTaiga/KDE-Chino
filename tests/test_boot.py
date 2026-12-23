"""Berkas boot: uki-aman dengan partisi tiruan. Tidak menyentuh /boot."""
import importlib.machinery
import importlib.util
import io
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "system/usr/local/lib/chino/uki-aman"


def uki(sections=(".osrel", ".cmdline", ".linux", ".initrd"), fill=b"a", size=4096):
    """Berkas PE paling kecil dengan bagian-bagian UKI."""
    head = bytearray(0x400)
    head[:2] = b"MZ"
    struct.pack_into("<I", head, 0x3C, 0x80)
    head[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", head, 0x84, 0x8664, len(sections), 0, 0, 0, 0xF0, 0x22)
    for i, name in enumerate(sections):
        struct.pack_into("<8sIIII", head, 0x84 + 20 + 0xF0 + 40 * i, name.encode(), size, 0, size, 0x400 + i * size)
    return bytes(head) + fill * size * len(sections)


class SafeUkiTest(unittest.TestCase):
    def setUp(self):
        loader = importlib.machinery.SourceFileLoader("uki_aman", str(TOOL))
        self.tool = importlib.util.module_from_spec(importlib.util.spec_from_loader("uki_aman", loader))
        loader.exec_module(self.tool)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.boot = self.tmp / "boot"
        self.folder = self.boot / "EFI/Linux"
        self.folder.mkdir(parents=True)
        self.target = self.folder / "arch-chino.efi"
        self.source = self.tmp / "arch-chino.efi"
        self.source.write_bytes(uki())
        self.tool.BOOT = self.boot
        self.mounted, self.free = True, 500 * 2**20
        self.enterContext(mock.patch.object(self.tool.os.path, "ismount", lambda p: self.mounted and Path(p) == self.boot))
        self.enterContext(mock.patch.object(self.tool.shutil, "disk_usage", lambda p: mock.Mock(free=self.free)))

    def run_tool(self, *args):
        err = io.StringIO()
        with redirect_stderr(err):
            code = self.tool.main([str(a) for a in args or (self.source,)])
        return code, err.getvalue()

    def refused(self, word):
        self.target.write_bytes(b"lama")
        code, text = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn(word, text)
        self.assertEqual(self.target.read_bytes(), b"lama")
        self.assertEqual([p.name for p in self.folder.iterdir()], ["arch-chino.efi"])

    def test_installs_and_replaces(self):
        self.assertEqual(self.run_tool(), (0, ""))
        self.source.write_bytes(uki(fill=b"b"))
        self.assertEqual(self.run_tool()[0], 0)
        self.assertEqual(self.target.read_bytes(), self.source.read_bytes())
        self.assertEqual([p.name for p in self.folder.iterdir()], ["arch-chino.efi"])

    def test_partition_not_mounted(self):
        self.mounted = False
        self.refused("tidak terpasang")

    def test_not_enough_space(self):
        self.free = self.source.stat().st_size + 1
        self.refused("ruang")

    def test_not_a_uki(self):
        for bad in (b"", b"MZ", b"x" * 9000, uki((".linux",)), uki()[:-100], uki()[:0x90]):
            with self.subTest(size=len(bad)):
                self.source.write_bytes(bad)
                self.refused("UKI")
        self.source.unlink()
        self.refused("arch-chino.efi")

    def test_interrupted_write_leaves_old_file(self):
        with mock.patch.object(self.tool.os, "fsync", side_effect=OSError(5, "galat disk")):
            self.refused("galat disk")

    def test_damaged_copy_is_noticed(self):
        real = self.tool.digest
        with mock.patch.object(self.tool, "digest", lambda p: "lain" if Path(p).parent == self.folder else real(p)):
            self.refused("tidak sama")

    def test_only_known_names(self):
        for name in ("BOOTx64.efi", "arch-linux.efi", "arch-chino.efi.bak"):
            other = self.tmp / name
            other.write_bytes(uki())
            self.assertEqual(self.run_tool(other)[0], 2)
        self.assertEqual(self.run_tool("a", "b")[0], 2)
        self.assertEqual(list(self.folder.iterdir()), [])


THEME = ROOT / "system/usr/share/plymouth/themes/chino-rabbit-house"
DRAW = ROOT / "tools/gambar_boot.py"


def size(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    return struct.unpack(">II", data[16:24])


class ThemeTest(unittest.TestCase):
    def script(self):
        return re.sub(r"^\s*#.*$", "", (THEME / "chino-rabbit-house.script").read_text(), flags=re.M)

    def test_config_points_to_installed_files(self):
        text = (THEME / "chino-rabbit-house.plymouth").read_text()
        for line in ("ModuleName=script", "ImageDir=/usr/share/plymouth/themes/chino-rabbit-house",
                     "ScriptFile=/usr/share/plymouth/themes/chino-rabbit-house/chino-rabbit-house.script"):
            self.assertIn(line, text.splitlines())

    def test_every_picture_exists(self):
        text = self.script()
        names = set(re.findall(r'Image\("([\w-]+\.png)"\)', text))
        self.assertGreater(len(names), 5)
        for name in names:
            self.assertTrue((THEME / name).is_file(), name)
        for prefix, count in re.findall(r'Image\("([\w-]+-)" \+ \w+ \+ "\.png"\);\s*# (\d+)', (THEME / "chino-rabbit-house.script").read_text()):
            self.assertEqual(len(list(THEME.glob(prefix + "*.png"))), int(count), prefix)

    def test_brackets_are_balanced(self):
        text = re.sub(r'"[^"]*"', "", self.script())
        for a, b in ("()", "{}", "[]"):
            self.assertEqual(text.count(a), text.count(b), a)

    def test_messages_and_passwords_are_shown(self):
        for name in ("SetDisplayPasswordFunction", "SetDisplayQuestionFunction", "SetDisplayNormalFunction", "SetDisplayMessageFunction", "SetHideMessageFunction"):
            self.assertIn("Plymouth." + name, self.script())

    def test_collection_pictures_are_not_in_repo(self):
        self.assertEqual(list(THEME.glob("tokoh-*")), [])

    @unittest.skipUnless(shutil.which("magick"), "butuh ImageMagick")
    def test_pictures_from_laptop(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        pool, out = tmp / "kolam", tmp / "keluar"
        pool.mkdir()
        for i in range(3):
            subprocess.run(["magick", "-size", "800x1040", "xc:none", "-fill", "#8899ff", "-draw", "rectangle 200,0 600,1040", pool / f"{i}7.webp"], check=True)
        (pool / "rusak.webp").write_bytes(b"bukan gambar")
        for _ in range(2):  # dijalankan lagi: nomor tetap berurutan, sisa lama hilang
            r = subprocess.run([sys.executable, DRAW, "tokoh", pool, out], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("rusak.webp", r.stderr)
            self.assertEqual(sorted(p.name for p in out.iterdir()), ["tokoh-0.png", "tokoh-1.png", "tokoh-2.png"])
        self.assertEqual({size(p) for p in out.iterdir()}, {(256, 346)})
        corner = subprocess.run(["magick", out / "tokoh-0.png", "-format", "%[fx:p{60,344}.a] %[fx:p{128,300}.a]", "info:"], capture_output=True, text=True).stdout.split()
        self.assertEqual([round(float(v)) for v in corner], [0, 1])  # bagian bawah mengikuti lengkung lencana

    @unittest.skipUnless(shutil.which("magick"), "butuh ImageMagick")
    def test_removed_picture_disappears(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        (tmp / "kolam").mkdir()
        (tmp / "keluar").mkdir()
        (tmp / "keluar/tokoh-7.png").write_bytes(b"lama")
        subprocess.run([sys.executable, DRAW, "tokoh", tmp / "kolam", tmp / "keluar"], check=True, capture_output=True, timeout=60)
        self.assertEqual(list((tmp / "keluar").iterdir()), [])

    def test_small_enough(self):
        self.assertLess(sum(p.stat().st_size for p in THEME.iterdir()), 600_000)  # gambar tokoh menambah sekitar 1,5 MB


if __name__ == "__main__":
    unittest.main()
