"""Masuk Google dan Drive lewat server tiruan; tidak pernah ke internet."""
import contextlib
import http.client
import io
import json
import os
import stat
import threading
import time
import types
import unittest
import urllib.request
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from tests.fake_google import FOLDER, FakeGoogle, png
from tests.test_bridge import HOME, load


class DriveCase(unittest.TestCase):
    count = 130

    def setUp(self):
        self.google = FakeGoogle(self.count)
        self.addCleanup(self.google.close)
        self.drive = load("chino_drive", "chino_drive.py")
        d, url = self.drive, self.google.url
        self.dir = HOME / ".config/chino"
        for name in ("drive.json", "drive-token"):
            (self.dir / name).unlink(missing_ok=True)
        self.addCleanup(lambda: [(self.dir / n).unlink(missing_ok=True) for n in ("drive.json", "drive-token")])
        d.AUTH, d.TOKEN, d.REVOKE, d.API = url + "/auth", url + "/token", url + "/revoke", url + "/drive/v3/files"
        d.THUMB_HOSTS = ("127.0.0.1",)
        self.opened = []
        d.open_browser = self.opened.append
        self.gallery = HOME / "Pictures/Koleksi-Chino"
        self.addCleanup(lambda: [p.unlink() for p in self.gallery.glob("*")] if self.gallery.exists() else None)

    def configure(self, token=True):
        self.drive.save("drive.json", {"client_id": "klien", "client_secret": "rahasia", "folder": FOLDER})
        if token:
            self.drive.save("drive-token", {"refresh_token": "segar-1", "access_token": "akses-1", "expires": time.time() + 3000})

    def fails(self, kind, call, *args):
        with self.assertRaises(self.drive.DriveError) as e:
            call(*args)
        self.assertEqual(e.exception.kind, kind)
        for secret in (FOLDER, "rahasia", "segar-1", "akses-1", "klien"):
            self.assertNotIn(secret, str(e.exception))
        return str(e.exception)


class LoginTest(DriveCase):
    def start(self):
        self.configure(token=False)
        errors = []

        def run():
            try:
                self.drive.login(timeout=8)
            except self.drive.DriveError as e:
                errors.append(e)
        t = threading.Thread(target=run)
        t.start()
        deadline = time.time() + 5
        while not self.opened:
            self.assertLess(time.time(), deadline)
            time.sleep(0.02)
        first = urlsplit(self.opened[0])
        c = http.client.HTTPConnection(first.netloc, timeout=5)
        c.request("GET", first.path)
        self.google_page = c.getresponse().getheader("Location")
        c.close()
        asked = {k: v[0] for k, v in parse_qs(urlsplit(self.google_page).query).items()}
        return t, errors, asked

    def visit(self, url):
        with contextlib.suppress(urllib.error.HTTPError):
            return urllib.request.urlopen(url, timeout=5).read().decode()

    def test_login_with_pkce(self):
        t, errors, asked = self.start()
        self.assertEqual(asked["scope"], "https://www.googleapis.com/auth/drive.readonly")
        self.assertEqual((asked["code_challenge_method"], asked["access_type"], asked["response_type"]), ("S256", "offline", "code"))
        self.assertRegex(asked["redirect_uri"], r"^http://127\.0\.0\.1:\d+$")
        self.assertNotIn("rahasia", self.google_page)
        # Alamat ini terlihat di daftar proses: hanya halaman lokal, tanpa client ID.
        self.assertRegex(self.opened[0], r"^http://127\.0\.0\.1:\d+/[\w-]+$")
        self.assertNotIn(asked["state"], self.opened[0])
        self.google.codes["kode-1"] = asked["code_challenge"]
        self.assertIn("Koleksi", self.visit(f"{asked['redirect_uri']}/?state={asked['state']}&code=kode-1"))
        t.join(5)
        self.assertEqual(errors, [])
        token = self.dir / "drive-token"
        self.assertEqual(stat.S_IMODE(token.stat().st_mode), 0o600)
        self.assertEqual(json.loads(token.read_text())["refresh_token"], "segar-1")

    def test_wrong_state_is_ignored_and_right_one_still_works(self):
        t, errors, asked = self.start()
        self.google.codes["kode-1"] = asked["code_challenge"]
        self.visit(f"{asked['redirect_uri']}/?state=palsu&code=jahat")
        self.assertEqual(self.google.log, [])
        self.assertTrue(t.is_alive())
        self.visit(f"{asked['redirect_uri']}/?state={asked['state']}&code=kode-1")
        t.join(5)
        self.assertEqual(errors, [])

    def test_refused_by_user(self):
        t, errors, asked = self.start()
        self.visit(f"{asked['redirect_uri']}/?state={asked['state']}&error=access_denied")
        t.join(5)
        self.assertEqual(errors[0].kind, "belum-masuk")
        self.assertFalse((self.dir / "drive-token").exists())

    def test_can_be_cancelled(self):
        self.configure(token=False)
        stop, began = threading.Event(), time.time()
        threading.Timer(0.3, stop.set).start()
        self.assertIn("dibatalkan", self.fails("belum-masuk", lambda: self.drive.login(timeout=20, stop=stop)))
        self.assertLess(time.time() - began, 4)

    def test_rejected_client_points_to_setup(self):
        self.configure()
        self.google.access.clear()
        self.google.bad_client = True
        self.assertIn("Client ID", self.fails("belum-diatur", self.drive.list_page, None, ""))

    def test_timeout_and_missing_setup(self):
        self.fails("belum-diatur", self.drive.login)
        self.configure(token=False)
        self.fails("belum-masuk", lambda: self.drive.login(timeout=0.2))

    def test_setup_reads_google_file_and_folder_link(self):
        source = HOME / "client_secret_uji.json"
        source.write_text(json.dumps({"installed": {"client_id": "klien", "client_secret": "rahasia"}}))
        self.addCleanup(source.unlink)
        self.drive.setup(str(source), f"https://drive.google.com/drive/folders/{FOLDER}?usp=sharing")
        saved = self.dir / "drive.json"
        self.assertEqual(json.loads(saved.read_text()), {"client_id": "klien", "client_secret": "rahasia", "folder": FOLDER})
        self.assertEqual(stat.S_IMODE(saved.stat().st_mode), 0o600)
        self.fails("belum-diatur", self.drive.setup, str(source), "https://contoh.com/x' or '1'='1")
        source.write_text(json.dumps({"web": {"client_id": "klien", "client_secret": "rahasia"}}))
        self.assertIn("Desktop app", self.fails("belum-diatur", self.drive.setup, str(source), FOLDER))

    def test_logout_revokes_and_forgets(self):
        self.configure()
        self.drive.logout()
        self.assertEqual(self.google.log, [("/revoke", {"token": "segar-1"})])
        self.assertFalse((self.dir / "drive-token").exists())
        self.configure()
        self.google.close()
        self.assertIn("myaccount.google.com", self.fails("putus", self.drive.logout))
        self.assertFalse((self.dir / "drive-token").exists())


class ListTest(DriveCase):
    def test_pages_of_sixty_from_one_folder(self):
        self.configure()
        page = self.drive.list_page(None, "")
        self.assertEqual(len(page["items"]), 60)
        self.assertEqual(page["items"][0], {"id": "id1", "nama": "chino_danbooru_7001_nakkar.png", "lebar": 60, "tinggi": 80,
                                            "ukuran": len(self.google.files[0]["data"])})
        page = self.drive.list_page(page["next"], "")
        page = self.drive.list_page(page["next"], "")
        self.assertEqual((len(page["items"]), page["next"]), (10, None))
        for path, q in self.google.requests:
            self.assertIn(f"'{FOLDER}' in parents", q["q"])
            self.assertIn("trashed = false", q["q"])

    def test_search_cannot_leave_the_folder(self):
        self.configure()
        self.assertEqual(len(self.drive.list_page(None, "nakkar danbooru")["items"]), 13)
        self.assertEqual(self.google.requests[-1][1]["q"].count("name contains"), 2)
        self.drive.list_page(None, r"x' or 'a' in \ ")
        q = self.google.requests[-1][1]["q"]
        self.assertIn(r"name contains 'x\''", q)
        self.assertIn(r"'\\'", q)

    def test_token_is_renewed_once_for_many_requests(self):
        self.configure()
        self.drive.save("drive-token", {"refresh_token": "segar-1", "access_token": "tua", "expires": 0})
        self.google.access.clear()
        with contextlib.ExitStack() as _:
            ts = [threading.Thread(target=self.drive.list_page, args=(None, "")) for _ in range(6)]
            [t.start() for t in ts], [t.join(5) for t in ts]
        self.assertEqual(len(self.google.log), 1)
        self.assertEqual(json.loads((self.dir / "drive-token").read_text())["refresh_token"], "segar-1")

    def test_token_rejected_early_is_renewed(self):
        self.configure()
        self.google.access.clear()
        self.assertEqual(len(self.drive.list_page(None, "")["items"]), 60)

    def test_each_problem_has_its_own_message(self):
        self.fails("belum-diatur", self.drive.list_page, None, "")
        self.configure(token=False)
        self.fails("belum-masuk", self.drive.list_page, None, "")
        self.configure()
        said = set()
        for status, kind in (((403, "insufficientFilePermissions"), "dilarang"), ((403, "accessNotConfigured"), "api-mati"),
                             ((403, "userRateLimitExceeded"), "tunggu"), ((404, "notFound"), "tidak-ada"), ((500, "x"), "galat")):
            self.google.status = status
            said.add(self.fails(kind, self.drive.list_page, None, ""))
        self.google.status = None
        self.google.access.clear()
        self.google.refresh = "dicabut"
        said.add(self.fails("masuk-lagi", self.drive.list_page, None, ""))
        self.google.close()
        self.configure()
        said.add(self.fails("putus", self.drive.list_page, None, ""))
        self.assertEqual(len(said), 7)


class FileTest(DriveCase):
    def setUp(self):
        super().setUp()
        self.configure()

    def test_thumbnail_stays_in_memory(self):
        self.drive.list_page(None, "")
        self.assertEqual(self.drive.thumb("id2"), ("image/png", self.google.files[1]["data"]))
        self.assertEqual(self.google.requests[-1][0], "/kecil/id2=s400")
        self.assertFalse(self.gallery.exists() and list(self.gallery.iterdir()))

    def test_token_never_follows_to_another_host(self):
        self.drive.list_page(None, "")
        self.drive._links["id1"] = "https://jahat.contoh/x=s220"
        self.fails("galat", self.drive.thumb, "id1")
        self.drive._links["id1"] = self.google.url + "/pindah"
        self.fails("galat", self.drive.thumb, "id1")
        self.assertNotIn("/bocor", [p for p, _ in self.google.requests])

    def test_download_only_what_is_asked(self):
        path = self.drive.download("id1")
        self.assertEqual(path, self.gallery / "chino_danbooru_7001_nakkar.png")
        self.assertEqual(path.read_bytes(), self.google.files[0]["data"])
        count = len(self.google.requests)
        self.assertEqual(self.drive.download("id1"), path)  # tidak diunduh dua kali
        self.assertNotIn("media", [q.get("alt") for _, q in self.google.requests[count:]])
        self.assertEqual([p.name for p in self.gallery.iterdir()], [path.name])

    def test_same_name_with_other_content_is_kept(self):
        self.google.files[1]["name"] = self.google.files[0]["name"]
        a, b = self.drive.download("id1"), self.drive.download("id2")
        self.assertNotEqual(a, b)
        self.assertEqual(a.read_bytes(), self.google.files[0]["data"])

    def test_bad_names(self):
        for name in ("../../.bashrc", "a/b.png", "<img src=x>\n'\".png", ".tersembunyi", "", "x" * 400 + ".png", "\x00..\x00"):
            self.google.files[2]["name"] = name
            path = self.drive.download("id3")
            self.assertEqual(path.parent, self.gallery)
            self.assertRegex(path.name, r"^[^./\n\x00][^/\n\x00]*\.png$")
            self.assertLessEqual(len(path.name.encode()), 200)
            path.unlink()

    def test_refused_files_leave_nothing(self):
        f = self.google.files[3]
        for change, kind in (({"size": 41 * 2**20}, "terlalu-besar"), ({"parents": ["lain"]}, "tidak-ada"),
                             ({"data": b"<html>bukan gambar</html>"}, "rusak"), ({"data": png()[:60]}, "rusak"),
                             ({"mimeType": "application/pdf"}, "rusak")):
            with mock.patch.dict(f, change):
                self.fails(kind, self.drive.download, "id4")
        self.google.cut = True
        self.fails("putus", self.drive.download, "id4")
        self.assertEqual(list(self.gallery.iterdir()) if self.gallery.exists() else [], [])
        self.fails("tidak-ada", self.drive.download, "id/../x")

    def test_harmless_warning_is_not_a_broken_picture(self):
        self.configure()
        data = png()
        note = b"\0\0\0\x04tEXta\0bc" + b"salah"[:4]  # catatan dengan checksum keliru; gambarnya utuh
        self.google.files[0]["data"] = data[:33] + note + data[33:]
        self.assertTrue(self.drive.download("id1").is_file())

    def test_catalog(self):
        found = self.drive.catalog()
        info = self.drive.describe(found, "id1", "chino_danbooru_7001_nakkar.png")
        self.assertEqual(info, {"ilustrator": "nakkar", "sumber": "https://www.pixiv.net/artworks/555"})
        info = self.drive.describe(found, "idx", "chino_danbooru_7002_yottacc.png")
        self.assertEqual(info, {"ilustrator": "yottacc", "sumber": "https://danbooru.donmai.us/posts/7002"})
        self.assertEqual(self.drive.describe(found, "id3", "z.png")["sumber"], "")
        for ident, name, artist, source in (("id11", "", "neki (wakiko)", "https://x.com/a/status/1"), ("id12", "", "yaruwashi", ""),
                                            ("id13", "", "yashiro ryo", "https://www.pixiv.net/artworks/7"),
                                            ("", "Kafuu.Chino.full.19.jpg", "", "https://www.zerochan.net/19")):
            self.assertEqual(self.drive.describe(found, ident, name), {"ilustrator": artist, "sumber": source})
        # tidak tercatat: nama berkasnya masih memberi petunjuk
        self.assertEqual(self.drive.describe(found, "idy", "chino_danbooru_9009_kuena_x.jpg"),
                         {"ilustrator": "kuena x", "sumber": "https://danbooru.donmai.us/posts/9009"})
        self.assertEqual(self.drive.describe(found, "idy", "foto.jpg"), {"ilustrator": "", "sumber": ""})


class CommandTest(DriveCase):
    def run_main(self, *args, answers=()):
        tool = load("chino_koleksi", "chino-koleksi")
        tool.drive = self.drive
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), mock.patch("builtins.input", side_effect=answers):
            code = tool.main(list(args))
        return code, out.getvalue()

    def test_setup_asks_instead_of_taking_arguments(self):
        source = HOME / "client_secret_uji.json"
        source.write_text(json.dumps({"installed": {"client_id": "klien", "client_secret": "rahasia"}}))
        self.addCleanup(source.unlink)
        code, out = self.run_main("atur", answers=[f"'{source}'", FOLDER])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads((self.dir / "drive.json").read_text())["folder"], FOLDER)
        self.assertNotIn("rahasia", out)
        self.assertEqual(self.run_main("atur", str(source), FOLDER)[0], 2)

    def test_messages_and_exit_codes(self):
        code, out = self.run_main("masuk")
        self.assertEqual(code, 1)
        self.assertIn("chino-koleksi atur", out)
        self.configure()
        self.assertEqual(self.run_main("keluar"), (0, "Izin Google dicabut dan token dihapus.\n"))
        self.assertEqual(self.run_main("aneh")[0], 2)


if __name__ == "__main__":
    unittest.main()
