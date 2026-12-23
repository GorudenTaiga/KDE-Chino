"""Tes akses dan konfirmasi AI bridge lewat server HTTP sungguhan di port acak."""
import http.client
import importlib.util
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

# Bridge membuat folder datanya saat diimpor, jadi HOME harus dialihkan lebih dulu.
_TMP = tempfile.TemporaryDirectory()
os.environ["HOME"] = _TMP.name
HOME = Path(_TMP.name)
BIN = Path(__file__).resolve().parent.parent / "bin"
sys.path.insert(0, str(BIN))


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, BIN / filename)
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
        routes += [("POST", p) for p in ("/chat", "/chat_stream", "/screenshot", "/clipboard_image", "/image_file", "/plugin_uji")]
        for method, path in routes:
            with self.subTest(route=f"{method} {path}"):
                status, body = self.request(method, path, "{}" if method == "POST" else None, X_Chino_Token=None)
                self.assertEqual(status, 401)
                self.assertNotIn("rahasia", body)
        self.assertEqual(len(agent.load_history()), 1)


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


if __name__ == "__main__":
    unittest.main()
