"""Bagian belakang galeri koleksi: server lokal untuk Galeri.qml dan tindakannya ke desktop.

Server hanya hidup selama galeri terbuka, hanya di 127.0.0.1, dan alamatnya memuat kunci acak.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import chino_drive as drive

STATE = Path.home() / ".local/state/chino/wallpaper-lama.json"
SPLASH = Path.home() / ".local/share/chino/splash"


def saved() -> list[dict]:
    """Gambar yang sudah diunduh, terbaru dulu."""
    if not drive.FOLDER.is_dir():
        return []
    files = [p for p in drive.FOLDER.iterdir() if p.suffix in drive.KINDS.values() and not p.name.startswith(".") and p.is_file()]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"id": "", "nama": p.name, "judul": title(p.name), "berkas": p.as_uri(), "ukuran": p.stat().st_size} for p in files]


def title(name: str) -> str:
    """Nama ilustrator dari nama berkas, atau nama berkasnya sendiri."""
    return drive.describe({}, "", name)["ilustrator"] or re.sub(r"[._]+", " ", Path(name).stem)


# --- desktop -------------------------------------------------------------------

def _plasma(js: str) -> str:
    r = subprocess.run(["qdbus6", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", js],
                       capture_output=True, text=True, timeout=20)
    if r.returncode or "Error:" in r.stdout:
        raise drive.DriveError("galat", "Desktop Plasma tidak menjawab.")
    return r.stdout


GROUP = "d.currentConfigGroup = ['Wallpaper', 'org.kde.image', 'General'];"


def set_wallpaper(path: Path) -> None:
    """Pasang di semua layar. Wallpaper sebelumnya dicatat supaya bisa dikembalikan."""
    now = json.loads(_plasma(f"""print(JSON.stringify(desktops().map(function(d) {{ {GROUP}
        return {{id: d.id, plugin: d.wallpaperPlugin, Image: d.readConfig('Image', ''),
                 FillMode: d.readConfig('FillMode', '2'), Blur: d.readConfig('Blur', 'false')}} }})))"""))
    old = _old()
    mine = drive.FOLDER.as_uri()
    for d in now:
        if not (d["plugin"] == "org.kde.image" and str(d["Image"]).startswith(mine) and str(d["id"]) in old):
            old[str(d["id"])] = d
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".baru")
    tmp.write_text(json.dumps(old))
    tmp.replace(STATE)
    size = subprocess.run(["magick", "identify", "-ping", "-format", "%w %h ", f"{path}[0]"], capture_output=True, text=True, timeout=30).stdout.split()
    tall = len(size) >= 2 and int(size[1]) > int(size[0])  # gambar tegak ditampilkan utuh, sisinya diburamkan
    want = {"Image": path.as_uri(), "FillMode": 1 if tall else 2, "Blur": tall}
    _plasma(f"var want = {json.dumps(want)}; desktops().forEach(function(d) {{ d.wallpaperPlugin = 'org.kde.image'; {GROUP}"
            " for (var k in want) d.writeConfig(k, want[k]) })")


def _old() -> dict:
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def restore_wallpaper() -> None:
    _plasma(f"var old = {json.dumps(_old())}; desktops().forEach(function(d) {{ var o = old[d.id]; if (!o) return; {GROUP}"
            " ['Image', 'FillMode', 'Blur'].forEach(function(k) { d.writeConfig(k, o[k]) }); d.wallpaperPlugin = o.plugin })")
    STATE.unlink(missing_ok=True)


def cards() -> list[dict]:
    """Kartu foto di desktop."""
    return json.loads(_plasma("""var out = []; desktops().forEach(function(d) { d.widgets('local.chino.photocard').forEach(function(w) {
        w.currentConfigGroup = ['General'];
        out.push({kartu: d.id + '/' + w.id, layar: d.screen, nama: String(w.readConfig('caption', '')) || 'Kartu foto'}) }) });
        print(JSON.stringify(out))"""))


def set_photo(path: Path, card: str) -> None:
    """Taruh di urutan pertama kartu itu; gambar lainnya tetap ada."""
    _plasma(f"""var file = {json.dumps(path.as_uri())}, card = {json.dumps(card)};
        desktops().forEach(function(d) {{ d.widgets('local.chino.photocard').forEach(function(w) {{
            if (d.id + '/' + w.id !== card) return;
            w.currentConfigGroup = ['General'];
            var rest = String(w.readConfig('imagePaths', '')).split(';').filter(function(p) {{ return p && p !== file }});
            w.writeConfig('imagePaths', [file].concat(rest).join(';')) }}) }})""")


# --- potongan untuk splash ------------------------------------------------------

def _magick(*args, data: bytes | None = None) -> bytes:
    try:
        return subprocess.run(["magick", "-limit", "memory", "512MiB", *map(str, args)], input=data, capture_output=True, check=True, timeout=60).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise drive.DriveError("rusak") from None


def cut(source: Path, fuzz: int = 8) -> tuple[bytes, bool]:
    """Buang latar polos dan sisakan tokohnya. Kembalikan (WebP 800x1040, apakah latarnya polos)."""
    with tempfile.TemporaryDirectory(dir=os.environ.get("XDG_RUNTIME_DIR")) as tmp:
        small = Path(tmp) / "kecil.png"
        size = _magick(f"{source}[0]", "-auto-orient", "-resize", "900x1200>", "-bordercolor", "%[pixel:p{3,3}]", "-border", 1, "-alpha", "set",
                       "-fuzz", f"{fuzz}%", "-fill", "none", "-draw", "alpha 0,0 floodfill", "-shave", "1x1",
                       "-format", "%w %h", "-write", small, "info:").split()
        w, h = map(int, size)
        alpha = _magick(small, "-alpha", "extract", "-depth", 8, "gray:-")
        body = _largest(alpha, w, h)
        share = len(body) / (w * h)
        mask = bytearray(w * h)
        for p in body:
            mask[p] = 255
        made = _magick(small, "-alpha", "off", "(", "-size", f"{w}x{h}", "-depth", 8, "gray:-", "-morphology", "Erode", "Disk:1", "-blur", "0x0.7", ")",
                       "-compose", "CopyOpacity", "-composite", "-compose", "Over", "-trim", "+repage", "-resize", "800x1040",
                       "-background", "none", "-gravity", "south", "-extent", "800x1040", "-quality", 86, "webp:-", data=bytes(mask))
    return made, .05 < share < .85


def _largest(alpha: bytes, w: int, h: int) -> list[int]:
    """Kelompok titik terbesar yang tidak tembus pandang: tokohnya."""
    seen, best = bytearray(w * h), []
    for start in range(0, w * h, 7):
        if alpha[start] < 128 or seen[start]:
            continue
        seen[start] = 1
        group = [start]
        for p in group:
            x = p % w
            for n in ((p - 1) if x else -1, (p + 1) if x < w - 1 else -1, p - w, p + w):
                if 0 <= n < w * h and not seen[n] and alpha[n] >= 128:
                    seen[n] = 1
                    group.append(n)
        if len(group) > len(best):
            best = group
    return best


# --- server ----------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    timeout = 330  # masuk ke Google menunggu pengguna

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
            pass  # galerinya sudah ditutup atau gambarnya sudah lewat

    def handle_any(self, body: dict | None) -> None:
        url = urlsplit(self.path)
        _, secret, *rest = url.path.split("/")
        if self.headers.get("Origin") is not None or (self.headers.get("Host") or "").rsplit(":", 1)[0] != "127.0.0.1":
            return self.answer(403, {})
        if not secrets.compare_digest(secret.encode(), self.server.secret.encode()):
            return self.answer(404, {})
        ask = {k: v[0] for k, v in parse_qs(url.query).items()}
        name = rest[0] if rest else ""
        picture = name in ("kecil", "potongan")
        try:
            if body is not None:
                result = self.act(body) if rest == ["aksi"] else None
            elif name == "kecil" and len(rest) == 2:
                kind, data = drive.thumb(unquote(rest[1]), 1000 if "besar" in ask else 400)
                return self.answer(200, data, kind)
            elif rest == ["potongan"]:
                return self.answer(200, self.server.piece[1], "image/webp") if self.server.piece else self.answer(404, {})
            else:
                result = {"tersimpan": self.saved, "daftar": self.page, "rincian": self.details, "kartu": lambda ask: {"items": cards()}}[name](ask)
        except drive.DriveError as e:
            return self.answer(502, {}) if picture else self.answer(200, {"galat": e.kind, "pesan": str(e)})
        except KeyError:
            return self.answer(404, {})
        except Exception as e:  # satu permintaan gagal tidak boleh menutup galeri
            return self.answer(502, {}) if picture else self.answer(200, {"galat": "galat", "pesan": f"Gagal ({type(e).__name__})."})
        self.answer(404 if result is None else 200, {} if result is None else result)

    def do_GET(self):
        self.handle_any(None)

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 65536)))
        except ValueError:
            body = None
        self.handle_any(body if isinstance(body, dict) else {})

    def saved(self, ask: dict) -> dict:
        return {"items": saved(), "diatur": (drive.CONFIG / "drive.json").exists(), "masuk": (drive.CONFIG / "drive-token").exists(), "lama": STATE.exists()}

    def page(self, ask: dict) -> dict:
        page = drive.list_page(ask.get("lanjut"), ask.get("kata", ""))
        for item in page["items"]:
            item["judul"] = title(item["nama"])
        return page

    def details(self, ask: dict) -> dict:
        if "lokal" in ask:  # gambar tersimpan tidak memanggil Google
            return drive.describe(self.server.catalog or {}, "", ask.get("nama", ""))
        with self.server.lock:
            if self.server.catalog is None:
                self.server.catalog = drive.catalog()
        return drive.describe(self.server.catalog, ask.get("id", ""), ask.get("nama", ""))

    def file(self, body: dict) -> Path:
        if body.get("id"):
            return drive.download(str(body["id"]))
        name = str(body.get("nama", ""))
        path = drive.FOLDER / name
        if not name or Path(name).name != name or not path.is_file():
            raise drive.DriveError("tidak-ada", "Gambarnya sudah tidak ada di folder Koleksi-Chino.")
        return path

    def act(self, body: dict) -> dict:
        action = body.get("aksi")
        if action == "atur":
            drive.setup(unquote(str(body.get("berkas", "")).strip().removeprefix("file://")), str(body.get("folder", "")))
        elif action == "masuk":
            self.server.stop.set()  # masuk yang sebelumnya, jika masih menunggu
            self.server.stop = threading.Event()
            drive.login(stop=self.server.stop)
        elif action == "batal":
            self.server.stop.set()
        elif action == "keluar":
            self.server.catalog = None
            drive.logout()
        elif action == "unduh":
            return {"nama": self.file(body).name}
        elif action == "wallpaper":
            set_wallpaper(self.file(body))
        elif action == "kembalikan":
            restore_wallpaper()
        elif action == "foto":
            set_photo(self.file(body), str(body.get("kartu", "")))
        elif action == "potong":
            source = self.file(body)
            piece, plain = cut(source, max(1, min(40, int(body.get("tajam", 8)))))
            self.server.piece = (source.stem, piece)
            return {"polos": plain}
        elif action == "splash" and self.server.piece:
            name, data = self.server.piece
            SPLASH.mkdir(parents=True, exist_ok=True)
            tmp = SPLASH / f".{name}.baru"
            tmp.write_bytes(data)
            tmp.replace(SPLASH / f"{name}.webp")
        elif action == "sumber":
            url = str(body.get("alamat", ""))
            if urlsplit(url).scheme == "https" and urlsplit(url).netloc:
                drive.open_browser(url)
        else:
            raise drive.DriveError("galat", "Tindakan tidak dikenal.")
        return {}


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.secret = secrets.token_urlsafe(32)
        self.catalog = self.piece = None
        self.lock = threading.Lock()
        self.stop = threading.Event()


def serve() -> Server:
    server = Server()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
