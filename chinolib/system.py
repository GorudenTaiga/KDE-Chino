"""File di /etc dan /usr, layanan sistem, grup, dan firewall. Satu-satunya bagian yang memakai sudo."""
import os
import shutil
import subprocess
import time
from pathlib import Path

from . import files
from .errors import ChinoError

# Yang perlu dimuat ulang setelah file berubah.
RELOAD = {
    "etc/default/earlyoom": ["systemctl", "restart", "earlyoom"],
    "etc/systemd/journald.conf.d/99-size.conf": ["systemctl", "restart", "systemd-journald"],
    "etc/systemd/system/ollama.service.d/override.conf": ["systemctl", "try-restart", "ollama"],
    "usr/local/share/polkit-1/rules.d/49-chino-ollama.rules": ["systemctl", "try-restart", "polkit"],
    "usr/local/share/polkit-1/rules.d/49-chino-ondemand.rules": ["systemctl", "try-restart", "polkit"],
    "usr/local/share/polkit-1/rules.d/49-chino-acer.rules": ["systemctl", "try-restart", "polkit"],
    "etc/udev/rules.d/60-chino-fan.rules": ["udevadm", "control", "--reload"],
    # Berhenti mengembalikan kipas ke Otomatis, jadi versi baru dipakai saat kipas manual dipilih lagi.
    "usr/local/lib/chino/acer-control": ["systemctl", "stop", "chino-fan"],
    "etc/sysctl.d/99-zram-tuning.conf": ["sysctl", "--system"],
}
ZRAM = "etc/systemd/zram-generator.conf"
ACER = "etc/modprobe.d/chino-acer.conf"
# firewall-cmd menolak layanan dan port dalam satu perintah. 53317: LocalSend.
FIREWALL = [["--add-service=kdeconnect"], ["--add-port=53317/tcp", "--add-port=53317/udp"]]


def unit(name: str, user: bool = False) -> dict:
    r = subprocess.run(["systemctl", *(["--user"] if user else []), "show",
                        "--property=LoadState,ActiveState,UnitFileState,ConditionResult,Result", name],
                       capture_output=True, text=True)
    return dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)


def problem(name: str, user: bool = False) -> str:
    """Kosong jika layanan baik-baik saja."""
    u = unit(name, user)
    if u.get("LoadState") != "loaded":
        return "tidak terpasang"
    if u.get("UnitFileState") not in ("enabled", "static", "alias", "generated", "indirect"):
        return "tidak menyala saat boot" if not user else "tidak menyala saat login"
    if u.get("ActiveState") in ("active", "activating", "reloading") or name.startswith("nvidia-"):
        return ""  # layanan NVIDIA hanya berjalan saat laptop tidur
    # Tidak dimulai karena syaratnya tidak terpenuhi, misalnya bluetooth di mesin tanpa bluetooth.
    return "mati" if u.get("ActiveState") == "failed" or u.get("ConditionResult") == "yes" else ""


def in_docker_group() -> bool:
    return "docker" in subprocess.run(["id", "-nG"], capture_output=True, text=True).stdout.split()


def in_kiri_group() -> bool:
    return "kiri" in subprocess.run(["id", "-nG"], capture_output=True, text=True).stdout.split()


def _sudo(*cmd, check=True) -> None:
    if subprocess.run(["sudo", *map(str, cmd)]).returncode and check:
        raise ChinoError(f"perintah ini gagal: sudo {' '.join(map(str, cmd))}")


def apply(changes: list, services: list[str], boot: list[str], user: str, root: Path, backup: Path) -> list[str]:
    """Pasang semuanya, lalu pastikan layanan hidup. Mengembalikan catatan untuk pengguna."""
    notes = []
    for c in changes:
        if c.entry.dst.exists():
            files.save_backup(c.entry.dst, root, backup / "akar")
        _sudo("install", "-Dm755" if os.access(c.entry.src, os.X_OK) else "-Dm644", c.entry.src, c.entry.dst)
    changed = {str(c.entry.dst.relative_to(root)) for c in changes}
    if any("/systemd/" in name for name in changed):
        _sudo("systemctl", "daemon-reload")
    for name in sorted(changed & set(RELOAD)):
        # Ollama tidak terpasang jika kelompok paket nvidia dilewati.
        if RELOAD[name][0] != "systemctl" or unit(RELOAD[name][-1]).get("LoadState") == "loaded":
            _sudo(*RELOAD[name])
    if ZRAM in changed:
        # Mengganti ukuran sekarang berarti mematikan swap saat laptop dipakai.
        notes.append("Ukuran zram yang baru berlaku setelah reboot.")
    if ACER in changed:
        notes.append("Mode dan kipas Acer berlaku setelah reboot.")
    watched = []
    for name in services:
        state = problem(name)
        if state == "tidak terpasang":
            notes.append(f"{name}: tidak terpasang, dilewati")
            continue
        watched.append(name)
        if state:
            _sudo("systemctl", "enable", *([] if name.startswith("nvidia-") else ["--now"]), name, check=False)
    for name in boot:  # memulai layar login sekarang bisa menutup sesi yang sedang dipakai
        if problem(name) == "tidak menyala saat boot":
            _sudo("systemctl", "enable", name)
            notes.append(f"{name}: mulai menyala setelah reboot")
    if shutil.which("kiri") and not in_kiri_group():
        _sudo("usermod", "-aG", "kiri", user, check=False)
        notes.append("Grup kiri berlaku setelah login ulang.")
    if shutil.which("docker") and not in_docker_group():
        _sudo("usermod", "-aG", "docker", user)
        notes.append("Grup docker berlaku setelah login ulang.")
    if "firewalld" in services or shutil.which("firewall-cmd"):
        for args in FIREWALL:
            _sudo("firewall-cmd", "--permanent", *args)
        _sudo("firewall-cmd", "--reload")
    time.sleep(1)
    down = [f"{n} ({p})" for n in watched if (p := problem(n))]
    if down:
        raise ChinoError("layanan ini tidak kembali aktif: " + ", ".join(down) + ". Lihat: systemctl status NAMA")
    return notes
