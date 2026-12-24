"""Galeri koleksi: server lokalnya, tindakan ke desktop (sesi terpisah), dan tampilannya."""
import contextlib
import http.client
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests import plasma_session
from tests.fake_google import png
from tests.test_bridge import BIN, HOME, load
from tests.test_drive import DriveCase
from tools import ukur_widget

ROOT = Path(__file__).resolve().parent.parent
QML = ROOT / "home/.local/share/chino/koleksi/Galeri.qml"
RUNNER = Path("/usr/lib/qt6/bin/qmltestrunner")


def figure(path, background="#dfe8ff"):
    """Gambar dengan tokoh gelap di atas latar polos."""
    subprocess.run(["magick", "-size", "300x400", f"xc:{background}", "-fill", "#334466", "-draw", "roundrectangle 90,60 210,399 40,40", str(path)], check=True)
    return path


class GalleryCase(DriveCase):
    def setUp(self):
        super().setUp()
        self.galeri = load("chino_galeri", "chino_galeri.py")
        self.galeri.drive = self.drive
        self.state = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.state)
        self.galeri.STATE = self.state / "wallpaper-lama.json"
        self.galeri.SPLASH = self.state / "splash"
        self.server = self.galeri.serve()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port, self.secret = self.server.server_address[1], self.server.secret

    def ask(self, path, body=None, headers=None, secret=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        data = None if body is None else json.dumps(body)
        c.request("GET" if data is None else "POST", f"/{secret or self.secret}/{path}", data, headers or {})
        r = c.getresponse()
        raw = r.read()
        c.close()
        return r.status, (json.loads(raw) if r.getheader("Content-Type") == "application/json" else raw)


class ServerTest(GalleryCase):
    def test_only_the_gallery_may_ask(self):
        self.configure()
        self.assertEqual(self.ask("tersimpan", secret="x" * 32)[0], 404)
        self.assertEqual(self.ask("tersimpan", headers={"Origin": "https://jahat.contoh"})[0], 403)
        self.assertEqual(self.ask("tersimpan", headers={"Host": "jahat.contoh"})[0], 403)
        self.assertEqual(self.google.requests, [])
        self.assertGreaterEqual(len(self.secret), 32)

    def test_opening_needs_no_network(self):
        self.assertEqual(self.ask("tersimpan")[1], {"items": [], "diatur": False, "masuk": False, "lama": False})
        self.configure()
        self.gallery.mkdir(parents=True, exist_ok=True)
        (self.gallery / "a_danbooru_77_kuena.png").write_bytes(png())
        (self.gallery / "catatan.txt").write_text("x")
        got = self.ask("tersimpan")[1]
        self.assertEqual([(i["nama"], i["judul"]) for i in got["items"]], [("a_danbooru_77_kuena.png", "kuena")])
        self.assertTrue(got["diatur"] and got["masuk"])
        self.assertEqual((self.google.requests, self.google.log), ([], []))

    def test_list_thumbnail_and_details(self):
        self.configure()
        page = self.ask("daftar?kata=nakkar")[1]
        self.assertEqual((len(page["items"]), page["items"][0]["judul"]), (13, "nakkar"))
        self.assertEqual(self.ask("kecil/id1")[1], self.google.files[0]["data"])
        self.ask("kecil/id1?besar=1")
        self.assertEqual(self.google.requests[-1][0], "/kecil/id1=s1000")
        info = self.ask("rincian?id=id1&nama=chino_danbooru_7001_nakkar.png")[1]
        self.assertEqual(info["sumber"], "https://www.pixiv.net/artworks/555")
        count = len(self.google.requests)
        self.ask("rincian?id=id2&nama=x.png")
        self.assertEqual(len(self.google.requests), count)  # katalog dibaca sekali

    def test_problems_are_answers_not_crashes(self):
        self.assertEqual(self.ask("daftar")[1]["galat"], "belum-diatur")
        self.configure()
        self.google.status = (404, "notFound")
        got = self.ask("daftar")[1]
        self.assertEqual(got["galat"], "tidak-ada")
        self.assertIn("pemilik folder", got["pesan"])
        self.assertEqual(self.ask("kecil/id1")[0], 502)
        self.assertEqual(self.ask("aksi", {"aksi": "aneh"})[1]["galat"], "galat")
        self.assertEqual(self.ask("tidak/ada")[0], 404)

    def test_download_and_names_stay_inside(self):
        self.configure()
        got = self.ask("aksi", {"aksi": "unduh", "id": "id1"})[1]
        self.assertEqual(got["nama"], "chino_danbooru_7001_nakkar.png")
        for name in ("../../.bashrc", "/etc/passwd", "", ".", "tidak-ada.png"):
            self.assertEqual(self.ask("aksi", {"aksi": "potong", "nama": name})[1]["galat"], "tidak-ada")

    def test_source_opens_only_web_pages(self):
        for url in ("https://www.pixiv.net/artworks/5", "file:///etc/passwd", "javascript:alert(1)", "--help", "https:evil"):
            self.ask("aksi", {"aksi": "sumber", "alamat": url})
        self.assertEqual(self.opened, ["https://www.pixiv.net/artworks/5"])

    def test_setup_from_gallery(self):
        source = HOME / "client_secret_uji.json"
        source.write_text(json.dumps({"installed": {"client_id": "klien", "client_secret": "rahasia"}}))
        self.addCleanup(source.unlink)
        self.assertEqual(self.ask("aksi", {"aksi": "atur", "berkas": f"file://{source}", "folder": "folderUji_123"})[1], {})
        self.assertTrue(self.ask("tersimpan")[1]["diatur"])

    def test_splash_is_shown_before_it_is_used(self):
        self.gallery.mkdir(parents=True, exist_ok=True)
        figure(self.gallery / "tokoh.png")
        got = self.ask("aksi", {"aksi": "potong", "nama": "tokoh.png", "tajam": 8})[1]
        self.assertTrue(got["polos"])
        self.assertFalse(self.galeri.SPLASH.exists())
        shown = self.ask("potongan")[1]
        self.assertEqual(self.ask("aksi", {"aksi": "splash"})[1], {})
        (made,) = self.galeri.SPLASH.iterdir()
        self.assertEqual((made.name, made.read_bytes()), ("tokoh.webp", shown))
        size, alpha = subprocess.run(["magick", str(made), "-format", "%wx%h %[fx:p{5,5}.a]%[fx:p{400,900}.a]", "info:"], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual((size, alpha), ("800x1040", "01"))

    def test_busy_background_is_told(self):
        self.gallery.mkdir(parents=True, exist_ok=True)
        subprocess.run(["magick", "-size", "300x400", "plasma:red-blue", "-seed", "5", str(self.gallery / "ramai.png")], check=True)
        self.assertFalse(self.ask("aksi", {"aksi": "potong", "nama": "ramai.png", "tajam": 4})[1]["polos"])


@unittest.skipUnless(RUNNER.exists(), "butuh qmltestrunner")
class LookTest(GalleryCase):
    """Galeri.qml sungguhan, bicara dengan server sungguhan dan Google tiruan."""

    def qml(self, body, setup="", size="width: 1240; height: 780"):
        path = self.state / "tst_galeri.qml"
        path.write_text(f'''import QtQuick
import QtTest
import "file://{QML.parent}"
Item {{ {size}
    Galeri {{ id: g; anchors.fill: parent; alamat: "http://127.0.0.1:{self.port}/{self.secret}"; {setup} }}
    TestCase {{ name: "Galeri"; when: windowShown
        function cari(nama, dari) {{ return findChild(dari || g, nama) }}
        function ada(nama) {{ tryVerify(() => {{ const x = findChild(g, nama); return x && x.visible }}, 5000, nama) }}
        function tekan(nama) {{ ada(nama); wait(50); mouseClick(findChild(g, nama)) }}
        {body}
    }}
}}''')
        r = subprocess.run([RUNNER, "-input", path], capture_output=True, text=True, timeout=50,
                           env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"})
        self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-1500:])
        odd = [l for l in r.stdout.splitlines() if l.startswith("QWARN") and not (self.google.refresh == "dicabut" and "Error transferring" in l)]
        self.assertEqual(odd, [])

    def test_first_use_then_login(self):
        self.gallery.mkdir(parents=True, exist_ok=True)
        (self.gallery / "a_danbooru_77_kuena.png").write_bytes(png())
        source = HOME / "client_secret_uji.json"
        source.write_text(json.dumps({"installed": {"client_id": "klien", "client_secret": "rahasia"}}))
        self.addCleanup(source.unlink)
        self.qml(f"""function test_a() {{
            tryCompare(cari("kisi"), "count", 1)
            tekan("tabDrive"); ada("isianBerkas")
            mouseClick(cari("isianBerkas")); cari("isianBerkas").text = "{source}"
            cari("isianFolder").text = "https://drive.google.com/drive/folders/folderUji_123"
            tekan("tombolSimpanAtur"); ada("tombolMasuk")
            compare(g.pesan, "")
        }}""")
        self.assertEqual((self.google.requests, self.google.log), ([], []))

    def test_browse_search_and_details(self):
        self.configure()
        self.qml("""function test_a() {
            tekan("tabDrive"); ada("tombolMuat"); wait(200)
            compare(cari("kisi").count, 0)
            tekan("tombolMuat"); tryCompare(cari("kisi"), "count", 60)
            cari("kisi").positionViewAtEnd(); tryCompare(cari("kisi"), "count", 120)
            cari("kisi").positionViewAtEnd(); tryCompare(cari("kisi"), "count", 130)
            const k = cari("kolomCari"); mouseClick(k); k.text = "nakkar"; keyClick(Qt.Key_Return)
            tryCompare(cari("kisi"), "count", 13)
            compare(cari("rinci").visible, false)
            keyClick(Qt.Key_Right); keyClick(Qt.Key_Return)
            ada("rinci"); compare(g.pilih.id, "id11"); tryCompare(g, "ilustrator", "neki (wakiko)")
            ada("tombolSumber")
            keyClick(Qt.Key_Escape); tryCompare(cari("rinci"), "visible", false)
            k.text = "kosongsekali"; k.forceActiveFocus(); keyClick(Qt.Key_Return); ada("tombolSemua")
            verify(cari("kabar").text.indexOf("kata utuh") > 0)
            tekan("tombolSemua"); tryCompare(cari("kisi"), "count", 60)
        }""")

    def test_problems_have_a_way_out(self):
        self.configure()
        self.google.status = (404, "notFound")
        self.qml("""function test_a() {
            tekan("tabDrive"); tekan("tombolMuat"); ada("tombolUlang")
            verify(cari("kabar").text.indexOf("pemilik folder") > 0)
            ada("tombolKeluar")
        }""")
        self.google.status = None
        self.google.access.clear()
        self.google.refresh = "dicabut"
        self.qml("""function test_b() { tekan("tabDrive"); tekan("tombolMuat"); ada("tombolMasuk"); verify(cari("kabar").text.indexOf("dicabut") > 0) }""")

    def test_login_can_be_cancelled_and_setup_corrected(self):
        self.configure(token=False)
        self.qml("""function test_a() {
            tekan("tabDrive"); tekan("tombolMasuk"); tekan("tombolBatalMasuk"); ada("tombolMasuk")
            verify(cari("kabar").text.indexOf("dibatalkan") > 0)
            tekan("tombolUbahAtur"); ada("isianBerkas")
        }""")

    def test_access_revoked_while_a_picture_is_open(self):
        self.configure()
        self.google.status = None
        orig = self.google.listing

        def listing(q):  # izin dicabut tepat setelah daftar pertama
            self.google.access.clear()
            self.google.refresh = "dicabut"
            return orig(q)
        self.google.listing = listing
        self.qml("""function test_a() {
            tekan("tabDrive"); tekan("tombolMuat"); tryCompare(cari("kisi"), "count", 60)
            cari("kisi").forceActiveFocus(); keyClick(Qt.Key_Return)
            ada("tombolMasuk"); compare(cari("kisi").visible, false); compare(cari("rinci").visible, false)
        }""")

    def test_large_window_fills_itself(self):
        self.configure()
        self.qml("""function test_a() { tekan("tabDrive"); tekan("tombolMuat"); tryCompare(cari("kisi"), "count", 130) }""", size="width: 3400; height: 1800")

    def test_scrolling_at_the_bottom_while_more_arrives(self):
        self.configure()
        self.qml("""function test_a() {
            tekan("tabDrive"); tekan("tombolMuat"); tryCompare(cari("kisi"), "count", 60)
            const k = cari("kisi")
            for (let i = 0; i < 300 && k.count < 130; i++) { k.contentY = Math.max(0, k.originY + k.contentHeight - k.height); wait(10) }
            tryCompare(k, "count", 130)
        }""")

    def test_scrolling_goes_on_with_a_picture_open(self):
        self.configure()
        self.google.files += [{**f, "id": f"{f['id']}-{n}"} for n in (1, 2) for f in self.google.files]
        total = len(self.google.files)
        self.qml(f"""function test_a() {{
            tekan("tabDrive"); tekan("tombolMuat"); tryCompare(cari("kisi"), "count", 60)
            const k = cari("kisi")
            function gulir(sampai) {{ for (let i = 0; i < 400 && k.count < sampai; i++) {{ mouseWheel(k, 200, 300, 0, -480); wait(15) }} }}
            gulir(180); g.buka(5); ada("rinci"); gulir({total})
            compare(k.count, {total})
        }}""")

    def test_opens_with_search(self):
        self.configure()
        self.qml("""function test_a() { tryCompare(cari("kisi"), "count", 13); compare(g.halaman, "drive"); compare(cari("kolomCari").text, "nakkar") }""",
                 setup='kataAwal: "nakkar"')

    def test_download_then_splash(self):
        self.configure()
        self.google.files[0]["data"] = figure(self.state / "t.png").read_bytes()
        self.qml("""function test_a() {
            tekan("tabDrive"); tekan("tombolMuat"); tryCompare(cari("kisi"), "count", 60)
            keyClick(Qt.Key_Home); cari("kisi").forceActiveFocus(); keyClick(Qt.Key_Return)
            tekan("tombolUnduh"); tryVerify(() => g.kabarAksi.indexOf("Tersimpan") === 0)
            tekan("tombolSplash"); ada("potongan"); tryCompare(cari("potongan"), "status", Image.Ready)
            tekan("tombolPakaiSplash"); tryVerify(() => g.kabarAksi.indexOf("Ditambahkan") === 0)
            tekan("tabTersimpan"); tryCompare(cari("kisi"), "count", 1)
        }""")
        self.assertEqual([p.name for p in self.galeri.SPLASH.iterdir()], ["chino_danbooru_7001_nakkar.webp"])


class LaunchTest(GalleryCase):
    def test_open_tells_the_window_where_to_ask_and_cleans_up(self):
        self.configure()
        tool = load("chino_koleksi", "chino-koleksi")
        run, seen = self.state / "run", {}
        run.mkdir()

        def window(args, env, **_):
            f = run / "chino/koleksi.json"
            seen.update(json.loads(f.read_text()), mode=f.stat().st_mode & 0o777, args=args, allowed=env["QML_XHR_ALLOW_FILE_READ"])
            return mock.Mock(stderr=[f"qml: gagal {seen['alamat']}/kecil/idRahasia: 502\n"], wait=lambda: 0)
        tool.subprocess = mock.Mock(Popen=window)
        with mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(run)}), contextlib.redirect_stderr(io.StringIO()) as log:
            self.assertEqual(tool.main(["buka", "nakkar", "yottacc"]), 0)
        self.assertIn("qml: gagal", log.getvalue())
        self.assertNotIn("idRahasia", log.getvalue())  # catatan sistem tidak memuat alamat rahasia atau nomor berkas
        self.assertEqual((seen["kata"], seen["mode"], seen["allowed"]), ("nakkar yottacc", 0o600, "1"))
        self.assertRegex(seen["alamat"], r"^http://127\.0\.0\.1:\d+/[\w-]{32,}$")
        self.assertNotIn(seen["alamat"].split("/")[-1], " ".join(map(str, seen["args"])))
        self.assertFalse((run / "chino/koleksi.json").exists())
        self.assertEqual(self.google.requests, [])

    def test_krunner(self):
        krunner, calls = load("chino_krunner", "chino-krunner-service.py"), []
        krunner.subprocess = mock.Mock(Popen=lambda args, **k: calls.append(args))
        runner = next(c for c in vars(krunner).values() if isinstance(c, type) and hasattr(c, "Run"))
        for typed, want in (("koleksi", "koleksi:"), ("koleksi nakkar", "koleksi:nakkar"), ("Koleksi Haru Konomi", "koleksi:Haru Konomi")):
            self.assertEqual([r[0] for r in runner.Match(None, typed) if r[0].startswith("koleksi:")], [want])
            runner.Run(None, want, "")
        self.assertEqual([c[c.index("buka"):] for c in calls], [["buka"], ["buka", "nakkar"], ["buka", "Haru Konomi"]])
        self.assertTrue(all(c[0] == "systemd-run" for c in calls))  # tetap terbuka saat layanan KRunner dimulai ulang


@unittest.skipUnless(plasma_session.available(), "butuh Plasma")
class DesktopTest(unittest.TestCase):
    def test_wallpaper_and_photo_in_real_plasma(self):
        with ukur_widget.session(ukur_widget.arrangement(lambda n: "photocard" in n)) as s:
            folder = s.home / "Pictures/Koleksi-Chino"
            folder.mkdir()
            figure(folder / "tegak 'kutip'.png")
            subprocess.run(["magick", str(folder / "tegak 'kutip'.png"), "-rotate", "90", str(folder / "lebar.png")], check=True)

            def do(code):
                r = subprocess.run([sys.executable, "-B", "-c", f"import sys, json; sys.path.insert(0, {str(BIN)!r}); import chino_galeri as g\n{code}"],
                                   env=s.env, capture_output=True, text=True, timeout=30)
                self.assertEqual(r.returncode, 0, r.stderr)
                return r.stdout

            def wall():
                return s.script("""var d = desktops()[0]; d.currentConfigGroup = ['Wallpaper', 'org.kde.image', 'General'];
                    print([d.wallpaperPlugin, decodeURIComponent(d.readConfig('Image', '')), d.readConfig('FillMode', ''), d.readConfig('Blur', '')].join('|'))""").strip()
            before = wall()
            do("g.set_wallpaper(g.drive.FOLDER / 'lebar.png')")
            self.assertEqual(wall(), f"org.kde.image|file://{folder}/lebar.png|2|false")
            do("""g.set_wallpaper(g.drive.FOLDER / "tegak 'kutip'.png")""")
            self.assertEqual(wall(), f"org.kde.image|file://{folder}/tegak 'kutip'.png|1|true")
            do("g.restore_wallpaper()")
            self.assertEqual(wall().split("|")[0], before.split("|")[0])
            self.assertFalse((s.home / ".local/state/chino/wallpaper-lama.json").exists())

            cards = json.loads(do("print(json.dumps(g.cards()))"))
            self.assertGreaterEqual(len(cards), 3)
            self.assertTrue(all(c["nama"] for c in cards))
            do(f"g.set_photo(g.drive.FOLDER / 'lebar.png', {cards[1]['kartu']!r})")
            do(f"g.set_photo(g.drive.FOLDER / 'lebar.png', {cards[1]['kartu']!r})")
            paths = [json.loads(p) for p in s.script("""desktops()[0].widgets('local.chino.photocard').forEach(function(w) {
                w.currentConfigGroup = ['General']; print(JSON.stringify(w.readConfig('imagePaths', '')) + '\\n') })""").split("\n") if p]
            mine = [p for p in paths if "Koleksi-Chino" in p]
            self.assertEqual(len(mine), 1)
            self.assertTrue(mine[0].startswith(f"file://{folder}/lebar.png;file://"))
            self.assertEqual(mine[0].count("Koleksi-Chino"), 1)


if __name__ == "__main__":
    unittest.main()
