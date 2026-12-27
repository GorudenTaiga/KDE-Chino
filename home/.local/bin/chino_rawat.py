"""Merawat laptop dari KRunner: ram, ruang, versi, dan update."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
from pathlib import Path

import chino_ruang as ruang
import chino_versi as versi

BIN = Path.home() / ".local/bin"
RAM_NOTE = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "chino/ram.json"
UPDATE = {"": ("Update aman", "Baca berita Arch, buat titik kembali, lalu update", "system-software-update"),
          "lihat": ("Lihat update yang tersedia", "Hanya melihat, tidak mengubah apa pun", "view-list-details"),
          "kembali": ("Kembali ke versi sebelum update", "Pasang lagi paket lama dari titik kembali terakhir", "edit-undo")}


def launch(*command: str) -> None:
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def item(what: str, title: str, text: str, icon: str, score: float = 0.96):
    return f"rawat:{what}", title, icon, 100, score, {"subtext": text, "category": "Perawatan"}


def ram() -> list:
    facts = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    left = int(facts["MemAvailable"].split()[0]) * 1024
    try:
        paused = json.loads(RAM_NOTE.read_text())["dijeda"]
    except (OSError, ValueError, KeyError):
        paused = []
    found = [item("ram:sekarang", "Jeda aplikasi yang tidak dipakai", f"RAM tersisa {ruang.size(left)} · lanjut sendiri saat jendelanya dibuka", "media-playback-pause")]
    if paused:
        found.append(item("ram:lanjutkan", "Lanjutkan semua aplikasi", f"Sedang dijeda: {', '.join(paused)}", "media-playback-start", 0.97))
    return found


def disk() -> list:
    notes = ruang.load()
    title, text = ruang.summary(notes) if notes else ("Pemakaian disk", "Catatan pertama belum dibuat")
    found = [item("ruang:laporan", title, text, "drive-harddisk", 0.98)]
    if notes and (old := ruang.before(notes, 7)):
        found += [item(f"folder:{path}", f"+{ruang.size(grown)} di {ruang.short(path)}", "Buka foldernya", "folder", 0.97 - n / 100)
                  for n, (path, grown) in enumerate(ruang.growth(old["folder"], notes[-1]["folder"])[:5])]
    return found


def stored(words: str) -> list:
    """File yang punya versi tersimpan, termasuk yang sudah dihapus."""
    try:
        db = sqlite3.connect(f"{(versi.STORE / 'daftar.db').as_uri()}?mode=ro", uri=True, timeout=1)
    except sqlite3.Error:
        return []
    like = "%" + words.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    try:
        rows = db.execute("SELECT path, count(sidik) FROM versi WHERE path LIKE ? ESCAPE '\\' GROUP BY path HAVING count(sidik) > 0 ORDER BY max(waktu) DESC LIMIT 200", (like,)).fetchall()
    except sqlite3.Error:
        return []
    finally:
        db.close()
    named = [(path, count) for path, count in rows if words in os.path.basename(path).lower()][:6]
    return [item(f"versi:{path}", f"Versi {os.path.basename(path)}", f"{count} versi · {ruang.short(os.path.dirname(path))}" + ("" if os.path.exists(path) else " · sudah dihapus"),
                 "view-history") for path, count in named]


def matches(query: str) -> list:
    first, _, rest = query.strip().lower().partition(" ")
    rest = rest.strip()
    if first == "ram" and not rest:
        return ram()
    if first == "ruang" and rest in ("bersih", "bersihkan"):
        return [item(f"bersih:{name}", f"Kosongkan {about[0]}", "Ukurannya ditunjukkan dan ditanyakan dulu", "edit-clear-history") for name, about in ruang.CACHES.items()]
    if first == "ruang" and not rest:
        return disk()
    if first == "versi":
        return stored(rest) if len(rest) > 1 else [item("versi:", "Mesin waktu file", "File di Projects yang berubah atau terhapus. Ketik versi <nama file> untuk mencari", "view-history")]
    if first == "update" and not rest:
        return [item(f"update:{key}", *text, 0.97 - n / 100) for n, (key, text) in enumerate(UPDATE.items())]
    return []


def run(match_id: str) -> None:
    _, what, value = match_id.split(":", 2)
    if what == "ram" and value in ("sekarang", "lanjutkan"):
        launch(str(BIN / "chino-ram-guard.py"), value)
    elif what == "ruang":
        launch("kitty", "--hold", str(BIN / "chino-ruang"))
    elif what == "folder":
        launch("dolphin", "--", value)
    elif what == "bersih" and value in ruang.CACHES:
        launch(str(BIN / "chino-ruang"), "bersih", value)
    elif what == "versi":
        launch(str(BIN / "chino-versi"), *([value] if value else []))
    elif what == "update" and value in UPDATE:
        launch("kitty", "--hold", str(BIN / "chino-update"), *([value] if value else []))
