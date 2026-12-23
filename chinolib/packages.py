"""Daftar paket di packages/*.txt, dan pemasangannya."""
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .errors import ChinoError

GROUPS = ("inti", "aplikasi", "nvidia")


@dataclass(frozen=True)
class Package:
    name: str
    source: str = ""  # "" (repo resmi) | aur | flatpak
    unless: str = ""  # tidak perlu dipasang jika path ini ada

    def __str__(self):
        return f"{self.source}/{self.name}" if self.source else self.name


def listed(folder: Path, skip=()) -> list[Package]:
    if unknown := set(skip) - set(GROUPS):
        raise ChinoError(f"kelompok paket tidak dikenal: {', '.join(sorted(unknown))}. Pilihan: {', '.join(GROUPS)}")
    out = []
    for group in GROUPS:
        path = folder / f"{group}.txt"
        if group in skip or not path.is_file():
            continue
        for line in path.read_text().splitlines():
            if words := line.split("#")[0].split():
                source, _, name = words[0].rpartition("/")
                out.append(Package(name, source, words[1] if len(words) > 1 else ""))
    return out


def _lines(*cmd) -> set[str]:
    if not shutil.which(cmd[0]):
        return set()
    return set(subprocess.run(cmd, capture_output=True, text=True).stdout.split())


def _flatpaks() -> set[str]:
    return _lines("flatpak", "list", "--app", "--columns=application")


def unlisted(folder: Path) -> list[str]:
    """Paket yang dipasang sendiri oleh pengguna, tetapi belum ada di daftar."""
    have = {*(Package(n) for n in _lines("pacman", "-Qqen")), *(Package(n, "aur") for n in _lines("pacman", "-Qqem")),
            *(Package(n, "flatpak") for n in _flatpaks())}
    known = {(p.source, p.name) for p in listed(folder)}
    return sorted(str(p) for p in have if (p.source, p.name) not in known and not p.name.endswith("-debug"))


def missing(folder: Path, home: Path, skip=()) -> list[Package]:
    system, flatpak = _lines("pacman", "-Qq"), _flatpaks()
    return sorted((p for p in listed(folder, skip)
                   if p.name not in (flatpak if p.source == "flatpak" else system)
                   and not (p.unless and Path(p.unless.replace("~", str(home), 1)).exists())), key=lambda p: p.name)


def install_steps(wanted: list[Package]):
    """(keterangan, perintah) berurutan. Paket AUR satu per satu, supaya satu kegagalan tidak menghentikan yang lain."""
    official = [p.name for p in wanted if not p.source]
    # -Syu juga dijalankan tanpa paket baru: Arch tidak mendukung pemasangan di atas sistem yang belum diperbarui.
    yield "paket resmi", ["sudo", "pacman", "-Syu", "--needed", "--noconfirm", *official]
    aur = [p.name for p in wanted if p.source == "aur"]
    if aur and not shutil.which("yay"):
        yield "yay", _build_yay
    for name in aur:
        if name != "yay-bin":
            yield name, ["yay", "-S", "--needed", "--noconfirm", name]
    flatpak = [p.name for p in wanted if p.source == "flatpak"]
    if flatpak:
        yield "flathub", ["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
                          "https://dl.flathub.org/repo/flathub.flatpakrepo"]
    for name in flatpak:
        yield name, ["flatpak", "install", "--user", "-y", "--noninteractive", "flathub", name]


def _build_yay() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        return (subprocess.run(["git", "clone", "--depth=1", "https://aur.archlinux.org/yay-bin.git", f"{tmp}/yay-bin"]).returncode == 0
                and subprocess.run(["makepkg", "-si", "--noconfirm"], cwd=f"{tmp}/yay-bin").returncode == 0)
