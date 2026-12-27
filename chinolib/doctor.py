"""Pemeriksaan kesehatan laptop. Hanya membaca."""
import hashlib
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import system


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    text: str
    fix: str = ""
    note: bool = False  # hanya catatan di DevDock, bukan masalah laptop

    def __str__(self):
        line = f"{'ok     ' if self.ok else 'MASALAH'}  {self.name}: {self.text}"
        return line if self.ok or not self.fix else f"{line}\n         Perbaiki: {self.fix}"


def _gb(size: float) -> str:
    return f"{size / 2**30:.1f} GB".replace(".", ",")


def swap(path: Path = Path("/proc/swaps")) -> Check:
    rows = [line.split() for line in path.read_text().splitlines()[1:] if line.strip()]
    if not rows:
        return Check("Swap", False, "tidak ada swap aktif, jadi aplikasi dimatikan saat memori penuh",
                     "sudo systemctl start dev-zram0.swap (atau pasang zram dengan: chino system, lalu reboot)")
    return Check("Swap", True, f"{_gb(sum(int(r[2]) for r in rows) * 1024)} di {', '.join(r[0] for r in rows)}")


def disk() -> Check:
    u = shutil.disk_usage("/")
    percent = 100 * u.free / u.total
    return Check("Disk /", percent >= 10, f"sisa {_gb(u.free)} ({percent:.0f}%)",
                 "sudo paccache -rk1, lalu lihat isi disk dengan: filelight /")


def backup(script: Path) -> Check:
    if not script.is_file():
        return Check("Backup", False, "chino-backup belum terpasang", "chino apply")
    r = subprocess.run([script, "status"], capture_output=True, text=True)
    text = " ".join((r.stdout + r.stderr).split()) or f"gagal dengan kode {r.returncode}"
    return Check("Backup", r.returncode == 0, text, "pasang partisi backup, lalu: chino-backup run")


def services(units: dict) -> list[Check]:
    out = []
    nvidia = [n for n in units["nvidia"] if system.unit(n).get("LoadState") == "loaded"]
    for user, names in ((True, units["user"]), (False, units["system"] + units.get("boot", []) + nvidia)):
        for name in names:
            p = system.problem(name, user)
            fix = f"systemctl --user enable --now {name}" if user else "chino system"
            out.append(Check(f"Service {name}", not p, p or ("siap" if name.startswith("nvidia-") else "aktif"), fix))
    return out


def ollama() -> Check:
    on = subprocess.run(["systemctl", "--quiet", "is-active", "ollama"], stderr=subprocess.DEVNULL).returncode == 0
    return Check("Ollama", True, "aktif" if on else "mati. Menyala sendiri saat popup Chino AI dibuka")


def acer(root: Path = Path("/")) -> Check | None:
    """Kernel baru bisa menolak pengaturan driver ini, lalu kartu Acer di DevDock hilang tanpa pesan."""
    if not (root / "etc/modprobe.d/chino-acer.conf").exists():
        return None
    found = any(name.read_text().strip() == "acer" and (name.parent / "pwm1").exists()
                for name in root.glob("sys/class/hwmon/hwmon*/name"))
    return Check("Kontrol Acer", found, "mode dan kipas siap" if found else "driver Acer tidak membuka kendali kipas",
                 "reboot. Jika tetap sama, lihat: journalctl -k | grep acer_wmi")


def boot(root: Path = Path("/")) -> Check | None:
    """Boot Chino di partisi terpisah. Isi partisinya hanya terbaca root, jadi yang dilihat adalah catatan uki-aman."""
    def bad(text, fix):
        return Check("Boot Chino", False, text, fix)
    preset, target = root / "etc/mkinitcpio.d/linux.preset", root / "boot/chino"
    if not preset.exists() or "# >>> boot chino" not in preset.read_text():
        return None
    kernel = hashlib.sha256((root / "boot/vmlinuz-linux").read_bytes()).hexdigest()
    notes = [root / "var/lib/chino/boot/terpasang" / name for name in ("arch-chino", "arch-aman")]
    if any(not n.exists() or n.read_text() != kernel for n in notes):
        return bad("berkas boot tertinggal dari kernel. Jangan reboot ke Arch Chino atau Arch Aman",
                   "sudo mount /boot/chino (jika belum), lalu: sudo mkinitcpio -P && sudo /usr/local/lib/chino/boot-periksa")
    if not os.path.ismount(target):
        return bad("partisi boot tidak terpasang, jadi pembaruan kernel tidak akan sampai ke sana", "sudo mount /boot/chino")
    ours, plain = ((root / "etc/kernel" / name).read_text().split() for name in ("cmdline-chino", "cmdline"))
    if ours[:len(plain)] != plain:
        return bad("parameter boot berbeda dari boot lama", "di folder repo: sudo python3 tools/boot_chino.py pasang")
    free = shutil.disk_usage(target).free
    if free < 60 * 2**20:
        return bad(f"ruang di partisi boot tinggal {free // 2**20} MB", "lihat isinya: sudo ls -R /boot/chino")
    return Check("Boot Chino", True, "siap")


def git(repo: Path) -> Check:
    def run(*cmd):
        return subprocess.run(["git", "-C", repo, *cmd], capture_output=True, text=True)

    if run("status", "--porcelain").stdout.strip():
        return Check("Repo", False, "ada perubahan yang belum di-commit", f"cd {repo}, lalu: git status", note=True)
    ahead = run("rev-list", "--count", "@{upstream}..HEAD")
    if ahead.returncode:
        return Check("Repo", False, "branch ini belum pernah di-push", "git push -u origin HEAD", note=True)
    if n := int(ahead.stdout):
        return Check("Repo", False, f"{n} commit belum di-push", "git push", note=True)
    return Check("Repo", True, "semua commit sudah di-push", note=True)


def differences(count: int) -> Check:
    return Check("Isi laptop", count == 0, f"{count} perbedaan dengan repo" if count else "sama dengan repo",
                 "chino apply --dry-run untuk melihatnya, lalu chino sync (simpan) atau chino apply (kembalikan)", note=True)


def aur_debug(names: list[str] | None = None) -> Check:
    """Deteksi paket *-debug sisa build AUR lokal yang bisa dibersihkan."""
    if names is None:
        try:
            r = subprocess.run(["pacman", "-Qmq"], capture_output=True, text=True, timeout=5)
            names = r.stdout.splitlines() if r.returncode == 0 else []
        except (OSError, subprocess.SubprocessError):
            names = []
    debugs = sorted(n.strip() for n in names if n.strip().endswith("-debug"))
    if not debugs:
        return Check("Paket debug AUR", True, "bersih (0 paket *-debug)")
    sample = ", ".join(debugs[:4]) + (f" (+{len(debugs) - 4})" if len(debugs) > 4 else "")
    return Check(
        "Paket debug AUR",
        False,
        f"{len(debugs)} paket sisa build: {sample}",
        "sudo pacman -Rns $(pacman -Qmq | grep -- '-debug$')",
    )
