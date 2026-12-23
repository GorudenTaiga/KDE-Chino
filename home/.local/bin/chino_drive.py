"""Membaca satu folder Google Drive milik pengguna: masuk, daftar, gambar kecil, dan unduhan.

Izinnya hanya baca. Tidak ada indeks: setiap fungsi hanya berjalan saat diminta.
Client ID, folder, dan token ada di ~/.config/chino (0600) dan tidak pernah masuk pesan galat.
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import re
import secrets
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlsplit

AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
API = "https://www.googleapis.com/drive/v3/files"
SCOPE = "https://www.googleapis.com/auth/drive.readonly"
THUMB_HOSTS = (".googleusercontent.com", ".google.com")
CONFIG = Path.home() / ".config/chino"
FOLDER = Path.home() / "Pictures/Koleksi-Chino"
LIMIT = 40 * 2**20
KINDS = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}
MESSAGES = {
    "belum-diatur": "Client ID Google dan folder belum diatur.",
    "belum-masuk": "Belum masuk ke Google.",
    "masuk-lagi": "Izin Google sudah habis atau dicabut. Silakan masuk lagi.",
    "dilarang": "Akun Google ini tidak boleh membuka folder koleksi.",
    "api-mati": "Google Drive API belum diaktifkan di proyek Google Cloud Anda.",
    "tunggu": "Google meminta jeda karena terlalu banyak permintaan. Coba lagi sebentar lagi.",
    "tidak-ada": "Tidak ditemukan. Mungkin sudah dihapus, atau akun yang masuk bukan pemilik folder.",
    "putus": "Tidak bisa menghubungi Google. Periksa koneksi internet.",
    "terlalu-besar": "Berkasnya di atas 40 MB.",
    "rusak": "Berkasnya bukan gambar yang bisa dibaca.",
    "galat": "Google memberi jawaban yang tidak dikenal.",
}


class DriveError(Exception):
    def __init__(self, kind: str, text: str = ""):
        super().__init__(text or MESSAGES[kind])
        self.kind = kind


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):  # token tidak boleh ikut ke alamat lain
        return None


_opener = urllib.request.build_opener(_NoRedirect)
_lock = threading.Lock()
_links: dict[str, str] = {}  # id -> alamat gambar kecil, hanya di memori


def open_browser(url: str) -> None:
    subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# --- pengaturan ---------------------------------------------------------------

def save(name: str, data: dict) -> None:
    CONFIG.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=CONFIG, prefix=f".{name}.")  # mkstemp: 0600
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    os.replace(tmp, CONFIG / name)


def _read(name: str, missing: str) -> dict:
    try:
        return json.loads((CONFIG / name).read_text())
    except (OSError, ValueError):
        raise DriveError(missing) from None


def setup(file: str, folder: str) -> None:
    """Simpan client ID dari berkas JSON Google dan folder dari tautannya."""
    try:
        data = json.loads(Path(file).expanduser().read_text())["installed"]
        client = {k: str(data[k]) for k in ("client_id", "client_secret")}
    except (OSError, ValueError, KeyError, TypeError):
        raise DriveError("belum-diatur", "Berkas itu bukan client ID jenis \"Desktop app\" dari Google Cloud.") from None
    found = re.fullmatch(r"(?:https://drive\.google\.com/drive/(?:u/\d+/)?folders/)?([\w-]{10,})(?:[?#].*)?", folder.strip())
    if not found:
        raise DriveError("belum-diatur", "Tautan foldernya tidak dikenal. Salin dari Google Drive, menu Bagikan.")
    save("drive.json", {**client, "folder": found[1]})


# --- jaringan -----------------------------------------------------------------

def _post(url: str, data: dict) -> dict:
    try:
        with _opener.open(urllib.request.Request(url, urlencode(data).encode()), timeout=20) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            reason = json.loads(e.read()).get("error")
        except (ValueError, AttributeError, OSError):
            reason = ""
        if reason == "invalid_client":
            raise DriveError("belum-diatur", "Client ID ditolak Google. Buat lagi berkas JSON-nya, lalu isi ulang di sini.") from None
        raise DriveError("masuk-lagi" if e.code in (400, 401) else "galat") from None
    except (OSError, http.client.HTTPException):
        raise DriveError("putus") from None
    except ValueError:
        raise DriveError("galat") from None


def _access(rejected: str = "") -> str:
    """Token yang masih berlaku; diperbarui sekali walau banyak permintaan bersamaan."""
    with _lock:
        token = _read("drive-token", "belum-masuk")
        if token["expires"] - 60 > time.time() and token["access_token"] != rejected:
            return token["access_token"]
        client = _read("drive.json", "belum-diatur")
        new = _post(TOKEN, {"client_id": client["client_id"], "client_secret": client["client_secret"],
                            "refresh_token": token["refresh_token"], "grant_type": "refresh_token"})
        save("drive-token", {"refresh_token": new.get("refresh_token", token["refresh_token"]),
                             "access_token": new["access_token"], "expires": time.time() + new["expires_in"]})
        return new["access_token"]


def _problem(e: urllib.error.HTTPError) -> DriveError:
    try:
        reason = json.loads(e.read())["error"]["errors"][0]["reason"]
    except (ValueError, KeyError, IndexError, TypeError, OSError):
        reason = ""
    if e.code == 429 or "imitExceeded" in reason:
        return DriveError("tunggu")
    if reason in ("accessNotConfigured", "SERVICE_DISABLED"):
        return DriveError("api-mati")
    return DriveError({401: "masuk-lagi", 403: "dilarang", 404: "tidak-ada"}.get(e.code, "galat"))


def _get(url: str):
    """Buka alamat Google dengan token. Pemanggil menutup jawabannya."""
    token = _access()
    for last in (False, True):
        try:
            return _opener.open(urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"}), timeout=20)
        except urllib.error.HTTPError as e:
            if e.code != 401 or last:
                raise _problem(e) from None
            token = _access(rejected=token)
        except (OSError, http.client.HTTPException):
            raise DriveError("putus") from None


def _body(url: str) -> bytes:
    try:
        with _get(url) as r:
            data = r.read(LIMIT + 1)
    except (OSError, http.client.HTTPException):
        raise DriveError("putus") from None
    if len(data) > LIMIT:
        raise DriveError("terlalu-besar")
    return data


def _json(url: str) -> dict:
    try:
        return json.loads(_body(url))
    except ValueError:
        raise DriveError("galat") from None


# --- masuk dan keluar ----------------------------------------------------------

def login(timeout: float = 300, stop: threading.Event | None = None) -> None:
    """Buka halaman izin Google di browser, lalu tunggu jawabannya di 127.0.0.1."""
    client = _read("drive.json", "belum-diatur")
    state, verifier, door = secrets.token_urlsafe(24), secrets.token_urlsafe(48), secrets.token_urlsafe(24)
    answer: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        timeout = 5

        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path == f"/{door}":
                self.send_response(302)
                self.send_header("Location", google)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            q = {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}
            ours = secrets.compare_digest(q.get("state", "").encode(), state.encode())
            if ours:
                answer.update(q)
            text = "Selesai. Kembali ke Koleksi Chino; halaman ini boleh ditutup." if ours else "Permintaan tidak dikenal."
            page = f"<!doctype html><meta charset=utf-8><title>Koleksi Chino</title><p>{text}".encode()
            self.send_response(200 if ours else 400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        back = f"http://127.0.0.1:{server.server_address[1]}"
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        google = (AUTH + "?" + urlencode({
            "client_id": client["client_id"], "redirect_uri": back, "response_type": "code", "scope": SCOPE, "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent"}))
        open_browser(f"{back}/{door}")  # argumen perintah terlihat oleh program lain, jadi client ID tidak ikut
        deadline = time.monotonic() + timeout
        while not answer and (left := deadline - time.monotonic()) > 0 and not (stop and stop.is_set()):
            server.timeout = min(left, 0.5)
            server.handle_request()
    if stop and stop.is_set():
        raise DriveError("belum-masuk", "Masuk dibatalkan.")
    if not answer.get("code"):
        raise DriveError("belum-masuk", "Izin tidak diberikan." if answer else "Waktu masuk habis. Coba lagi.")
    new = _post(TOKEN, {"client_id": client["client_id"], "client_secret": client["client_secret"], "code": answer["code"],
                        "code_verifier": verifier, "grant_type": "authorization_code", "redirect_uri": back})
    if "refresh_token" not in new or SCOPE not in new.get("scope", SCOPE).split():
        raise DriveError("belum-masuk", "Izin baca Drive tidak diberikan. Coba lagi dan centang izinnya.")
    save("drive-token", {"refresh_token": new["refresh_token"], "access_token": new["access_token"],
                         "expires": time.time() + new["expires_in"]})


def logout() -> None:
    """Cabut izin di Google dan hapus token di laptop."""
    try:
        token = _read("drive-token", "belum-masuk")
    except DriveError:
        return
    (CONFIG / "drive-token").unlink(missing_ok=True)
    _links.clear()
    try:
        _post(REVOKE, {"token": token["refresh_token"]})
    except DriveError as e:
        if e.kind != "masuk-lagi":  # selain "sudah dicabut"
            raise DriveError(e.kind, "Token di laptop sudah dihapus, tetapi izinnya belum dicabut di Google. "
                                     "Cabut di myaccount.google.com/permissions.") from None


# --- isi folder ----------------------------------------------------------------

def _quote(text: str) -> str:
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def list_page(token: str | None, query: str) -> dict:
    """Satu halaman (60 gambar), terbaru dulu. Drive mencocokkan kata utuh pada nama berkas."""
    folder = _read("drive.json", "belum-diatur")["folder"]
    rules = [f"{_quote(folder)} in parents", "trashed = false", "mimeType contains 'image/'"]
    rules += [f"name contains {_quote(word)}" for word in query.split()[:8]]
    ask = {"q": " and ".join(rules), "pageSize": 60, "orderBy": "createdTime desc",
           "fields": "nextPageToken,files(id,name,size,thumbnailLink,imageMediaMetadata(width,height))"}
    if token:
        ask["pageToken"] = token
    page = _json(API + "?" + urlencode(ask))
    items = []
    for f in page.get("files", []):
        _links[f["id"]] = f.get("thumbnailLink", "")
        size = f.get("imageMediaMetadata", {})
        items.append({"id": f["id"], "nama": f["name"], "lebar": size.get("width", 0), "tinggi": size.get("height", 0),
                      "ukuran": int(f.get("size", 0))})
    return {"items": items, "next": page.get("nextPageToken")}


def _file(ident: str, fields: str) -> dict:
    if not re.fullmatch(r"[\w-]+", ident):
        raise DriveError("tidak-ada")
    return _json(f"{API}/{ident}?fields={quote(fields)}")


def thumb(ident: str, size: int = 400) -> tuple[str, bytes]:
    """Gambar kecil dari Google; hanya di memori."""
    link = _links.get(ident)
    for fresh in (False, True):
        if fresh or not link:
            link = _links[ident] = _file(ident, "thumbnailLink").get("thumbnailLink", "")
        host = urlsplit(link).hostname or ""
        if not host.endswith(THUMB_HOSTS):
            raise DriveError("galat")
        try:
            data = _body(re.sub(r"=s\d+$", f"=s{size}", link))
        except DriveError as e:
            if fresh or e.kind not in ("dilarang", "tidak-ada"):
                raise
            continue  # alamatnya sudah kedaluwarsa
        return _kind(data) or "image/jpeg", data
    raise DriveError("galat")


def _kind(data: bytes) -> str:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/gif" if data[:4] == b"GIF8" else ""


def _name(name: str, ident: str, ending: str, extra: str = "") -> str:
    stem = re.sub(r"\.(png|jpe?g|webp|gif)$", "", name, flags=re.I)
    stem = re.sub(r"[^\w ()\[\],+-]+", "_", stem).strip(" _")
    stem = stem.encode()[:150].decode(errors="ignore") or f"gambar-{ident[:12]}"
    return stem + extra + ending


def _md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest()


def download(ident: str) -> Path:
    """Unduh satu gambar ke ~/Pictures/Koleksi-Chino, atau pakai yang sudah ada."""
    folder = _read("drive.json", "belum-diatur")["folder"]
    info = _file(ident, "name,size,mimeType,md5Checksum,parents")
    if folder not in info.get("parents", []):
        raise DriveError("tidak-ada")
    if info.get("mimeType") not in KINDS:
        raise DriveError("rusak")
    if int(info.get("size", 0)) > LIMIT:
        raise DriveError("terlalu-besar")
    ending = KINDS[info["mimeType"]]
    target = FOLDER / _name(info["name"], ident, ending)
    if target.exists():
        if _md5(target) == info.get("md5Checksum"):
            return target
        target = FOLDER / _name(info["name"], ident, ending, f"-{ident[-8:]}")
        if target.exists() and _md5(target) == info.get("md5Checksum"):
            return target
    data = _body(f"{API}/{ident}?alt=media")
    if hashlib.md5(data, usedforsecurity=False).hexdigest() != info.get("md5Checksum"):
        raise DriveError("putus", "Unduhannya tidak lengkap. Coba lagi.")
    kind = _kind(data)
    if not kind:
        raise DriveError("rusak")
    FOLDER.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=FOLDER, prefix=".unduh-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.chmod(tmp, 0o644)
        check = subprocess.run(["magick", f"{kind.split('/')[1]}:{tmp}[0]", "null:"], capture_output=True, timeout=60)
        if check.returncode or b"@ error/" in check.stderr:  # peringatan saja berarti gambarnya tetap terbaca
            raise DriveError("rusak")
        os.replace(tmp, target)
    except subprocess.TimeoutExpired:
        raise DriveError("rusak") from None
    finally:
        Path(tmp).unlink(missing_ok=True)
    return target


# --- katalog (ilustrator dan sumber) --------------------------------------------

def catalog() -> dict:
    """Baca dokumen katalog di folder itu. {kunci: {ilustrator, sumber}}; hanya di memori."""
    folder = _read("drive.json", "belum-diatur")["folder"]
    ask = {"q": f"{_quote(folder)} in parents and trashed = false and mimeType = 'application/vnd.google-apps.document'",
           "pageSize": 1, "orderBy": "modifiedTime desc", "fields": "files(id)"}
    files = _json(API + "?" + urlencode(ask)).get("files", [])
    if not files:
        return {}
    text = _body(f"{API}/{files[0]['id']}/export?mimeType=text/markdown").decode(errors="replace")
    text = re.sub(r"\\([^\w\s])", r"\1", text)
    found: dict[str, dict] = {}
    for entry in re.split(r"(?m)^[^\w\n]*(?:\d+\. *)?[^\w\n]*(?=Karya \d+)", text)[1:]:
        artist = re.search(r"(?:Ilustrator|Artis)(?: / \w+)?\W*:[ *]*([^|\n]+)", entry)
        links = [u for u in re.findall(r"https://[^\s)>\]]+", entry) if urlsplit(u).hostname != "drive.google.com"]
        info = {"ilustrator": artist[1].strip(" *_") if artist else "", "sumber": min(links, key=_rank) if links else ""}
        keys = re.findall(r"drive\.google\.com/file/d/([\w-]+)", entry) + re.findall(r"[\w.-]+\.(?:png|jpe?g|webp|gif)\b", entry)
        keys += [f"danbooru {n}" for n in re.findall(r"danbooru\.donmai\.us/posts/(\d+)", entry)]
        for key in keys:
            found.setdefault(key, info)
    return found


def _rank(url: str) -> int:
    """Halaman ilustratornya sendiri dulu, lalu situs kumpulan."""
    host = urlsplit(url).hostname or ""
    return next((n for n, part in enumerate(("pixiv.net", "x.com", "twitter.com", "deviantart.com", "danbooru.donmai.us", "www.zerochan.net"))
                 if host.endswith(part)), 9)


def describe(found: dict, ident: str, name: str) -> dict:
    number = re.search(r"danbooru_(\d+)(?:_(.+))?\.\w+$", name)
    info = found.get(ident) or found.get(name) or (found.get(f"danbooru {number[1]}") if number else None)
    if info:
        return dict(info)
    if number:
        return {"ilustrator": (number[2] or "").replace("_", " "), "sumber": f"https://danbooru.donmai.us/posts/{number[1]}"}
    return {"ilustrator": "", "sumber": ""}
