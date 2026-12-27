#!/usr/bin/env python3
"""Penjaga RAM: aplikasi yang lama tidak terlihat dijeda sebelum RAM habis, lalu dilanjutkan begitu jendelanya dibuka.

Tidak ada yang ditutup. RAM aplikasi yang dijeda dipindahkan ke swap terkompresi, jadi isinya tetap ada.
chino-ram-guard.py            penjaga (dijalankan service)
chino-ram-guard.py sekarang   jeda yang menganggur sekarang juga
chino-ram-guard.py lanjutkan  lanjutkan semua yang dijeda
chino-ram-guard.py lepas      lepaskan sisa penjaga yang mati mendadak
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

sys.dont_write_bytecode = True
from chino_apps import APPS, folders, owners  # noqa: E402

TEST = json.loads(os.environ.get("CHINO_RAM_UJI", "{}"))
SQUEEZE, FREEZE, URGENT = 20, 12, 8  # persen RAM tersedia
SWAP_LEFT = 15  # persen swap tersisa
HIDDEN, HIDDEN_URGENT = TEST.get("sembunyi", 600), TEST.get("sembunyi", 180)  # detik tidak terlihat
SMALLEST = TEST.get("ukuran", 300 * 2 ** 20)  # aplikasi kecil tidak membantu
CPU = 5.0  # persen satu inti; lebih dari ini berarti sedang mengerjakan sesuatu
TICK = TEST.get("jeda", 10)
AGAIN = 600  # detik sebelum aplikasi yang sama diperas lagi
# Terminal dan alat ngoding bisa bekerja lama tanpa memakai CPU, misalnya menunggu jawaban server.
KEEP = re.compile(r"kitty|terminal|konsole|claude|opencode|antigravity|code|cursor|jetbrains|obs|rekam|record|docker|virt", re.I)
UNFINISHED = re.compile(r"\.(crdownload|part|partial|download|aria2)$")
NAME, OBJECT = "local.chino.ram", "/ram"
RUN = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
NOTE = RUN / "chino/ram.json"
EXCEPT = Path.home() / ".config/chino/ram-kecuali.json"
WATCH = """
const tell = () => {
  const here = w => !w.minimized && !w.hidden && (w.onAllDesktops || w.desktops.length === 0 || w.desktops.some(d => d === workspace.currentDesktop));
  const inside = (a, b) => a.x >= b.x && a.y >= b.y && a.x + a.width <= b.x + b.width && a.y + a.height <= b.y + b.height;
  const above = [], out = [];
  for (const w of [...workspace.stackingOrder].reverse()) {
    if (w.desktopWindow || w.dock) continue;
    const shown = here(w) && !above.some(g => inside(w.frameGeometry, g));
    if (here(w) && w.normalWindow) above.push(w.frameGeometry);
    out.push([w.pid, shown || w.active || w.unresponsive]);
  }
  callDBus("local.chino.ram", "/ram", "local.chino.Ram", "Windows", JSON.stringify(out));
};
const follow = w => { for (const s of ["minimizedChanged", "maximizedChanged", "fullScreenChanged", "unresponsiveChanged", "interactiveMoveResizeFinished", "desktopsChanged"]) if (w[s]) w[s].connect(tell); };
workspace.stackingOrder.forEach(follow);
workspace.windowAdded.connect(w => { follow(w); tell(); });
for (const s of ["windowActivated", "windowRemoved", "currentDesktopChanged", "screensChanged"]) workspace[s].connect(tell);
tell();
"""


@dataclass
class App:
    name: str
    folders: list
    pids: set
    size: int  # byte di RAM, tanpa cache
    cpu: int  # mikrodetik sejak aplikasi mulai


def running() -> dict[str, App]:
    read = {}
    for folder in folders(APPS):
        try:
            stat = dict(line.split() for line in (folder / "memory.stat").read_text().splitlines())
            read[folder.name] = (folder, [int(p) for p in (folder / "cgroup.procs").read_text().split()],
                                 int(stat["anon"]) + int(stat["shmem"]), int((folder / "cpu.stat").read_text().split()[1]))
        except (OSError, ValueError, KeyError, IndexError):
            pass
    out = {}
    for unit, name in owners({u: r[1] for u, r in read.items()}).items():
        if TEST.get("hanya", "") not in unit:
            continue
        folder, pids, size, cpu = read[unit]
        app = out.setdefault(name, App(name, [], set(), 0, 0))
        app.folders.append(folder)
        app.pids.update(pids)
        app.size += size
        app.cpu += cpu
    return out


def plan(apps: dict, hidden: dict, available: float, swap: float, busy=frozenset()) -> tuple[list, list]:
    """(diperas, dijeda). hidden: detik sejak jendelanya terakhir terlihat; aplikasi tanpa jendela tidak ada di situ."""
    freeze = available < FREEZE or swap < SWAP_LEFT
    if not freeze and available >= SQUEEZE:
        return [], []
    wait = HIDDEN_URGENT if available < URGENT else HIDDEN
    idle = [a.name for a in sorted(apps.values(), key=lambda a: -a.size) if a.size >= SMALLEST and hidden.get(a.name, 0) >= wait]
    if not freeze:
        return idle, []
    return [n for n in idle if n in busy], [n for n in idle if n not in busy]


def busy(app: App, sounds: set, names: set, percent: float, files, command, keep: set) -> bool:
    """Sedang bekerja atau harus bisa menjawab tanpa jendelanya dibuka, jadi tidak boleh dijeda."""
    if KEEP.search(app.name) or app.name in keep or percent > CPU or app.pids & (sounds | names):
        return True
    return any("--remote-debugging-" in command(p) or any(UNFINISHED.search(f) for f in files(p)) for p in app.pids)


def sounds() -> set[int]:
    """pid yang sedang memutar suara atau memakai mikrofon."""
    out = set()
    for kind in ("sink-inputs", "source-outputs"):
        try:
            listed = json.loads(subprocess.run(["pactl", "-f", "json", "list", kind], capture_output=True, text=True, timeout=3).stdout or "[]")
        except (OSError, ValueError, subprocess.TimeoutExpired):
            continue
        out |= {int(s["properties"].get("application.process.id", 0)) for s in listed if not s["corked"] and not s["properties"].get("stream.monitor") == "true"}
    return out - {0}


def open_files(pid: int) -> list[str]:
    out = []
    try:
        for f in os.scandir(f"/proc/{pid}/fd"):
            try:
                out.append(os.readlink(f.path))
            except OSError:
                pass
    except OSError:
        pass
    return out


def command_of(pid: int) -> str:
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
    except OSError:
        return ""


def memory() -> tuple[float, float]:
    info = {k: int(v.split()[0]) for k, v in (line.split(":") for line in Path("/proc/meminfo").read_text().splitlines())}
    swap = 100 * info["SwapFree"] / info["SwapTotal"] if info["SwapTotal"] else 100.0
    return TEST.get("tersedia", 100 * info["MemAvailable"] / info["MemTotal"]), swap


def can_paste() -> bool:
    """Apakah pemilik isi clipboard masih menjawab."""
    for more in ([], ["--primary"]):
        try:
            subprocess.run(["wl-paste", "--no-newline", *more], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=0.6)
        except subprocess.TimeoutExpired:
            return False
        except OSError:
            pass
    return True


def write(folder: Path, name: str, text: str) -> bool:
    try:
        (folder / name).write_text(text)
        return True
    except OSError:  # aplikasinya baru ditutup, atau kernel tidak bisa memeras sebanyak itu
        return False


def in_ram(folders_: list) -> int:
    total = 0
    for folder in folders_:
        try:
            stat = dict(line.split() for line in (folder / "memory.stat").read_text().splitlines())
            total += int(stat["anon"]) + int(stat["shmem"])
        except (OSError, ValueError, KeyError):
            pass
    return total


def release_all() -> None:
    for folder in folders(APPS):
        try:
            if (folder / "cgroup.freeze").read_text().strip() == "1":
                write(folder, "cgroup.freeze", "0")
        except OSError:
            pass


class Freezer:
    def __init__(self, paste=can_paste):
        self.frozen, self.paste = {}, paste  # nama -> App

    def freeze(self, app: App) -> bool:
        for folder in app.folders:
            write(folder, "cgroup.freeze", "1")
        self.frozen[app.name] = app
        if not self.paste():  # aplikasi ini memegang isi yang tadi disalin
            self.thaw(app.name)
            return False
        return True

    def thaw(self, name: str) -> bool:
        app = self.frozen.pop(name, None)
        for folder in app.folders if app else ():
            write(folder, "cgroup.freeze", "0")
        return bool(app)


class Guard:
    def __init__(self, bus, loop):
        import dbus
        import dbus.service

        self.bus, self.loop, self.freezer = bus, loop, Freezer()
        self.shown, self.windows = {}, []  # nama -> kapan terakhir terlihat; [pid, terlihat]
        self.units, self.cpu, self.squeezed, self.skip = {}, {}, {}, {}
        self.known, self.commands, self.saved = set(), set(), None
        self.name = dbus.service.BusName(NAME, bus, do_not_queue=True)
        guard = self

        class Door(dbus.service.Object):
            @dbus.service.method("local.chino.Ram", in_signature="s")
            def Windows(self, text):
                guard.look(json.loads(text))

            @dbus.service.method("local.chino.Ram", out_signature="i")
            def Now(self):
                return guard.act(0.0, 100.0)

            @dbus.service.method("local.chino.Ram")
            def Resume(self):
                guard.thaw(list(guard.freezer.frozen))

        self.door = Door(bus, OBJECT)
        self.watch()
        bus.watch_name_owner("org.kde.KWin", lambda owner: owner and self.watch())

    def watch(self) -> None:
        """Pasang pengamat jendela di KWin."""
        import dbus
        try:
            scripting = dbus.Interface(self.bus.get_object("org.kde.KWin", "/Scripting", introspect=False), "org.kde.kwin.Scripting")
            scripting.unloadScript("chino-ram")
            with tempfile.NamedTemporaryFile("w", suffix=".js") as f:
                f.write(WATCH)
                f.flush()
                number = scripting.loadScript(f.name, "chino-ram")
                dbus.Interface(self.bus.get_object("org.kde.KWin", f"/Scripting/Script{number}", introspect=False), "org.kde.kwin.Script").run()
        except dbus.DBusException as problem:
            print(f"KWin tidak menjawab: {problem}", file=sys.stderr)

    def unit(self, pid: int) -> str:
        if pid not in self.units:
            try:
                self.units[pid] = Path(f"/proc/{pid}/cgroup").read_text().strip().rpartition("/")[2]
            except OSError:
                return ""
        return self.units[pid]

    def look(self, windows: list) -> None:
        """Dipanggil KWin setiap kali ada jendela yang muncul, tertutup, atau berpindah."""
        self.windows = windows
        shown = {self.unit(pid) for pid, visible in windows if visible}
        self.thaw([n for n, app in self.freezer.frozen.items() if any(f.name in shown for f in app.folders)])

    def thaw(self, names: list) -> None:
        for name in names:
            if self.freezer.thaw(name):
                self.shown[name] = time.monotonic()
        if names:
            self.report()

    def hidden(self, apps: dict) -> dict[str, float]:
        now, out = time.monotonic(), {}
        for name, app in apps.items():
            mine = {f.name for f in app.folders}
            views = [visible for pid, visible in self.windows if self.unit(pid) in mine]
            if not views:
                self.shown.pop(name, None)
                continue
            if any(views):
                self.shown[name] = now
            out[name] = now - self.shown.setdefault(name, now)
        return out

    def names(self) -> set[int]:
        """pid yang harus menjawab lewat D-Bus: pemutar media, ikon baki, dan pembuka folder."""
        import dbus
        owners_ = [n for n in self.bus.list_names() if n.startswith(("org.mpris.MediaPlayer2.", "org.kde.StatusNotifierItem", "org.freedesktop.FileManager1"))]
        try:
            tray = dbus.Interface(self.bus.get_object("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher", introspect=False), "org.freedesktop.DBus.Properties")
            owners_ += [str(i).partition("/")[0] for i in tray.Get("org.kde.StatusNotifierWatcher", "RegisteredStatusNotifierItems")]
        except dbus.DBusException:
            pass
        out, door = set(), self.bus.get_object("org.freedesktop.DBus", "/org/freedesktop/DBus", introspect=False)
        for owner in owners_:
            try:
                out.add(int(door.GetConnectionUnixProcessID(owner, dbus_interface="org.freedesktop.DBus")))
            except dbus.DBusException:
                pass
        return out

    def tick(self) -> bool:
        available, swap = memory()
        if available < SQUEEZE or swap < SWAP_LEFT:
            self.act(available, swap)
        elif self.shown:
            self.hidden(running())  # supaya hitungan "terakhir terlihat" tetap benar
        self.units = {pid: unit for pid, unit in self.units.items() if Path(f"/proc/{pid}").exists()}
        self.report()
        return True

    def act(self, available: float, swap: float) -> int:
        """Peras atau jeda yang menganggur. Hasilnya jumlah yang dijeda."""
        now, apps = time.monotonic(), running()
        apps = {n: a for n, a in apps.items() if n not in self.freezer.frozen}
        hidden = self.hidden(apps)
        percent = {}
        for name, app in apps.items():
            before, at = self.cpu.get(name, (app.cpu, now - 1))
            percent[name] = (app.cpu - before) / max(now - at, 0.1) / 1e4
            self.cpu[name] = app.cpu, now
        if not any(plan(apps, hidden, available, swap)):
            return 0
        heard, called = sounds(), self.names()
        try:
            keep = set(json.loads(EXCEPT.read_text()))
        except (OSError, ValueError, TypeError):
            keep = set()
        working = {n for n, a in apps.items() if hidden.get(n) and (now < self.skip.get(n, 0) or busy(a, heard, called, percent[n], open_files, command_of, keep))}
        squeeze, freeze = plan(apps, hidden, available, swap, working)
        done = []
        for name in freeze:
            if self.freezer.freeze(apps[name]):
                done.append(apps[name])
            else:
                self.skip[name] = now + AGAIN
        soft = [apps[n] for n in squeeze if now - self.squeezed.get(n, -AGAIN) >= AGAIN]
        self.squeezed.update({a.name: now for a in soft})
        if done:
            self.known, self.commands = set(os.listdir("/proc")), {command_of(p).split(" ")[0].rpartition("/")[2] for a in done for p in a.pids} | {c for c in self.commands}
            from gi.repository import GLib
            GLib.timeout_add(500, self.newcomers)
        if done or soft:
            threading.Thread(target=self.shrink, args=(done, soft), daemon=True).start()
        return len(done)

    def shrink(self, frozen: list, soft: list) -> None:
        """Pindahkan RAM-nya ke swap terkompresi. Lama, jadi di utas sendiri."""
        for app, share in [*((a, 1.0) for a in frozen), *((a, 0.5) for a in soft)]:
            before = in_ram(app.folders)
            for folder in app.folders:
                write(folder, "memory.reclaim", str(int(in_ram([folder]) * share)))
            if share == 1.0:
                self.tell(app.name, before - in_ram(app.folders))

    def tell(self, name: str, freed: int) -> None:
        def wait():
            r = subprocess.run(["notify-send", "--app-name=Penjaga RAM", "--icon=media-playback-pause", "--transient", "--action=lanjut=Lanjutkan",
                                "--action=jangan=Jangan jeda lagi", "--", f"{name} dijeda", f"{freed / 2 ** 30:.1f} GB RAM dilepas. ".replace(".", ",", 1) +
                                "Buka jendelanya untuk melanjutkan; isinya tetap ada."], capture_output=True, text=True)
            answer = r.stdout.strip()
            if answer == "jangan":
                self.exempt(name)
            if answer:
                from gi.repository import GLib
                GLib.idle_add(lambda: self.thaw([name]) and False)
        threading.Thread(target=wait, daemon=True).start()

    def exempt(self, name: str) -> None:
        try:
            keep = set(json.loads(EXCEPT.read_text()))
        except (OSError, ValueError, TypeError):
            keep = set()
        EXCEPT.parent.mkdir(parents=True, exist_ok=True)
        EXCEPT.write_text(json.dumps(sorted(keep | {name}), ensure_ascii=False))

    def newcomers(self) -> bool:
        """Program yang sama dibuka lagi, misalnya lewat tautan, atau pengguna mau keluar: yang beku harus bisa menjawab."""
        if not self.freezer.frozen:
            self.commands = set()
            return False
        now = set(os.listdir("/proc"))
        fresh = {command_of(int(p)).split(" ")[0].rpartition("/")[2] for p in now - self.known if p.isdigit()}
        self.known = now
        if any("logout-greeter" in c for c in fresh):
            self.thaw(list(self.freezer.frozen))
        elif fresh & self.commands - {""}:
            self.thaw([n for n, a in self.freezer.frozen.items() if {command_of(p).split(" ")[0].rpartition("/")[2] for p in a.pids} & fresh])
        return True

    def report(self) -> None:
        facts = {"dijeda": sorted(self.freezer.frozen)}
        if facts != self.saved:
            NOTE.parent.mkdir(parents=True, exist_ok=True)
            part = NOTE.with_name(f".{NOTE.name}.{os.getpid()}")
            part.write_text(json.dumps(facts, ensure_ascii=False))
            part.replace(NOTE)
            self.saved = facts

    def close(self) -> None:
        import dbus
        self.thaw(list(self.freezer.frozen))
        try:
            dbus.Interface(self.bus.get_object("org.kde.KWin", "/Scripting", introspect=False), "org.kde.kwin.Scripting").unloadScript("chino-ram")
        except dbus.DBusException:
            pass
        NOTE.unlink(missing_ok=True)


def guard() -> int:
    import signal

    import dbus
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib

    DBusGMainLoop(set_as_default=True)
    if not TEST:
        release_all()
    loop = GLib.MainLoop()
    g = Guard(dbus.SessionBus(), loop)
    for number in (signal.SIGTERM, signal.SIGINT):
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, number, loop.quit)
    GLib.timeout_add(int(TICK * 1000), g.tick)
    try:
        loop.run()
    finally:
        g.close()
    return 0


def ask(method: str) -> int:
    r = subprocess.run(["busctl", "--user", "--timeout=10", "call", NAME, OBJECT, "local.chino.Ram", method], capture_output=True, text=True)
    if r.returncode:
        text = "Penjaga RAM tidak berjalan."
    elif method == "Now":
        text = "" if r.stdout.split()[-1] != "0" else "Tidak ada aplikasi menganggur yang cukup besar untuk dijeda."
    else:
        text = "Semua aplikasi dilanjutkan."
    if text:
        subprocess.run(["notify-send", "--app-name=Penjaga RAM", "--icon=media-playback-pause", "--", "Penjaga RAM", text])
    return r.returncode


def main(args: list) -> int:
    if not args:
        return guard()
    if args == ["lepas"]:
        release_all()
        return 0
    if args in (["sekarang"], ["lanjutkan"]):
        return ask({"sekarang": "Now", "lanjutkan": "Resume"}[args[0]])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
