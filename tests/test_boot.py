"""Berkas boot: uki-aman dengan partisi tiruan. Tidak menyentuh /boot."""
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

from tests import plymouth_session

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "boot/usr/local/lib/chino/uki-aman"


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

    def test_notes_which_kernel_arrived(self):
        note = self.tmp / "terpasang/arch-chino"
        self.run_tool()
        self.assertEqual(note.read_text(), hashlib.sha256(b"a" * 4096).hexdigest())
        self.assertEqual(note.stat().st_mode & 0o777, 0o644)  # dibaca chino doctor tanpa root
        self.source.write_bytes(uki(fill=b"b"))
        self.free = 0
        self.run_tool()
        self.assertEqual(note.read_text(), hashlib.sha256(b"a" * 4096).hexdigest())  # salinan gagal: masih kernel lama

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


THEME = ROOT / "boot/usr/share/plymouth/themes/chino-rabbit-house"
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

    def test_screen_driver_is_ready_before_the_animation(self):
        """NVIDIA butuh 2 detik untuk menyalakan layar. Jika baru dimuat di tengah boot, animasinya terputus."""
        def modules(name):
            text = (ROOT / f"boot/etc/mkinitcpio-{name}.conf").read_text()
            return re.search(r"^MODULES=\((.*)\)$", text, flags=re.M)[1].split()
        self.assertEqual(modules("chino"), ["nvidia", "nvidia_modeset", "nvidia_drm"])
        self.assertEqual(modules("aman"), [])  # cadangan tidak bergantung pada NVIDIA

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


HOOK = ROOT / "boot/etc/initcpio/post/chino"


@unittest.skipUnless(plymouth_session.available() and shutil.which("magick"), "butuh plymouth, kwin, Xwayland, bwrap, dan ImageMagick")
class RealPlymouthTest(unittest.TestCase):
    """Tema dijalankan oleh Plymouth sungguhan di jendela terpisah."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.theme = self.tmp / THEME.name
        shutil.copytree(THEME, self.theme)

    def color(self, picture, x, y, w=20, h=20):
        out = subprocess.run(["magick", picture, "-crop", f"{w}x{h}+{x}+{y}", "+repage", "-resize", "1x1!", "-depth", "8", "rgb:-"],
                             capture_output=True, check=True).stdout
        return tuple(out[:3])

    def until(self, ready, what, limit=15):
        end = time.monotonic() + limit
        while not ready():
            self.assertLess(time.monotonic(), end, f"{what}: tidak dalam {limit} detik")

    def shot_color(self, p):
        p.shot(self.tmp / "tunggu.png")
        return self.color(self.tmp / "tunggu.png", 100, 1000)

    def changed(self, p, pause):
        """Banyaknya piksel yang berubah selama jeda itu."""
        p.shot(self.tmp / "x.png")
        time.sleep(pause)
        p.shot(self.tmp / "y.png")
        r = subprocess.run(["magick", "compare", "-metric", "AE", self.tmp / "x.png", self.tmp / "y.png", "null:"], capture_output=True, text=True)
        return float(r.stderr.split()[0])

    def test_nothing_keeps_running(self):
        """KWin yang tertinggal memakai 250 MB per tes, juga saat tesnya dimatikan paksa."""
        def alive(name):
            found = []
            for f in Path("/proc").glob("[0-9]*/cmdline"):
                try:
                    if name.encode() in f.read_bytes():
                        found.append(f.parent.name)
                except OSError:
                    pass
            return found
        code = f"""import sys, time
from tests.plymouth_session import PlymouthSession
with PlymouthSession({str(self.theme)!r}) as p:
    print(p.tmp.name, flush=True)
    if sys.argv[1] == "lama": time.sleep(60)"""
        for how in ("biasa", "lama"):
            with self.subTest(how), subprocess.Popen([sys.executable, "-c", code, how], cwd=ROOT, stdout=subprocess.PIPE, text=True) as child:
                name = child.stdout.readline().strip()
                self.assertTrue(name)
                if how == "lama":
                    self.assertGreaterEqual(len(alive(name)), 3)
                    child.kill()
                child.wait(20)
                self.addCleanup(shutil.rmtree, Path("/tmp") / name, ignore_errors=True)
                end = time.monotonic() + 8
                while (left := alive(name)) and time.monotonic() < end:
                    time.sleep(0.2)
                for pid in left:
                    subprocess.run(["kill", "-9", pid])
                self.assertEqual(left, [])

    def test_boot_screen_password_and_message(self):
        with plymouth_session.PlymouthSession(self.theme) as p:
            p.tell("show-splash")
            time.sleep(2.5)
            p.shot(self.tmp / "a.png")
            p.tell("display-message", "--text=Memeriksa disk")
            p.tell("ask-for-password", "--prompt=Kata sandi disk")
            time.sleep(0.5)
            p.shot(self.tmp / "b.png")
            p.tell("quit")
            p.box.wait(10)
            log = p.output()
        r, g, b = self.color(self.tmp / "a.png", 850, 600)  # lencana biru di kiri tokoh
        self.assertGreater(b, 180)
        self.assertGreater(b, r)
        self.assertGreater(max(self.color(self.tmp / "a.png", 830, 772, 260, 30)), 80)  # judul
        self.assertIn("Text 'Memeriksa disk'", log)
        self.assertIn("Text 'Kata sandi disk'", log)
        self.assertNotEqual(self.color(self.tmp / "a.png", 880, 1115, 160, 25), self.color(self.tmp / "b.png", 880, 1115, 160, 25))

    def test_smooth_and_light(self):
        script = self.theme / "chino-rabbit-house.script"
        script.write_text(script.read_text() + '\nfun ukur(k) { tampilkan(sistem, "w" + waktu, H - 80); }\nPlymouth.SetDisplayMessageFunction(ukur);\n')
        with plymouth_session.PlymouthSession(self.theme) as p:
            p.tell("show-splash")
            time.sleep(2)
            p.tell("display-message", "--text=a")
            before = p.cpu_seconds()
            time.sleep(3)
            p.tell("display-message", "--text=b")
            used = p.cpu_seconds() - before
            p.tell("quit")
            p.box.wait(10)
            found = re.findall(r"^(\d+):(\d+):([\d.]+) .*Text 'w([\d.]+)'", p.output(), flags=re.M)
        (t1, w1), (t2, w2) = [(int(h) * 3600 + int(m) * 60 + float(s), float(w)) for h, m, s, w in found]
        self.assertGreater((w2 - w1) / ((t2 - t1) % 86400), 0.6)  # hampir secepat rancangan
        self.assertLess(used / ((w2 - w1) * 50), 0.012)  # detik CPU per gambar

    def test_last_picture_stays_until_quit(self):
        with plymouth_session.PlymouthSession(self.theme) as p:
            p.tell("show-splash")
            # Jendela uji menggambar terlambat saat CPU sibuk: tunggu tampil, lalu tunggu diam.
            self.until(lambda: self.shot_color(p)[2] > 60, "gambar tampil")
            p.tell("deactivate")
            self.until(lambda: self.changed(p, 0.3) == 0, "gambar diam")
            p.shot(self.tmp / "tahan.png")
            time.sleep(1)
            p.shot(self.tmp / "lagi.png")
            p.tell("quit", "--retain-splash")
            p._wait(lambda: p.box.poll() is not None, "berhenti")
        r, g, b = self.color(self.tmp / "tahan.png", 100, 1000)
        self.assertGreater(b, 60)
        r = subprocess.run(["magick", "compare", "-metric", "AE", self.tmp / "tahan.png", self.tmp / "lagi.png", "null:"], capture_output=True, text=True)
        self.assertEqual(r.stderr.split()[0], "0")  # gambarnya diam

    def test_shutdown_has_no_progress_ring(self):
        with plymouth_session.PlymouthSession(self.theme, mode="shutdown") as p:
            p.tell("show-splash")
            time.sleep(2.5)
            p.shot(self.tmp / "mati.png")
        with plymouth_session.PlymouthSession(self.theme) as p:
            p.tell("show-splash")
            time.sleep(2.5)
            p.shot(self.tmp / "nyala.png")
        spot = (955, 708, 10, 10)  # dasar cincin
        self.assertGreater(sum(self.color(self.tmp / "nyala.png", *spot)), sum(self.color(self.tmp / "mati.png", *spot)) + 40)


class HookTest(unittest.TestCase):
    def run_hook(self, *args, code=0):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        tool = tmp / "uki-aman"
        tool.write_text(f'#!/bin/sh\necho "$1" >> {tmp}/log\nexit {code}\n')
        tool.chmod(0o755)
        text = HOOK.read_text().replace("/usr/local/lib/chino/uki-aman", str(tool))
        r = subprocess.run(["bash", "-c", text, "chino", *args], capture_output=True, text=True, timeout=10)
        return r.returncode, (tmp / "log").read_text().split() if (tmp / "log").exists() else []

    def test_only_chino_files_are_copied(self):
        self.assertTrue(HOOK.stat().st_mode & 0o100)
        self.assertEqual(self.run_hook("/boot/vmlinuz-linux", "/boot/efi/EFI/Linux/arch-linux.efi"), (0, []))
        self.assertEqual(self.run_hook("/boot/vmlinuz-linux", "", "/var/lib/chino/boot/arch-aman.efi"), (0, ["/var/lib/chino/boot/arch-aman.efi"]))

    def test_failure_reaches_mkinitcpio(self):
        self.assertEqual(self.run_hook("/boot/vmlinuz-linux", "/var/lib/chino/boot/arch-aman.efi", code=1)[0], 1)


class HandoverTest(unittest.TestCase):
    """Animasi ditutup sebelum X mulai, dengan latar animasi dan tty kosong di baliknya."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for folder in ("bin", "proc", "sys/class/tty/tty0", "sys/class/graphics/fb0", "dev", "run", "usr/local/lib/chino", "var/lib/chino/boot"):
            (self.tmp / folder).mkdir(parents=True)
        self.conf = self.tmp / "run/chino/sddm.conf"
        self.wanted = self.tmp / "var/lib/chino/boot/sddm.conf"
        self.wanted.write_text("layar 165 Hz")
        self.fb = self.tmp / "dev/fb0"
        self.fb.write_bytes(b"")
        (self.tmp / "sys/class/graphics/fb0/virtual_size").write_text("4,2\n")
        (self.tmp / "sys/class/graphics/fb0/stride").write_text("16\n")
        (self.tmp / "var/lib/chino/boot/latar.raw").write_bytes(b"c" * 32)
        self.broken = self.tmp / "gagal"
        self.calls = self.tmp / "catatan"
        self.calls.touch()
        for name in ("plymouth", "systemctl", "sleep"):
            self.program(name, f'echo "{name} $*" >> {self.calls}; ! grep -qsx "{name} $1" {self.broken}')
        self.greeter("[ $(grep -c '^pgrep -f' %s) -gt 3 ]" % self.calls)
        self.program("plymouth", f'echo "plymouth $*" >> {self.calls}; cp {self.fb} {self.tmp}/fb-saat-ditutup')
        self.active = self.tmp / "sys/class/tty/tty0/active"
        self.active.write_text("tty2\n")
        self.tty = self.tmp / "dev/tty1"
        self.tty.write_text("")

    def program(self, name, body):
        (self.tmp / "bin" / name).write_text(f"#!/bin/sh\n{body}\n")
        (self.tmp / "bin" / name).chmod(0o755)

    def greeter(self, appears, stays="true"):
        self.program("pgrep", f'echo "pgrep $*" >> {self.calls}; case "$1" in -f) {appears};; *) {stays};; esac')

    def run_tool(self, name, cmdline="rw quiet splash"):
        (self.tmp / "proc/cmdline").write_text(cmdline + "\n")
        subprocess.run([ROOT / "boot/usr/local/lib/chino" / name], env={"PATH": f"{self.tmp}/bin:/usr/bin", "CHINO_ROOT": str(self.tmp)}, timeout=10)
        return self.calls.read_text().splitlines()

    def test_background_is_ready_before_the_animation_closes(self):
        self.assertEqual(self.run_tool("serah-terima"), ["systemctl --no-block start chino-boot-selesai.service", "plymouth quit"])
        self.assertEqual((self.tmp / "fb-saat-ditutup").read_bytes(), b"c" * 32)
        self.assertIn("\033[2J", self.tty.read_text())  # tidak ada tulisan yang muncul setelah animasi ditutup

    def test_plymouth_does_not_keep_the_screen_while_x_starts(self):
        # Plymouth yang masih memegang layar membuat driver NVIDIA macet ("Flip event timeout") di 2 dari 4 boot.
        for name in ("serah-terima", "boot-selesai"):
            self.calls.write_text("")
            self.assertFalse([c for c in self.run_tool(name) if "deactivate" in c or "retain" in c], name)

    def test_other_boots_behave_as_before(self):
        self.assertEqual(self.run_tool("serah-terima", "root=x rw"), ["plymouth quit"])
        self.assertFalse(self.conf.exists())
        self.assertEqual(self.fb.read_bytes(), b"")

    def test_screen_mode_for_login_only_with_a_fallback(self):
        self.broken.write_text("systemctl --no-block\n")
        self.run_tool("serah-terima")
        self.assertFalse(self.conf.exists())
        self.broken.unlink()
        self.run_tool("serah-terima")
        self.assertEqual(self.conf.read_text(), "layar 165 Hz")

    def test_no_known_screen_mode_is_not_a_failure(self):
        self.wanted.unlink()
        self.assertEqual(self.run_tool("serah-terima")[-1], "plymouth quit")
        self.assertFalse(self.conf.exists())

    def test_background_of_another_size_is_not_used(self):
        (self.tmp / "sys/class/graphics/fb0/stride").write_text("32\n")
        self.assertEqual(self.run_tool("serah-terima")[-1], "plymouth quit")
        self.assertEqual(self.fb.read_bytes(), b"")

    def test_failure_still_closes_plymouth(self):
        shutil.rmtree(self.tmp / "sys/class/graphics")
        shutil.rmtree(self.tmp / "dev")
        (self.tmp / "fb0").touch()
        self.fb = self.tmp / "fb0"
        self.program("plymouth", f'echo "plymouth $*" >> {self.calls}')
        self.broken.write_text("systemctl --no-block\n")
        self.assertEqual(self.run_tool("serah-terima")[-1], "plymouth quit")

    def test_waits_for_the_login_screen(self):
        calls = self.run_tool("boot-selesai")
        self.assertEqual(sum(c.startswith("pgrep -f") for c in calls), 4)
        self.assertFalse([c for c in calls if c.startswith("systemctl")])  # layar login yang sudah tampil tidak diganggu
        self.assertIn("\033[2J", self.tty.read_text())  # teks boot tidak muncul lagi saat pindah ke desktop

    def test_login_screen_that_never_comes(self):
        self.greeter("false")
        self.conf.parent.mkdir()
        self.conf.write_text("mode")
        self.active.write_text("tty1\n")
        calls = self.run_tool("boot-selesai")
        self.assertLessEqual(sum(c.startswith("pgrep") for c in calls), 160)
        self.assertEqual(calls[-2:], ["systemctl reset-failed sddm.service", "systemctl --no-block try-restart sddm.service"])
        self.assertFalse(self.conf.exists())  # percobaan kedua tanpa pengaturan kita
        self.assertEqual(self.tty.read_text(), "")  # pesan galatnya tetap terbaca

    def test_login_screen_that_dies_at_once(self):
        self.greeter("true", stays="false")
        self.conf.parent.mkdir()
        self.conf.write_text("mode")
        self.assertEqual(self.run_tool("boot-selesai")[-1], "systemctl --no-block try-restart sddm.service")
        self.assertFalse(self.conf.exists())

    def test_units(self):
        base = ROOT / "boot/etc/systemd/system"
        self.assertEqual((base / "plymouth-quit.service.d/chino.conf").read_text().splitlines()[-2:], ["ExecStart=", "ExecStart=-/usr/local/lib/chino/serah-terima"])
        r = subprocess.run(["systemd-analyze", "verify", "--man=no", base / "chino-boot-selesai.service"], capture_output=True, text=True)
        self.assertNotRegex(r.stderr.replace("/usr/local/lib/chino/boot-selesai is not executable", ""), "chino-boot-selesai.service:.*(Unknown|Failed|Invalid)")
        self.assertIn("ExecStart=/usr/local/lib/chino/boot-selesai", (base / "chino-boot-selesai.service").read_text())


class OrderTest(unittest.TestCase):
    """boot-periksa: jangan biarkan boot Chino yang tertinggal menjadi pilihan pertama."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.build = self.tmp / "var/lib/chino/boot"
        for name, text in (("etc/mkinitcpio.d/linux.preset", "# >>> boot chino\n"), ("boot/vmlinuz-linux", "baru")):
            (self.tmp / name).parent.mkdir(parents=True, exist_ok=True)
            (self.tmp / name).write_text(text)
        (self.build / "terpasang").mkdir(parents=True)
        (self.build / "utama").touch()
        self.kernel("chino", "baru")
        self.kernel("aman", "baru")
        fake = self.tmp / "bin/efibootmgr"
        fake.parent.mkdir()
        fake.write_text(f"""#!/bin/sh
[ "$1" = -o ] && {{ echo "$2" > {self.tmp}/urutan; exit; }}
echo "BootOrder: $(cat {self.tmp}/urutan)"
printf 'Boot0001* Linux Boot Manager\\tHD(1)\\nBoot0009* Arch Chino\\tHD(4)\\nBoot000A* Arch Aman\\tHD(4)\\nBoot000B* Menu Rabbit House\\tHD(4)\\n'
""")
        fake.chmod(0o755)
        self.order = self.tmp / "urutan"
        self.order.write_text("0009,000A,0001,0003")

    def kernel(self, name, text):
        (self.build / f"terpasang/arch-{name}").write_text(hashlib.sha256(text.encode()).hexdigest())

    def check(self):
        env = {"PATH": f"{self.tmp}/bin:/usr/bin", "CHINO_ROOT": str(self.tmp)}
        r = subprocess.run([ROOT / "boot/usr/local/lib/chino/boot-periksa"], env=env, capture_output=True, text=True, timeout=10)
        return r.returncode, self.order.read_text().strip(), r.stdout + r.stderr

    def test_stale_boot_steps_aside_and_returns(self):
        self.assertEqual(self.check()[:2], (0, "000B,0009,000A,0001,0003"))
        self.kernel("chino", "lama")
        code, order, text = self.check()
        self.assertEqual((code, order), (1, "000A,0001,0003,000B,0009"))
        self.assertIn("Arch Chino", text)
        self.kernel("aman", "lama")
        self.assertEqual(self.check()[1], "0001,0003,000B,0009,000A")
        self.kernel("chino", "baru")
        self.kernel("aman", "baru")
        self.assertEqual(self.check()[:2], (0, "000B,0009,000A,0001,0003"))

    def test_missing_note_counts_as_stale(self):
        (self.build / "terpasang/arch-chino").unlink()
        self.assertEqual(self.check()[:2], (1, "000A,0001,0003,000B,0009"))

    def test_order_untouched_before_chosen(self):
        (self.build / "utama").unlink()
        self.order.write_text("0001,0003")
        self.kernel("chino", "lama")
        self.assertEqual(self.check()[:2], (1, "0001,0003"))
        (self.tmp / "etc/mkinitcpio.d/linux.preset").write_text("")
        self.assertEqual(self.check()[:2], (0, "0001,0003"))  # sudah dibatalkan

    def test_menu_comes_first_only_when_everything_in_it_boots(self):
        self.order.write_text("0001,0003")
        self.assertEqual(self.check()[:2], (0, "000B,0009,000A,0001,0003"))
        self.kernel("aman", "lama")  # masih bisa dipilih dari menu, jadi menu lama yang harus muncul
        self.assertEqual(self.check()[:2], (1, "0009,0001,0003,000B,000A"))

    def test_menu_is_told_even_if_firmware_ignores_the_order(self):
        mark = self.tmp / "boot/chino/EFI/chino/tertinggal"
        self.kernel("aman", "lama")
        self.check()  # partisi tidak terpasang: tidak ada yang bisa ditandai, tetapi tetap melapor
        self.assertFalse(mark.exists())
        mark.parent.mkdir(parents=True)
        (self.build / "utama").unlink()
        self.assertEqual(self.check()[0], 1)
        self.assertTrue(mark.exists())
        self.kernel("aman", "baru")
        self.assertEqual(self.check()[0], 0)
        self.assertFalse(mark.exists())

    def test_pacman_runs_it_after_mkinitcpio(self):
        hook = ROOT / "boot/etc/pacman.d/hooks/95-chino-boot.hook"
        self.assertGreater(hook.name, "90-mkinitcpio-install.hook")
        self.assertIn("Exec = /usr/local/lib/chino/boot-periksa", hook.read_text().splitlines())
        self.assertIn("Target = usr/lib/modules/*/vmlinuz", hook.read_text().splitlines())


FSTAB = "# fstab\nUUID=eb55 / ext4 rw 0 1\nUUID=76F9 /boot/efi vfat rw 0 2\n"
PRESET = "ALL_kver=\"/boot/vmlinuz-linux\"\nPRESETS=('default')\ndefault_uki=\"/boot/efi/EFI/Linux/arch-linux.efi\"\n"
ORDER = ["0001", "0004", "0003"]


class InstallTest(unittest.TestCase):
    """tools/boot_chino.py dengan akar tiruan dan efibootmgr tiruan."""

    def setUp(self):
        spec = importlib.util.spec_from_file_location("boot_chino", ROOT / "tools/boot_chino.py")
        self.b = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.b)
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        for name, text in (("etc/fstab", FSTAB), ("etc/mkinitcpio.d/linux.preset", PRESET), ("etc/kernel/cmdline", "root=PARTUUID=ab rw\n"),
                           ("boot/vmlinuz-linux", "kernel"), ("boot/efi/EFI/Linux/arch-linux.efi", "lama"), ("usr/bin/plymouthd", ""), ("media/EFI/BOOT/BOOTx64.EFI", "installer")):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        self.pool = self.root / "kolam"
        self.pool.mkdir()
        self.b.ROOT, self.b.POOL, self.b.SCREENS = self.root, self.pool, self.root / "layar.json"
        self.b.SCREENS.write_text(json.dumps([{"name": "outputs", "data": [
            {"connectorName": "DP-2", "mode": {"cvt": {"clock": 588020, "hdisplay": 1920, "vdisplay": 1080, "htotal": 2056, "vtotal": 1100}}},
            {"connectorName": "eDP-1", "mode": {"cvt": {"clock": 451320, "hdisplay": 1920, "vdisplay": 1200, "htotal": 2104, "vtotal": 1300}}}]}]))
        self.entries, self.order, self.next, self.calls = {"0001": "Linux Boot Manager", "0003": "Windows Boot Manager", "0004": "Arch Linux"}, list(ORDER), None, []
        self.esp = "76F9-6D94\n"
        self.build_fails, self.mount_fails, self.mounted, self.free = None, False, False, 700 * 2**20
        self.real_partition = self.b.partition
        self.b.run, self.b.partition = self.fake, lambda: {"device": "/dev/nvme9n9p4", "disk": "/dev/nvme9n9", "number": "4", "uuid": "AAAA-BBBB", "type": "vfat"}
        self.b.mounted = lambda path: self.mounted
        self.b.free = lambda path: self.free

    def fake(self, *cmd):
        cmd = [str(c) for c in cmd]
        self.calls.append(cmd)
        if cmd[0] == "mount":
            if self.mount_fails:
                raise self.b.Failed("mount gagal")
            self.mounted = True
            for f in (self.root / "media").rglob("*"):
                if f.is_file():
                    to = self.root / "boot/chino" / f.relative_to(self.root / "media")
                    to.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(f, to)
        elif cmd[0] == "umount":
            self.mounted = False
        elif cmd[0] == "mkinitcpio":
            out = Path(cmd[cmd.index("-U") + 1])
            if self.build_fails and self.build_fails in out.name:
                raise self.b.Failed("mkinitcpio gagal")
            target = self.root / "boot/chino/EFI/Linux" / out.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("baru")
            note = self.root / "var/lib/chino/boot/terpasang" / out.stem
            note.parent.mkdir(parents=True, exist_ok=True)
            note.write_text(hashlib.sha256(b"kernel").hexdigest())
        elif cmd[0] == "findmnt":
            return self.esp
        elif cmd[0] == "grub-mkstandalone":
            if self.build_fails == "menu":
                raise self.b.Failed("grub gagal")
            Path(cmd[cmd.index("-o") + 1]).write_text("menu baru")
        elif cmd[0].endswith("boot-periksa"):
            self.assertTrue((self.root / "var/lib/chino/boot/utama").exists())
            self.order = ["000B", "0009", "000A"] + [n for n in self.order if n not in ("000B", "0009", "000A")]
        elif cmd[0] == "efibootmgr":
            if "-C" in cmd:
                title = cmd[cmd.index("-L") + 1]
                self.entries[{"Menu Rabbit House": "000B", "Arch Chino": "0009", "Arch Aman": "000A"}[title]] = title
            elif "-B" in cmd:
                n = cmd[cmd.index("-b") + 1]
                del self.entries[n]
                self.order = [o for o in self.order if o != n]
            elif "-n" in cmd:
                self.next = cmd[cmd.index("-n") + 1]
            elif "-o" in cmd:
                self.order = cmd[cmd.index("-o") + 1].split(",")
            return "BootCurrent: 0001\nBootOrder: " + ",".join(self.order) + "\n" + "".join(f"Boot{n}* {name}\tHD(1,GPT)\n" for n, name in self.entries.items())
        return ""

    def text(self, name):
        return (self.root / name).read_text()

    def test_install_leaves_old_boot_first(self):
        for _ in range(2):  # dijalankan lagi tidak menggandakan apa pun
            self.b.install()
        self.assertEqual(self.order, ORDER)
        self.assertEqual(sorted(self.entries.values()), ["Arch Aman", "Arch Chino", "Arch Linux", "Linux Boot Manager", "Menu Rabbit House", "Windows Boot Manager"])
        self.assertEqual(self.text("boot/chino/EFI/chino/menu.efi"), "menu baru")
        self.assertEqual([c[c.index("-l") + 1] for c in self.calls if "-C" in c and "Menu Rabbit House" in c], [r"\EFI\chino\menu.efi"])
        self.assertEqual(self.text("boot/efi/EFI/Linux/arch-linux.efi"), "lama")
        self.assertEqual(self.text("boot/chino/EFI/BOOT/BOOTx64.EFI"), "installer")
        self.assertEqual(self.text("etc/fstab").count("/boot/chino"), 1)
        self.assertIn("nofail", self.text("etc/fstab"))
        out = subprocess.run(["bash", "-c", 'source "$1"; echo "${PRESETS[@]}|$default_uki|$chino_uki|$aman_uki|$chino_config"', "x", self.root / "etc/mkinitcpio.d/linux.preset"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(out, "default chino aman|/boot/efi/EFI/Linux/arch-linux.efi|/var/lib/chino/boot/arch-chino.efi|/var/lib/chino/boot/arch-aman.efi|/etc/mkinitcpio-chino.conf")
        self.assertEqual(self.text("etc/kernel/cmdline-chino").split(), ["root=PARTUUID=ab", "rw", "quiet", "loglevel=3", "splash", "plymouth.use-simpledrm", "video=eDP-1:1920x1200@165"])
        self.assertNotIn("video=", self.text("etc/kernel/cmdline"))
        for name in ("uki-aman", "boot-periksa", "serah-terima", "boot-selesai"):
            self.assertTrue((self.root / "usr/local/lib/chino" / name).stat().st_mode & 0o100, name)
        self.assertTrue((self.root / "etc/systemd/system/plymouth-quit.service.d/chino.conf").exists())
        # SDDM hanya memakai mode ini jika serah-terima menaruh berkasnya di /run pada boot itu.
        self.assertEqual((self.root / "etc/sddm.conf.d/90-chino-boot.conf").readlink(), Path("/run/chino/sddm.conf"))
        self.assertIn("-config /var/lib/chino/boot/xorg.conf", self.text("var/lib/chino/boot/sddm.conf"))
        self.assertNotIn("wayland", self.text("var/lib/chino/boot/sddm.conf"))
        self.assertIn('Option "MetaModes" "1920x1200_165"', self.text("var/lib/chino/boot/xorg.conf"))
        self.assertEqual((self.root / "var/lib/chino/boot/latar.raw").stat().st_size, 1920 * 1200 * 4)

    def test_unknown_screen_changes_nothing(self):
        self.b.install()
        for text in ("", "[]", '[{"name": "outputs", "data": [{"connectorName": "eDP-1"}]}]', '[{"name": "outputs", "data": [{"connectorName": "HDMI-A-1", "mode": {}}]}]'):
            self.b.SCREENS.write_text(text)
            self.b.install()
            self.assertNotIn("video=", self.text("etc/kernel/cmdline-chino"), text)
            self.assertFalse((self.root / "var/lib/chino/boot/sddm.conf").exists(), text)
        self.b.SCREENS.unlink()
        self.b.install()
        self.assertNotIn("video=", self.text("etc/kernel/cmdline-chino"))

    def test_leftovers_of_the_wayland_login_are_removed(self):
        for name in ("var/lib/chino/login/kwinoutputconfig.json", "usr/local/lib/chino/login-wayland.conf"):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text("lama")
        self.b.install()
        self.assertFalse((self.root / "var/lib/chino/login").exists())
        self.assertFalse((self.root / "usr/local/lib/chino/login-wayland.conf").exists())

    def test_log_only_when_asked(self):
        log = "plymouth.debug=file:/var/log/plymouth-chino.log"
        self.b.install(log=True)
        self.assertIn(log, self.text("etc/kernel/cmdline-chino").split())
        self.assertNotIn(log, self.text("etc/kernel/cmdline"))
        self.b.install()
        self.assertNotIn(log, self.text("etc/kernel/cmdline-chino"))

    def test_undo_restores_everything(self):
        before = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.b.install()
        self.b.undo()
        self.assertEqual(self.text("etc/fstab"), FSTAB)
        self.assertEqual(self.text("etc/mkinitcpio.d/linux.preset"), PRESET)
        self.assertEqual(sorted(self.entries), ["0001", "0003", "0004"])
        self.assertEqual(self.order, ORDER)
        after = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual({k: after[k] for k in before}, before)
        self.assertEqual(list((self.root / "boot/chino/EFI/Linux").iterdir()), [])
        self.assertEqual(list((self.root / "boot/chino/EFI/chino").iterdir()), [])
        self.assertEqual(self.text("boot/chino/EFI/BOOT/BOOTx64.EFI"), "installer")
        self.assertFalse((self.root / "etc/plymouth/plymouthd.conf").exists())
        self.assertFalse((self.root / "etc/sddm.conf.d/90-chino-boot.conf").is_symlink())
        self.b.undo()  # aman diulang

    def test_undo_mounts_partition_to_clean_it(self):
        self.b.install()
        self.mounted = False
        self.b.undo()
        self.assertFalse(self.mounted)
        self.assertEqual(list((self.root / "boot/chino/EFI/Linux").iterdir()), [])

    def test_undo_continues_and_says_what_is_left(self):
        self.b.install()
        self.mounted, self.mount_fails = False, True
        (self.root / "etc/mkinitcpio.d/linux.preset").unlink()  # misalnya setelah berganti kernel
        with self.assertRaises(self.b.Failed) as e:
            self.b.undo()
        self.assertIn("mount gagal", str(e.exception))
        self.assertEqual(sorted(self.entries), ["0001", "0003", "0004"])
        self.assertFalse((self.root / "etc/plymouth/plymouthd.conf").exists())
        self.assertIn("/boot/chino", self.text("etc/fstab"))  # supaya bisa diulang
        self.mount_fails = False
        self.b.undo()
        self.assertEqual(self.text("etc/fstab"), FSTAB)
        self.assertFalse((self.root / "var/lib/chino/boot").exists())

    def test_only_the_disk_with_root_is_used(self):
        disk = [{"path": "/dev/nvme9n9", "partn": None, "uuid": None, "fstype": None, "label": None},
                {"path": "/dev/nvme9n9p4", "partn": 4, "uuid": "AAAA-BBBB", "fstype": "vfat", "label": "ARCH_202612"}]
        asked = []

        def run(*cmd):
            asked.append(cmd[-1])
            return {"findmnt": "/dev/nvme9n9p3\n", "lsblk": "nvme9n9\n" if "-no" in cmd else json.dumps({"blockdevices": disk})}[cmd[0]]
        self.b.run = run
        self.assertEqual(self.real_partition(), {"device": "/dev/nvme9n9p4", "disk": "/dev/nvme9n9", "number": "4", "uuid": "AAAA-BBBB", "type": "vfat"})
        self.assertEqual(asked[-1], "/dev/nvme9n9")
        disk.pop()
        self.assertIsNone(self.real_partition())  # flashdisk berlabel sama tidak dipakai

    def test_boot_files_are_not_installed_by_chino_system(self):
        from chinolib import manifest
        names = " ".join(str(e.dst) for e in manifest.load(ROOT).system_entries())
        self.assertNotRegex(names, "plymouth|mkinitcpio|uki-aman|boot-periksa|initcpio")

    def test_failed_build_adds_no_entry(self):
        self.build_fails = "aman"
        with self.assertRaises(self.b.Failed):
            self.b.install()
        self.assertEqual(sorted(self.entries), ["0001", "0003", "0004"])
        self.assertEqual(self.order, ORDER)
        self.assertEqual(self.text("etc/mkinitcpio.d/linux.preset"), PRESET)  # pembaruan kernel tidak ikut terganggu

    def test_failed_menu_keeps_the_old_one(self):
        self.b.install()
        (self.root / "boot/chino/EFI/chino/menu.efi").write_text("menu lama")
        self.build_fails = "menu"
        with self.assertRaises(self.b.Failed):
            self.b.install()
        self.assertEqual(self.text("boot/chino/EFI/chino/menu.efi"), "menu lama")
        self.assertEqual(self.order, ORDER)

    def test_menu_needs_the_windows_partition(self):
        self.esp = "\n"
        with self.assertRaises(self.b.Failed) as e:
            self.b.install()
        self.assertIn("/boot/efi", str(e.exception))
        self.assertNotIn("Menu Rabbit House", self.entries.values())

    def refused(self, word):
        with self.assertRaises(self.b.Failed) as e:
            self.b.install()
        self.assertIn(word, str(e.exception))
        self.assertEqual((self.text("etc/fstab"), self.text("etc/mkinitcpio.d/linux.preset"), sorted(self.entries)), (FSTAB, PRESET, ["0001", "0003", "0004"]))

    def test_refuses_without_plymouth(self):
        (self.root / "usr/bin/plymouthd").unlink()
        self.refused("plymouth")

    def test_refuses_wrong_partition(self):
        self.b.partition = lambda: None
        self.refused("ARCH_202612")

    def test_refuses_when_too_small(self):
        self.free = 90 * 2**20
        self.refused("280 MB")
        self.assertFalse(self.mounted)

    def test_trial_boots_once(self):
        with self.assertRaises(self.b.Failed):
            self.b.trial("aman")  # belum dipasang
        self.b.install()
        self.b.trial("aman")
        self.assertEqual((self.next, self.order), ("000A", ORDER))
        self.b.trial("menu")
        self.assertEqual((self.next, self.order), ("000B", ORDER))

    def test_make_first_keeps_the_rest(self):
        self.b.install()
        with self.assertRaises(self.b.Failed):
            self.b.first(lambda text: "tidak")
        self.assertEqual(self.order, ORDER)
        asked = []
        for _ in range(2):
            self.b.first(lambda text: asked.append(text) or "ya")
        self.assertIn("Windows", asked[0])
        self.assertIn("menu", asked[0])
        self.assertEqual(self.order, ["000B", "0009", "000A"] + ORDER)


@unittest.skipUnless(shutil.which("grub-mkstandalone"), "grub tidak terpasang")
class MenuTest(unittest.TestCase):
    """Menu pilihan saat laptop dinyalakan, dibuat dengan GRUB yang asli."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("boot_chino", ROOT / "tools/boot_chino.py")
        cls.b = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.b)
        cls.tmp = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.tmp)
        cls.b.menu(cls.tmp / "kerja", cls.tmp / "menu.efi", "AAAA-BBBB", "76F9-6D94")
        cls.config = (cls.tmp / "kerja/grub.cfg").read_text()
        cls.theme = (cls.tmp / "kerja/tema/theme.txt").read_text()

    def test_is_one_efi_program(self):
        data = (self.tmp / "menu.efi").read_bytes()
        start = int.from_bytes(data[0x3C:0x40], "little")
        self.assertEqual((data[:2], data[start:start + 4]), (b"MZ", b"PE\0\0"))
        self.assertLess(len(data), 20 * 2**20)

    def test_choices(self):
        self.assertEqual(subprocess.run(["grub-script-check", self.tmp / "kerja/grub.cfg"], capture_output=True, text=True).stderr, "")
        found = re.findall(r'menuentry "([^"]+)" \{.*?--set=root (\S+)\n.*?chainloader (\S+)\n\}', self.config, flags=re.S)
        self.assertEqual(found, [("Arch Linux", "AAAA-BBBB", "/EFI/Linux/arch-chino.efi"), ("Windows", "76F9-6D94", "/EFI/Microsoft/Boot/bootmgfw.efi"),
                                 ("Arch tanpa animasi", "AAAA-BBBB", "/EFI/Linux/arch-aman.efi"), ("Boot lama", "76F9-6D94", "/EFI/systemd/systemd-bootx64.efi")])

    def test_waits_fifteen_seconds_then_arch_then_old_boot(self):
        for line in ("set timeout=15", "set default=0", "set fallback=3"):
            self.assertIn(line, self.config.splitlines())
        self.assertIn("test", self.b.MODULES.split())

    def test_stale_boot_is_not_opened_by_itself(self):
        # GRUB memakai bahasa mirip sh: jalankan bagian awalnya di sh dengan partisi tiruan.
        part = self.tmp / "partisi/EFI/chino"
        part.mkdir(parents=True, exist_ok=True)
        head = self.config.split("menuentry", 1)[0].replace("($chino)", str(self.tmp / "partisi"))
        head = re.sub(r"^( *)set (\w+=)", r"\1\2", head, flags=re.M)
        ignore = "loadfont() { :; }; terminal_output() { :; }; background_image() { :; }; search() { :; }\n"
        def default():
            return subprocess.run(["sh", "-c", ignore + head + "\necho $default"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(default(), "0")
        (part / "tertinggal").touch()
        self.assertEqual(re.findall(r'menuentry "([^"]+)"', self.config)[int(default())], "Boot lama")

    def test_every_command_is_built_in(self):
        used = {w for line in self.config.splitlines() if (w := line.strip().split(" ")[0]) and w[0] not in "#}"}
        self.assertLessEqual(used, {"set", "insmod", "loadfont", "terminal_output", "menuentry", "search", "background_image", "chainloader", "if", "fi"})
        for module in ("chain", "search_fs_uuid", "fat", "part_gpt", "gfxmenu", "gfxterm_background", "png", "font", "normal"):
            self.assertIn(module, self.b.MODULES.split())

    def test_all_choices_fit_without_scrolling(self):
        size = {k: int(v) for k, v in re.findall(r"^    (height|item_\w+) = (\d+)$", self.theme, flags=re.M)}
        def tall(name):
            return struct.unpack(">I", (self.tmp / f"kerja/tema/{name}.png").read_bytes()[20:24])[0]
        around = 2 * size["item_padding"] + sum(tall(n) for n in ("panel_n", "panel_s", "pilih_n", "pilih_s"))
        self.assertGreaterEqual((size["height"] - around + size["item_spacing"]) // (size["item_height"] + size["item_spacing"]), self.config.count("menuentry "))
        self.assertGreater(size["item_spacing"], tall("pilih_n") + tall("pilih_s"))  # sorotan tidak menimpa pilihan di sebelahnya

    def test_theme_files_and_fonts_exist(self):
        folder = self.tmp / "kerja/tema"
        self.assertTrue((folder / re.search(r'desktop-image: "(.+)"', self.theme)[1]).is_file())
        for style in re.findall(r'pixmap_style = "(.+)_\*\.png"', self.theme):
            self.assertEqual(len(list(folder.glob(style + "_*.png"))), 9, style)
        names = {f.read_bytes()[20:80].split(b"\0")[0].decode("latin1").lstrip("\x00-\x1f") for f in folder.glob("*.pf2")}
        for font in re.findall(r'font = "(.+)"', self.theme):
            self.assertTrue([n for n in names if font in n], (font, names))
        self.assertIn("%d detik", self.theme)


if __name__ == "__main__":
    unittest.main()
