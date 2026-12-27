"""Chino Hafal: langkah AI direkam, disimpan, lalu diulang tanpa AI. Pintu Chino Control tiruan."""
import json
import os
import shutil
import stat
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tests.test_bridge import agent, load

ROOT = Path(__file__).resolve().parent.parent
hafal = load("chino_hafal", "chino_hafal.py")
MARK = "## Latest page snapshot\n"
DOLPHIN = MARK + '''Jendela 1: Home — Dolphin (org.kde.dolphin)
uid=d1 list "Home"
uid=d2 list item "Pictures" fokus
uid=d3 list item "Pictures"
uid=d4 button "Search \\"x\\""
uid=d5 text "Cari" isi="lama"
uid=d6 menu item'''
PAGE = MARK + '''uid=1_0 RootWebArea "Toko" url="https://toko.id/cari?q=kopi"
uid=1_1 searchbox "Cari barang" value="" focusable
uid=1_2 link "Keranjang (2)" url="/keranjang"
uid=1_3 checkbox checked
uid=d7 list item fokus isi="a"'''


class ElementTest(unittest.TestCase):
    def test_role_and_name_are_read(self):
        found = {e["uid"]: (e["role"], e["name"]) for e in hafal.elements(DOLPHIN + "\n" + PAGE)}
        self.assertEqual(found["d2"], ("list item", "Pictures"))
        self.assertEqual(found["d4"], ("button", 'Search "x"'))
        self.assertEqual(found["d5"], ("text", "Cari"))
        self.assertEqual(found["d6"], ("menu item", ""))
        self.assertEqual(found["1_1"], ("searchbox", "Cari barang"))
        self.assertEqual((found["1_3"], found["d7"]), (("checkbox", ""), ("list item", "")))

    def test_choice_is_never_a_guess(self):
        page = hafal.elements(DOLPHIN)
        want = hafal.about("d3", page)
        self.assertEqual(want, {"role": "list item", "name": "Pictures", "ke": 1, "dari": 2})
        self.assertEqual(hafal.choose(want, page), "d3")
        self.assertIsNone(hafal.choose({**want, "dari": 3, "ke": 2}, page))  # jumlahnya berubah
        self.assertEqual(hafal.choose({**want, "dari": 3, "ke": 2}, [e for e in page if e["uid"] != "d2"]), "d3")  # tinggal satu
        self.assertIsNone(hafal.choose({**want, "name": "Musik"}, page))

    def test_counter_in_brackets_may_change(self):
        want = {"role": "link", "name": "Keranjang (5)", "ke": 0, "dari": 1}
        self.assertEqual(hafal.choose(want, hafal.elements(PAGE)), "1_2")
        files = [{"uid": "a", "role": "list item", "name": "Bab 2"}]
        self.assertIsNone(hafal.choose({"role": "list item", "name": "Bab 1", "ke": 0, "dari": 1}, files))


class RecorderTest(unittest.TestCase):
    def setUp(self):
        self.r = hafal.Recorder()

    def test_desktop_steps(self):
        self.r.saw("desktop_open", {"app": "dolphin"}, "Dolphin terbuka.", False)
        self.r.saw("desktop_read", {"jendela": 1}, DOLPHIN, False)
        self.r.saw("desktop_click", {"uid": "d3", "cara": "ganda"}, "Diklik", False)
        self.r.saw("desktop_click", {"uid": "d2", "cara": "klik"}, "Elemen itu sudah berubah.", True)  # gagal tidak direkam
        self.r.saw("desktop_type", {"uid": "d5", "text": "kucing"}, "ok", False)
        self.r.saw("desktop_key", {"key": "Enter"}, "ok", False)
        self.assertTrue(self.r.ok)
        self.assertEqual([hafal.describe(s) for s in self.r.steps], ["Buka dolphin", "Klik Pictures", "Ketik di Cari", "Tekan Enter"])
        self.assertEqual(self.r.steps[1]["jendela"], {"app": "org.kde.dolphin", "judul": "Home — Dolphin"})
        self.assertNotIn("d3", json.dumps(self.r.steps))  # uid hanya berlaku sekali

    def test_browser_steps_know_their_page(self):
        self.r.saw("browser_read", {"tab": 4}, PAGE, False)
        self.r.saw("browser_fill", {"tab": 4, "uid": "1_1", "value": "teh"}, "ok", False)
        self.assertEqual(self.r.steps[0]["alamat"], "https://toko.id/cari?q=kopi")
        self.r.saw("browser_open", {"url": "https://a.id/"}, "## Pages\n4: Toko (x)\n9: A (y) [selected]", False)
        self.r.saw("browser_key", {"tab": 9, "key": "End"}, "ok", False)
        self.assertNotIn("alamat", self.r.steps[2])
        self.assertEqual(self.r.steps[2]["tab"], self.r.steps[1]["tab"])

    def test_unknown_or_stopped_work_is_not_offered(self):
        self.r.saw("desktop_click", {"uid": "d77", "cara": "klik"}, "ok", False)
        self.assertFalse(self.r.ok)
        other = hafal.Recorder()
        other.saw("desktop_open", {"app": "dolphin"}, "ok", False)
        other.saw("desktop_windows", {}, "Pengguna menggerakkan mouse, jadi kendali dihentikan.", True)
        self.assertFalse(other.ok)

    def test_texts_that_may_change(self):
        self.r.saw("browser_open", {"url": "https://yt.id/results?search_query=lagu+a&sp=1"}, "9: A (y) [selected]", False)
        self.r.saw("browser_read", {"tab": 9}, PAGE, False)
        self.r.saw("browser_fill", {"tab": 9, "uid": "1_1", "value": "teh"}, "ok", False)
        found = hafal.changeable(self.r.steps)
        self.assertEqual([(c["label"], c["nilai"]) for c in found], [("yt.id", "lagu a"), ("Cari barang", "teh")])
        new = hafal.fill(self.r.steps, found, ["b & c", ""])
        self.assertEqual(new[0]["url"], "https://yt.id/results?search_query=b+%26+c&sp=1")
        self.assertEqual(new[1]["value"], "teh")  # kosong berarti isi yang dihafal
        self.assertIn("lagu+a", self.r.steps[0]["url"])


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "a/hafal.json"
        self.enterContext(mock.patch.object(hafal, "FILE", self.file))
        self.memo = {"nama": "Siapkan Kerja", "langkah": [{"alat": "desktop_open", "app": "dolphin"}], "ubah": [], "ai": {}}

    def test_kept_private_and_unique(self):
        hafal.save(self.memo)
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)
        with self.assertRaisesRegex(ValueError, "sudah dipakai"):
            hafal.save({**self.memo, "nama": " siapkan  kerja "})
        for bad in ("", "a", "x" * 41, "a: b"):
            with self.assertRaises(ValueError):
                hafal.save({**self.memo, "nama": bad})
        self.assertTrue(hafal.forget("siapkan kerja"))
        self.assertEqual(hafal.load(), [])
        self.assertFalse(hafal.forget("siapkan kerja"))

    def test_broken_file_is_not_overwritten(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text("{rusak")
        self.assertEqual(hafal.load(), [])
        with self.assertRaises(ValueError):
            hafal.save(self.memo)
        self.assertEqual(self.file.read_text(), "{rusak")

    def test_words_find_the_memo(self):
        hafal.save(self.memo)
        hafal.save({**self.memo, "nama": "cari lagu", "ubah": [{"langkah": 0, "kunci": "app", "label": "Judul"}]})
        names = lambda q: [(m["nama"], v) for m, v in hafal.match(q)]
        self.assertEqual(names("siapkan"), [("Siapkan Kerja", [])])
        self.assertEqual(names("cari lagu: a: b | c"), [("cari lagu", ["a: b", "c"])])
        self.assertEqual(names("ca"), [])  # terlalu pendek untuk menyela pencarian biasa
        self.assertEqual(len(names("hafalan")), 2)


class Gate:
    """Desktop tiruan: tiap jendela punya isi, dan klik bisa mengubahnya."""

    def __init__(self, windows, pages, after=None):
        self.windows, self.pages, self.after, self.calls, self.fails = windows, pages, after or {}, [], {}

    def listing(self):
        return "## Jendela\n" + "\n".join(self.windows)

    def call(self, name, args):
        self.calls.append((name, args))
        if name in self.fails:
            return {"content": [{"type": "text", "text": self.fails[name]}], "isError": True}
        text = "ok"
        if name in ("desktop_windows", "desktop_open"):
            if name == "desktop_open":
                self.windows = ["1: Home — Dolphin (org.kde.dolphin) [aktif]"]
            text = self.listing()
        elif name == "browser_open":
            text = "## Pages\n1: about:blank\n6: Toko (x) [selected]"
        elif name in ("desktop_read", "browser_read"):
            page = self.pages[0] if len(self.pages) == 1 else self.pages.pop(0)
            text = page
        return {"content": [{"type": "text", "text": text}]}

    def acts(self):
        return [c for c in self.calls if c[0] not in ("desktop_windows", "desktop_read", "browser_read")]


CLICK = {"alat": "desktop_click", "cara": "klik", "jendela": {"app": "org.kde.dolphin", "judul": "Home — Dolphin"},
         "unsur": {"role": "list item", "name": "Pictures", "ke": 1, "dari": 2}}


class PlayerTest(unittest.TestCase):
    def play(self, gate, steps, answer=None):
        self.asked, clock = [], [0.0]

        def ask(prompt):
            self.asked.append(prompt)
            if isinstance(answer, Exception):
                raise answer
            return answer or "tidak ada"
        self.enterContext(mock.patch.object(hafal.time, "monotonic", lambda: clock[0]))
        self.enterContext(mock.patch.object(hafal.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s)))
        self.player = hafal.Player(gate, ask)
        return self.player.run(steps)

    def test_repeats_without_ai(self):
        gate = Gate(["1: Home — Dolphin (org.kde.dolphin) [aktif]"], [DOLPHIN])
        self.assertEqual(self.play(gate, [CLICK, {"alat": "desktop_key", "key": "Enter", "jendela": CLICK["jendela"]}]), "")
        self.assertEqual(gate.acts(), [("desktop_click", {"uid": "d3", "cara": "klik"}), ("desktop_key", {"key": "Enter"})])
        self.assertEqual(self.asked, [])

    def test_closed_app_is_opened(self):
        gate = Gate(["2: Lain (org.kde.okular) [aktif]"], [DOLPHIN])
        self.assertEqual(self.play(gate, [CLICK]), "")
        self.assertEqual(gate.acts()[0], ("desktop_open", {"app": "org.kde.dolphin"}))

    def test_dialog_and_main_window_are_told_apart(self):
        gate = Gate(["2: Rename — Dolphin (org.kde.dolphin) [aktif]", "1: Home — Dolphin (org.kde.dolphin)"], [DOLPHIN])
        self.play(gate, [CLICK])
        self.assertIn(("desktop_read", {"jendela": 1}), gate.calls)

    def test_closed_or_renamed_window_is_looked_up_again(self):
        gate = Gate(["1: Home — Dolphin (org.kde.dolphin) [aktif]"], [DOLPHIN])
        real = gate.call

        def call(name, args):
            result = real(name, args)
            if name == "desktop_click":  # dialog lama tertutup, jendela utama berganti judul
                gate.windows = ["5: Pictures — Dolphin (org.kde.dolphin) [aktif]"]
            return result
        gate.call = call
        second = {**CLICK, "jendela": {"app": "org.kde.dolphin", "judul": "Pictures — Dolphin"}}
        self.assertEqual(self.play(gate, [CLICK, second]), "")
        self.assertIn(("desktop_read", {"jendela": 5}), gate.calls)

    def test_key_only_goes_to_the_right_app(self):
        gate = Gate(["2: Lain (org.kde.okular) [aktif]", "1: Home — Dolphin (org.kde.dolphin)"], [DOLPHIN])
        self.assertIn("tidak aktif", self.play(gate, [{"alat": "desktop_key", "key": "Delete", "jendela": CLICK["jendela"]}]))
        self.assertEqual(gate.acts(), [])

    def test_waits_for_the_button(self):
        gate = Gate(["1: Home — Dolphin (org.kde.dolphin) [aktif]"], [MARK + "Jendela 1: a (b)"] * 3 + [DOLPHIN])
        self.assertEqual(self.play(gate, [CLICK]), "")
        self.assertEqual(self.asked, [])

    def test_ai_only_replaces_a_missing_button(self):
        gone = {**CLICK, "unsur": {"role": "button", "name": "Temukan", "ke": 0, "dari": 1}}
        steps = [gone]
        gate = Gate(["1: Home — Dolphin (org.kde.dolphin) [aktif]"], [DOLPHIN])
        self.assertEqual(self.play(gate, steps, "uid=d4"), "")
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(steps[0]["unsur"]["name"], 'Search "x"')
        self.assertEqual(self.player.replaced, [("Temukan", 'Search "x"')])

    def test_ai_cannot_invent_a_button(self):
        gone = {**CLICK, "unsur": {"role": "button", "name": "Temukan", "ke": 0, "dari": 1}}
        for answer in ("uid=d99", "tidak ada", RuntimeError("Kuota habis")):
            gate = Gate(["1: Home — Dolphin (org.kde.dolphin) [aktif]"], [DOLPHIN])
            why = self.play(gate, [dict(gone)], answer)
            self.assertIn("Temukan", why)
            self.assertIn("Langkah 1", why)
            self.assertEqual(gate.acts(), [])

    def test_user_decisions_are_final(self):
        for text in ("Pengguna menggerakkan mouse, jadi kendali dihentikan.", "Tidak boleh: data rahasia."):
            gate = Gate(["1: Home — Dolphin (org.kde.dolphin) [aktif]"], [DOLPHIN])
            gate.fails["desktop_click"] = text
            self.assertIn(text[:20], self.play(gate, [CLICK, CLICK]))
            self.assertEqual(len(gate.acts()), 1)
            self.assertEqual(self.asked, [])

    def test_browser_tab_is_reopened(self):
        gate = Gate([], [PAGE])
        want = {"role": "searchbox", "name": "Cari barang", "ke": 0, "dari": 1}
        self.assertEqual(self.play(gate, [{"alat": "browser_fill", "tab": 4, "alamat": "https://toko.id/", "unsur": want, "value": "teh"},
                                          {"alat": "browser_key", "tab": 4, "key": "Enter", "alamat": "https://toko.id/"}]), "")
        self.assertEqual(gate.acts(), [("browser_open", {"url": "https://toko.id/"}), ("browser_fill", {"tab": 6, "uid": "1_1", "value": "teh"}),
                                       ("browser_key", {"tab": 6, "key": "Enter"})])


class PluginTest(unittest.TestCase):
    """Rute bridge: menghafalkan percakapan terakhir dan menjalankannya."""

    def setUp(self):
        self.plugin = load("chino_plugin_hafal", "../share/chino-ai/plugins/kontrol_plugin.py")
        file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "hafal.json"
        self.enterContext(mock.patch.object(self.plugin.hafal, "FILE", file))
        self.gate = Gate(["1: Home — Dolphin (org.kde.dolphin) [aktif]"], [DOLPHIN])
        self.gate.born = 9e12
        self.stopped = {}
        self.plugin.kontrol = types.SimpleNamespace(Gate=lambda ai: self.gate, read=lambda p: self.stopped, STOPPED="", schemas=lambda: [])
        self.notes, self.routes, self.asked = [], {}, []
        self.enterContext(mock.patch.object(self.plugin, "notify", lambda *a: self.notes.append(a)))
        self.enterContext(mock.patch.object(self.plugin.threading, "Thread", lambda target, args=(), daemon=None: types.SimpleNamespace(start=lambda: target(*args))))
        self.enterContext(mock.patch.object(self.plugin.hafal, "WAIT", 0))

        def turn(begin, end):
            self.begin, self.end = begin, end

        def provider(url, payload, headers, say):
            self.asked.append(payload)
            return {"choices": [{"message": {"content": "uid=d4"}}], "usage": {"prompt_tokens": 900, "completion_tokens": 10}}
        self.plugin.register({"add_post_route": self.routes.__setitem__, "add_tools": lambda *a: None, "add_keyword_group": lambda *a: None,
                              "add_prompt_block": lambda t: None, "add_turn_hook": turn, "load_env": dict,
                              "resolve_endpoint": lambda p, e: ("http://x", {}, ""), "ask_provider": provider})

    def work(self):
        self.begin({"provider": "custom", "model": "gemini"})
        self.plugin.handle("desktop_open", {"app": "dolphin"})
        self.plugin.handle("desktop_read", {"jendela": 1})
        self.plugin.handle("desktop_type", {"uid": "d5", "text": "kucing"})
        return self.end()["hafal"]

    def test_only_control_work_is_offered(self):
        self.begin({"provider": "custom", "model": "m"})
        self.plugin.handle("desktop_read", {"jendela": 1})
        self.assertEqual(self.end(), {})
        offer = self.work()
        self.assertEqual(offer["langkah"], ["Buka dolphin", "Ketik di Cari"])
        self.assertEqual(offer["ubah"], [{"label": "Cari", "nilai": "kucing"}])

    def test_save_then_run_with_other_words(self):
        offer = self.work()
        self.assertEqual(self.routes["/hafal/simpan"]({"id": offer["id"], "nama": "cari hewan", "ubah": [0]})[0], 200)
        self.assertEqual(self.routes["/hafal/simpan"]({"id": offer["id"], "nama": "cari hewan", "ubah": []})[0], 400)
        self.assertEqual(self.routes["/hafal/simpan"]({"id": "zz", "nama": "lain saja", "ubah": []})[0], 404)
        self.gate.calls.clear()
        self.assertEqual(self.routes["/hafal/jalan"]({"nama": "Cari Hewan", "isi": ["anjing"]})[0], 200)
        self.assertIn(("desktop_type", {"uid": "d5", "text": "anjing"}), self.gate.calls)
        self.assertEqual(self.asked, [])
        self.assertIn("tanpa AI", self.notes[-1][1])
        self.assertEqual(self.routes["/hafal/jalan"]({"nama": "tidak ada"})[0], 404)
        self.assertFalse(self.plugin.playing.locked())

    def test_replacement_is_remembered(self):
        offer = self.work()
        self.routes["/hafal/simpan"]({"id": offer["id"], "nama": "cari hewan", "ubah": []})
        self.gate.pages = [DOLPHIN.replace('text "Cari"', 'text "Telusuri"')]
        self.routes["/hafal/jalan"]({"nama": "cari hewan"})
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.asked[0]["model"], "gemini")
        self.assertEqual(self.plugin.hafal.load()[0]["langkah"][1]["unsur"]["name"], 'Search "x"')
        self.assertEqual(self.plugin.hafal.load()[0]["langkah"][1]["text"], "kucing")

    def test_paused_or_busy_does_not_start(self):
        offer = self.work()
        self.routes["/hafal/simpan"]({"id": offer["id"], "nama": "cari hewan", "ubah": []})
        self.stopped["jeda"] = True
        self.assertEqual(self.routes["/hafal/jalan"]({"nama": "cari hewan"})[0], 409)
        self.stopped.clear()
        with self.plugin.playing:
            self.assertEqual(self.routes["/hafal/jalan"]({"nama": "cari hewan"})[0], 409)
            self.assertIn("sedang", self.plugin.handle("desktop_windows", {}))

    def test_failure_is_told(self):
        offer = self.work()
        self.routes["/hafal/simpan"]({"id": offer["id"], "nama": "cari hewan", "ubah": []})
        self.gate.fails["desktop_type"] = "Pengguna menggerakkan mouse, jadi kendali dihentikan."
        self.routes["/hafal/jalan"]({"nama": "cari hewan"})
        self.assertIn("berhenti", self.notes[-1][0])
        self.assertIn("Langkah 2 dari 2", self.notes[-1][1])


class AgentTurnTest(unittest.TestCase):
    def test_done_carries_what_the_plugin_adds(self):
        seen, events = [], []
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        reply = {"choices": [{"message": {"content": "ok"}}]}
        with mock.patch.multiple(agent, http_post_json=lambda *a, **k: reply, HISTORY_FILE=tmp / "h.json", MEMORY_FILE=tmp / "m.json",
                                 resolve_endpoint=lambda p, e: ("http://x", {}, ""), PLUGIN_TURNS=[(seen.append, lambda: {"hafal": {"id": "a"}})]), \
                mock.patch.object(agent.time, "sleep"):
            agent.stream_ndjson(events.append, {"provider": "custom", "model": "m", "messages": [{"role": "user", "content": "halo"}]})
        self.assertEqual(seen, [{"provider": "custom", "model": "m"}])
        self.assertEqual(events[-1]["hafal"], {"id": "a"})


@unittest.skipUnless(shutil.which("qml6"), "butuh qml6")
class CardTest(unittest.TestCase):
    """Kartu di widget, dengan bridge palsu."""
    FOLDER = ROOT / "home/.local/share/plasma/plasmoids/local.chino.ai/contents/ui"

    def run_steps(self, steps):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "uji.qml"
            path.write_text("""import QtQuick
import "file://%s"
Item {
    width: 400; height: 300
    property var waiting: []
    function say(text) { console.log("HASIL " + text) }
    HafalCard {
        id: card; width: 400
        request: function(method, path, body, done) { say(path + " " + JSON.stringify(body)); waiting.push(done) }
        onSaved: name => say("tersimpan " + name)
    }
    Component.onCompleted: { %s; Qt.exit(0) }
}""" % (self.FOLDER, "; ".join(steps)))
            r = subprocess.run(["qml6", str(path)], env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"},
                               capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Error", r.stderr)
        return [line.split("HASIL ", 1)[1] for line in r.stderr.splitlines() if "HASIL " in line]

    OFFER = 'card.offer = {id: "a1", langkah: ["Buka x", "Ketik di Cari"], ubah: [{label: "Cari", nilai: "teh"}]}'

    def test_saving(self):
        self.assertEqual(self.run_steps([
            "say(card.visible)", self.OFFER, "say(card.visible)", "card.toggle(0)", 'card.save(" cari teh ")',
            'waiting[0]({status: 200, responseText: JSON.stringify({ok: true})})', "say(card.visible)",
        ]), ["false", "true", '/hafal/simpan {"id":"a1","nama":"cari teh","ubah":[0]}', "tersimpan cari teh", "false"])

    def test_refusal_stays_open(self):
        self.assertEqual(self.run_steps([
            self.OFFER, 'card.save("ab")', 'waiting[0]({status: 400, responseText: JSON.stringify({ok: false, error: "Nama harus"})})',
            "say(card.visible + card.problem)", "card.offer = null", self.OFFER, 'say("[" + card.problem + "]" + card.chosen.length)',
        ])[1:], ["trueNama harus", "[]0"])


class RunnerTest(unittest.TestCase):
    def setUp(self):
        krunner = load("chino_krunner", "chino-krunner-service.py")
        file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "hafal.json"
        self.enterContext(mock.patch.object(krunner.chino_hafal, "FILE", file))
        self.hafal, self.sent = krunner.chino_hafal, []
        self.enterContext(mock.patch.object(krunner, "play_memo", lambda *a: self.sent.append(a)))
        cls = next(c for c in vars(krunner).values() if isinstance(c, type) and hasattr(c, "Run"))
        self.match = lambda q: cls.Match(None, q)
        self.run_id = lambda i: cls.Run(None, i, "")
        self.hafal.save({"nama": "cari lagu", "langkah": [{"alat": "desktop_open", "app": "x"}], "ubah": [{"langkah": 0, "kunci": "app", "label": "Judul"}], "ai": {}})

    def test_name_runs_it(self):
        found = self.match("cari lagu: hujan | deras")
        self.assertEqual(found[0][1], "Jalankan cari lagu: hujan, deras")
        self.run_id(found[0][0])
        self.assertEqual(self.sent, [("cari lagu", ["hujan", "deras"])])
        self.assertIn("Judul", self.match("cari lagu")[0][5]["subtext"])

    def test_list_and_forget(self):
        self.assertEqual([m[1] for m in self.match("hafalan") if m[0].startswith("hafal:")], ["Jalankan cari lagu"])
        self.run_id(self.match("lupakan cari")[0][0])
        self.assertEqual(self.hafal.load(), [])


if __name__ == "__main__":
    unittest.main()
