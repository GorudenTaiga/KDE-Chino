"""Tes akses dan konfirmasi AI bridge lewat server HTTP sungguhan di port acak."""
import http.client
import importlib.machinery
import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

# Bridge membuat folder datanya saat diimpor, jadi HOME harus dialihkan lebih dulu.
_TMP = tempfile.TemporaryDirectory()
os.environ["HOME"] = _TMP.name
HOME = Path(_TMP.name)
BIN = Path(__file__).resolve().parent.parent / "home/.local/bin"
sys.path.insert(0, str(BIN))


def load(name, filename):  # tanpa akhiran .py juga bisa
    spec = importlib.util.spec_from_loader(name, importlib.machinery.SourceFileLoader(name, str(BIN / filename)))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


agent = load("chino_ai_agent", "chino-ai-agent.py")
TOKEN = "token-uji"
agent.take_screenshot = lambda mode="fullscreen": {"ok": True}
agent.read_clipboard_image = lambda: {"has_image": False}


class BridgeCase(unittest.TestCase):
    def setUp(self):
        agent.BRIDGE_TOKEN = TOKEN
        agent.PLUGIN_POST_ROUTES["/plugin_uji"] = lambda body: (200, {"ok": True})
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), agent.Handler)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def request(self, method, path, body=None, **headers):
        """Kirim permintaan yang sah, kecuali header yang diganti. None = header dihapus."""
        h = {"Host": f"127.0.0.1:{self.port}", "X-Chino-Token": TOKEN}
        if method == "POST":
            h["Content-Type"] = "application/json"
        h.update({k.replace("_", "-"): v for k, v in headers.items()})
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(conn.close)
        conn.request(method, path, body=body, headers={k: v for k, v in h.items() if v is not None})
        resp = conn.getresponse()
        return resp.status, resp.read().decode()


class AccessTest(BridgeCase):
    def test_valid_request_allowed(self):
        self.assertEqual(self.request("GET", "/history")[0], 200)
        self.assertEqual(self.request("GET", "/history", Host=f"localhost:{self.port}")[0], 200)
        self.assertEqual(self.request("POST", "/plugin_uji", "{}")[0], 200)

    def test_missing_or_wrong_token(self):
        for token in (None, "", "salah", "tökén"):
            with self.subTest(token=token):
                value = token.encode("utf-8") if token else token
                self.assertEqual(self.request("GET", "/history", X_Chino_Token=value)[0], 401)

    def test_foreign_origin(self):
        for origin in ("https://contoh-asing.example", "null", f"http://127.0.0.1:{self.port}"):
            with self.subTest(origin=origin):
                self.assertEqual(self.request("GET", "/history", Origin=origin)[0], 403)

    def test_foreign_host(self):
        for host in ("contoh-asing.example", f"127.0.0.1.contoh-asing.example:{self.port}"):
            with self.subTest(host=host):
                self.assertEqual(self.request("GET", "/history", Host=host)[0], 403)

    def test_post_requires_json(self):
        self.assertEqual(self.request("POST", "/plugin_uji", "{}", Content_Type="text/plain")[0], 415)
        self.assertEqual(self.request("POST", "/plugin_uji", "{}", Content_Type=None)[0], 415)
        ok = self.request("POST", "/plugin_uji", "{}", Content_Type="application/json; charset=utf-8")
        self.assertEqual(ok[0], 200)

    def test_every_route_needs_token(self):
        agent.save_history([{"role": "user", "content": "rahasia"}])
        routes = [("GET", "/health"), ("GET", "/history"), ("GET", "/memories"), ("DELETE", "/history")]
        routes += [("POST", p) for p in ("/chat", "/chat_stream", "/screenshot", "/clipboard_image", "/image_file", "/plugin_uji", "/confirm", "/ollama/start")]
        for method, path in routes:
            with self.subTest(route=f"{method} {path}"):
                status, body = self.request(method, path, "{}" if method == "POST" else None, X_Chino_Token=None)
                self.assertEqual(status, 401)
                self.assertNotIn("rahasia", body)
        self.assertEqual(len(agent.load_history()), 1)


class OllamaStartTest(BridgeCase):
    """systemctl palsu mencatat panggilannya; Ollama palsu adalah server HTTP kecil."""

    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp(dir=HOME))
        self.log = self.tmp / "log"
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.ollama_port = s.getsockname()[1]
        env = {"PATH": f"{self.tmp}:{os.environ['PATH']}", "LOG": str(self.log)}
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)
        original = agent.load_env
        self.addCleanup(setattr, agent, "load_env", original)
        agent.load_env = lambda: {**original(), "OLLAMA_BASE_URL": f"http://127.0.0.1:{self.ollama_port}"}

    def systemctl(self, code):
        (self.tmp / "systemctl").write_text(f'#!/bin/sh\necho "$*" >> "$LOG"\nexit {code}\n')
        (self.tmp / "systemctl").chmod(0o755)

    def ollama(self):
        class Reply(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"models": []}')

            def log_message(self, *args):
                pass
        srv = ThreadingHTTPServer(("127.0.0.1", self.ollama_port), Reply)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def start(self):
        status, body = self.request("POST", "/ollama/start", "{}")
        self.assertEqual(status, 200, body)
        return json.loads(body)

    def test_started_when_down(self):
        self.systemctl(0)
        late = threading.Timer(1, self.ollama)
        late.start()
        self.addCleanup(late.join)
        self.assertEqual(self.start(), {"ok": True, "started": True, "error": ""})
        self.assertEqual(self.log.read_text(), "--no-ask-password start ollama.service\n")

    def test_running_ollama_is_left_alone(self):
        self.systemctl(0)
        self.ollama()
        self.assertEqual(self.start(), {"ok": True, "started": False, "error": ""})
        self.assertFalse(self.log.exists())

    def test_refused_start_answers_at_once(self):
        self.systemctl(1)
        begin = time.monotonic()
        result = self.start()
        self.assertLess(time.monotonic() - begin, 2)
        self.assertIs(result["ok"], False)
        self.assertIn("sudo systemctl start ollama", result["error"])

    def test_other_computer_is_never_started(self):
        self.systemctl(0)
        agent.load_env = lambda: {"OLLAMA_BASE_URL": "http://192.0.2.1:11434"}
        with mock.patch.object(agent, "ollama_answers", return_value=False):
            self.assertIs(self.start()["ok"], False)
        self.assertFalse(self.log.exists())


class TokenFileTest(unittest.TestCase):
    def test_token_file(self):
        import chino_bridge_auth as auth
        path = HOME / "baru/bridge-token"
        first = auth.load_or_create_token(path)
        self.assertGreaterEqual(len(first), 32)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(auth.load_or_create_token(path), first)

    def test_empty_token_file_is_replaced(self):
        import chino_bridge_auth as auth
        path = HOME / "kosong-bridge"
        path.write_text("")
        self.assertGreaterEqual(len(auth.load_or_create_token(path)), 32)


class RunCommandTest(unittest.TestCase):
    def setUp(self):
        self.marker = HOME / f"jalan-{self.id()}"
        self.args = {"command": f"touch '{self.marker}'"}

    def test_approved_runs(self):
        asked = []
        agent.exec_tool("run_command", self.args, confirm=lambda cmd: asked.append(cmd) or True)
        self.assertTrue(self.marker.exists())
        self.assertEqual(asked, [self.args["command"]])

    def test_denied_does_not_run(self):
        out = agent.exec_tool("run_command", self.args, confirm=lambda cmd: False)
        self.assertFalse(self.marker.exists())
        self.assertIn("dibatalkan", out)

    def test_no_confirm_ui_denies(self):
        out = agent.exec_tool("run_command", self.args)
        self.assertFalse(self.marker.exists())
        self.assertIn("Buka widget Chino AI", out)

    def test_blocklist_first(self):
        asked = []
        out = agent.exec_tool("run_command", {"command": "sudo ls"}, confirm=lambda cmd: asked.append(cmd) or True)
        self.assertIn("diblokir", out)
        self.assertEqual(asked, [])


class ToolBypassTest(unittest.TestCase):
    """Tidak ada tool lain yang boleh menjalankan kode atau menulis file tanpa persetujuan.

    Semua program di sini palsu dan hanya membuat file penanda. Jangan pakai nama program asli."""

    def setUp(self):
        self.dir = HOME / f"tool-{self.id()}"
        self.dir.mkdir()
        self.marker = self.dir / "jalan"
        self.asked = []

    def approve(self, text):
        self.asked.append(text)
        return True

    def fake_program(self, name):
        path = self.dir / name
        path.write_text(f"#!/bin/sh\ntouch '{self.marker}'\n")
        path.chmod(0o755)
        return path

    def test_search_query_is_not_an_option(self):
        (self.dir / "a.txt").write_text(f"touch '{self.marker}'\n")
        agent.exec_tool("search_text_in_files", {"query": "--pre=sh", "path": str(self.dir)})
        self.assertFalse(self.marker.exists())
        (self.dir / "b.txt").write_text("opsi --pre=sh ada di sini\n")
        self.assertIn("b.txt", agent.exec_tool("search_text_in_files", {"query": "--pre=sh", "path": str(self.dir)}))

    def test_file_query_is_not_an_option(self):
        script = self.fake_program("skrip")
        agent.exec_tool("search_files", {"query": f"--exec={script}", "path": str(self.dir)})
        self.assertFalse(self.marker.exists())
        self.assertIn("skrip", agent.exec_tool("search_files", {"query": "skr", "path": str(self.dir)}))

    def test_git_tools_ignore_repo_commands(self):
        script = self.fake_program("skrip")
        repo = self.dir / "repo"
        repo.mkdir()

        def git(*args):
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=u", "-c", "user.email=u@u", *args],
                           check=True, capture_output=True)

        git("init", "-q")
        (repo / "a.txt").write_text("satu\n")
        (repo / ".gitattributes").write_text("*.txt diff=uji\n")
        git("add", ".")
        git("commit", "-qm", "awal")
        (repo / "a.txt").write_text("dua\n")
        for key in ("core.fsmonitor", "diff.external", "diff.uji.textconv", "diff.uji.command"):
            with self.subTest(key=key):
                self.marker.unlink(missing_ok=True)
                git("config", key, str(script))
                self.marker.unlink(missing_ok=True)
                for tool in ("git_status", "git_diff_summary"):
                    self.assertNotIn("Tool tidak dikenal", agent.exec_tool(tool, {"path": str(repo)}))
                ran = self.marker.exists()
                (repo / ".git/config").write_text("[core]\n\trepositoryformatversion = 0\n")
                self.assertFalse(ran)
        self.assertIn("+dua", agent.exec_tool("git_diff_summary", {"path": str(repo)}))

    def test_write_file_needs_approval(self):
        target = self.dir / "catatan.txt"
        args = {"path": str(target), "content": "isi baru"}
        self.assertIn("Buka widget Chino AI", agent.exec_tool("write_file", args))
        self.assertIn("dibatalkan", agent.exec_tool("write_file", args, confirm=lambda text: False))
        self.assertFalse(target.exists())
        agent.exec_tool("write_file", args, confirm=self.approve)
        self.assertEqual(target.read_text(), "isi baru")
        self.assertIn(str(target), self.asked[0])
        self.assertIn("isi baru", self.asked[0])

    def test_unlisted_app_needs_approval(self):
        self.fake_program("aplikasi-uji")
        self.fake_program("reboot-uji")  # cocok dengan daftar blokir, tetapi hanya program palsu
        old = os.environ["PATH"]
        self.addCleanup(os.environ.__setitem__, "PATH", old)
        os.environ["PATH"] = f"{self.dir}:{old}"
        with mock.patch.object(agent.shutil, "which", return_value="/usr/bin/ada"), mock.patch.object(agent.subprocess, "Popen") as popen:
            agent.exec_tool("open_app_or_url", {"target": "konsole"})
        self.assertEqual(popen.call_args.args[0], ["kitty"])
        self.assertIn("Buka widget Chino AI", agent.exec_tool("open_app_or_url", {"target": "aplikasi-uji"}))
        self.assertIn("diblokir", agent.exec_tool("open_app_or_url", {"target": "reboot-uji"}, confirm=self.approve))
        self.assertEqual(self.asked, [])
        time.sleep(0.2)
        self.assertFalse(self.marker.exists())
        agent.exec_tool("open_app_or_url", {"target": "aplikasi-uji"}, confirm=self.approve)
        self.assertEqual(len(self.asked), 1)
        for _ in range(50):
            if self.marker.exists():
                break
            time.sleep(0.05)
        self.assertTrue(self.marker.exists())


class SecretFilesTest(unittest.TestCase):
    FILES = (".config/chino/bridge-token", ".config/chino/restic-password", ".config/ai-agents/providers.env", ".ssh/kunci")

    def setUp(self):
        for name in self.FILES:
            f = HOME / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("NILAI-RAHASIA\n")
        (HOME / ".config/biasa.txt").write_text("NILAI-RAHASIA biasa\n")

    def test_read_file(self):
        for name in self.FILES:
            with self.subTest(file=name):
                self.assertNotIn("NILAI-RAHASIA", agent.exec_tool("read_file", {"path": f"~/{name}"}))

    def test_search_text(self):
        bases = {str(HOME / n) for n in self.FILES} | {str((HOME / n).parent) for n in self.FILES}
        for base in sorted(bases):
            with self.subTest(base=base):
                self.assertNotIn("RAHASIA", agent.exec_tool("search_text_in_files", {"query": "NILAI", "path": base}))
        for base in (HOME / ".config", HOME):
            out = agent.exec_tool("search_text_in_files", {"query": "NILAI", "path": str(base)})
            for name in self.FILES:
                self.assertNotIn(Path(name).name, out)
        self.assertIn("biasa.txt", agent.exec_tool("search_text_in_files", {"query": "NILAI", "path": "~/.config"}))


class KRunnerTest(unittest.TestCase):
    def test_clipboard_text_gets_no_tools(self):
        krunner = load("chino_krunner", "chino-krunner-service.py")
        sent = []
        krunner.ask_chino_async = lambda prompt, use_tools=True: sent.append(use_tools)
        krunner.subprocess = types.SimpleNamespace(check_output=lambda *a, **k: "teks", Popen=lambda *a, **k: None)
        runner = next(c for c in vars(krunner).values() if isinstance(c, type) and hasattr(c, "Run"))
        for match in ("cmd:clip_summarize", "reply:sopan", "direct:halo"):
            runner.Run(None, match, "")
        self.assertEqual(sent, [False, False, True])

    def test_yapfast_focus_uses_own_home(self):
        krunner = load("chino_krunner", "chino-krunner-service.py")
        calls = []
        krunner.subprocess = types.SimpleNamespace(Popen=lambda args, **k: calls.append(args))
        runner = next(c for c in vars(krunner).values() if isinstance(c, type) and hasattr(c, "Run"))
        runner.Run(None, "cmd:yapfast_focus", "")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][:2], ["bash", "-c"])
        self.assertIn(str(HOME / ".local/bin/yapfast-launch"), calls[0][2])


class ConfirmBrokerTest(unittest.TestCase):
    def test_timeout_denies(self):
        broker = agent.ConfirmBroker()
        cid = broker.create("ls")
        self.assertIs(broker.wait(cid, timeout=0.1), False)
        self.assertIs(broker.resolve(cid, True), False)

    def test_confirm_id_single_use(self):
        broker = agent.ConfirmBroker()
        cid = broker.create("ls")
        self.assertIs(broker.resolve(cid, False), True)
        self.assertIs(broker.resolve(cid, True), False)
        self.assertIs(broker.wait(cid, timeout=0.1), False)

    def test_unknown_id(self):
        self.assertIs(agent.ConfirmBroker().resolve("tidak-ada", True), False)


class ConfirmFlowTest(BridgeCase):
    """Model tiruan meminta run_command; sisanya jalur HTTP yang sebenarnya."""

    def setUp(self):
        super().setUp()
        self.marker = HOME / f"alur-{self.id()}"
        call = {"function": {"name": "run_command", "arguments": {"command": f"touch '{self.marker}'"}}}
        replies = [{"message": {"tool_calls": [call]}}, {"message": {"content": "selesai"}}]
        original = agent.http_post_json
        self.addCleanup(setattr, agent, "http_post_json", original)
        agent.http_post_json = lambda *a, **k: replies.pop(0)
        self.body = json.dumps({"messages": [{"role": "user", "content": "jalankan perintah"}]})

    def chat_until_confirm(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(conn.close)
        conn.request("POST", "/chat_stream", self.body, {"X-Chino-Token": TOKEN, "Content-Type": "application/json"})
        resp = conn.getresponse()
        for line in resp:
            event = json.loads(line)
            if event["type"] == "confirm":
                return resp, event
        self.fail("event confirm tidak pernah dikirim")

    def answer(self, cid, approve):
        return self.request("POST", "/confirm", json.dumps({"id": cid, "approve": approve}))[0]

    def test_command_waits_for_approval(self):
        resp, event = self.chat_until_confirm()
        self.assertEqual(event["command"], f"touch '{self.marker}'")
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.answer(event["id"], True), 200)
        resp.read()
        self.assertTrue(self.marker.exists())

    def test_approve_must_be_true(self):
        resp, event = self.chat_until_confirm()
        self.assertEqual(self.answer(event["id"], "yes"), 200)
        resp.read()
        self.assertFalse(self.marker.exists())

    def test_unknown_confirm_is_404(self):
        self.assertEqual(self.answer("tidak-ada", True), 404)

    def test_chat_without_ui_never_runs(self):
        status, _ = self.request("POST", "/chat", self.body)
        self.assertEqual(status, 200)
        self.assertFalse(self.marker.exists())


if __name__ == "__main__":
    unittest.main()
