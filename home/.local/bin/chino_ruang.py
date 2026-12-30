"""Pencatat ruang disk: ukuran folder dicatat tiap hari, jadi terlihat apa yang membuat disk penuh.

Hanya folder yang bisa dibaca pengguna yang dihitung satu per satu. Sisanya, misalnya milik Docker, disebut "bagian sistem".
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

HOME = Path.home()
NOTES = HOME / ".local/state/chino/ruang"
MB, GB, DAY = 2 ** 20, 2 ** 30, 86400
DEPTH, SMALLEST, NOTABLE = 6, 5 * MB, 50 * MB
KEEP_DAYS = 60
LOW, SOON = 0.08, 7  # bagian disk, hari
CLEANABLE = MB * 5
# Hanya yang dibuat ulang sendiri. Cache pacman dan yay tidak ada di sini karena dipakai untuk mengembalikan versi lama.
CACHES = {
    "go": ("cache build Go", ".cache/go-build"),
    "npm": ("cache npm", ".npm/_cacache"),
    "cargo": ("cache crate Cargo", ".cargo/registry/cache"),
    "cargo-src": ("ekstrak crate Cargo", ".cargo/registry/src"),
    "composer": ("cache Composer", ".cache/composer"),
    "pip": ("cache pip", ".cache/pip"),
    "uv": ("cache uv", ".cache/uv"),
    "swc": ("cache Next.js", ".cache/next-swc"),
    "gambar": ("gambar kecil Dolphin", ".cache/thumbnails"),
    "sampah": ("Tempat Sampah", ".local/share/Trash"),
}


def size(number: float) -> str:
    return (f"{number / GB:.1f} GB" if number >= GB else f"{number / MB:.0f} MB").replace(".", ",")


def short(path: str) -> str:
    home = str(HOME)
    return "~" + path[len(home):] if path == home or path.startswith(home + "/") else path


# Mencatat

def scan(root: Path = Path("/")) -> dict[str, int]:
    r = subprocess.run(["du", "-x", f"--max-depth={DEPTH}", "-B1", str(root)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace")
    found = {}
    for line in r.stdout.splitlines():
        number, _, path = line.partition("\t")
        if number.isdigit() and int(number) >= SMALLEST:
            found[path] = int(number)
    return found


def save(note: dict) -> None:
    NOTES.mkdir(parents=True, exist_ok=True)
    path = NOTES / time.strftime("%Y-%m-%d.json", time.localtime(note["waktu"]))
    part = path.with_suffix(f".{os.getpid()}")
    part.write_text(json.dumps(note, ensure_ascii=False))
    part.replace(path)
    for old in sorted(NOTES.glob("*.json")):
        if old.stem < time.strftime("%Y-%m-%d", time.localtime(time.time() - KEEP_DAYS * DAY)):
            old.unlink()


def record() -> list[dict]:
    disk = shutil.disk_usage("/")
    save({"waktu": time.time(), "total": disk.total, "terpakai": disk.used, "bebas": disk.free, "folder": scan()})
    return load()


def load() -> list[dict]:
    notes = []
    for path in sorted(NOTES.glob("*.json")):
        try:
            note = json.loads(path.read_text())
            note["waktu"], note["bebas"], note["folder"]
            notes.append(note)
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return notes


# Membaca catatan

def before(notes: list[dict], days: int) -> dict | None:
    """Catatan pembanding: yang terbaru dari sedikitnya sekian hari lalu, atau yang paling lama."""
    if len(notes) < 2:
        return None
    limit = notes[-1]["waktu"] - (days - 0.5) * DAY
    return next((n for n in reversed(notes[:-1]) if n["waktu"] <= limit), notes[0])


def growth(old: dict[str, int], new: dict[str, int]) -> list[tuple[str, int]]:
    """Folder terdalam yang menjelaskan pertambahannya, terbesar dulu."""
    children: dict[str, list[str]] = {}
    for path in new:
        parent = path
        while parent != "/":
            parent = parent.rpartition("/")[0] or "/"
            if parent in new:
                children.setdefault(parent, []).append(path)
                break
    out = []

    def explain(path: str) -> int:
        more = new[path] - old.get(path, 0)
        told = 0
        for child in children.get(path, []):
            if new[child] - old.get(child, 0) >= NOTABLE:
                told += explain(child)
        if more - told >= NOTABLE:
            out.append((path, more - told))
            told = more
        return told
    for top in [p for p in new if not any(p in c for c in children.values())]:
        explain(top)
    return sorted(out, key=lambda e: -e[1])


def days_left(notes: list[dict]) -> int | None:
    """Perkiraan hari sampai penuh, dari laju dua minggu terakhir."""
    recent = [n for n in notes if n["waktu"] >= notes[-1]["waktu"] - 14 * DAY]
    days = (recent[-1]["waktu"] - recent[0]["waktu"]) / DAY
    if len(recent) < 4 or days < 3:
        return None
    pace = (recent[-1]["terpakai"] - recent[0]["terpakai"]) / days
    return int(recent[-1]["bebas"] / pace) if pace > 10 * MB else None


def warning(notes: list[dict]) -> str:
    now, left = notes[-1], days_left(notes)
    if now["bebas"] < LOW * now["total"]:
        text = f"Sisa {size(now['bebas'])}."
    elif left is not None and left <= SOON:
        text = f"Dengan laju sekarang, disk penuh sekitar {left} hari lagi. Sisa {size(now['bebas'])}."
    else:
        return ""
    old = before(notes, 7)
    top = growth(old["folder"], now["folder"])[:1] if old else []
    return text + "".join(f" Yang paling bertambah: {short(p)} (+{size(n)})." for p, n in top) + " Ketik \"ruang\" di KRunner."


def summary(notes: list[dict], days: int = 7) -> tuple[str, str]:
    now, old, left = notes[-1], before(notes, days), days_left(notes)
    title = f"Disk terisi {100 * (1 - now['bebas'] / now['total']):.0f}%, sisa {size(now['bebas'])}"
    if not old:
        return title, "Catatan baru dimulai; perbandingan ada mulai besok"
    change = now["terpakai"] - old["terpakai"]
    text = f"{'Bertambah' if change >= 0 else 'Berkurang'} {size(abs(change))} sejak {time.strftime('%d-%m', time.localtime(old['waktu']))}"
    return title, text + (f" · penuh sekitar {left} hari lagi" if left is not None else "")


def report(days: int) -> str:
    notes = load()
    if not notes:
        return "Belum ada catatan. Jalankan: chino-ruang catat"
    title, text = summary(notes, days)
    lines = [title, text, ""]
    if old := before(notes, days):
        found = growth(old["folder"], notes[-1]["folder"])
        lines += ["Yang bertambah:", *(f"  +{size(n)}  {short(p)}" for p, n in found[:15])] if found else ["Tidak ada folder yang bertambah lebih dari 50 MB."]
        hidden = notes[-1]["terpakai"] - old["terpakai"] - (notes[-1]["folder"].get("/", 0) - old["folder"].get("/", 0))
        if hidden >= NOTABLE:
            lines.append(f"  +{size(hidden)}  bagian sistem yang tidak bisa dibaca, misalnya Docker atau log")
    else:
        lines += ["Folder terbesar:", *(f"  {size(n)}  {short(p)}" for p, n in biggest(notes[-1]["folder"])[:15])]
    if caches := cleanable():
        lines += ["", "Aman dibersihkan (dibuat ulang saat dibutuhkan):", *(f"  {size(c['ukuran'])}  {c['nama']}: chino-ruang bersih {c['id']}" for c in caches)]
    return "\n".join(lines)


def biggest(folders: dict[str, int]) -> list[tuple[str, int]]:
    """Folder besar tanpa menyebut induk yang isinya hanya folder besar itu."""
    return growth({}, {p: n for p, n in folders.items() if n >= 300 * MB})


# Membersihkan

def _measure(path: Path) -> int:
    r = subprocess.run(["du", "-sx", "-B1", str(path)], capture_output=True, text=True)
    number = r.stdout.partition("\t")[0]
    return int(number) if number.isdigit() else 0


def _folder(name: str) -> Path | None:
    path = HOME / CACHES[name][1]
    return path if path.is_dir() and path.resolve() == HOME.resolve() / CACHES[name][1] else None


def cleanable() -> list[dict]:
    found = [{"id": name, "nama": CACHES[name][0], "ukuran": _measure(path)} for name in CACHES if (path := _folder(name))]
    return sorted((f for f in found if f["ukuran"] >= CLEANABLE), key=lambda f: -f["ukuran"])


def clean(name: str) -> int:
    """Kosongkan satu cache. Hasilnya byte yang dilepas."""
    CACHES[name]
    path = _folder(name)
    if not path:
        return 0
    freed = _measure(path)
    for inside in path.iterdir():
        if inside.is_dir() and not inside.is_symlink():
            shutil.rmtree(inside, ignore_errors=True)
        else:
            inside.unlink(missing_ok=True)
    return freed - _measure(path)
