"""Proyek di partisi Umum, milik Windows dan biasanya tertutup di Linux.

Partisinya hanya dibuka saat pengguna memilih proyek di sana. Selama tertutup, nama proyek berasal dari
ingatan terakhir. Isi partisi hanya dibaca.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

DEVICE = Path(os.environ.get("CHINO_UMUM_DISK", "/dev/disk/by-label/Umum"))
MOUNTS = Path(os.environ.get("CHINO_UMUM_MOUNTS", "/proc/self/mounts"))
CACHE = Path.home() / ".local/state/chino/proyek-umum.json"
MARKERS = {".git", "package.json", "composer.json", "artisan", "go.mod", "pyproject.toml", "Cargo.toml", "compose.yaml", "docker-compose.yml"}
DEPTH = 3
FRESH = 30  # detik

_counts: dict[str, tuple[int | None, float]] = {}
_counting = threading.Lock()


def mounted() -> Path | None:
    """Folder tempat Umum terbuka, None jika tertutup."""
    try:
        device = str(DEVICE.resolve(strict=True))
        for line in MOUNTS.read_text().splitlines():
            source, target = line.split()[:2]
            if source == device:
                return Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), target))
    except (OSError, ValueError):
        pass
    return None


def scan(folder: Path, depth: int = DEPTH) -> list[Path]:
    """Folder proyek teratas; isi sebuah proyek tidak dicari lagi."""
    try:
        entries = [e for e in os.scandir(folder) if not e.name.startswith("$")]
        if depth < DEPTH and any(e.name in MARKERS for e in entries):
            return [folder]
        inside = [Path(e.path) for e in entries if depth and not e.name.startswith(".") and e.name != "node_modules" and e.is_dir(follow_symlinks=False)]
    except OSError:
        return []
    return [p for sub in inside for p in scan(sub, depth - 1)]


def names() -> list[str]:
    """"Mardawa/portal", relatif terhadap Umum/Projects."""
    if not DEVICE.exists():
        return []
    try:
        old = json.loads(CACHE.read_text(encoding="utf-8"))
        if not isinstance(old, list) or not all(isinstance(n, str) for n in old):
            old = []
    except (OSError, ValueError):
        old = []
    root = mounted()
    if not root:
        return old
    found = sorted((str(p.relative_to(root / "Projects")) for p in scan(root / "Projects")), key=str.casefold)
    if found != old:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        part = CACHE.with_name(f"{CACHE.name}.{os.getpid()}")
        part.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
        part.replace(CACHE)
    return found


def mount() -> tuple[Path | None, str]:
    """(folder, masalah). Password, jika diminta, diisi pengguna di jendela KDE."""
    if root := mounted():
        return root, ""
    try:
        disk = f"/org/freedesktop/UDisks2/block_devices/{DEVICE.resolve(strict=True).name}"
        r = subprocess.run(["busctl", "--system", "--timeout=180", "call", "org.freedesktop.UDisks2", disk,
                            "org.freedesktop.UDisks2.Filesystem", "Mount", "a{sv}", "0"], capture_output=True, text=True, timeout=200)
    except FileNotFoundError:
        return None, "Partisi Umum tidak ditemukan."
    except (OSError, subprocess.TimeoutExpired):
        return None, "Umum tidak terbuka karena terlalu lama menunggu."
    if root := mounted():
        return root, ""
    if "authorized" in r.stderr.lower():
        return None, "Umum tetap tertutup karena password tidak diisi atau salah."
    return None, ("Umum tidak bisa dibuka. Kalau Windows terakhir tidak benar-benar mati (Fast Startup atau hibernasi), "
                  f"masuk ke Windows lalu pilih Restart.\n{r.stderr.strip()[:200]}")


def _count(paths: list[Path]) -> None:
    try:
        for path in paths:
            if time.monotonic() - _counts.get(str(path), (None, -FRESH))[1] < FRESH:
                continue
            count = None
            try:
                r = subprocess.run(["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(path), "status", "--porcelain"],
                                   capture_output=True, text=True, timeout=15)
                count = len(r.stdout.splitlines()) if r.returncode == 0 else None
            except (OSError, subprocess.TimeoutExpired):
                pass
            _counts[str(path)] = count, time.monotonic()
    finally:
        _counting.release()


def changes(paths: list[Path]) -> dict[str, int | None]:
    """Jumlah perubahan yang sudah diketahui. Sisanya dihitung di belakang supaya KRunner tidak menunggu."""
    paths = [p for p in paths if (p / ".git").exists()]
    if paths and _counting.acquire(blocking=False):
        threading.Thread(target=_count, args=(paths,), daemon=True).start()
    return {str(p): _counts[str(p)][0] for p in paths if str(p) in _counts}
