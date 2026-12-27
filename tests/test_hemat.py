"""Pemakaian token Chino AI: yang dikirim ke penyedia hanya yang diperlukan."""
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tests.test_bridge import agent, load

kontrol = load("chino_kontrol", "chino_kontrol.py")
SNAPSHOT = '''## Latest page snapshot
uid=1_0 RootWebArea "Arch Linux" url="https://archlinux.org/"
  uid=1_1 generic live="polite" relevant="additions text"
  uid=1_2 banner
    uid=1_3 button "Menu" haspopup="menu" focusable
    uid=1_4 image url="https://archlinux.org/static/hiasan.svg"
    uid=1_5 image "Logo" url="https://archlinux.org/static/logo.svg"
  uid=1_6 "Versi PHP sebelum 8.5.12 dan 8.3.36 terkena dampak celah ini,"
  uid=1_7 " jadi segera perbarui."
  uid=1_13 "Kalimat paragraf berikutnya yang cukup panjang."
  uid=1_8 link "Unduh" description="Unduh Arch Linux" url="https://archlinux.org/download/"
  uid=1_9 link "Lapor" url="https://lain.org/{panjang}"
  uid=1_10 "Tampilkan"
  uid=1_12 "Sembunyikan"
  uid=1_11 textbox "Cari" value="abc" focusable focused
'''.replace("{panjang}", "x" * 300)


class PageTest(unittest.TestCase):
    def setUp(self):
        self.page = kontrol.compact_page(SNAPSHOT)

    def test_text_is_joined_and_empty_parts_disappear(self):
        self.assertIn('"Versi PHP sebelum 8.5.12 dan 8.3.36 terkena dampak celah ini, jadi segera perbarui. Kalimat paragraf berikutnya yang cukup panjang."', self.page)
        for gone in ("1_1 ", "1_2 ", "1_4 ", "logo.svg", "haspopup", "focusable"):
            self.assertNotIn(gone, self.page)

    def test_everything_that_can_be_used_keeps_its_uid(self):
        for line in ('uid=1_3 button "Menu"', 'uid=1_8 link "Unduh" url="/download/"', 'uid=1_11 textbox "Cari" value="abc" focused', 'uid=1_10 "Tampilkan"', 'uid=1_12 "Sembunyikan"'):
            self.assertIn(line, self.page.splitlines())
        self.assertIn('url="https://archlinux.org/"', self.page)

    def test_cut_addresses_are_marked(self):
        line = next(x for x in self.page.splitlines() if "Lapor" in x)
        self.assertLess(len(line), 170)
        self.assertTrue(line.endswith('…"'))

    def test_unknown_lines_are_left_alone(self):
        text = "## Latest page snapshot\nsesuatu yang baru\n"
        self.assertEqual(kontrol.compact_page(text).split("\n"), text.strip().split("\n"))


class PluginTest(unittest.TestCase):
    def setUp(self):
        self.plugin = load("chino_plugin_kontrol", "../share/chino-ai/plugins/kontrol_plugin.py")
        self.calls, self.fails, self.answers = [], (), {}
        case = self

        class Gate:
            born = 9e12

            def __init__(self, ai):
                pass

            def call(self, name, args):
                case.calls.append((name, args))
                if name in case.fails:
                    return {"content": [{"type": "text", "text": "Pengguna tidak mengizinkan."}], "isError": True}
                text = case.answers.get(name) or {"browser_read": agent.PAGE_MARK + "\n" + "a" * 20000, "browser_open": "## Pages\n1: a (x)\n7: b (y) [selected]"}.get(name, "beres")
                return {"content": [{"type": "text", "text": text}]}
        self.plugin.kontrol = types.SimpleNamespace(Gate=Gate, read=lambda p: {}, STOPPED="")

    def test_opening_already_brings_the_page(self):
        answer = self.plugin.handle("browser_open", {"url": "https://a.id"})
        self.assertEqual(self.calls, [("browser_open", {"url": "https://a.id"}), ("browser_read", {"tab": 7})])
        self.assertIn(agent.PAGE_MARK, answer)

    def test_click_and_enter_bring_the_page_but_typing_does_not(self):
        for name, args, reads in (("browser_click", {"tab": 2, "uid": "1_1"}, True), ("browser_key", {"tab": 2, "key": "Enter"}, True),
                                  ("browser_key", {"tab": 2, "key": "Tab"}, False), ("browser_fill", {"tab": 2, "uid": "1_1", "value": "x"}, False)):
            self.calls.clear()
            self.plugin.handle(name, args)
            self.assertEqual(self.calls[1:], [("browser_read", {"tab": 2})] if reads else [], (name, args))

    def test_desktop_actions_bring_the_window(self):
        self.plugin.handle("desktop_read", {"jendela": 3})
        self.calls.clear()
        self.assertIn("beres", self.plugin.handle("desktop_click", {"uid": "d1", "cara": "klik"}))
        self.assertEqual(self.calls[1:], [("desktop_read", {"jendela": 3})])
        self.calls.clear()
        self.plugin.handle("desktop_type", {"uid": "d1", "text": "x"})
        self.assertEqual(len(self.calls), 1)

    def test_new_active_window_is_the_one_read(self):
        """Klik yang membuka kotak dialog: dialognya yang dibaca, bukan jendela lama."""
        self.plugin.handle("desktop_read", {"jendela": 3})
        self.calls.clear()
        self.answers["desktop_key"] = "Ditekan.\n## Jendela\n5: Rename (dolphin) [aktif]\n3: Berkas (dolphin)"
        self.plugin.handle("desktop_key", {"key": "Enter"})
        self.assertEqual(self.calls[1:], [("desktop_read", {"jendela": 5})])

    def test_refused_click_reads_nothing(self):
        self.fails = ("browser_click",)
        self.assertEqual(self.plugin.handle("browser_click", {"tab": 2, "uid": "1_1"}), "Pengguna tidak mengizinkan.")
        self.assertEqual(len(self.calls), 1)

    def test_long_page_comes_in_parts(self):
        first = self.plugin.handle("browser_read", {"tab": 1})
        self.assertLess(len(first), self.plugin.PART + 200)
        self.assertIn("bagian=2", first)
        last = self.plugin.handle("browser_read", {"tab": 1, "bagian": 4})
        self.assertEqual(self.calls[-1], ("browser_read", {"tab": 1}))  # pintunya tidak mengenal bagian
        self.assertFalse("bagian=" in last, last[-80:])
        self.assertNotIn(agent.PAGE_MARK, last)  # supaya bagian pertama tidak dianggap halaman lama
        self.assertIn("tidak ada", self.plugin.handle("browser_read", {"tab": 1, "bagian": 9}))


class RequestTest(unittest.TestCase):
    """Satu percakapan dengan penyedia tiruan."""

    def talk(self, messages, *replies, provider="custom", tools=True, **body):
        self.sent, events, queue = [], [], list(replies)

        def post(url, payload, headers, timeout=0):
            self.sent.append(json.loads(json.dumps(payload)))
            reply = queue.pop(0)
            return {"choices": [{"message": reply}], "message": reply, "usage": {"prompt_tokens": 1000, "completion_tokens": 20}}
        if isinstance(messages, str):
            messages = [{"role": "user", "content": messages}]
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with mock.patch.multiple(agent, http_post_json=post, HISTORY_FILE=tmp / "h.json", MEMORY_FILE=tmp / "m.json", exec_tool=lambda n, a, c=None: f"hasil {n}",
                                 resolve_endpoint=lambda p, e: ("http://x", {}, "")), mock.patch.object(agent.time, "sleep"):
            agent.stream_ndjson(events.append, {"provider": provider, "model": "m", "messages": messages, "use_tools": tools, **body})
        return events[-1]

    def names(self, n=0):
        return [t["function"]["name"] for t in self.sent[n].get("tools", [])]

    def call(self, name, **args):
        return {"content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}

    def test_only_relevant_tools_are_sent(self):
        self.talk("berapa suhu cpu?", {"content": "50"})
        self.assertIn("get_system_info", self.names())
        self.assertIn("more_tools", self.names())
        self.assertLess(len(self.names()), 12)

    def test_the_ai_can_ask_for_more_tools(self):
        self.talk("halo", self.call("more_tools", names=["git_status", "ngawur"]), {"content": "ok"})
        self.assertNotIn("git_status", self.names(0))
        self.assertIn("git_status", self.names(1))
        self.assertIn("ngawur", self.sent[1]["messages"][-1]["content"])

    def test_a_short_follow_up_keeps_the_tools(self):
        self.talk([{"role": "user", "content": "cek git status"}, {"role": "assistant", "content": "bersih"}, {"role": "user", "content": "lanjutkan"}], {"content": "ok"})
        self.assertIn("git_status", self.names())

    def test_asking_to_use_a_tool_is_not_a_question_about_tools(self):
        self.talk("pakai alat git untuk melihat branch", {"content": "ok"})
        self.assertIn("git_status", self.names())

    def test_old_conversation_is_shortened(self):
        many = [{"role": ("user", "assistant")[i % 2], "content": f"{i} " + "z" * 5000} for i in range(41)]
        self.talk(many, {"content": "ok"})
        sent = self.sent[0]["messages"][1:]
        self.assertLessEqual(len(sent), agent.CLOUD_HISTORY)
        self.assertEqual(sent[0]["role"], "user")
        self.assertEqual(sent[-1], many[-1])
        self.assertLess(len(json.dumps(sent)), 25000)

    def test_usage_is_counted(self):
        done = self.talk("cek git status", self.call("git_status"), {"content": "ok"})
        self.assertEqual(done["usage"], {"requests": 2, "input": 2000, "output": 40})

    def test_local_model_is_unchanged(self):
        self.talk("berapa suhu cpu?", {"content": "50"}, provider="ollama")
        self.assertNotIn("more_tools", self.names())

    def with_control(self):
        """Alat Chino Control seperti yang didaftarkan plugin."""
        tools = {t["name"]: {"type": "function", "function": {"name": t["name"], "description": "x", "parameters": t["inputSchema"]}} for t in kontrol.schemas()}
        group = (("situs",), [n for n in tools if n.startswith("browser_")][:8], False)
        self.enterContext(mock.patch.dict(agent.TOOL_BY_NAME, tools))
        self.enterContext(mock.patch.object(agent, "PLUGIN_KEYWORD_GROUPS", [group]))
        return {n for n in tools if n.startswith("desktop_")}

    def test_control_mode_offers_cursor_whatever_the_words(self):
        desktop = self.with_control()
        for provider in ("custom", "ollama"):
            self.talk("bukakan foto kemarin", {"content": "ok"}, provider=provider, mode="kendali")
            self.assertLessEqual(desktop, set(self.names()), provider)
            self.assertNotIn("run_command", self.names())
            self.assertLessEqual(len(self.names()), 9)
        self.assertIn("Mode Kendali", self.sent[0]["messages"][0]["content"])
        self.talk("buka situs a.id", {"content": "ok"}, mode="kendali")
        self.assertIn("browser_open", self.names())

    def test_tools_mode_never_touches_the_cursor(self):
        self.with_control()
        ask = self.call("desktop_click", uid="d1", cara="klik")
        for body in ({"mode": "tools"}, {}):  # KRunner tidak mengirim mode
            self.talk("klik folder di dolphin", self.call("more_tools", names=["desktop_click"]), ask, {"content": "ok"}, **body)
            for n in range(3):
                self.assertFalse([t for t in self.names(n) if t.startswith("desktop_")], body)
            self.assertNotIn("hasil desktop_click", self.sent[2]["messages"][-1]["content"])
            self.assertIn("Kendali", self.sent[2]["messages"][-1]["content"])

    def test_control_mode_refuses_hidden_work(self):
        self.with_control()
        self.talk("x", self.call("run_command", command="ls"), {"content": "ok"}, mode="kendali")
        self.assertNotIn("hasil run_command", self.sent[1]["messages"][-1]["content"])

    def test_control_mode_never_mentions_tools_it_lacks(self):
        """Model lokal memanggil alat yang disebut di petunjuk walau tidak ditawarkan, lalu menyerah saat ditolak."""
        self.with_control()
        for provider in ("ollama", "custom"):
            self.talk("coba buka chromium dengan profile", {"content": "ok"}, provider=provider, mode="kendali")
            system = self.sent[0]["messages"][0]["content"]
            for name in ("find_package_or_binary", "run_command", "read_file"):
                self.assertNotIn(name, system)
            self.assertIn("desktop_open", self.names())
        self.assertLessEqual(len(self.names()), 9)
        self.talk("coba buka chromium", {"content": "ok"}, mode="tools")
        self.assertIn("find_package_or_binary", self.sent[0]["messages"][0]["content"])

    def test_wrong_open_tool_is_redirected(self):
        self.with_control()
        self.talk("buka dolphin", self.call("open_app_or_url", target="dolphin"), {"content": "ok"}, mode="kendali")
        told = self.sent[1]["messages"][-1]["content"]
        self.assertIn("desktop_open", told)
        self.assertNotIn("Minta pengguna", told)

    def test_chat_mode_has_no_tools(self):
        self.talk("cek git status", {"content": "ok"}, mode="obrolan")
        self.assertEqual(self.names(), [])

    def test_continued_parts_stay(self):
        page = agent.PAGE_MARK + "\nuid=1 isi"
        messages = [{"role": "tool", "content": "beres\n" + page}, {"role": "tool", "content": agent.PART_MARK + " 2 dari 3\nlama"},
                    {"role": "tool", "content": page}, {"role": "tool", "content": agent.PART_MARK + " 2 dari 2\nbaru"}]
        agent.forget_old_pages(messages)
        self.assertNotIn("uid=1", messages[0]["content"])
        self.assertNotIn("lama\n", messages[1]["content"] + "\n")
        self.assertEqual(messages[2]["content"], page)
        self.assertIn("baru", messages[3]["content"])


if __name__ == "__main__":
    unittest.main()
