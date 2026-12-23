"""Google tiruan di localhost: masuk (OAuth), daftar, gambar kecil, unduhan, dan katalog."""
import base64
import hashlib
import json
import struct
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

FOLDER = "folderUji_123"


def png(width=60, height=80, color=(120, 160, 240)):
    def part(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + bytes(color) * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b""))


CATALOG = r"""\==================
KOLEKSI GAMBAR

1\. Karya 1: Kafuu Chino Illustration

   - Ilustrator: Haruiroha (春色葉)

   - Tautan Sumber Pixiv: https://www.pixiv.net/en/artworks/124135594

2\. Karya 2: chino\_danbooru\_7001\_nakkar.png

   - Artis: nakkar

   - Google Drive: [chino\_danbooru\_7001\_nakkar.png](https://drive.google.com/file/d/id1/view?usp=drivesdk)

   - Danbooru: [Post 7001](https://danbooru.donmai.us/posts/7001)

   - Sumber Asli: [Pixiv 555](https://www.pixiv.net/artworks/555)

3\. Karya 3 — Danbooru ID 7002

   - Ilustrator: yottacc

   - Halaman Danbooru: https://danbooru.donmai.us/posts/7002

4\. Karya 4: berbahaya

   - Artis: x

   - Google Drive: [a](https://drive.google.com/file/d/id3/view)

   - Sumber: javascript:alert(1)

- Karya 5 — Post ID 7011 (Artis: neki (wakiko) | 1000x1646 JPG, 1.09 MB)

  - Google Drive: [chino\_danbooru\_7011\_neki.jpg](https://drive.google.com/file/d/id11/view?usp=drivesdk)

  - Sumber Asli (X/Twitter): [X Status](https://x.com/a/status/1)

- Karya 6 — Post ID 7012 (Artis: yaruwashi | 2480x3507 PNG, 3.16 MB)

  - Google Drive: [chino\_danbooru\_7012\_yaruwashi.png](https://drive.google.com/file/d/id12/view?usp=drivesdk)

**7\. Karya 7 — Danbooru ID 7013**

   - **Artis / Kreator:** yashiro ryo

   - **File Google Drive:** [z.png](https://drive.google.com/file/d/id13/view)

   - **Sumber Asli:** [Pixiv #7](https://www.pixiv.net/artworks/7)

8\. Karya 8: Zerochan

   - Tautan Langsung Gambar: https://static.zerochan.net/Kafuu.Chino.full.19.jpg

   - Tautan Halaman Sumber: https://www.zerochan.net/19
"""


class FakeGoogle:
    def __init__(self, count=130):
        self.log, self.requests = [], []
        self.access, self.refresh, self.codes = {"akses-1"}, "segar-1", {}
        self.status = None  # (kode, alasan) untuk semua permintaan Drive
        self.bad_client = False
        self.cut = False  # putus di tengah unduhan
        self.catalog = CATALOG
        self.files = []
        for n in range(count):
            data = png(color=(n % 255, 120, 200))
            self.files.append({"id": f"id{n + 1}", "name": f"chino_danbooru_{7001 + n}_{'nakkar' if n % 10 == 0 else 'yottacc'}.png",
                               "mimeType": "image/png", "data": data, "parents": [FOLDER]})
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send(self, code, data, kind="application/json", length=None):
                data = data if isinstance(data, bytes) else json.dumps(data).encode()
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(length or len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                body = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).items()}
                fake.log.append((self.path, body))
                if self.path == "/revoke":
                    return self.send(200, {})
                if fake.bad_client:
                    return self.send(401, {"error": "invalid_client"})
                if body.get("grant_type") == "refresh_token":
                    if body["refresh_token"] != fake.refresh:
                        return self.send(400, {"error": "invalid_grant"})
                    fake.access.add("akses-baru")
                    return self.send(200, {"access_token": "akses-baru", "expires_in": 3600})
                challenge = fake.codes.pop(body.get("code"), None)
                proof = base64.urlsafe_b64encode(hashlib.sha256(body.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
                if challenge != proof:
                    return self.send(400, {"error": "invalid_grant"})
                self.send(200, {"access_token": "akses-1", "refresh_token": fake.refresh, "expires_in": 3600,
                                "scope": "https://www.googleapis.com/auth/drive.readonly"})

            def do_GET(self):
                url = urlsplit(self.path)
                q = {k: v[0] for k, v in parse_qs(url.query).items()}
                fake.requests.append((url.path, q))
                if self.headers.get("Authorization", "").removeprefix("Bearer ") not in fake.access:
                    return self.send(401, {"error": {"code": 401}})
                if fake.status:
                    code, reason = fake.status
                    return self.send(code, {"error": {"code": code, "errors": [{"reason": reason}]}})
                if url.path.startswith("/kecil/"):
                    return self.send(200, fake.get(url.path.split("/")[2].split("=")[0])["data"], "image/png")
                if url.path == "/pindah":
                    self.send_response(302)
                    self.send_header("Location", fake.url + "/bocor")
                    self.end_headers()
                    return
                if url.path == "/drive/v3/files":
                    return self.send(200, fake.listing(q))
                _, _, _, _, ident, *more = url.path.split("/")
                if more == ["export"]:
                    return self.send(200, fake.catalog.encode(), "text/markdown")
                f = fake.get(ident)
                if not f:
                    return self.send(404, {"error": {"code": 404, "errors": [{"reason": "notFound"}]}})
                if q.get("alt") == "media":
                    data = f["data"]
                    return self.send(200, data[:len(data) // 2] if fake.cut else data, "image/png", len(data))
                self.send(200, fake.describe(f))
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def get(self, ident):
        return next((f for f in self.files if f["id"] == ident), None)

    def describe(self, f):
        return {"id": f["id"], "name": f["name"], "mimeType": f["mimeType"], "size": str(f.get("size", len(f["data"]))),
                "md5Checksum": hashlib.md5(f["data"]).hexdigest(), "parents": f["parents"],
                "thumbnailLink": f"{self.url}/kecil/{f['id']}=s220", "imageMediaMetadata": {"width": 60, "height": 80}}

    def listing(self, q):
        if "google-apps.document" in q["q"]:
            return {"files": [{"id": "katalog", "name": "Koleksi_Gambar", "mimeType": "application/vnd.google-apps.document"}]}
        words = [w.split("'")[1] for w in q["q"].split("name contains ")[1:]]
        found = [f for f in self.files if all(w in f["name"] for w in words)]
        start, size = int(q.get("pageToken", 0)), int(q["pageSize"])
        out = {"files": [self.describe(f) for f in found[start:start + size]]}
        if start + size < len(found):
            out["nextPageToken"] = str(start + size)
        return out
