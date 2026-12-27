"""Pengaturan penyedia AI: kunci hanya di providers.env, tidak pernah dikirim balik."""
import io
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from tests.test_bridge import BridgeCase, agent

ROOT = Path(__file__).resolve().parent.parent
WIDGET = ROOT / "home/.local/share/plasma/plasmoids/local.chino.ai/contents"
KEY = "sk-or-v1-abcDEF_123456"
START = '''# catatan pengguna
export OPENAI_API_KEY=""
export OPENROUTER_API_KEY=""

export CUSTOM_OPENAI_BASE_URL="https://example.com/v1"
export CUSTOM_OPENAI_API_KEY=""
export OLLAMA_BASE_URL="http://127.0.0.1:11434"
'''


class ProviderTest(BridgeCase):
    def setUp(self):
        super().setUp()
        agent.ENV_FILE.parent.mkdir(parents=True, exist_ok=True)
        agent.ENV_FILE.write_text(START)
        self.addCleanup(lambda: agent.ENV_FILE.unlink(missing_ok=True))

    def save(self, **body):
        code, text = self.request("POST", "/provider", json.dumps(body))
        return code, json.loads(text)

    def test_status_never_contains_the_key(self):
        self.save(provider="openrouter", key=KEY)
        code, text = self.request("GET", "/provider")
        self.assertEqual(code, 200)
        self.assertNotIn(KEY, text)
        self.assertEqual(json.loads(text), {"openrouter": {"filled": True}, "custom": {"filled": False, "base_url": ""}})

    def test_saving_keeps_the_rest_of_the_file(self):
        self.assertEqual(self.save(provider="openrouter", key=KEY)[0], 200)
        self.assertEqual(agent.ENV_FILE.read_text(), START.replace('OPENROUTER_API_KEY=""', f'OPENROUTER_API_KEY="{KEY}"'))
        self.assertEqual(stat.S_IMODE(agent.ENV_FILE.stat().st_mode), 0o600)
        self.assertEqual(agent.load_env()["OPENROUTER_API_KEY"], KEY)

    def test_missing_line_and_file(self):
        agent.ENV_FILE.unlink()
        self.assertEqual(self.save(provider="custom", key=KEY, base_url="https://api.openai.com/v1")[0], 200)
        env = agent.load_env()
        self.assertEqual((env["CUSTOM_OPENAI_API_KEY"], env["CUSTOM_OPENAI_BASE_URL"]), (KEY, "https://api.openai.com/v1"))

    def test_file_stays_safe_for_the_shell(self):
        for bad in ('x"; rm -rf ~; "', "$(id)xxxxxx", "`id`xxxxxxx", "a b c d e f g", "baris\nbaru123", "pendek", 5, ""):
            self.assertEqual(self.save(provider="openrouter", key=bad)[0], 400, bad)
        for bad in ("http://contoh.id/v1", "file:///etc", "https://a.id/$(id)", "https://u:p@a.id/v1", "contoh.id", 'https://a.id/"'):
            self.assertEqual(self.save(provider="custom", key=KEY, base_url=bad)[0], 400, bad)
        self.assertEqual(self.save(provider="ollama", key=KEY)[0], 400)
        self.assertEqual(agent.ENV_FILE.read_text(), START)

    def test_local_server_may_use_http(self):
        self.assertEqual(self.save(provider="custom", key=KEY, base_url="http://127.0.0.1:1234/v1")[0], 200)

    def test_old_key_is_not_sent_to_a_new_address(self):
        self.save(provider="custom", key=KEY, base_url="https://api.openai.com/v1")
        self.assertEqual(self.save(provider="custom", base_url="https://lain.id/v1")[0], 400)
        self.assertEqual(agent.load_env()["CUSTOM_OPENAI_BASE_URL"], "https://api.openai.com/v1")
        self.assertEqual(self.save(provider="custom", base_url="https://api.openai.com/v2")[0], 200)

    def test_models(self):
        self.save(provider="openrouter", key=KEY)
        seen = []

        def fetch(url, headers):
            seen.append((url, headers))
            return {"data": [{"id": "b/bayar", "supported_parameters": ["tools"]}, {"id": "a/tanpa-alat", "supported_parameters": []},
                             {"id": "z/gratis:free", "supported_parameters": ["tools"]}]} if url.endswith("/models") else {}
        with mock.patch.object(agent, "http_get_json", fetch):
            code, text = self.request("POST", "/models", json.dumps({"provider": "openrouter"}))
        self.assertEqual((code, json.loads(text)["models"]), (200, ["z/gratis:free", "b/bayar"]))
        self.assertEqual(seen[0], ("https://openrouter.ai/api/v1/key", {"Authorization": f"Bearer {KEY}"}))  # daftar model terbuka untuk umum, jadi kuncinya diperiksa di sini

    def test_rejected_key_is_explained(self):
        self.save(provider="openrouter", key=KEY)

        def fetch(url, headers):
            raise urllib.error.HTTPError(url, 401, "Unauthorized", {}, None)
        with mock.patch.object(agent, "http_get_json", fetch):
            code, text = self.request("POST", "/models", json.dumps({"provider": "openrouter"}))
        self.assertEqual(code, 502)
        self.assertIn("ditolak", json.loads(text)["error"])
        self.assertNotIn(KEY, text)

    def test_models_without_key(self):
        code, text = self.request("POST", "/models", json.dumps({"provider": "custom"}))
        self.assertEqual(code, 400)


class BusyProviderTest(unittest.TestCase):
    """Server AI yang penuh: dicoba lagi, lalu dijelaskan tanpa JSON mentah."""
    BUSY = b'[{"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}}]'

    def ask(self, *replies, url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"):
        self.said, self.waits, self.calls = [], [], 0
        queue = list(replies)

        def post(url, payload, headers, timeout=0):
            self.calls += 1
            reply = queue.pop(0)
            if isinstance(reply, Exception):
                raise reply
            if isinstance(reply, int):
                raise urllib.error.HTTPError(url, reply, "x", {}, io.BytesIO(self.BUSY))
            return reply
        with mock.patch.object(agent, "http_post_json", post), mock.patch.object(agent.time, "sleep", self.waits.append):
            return agent.ask_provider(url, {"model": "models/gemini-flash-latest"}, {}, self.said.append)

    def test_tries_again_until_it_answers(self):
        self.assertEqual(self.ask(503, 503, {"ok": 1}), {"ok": 1})
        self.assertEqual(self.waits, list(agent.RETRY_WAITS[:2]))
        self.assertEqual(len(self.said), 2)
        self.assertIn("mencoba lagi", self.said[0])

    def test_gives_up_with_a_readable_reason(self):
        with self.assertRaises(RuntimeError) as c:
            self.ask(503, 503, 503, 503)
        text = str(c.exception)
        self.assertIn("penuh", text)
        self.assertIn("gemini-flash-lite-latest", text)
        self.assertNotIn("{", text)

    def test_other_providers_get_no_gemini_advice(self):
        with self.assertRaises(RuntimeError) as c:
            self.ask(503, 503, 503, 503, url="https://openrouter.ai/api/v1/chat/completions")
        self.assertNotIn("lite", str(c.exception))

    def test_permanent_errors_are_not_repeated(self):
        for code, word in ((400, "high demand"), (401, "ditolak"), (402, "Saldo"), (404, "tidak ditemukan")):
            with self.subTest(code=code), self.assertRaises(RuntimeError) as c:
                self.ask(code)
            self.assertEqual(self.calls, 1)
            self.assertIn(word, str(c.exception))

    def test_slow_failures_do_not_pile_up(self):
        with mock.patch.object(agent.time, "monotonic", side_effect=[0, agent.PATIENCE + 1]), self.assertRaises(RuntimeError) as c:
            self.ask(503, 503)
        self.assertEqual(self.calls, 1)
        self.assertNotIn("4 kali", str(c.exception))

    def test_silence_is_not_repeated(self):
        for problem in (TimeoutError(), urllib.error.URLError(TimeoutError())):
            with self.assertRaises(RuntimeError) as c:
                self.ask(problem)
            self.assertEqual(self.calls, 1)
            self.assertIn("tidak menjawab", str(c.exception))


class RightBrowserTest(unittest.TestCase):
    def test_opening_for_the_user_is_not_reading(self):
        with mock.patch.object(agent.subprocess, "Popen"):
            answer = agent.exec_tool("open_app_or_url", {"target": "https://wiki.archlinux.org"})
        self.assertIn("browser_open", answer)
        self.assertIn("browser_open", agent.TOOL_BY_NAME["open_app_or_url"]["function"]["description"])


class SettingsPageTest(unittest.TestCase):
    def test_page_exists_and_widget_opens_it(self):
        self.assertIn('source: "configGeneral.qml"', (WIDGET / "config/config.qml").read_text())
        main = (WIDGET / "ui/main.qml").read_text()
        self.assertIn('internalAction("configure")', main)
        self.assertRegex(main, r"readonly property string selectedModel")  # selalu mengikuti pengaturan

    def test_key_is_not_a_widget_setting(self):
        """Pengaturan widget ikut tersimpan di repo lewat `chino sync`."""
        text = (WIDGET / "config/main.xml").read_text() + "".join(re.findall(r"cfg_\w+", (WIDGET / "ui/configGeneral.qml").read_text()))
        self.assertNotRegex(text.lower(), r"key|kunci|token")


@unittest.skipUnless(shutil.which("qml6"), "butuh qml6")
class SettingsFlowTest(unittest.TestCase):
    """Halaman pengaturan sungguhan dengan bridge palsu yang menjawab langsung."""
    BRIDGE = """import QtQuick
Item {
    function request(method, path, body, done) {
        const r = root.replies[path]
        root.say(method + " " + path + (body ? " " + JSON.stringify(body) : ""))
        done({ status: r.status || 200, responseText: JSON.stringify(r) })
    }
}"""

    def run_steps(self, steps, provider="ollama"):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(WIDGET / "ui/configGeneral.qml", tmp)
            (Path(tmp) / "Bridge.qml").write_text(self.BRIDGE)
            (Path(tmp) / "uji.qml").write_text("""import QtQuick
Item {
    id: root
    property var replies: ({
        "/provider": { ok: true, openrouter: { filled: true }, custom: { filled: false, base_url: "" } },
        "/health": { ok: true, ollama_models: ["qwen", "gemma"] },
        "/kontrol/browser": { ok: true, browser: "saya", siap: false },
        "/models": { ok: true, models: ["a/satu", "b/dua"] }
    })
    function say(text) { console.log("HASIL " + text) }
    function find(item, test) {
        if (test(item)) return item
        for (const c of item.children) { const f = find(c, test); if (f) return f }
        return null
    }
    readonly property var box: find(page, i => i.editable === true)
    readonly property var key: find(page, i => i.echoMode === TextInput.Password)
    function state() { say([page.model, box.editText, page.note].join(" | ")) }
    ConfigGeneral { id: page; cfg_provider: "%s"; cfg_ollamaModel: "gemma"; cfg_openrouterModel: "b/dua"; cfg_customModel: "c" }
    Component.onCompleted: Qt.callLater(() => { %s; Qt.exit(0) })  // setelah halamannya selesai dimuat
}""" % (provider, "; ".join(steps)))
            (Path(tmp) / "configGeneral.qml").rename(Path(tmp) / "ConfigGeneral.qml")
            env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"}
            r = subprocess.run(["qml6", str(Path(tmp) / "uji.qml")], env=env, capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotRegex(r.stderr, r"(Type|Reference)Error")
        return [line.split("HASIL ", 1)[1] for line in r.stderr.splitlines() if "HASIL " in line]

    def test_chosen_model_survives_loading_and_switching(self):
        out = self.run_steps(["state()", 'page.cfg_provider = "openrouter"', "state()", 'page.cfg_provider = "ollama"', "state()"])
        self.assertEqual([line for line in out if " | " in line],
                         ["gemma | gemma | 2 model tersedia.", "b/dua | b/dua | 2 model tersedia.", "gemma | gemma | 2 model tersedia."])

    def test_model_is_shown_before_a_key_exists(self):
        out = self.run_steps(['page.cfg_provider = "custom"', "state()"])
        self.assertEqual(out[-1], "c | c | Isi kunci, lalu klik Simpan kunci.")

    def test_typed_model_is_kept(self):
        out = self.run_steps(['box.editText = "x/baru"', 'say(page.cfg_openrouterModel + page.cfg_ollamaModel)'], "openrouter")
        self.assertEqual(out[-1], "x/barugemma")

    def test_unknown_model_is_pointed_out(self):
        out = self.run_steps(['page.cfg_openrouterModel = "z/hilang"', "page.loadModels()", "state()"], "openrouter")
        self.assertEqual(out[-1], 'z/hilang | z/hilang | Model "z/hilang" tidak ada di daftar. Pilih yang lain.')

    def test_key_is_sent_once_then_cleared(self):
        out = self.run_steps(["say(page.unsavedChanges)", 'key.text = " kunci123 "', "say(page.unsavedChanges)", "page.saveConfig()",
                              'say("[" + key.text + "]" + page.unsavedChanges)'], "openrouter")
        self.assertEqual([line for line in out if "kontrol" not in line][2:], ["false", "true", 'POST /provider {"provider":"openrouter","key":"kunci123"}',
                                   'POST /models {"provider":"openrouter"}', "[]false"])

    def test_refused_key_stays_for_correction(self):
        out = self.run_steps(['key.text = "x"', 'root.replies = { "/provider": { ok: false, status: 400, error: "Kunci salah" } }',
                              "page.saveConfig()", 'say(key.text + page.note + page.failed)'], "openrouter")
        self.assertEqual(out[-1], "xKunci salahtrue")

    def test_browser_choice(self):
        out = self.run_steps(["say(page.browser + page.browserReady)", 'page.chooseBrowser("ai")'])
        self.assertIn("sayafalse", out)
        self.assertEqual(out[-1], 'POST /kontrol/browser {"browser":"ai"}')

    def test_custom_sends_the_address(self):
        out = self.run_steps(['key.text = "kunci123"', "page.saveConfig()"], "custom")
        self.assertIn('POST /provider {"provider":"custom","key":"kunci123","base_url":"https://generativelanguage.googleapis.com/v1beta/openai"}', out)


if __name__ == "__main__":
    unittest.main()
