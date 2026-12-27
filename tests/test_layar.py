"""Kendali kursor dan keyboard: apa yang boleh, apa yang ditanya, dan apa yang tidak pernah boleh."""
import json
import shutil
import subprocess
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from tests import plasma_session
from tests.test_bridge import load
from tests.test_kontrol import CTL, NOTIFY, ROOT, RUN, GateCase, kontrol
from tools import ukur_widget


def thing(**change):
    return {"app": "org.kde.dolphin", "title": "Home — Dolphin", "role": "button", "name": "Split", "password": False, "editable": False, "multi": False, **change}


class JudgeDesktopTest(unittest.TestCase):
    def check(self, verdict, action, *cases, **more):
        for case in cases:
            with self.subTest(case=case):
                self.assertEqual(kontrol.judge_desktop(action, thing(**case), **more)[0], verdict)

    def test_ordinary_use_is_free(self):
        self.check("boleh", "click", {}, {"role": "list item", "name": "Pictures"}, {"role": "menu item", "name": "Properties"}, {"role": "text", "name": "", "editable": True})
        self.check("boleh", "type", {"role": "text", "name": "Cari", "editable": True})
        self.check("boleh", "scroll", {"role": "list", "name": ""})

    def test_ai_cannot_approve_itself(self):
        """Tombol Izinkan ada di notifikasi (plasmashell), dialog izin KDE, Chromium, dan aplikasi AI."""
        for app in ("plasmashell", "org.kde.plasmashell", "org.freedesktop.impl.portal.desktop.kde", "xdg-desktop-portal-kde", "claude-desktop", "Claude",
                    "antigravity", "code", "org.kde.polkit-kde-authentication-agent-1", "ksecretd", "kwalletd6", "org.keepassxc.KeePassXC", "krunner", "kwin_wayland", ""):
            for action in ("click", "type", "key", "scroll", "read"):
                with self.subTest(app=app, action=action):
                    self.assertEqual(kontrol.judge_desktop(action, thing(app=app, name="Izinkan"))[0], "tolak")

    def test_terminal_is_never_typed_in(self):
        for app in ("kitty", "org.kde.konsole", "Alacritty", "foot", "xterm"):
            self.assertEqual(kontrol.judge_desktop("type", thing(app=app, editable=True)), ("tolak", "perintah terminal dijalankan pengguna sendiri"))

    def test_browser_has_its_own_tools(self):
        for app in ("chromium", "org.chromium.Chromium", "google-chrome", "firefox"):
            verdict, why = kontrol.judge_desktop("click", thing(app=app))
            self.assertEqual(verdict, "tolak")
            self.assertIn("browser_", why)

    def test_secrets_and_payments_are_refused(self):
        self.check("tolak", "type", {"role": "password text", "password": True, "editable": True}, {"role": "text", "name": "Kata sandi", "editable": True}, {"role": "text", "name": "Nomor kartu", "editable": True})
        self.check("tolak", "click", {"name": "Bayar sekarang"})

    def test_consequences_are_asked(self):
        self.check("tanya", "click", {"name": "Delete"}, {"name": "Hapus"}, {"role": "menu item", "name": "Move to Trash"}, {"name": "Install"}, {"name": "Send"}, {"name": "OK"},
                   {"name": "Close"}, {"name": ""}, {"role": "check box", "name": "Save session"},
                   {"role": "menu item", "name": "Open Terminal Here"}, {"role": "menu item", "name": ""})
        self.check("tanya", "click", {"app": "systemsettings", "role": "button", "name": "Apply"}, {"app": "systemsettings", "role": "check box", "name": "Bluetooth"})

    def test_opening_a_program_file_is_asked(self):
        self.check("boleh", "click", {"role": "list item", "name": "Pictures"}, way="ganda")
        self.check("tanya", "click", {"role": "list item", "name": "pasang.sh"}, {"role": "list item", "name": "Game.AppImage"}, {"role": "list item", "name": "x.desktop"}, way="ganda")

    def test_keys(self):
        field = {"role": "text", "name": "Cari", "editable": True}
        self.check("boleh", "key", field, {"role": "list item", "name": "Pictures"}, key="Down")
        self.check("boleh", "key", field, key="ctrl+a")
        self.check("boleh", "key", {"role": "list item", "name": "Pictures"}, key="Enter")
        self.check("tanya", "key", field, {"name": "Delete"}, key="Enter")
        self.check("tanya", "key", {"role": "list item", "name": "Pictures"}, key="Delete")
        self.check("tanya", "key", field, key="ctrl+v")
        self.check("tanya", "key", field, key="ctrl+s")
        self.check("tanya", "key", field, key="alt+F4")
        for key in ("Meta+x", "super+l", "ctrl+alt+Delete", "ctrl+alt+t"):
            self.check("tolak", "key", field, key=key)

    def test_new_lines_may_send(self):
        self.check("tanya", "type", {"role": "text", "editable": True, "multi": True}, text="halo\nlagi")
        self.check("tanya", "type", {"role": "list item"}, text="halo")  # bukan kolom isian

    def test_app_alone_is_enough_to_judge_reading(self):
        self.assertEqual(kontrol.judge_desktop("read", {"app": "org.kde.dolphin"}), ("boleh", ""))

    def test_plain_cancel_is_harmless(self):
        base = {"app": "org.kde.dolphin", "title": "x", "role": "button", "password": False, "editable": False, "multi": False}
        self.assertEqual(kontrol.judge_desktop("click", {**base, "name": "Cancel"})[0], "boleh")
        self.assertEqual(kontrol.judge_desktop("click", {**base, "name": "Cancel subscription"})[0], "tanya")
        self.assertEqual(kontrol.judge_desktop("click", {**base, "name": "OK"})[0], "tanya")

    def test_unknown_target_is_refused(self):
        self.assertEqual(kontrol.judge_desktop("click", None)[0], "tolak")


class DesktopGateTest(GateCase):
    def setUp(self):
        super().setUp()
        self.look(thing())

    def test_free_click_goes_through_without_browser(self):
        p = self.start()
        self.assertFalse(self.use(p, "desktop_click", uid="d1", cara="klik").get("isError"))
        self.assertEqual(self.tools("click"), ['alat click {"cara": "klik", "uid": "d1"}'])
        self.assertEqual((self.lines("chromium"), self.lines("notify")), ([], []))

    def test_question_names_the_app_and_forgets_the_mouse(self):
        self.look(thing(name="Hapus"))
        p = self.start()
        self.answer("izinkan")
        self.assertFalse(self.use(p, "desktop_click", uid="d1", cara="klik").get("isError"))
        (note,) = self.lines("notify")
        self.assertIn("Hapus", note)
        self.assertIn("Dolphin", note)
        # pengguna memakai mouse untuk mengeklik Izinkan; itu bukan tanda berhenti
        self.assertIn('"segar": true', self.lines("look")[-1])

    def test_refused_window(self):
        self.look(thing(app="kitty"))
        p = self.start()
        self.assertTrue(self.use(p, "desktop_click", uid="d1", cara="klik").get("isError"))
        self.assertEqual(self.tools("click"), [])

    def test_the_user_moving_the_mouse_stops_the_ai(self):
        Path(f"{self.log}.galat").write_text(kontrol.MOVED)
        p = self.start()
        result = self.use(p, "desktop_click", uid="d1", cara="klik")
        self.assertTrue(result["isError"])
        self.assertIn("mouse", result["content"][0]["text"])
        self.assertEqual(json.loads(self.state.read_text())["keadaan"], "dijeda")
        Path(f"{self.log}.galat").unlink()
        self.assertTrue(self.use(p, "desktop_windows").get("isError"))  # tetap berhenti
        self.do("lanjut")
        self.assertFalse(self.use(p, "desktop_windows").get("isError"))

    def test_typed_text_is_not_recorded(self):
        self.look(thing(role="text", name="Cari", editable=True))
        p = self.start()
        self.assertFalse(self.use(p, "desktop_type", uid="d1", text="rahasia123").get("isError"))
        self.assertNotIn("rahasia123", (self.home / ".local/state/chino/kontrol.jsonl").read_text())

    def test_browser_and_desktop_share_one_session(self):
        p = self.start()
        self.use(p, "browser_tabs")
        self.use(p, "desktop_windows")
        self.use(p, "browser_tabs")
        self.assertEqual(len(self.lines("node")), 2)  # tidak menyambung ulang, jadi izinnya tidak ditanya lagi
        other = self.start("Lain")
        self.assertTrue(self.use(other, "desktop_windows").get("isError"))

    def test_bad_arguments(self):
        p = self.start()
        for tool, args in (("desktop_click", {"uid": "d1", "cara": "lempar"}), ("desktop_scroll", {"uid": "d1", "arah": "samping"}), ("desktop_key", {"key": ""})):
            self.assertTrue(self.use(p, tool, **args).get("isError"), tool)
        self.assertEqual(self.tools(), [])


class PathTest(unittest.TestCase):
    def test_cursor_never_leaves_uneven_screens(self):
        """Laptop 1920x1200 di kanan monitor 1920x1080: 120 piksel terbawah tidak punya tetangga."""
        layar = load("chino_layar", "chino_layar.py")
        screens = [[1920, 0, 1920, 1200], [0, 0, 1920, 1080]]
        self.assertEqual(layar.inside(screens, 2500, 1150), (2500, 1150))
        self.assertEqual(layar.inside(screens, 1000, 1150), (1000, 1079))
        self.assertIsNone(layar.overlap((0, 0, 10, 10), (20, 0, 10, 10)))
        self.assertEqual(layar.overlap((0, 0, 100, 10), (50, 0, 100, 100)), (50, 0, 50, 10))


class OpenBrowserTest(unittest.TestCase):
    """Chromium milik pengguna boleh dibuka, termasuk profil tertentu, tetapi isinya tetap tidak dikendalikan lewat kursor."""

    def setUp(self):
        layar = load("chino_layar_profil", "chino_layar.py")
        self.layar, home = layar, Path(self.enterContext(tempfile.TemporaryDirectory()))
        (home / ".config/chromium").mkdir(parents=True)
        (home / ".config/chromium/Local State").write_text(json.dumps({"profile": {"info_cache": {"Default": {"name": "Pribadi"}, "Profile 1": {"name": "Kerja Mardawa"}}}}))
        self.enterContext(mock.patch.object(layar.Path, "home", lambda: home))
        self.ran = []
        self.enterContext(mock.patch.object(layar.subprocess, "run", lambda args, **k: self.ran.append(args)))
        self.enterContext(mock.patch.object(layar.time, "sleep"))
        app = types.SimpleNamespace(should_show=lambda: True, get_id=lambda: "chromium.desktop", get_name=lambda: "Chromium", get_display_name=lambda: "Chromium",
                                    get_executable=lambda: "/usr/bin/chromium", get_boolean=lambda k: False, get_filename=lambda: "/x/chromium.desktop")
        self.enterContext(mock.patch.object(layar, "Gio", types.SimpleNamespace(AppInfo=types.SimpleNamespace(get_all=lambda: [app]))))
        self.hand, scenes = layar.Desktop.__new__(layar.Desktop), iter(["a", *"b" * 50])
        self.hand.scene = lambda: {"jendela": [{"id": next(scenes), "biasa": True, "judul": "x"}]}
        self.hand.do_windows = lambda a: "## Jendela"

    def test_named_profile(self):
        self.hand.do_open({"app": "Chromium: kerja"})
        self.assertEqual(self.ran[0][-2:], ["/usr/bin/chromium", "--profile-directory=Profile 1"])

    def test_unknown_or_asked_profile_gives_the_list(self):
        for name in ("Chromium: ?", "chromium: Lain"):
            with self.assertRaisesRegex(self.layar.Problem, "Pribadi, Kerja Mardawa"):
                self.hand.do_open({"app": name})
        self.assertEqual(self.ran, [])

    def test_without_profile(self):
        told = self.hand.do_open({"app": "chromium"})
        self.assertIn("browser_open", told)
        self.assertIn('app="Chromium: Pribadi"', told)
        self.assertIn("kioclient", " ".join(self.ran[0]))


class TakeOverTest(unittest.TestCase):
    """Mouse yang bergerak saat AI bekerja menghentikannya; mouse yang bergerak di antara dua perintah tidak."""

    def setUp(self):
        self.layar = load("chino_layar", "chino_layar.py")
        self.now = 1000.0
        self.enterContext(mock.patch.object(self.layar.time, "monotonic", lambda: self.now))
        self.hand = object.__new__(self.layar.Desktop)
        self.hand.scene = lambda: {"kursor": self.cursor, "jendela": []}
        self.hand.numbers, self.cursor = {}, [100, 100]
        self.hand.expected, self.hand.rested = (100, 100), self.now

    def test_moving_during_work_stops(self):
        self.now, self.cursor = 1006, [400, 400]
        with self.assertRaisesRegex(self.layar.Problem, self.layar.kontrol.MOVED):
            self.hand.guard()

    def test_long_typing_stays_watched(self):
        """Pengetikan lebih lama dari jedanya tidak boleh membuat pengawasan mati."""
        self.hand.scene = lambda: {"kursor": self.cursor, "jendela": [{"id": "a", "aktif": True}]}
        self.hand.looked = "a"
        for self.now in range(1000, 1040, 2):
            self.hand.still_active()
        self.cursor = [400, 400]
        with self.assertRaisesRegex(self.layar.Problem, self.layar.kontrol.MOVED):
            self.hand.still_active()

    def test_a_new_command_later_is_not_a_take_over(self):
        self.now, self.cursor = 1060, [400, 400]
        self.assertEqual(self.hand.guard(), [400, 400])

    def test_listing_windows_in_between_keeps_watching(self):
        self.now, self.cursor = 1001, [400, 400]
        self.hand.do_windows({})
        with self.assertRaises(self.layar.Problem):
            self.hand.guard()

    def test_listing_windows_starts_over(self):
        self.now, self.cursor = 1006, [400, 400]
        self.hand.do_windows({})
        self.assertEqual(self.hand.guard(), [400, 400])


APP = """import QtQuick
import QtQuick.Controls
ApplicationWindow {
    visible: true; width: 640; height: 420; title: "Aplikasi uji"
    Column {
        spacing: 12; padding: 20
        TextField { id: nama; width: 400; Accessible.name: "Nama"; text: "lama" }
        TextField { width: 400; Accessible.name: "Masuk"; echoMode: TextInput.Password }
        TextArea { id: isi; width: 400; height: 90; Accessible.name: "Catatan"; text: "awal " }
        Row { spacing: 12
            Button { text: "Tampilkan"; onClicked: hasil.text = "ditampilkan" }
            Button { text: "Hapus"; onClicked: hasil.text = "dihapus" } }
        Label { id: hasil; text: "belum" }
    }
}
"""


@unittest.skipUnless(plasma_session.available() and shutil.which("qml6") and Path("/usr/lib/at-spi2-registryd").exists(), "butuh Plasma dan qml6")
class RealDesktopTest(GateCase):
    """Kursor, keyboard, dan izin KDE sungguhan di sesi terpisah; notifikasinya tiruan."""

    def setUp(self):
        super().setUp()

        def prepare(home):
            (home / ".config/plasma-welcomerc").write_text("[General]\nLastSeenVersion=99.0.0\n")
            for name in ("chino_layar.py", "chino_kontrol.py", "chino-kontrol"):
                (home / ".local/bin").mkdir(parents=True, exist_ok=True)
                (home / ".local/bin" / name).unlink(missing_ok=True)
                (home / ".local/bin" / name).symlink_to(ROOT / "home/.local/bin" / name)
            for name, text in (("systemd-run", RUN), ("systemctl", CTL), ("notify-send", NOTIFY)):
                self.executable(home / ".local/bin" / name, text)
            apps = home / ".local/share/applications"
            apps.mkdir(parents=True, exist_ok=True)
            (apps / "chino-layar.desktop").write_text((ROOT / "home/.local/share/applications/chino-layar.desktop").read_text().replace("@HOME@", str(home)))
        self.s = self.enterContext(ukur_widget.session(ukur_widget.arrangement(lambda n: False), prepare=prepare))
        for service in (["/usr/lib/at-spi-bus-launcher", "--launch-immediately"], ["/usr/lib/at-spi2-registryd"]):
            self.s._start(*service)  # di sini tidak ada systemd yang menyalakannya
            time.sleep(0.7)
        self.env = {**self.s.env, "LOG": str(self.log)}
        self.state = Path(self.s.env["XDG_RUNTIME_DIR"]) / "chino/kontrol.json"
        (self.tmp / "uji.qml").write_text(APP)
        self.s._start("qml6", str(self.tmp / "uji.qml"))
        self.mouse = self.s.mouse()
        self.p = self.start()
        self.wait(lambda: "Aplikasi uji" in self.text("desktop_windows"), "aplikasi uji tidak muncul", 15)
        self.page = self.reread()

    def text(self, tool, **args):
        return "\n".join(c["text"] for c in self.use(self.p, tool, **args)["content"])

    def reread(self):
        listing = self.text("desktop_windows")
        self.page = self.text("desktop_read", jendela=int(next(line for line in listing.splitlines() if "Aplikasi uji" in line).split(":")[0]))
        return self.page

    def uid(self, needle):
        return next(line for line in self.page.splitlines() if needle in line).split()[0][4:]

    def allow(self, tool, **args):
        """Tindakan pertama memunculkan kotak izin KDE; Allow ditekan lewat mouse uji."""
        self.send(self.p, "tools/call", {"name": tool, "arguments": args})
        self.wait(self.dialog, "kotak izin KDE tidak muncul", 12)
        self.mouse.click(1024, 685)
        return self.read(self.p)["result"]

    def dialog(self):
        """KWin ditanya apakah kotak izinnya sudah tampil."""
        found = subprocess.run(["busctl", "--user", "--json=short", "call", "org.kde.KWin", "/WindowsRunner", "org.kde.krunner1", "Match", "s", "Remote Control"],
                               env=self.s.env, capture_output=True, text=True).stdout
        return "Remote Control" in found

    def test_whole_journey(self):
        self.assertIn('isi="lama"', self.page)
        self.assertFalse(self.allow("desktop_click", uid=self.uid('"Tampilkan"'), cara="klik").get("isError"))
        self.assertIn("ditampilkan", self.reread())
        # mengetik: satu baris diganti, dokumen ditambah
        self.text("desktop_type", uid=self.uid('"Nama"'), text="Chino É 日本 a_b@c:1")
        self.text("desktop_type", uid=self.uid('"Catatan"'), text="dan akhir")
        page = self.reread()
        self.assertIn('isi="Chino É 日本 a_b@c:1"', page)
        self.assertIn('isi="awal dan akhir"', page)
        # kata sandi tidak pernah, dan isinya tidak terbaca
        self.assertIn("rahasia", self.text("desktop_type", uid=self.uid("password text"), text="x"))
        # menghapus bertanya; ditolak berarti tidak terjadi
        self.answer("tolak")
        self.text("desktop_click", uid=self.uid('"Hapus"'), cara="klik")
        self.assertNotIn("dihapus", self.reread())
        self.answer("izinkan")
        self.text("desktop_click", uid=self.uid('"Hapus"'), cara="klik")
        self.assertIn("dihapus", self.reread())
        # tombol hentikan di tengah ketikan
        self.send(self.p, "tools/call", {"name": "desktop_type", "arguments": {"uid": self.uid('"Catatan"'), "text": "z" * 190}})
        time.sleep(1.5)
        self.do("berhenti")
        self.assertTrue(self.read(self.p)["result"]["isError"])
        self.assertTrue(self.use(self.p, "desktop_windows").get("isError"))
        self.do("lanjut")
        typed = self.reread().count("z")
        self.assertGreater(typed, 3)
        self.assertLess(typed, 180)
        time.sleep(1)
        self.assertEqual(self.reread().count("z"), typed)
        # mouse pengguna di tengah ketikan
        self.send(self.p, "tools/call", {"name": "desktop_type", "arguments": {"uid": self.uid('"Nama"'), "text": "y" * 190}})
        time.sleep(3)
        self.mouse.click(1024, 685)
        time.sleep(2.5)
        self.mouse.move(300, 300)
        result = self.read(self.p)["result"]
        self.assertIn("mouse", result["content"][0]["text"])
        self.do("lanjut")
        typed = self.reread().count("y")
        self.assertTrue(0 < typed < 180, typed)


if __name__ == "__main__":
    unittest.main()
