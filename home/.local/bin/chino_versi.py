"""Mesin waktu file: setiap file di Projects dan Documents disimpan versinya saat berubah.

Semuanya di laptop ini, di folder yang hanya bisa dibuka penggunanya. Isi yang sama hanya disimpan sekali dan dikompresi.
"""
from __future__ import annotations

import ctypes
import difflib
import errno
import hashlib
import json
import mimetypes
import os
import re
import secrets
import select
import sqlite3
import stat
import struct
import subprocess
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HOME = Path.home()
STORE = HOME / ".local/share/chino-versi"  # bukan di share/chino: folder itu ditimpa `chino apply`
ROOTS = [HOME / "Projects", HOME / "Documents"]
SKIPPED = {"node_modules", ".git", "vendor", "dist", "build", "target", ".next", ".nuxt", ".cache", "__pycache__", ".venv", "venv", "coverage", ".gradle", ".turbo"}
TEMPORARY = re.compile(r"~$|^\.#|^4913$|\.(sw[a-z]|part|crdownload|kate-swp|tmp|lock)$|\.tmp[.\w-]*$|^\.goutputstream-")
LARGEST = 20 * 2 ** 20
LIMIT = 2 * 2 ** 30  # seluruh simpanan
SETTLE, BETWEEN = 1.5, 60  # detik menunggu tulisan selesai; jarak antarversi file yang terus ditulis
HOUR, DAY = 3600, 86400


def fingerprint(data: bytes) -> str:
    return hashlib.blake2b(data, digest_size=20).hexdigest()


def wanted(path: Path) -> bool:
    for root in ROOTS:
        if path.is_relative_to(root):
            parts = path.relative_to(root).parts
            return bool(parts) and not SKIPPED.intersection(parts) and not TEMPORARY.search(parts[-1])
    return False


class Store:
    def __init__(self) -> None:
        STORE.mkdir(parents=True, exist_ok=True)
        STORE.chmod(0o700)
        self.db = sqlite3.connect(STORE / "daftar.db", timeout=10, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;
            CREATE TABLE IF NOT EXISTS versi (id INTEGER PRIMARY KEY, path TEXT NOT NULL, waktu REAL NOT NULL, sidik TEXT, ukuran INTEGER, mode INTEGER);
            CREATE INDEX IF NOT EXISTS per_path ON versi (path, waktu);
            CREATE INDEX IF NOT EXISTS per_sidik ON versi (sidik);
            CREATE TABLE IF NOT EXISTS kini (path TEXT PRIMARY KEY, sidik TEXT, tanda TEXT);""")  # sidik kosong di versi: dihapus
        self.lock = threading.RLock()

    def close(self) -> None:
        self.db.close()

    def _object(self, print_: str) -> Path:
        return STORE / "isi" / print_[:2] / print_[2:]

    def _latest(self, path: Path | str):
        return self.db.execute("SELECT * FROM versi WHERE path=? ORDER BY waktu DESC, id DESC LIMIT 1", (str(path),)).fetchone()

    def add(self, path: Path, at: float | None = None) -> bool:
        """Simpan isi file sekarang, kalau memang berbeda dari yang terakhir."""
        if not wanted(path):
            return False
        try:
            with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
                about = os.fstat(f.fileno())
                if not stat.S_ISREG(about.st_mode) or about.st_size > LARGEST:
                    return False
                mark = f"{about.st_mtime_ns}:{about.st_size}:{about.st_ino}"
                known = self.db.execute("SELECT * FROM kini WHERE path=?", (str(path),)).fetchone()
                if known and known["tanda"] == mark:
                    return False
                data = f.read(LARGEST + 1)
        except OSError:
            return False
        if len(data) > LARGEST:
            return False
        print_ = fingerprint(data)
        with self.lock:
            last = self._latest(path)
            fresh = not last or last["sidik"] != print_
            if fresh:
                target = self._object(print_)
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    part = target.with_name(f".{target.name}.{os.getpid()}")
                    part.write_bytes(zlib.compress(data, 3))
                    part.replace(target)
                self.db.execute("INSERT INTO versi (path, waktu, sidik, ukuran, mode) VALUES (?,?,?,?,?)", (str(path), at or time.time(), print_, len(data), stat.S_IMODE(about.st_mode)))
            self.db.execute("INSERT OR REPLACE INTO kini VALUES (?,?,?)", (str(path), print_, mark))
        return fresh

    def _under(self, table: str, path: Path) -> list[str]:
        """path itu sendiri dan semua isinya."""
        head = str(path) + "/"
        return [r["path"] for r in self.db.execute(f"SELECT DISTINCT path FROM {table} WHERE path=? OR substr(path,1,?)=?", (str(path), len(head), head))]

    def gone(self, path: Path) -> None:
        with self.lock:
            for name in self._under("kini", path):
                self.db.execute("INSERT INTO versi (path, waktu) VALUES (?,?)", (name, time.time()))
                self.db.execute("DELETE FROM kini WHERE path=?", (name,))

    def moved(self, old: Path, new: Path) -> None:
        """Riwayat ikut nama barunya, kecuali nama itu sudah punya riwayat sendiri."""
        with self.lock:
            for name in self._under("kini", old):
                target = str(new) + name[len(str(old)):]
                if self._latest(target) or not wanted(Path(target)):
                    self.gone(Path(name))
                    continue
                self.db.execute("UPDATE versi SET path=? WHERE path=?", (target, name))
                self.db.execute("UPDATE kini SET path=? WHERE path=?", (target, name))

    def check(self) -> None:
        """File yang hilang selama penjaganya mati."""
        for row in self.db.execute("SELECT path FROM kini").fetchall():
            if not os.path.lexists(row["path"]):
                self.gone(Path(row["path"]))

    # Membaca

    def versions(self, path: Path) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM versi WHERE path=? AND sidik IS NOT NULL ORDER BY waktu DESC, id DESC", (str(path),))]

    def one(self, number: int) -> dict:
        row = self.db.execute("SELECT * FROM versi WHERE id=? AND sidik IS NOT NULL", (number,)).fetchone()
        if not row:
            raise LookupError("Versi itu sudah tidak ada.")
        return dict(row)

    def read(self, number: int) -> bytes:
        return zlib.decompress(self._object(self.one(number)["sidik"]).read_bytes())

    def recent(self, folder: Path, limit: int = 300) -> list[dict]:
        """File di folder itu yang berubah atau terhapus, terbaru dulu."""
        head = str(folder).rstrip("/") + "/"
        rows = self.db.execute("""SELECT path, max(waktu) AS waktu, count(sidik) AS jumlah FROM versi WHERE substr(path,1,?)=? GROUP BY path
                                  HAVING jumlah > 0 ORDER BY waktu DESC LIMIT ?""", (len(head), head, limit)).fetchall()
        return [{"path": r["path"], "nama": r["path"][len(head):], "waktu": r["waktu"], "jumlah": r["jumlah"], "hapus": self._latest(r["path"])["sidik"] is None} for r in rows]

    def compare(self, number: int) -> dict:
        """Apa yang berubah pada file sekarang kalau versi ini dikembalikan."""
        about = self.one(number)
        kind = mimetypes.guess_type(about["path"])[0] or ""
        if kind.startswith("image/"):
            return {"gambar": True, "baris": [], "catatan": ""}
        data = self.read(number)
        try:
            now = Path(about["path"]).read_bytes()[:LARGEST]
        except OSError:
            now = None
        if b"\0" in data[:8000] or len(data) > 400_000 or len(now or b"") > 400_000:
            return {"gambar": False, "baris": [], "catatan": "Isi file ini tidak bisa ditampilkan sebagai teks."}
        lines = data.decode(errors="replace").splitlines()
        if now is None:
            return {"gambar": False, "catatan": "File ini sudah dihapus. Isinya saat itu:", "baris": [{"jenis": " ", "teks": t} for t in lines[:2000]]}
        if now == data:
            return {"gambar": False, "catatan": "Sama dengan isi sekarang.", "baris": [{"jenis": " ", "teks": t} for t in lines[:2000]]}
        out = []
        for line in list(difflib.unified_diff(now.decode(errors="replace").splitlines(), lines, lineterm="", n=3))[3:2003]:
            out.append({"jenis": "@", "teks": ""} if line.startswith("@@") else {"jenis": line[:1], "teks": line[1:]})
        return {"gambar": False, "catatan": "Hijau kembali, merah hilang, kalau versi ini dikembalikan.", "baris": out}

    # Mengembalikan

    def restore(self, number: int) -> Path:
        about, data = self.one(number), self.read(number)
        path = Path(about["path"])
        self.add(path)  # isi sekarang tidak boleh hilang
        path.parent.mkdir(parents=True, exist_ok=True)
        mode = stat.S_IMODE(path.stat().st_mode) if path.is_file() else about["mode"]
        part = path.with_name(f".{path.name}.{secrets.token_hex(3)}.tmp")
        with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(data)
            os.fchmod(f.fileno(), mode)
        part.replace(path)
        self.add(path)
        return path

    def copy_out(self, number: int) -> Path:
        """Salinan di sebelah aslinya: laporan (27-12 14.32).txt"""
        about = self.one(number)
        path = Path(about["path"])
        when = time.strftime("%d-%m %H.%M", time.localtime(about["waktu"]))
        target, n = path.with_name(f"{path.stem} ({when}){path.suffix}"), 2
        while target.exists():
            target, n = path.with_name(f"{path.stem} ({when}, {n}){path.suffix}"), n + 1
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, about["mode"]), "wb") as f:
            f.write(self.read(number))
        return target

    # Merapikan

    def prune(self, now: float | None = None) -> None:
        """Semua versi sehari, satu per jam selama seminggu, satu per hari selama sebulan. Isi sekarang selalu ada."""
        now = now or time.time()
        with self.lock:
            drop, seen, path = [], set(), None
            for row in self.db.execute("SELECT id, path, waktu, sidik FROM versi ORDER BY path, waktu DESC, id DESC").fetchall():
                if row["path"] != path:
                    path, seen, first = row["path"], set(), True
                    if row["sidik"] and Path(path).exists():
                        continue  # isi sekarang
                    if row["sidik"] and self.db.execute("SELECT 1 FROM kini WHERE path=?", (path,)).fetchone():
                        continue
                age = now - row["waktu"]
                slot = row["id"] if age < DAY else ("jam", int(row["waktu"] // HOUR)) if age < 7 * DAY else ("hari", int(row["waktu"] // DAY))
                if age > 30 * DAY or slot in seen:
                    drop.append(row["id"])
                seen.add(slot)
            self.db.executemany("DELETE FROM versi WHERE id=?", [(i,) for i in drop])
            self._sweep()
            while self._size() > LIMIT:
                old = self.db.execute("""SELECT id FROM versi WHERE sidik IS NOT NULL AND id NOT IN (SELECT v.id FROM versi v JOIN kini k ON k.path=v.path AND k.sidik=v.sidik)
                                         ORDER BY waktu LIMIT max(1, (SELECT count(*)/20 FROM versi))""").fetchall()
                if not old:
                    break
                self.db.executemany("DELETE FROM versi WHERE id=?", [(r["id"],) for r in old])
                self._sweep()

    def _sweep(self) -> None:
        used = {r["sidik"] for r in self.db.execute("SELECT DISTINCT sidik FROM versi WHERE sidik IS NOT NULL")}
        for f in (STORE / "isi").glob("*/*"):
            if f.parent.name + f.name not in used and time.time() - f.stat().st_mtime > (60 if f.name.startswith(".") else 0):
                f.unlink(missing_ok=True)

    def _size(self) -> int:
        return sum(f.stat().st_size for f in (STORE / "isi").glob("*/*"))


class Watcher:
    """inotify untuk semua folder di ROOTS."""
    CLOSE_WRITE, FROM, TO, CREATE, DELETE, OVERFLOW, IS_DIR, IGNORED = 0x8, 0x40, 0x80, 0x100, 0x200, 0x4000, 0x40000000, 0x8000
    MASK = CLOSE_WRITE | FROM | TO | CREATE | DELETE | 0x01000000 | 0x02000000  # hanya folder, tanpa mengikuti tautan

    def __init__(self, store: Store) -> None:
        self.store, self.folders, self.due, self.stored = store, {}, {}, {}
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.fd = self.libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        if self.fd < 0:
            raise OSError(ctypes.get_errno(), "inotify")

    def scan(self, folder: Path) -> None:
        """Pantau folder beserta isinya, dan simpan yang belum tersimpan."""
        for where, inside, files in os.walk(folder):
            inside[:] = [d for d in inside if d not in SKIPPED]
            number = self.libc.inotify_add_watch(self.fd, os.fsencode(where), self.MASK)
            if number >= 0:
                self.folders[number] = Path(where)
            elif ctypes.get_errno() == errno.ENOSPC:
                raise OSError(errno.ENOSPC, "Terlalu banyak folder untuk dipantau (fs.inotify.max_user_watches)")
            for name in files:
                self.store.add(Path(where) / name)

    def soon(self, path: Path) -> None:
        now = time.monotonic()
        self.due[path] = max(now + SETTLE, self.stored.get(path, -BETWEEN) + BETWEEN)

    def events(self, data: bytes) -> None:
        at, leaving = 0, {}
        while at < len(data):
            number, mask, cookie, length = struct.unpack_from("iIII", data, at)
            name = os.fsdecode(data[at + 16:at + 16 + length].rstrip(b"\0"))
            at += 16 + length
            if mask & self.OVERFLOW:
                self.restart()
                return
            folder = self.folders.get(number)
            if mask & self.IGNORED:
                self.folders.pop(number, None)
            if folder is None or not name or name in SKIPPED:
                continue
            path, is_folder = folder / name, bool(mask & self.IS_DIR)
            if mask & self.FROM:
                leaving[cookie] = path
            elif mask & self.TO:
                old = leaving.pop(cookie, None)
                if old:
                    self.move(old, path, is_folder)
                if is_folder:
                    self.scan(path)
                else:
                    self.soon(path)
            elif mask & self.CREATE and is_folder:
                self.scan(path)
            elif mask & self.CLOSE_WRITE:
                self.soon(path)
            elif mask & self.DELETE:
                self.forget(path)
        for path in leaving.values():
            self.forget(path)

    def move(self, old: Path, new: Path, is_folder: bool) -> None:
        self.flush(old)
        self.store.moved(old, new)
        if is_folder:
            for number, folder in list(self.folders.items()):
                if folder.is_relative_to(old):
                    self.folders[number] = new / folder.relative_to(old)

    def flush(self, path: Path) -> None:
        for waiting in [p for p in self.due if p.is_relative_to(path)]:
            del self.due[waiting]

    def forget(self, path: Path) -> None:
        self.flush(path)
        if not os.path.lexists(path):
            self.store.gone(path)

    def restart(self) -> None:
        self.store.check()
        for root in ROOTS:
            self.scan(root)

    def run(self, stop: threading.Event, ready: threading.Event | None = None) -> None:
        for root in ROOTS:
            root.mkdir(exist_ok=True)
        self.restart()
        if ready:
            ready.set()
        pruned = float("-inf")
        while not stop.is_set():
            now = time.monotonic()
            if now - pruned > 6 * HOUR:
                self.store.prune()
                self.stored, pruned = {}, now
            for path in [p for p, t in self.due.items() if t <= now]:
                del self.due[path]
                self.store.add(path)
                self.stored[path] = now
            wait = min([t - now for t in self.due.values()], default=5)
            if select.select([self.fd], [], [], min(max(wait, 0.01), 0.2 if ready else 5))[0]:
                time.sleep(0.02)  # pasangan pindah-nama datang berdua
                try:
                    self.events(os.read(self.fd, 1 << 20))
                except BlockingIOError:
                    pass
        os.close(self.fd)


# Jendela

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, code: int, data, kind: str = "application/json") -> None:
        data = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass  # jendelanya sudah ditutup

    def handle_any(self, body: dict | None) -> None:
        url = urlsplit(self.path)
        secret, _, name = url.path[1:].partition("/")
        if self.headers.get("Origin") is not None or (self.headers.get("Host") or "").rsplit(":", 1)[0] != "127.0.0.1":
            return self.answer(403, {})
        if not secrets.compare_digest(secret.encode(), self.server.secret.encode()):
            return self.answer(404, {})
        ask = {k: v[0] for k, v in parse_qs(url.query).items()}
        store = self.server.store
        try:
            if body is not None and name == "aksi":
                return self.answer(200, self.act(store, str(body.get("aksi")), int(body.get("id", 0))))
            if name == "gambar":
                number = int(ask["id"])
                return self.answer(200, store.read(number), mimetypes.guess_type(store.one(number)["path"])[0] or "application/octet-stream")
            if name == "banding":
                return self.answer(200, store.compare(int(ask["id"])))
            if name == "daftar":
                return self.answer(200, self.listing(store, Path(ask.get("path") or self.server.start_path)))
        except (LookupError, OSError, ValueError, zlib.error) as problem:
            return self.answer(200, {"galat": str(problem) or "Gagal."})
        self.answer(404, {})

    def listing(self, store: Store, path: Path) -> dict:
        path = Path(os.path.normpath(path))
        watched = any(path.is_relative_to(r) for r in ROOTS)
        facts = {"path": str(path), "nama": path.name, "dipantau": watched, "akar": [str(r) for r in ROOTS]}
        found = store.versions(path)
        if not found and (path.is_dir() or not path.exists()):
            return {**facts, "folder": True, "berkas": store.recent(path)}
        now = store.db.execute("SELECT sidik FROM kini WHERE path=?", (str(path),)).fetchone()
        return {**facts, "folder": False, "hapus": not path.exists(),
                "versi": [{"id": v["id"], "waktu": v["waktu"], "ukuran": v["ukuran"], "sekarang": i == 0 and bool(now) and v["sidik"] == now["sidik"]} for i, v in enumerate(found)]}

    def act(self, store: Store, what: str, number: int) -> dict:
        if what == "pulihkan":
            return {"ok": True, "pesan": f"{store.restore(number).name} dikembalikan. Isi sebelumnya tetap ada di daftar."}
        if what == "salin":
            return {"ok": True, "pesan": f"Disimpan sebagai {store.copy_out(number).name}"}
        raise ValueError("Tindakan itu tidak ada.")

    def do_GET(self):
        self.handle_any(None)

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 65536)))
        except ValueError:
            body = {}
        self.handle_any(body if isinstance(body, dict) else {})


def serve(path: Path) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.secret, server.store, server.start_path = secrets.token_urlsafe(24), Store(), str(path)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def window(path: Path) -> int:
    """Alamat server (berisi kunci acak) lewat file 0600, bukan argumen perintah."""
    server = serve(path)
    note = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "chino/versi.json"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.unlink(missing_ok=True)
    with open(os.open(note, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump({"alamat": f"http://127.0.0.1:{server.server_address[1]}/{server.secret}"}, f)
    try:
        shown = Path(__file__).resolve().parent.parent / "share/chino/versi/Jendela.qml"
        return subprocess.run(["qml6", str(shown)], env={**os.environ, "QML_XHR_ALLOW_FILE_READ": "1"}, stderr=subprocess.DEVNULL).returncode
    finally:
        server.shutdown()
