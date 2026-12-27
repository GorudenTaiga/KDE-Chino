#!/usr/bin/python3
"""Tangan dan mata Chino Control di desktop: menggerakkan kursor, mengetik, dan membaca isi jendela.

Hanya dijalankan oleh chino_kontrol.py, yang memutuskan apa yang boleh. Kursor dan keyboard lewat izin resmi KDE
(portal RemoteDesktop), isi jendela lewat AT-SPI, letak jendela lewat KWin. Kalau proses ini mati, izinnya ikut berakhir.
"""
import json
import math
import os
import re
import select
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

import dbus
import dbus.service
import gi
from dbus.mainloop.glib import DBusGMainLoop

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, Gio, GLib

import chino_kontrol as kontrol

APP_ID = "chino-layar"  # nama yang tampil di kotak izin KDE
SLACK = 25  # piksel; senggolan kecil bukan tanda pengguna mengambil alih
PERMIT_TIME, STEP = 60, 0.012
IDLE = 15  # detik; sesudah jeda sepanjang ini mouse dianggap sudah kembali ke pengguna
LEFT, RIGHT = 0x110, 0x111
KEYS = {"enter": 0xFF0D, "return": 0xFF0D, "tab": 0xFF09, "escape": 0xFF1B, "esc": 0xFF1B, "backspace": 0xFF08, "delete": 0xFFFF, "space": 0x20,
        "home": 0xFF50, "end": 0xFF57, "left": 0xFF51, "up": 0xFF52, "right": 0xFF53, "down": 0xFF54, "pageup": 0xFF55, "page_up": 0xFF55,
        "pagedown": 0xFF56, "page_down": 0xFF56, "insert": 0xFF63, **{f"f{n}": 0xFFBD + n for n in range(1, 13)}}
HELD = {"ctrl": 0xFFE3, "control": 0xFFE3, "shift": 0xFFE1, "alt": 0xFFE9}
HOLLOW = {"filler", "panel", "split pane", "layered pane", "separator", "tool bar", "scroll pane", "viewport", "section", "redundant object", "unknown",
          "scroll bar", "root pane", "glass pane", "grouping", "application", "list", "table", "tree", "menu bar", "status bar", "page tab list"}
S, ROW = Atspi.StateType, {"list item", "tree item", "table cell"}


class Problem(Exception):
    pass


class Desktop:
    def __init__(self) -> None:
        DBusGMainLoop(set_as_default=True)
        self.bus, self.loop = dbus.SessionBus(), GLib.MainContext.default()
        self.heard = self.session = self.expected = self.looked = None
        self.portal = self.remote = None
        self.rested = 0.0  # kapan alat terakhir selesai
        self.things, self.count, self.numbers = {}, 0, {}
        self.ear = Ear(self)
        self.reading, self.menus = False, []

    def until(self, check, seconds: float):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            while self.loop.pending():
                self.loop.iteration(False)
            if (value := check()) is not None:
                return value
            time.sleep(0.003)
        return None

    def requests(self):
        """Permintaan dari chino_kontrol. Selama menunggu, pengumuman menu dan pencabutan izin tetap diterima."""
        got = b""
        while True:
            while b"\n" in got:
                line, _, got = got.partition(b"\n")
                yield line
            if select.select([sys.stdin], [], [], 0.5)[0]:
                if not (more := os.read(sys.stdin.fileno(), 65536)):
                    return
                got += more
            while self.loop.pending():
                self.loop.iteration(False)

    # KWin: letak jendela dan kursor

    def kwin(self, script: str):
        name, self.heard = f"chino-layar-{os.getpid()}", None
        with tempfile.NamedTemporaryFile("w", suffix=".js") as f:
            f.write(f'const say = x => callDBus("{self.bus.get_unique_name()}", "/layar", "local.chino.Layar", "Hear", JSON.stringify(x));\n{script}')
            f.flush()
            scripting = dbus.Interface(self.bus.get_object("org.kde.KWin", "/Scripting", introspect=False), "org.kde.kwin.Scripting")
            number = scripting.loadScript(f.name, name)
            try:
                dbus.Interface(self.bus.get_object("org.kde.KWin", f"/Scripting/Script{number}", introspect=False), "org.kde.kwin.Script").run()
                answer = self.until(lambda: self.heard, 3)
            finally:
                scripting.unloadScript(name)
        if answer is None:
            raise Problem("KWin tidak menjawab.")
        return answer

    def scene(self) -> dict:
        """Kursor, layar, dan jendela dari yang paling bawah."""
        return self.kwin("""const box = r => [r.x, r.y, r.width, r.height];
const here = w => !w.minimized && !w.hidden && (w.onAllDesktops || w.desktops.length === 0 || w.desktops.some(d => d === workspace.currentDesktop));
say({kursor: [workspace.cursorPos.x, workspace.cursorPos.y], layar: workspace.screens.map(s => box(s.geometry)),
  jendela: workspace.stackingOrder.filter(w => !w.desktopWindow).map(w => ({id: String(w.internalId), judul: w.caption, pid: w.pid, app: String(w.resourceClass),
    biasa: w.normalWindow || w.dialog, popup: w.popupWindow, aktif: w.active, tampak: here(w), isi: box(w.clientGeometry), luar: box(w.frameGeometry)}))})""")

    def window(self, scene: dict, wid: str) -> dict:
        found = next((w for w in scene["jendela"] if w["id"] == wid), None)
        if not found:
            raise Problem("Jendelanya sudah ditutup. Lihat desktop_windows lagi.")
        return found

    def raise_window(self, wid: str) -> dict:
        scene = self.scene()
        if not self.window(scene, wid)["aktif"]:
            self.kwin(f"""const w = workspace.stackingOrder.find(w => String(w.internalId) === {json.dumps(wid)});
if (w) {{ w.minimized = false; workspace.activeWindow = w; }} say(1)""")
            time.sleep(0.25)
            scene = self.scene()
        return scene

    # AT-SPI: isi jendela

    def start_reading(self) -> None:
        if self.reading:
            return
        status = dbus.Interface(self.bus.get_object("org.a11y.Bus", "/org/a11y/bus"), "org.freedesktop.DBus.Properties")
        if not status.Get("org.a11y.Status", "IsEnabled"):
            kontrol.READABLE.parent.mkdir(parents=True, exist_ok=True)
            kontrol.READABLE.touch()
            status.Set("org.a11y.Status", "IsEnabled", dbus.Boolean(True, variant_level=1))
            time.sleep(1.5)  # aplikasi yang sudah terbuka perlu waktu untuk mendaftar
        Atspi.init()
        Atspi.set_timeout(1000, 3000)
        # Menu yang muncul tidak masuk daftar jendela aplikasinya, tetapi kemunculannya diumumkan.
        self.listener = Atspi.EventListener.new(self.appeared)
        self.listener.register("object:state-changed:showing")
        self.reading = True

    def appeared(self, event) -> None:
        try:
            if event.detail1 and event.source.get_role_name() not in ("frame", "dialog", "tool tip"):
                parent = event.source.get_parent()
                if parent and parent.get_role_name() == "application":
                    self.menus.append(event.source)
        except GLib.Error:
            pass

    def open_menus(self, pid: int) -> list:
        self.until(lambda: None, 0.05)
        still = []
        for menu in self.menus:
            try:
                if menu.get_state_set().contains(S.SHOWING) and menu not in still:
                    still.append(menu)
            except GLib.Error:
                pass
        self.menus = still
        return [menu for menu in still if menu.get_process_id() == pid]

    def tree(self, window: dict):
        """Elemen teratas milik jendela KWin itu."""
        self.start_reading()
        desktop, tops = Atspi.get_desktop(0), []
        for i in range(desktop.get_child_count()):
            app = desktop.get_child_at_index(i)
            if app and app.get_process_id() == window["pid"]:
                tops += [app.get_child_at_index(n) for n in range(app.get_child_count())]
        tops = [t for t in tops if t]
        same = [t for t in tops if t.get_name() == window["judul"]] or [t for t in tops if near(extents(t)[2:], window["isi"][2:])]
        if not same:
            raise Problem("Aplikasi ini tidak menyediakan daftar tombolnya, jadi tidak bisa dikendalikan dengan cara ini.")
        return same[0]

    def read(self, number: int) -> str:
        scene = self.scene()
        window = self.window(scene, self.numbers.get(number, ""))
        top = self.tree(window)
        popups = [w for w in scene["jendela"] if w["popup"] and w["pid"] == window["pid"]]
        self.things, lines, end = {}, [], time.monotonic() + 6

        def walk(node, place, clip):
            if node is None or len(lines) > 600 or time.monotonic() > end:
                return
            states = node.get_state_set()
            if not states.contains(S.SHOWING):
                return
            role, name, box = node.get_role_name(), (node.get_name() or "").strip(), extents(node)
            if role in ("popup menu", "menu", "window", "combo box", "list", "tool tip") and (own := next((p for p in popups if near(p["isi"][2:], box[2:])), None)):
                place, clip = {"wid": own["id"], "x": own["isi"][0] - box[0], "y": own["isi"][1] - box[1]}, box
            seen = overlap(box, clip)
            useful = states.contains(S.EDITABLE) or (name if role in HOLLOW else name or role not in ("label", "image", "icon", "frame", "dialog"))
            if seen and useful and node is not top:
                self.count += 1
                uid = f"d{self.count}"
                self.things[uid] = {"node": node, "role": role, "name": name, "wid": window["id"], "place": place, "clip": clip}
                lines.append(f'uid={uid} {role}{f" {json.dumps(short(name, 120), ensure_ascii=False)}" if name else ""}{marks(node, states, role)}')
            for i in range(min(node.get_child_count(), 250)):
                walk(node.get_child_at_index(i), place, clip)
        box = extents(top)
        if not near(box[2:], window["isi"][2:]):
            raise Problem("Letak tombol di jendela ini tidak bisa dipastikan, jadi tidak aman untuk diklik.")
        for menu in reversed(self.open_menus(window["pid"])):
            if own := next((p for p in popups if near(p["isi"][2:], extents(menu)[2:])), None):
                lines.append("Menu yang sedang terbuka:")
                walk(menu, {"wid": own["id"], "x": own["isi"][0] - extents(menu)[0], "y": own["isi"][1] - extents(menu)[1]}, extents(menu))
                lines.append("Jendelanya:")
        walk(top, {"wid": window["id"], "x": window["isi"][0] - box[0], "y": window["isi"][1] - box[1]}, box)
        if not lines:
            raise Problem("Jendela ini tidak menyediakan daftar tombolnya.")
        cut = "\n(dipotong; terlalu banyak elemen)" if len(lines) > 600 else ""
        return f'## Latest page snapshot\nJendela {number}: {window["judul"]} ({window["app"]})\n' + "\n".join(lines) + cut

    def thing(self, uid: str) -> dict:
        found = self.things.get(uid)
        try:
            if found and found["node"].get_role_name() == found["role"] and (found["node"].get_name() or "").strip() == found["name"] \
                    and found["node"].get_state_set().contains(S.SHOWING):
                return found
        except GLib.Error:
            pass
        raise Problem("Elemen itu sudah berubah atau hilang. Pakai desktop_read lagi.")

    def focused(self, scene: dict):
        """Jendela aktif dan elemen yang sedang menerima ketikan."""
        window = next((w for w in scene["jendela"] if w["aktif"]), None)
        if not window:
            raise Problem("Tidak ada jendela yang aktif.")
        if kontrol.judge_desktop("read", {"app": window["app"]})[0] == "tolak":
            return window, None
        best, end = None, time.monotonic() + 3

        def walk(node):
            nonlocal best
            if node is None or time.monotonic() > end or not node.get_state_set().contains(S.SHOWING):
                return
            if node.get_state_set().contains(S.FOCUSED):
                best = node  # yang paling dalam
            for i in range(min(node.get_child_count(), 250)):
                walk(node.get_child_at_index(i))
        for start in (self.tree(window), *self.open_menus(window["pid"])):
            walk(start)
        return window, best

    def look(self, args: dict) -> dict:
        """Keterangan untuk aturan izin. Isi kolom tidak ikut."""
        if args.get("segar"):
            self.expected = None
        scene = self.scene()
        if "jendela" in args:
            window, node = self.window(scene, self.numbers.get(args["jendela"], "")), None
        elif "uid" in args:
            found = self.thing(args["uid"])
            window, node = self.window(scene, found["wid"]), found["node"]
        else:
            window, node = self.focused(scene)
        self.looked = window["id"]
        about = {"app": window["app"], "title": window["judul"], "role": "", "name": "", "password": False, "editable": False, "multi": False}
        if node is not None:
            states, label = node.get_state_set(), (node.get_name() or "").strip()
            role = node.get_role_name()
            editable = states.contains(S.EDITABLE) or role == "password text"
            if editable:
                label = " ".join(filter(None, (label, node.get_description() or "", labelled(node))))
            about.update(role=role, name=short(label, 200), password=role == "password text", editable=editable, multi=document(node))
        return about

    # Portal: kursor dan keyboard

    def ask(self, call, *args, options=None, seconds=10):
        token = f"chino{time.monotonic_ns()}"
        path = f"/org/freedesktop/portal/desktop/request/{self.bus.get_unique_name()[1:].replace('.', '_')}/{token}"
        got = []
        match = self.bus.add_signal_receiver(lambda code, result: got.append((int(code), result)), "Response", "org.freedesktop.portal.Request", path=path)
        try:
            call(*args, dbus.Dictionary({"handle_token": token, **(options or {})}, signature="sv"))
            return self.until(lambda: got[0] if got else None, seconds) or (-1, {})
        finally:
            match.remove()

    def permit(self) -> None:
        if self.session:
            return
        self.portal = self.bus.get_object("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")
        try:
            dbus.Interface(self.portal, "org.freedesktop.host.portal.Registry").Register(APP_ID, dbus.Dictionary({}, signature="sv"))
        except dbus.DBusException:
            pass  # hanya memengaruhi nama yang tampil
        self.remote = dbus.Interface(self.portal, "org.freedesktop.portal.RemoteDesktop")
        code, result = self.ask(self.remote.CreateSession, options={"session_handle_token": f"chino{os.getpid()}"})
        if code:
            raise Problem("KDE tidak bisa memulai kendali desktop.")
        session = dbus.ObjectPath(str(result["session_handle"]))
        self.ask(self.remote.SelectDevices, session, options={"types": dbus.UInt32(3)})
        code, _ = self.ask(self.remote.Start, session, "", seconds=PERMIT_TIME)
        if code:
            dbus.Interface(self.bus.get_object("org.freedesktop.portal.Desktop", session), "org.freedesktop.portal.Session").Close()
            raise Problem("Pengguna menolak kotak izin KDE." if code == 1 else "Pengguna belum menyetujui kotak izin KDE. Minta pengguna mengeklik Allow, lalu coba lagi.")
        self.bus.add_signal_receiver(self.closed, "Closed", "org.freedesktop.portal.Session", path=session)
        self.session, self.expected = session, None  # pengguna baru saja memakai mouse untuk menyetujui
        time.sleep(0.6)

    def closed(self, *_):
        self.session = None

    def emit(self, method: str, *args) -> None:
        while self.loop.pending():
            self.loop.iteration(False)
        if not self.session:
            raise Problem("Izin kendali desktop sudah dicabut pengguna.")
        getattr(self.remote, method)(self.session, dbus.Dictionary({}, signature="sv"), *args)

    def guard(self) -> tuple:
        """Berhenti kalau kursor tidak di tempat AI meninggalkannya."""
        now = self.scene()["kursor"]
        if time.monotonic() - self.rested > IDLE:
            self.expected = None  # perintah baru: pengguna tadi memakai mouse untuk menulisnya
        self.rested = time.monotonic()
        if self.expected and math.dist(now, self.expected) > SLACK:
            raise Problem(kontrol.MOVED)
        return now

    def glide(self, x: float, y: float) -> None:
        screens = self.scene()["layar"]
        now = start = self.guard()
        steps = max(8, min(30, int(math.dist(start, (x, y)) / 40) + 8))
        trail = [start]
        for i in range(1, steps + 1):
            part = i / steps
            part = part * part * (3 - 2 * part)  # pelan di awal dan akhir
            goal = inside(screens, start[0] + (x - start[0]) * part, start[1] + (y - start[1]) * part)
            self.emit("NotifyPointerMotion", float(goal[0] - now[0]), float(goal[1] - now[1]))
            now = goal
            trail.append(goal)
            time.sleep(STEP)
            if i % 6 == 0:
                real = self.scene()["kursor"]
                if min(math.dist(real, old) for old in trail) > SLACK:
                    raise Problem(kontrol.MOVED)
        end = time.monotonic() + 0.5
        while math.dist(real := self.scene()["kursor"], now) > 3:
            if time.monotonic() > end:
                if math.dist(real, now) > SLACK:
                    raise Problem(kontrol.MOVED)
                self.emit("NotifyPointerMotion", float(now[0] - real[0]), float(now[1] - real[1]))
                time.sleep(0.05)
                break
            time.sleep(0.02)
        self.expected = now

    def aim(self, uid: str) -> dict:
        """Kursor sampai di atas elemen, dan jendela teratas di titik itu memang jendelanya."""
        found = self.thing(uid)
        self.permit()
        self.guard()
        scene = self.raise_window(found["wid"])
        place = found["place"]
        if place["wid"] == found["wid"]:  # jendelanya bisa sudah digeser sejak dibaca
            window, top = self.window(scene, found["wid"]), found["clip"]
            place = {**place, "x": window["isi"][0] - top[0], "y": window["isi"][1] - top[1]}
        seen = overlap(extents(found["node"]), found["clip"])
        if not seen:
            raise Problem("Elemen itu di luar tampilan. Gulir dulu, lalu desktop_read lagi.")
        x, y, w, h = seen
        # Baris daftar bisa memuat judul kelompok di atasnya; barisnya sendiri selalu di bawah.
        spot = (place["x"] + x + w / 2, place["y"] + (y + h - min(h / 2, 14) if found["role"] in ROW else y + h / 2))
        self.glide(*spot)
        self.check_top(spot, place["wid"])
        return found

    def check_top(self, spot: tuple, wid: str) -> None:
        over = [w for w in self.scene()["jendela"] if w["tampak"] and contains(w["luar"], spot)]
        if not over or over[-1]["id"] != wid:
            raise Problem(f'Titik itu tertutup jendela lain{f" ({over[-1]["app"]})" if over else ""}. Baca lagi, atau minta pengguna menggesernya.')

    def press(self, button: int, times: int = 1) -> None:
        for _ in range(times):
            for state in (1, 0):
                self.emit("NotifyPointerButton", dbus.Int32(button), dbus.UInt32(state))
                time.sleep(0.03)

    def stroke(self, code: int, held=(), pause: float = 0.012) -> None:
        for sym in held:
            self.emit("NotifyKeyboardKeysym", dbus.Int32(sym), dbus.UInt32(1))
        try:
            for state in (1, 0):
                self.emit("NotifyKeyboardKeysym", dbus.Int32(code), dbus.UInt32(state))
                time.sleep(pause)
        finally:
            for sym in reversed(held):
                self.emit("NotifyKeyboardKeysym", dbus.Int32(sym), dbus.UInt32(0))

    def still_active(self) -> None:
        now = self.guard()
        self.expected = self.expected or now
        if not next((w["aktif"] for w in self.scene()["jendela"] if w["id"] == self.looked), False):
            raise Problem("Jendela lain tiba-tiba aktif, jadi pengetikan dihentikan. Baca lagi.")

    # Alat

    def do_windows(self, args: dict) -> str:
        if time.monotonic() - self.rested > 3:
            self.expected = None  # awal sebuah pekerjaan, bukan di sela-selanya
        return self.listing()

    def listing(self) -> str:
        lines, old = [], {wid: number for number, wid in self.numbers.items()}
        for window in reversed([w for w in self.scene()["jendela"] if w["biasa"] and w["judul"]]):
            number = old.get(window["id"]) or max(self.numbers, default=0) + 1
            self.numbers[number] = window["id"]
            lines.append(f'{number}: {short(window["judul"], 100)} ({window["app"]}){" [aktif]" if window["aktif"] else ""}{"" if window["tampak"] else " [tidak tampak]"}')
        return "## Jendela\n" + ("\n".join(lines) or "(tidak ada)")

    def moved_on(self, wid: str) -> str:
        """Daftar jendela, kalau tindakan tadi membuat jendela lain aktif, misalnya kotak dialog."""
        active = next((w["id"] for w in self.scene()["jendela"] if w["aktif"]), wid)
        return "" if active == wid else "\n" + self.listing()

    def do_look(self, args: dict) -> str:
        return json.dumps(self.look(args), ensure_ascii=False)

    def do_read(self, args: dict) -> str:
        return self.read(args["jendela"])

    def do_click(self, args: dict) -> str:
        found = self.aim(args["uid"])
        self.press(RIGHT if args["cara"] == "kanan" else LEFT, 2 if args["cara"] == "ganda" else 1)
        time.sleep(0.4)
        return f'Diklik: {found["name"] or found["role"]}.{self.moved_on(found["wid"])}'

    def do_scroll(self, args: dict) -> str:
        self.aim(args["uid"])
        for _ in range(5):
            self.emit("NotifyPointerAxisDiscrete", dbus.UInt32(0), dbus.Int32(1 if args["arah"] == "bawah" else -1))
            time.sleep(0.04)
        time.sleep(0.3)
        return "Digulir."

    def do_type(self, args: dict) -> str:
        found, text = self.aim(args["uid"]), unicodedata.normalize("NFC", args["text"].replace("\r\n", "\n").replace("\t", "    "))
        self.press(LEFT)
        time.sleep(0.15)
        self.looked = found["wid"]
        states = found["node"].get_state_set()
        if document(found["node"]):
            self.stroke(KEYS["end"], [HELD["ctrl"]])
        elif states.contains(S.EDITABLE):
            self.stroke(ord("a"), [HELD["ctrl"]])
            if not text:
                self.stroke(KEYS["delete"])
        for n, letter in enumerate(text):
            if n % 12 == 0:
                self.still_active()
            code = ord(letter)
            self.stroke(KEYS["enter"] if letter == "\n" else code if code < 256 else 0x01000000 | code, pause=0.012 if len(text) < 200 else 0.003)
        time.sleep(0.2)
        return "Selesai diketik."

    def do_key(self, args: dict) -> str:
        *held, last = [part.strip().lower() for part in args["key"].split("+")] if args["key"] != "+" else ["+"]
        code = KEYS.get(last) or (ord(last) if len(last) == 1 and ord(last) < 256 else None)
        if code is None or set(held) - set(HELD):
            raise Problem(f'Tombol "{args["key"]}" tidak dikenal.')
        self.permit()
        self.still_active()
        self.stroke(code, [HELD[h] for h in held])
        time.sleep(0.3)
        return f'Ditekan: {args["key"]}.{self.moved_on(self.looked)}'

    def profiles(self) -> dict[str, str]:
        """Folder profil Chromium -> namanya."""
        try:
            known = json.loads((Path.home() / ".config/chromium/Local State").read_text())["profile"]["info_cache"]
            return {folder: str(about["name"]) for folder, about in known.items()}
        except (OSError, ValueError, KeyError, TypeError):
            return {}

    def profile(self, wanted: str) -> str:
        names = self.profiles()
        found = [f for f, n in names.items() if n.lower() == wanted] or [f for f, n in names.items() if wanted in n.lower()]
        if len(found) != 1:
            raise Problem(f"Profil Chromium yang ada: {', '.join(names.values())}. Kalau belum jelas, tanyakan pengguna mau yang mana.")
        return found[0]

    def do_open(self, args: dict) -> str:
        wanted, _, profile = (part.strip().lower() for part in args["app"].partition(":"))
        apps = [a for a in Gio.AppInfo.get_all() if a.should_show() and a.get_id()]
        words = lambda a: [a.get_name().lower(), a.get_id().lower().removesuffix(".desktop"), (a.get_display_name() or "").lower()]
        found = next((a for a in apps if wanted in words(a)), None) or next((a for a in apps if any(wanted in word for word in words(a))), None)
        if not found:
            raise Problem(f'Aplikasi "{args["app"]}" tidak ditemukan.')
        about = f"{found.get_id()} {os.path.basename(found.get_executable() or '')}"
        for pattern, why in ((kontrol.TERMINAL, "terminal dibuka pengguna sendiri"), (kontrol.PRIVATE, "aplikasi ini hanya boleh dibuka pengguna")):
            if any(pattern.search(part) for part in about.split()) or (pattern is kontrol.TERMINAL and found.get_boolean("Terminal")):
                raise Problem(f"Tidak boleh: {why}.")
        before = {w["id"] for w in self.scene()["jendela"] if w["biasa"]}
        browser = any(kontrol.BROWSER.search(part) for part in about.split())
        command = [found.get_executable(), f"--profile-directory={self.profile(profile)}"] if browser and profile else ["/usr/bin/kioclient", "exec", found.get_filename()]
        # Di unit sendiri, supaya aplikasinya tidak ikut mati saat AI dihentikan.
        subprocess.run(["systemd-run", "--user", "--quiet", "--collect", f"--unit=chino-buka-{time.monotonic_ns()}", *command],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        note = "\nIsi browser ini hanya untuk pengguna. Untuk mengoperasikan situs, pakai browser_open." if browser else ""
        if browser and not profile and len(names := list(self.profiles().values())) > 1:
            note += (f"\nProfil yang ada: {', '.join(names)}. Kalau pengguna meminta profil tertentu, panggil desktop_open lagi dengan "
                     f"app=\"{found.get_name()}: {names[0]}\" (ganti namanya). Kalau dia tidak menyebut yang mana, tanyakan.")
        end = time.monotonic() + 10
        while time.monotonic() < end:
            time.sleep(0.3)
            if any(w["biasa"] and w["judul"] and w["id"] not in before for w in self.scene()["jendela"]):
                time.sleep(0.5)
                return f"{found.get_name()} terbuka.{note}\n{self.do_windows({})}"
        return f"{found.get_name()} dijalankan, tetapi jendela barunya belum terlihat.{note}\n{self.do_windows({})}"


class Ear(dbus.service.Object):
    """Tempat skrip KWin menjawab."""

    def __init__(self, desktop: Desktop) -> None:
        super().__init__(desktop.bus, "/layar")
        self.desktop = desktop

    @dbus.service.method("local.chino.Layar", in_signature="s")
    def Hear(self, text):
        self.desktop.heard = json.loads(text)


def extents(node) -> tuple:
    box = node.get_extents(Atspi.CoordType.WINDOW)
    return box.x, box.y, box.width, box.height


def near(a, b) -> bool:
    return all(abs(m - n) <= 2 for m, n in zip(a, b))


def overlap(a, b):
    x, y = max(a[0], b[0]), max(a[1], b[1])
    w, h = min(a[0] + a[2], b[0] + b[2]) - x, min(a[1] + a[3], b[1] + b[3]) - y
    return (x, y, w, h) if w > 2 and h > 2 else None


def contains(box, spot) -> bool:
    return box[0] <= spot[0] < box[0] + box[2] and box[1] <= spot[1] < box[1] + box[3]


def inside(screens: list, x: float, y: float) -> tuple:
    """Titik terdekat yang benar-benar ada di layar; layar yang tidak sama tinggi meninggalkan celah."""
    options = [(min(max(x, sx), sx + w - 1), min(max(y, sy), sy + h - 1)) for sx, sy, w, h in screens]
    return min(options, key=lambda spot: math.dist(spot, (x, y)))


def short(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text)
    return text if len(text) <= limit else text[:limit] + "…"


def document(node) -> bool:
    """Kolom banyak baris. Tidak semua aplikasi mengaku, padahal salah tebak berarti isi dokumen terganti."""
    if node.get_state_set().contains(S.MULTI_LINE) or node.get_role_name() == "document text" or extents(node)[3] > 50:
        return True
    return bool(node.get_text_iface()) and "\n" in Atspi.Text.get_text(node, 0, min(Atspi.Text.get_character_count(node), 5000))


def labelled(node) -> str:
    """Tulisan label yang menunjuk kolom ini, misalnya "Kata sandi:"."""
    for relation in node.get_relation_set() or []:
        if relation.get_relation_type() == Atspi.RelationType.LABELLED_BY:
            return " ".join(relation.get_target(i).get_name() or "" for i in range(relation.get_n_targets()))
    return ""


def marks(node, states, role: str) -> str:
    out = "".join(f" {word}" for state, word in ((S.FOCUSED, "fokus"), (S.CHECKED, "tercentang"), (S.SELECTED, "terpilih"), (S.EXPANDED, "terbuka")) if states.contains(state))
    if not states.contains(S.ENABLED) and not states.contains(S.SENSITIVE):
        out += " nonaktif"
    if role != "password text" and (states.contains(S.EDITABLE) or role in ("text", "document text")) and node.get_text_iface():
        length = Atspi.Text.get_character_count(node)
        if length:
            out += f" isi={json.dumps(short(Atspi.Text.get_text(node, 0, min(length, 2000)), 2000), ensure_ascii=False)}"
    return out


def main() -> None:
    desktop = Desktop()
    for line in desktop.requests():
        message = json.loads(line)
        if "id" not in message:
            continue
        reply = {"jsonrpc": "2.0", "id": message["id"]}
        try:
            if message["method"] != "tools/call":
                reply["result"] = {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "chino-layar", "version": "1"}}
            else:
                text = getattr(desktop, "do_" + message["params"]["name"])(message["params"]["arguments"])
                reply["result"] = {"content": [{"type": "text", "text": text}]}
        except Problem as problem:
            reply["error"] = {"code": 1, "message": str(problem)}
        except (dbus.DBusException, GLib.Error, subprocess.SubprocessError, OSError) as problem:
            reply["error"] = {"code": 2, "message": f"Kendali desktop gagal: {str(problem)[:200]}"}
        except Exception as problem:  # satu alat yang gagal tidak boleh memutus izin yang sudah diberikan
            reply["error"] = {"code": 3, "message": f"Kendali desktop gagal: {type(problem).__name__} {str(problem)[:200]}"}
        desktop.rested = time.monotonic()
        print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
