"""Update aman: baca berita Arch, catat titik kembali, update, lalu periksa hasilnya sesudah restart.

Titik kembali berisi daftar versi semua paket. File paket lamanya diambil dari cache pacman, yang menyimpan dua versi terakhir (`PACCACHE_ARGS="-k2"`).
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as xml
from email.utils import parsedate_to_datetime
from pathlib import Path

POINTS = Path.home() / ".local/state/chino/update"
UPDATE_CFG = Path.home() / ".config/chino/update.json"
CACHE = Path("/var/cache/pacman/pkg")
AUR_CACHE = Path.home() / ".cache/yay"
FEED = "https://archlinux.org/feeds/news/"
KEEP, SPACE = 5, 3 * 2 ** 30
HANDS = re.compile(r"manual intervention|intervention (is )?(required|needed)|before (you )?(upgrad|updat)|--overwrite|pacman -(R|Sy)", re.I)
# Yang paling terasa kalau rusak, dengan nama yang mudah dikenali.
CORE = {"Kernel": r"linux(-lts|-zen|-firmware)?$", "Driver NVIDIA": r"nvidia-(open|utils)", "Desktop": r"kwin$|plasma-(desktop|workspace)$|qt6-base$|mesa$",
        "Suara": r"pipewire$|wireplumber$", "Jaringan": r"networkmanager$|wpa_supplicant$|iwd$", "Dasar sistem": r"glibc$|systemd$|pacman$|mkinitcpio$"}
RESTART = re.compile(r"linux(-lts|-zen)?$|linux-firmware|nvidia|mesa$|systemd$|glibc$|kwin$|plasma-workspace$|qt6-base$|pipewire$|networkmanager$")
KWIN_BUILT = ("kwin-effects-better-blur-dx", "klassy")  # dirakit untuk satu versi KWin


def out(*command: str, timeout: float = 20) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=timeout, env={**os.environ, "LC_ALL": "C.UTF-8"}).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def boot_id() -> str:
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def free_space() -> int:
    return shutil.disk_usage("/").free


def packages() -> dict[str, str]:
    return dict(line.split() for line in out("pacman", "-Q").splitlines() if len(line.split()) == 2)


# Berita Arch

def fetch_news() -> str:
    with urllib.request.urlopen(urllib.request.Request(FEED, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
        return r.read(2_000_000).decode("utf-8", "replace")


def parse_time(text: str) -> float:
    return parsedate_to_datetime(text).timestamp()


def plain(text: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", "", html.unescape(text)))
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


def news(feed: str, since: float) -> list[dict]:
    found = []
    for item in xml.fromstring(feed).iter("item"):
        read = lambda tag: item.findtext(tag) or ""
        try:
            when = parse_time(read("pubDate"))
        except (TypeError, ValueError):
            when = time.time()
        if when > since:
            title, text, link = plain(read("title")), plain(read("description")), read("link").strip()
            found.append({"judul": title, "isi": text, "waktu": when, "penting": bool(HANDS.search(f"{title} {text}")),
                          "tautan": link if re.fullmatch(r"https://archlinux\.org/news/[\w%-]+/?", link) else "https://archlinux.org/news/"})
    return found


# Kesehatan

def health() -> dict:
    """Keadaan bagian yang paling sering rusak sesudah update."""
    devices = [line.split(":") for line in out("nmcli", "-t", "-f", "TYPE,STATE", "device").splitlines()]
    sinks = [line.split("\t")[1] for line in out("pactl", "list", "short", "sinks").splitlines() if line.count("\t") > 1]
    failed = {line.split()[0] for scope in ([], ["--user"]) for line in out("systemctl", *scope, "--failed", "--plain", "--no-legend").splitlines() if line.split()}
    enabled = [line.split()[0] for line in out("systemctl", "--user", "list-unit-files", "--state=enabled", "--no-legend", "chino-*.service").splitlines() if line.split()]
    active = {u for u in enabled if out("systemctl", "--user", "is-active", u).strip() == "active"}
    try:
        effects = json.loads(out("busctl", "--user", "--json=short", "get-property", "org.kde.KWin", "/Effects", "org.kde.kwin.Effects", "loadedEffects"))["data"]
    except (ValueError, KeyError, TypeError):
        effects = []
    return {"wifi": any(d[0] == "wifi" for d in devices), "suara": any("auto_null" not in s for s in sinks), "gpu": any(Path("/dev/dri").glob("renderD*")),
            "nvidia": "GPU 0" in out("nvidia-smi", "-L"), "panel": out("systemctl", "--user", "is-active", "plasma-plasmashell.service").strip() == "active",
            "chino": sorted(active), "layanan": sorted(u for u in failed if "coredump" not in u), "efek": sorted(e for e in effects if "blur" in e)}


def compare(before: dict, now: dict) -> list[str]:
    """Yang tadinya baik dan sekarang tidak."""
    told = {"wifi": "Kartu Wi-Fi tidak terdeteksi", "suara": "Tidak ada keluaran suara", "gpu": "GPU tidak terdeteksi", "nvidia": "Driver NVIDIA tidak menjawab", "panel": "Panel Plasma tidak berjalan"}
    broken = [text for key, text in told.items() if before.get(key) and not now.get(key)]
    for key, text, gone in (("efek", "Efek KWin tidak termuat", True), ("chino", "Service berhenti", True), ("layanan", "Layanan gagal", False)):
        a, b = set(before.get(key, [])), set(now.get(key, []))
        if changed := sorted(a - b if gone else b - a):
            broken.append(f"{text}: {', '.join(changed)}")
    return broken


# Titik kembali

def points() -> list[Path]:
    return sorted(POINTS.glob("2*.json"))


def latest() -> dict | None:
    for path in reversed(points()):
        try:
            return {**json.loads(path.read_text()), "file": path}
        except (OSError, ValueError):
            continue
    return None


def save(point: dict) -> None:
    POINTS.mkdir(parents=True, exist_ok=True)
    path = point.get("file") or POINTS / time.strftime("%Y%m%d-%H%M%S.json", time.localtime(point["waktu"]))
    part = path.with_suffix(".tmp")
    part.write_text(json.dumps({k: v for k, v in point.items() if k != "file"}, ensure_ascii=False))
    part.replace(path)
    point["file"] = path
    waiting = POINTS / "menunggu"  # service pemeriksa hanya jalan kalau file ini ada
    waiting.touch() if point["status"] == "menunggu" else waiting.unlink(missing_ok=True)
    for old in points()[:-KEEP]:
        old.unlink()


def package_file(name: str, version: str) -> Path | None:
    for folder, pattern in ((CACHE, ""), (AUR_CACHE, "*/")):
        for arch in ("x86_64", "any"):
            for path in folder.glob(f"{pattern}{name}-{version}-{arch}.pkg.tar.*"):
                if not path.name.endswith((".sig", ".part")):
                    return path
    return None


# Yang dilihat pengguna

def ask(question: str) -> bool:
    try:
        return input(f"{question} [y/N] ").strip().lower() in ("y", "ya")
    except EOFError:
        return False


def heading(text: str) -> None:
    print(f"\n\033[1;34m{text}\033[0m")


def pending() -> dict[str, tuple[str, str]] | None:
    """Paket resmi yang punya versi baru, atau None kalau pemeriksaannya gagal."""
    try:
        r = subprocess.run(["checkupdates", "--nocolor"], capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode not in (0, 2):
        return None
    return {p[0]: (p[1], p[3]) for p in (line.split() for line in r.stdout.splitlines()) if len(p) == 4}


def survey() -> tuple[dict | None, list[str], list[dict]]:
    """Tampilkan yang akan berubah dan berita yang belum dibaca."""
    print("Memeriksa update dan berita Arch…")
    new = pending()
    if new is None:
        print("Daftar update tidak bisa diambil. Periksa jaringan, lalu coba lagi.")
        return None, [], []
    aur = [line for line in out("yay", "-Qua", timeout=60).splitlines() if "->" in line]
    if not new and not aur:
        print("Semua paket sudah terbaru.")
        return new, aur, []
    heading(f"{len(new)} paket resmi dan {len(aur)} paket AUR punya versi baru")
    for label, pattern in CORE.items():
        for name, (old, version) in new.items():
            if re.match(pattern, name):
                print(f"  {label + ':':15}{name} {old} → {version}")
    for line in aur:
        print(f"  {'AUR:':15}{line.partition(' [')[0].strip().replace('->', '→')}")
    last = latest()
    try:
        found = news(fetch_news(), last["waktu"] if last else time.time() - 30 * 86400)
    except (OSError, ValueError, xml.ParseError):
        print("\nBerita Arch tidak bisa dibuka. Lihat sendiri dulu: https://archlinux.org/news/")
        return new, aur, [{"penting": True}]
    if found:
        heading("Berita Arch yang belum lewat")
        for n in found:
            print(f"  {'[PERLU TINDAKAN] ' if n['penting'] else ''}{n['judul']} ({time.strftime('%d-%m-%Y', time.localtime(n['waktu']))})\n    {n['tautan']}")
            if n["penting"]:
                print(f"    {n['isi'][:600]}")
    return new, aur, found


def look() -> int:
    return 1 if survey()[0] is None else 0


def timeshift_enabled(cfg_path: Path = UPDATE_CFG) -> bool:
    if os.environ.get("CHINO_UPDATE_TIMESHIFT") == "1":
        return True
    try:
        return bool(json.loads(cfg_path.read_text(encoding="utf-8")).get("timeshift", False))
    except (OSError, ValueError):
        return False


def maybe_timeshift(pkgs: dict | set | list, cfg_path: Path = UPDATE_CFG) -> bool:
    """Buat snapshot Timeshift otomatis bila diaktifkan dan ada paket inti (kernel/driver/DE) yang berubah."""
    if not timeshift_enabled(cfg_path) or not shutil.which("timeshift"):
        return False
    names = list(pkgs.keys()) if isinstance(pkgs, dict) else list(pkgs)
    if not any(re.match(pat, pkg) for pkg in names for pat in CORE.values()):
        return False
    print("Paket inti berubah; membuat snapshot Timeshift sebelum upgrade...")
    return subprocess.run(
        ["sudo", "timeshift", "--create", "--comments", "chino-update pre-upgrade", "--tags", "O"],
        check=False,
    ).returncode == 0


def start() -> int:
    new, aur, found = survey()
    if new is None:
        return 1
    if not new and not aur:
        return 0
    if free_space() < SPACE:
        print(f"\nDisk tinggal {free_space() / 2 ** 30:.1f} GB. Kosongkan dulu; jalankan chino-ruang untuk melihat yang bisa dibersihkan.")
        return 1
    if any(n["penting"] for n in found) and not ask("\nAda berita yang mungkin perlu tindakan. Sudah kamu baca dan tetap lanjut?"):
        return 0
    if not ask("\nBuat titik kembali lalu update sekarang?"):
        return 0
    before = packages()
    missing = [n for n in new if n in before and not package_file(n, before[n])]
    point = {"waktu": time.time(), "boot": boot_id(), "paket": before, "kesehatan": health(), "status": "menunggu"}
    save(point)
    print(f"Titik kembali tersimpan: {len(before)} paket." + (f" Tanpa file lama di cache: {', '.join(missing)}." if missing else ""))
    maybe_timeshift([*new, *aur])
    done = subprocess.run(["sudo", "pacman", "-Syu"]).returncode == 0 if new else True
    if done and aur:
        heading("Paket AUR")
        done = subprocess.run(["yay", "-Sua"]).returncode == 0
    now = packages()
    changed = {n for n in {*before, *now} if before.get(n) != now.get(n)}
    if not changed:
        point["file"].unlink()
        (POINTS / "menunggu").unlink(missing_ok=True)
        print("\nUpdate tidak selesai; tidak ada paket yang berubah.")
        return 1
    built = [n for n in KWIN_BUILT if n in now and n not in changed]
    if "kwin" in changed and built and ask(f"\nKWin berubah. Rakit ulang {' dan '.join(built)} supaya tetap termuat?"):
        subprocess.run(["yay", "-S", "--rebuild", *built])
    heading("Selesai" if done else "Sebagian update tidak selesai")
    print(f"{len(changed)} paket berubah. Kalau ada yang rusak: chino-update kembali")
    if leftovers := out("pacdiff", "--output").split():
        print(f"Ada setelan baru yang perlu dilihat dengan pacdiff: {', '.join(leftovers)}")
    if any(RESTART.match(n) for n in changed):
        print("Restart laptop supaya semuanya memakai versi baru. Wi-Fi, suara, GPU, dan panel diperiksa sendiri sesudahnya.")
    return 0 if done else 1


def after() -> list[str] | None:
    """Bandingkan dengan sebelum update. None kalau tidak ada yang perlu diperiksa."""
    point = latest()
    if not point or point["status"] != "menunggu" or point["boot"] == boot_id():
        return None
    broken = compare(point["kesehatan"], health())
    point["status"] = "rusak" if broken else "baik"
    save(point)
    return broken


def back() -> int:
    point = latest()
    if not point:
        print("Belum ada titik kembali. Titik itu dibuat saat update lewat chino-update.")
        return 1
    now, old = packages(), point["paket"]
    changed = {n: v for n, v in old.items() if now.get(n) != v}
    added = sorted(set(now) - set(old))
    if not changed:
        print("Semua paket sudah sama dengan titik kembali.")
        return 0
    files = {n: package_file(n, v) for n, v in changed.items()}
    heading(f"Kembali ke {time.strftime('%d-%m-%Y %H:%M', time.localtime(point['waktu']))}")
    for name, version in changed.items():
        print(f"  {name} {now.get(name, '(terhapus)')} → {version}" if files[name] else f"  {name} {version}: file lamanya sudah tidak ada, dilewati")
    if added:
        print(f"  Tetap terpasang karena baru: {', '.join(added)}")
    if not any(files.values()):
        print("Tidak ada file paket lama yang tersisa.")
        return 1
    if not ask("\nPasang versi lama ini?"):
        return 0
    if subprocess.run(["sudo", "pacman", "-U", *(str(f) for f in files.values() if f)]).returncode:
        print("\nPacman menolak; tidak ada yang diubah. Baca pesannya di atas.")
        return 1
    point["status"] = "dikembalikan"
    save(point)
    print("\nSudah kembali. Restart laptop. Update berikutnya akan memasang versi baru lagi.")
    return 0
