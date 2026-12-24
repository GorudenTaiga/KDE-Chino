#!/usr/bin/env python3
"""Boot Chino di partisi terpisah. Boot lama dan urutan boot tidak berubah sampai perintah `utama`.

  sudo python3 tools/boot_chino.py pasang       buat boot baru dan cadangannya
  sudo python3 tools/boot_chino.py pasang catat sama, dan Plymouth mencatat kerjanya di /var/log/plymouth-chino.log
  sudo python3 tools/boot_chino.py uji aman     nyalakan cadangan sekali, pada boot berikutnya saja
  sudo python3 tools/boot_chino.py uji chino    nyalakan boot beranimasi sekali
  sudo python3 tools/boot_chino.py uji menu     tampilkan menu pilihan Arch atau Windows sekali
  sudo python3 tools/boot_chino.py utama        tampilkan menu pilihan setiap kali laptop dinyalakan
  sudo python3 tools/boot_chino.py batal        hapus semuanya, kembali seperti semula
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ROOT = Path("/")
LABEL = "ARCH_202612"
HOME = Path(f"~{os.environ.get('SUDO_USER', '')}").expanduser()
POOL = HOME / ".local/share/chino/splash"
SCREENS = HOME / ".config/kwinoutputconfig.json"
THEME = "usr/share/plymouth/themes/chino-rabbit-house"
NAMES = {"menu": "Menu Rabbit House", "chino": "Arch Chino", "aman": "Arch Aman"}
PATHS = {"menu": "EFI/chino/menu.efi", "chino": "EFI/Linux/arch-chino.efi", "aman": "EFI/Linux/arch-aman.efi"}
MODULES = "normal chain search search_fs_uuid part_gpt fat all_video efi_gop font gfxterm gfxterm_background gfxmenu png bitmap_scale test echo sleep reboot halt"
NEED = 280 * 2**20  # kedua berkas boot, ditambah salinan baru saat diperbarui
LOG = "plymouth.debug=file:/var/log/plymouth-chino.log"
START, END = "# >>> boot chino\n", "# <<< boot chino\n"
FILES = ["etc/mkinitcpio-chino.conf", "etc/mkinitcpio-aman.conf", "etc/initcpio/post/chino", "etc/plymouth/plymouthd.conf", "usr/local/lib/chino/uki-aman",
         "usr/local/lib/chino/boot-periksa", "etc/pacman.d/hooks/95-chino-boot.hook",
         "usr/local/lib/chino/serah-terima", "usr/local/lib/chino/boot-selesai",
         "etc/systemd/system/plymouth-quit.service.d/chino.conf", "etc/systemd/system/chino-boot-selesai.service"]
BUILD = "var/lib/chino/boot"
LOGIN_CONF = "etc/sddm.conf.d/90-chino-boot.conf"
SDDM = f"""[X11]
ServerArguments=-nolisten tcp -logverbose 6 -config /{BUILD}/xorg.conf
"""
XORG = """Section "OutputClass"
    Identifier "chino"
    MatchDriver "nvidia-drm"
    Driver "nvidia"
    Option "MetaModes" "{1}x{2}_{3}"
EndSection
"""
PRESET = f"""PRESETS+=('chino' 'aman')
chino_config="/etc/mkinitcpio-chino.conf"
chino_uki="/{BUILD}/arch-chino.efi"
chino_options="--cmdline /etc/kernel/cmdline-chino --splash /{BUILD}/awal.bmp"
aman_config="/etc/mkinitcpio-aman.conf"
aman_uki="/{BUILD}/arch-aman.efi"
"""


class Failed(Exception):
    pass


def run(*cmd) -> str:
    r = subprocess.run([str(c) for c in cmd], stdout=subprocess.PIPE if cmd[0] in ("efibootmgr", "lsblk", "findmnt") else None, text=True)
    if r.returncode:
        raise Failed(f"perintah ini gagal: {' '.join(map(str, cmd))}")
    return r.stdout or ""


def partition() -> dict | None:
    """Hanya di disk tempat Arch terpasang: flashdisk installer memakai label yang sama."""
    disk = "/dev/" + run("lsblk", "-no", "PKNAME", run("findmnt", "-no", "SOURCE", "/").strip()).strip()
    for info in json.loads(run("lsblk", "-Jlo", "PATH,PARTN,UUID,FSTYPE,LABEL", disk))["blockdevices"]:
        if info["label"] == LABEL and info["partn"]:
            return {"device": info["path"], "disk": disk, "number": str(info["partn"]), "uuid": info["uuid"], "type": info["fstype"]}
    return None


def mounted(path: Path) -> bool:
    return os.path.ismount(path)


def free(path: Path) -> int:
    return shutil.disk_usage(path).free


def block(path: Path, body: str = "") -> None:
    """Tulis atau hapus bagian milik Chino di berkas yang juga dipakai pihak lain."""
    text = path.read_text()
    clean = re.sub(re.escape(START) + ".*?" + re.escape(END), "", text, flags=re.S)
    if body:
        clean += ("" if clean.endswith("\n") else "\n") + START + body + END
    if clean != text:
        new = path.with_name(path.name + ".chino-baru")
        new.write_text(clean)
        shutil.copymode(path, new)
        os.replace(new, path)


def entries() -> dict:
    return {name: number for number, name in re.findall(r"^Boot([0-9A-F]{4})\*? (.*?)\t", run("efibootmgr"), flags=re.M)}


def menu(work: Path, out: Path, chino: str, windows: str) -> None:
    """Satu program EFI berisi GRUB, daftar pilihan, gambar, dan font. GRUB lain di laptop tidak disentuh."""
    shutil.rmtree(work, ignore_errors=True)
    (work / "tema").mkdir(parents=True)
    run(sys.executable, "-B", REPO / "tools/gambar_boot.py", "menu", work / "tema")
    shutil.copy(REPO / "boot/menu/theme.txt", work / "tema/theme.txt")
    (work / "grub.cfg").write_text((REPO / "boot/menu/grub.cfg").read_text().replace("@CHINO@", chino).replace("@WINDOWS@", windows))
    new = out.with_name(out.name + ".baru")
    try:
        run("grub-mkstandalone", "-O", "x86_64-efi", "-o", new, f"--modules={MODULES}", f"--install-modules={MODULES}", "--locales=", "--themes=", "--fonts=",
            f"boot/grub/grub.cfg={work / 'grub.cfg'}", *(f"boot/grub/tema/{f.name}={f}" for f in sorted((work / "tema").iterdir())))
        with new.open("rb") as f:
            os.fsync(f.fileno())
        os.replace(new, out)
    finally:
        new.unlink(missing_ok=True)


def install(log: bool = False) -> None:
    target, preset, fstab, build = ROOT / "boot/chino", ROOT / "etc/mkinitcpio.d/linux.preset", ROOT / "etc/fstab", ROOT / BUILD
    if not (ROOT / "usr/bin/plymouthd").exists():
        raise Failed("plymouth belum terpasang: sudo pacman -S plymouth")
    part = partition()
    if not part or part["type"] != "vfat":
        raise Failed(f"partisi {LABEL} tidak ditemukan")
    target.mkdir(parents=True, exist_ok=True)
    fresh = not mounted(target)
    if fresh:
        run("mount", "-o", "fmask=0177,dmask=0077", part["device"], target)
    have = sum(f.stat().st_size for f in (target / "EFI/Linux").glob("arch-*.efi"))
    if free(target) + have < NEED:
        if fresh:
            run("umount", target)
        raise Failed(f"ruang di {LABEL} kurang dari {NEED // 2**20} MB")
    block(fstab, f"UUID={part['uuid']} /boot/chino vfat rw,relatime,fmask=0177,dmask=0077,nofail 0 2\n")

    for name in FILES + [str(p.relative_to(REPO / "boot")) for p in (REPO / "boot" / THEME).iterdir()]:
        keep(name)
        (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / "boot" / name, ROOT / name)
        (ROOT / name).chmod(0o755 if os.access(REPO / "boot" / name, os.X_OK) else 0o644)
    subprocess.run([sys.executable, "-B", REPO / "tools/gambar_boot.py", "tokoh", POOL, ROOT / THEME], check=True)
    build.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-B", REPO / "tools/gambar_boot.py", "awal", build / "awal.bmp"], check=True)
    subprocess.run([sys.executable, "-B", REPO / "tools/gambar_boot.py", "latar", build / "latar.raw"], check=True)
    screen = panel()
    login(screen)
    (ROOT / "etc/kernel/cmdline-chino").write_text((ROOT / "etc/kernel/cmdline").read_text().strip() + " quiet loglevel=3 splash plymouth.use-simpledrm" + (" video={}:{}x{}@{}".format(*screen) if screen else "") + (f" {LOG}" if log else "") + "\n")

    kernel = ROOT / "boot/vmlinuz-linux"
    for name, extra in (("aman", ["--cmdline", ROOT / "etc/kernel/cmdline"]), ("chino", ["--cmdline", ROOT / "etc/kernel/cmdline-chino", "--splash", build / "awal.bmp"])):
        run("mkinitcpio", "-c", ROOT / f"etc/mkinitcpio-{name}.conf", "-k", kernel, "-U", build / f"arch-{name}.efi", *extra)
        if not (target / f"EFI/Linux/arch-{name}.efi").is_file():
            raise Failed(f"arch-{name}.efi tidak sampai di partisi boot")
    block(preset, PRESET)  # baru ikut pembaruan kernel setelah terbukti bisa dibuat
    windows = run("findmnt", "-no", "UUID", ROOT / "boot/efi").split()
    if not windows:
        raise Failed("partisi Windows tidak terpasang di /boot/efi, jadi menu pilihan tidak bisa dibuat")
    (target / PATHS["menu"]).parent.mkdir(parents=True, exist_ok=True)
    menu(build / "menu", target / PATHS["menu"], part["uuid"], windows[-1])
    known = entries()
    for name, title in NAMES.items():
        if title not in known:  # -C: tidak masuk urutan boot
            run("efibootmgr", "-C", "-d", part["disk"], "-p", part["number"], "-L", title, "-l", "\\" + PATHS[name].replace("/", "\\"))
    missing = set(NAMES.values()) - set(entries())
    if missing:
        raise Failed("firmware tidak menyimpan entri " + ", ".join(sorted(missing)))


def panel() -> tuple | None:
    """Mode layar laptop yang dipakai desktop, misalnya ("eDP-1", 1920, 1200, 165)."""
    try:
        for part in json.loads(SCREENS.read_text()):
            for screen in part["data"] if part["name"] == "outputs" else []:
                if screen["connectorName"].startswith("eDP-"):
                    m = screen["mode"]["cvt"]
                    return screen["connectorName"], m["hdisplay"], m["vdisplay"], round(m["clock"] * 1000 / m["htotal"] / m["vtotal"])
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
        pass
    return None


def login(screen: tuple | None) -> None:
    """Mode layar untuk X. Tautannya kosong sampai serah-terima mengisi /run, jadi boot lain tidak berubah."""
    build, link = ROOT / BUILD, ROOT / LOGIN_CONF
    if screen:
        (build / "xorg.conf").write_text(XORG.format(*screen))
        (build / "sddm.conf").write_text(SDDM)
    else:
        (build / "sddm.conf").unlink(missing_ok=True)
    shutil.rmtree(ROOT / "var/lib/chino/login", ignore_errors=True)  # sisa layar login Wayland, 24 Desember 2026
    (ROOT / "usr/local/lib/chino/login-wayland.conf").unlink(missing_ok=True)
    keep(LOGIN_CONF)
    link.parent.mkdir(parents=True, exist_ok=True)
    link.unlink(missing_ok=True)
    link.symlink_to("/run/chino/sddm.conf")


def keep(name: str) -> None:
    """Simpan versi asli sekali, supaya `batal` bisa mengembalikannya."""
    saved = ROOT / BUILD / "asli" / name
    note = saved.with_name(saved.name + ".tidak-ada")
    if saved.exists() or note.exists():
        return
    saved.parent.mkdir(parents=True, exist_ok=True)
    if (ROOT / name).exists():
        shutil.copy2(ROOT / name, saved)
    else:
        note.touch()


def undo() -> None:
    """Setiap langkah dicoba walaupun langkah lain gagal. Catatan aslinya baru dihapus jika semuanya bersih."""
    left = []

    def attempt(step, *args):
        try:
            step(*args)
        except (Failed, OSError) as e:
            left.append(str(e))

    def remove_entries():
        known = entries()
        for title in NAMES.values():
            if title in known:
                run("efibootmgr", "-b", known[title], "-B")

    def remove_ukis():
        target, fstab = ROOT / "boot/chino", ROOT / "etc/fstab"
        if not mounted(target):
            if START not in fstab.read_text():
                return
            run("mount", target)
        for path in PATHS.values():
            (target / path).unlink(missing_ok=True)
        (target / "EFI/chino/tertinggal").unlink(missing_ok=True)
        run("umount", target)
        block(fstab)

    def restore(f, name):
        if f.name.endswith(".tidak-ada"):
            (ROOT / name).with_name(f.name.removesuffix(".tidak-ada")).unlink(missing_ok=True)
        else:
            shutil.copy2(f, ROOT / name)

    preset, saved = ROOT / "etc/mkinitcpio.d/linux.preset", ROOT / BUILD / "asli"
    attempt(remove_entries)
    if preset.exists():
        attempt(block, preset)
    attempt(remove_ukis)
    for f in [p for p in saved.rglob("*") if p.is_file()]:
        attempt(restore, f, f.relative_to(saved))
    for f in [*(ROOT / THEME).glob("tokoh-*.png"), ROOT / "etc/kernel/cmdline-chino"]:
        attempt(f.unlink, True)
    if left:
        raise Failed("belum semuanya bersih, jalankan `batal` sekali lagi. " + "; ".join(left))
    shutil.rmtree(ROOT / BUILD, ignore_errors=True)


def number(name: str) -> str:
    found = entries().get(NAMES[name])
    if not found:
        raise Failed("boot Chino belum dipasang")
    return found


def trial(name: str) -> None:
    run("efibootmgr", "-n", number(name))


def first(ask=input) -> None:
    number("menu")
    print("Setelah ini menu pilihan Arch atau Windows muncul setiap kali laptop dinyalakan.")
    if ask("Apakah menu ini sudah dicoba, dan Windows terbuka dari sana? Ketik ya untuk lanjut: ").strip().lower() != "ya":
        raise Failed("dibatalkan, urutan boot tidak diubah")
    mark = ROOT / BUILD / "utama"
    mark.touch()
    run(ROOT / "usr/local/lib/chino/boot-periksa")


def main(args: list) -> int:
    actions = {("pasang",): install, ("pasang", "catat"): lambda: install(log=True), ("uji", "aman"): lambda: trial("aman"), ("uji", "chino"): lambda: trial("chino"), ("uji", "menu"): lambda: trial("menu"), ("utama",): first, ("batal",): undo}
    if tuple(args) not in actions:
        sys.exit(__doc__)
    if os.geteuid():
        sys.exit("Jalankan dengan sudo.")
    try:
        actions[tuple(args)]()
    except (Failed, OSError, subprocess.SubprocessError) as e:
        print(f"\nGagal: {e}\nBoot lama tidak berubah. Untuk membersihkan: sudo python3 tools/boot_chino.py batal", file=sys.stderr)
        return 1
    print("\n" + {"pasang": "Selesai. Boot lama tetap yang utama.", "uji": "Boot berikutnya memakai ini sekali. Sesudahnya kembali ke boot lama.",
                  "utama": "Menu pilihan didahulukan. Jika setelah reboot masih menu lama yang muncul, dahulukan \"Menu Rabbit House\" di BIOS (F2, tab Boot).", "batal": "Semua sudah dikembalikan."}[args[0]])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
