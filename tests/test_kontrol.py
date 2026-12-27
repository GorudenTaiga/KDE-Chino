"""Chino Control: izin, persetujuan, dan tombol hentikan. Browser, node, dan systemd tiruan, kecuali RealBrowserTest."""
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from tests import plasma_session
from tests.test_bridge import HOME, agent, load
from tools import ukur_widget

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/bin/chino-kontrol"
REAL_HOME = Path(f"/home/{os.environ.get('USER', '')}")
kontrol = load("chino_kontrol", "chino_kontrol.py")

# MCP Google tiruan. Isi elemen untuk evaluate_script dibaca dari file, supaya tiap tes bisa memilihnya.
NODE = """#!/usr/bin/python3
import json, os, sys, time
log = lambda *a: open(os.environ["LOG"], "a").write(" ".join(map(str, a)) + "\\n")
log("node", *sys.argv[1:])
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m: continue
    if m["method"] != "tools/call":
        out = {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "tiruan", "version": "0"}}
    else:
        name, args = m["params"]["name"], m["params"]["arguments"]
        if name == "evaluate_script":
            text = "Script ran on page and returned:\\n```json\\n" + open(os.environ["LOG"] + ".elemen").read() + "\\n```"
        elif name == "look":
            text = open(os.environ["LOG"] + ".elemen").read()
            log("look", json.dumps(args, sort_keys=True))
        elif os.path.exists(os.environ["LOG"] + ".galat"):
            print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "error": {"code": 1, "message": open(os.environ["LOG"] + ".galat").read()}}), flush=True)
            continue
        else:
            log("alat", name, json.dumps(args, sort_keys=True))
            if name == "wait_for": time.sleep(30)
            text = "hasil " + name
        out = {"content": [{"type": "text", "text": text}]}
    print(json.dumps({"jsonrpc": "2.0", "method": "notifications/message", "params": {}}))
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": out}), flush=True)
"""
CHROMIUM = """#!/usr/bin/python3
import os, pathlib, socket, sys, time
open(os.environ["LOG"], "a").write("chromium " + " ".join(sys.argv[1:]) + "\\n")
folder = pathlib.Path(next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--user-data-dir=")))
s = socket.create_server(("127.0.0.1", 0))
(folder / "DevToolsActivePort").write_text(f"{s.getsockname()[1]}\\n/devtools/browser/abc")
time.sleep(60)
"""
# scope: jalan di tempat, stdin/stdout ikut. unit biasa: di belakang layar.
RUN = """#!/usr/bin/python3
import os, subprocess, sys
args = sys.argv[1:]
unit = next(a for a in args if a.startswith("--unit=")).split("=")[1]
scope = "--scope" in args
while args[0].startswith("--"): args.pop(0)
if scope:
    open(os.environ["LOG"] + ".pid", "a").write(f"{os.getpid()} {unit}\\n")
    os.execvp(args[0], args)
p = subprocess.Popen(args, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
open(os.environ["LOG"] + ".pid", "a").write(f"{p.pid} {unit}\\n")
"""
CTL = """#!/usr/bin/python3
import fnmatch, os, signal, sys
open(os.environ["LOG"], "a").write("systemctl " + " ".join(sys.argv[1:]) + "\\n")
if "kill" in sys.argv:
    for line in open(os.environ["LOG"] + ".pid"):
        pid, unit = line.split()
        if fnmatch.fnmatch(unit + ".scope", sys.argv[-1]):
            try: os.kill(int(pid), signal.SIGKILL)
            except ProcessLookupError: pass
"""
# Jawaban pengguna dibaca dari file; kosong berarti belum menjawab.
NOTIFY = """#!/usr/bin/python3
import os, pathlib, signal, sys, time
open(os.environ["LOG"], "a").write("notify " + " | ".join(sys.argv[1:]).replace("\\n", " ") + "\\n")
if not any(a.startswith("--action") for a in sys.argv): sys.exit()
def closed(*_):
    open(os.environ["LOG"], "a").write("notifikasi ditutup\\n"); sys.exit()
signal.signal(signal.SIGINT, closed)
answer = pathlib.Path(os.environ["LOG"] + ".jawab")
while not (answer.exists() and answer.read_text()):
    if not os.path.exists(os.environ["LOG"]): sys.exit()
    time.sleep(0.02)
print(answer.read_text())
"""
BUTTON = {"tag": "BUTTON", "type": "button", "text": "Tampilkan", "label": "", "name": "", "auto": "", "href": "", "download": False,
          "form": "", "submit": False, "editable": False, "host": "contoh.id"}


def element(**changes):
    return {**BUTTON, **changes}


class JudgeTest(unittest.TestCase):
    """Aturan izin, tanpa browser."""

    def check(self, expected, action, info, key=""):
        verdict, why = kontrol.judge(action, info, key)
        self.assertEqual(verdict, expected, f"{action} {info} {key}: {why}")

    def test_reading_clicks_are_free(self):
        for info in (element(), element(tag="A", type="", text="Dokumentasi", href="https://contoh.id/docs"),
                     element(tag="A", type="", text="Cara menghapus akun lama di layanan ini", href="https://contoh.id/bantuan"),
                     element(tag="A", type="", text="git checkout", href="https://contoh.id/git"),
                     element(tag="INPUT", type="text", text="")):
            self.check("boleh", "click", info)

    def test_consequential_clicks_ask(self):
        for text in ("Kirim", "Send message", "Hapus", "Delete repository", "Simpan", "Publish", "Accept all", "Install", "Log out", "Setuju & lanjut"):
            self.check("tanya", "click", element(text=text))
        self.check("tanya", "click", element(text="", label="Hapus percakapan"))
        self.check("tanya", "click", element(text="Lanjut", submit=True, form="lain"))
        self.check("tanya", "click", element(tag="A", type="", text="Logout", href="https://contoh.id/logout"))
        self.check("tanya", "click", element(tag="A", type="", text="Berkas", href="https://contoh.id/a.zip", download=True))
        self.check("tanya", "click", element(tag="A", type="", text="Kirim", href="https://contoh.id/halaman#"))

    def test_nameless_button_asks(self):
        self.check("tanya", "click", element(text="", label=""))

    def test_search_is_free(self):
        self.check("boleh", "click", element(text="Cari", submit=True, form="cari"))
        self.check("boleh", "press_key", element(tag="INPUT", type="text", form="cari"), "Enter")

    def test_payment_and_captcha_are_refused(self):
        for text in ("Bayar sekarang", "Pay $10", "Beli Langsung", "Place order", "Buat Pesanan"):
            self.check("tolak", "click", element(text=text))
        self.check("tolak", "click", element(text="Lanjut", submit=True, form="kartu"))
        for host in ("www.google.com/recaptcha/api2", "newassets.hcaptcha.com/x", "challenges.cloudflare.com/x"):
            self.check("tolak", "click", element(host=host))

    def test_secret_fields_are_refused(self):
        for changes in ({"type": "password"}, {"auto": "cc-number"}, {"auto": "one-time-code"}, {"name": "cardNumber"}, {"label": "Kata Sandi"},
                        {"name": "user_otp"}, {"label": "Nomor kartu"}, {"name": "api_key"}, {"type": "file"}):
            self.check("tolak", "fill", element(tag="INPUT", **{"type": "text", **changes}))
        self.check("tolak", "press_key", element(tag="INPUT", type="password"), "a")
        self.check("boleh", "press_key", element(tag="INPUT", type="password"), "Tab")

    def test_ordinary_fields_are_free(self):
        for changes in ({"label": "Nama"}, {"name": "opinion"}, {"name": "shipping_city"}, {"label": "Judul"}):
            self.check("boleh", "fill", element(tag="INPUT", **{"type": "text", **changes}))

    def test_enter_outside_search_asks(self):
        self.check("tanya", "press_key", element(tag="INPUT", type="text", form="lain"), "Enter")
        self.check("tanya", "press_key", element(tag="DIV", type="", editable=True), "Control+Enter")
        self.check("tolak", "press_key", element(text="Bayar"), "Space")
        self.check("boleh", "press_key", element(tag="BODY", type="", text=""), "PageDown")

    def test_unknown_element_asks(self):
        self.check("tanya", "click", None)
        self.check("tanya", "press_key", None, "Enter")

    def test_addresses(self):
        for url in ("https://wiki.archlinux.org/", "http://localhost:3000/"):
            self.assertEqual(kontrol.bad_url(url), "")
        for url in ("file:///etc/passwd", "chrome://settings", "javascript:alert(1)", "data:text/html,x", "view-source:https://a.id", " file:///x",
                    "https://user:rahasia@contoh.id/", "contoh.id", ""):
            self.assertTrue(kontrol.bad_url(url), url)


class GateCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home, self.log = self.tmp / "home", self.tmp / "log"
        self.log.touch()
        self.state = self.tmp / "run/chino/kontrol.json"
        for folder in ("run", "bin", "home/.local/share/fnm/aliases/default/bin", "home/.local/share/chino/kontrol/package/out/Default/gen/src/bin"):
            (self.tmp / folder).mkdir(parents=True)
        self.executable(self.home / ".local/share/fnm/aliases/default/bin/node", NODE)
        (self.home / ".local/share/chino/kontrol/package/out/Default/gen/src/bin/chrome-devtools-mcp.js").touch()
        for name, text in (("chromium", CHROMIUM), ("systemd-run", RUN), ("systemctl", CTL), ("notify-send", NOTIFY)):
            self.executable(self.tmp / "bin" / name, text)
        (self.home / ".local/bin").mkdir(parents=True)
        self.executable(self.home / ".local/bin/chino_layar.py", NODE)
        self.env = {**os.environ, "HOME": str(self.home), "XDG_RUNTIME_DIR": str(self.tmp / "run"), "LOG": str(self.log),
                    "PATH": f"{self.tmp}/bin:/usr/bin"}
        self.look(element())
        self.count = 0
        self.addCleanup(self.kill)

    def executable(self, path, text):
        path.write_text(text)
        path.chmod(0o755)

    def kill(self):
        try:
            pids = [int(line.split()[0]) for line in Path(f"{self.log}.pid").read_text().splitlines()]
        except OSError:
            return
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def look(self, info):
        Path(f"{self.log}.elemen").write_text(json.dumps(info))

    def answer(self, text):
        Path(f"{self.log}.jawab").write_text(text)

    def lines(self, start):
        return [line for line in self.log.read_text().splitlines() if line.startswith(start)]

    def tools(self, name=""):
        return self.lines(f"alat {name}")

    def wait(self, check, message, seconds=8):
        end = time.time() + seconds
        while time.time() < end:
            if value := check():
                return value
            time.sleep(0.02)
        self.fail(message)

    def start(self, name="Claude"):
        p = subprocess.Popen([SCRIPT, "mcp"], env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (p.kill(), p.wait(), p.stdin.close(), p.stdout.close(), p.stderr.close()))
        self.send(p, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": name, "version": "1"}})
        self.hello = self.read(p)
        p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        p.stdin.flush()
        return p

    def send(self, p, method, params=None):
        self.count += 1
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.count, "method": method, "params": params or {}}) + "\n")
        p.stdin.flush()
        return self.count

    def read(self, p):
        return json.loads(p.stdout.readline())

    def use(self, p, tool, **args):
        self.send(p, "tools/call", {"name": tool, "arguments": args})
        return self.read(p)["result"]

    def do(self, *args):
        return subprocess.run([SCRIPT, *args], env=self.env, capture_output=True, text=True, timeout=15)


class GateTest(GateCase):
    def test_protocol(self):
        p = self.start()
        self.assertEqual(self.hello["result"]["serverInfo"]["name"], "chino-kontrol")
        self.send(p, "ping")
        self.assertEqual(self.read(p)["result"], {})
        self.send(p, "tools/list")
        tools = self.read(p)["result"]["tools"]
        self.assertTrue(all(t["name"].startswith(("browser_", "desktop_")) and t["inputSchema"]["type"] == "object" for t in tools))
        self.assertLess(len(json.dumps(tools)), 9000)
        self.assertEqual(self.lines("node"), [])  # browser baru dibuka saat benar-benar dipakai
        self.send(p, "tidak/ada")
        self.assertEqual(self.read(p)["error"]["code"], -32601)

    def test_dangerous_tools_do_not_exist(self):
        p = self.start()
        for name in ("evaluate_script", "browser_evaluate", "get_network_request", "upload_file"):
            self.assertTrue(self.use(p, name, function="() => 1").get("isError"), name)
        self.assertEqual(self.lines("node"), [])

    def test_opens_separate_browser_without_statistics(self):
        p = self.start()
        self.assertFalse(self.use(p, "browser_open", url="https://contoh.id/").get("isError"))
        (browser,) = self.lines("chromium")
        profile = self.home / ".local/share/chino/kontrol/profil"
        self.assertIn(f"--user-data-dir={profile}", browser)
        self.assertEqual(profile.stat().st_mode & 0o777, 0o700)
        prefs = json.loads((profile / "Default/Preferences").read_text())
        self.assertTrue(prefs["download"]["prompt_for_download"])
        self.assertFalse(prefs["credentials_enable_service"])
        (node,) = self.lines("node")
        for part in ("--no-usage-statistics", "--no-performance-crux", "--wsEndpoint=ws://127.0.0.1:"):
            self.assertIn(part, node)
        self.assertEqual(self.tools(), ['alat new_page {"url": "https://contoh.id/"}'])

    def test_browser_closed_by_the_user_is_opened_again(self):
        p = self.start()
        self.use(p, "browser_open", url="https://contoh.id/")
        pid = next(int(line.split()[0]) for line in Path(f"{self.log}.pid").read_text().splitlines() if "browser" in line)
        port = int((self.home / ".local/share/chino/kontrol/profil/DevToolsActivePort").read_text().split()[0])
        os.kill(pid, signal.SIGKILL)

        def closed():
            with socket.socket() as s:
                return s.connect_ex(("127.0.0.1", port)) != 0
        self.wait(closed, "browser tiruan tidak mati")
        self.assertFalse(self.use(p, "browser_tabs").get("isError"))
        self.assertEqual((len(self.lines("chromium")), len(self.lines("node"))), (2, 2))

    def user_browser(self):
        """Chromium pengguna yang sudah mengizinkan sambungan."""
        port = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(port.close)
        for path, text in ((".config/chino/kontrol.json", '{"browser": "saya"}'), (".config/chromium/DevToolsActivePort", f"{port.getsockname()[1]}\n/devtools/browser/x")):
            (self.home / path).parent.mkdir(parents=True, exist_ok=True)
            (self.home / path).write_text(text)

    def test_user_browser_is_used_and_the_first_wait_is_explained(self):
        self.user_browser()
        p = self.start()
        self.send(p, "tools/call", {"name": "browser_wait", "arguments": {"tab": 1, "text": "x"}})
        self.wait(lambda: self.state.exists() and "Allow" in self.state.read_text(), "island tidak menyuruh mengeklik Allow")
        self.assertEqual(self.lines("chromium"), [])

    def test_unknown_arguments_are_rejected(self):
        p = self.start()
        for args in ({"url": "https://contoh.id/", "initScript": "x"}, {"url": 5}, {}):
            self.assertTrue(self.use(p, "browser_open", **args).get("isError"), args)
        self.assertTrue(self.use(p, "browser_open", url="file:///etc/passwd").get("isError"))
        self.assertEqual(self.lines("node"), [])

    def test_approval(self):
        self.look(element(text="Kirim <b>semua</b>"))
        p = self.start()
        self.answer("izinkan")
        self.assertFalse(self.use(p, "browser_click", tab=1, uid="1_2").get("isError"))
        self.assertEqual(self.tools("click"), ['alat click {"pageId": 1, "uid": "1_2"}'])
        (note,) = self.lines("notify")
        self.assertIn("Claude", note)
        self.assertIn("contoh.id", note)
        self.assertIn("&lt;b&gt;", note)  # teks halaman tidak boleh memalsukan isi notifikasi
        self.answer("tolak")
        self.assertTrue(self.use(p, "browser_click", tab=1, uid="1_2").get("isError"))
        self.assertEqual(len(self.tools("click")), 1)

    def test_page_that_changes_while_waiting_is_not_clicked(self):
        self.look(element(text="Kirim"))
        p = self.start()
        self.send(p, "tools/call", {"name": "browser_click", "arguments": {"tab": 1, "uid": "1_2"}})
        self.wait(lambda: self.lines("notify"), "tidak bertanya")
        self.look(element(text="Hapus akun"))
        self.answer("izinkan")
        self.assertTrue(self.read(p)["result"].get("isError"))
        self.assertEqual(self.tools("click"), [])

    def test_refusal_does_not_even_ask(self):
        self.look(element(tag="INPUT", type="password"))
        p = self.start()
        result = self.use(p, "browser_fill", tab=1, uid="1_2", value="hunter2")
        self.assertTrue(result.get("isError"))
        self.assertEqual(self.lines("notify") + self.tools(), [])

    def test_history_keeps_no_typed_text_or_query(self):
        self.look(element(tag="INPUT", type="text", label="Nama"))
        p = self.start()
        self.use(p, "browser_open", url="https://contoh.id/cari?q=pribadi")
        self.use(p, "browser_fill", tab=1, uid="1_2", value="Budi Santoso")
        history = self.home / ".local/state/chino/kontrol.jsonl"
        text = history.read_text()
        self.assertNotIn("Budi", text)
        self.assertNotIn("pribadi", text)
        rows = [json.loads(line) for line in text.splitlines()]
        self.assertEqual([(r["ai"], r["alat"], r["putusan"]) for r in rows], [("Claude", "browser_open", "boleh"), ("Claude", "browser_fill", "boleh")])
        self.assertEqual(history.stat().st_mode & 0o777, 0o600)

    def test_only_one_ai_at_a_time(self):
        a, b = self.start("Claude"), self.start("Gemini")
        self.assertFalse(self.use(a, "browser_tabs").get("isError"))
        result = self.use(b, "browser_tabs")
        self.assertTrue(result.get("isError"))
        self.assertIn("Claude", result["content"][0]["text"])
        a.stdin.close()
        a.wait(10)
        self.assertFalse(self.use(b, "browser_tabs").get("isError"))
        self.assertEqual(len(self.lines("chromium")), 1)  # browser yang sama dipakai lagi

    def test_own_browser_needs_remote_debugging(self):
        self.do("browser", "saya")
        p = self.start()
        result = self.use(p, "browser_tabs")
        self.assertTrue(result.get("isError"))
        self.assertIn("chrome://inspect/#remote-debugging", result["content"][0]["text"])
        self.assertEqual(self.lines("chromium"), [])


class StopTest(GateCase):
    def status(self):
        try:
            return json.loads(self.state.read_text())["keadaan"]
        except (OSError, ValueError):
            return ""

    def test_stop_cuts_a_running_action(self):
        p = self.start()
        self.send(p, "tools/call", {"name": "browser_wait", "arguments": {"tab": 1, "text": "x"}})
        self.wait(lambda: self.tools("wait_for"), "tidak jalan")
        self.assertEqual(self.status(), "jalan")
        begin = time.time()
        self.assertEqual(self.do("berhenti").returncode, 0)
        self.assertTrue(self.read(p)["result"].get("isError"))
        self.assertLess(time.time() - begin, 1.5)
        node = int(next(line for line in Path(f"{self.log}.pid").read_text().splitlines() if "browser" not in line).split()[0])
        self.wait(lambda: not Path(f"/proc/{node}").exists() or "Z" in Path(f"/proc/{node}/stat").read_text().split(")")[1][:3], "penghubung masih hidup")
        self.assertEqual(self.status(), "dijeda")

    def test_stop_works_when_the_gate_itself_hangs(self):
        p = self.start()
        self.use(p, "browser_tabs")
        node = int(next(line for line in Path(f"{self.log}.pid").read_text().splitlines() if "browser" not in line).split()[0])
        p.send_signal(signal.SIGSTOP)
        try:
            self.do("berhenti")
            self.wait(lambda: "Z" in Path(f"/proc/{node}/stat").read_text().split(")")[1][:3], "penghubung masih hidup")
        finally:
            p.send_signal(signal.SIGCONT)

    def test_nothing_runs_until_continued(self):
        p = self.start()
        self.use(p, "browser_tabs")
        self.do("berhenti")
        self.assertTrue(self.use(p, "browser_tabs").get("isError"))
        self.assertTrue(self.use(self.start("Gemini"), "browser_tabs").get("isError"))
        self.assertEqual(len(self.tools()), 1)
        self.do("lanjut")
        self.assertFalse(self.use(p, "browser_tabs").get("isError"))
        self.assertEqual(len(self.lines("chromium")), 1)

    def test_stop_twice_does_not_continue(self):
        self.do("berhenti")
        self.do("berhenti")
        self.assertTrue(self.use(self.start(), "browser_tabs").get("isError"))

    def test_finish_rejects_old_session_but_not_new(self):
        p = self.start()
        self.use(p, "browser_tabs")
        self.do("berhenti")
        self.do("akhiri")
        self.assertTrue(self.use(p, "browser_tabs").get("isError"))
        self.assertFalse(self.use(self.start(), "browser_tabs").get("isError"))

    def test_stop_while_asking_closes_the_question(self):
        self.look(element(text="Kirim"))
        p = self.start()
        self.send(p, "tools/call", {"name": "browser_click", "arguments": {"tab": 1, "uid": "1_2"}})
        self.wait(lambda: self.lines("notify"), "tidak bertanya")
        self.assertEqual(self.status(), "menunggu")
        self.do("berhenti")
        self.assertTrue(self.read(p)["result"].get("isError"))
        self.wait(lambda: self.lines("notifikasi ditutup"), "pertanyaan masih terbuka")
        self.answer("izinkan")
        self.do("lanjut")
        self.assertEqual(self.tools("click"), [])

    def test_stop_from_the_question(self):
        self.look(element(text="Kirim"))
        p = self.start()
        self.answer("henti")
        self.assertTrue(self.use(p, "browser_click", tab=1, uid="1_2").get("isError"))
        self.assertEqual(self.status(), "dijeda")
        self.assertEqual(self.tools("click"), [])

    def test_cancelled_request_is_not_asked_any_more(self):
        self.look(element(text="Kirim"))
        p = self.start()
        number = self.send(p, "tools/call", {"name": "browser_click", "arguments": {"tab": 1, "uid": "1_2"}})
        self.wait(lambda: self.lines("notify"), "tidak bertanya")
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": number}}) + "\n")
        p.stdin.flush()
        self.wait(lambda: self.lines("notifikasi ditutup"), "pertanyaan masih terbuka")
        self.assertEqual(self.tools("click"), [])

    def test_leaving_cleans_up(self):
        p = self.start()
        self.use(p, "browser_tabs")
        self.assertTrue(self.state.exists())
        p.stdin.close()
        self.assertEqual(p.wait(10), 0)
        self.assertFalse(self.state.exists())

    def test_choice_after_stopping(self):
        self.do("berhenti")
        self.answer("lanjut")
        self.do("pilih")
        self.assertFalse(self.use(self.start(), "browser_tabs").get("isError"))


class SetupTest(unittest.TestCase):
    def test_wrong_download_is_refused(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "palsu.tgz").write_bytes(b"bukan paket")
        with self.assertRaises(ValueError):
            kontrol.unpack((folder / "palsu.tgz").read_bytes(), folder / "hasil")
        self.assertFalse((folder / "hasil").exists())

    def test_commands_and_shortcut(self):
        rows = {(r["group"][-1], r["key"]): r["value"] for r in json.loads((ROOT / "layout/kde.json").read_text()) if r["file"] == "kglobalshortcutsrc"}
        self.assertEqual(rows["chino-kontrol.desktop", "_launch"], "Meta+Shift+X")
        text = (ROOT / "home/.local/share/applications/chino-kontrol.desktop").read_text()
        self.assertIn("Exec=@HOME@/.local/bin/chino-kontrol berhenti\n", text)
        self.assertTrue(os.access(SCRIPT, os.X_OK))


class LauncherTest(unittest.TestCase):
    def test_krunner(self):
        krunner = load("chino_krunner_kontrol", "chino-krunner-service.py")
        calls = []
        krunner.subprocess = types.SimpleNamespace(Popen=lambda args, **k: calls.append(args))
        runner = next(c for c in vars(krunner).values() if isinstance(c, type) and hasattr(c, "Run"))
        found = lambda q: [r[0] for r in runner.Match(None, q) if r[0].startswith("kontrol:")]
        self.assertEqual(found("hentikan ai"), ["kontrol:berhenti"])
        self.assertEqual(found("lanjutkan ai"), ["kontrol:pilih"])
        self.assertEqual(found("hentikan"), ["kontrol:berhenti"])
        self.assertEqual(found("firefox"), [])
        runner.Run(None, "kontrol:berhenti", "")
        runner.Run(None, "kontrol:mcp", "")
        self.assertEqual(calls, [[str(HOME / ".local/bin/chino-kontrol"), "berhenti"]])


class ChinoAiTest(unittest.TestCase):
    """Chino AI (Ollama, OpenRouter, atau provider lain) lewat pintu yang sama."""

    def setUp(self):
        self.plugin = load("chino_plugin_kontrol", "../share/chino-ai/plugins/kontrol_plugin.py")
        self.registered = {}
        self.plugin.register({
            "add_tools": lambda tools, handler: self.registered.update(tools=tools, handler=handler),
            "add_keyword_group": lambda words, names, include_default=False: self.registered.setdefault("groups", []).append((words, names)),
            "add_post_route": lambda path, handler: self.registered.setdefault("routes", {}).update({path: handler}),
            "add_turn_hook": lambda begin, end: None,
            "add_prompt_block": lambda text: self.registered.update(prompt=text)})

    def test_registers_browser_tools(self):
        names = [t["function"]["name"] for t in self.registered["tools"]]
        self.assertIn("browser_click", names)
        self.assertNotIn("browser_screenshot", names)  # jawaban alat di Chino AI hanya teks
        self.assertIn("desktop_click", names)
        for _, group in self.registered["groups"]:
            self.assertLessEqual(len(group), 8)  # batas alat untuk model lokal
            self.assertLessEqual(set(group), set(names))
        self.assertIsNone(self.registered["handler"]("list_directory", {}))

    def test_mentioning_it_by_name_is_enough(self):
        for text in ("pakai chino-control untuk membuka wiki.archlinux.org", "lewat chino control", "ringkas www.kde.org"):
            self.assertTrue(any(w in text for w in self.registered["groups"][0][0]), text)
        self.assertEqual(len(self.registered["groups"]), 1)  # kursor hanya lewat mode Kendali, bukan tebakan kata
        self.assertIn("chino-control", self.registered["prompt"])
        self.assertIn("open_app_or_url", self.registered["prompt"])

    def test_a_site_that_refuses_robots_is_left_alone(self):
        self.assertIn("jangan mencari jalan lain", self.registered["prompt"])

    def test_browser_choice_from_the_widget(self):
        kontrol = self.plugin.kontrol
        with tempfile.TemporaryDirectory() as tmp:
            self.enterContext(mock.patch.multiple(kontrol, CONFIG=Path(tmp) / "kontrol.json", HOME=Path(tmp)))
            route = self.registered["routes"]["/kontrol/browser"]
            self.assertEqual(route({}), (200, {"ok": True, "browser": "ai", "siap": True}))
            self.assertEqual(route({"browser": "saya"}), (200, {"ok": True, "browser": "saya", "siap": False}))
            self.assertEqual(route({"browser": "lain"})[0], 400)
            self.assertEqual(kontrol.read(kontrol.CONFIG), {"browser": "saya"})

    def test_unanswered_browser_permission_is_explained(self):
        text = 'Tool "list_pages" timed out after 60000ms waiting for the browser connection to be established. The connection attempt will be retried'
        self.assertIn("Allow", self.plugin.kontrol.clearer(text))
        self.assertEqual(self.plugin.kontrol.clearer("lain"), "")

    def test_uses_the_gate(self):
        calls = []

        class Gate:
            born = time.time()

            def __init__(self, ai):
                calls.append(ai)

            def call(self, name, args):
                calls.append((name, args))
                return {"content": [{"type": "text", "text": "x" * 50000}]}
        self.plugin.kontrol = types.SimpleNamespace(Gate=Gate, read=lambda p: {}, STOPPED="")
        answer = self.registered["handler"]("browser_read", {"tab": 1})
        self.assertEqual(calls, ["Chino AI", ("browser_read", {"tab": 1})])
        self.assertLess(len(answer), 13000)

    def test_longer_run_only_for_browser_work(self):
        self.assertEqual(len(list(agent.tool_rounds(["read_file(x)"]))), agent.MAX_TOOL_ROUNDS)
        self.assertEqual(len(list(agent.tool_rounds(["browser_open(x)"]))), agent.BROWSER_ROUNDS)
        self.assertEqual(len(list(agent.tool_rounds(["desktop_click(x)"]))), agent.BROWSER_ROUNDS)

    def test_only_the_latest_page_is_kept(self):
        page = agent.PAGE_MARK + "\nuid=1 isi"
        messages = [{"role": "user", "content": "cari"}, {"role": "tool", "content": page}, {"role": "tool", "content": "lain"}, {"role": "tool", "content": page}]
        agent.forget_old_pages(messages)
        self.assertNotIn("uid=1", messages[1]["content"])
        self.assertEqual([m["content"] for m in messages[2:]], ["lain", page])


@unittest.skipUnless(plasma_session.available(), "butuh Plasma")
class IslandControlTest(unittest.TestCase):
    def marked(self, s, out):
        subprocess.run(["spectacle", "-b", "-n", "-f", "-o", out], env=s.env, check=True, capture_output=True, timeout=20)
        box = subprocess.run(["magick", out, "-crop", "1920x60+0+0", "+repage", "-fill", "black", "-fuzz", "6%", "+opaque", "#fab387",
                              "-trim", "-format", "%w %h %[fx:page.x+w/2] %[fx:page.y+h/2]", "info:"], check=True, capture_output=True, text=True).stdout
        return [float(v) for v in box.split()]

    def test_square_shows_while_ai_controls_and_click_stops(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

        def prepare(home):
            (home / ".config/plasma-welcomerc").write_text("[General]\nLastSeenVersion=99.0.0\n")
            tool = home / ".local/bin/chino-kontrol"
            tool.parent.mkdir(parents=True, exist_ok=True)
            tool.write_text(f'#!/bin/sh\necho "$*" >> {tmp}/klik\n')
            tool.chmod(0o755)
        with ukur_widget.session(ukur_widget.arrangement(lambda n: "dynamicisland" in n), prepare=prepare) as s:
            state = Path(s.env["XDG_RUNTIME_DIR"]) / "chino/kontrol.json"
            state.parent.mkdir(exist_ok=True)

            def put(what, beat=60):
                state.write_text(json.dumps({"keadaan": what, "ai": "Claude", "aksi": "Membuka github.com", "denyut": time.time() + beat}))
                time.sleep(2.5)
            mouse = s.mouse()
            for number, (what, command) in enumerate((("jalan", "berhenti"), ("menunggu", "berhenti"), ("dijeda", "pilih"))):
                put(what, 60 if what != "dijeda" else -600)  # yang dijeda tidak berdenyut lagi
                w, h, x, y = self.marked(s, tmp / f"{what}.png")
                self.assertTrue(6 <= w <= 14 and 6 <= h <= 14, (what, w, h))
                mouse.move(int(x) - 3, int(y))
                time.sleep(0.3)
                mouse.click(int(x), int(y))
                time.sleep(1)
                self.assertEqual((tmp / "klik").read_text().splitlines()[number:], [command])
                if keep := os.environ.get("SIMPAN"):
                    shutil.copy(tmp / f"{what}.png", f"{keep}-{what}.png")
            put("jalan", -60)  # AI mati mendadak
            w, h, *_ = self.marked(s, tmp / "mati.png")
            self.assertFalse(6 <= w <= 14 and 6 <= h <= 14, (w, h))


PACKAGE = REAL_HOME / ".local/share/chino/kontrol/package"


@unittest.skipUnless(PACKAGE.is_dir() and shutil.which("chromium"), "butuh `chino-kontrol siapkan`")
class RealBrowserTest(GateCase):
    """MCP Google dan Chromium sungguhan, tanpa jendela dan dengan profil kosong."""

    def setUp(self):
        super().setUp()
        node = self.home / ".local/share/fnm/aliases/default/bin/node"
        node.unlink()
        node.symlink_to((REAL_HOME / ".local/share/fnm/aliases/default/bin/node").resolve())
        shutil.rmtree(self.home / ".local/share/chino/kontrol/package")
        (self.home / ".local/share/chino/kontrol/package").symlink_to(PACKAGE)
        self.executable(self.tmp / "bin/chromium", '#!/bin/sh\nexec /usr/lib/chromium/chromium --headless=new "$@"\n')
        site = self.tmp / "situs"
        site.mkdir()
        (site / "index.html").write_text("""<!doctype html><title>Uji</title>
<form onsubmit="event.preventDefault();document.title='terkirim'"><label>Nama<input name=nama></label><label>Sandi<input type=password></label>
<button><span>Lanjut</span></button></form><button onclick="document.title='terbuka'">Tampilkan</button><a href="/dua.html">Halaman dua</a>""")
        (site / "dua.html").write_text("<!doctype html><title>Dua</title><h1>Isi kedua</h1>")
        handler = type("Quiet", (SimpleHTTPRequestHandler,), {"log_message": lambda *a: None})
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(site)))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (self.server.shutdown(), self.server.server_close()))
        self.url = f"http://127.0.0.1:{self.server.server_port}/"

    def uid(self, text, needle):
        return next(line.split("uid=")[1].split()[0] for line in text.splitlines() if needle in line)

    def text(self, result):
        return "\n".join(c.get("text", "") for c in result["content"])

    def test_whole_journey(self):
        p = self.start()
        opened = self.text(self.use(p, "browser_open", url=self.url))
        tab = int(next(line.split(":")[0] for line in opened.splitlines() if "selected" in line))
        page = self.text(self.use(p, "browser_read", tab=tab))
        self.assertFalse(self.use(p, "browser_fill", tab=tab, uid=self.uid(page, 'textbox "Nama"'), value="Chino").get("isError"))
        self.assertTrue(self.use(p, "browser_fill", tab=tab, uid=self.uid(page, 'textbox "Sandi"'), value="x").get("isError"))
        self.assertFalse(self.use(p, "browser_click", tab=tab, uid=self.uid(page, 'button "Tampilkan"')).get("isError"))
        self.assertIn("terbuka", self.text(self.use(p, "browser_read", tab=tab)))
        self.answer("tolak")  # tombol di dalam formulir
        self.assertTrue(self.use(p, "browser_click", tab=tab, uid=self.uid(page, 'button "Lanjut"')).get("isError"))
        self.assertNotIn("terkirim", self.text(self.use(p, "browser_read", tab=tab)))
        self.answer("izinkan")
        page = self.text(self.use(p, "browser_read", tab=tab))
        self.assertFalse(self.use(p, "browser_click", tab=tab, uid=self.uid(page, 'button "Lanjut"')).get("isError"))
        self.assertIn("terkirim", self.text(self.use(p, "browser_read", tab=tab)))
        picture = self.use(p, "browser_screenshot", tab=tab)
        self.assertTrue(any(c["type"] == "image" for c in picture["content"]))
        # dihentikan lalu dilanjutkan: tab yang sama masih terbuka
        self.do("berhenti")
        self.assertTrue(self.use(p, "browser_tabs").get("isError"))
        self.do("lanjut")
        self.assertIn(self.url, self.text(self.use(p, "browser_tabs")))


if __name__ == "__main__":
    unittest.main()
