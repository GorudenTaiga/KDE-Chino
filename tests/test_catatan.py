"""Catatan di panel atas: tersimpan ke disk, tetap ada setelah proses dimatikan paksa, dan tidak menimpa file rusak."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "home/.local/share/plasma/plasmoids/local.chino.catatan/contents/ui"
RUNNER = Path("/usr/lib/qt6/bin/qmltestrunner")

PAGE = """import QtQuick
import QtTest
import "file://%(ui)s"
import "file://%(ui)s/catatan.js" as Catatan
Item { width: 380; height: 440
    Store { id: storage; location: "file://%(file)s" }
    NotesView { id: view; anchors.fill: parent; store: storage
        surfaceColor: "#313244"; inputBgColor: "#11111b"; accentColor: "#74c7ec"; textColor: "white"; subtextColor: "gray" }
    TestCase { name: "Catatan"; when: windowShown
        function click(name) { mouseClick(findChild(view, name)) }
        function write(text) { for (const c of text) keyClick(c) }
        %(body)s
    } }"""


@unittest.skipUnless(RUNNER.exists(), "butuh qmltestrunner")
class NotesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.file = self.tmp / "folder baru/catatan.ini"  # foldernya belum ada, seperti di laptop baru

    def page(self, body):
        path = self.tmp / "tst_catatan.qml"
        path.write_text(PAGE % {"ui": UI, "file": self.file, "body": body})
        return path

    def run_page(self, body):
        r = subprocess.run([RUNNER, "-input", self.page(body)], capture_output=True, text=True, timeout=40,
                           env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "TZ": "Asia/Jakarta"})
        self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-1500:])

    def test_typed_note_survives_a_killed_process(self):
        """Tanpa menutup popup dan tanpa keluar dengan rapi: hanya menunggu status Tersimpan, lalu SIGKILL."""
        path = self.page("""function test_write() {
            view.shown()
            write("beli susu"); keyClick(Qt.Key_Return); write("dan roti")
            compare(findChild(view, "status").text, "Menyimpan...")
            tryCompare(findChild(view, "status"), "text", "Tersimpan", 2000)
            console.log("SIAP"); wait(20000) }""")
        p = subprocess.Popen([RUNNER, "-input", path], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        seen = ""
        for line in p.stdout:
            seen += line
            if "SIAP" in line or "FAIL" in line:
                break
        p.kill()
        p.wait()
        p.stdout.close()
        self.assertIn("SIAP", seen)
        self.run_page("""function test_read() {
            view.shown()
            compare(storage.notes.length, 1)
            compare(storage.notes[0].text, "beli susu\\ndan roti")
            compare(view.current, "") }""")

    def test_close_saves_at_once_and_delete_can_be_undone(self):
        self.run_page("""function test_all() {
            view.shown(); write("satu"); view.flush()
            storage.load(); compare(storage.notes.length, 1)
            click("add"); write("dua"); click("back")
            compare(storage.notes.map(n => n.text).join(), "dua,satu")
            click("add"); click("back")  // kosong tidak disimpan
            compare(storage.notes.length, 2)
            mouseClick(findChild(view, "list"), 100, 15)
            compare(findChild(view, "editor").text, "dua")
            click("remove"); storage.load()
            compare(storage.notes.map(n => n.text).join(), "satu")
            click("undo"); storage.load()
            compare(storage.notes.map(n => n.text).join(), "dua,satu") }""")

    def test_notes_made_in_the_same_millisecond_stay_apart(self):
        self.run_page("""function test_fast() {
            const real = Date.now; Date.now = () => 1766500000000
            for (const t of ["a", "b", "c"]) { view.create(); write(t); view.flush() }
            Date.now = real
            compare(storage.notes.map(n => n.text).sort().join(), "a,b,c") }""")

    def test_special_characters(self):
        text = "Kopi ☕ \"kutip\", koma; 50% \\\\ @x = [a]\\n\\n- baris"
        self.run_page(f"""function test_write() {{ storage.put("a", '{text}'); storage.load()
            compare(storage.notes[0].text, '{text}') }}""")
        self.run_page(f"""function test_read() {{ compare(storage.notes[0].text, '{text}') }}""")

    def test_two_panels_share_the_file(self):
        self.run_page("""Store { id: other; location: storage.location }
            function test_shared() {
                storage.put("a", "dari laptop"); other.load(); other.put("b", "dari monitor")
                view.shown()
                compare(storage.notes.map(n => n.text).join(), "dari monitor,dari laptop") }""")

    def test_broken_file_is_left_alone(self):
        self.file.parent.mkdir()
        self.file.write_text('[General]\ncatatan="[{\\"id\\": terpotong"\n')
        before = self.file.read_bytes()
        self.run_page("""function test_broken() {
            view.shown(); verify(storage.broken); verify(!findChild(view, "add").visible)
            storage.put("a", "baru"); compare(storage.notes.length, 0) }""")
        self.assertEqual(self.file.read_bytes(), before)

    def test_titles_and_dates(self):
        self.run_page("""function test_text() {
            compare(Catatan.title("\\n  judul \\nisi\\n\\nlagi"), "judul")
            compare(Catatan.preview("judul\\nisi\\n\\nlagi"), "isi · lagi")
            const now = new Date(2026, 11, 24, 9, 5).getTime()
            compare(Catatan.when(new Date(2026, 11, 24, 0, 7).getTime(), now), "00.07")
            compare(Catatan.when(new Date(2026, 11, 23, 23, 59).getTime(), now), "Kemarin")
            compare(Catatan.when(new Date(2026, 11, 1).getTime(), now), "1 Des")
            compare(Catatan.when(new Date(2025, 4, 1).getTime(), now), "1 Mei 2025") }""")


if __name__ == "__main__":
    unittest.main()
