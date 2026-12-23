#!/usr/bin/env python3
"""Peringatan saat CPU terlalu panas: tutup aplikasi terberat, tunda 3 menit, atau matikan laptop.

Tidak ada yang ditutup atau dimatikan tanpa klik. Kipas manual dijaga terpisah oleh chino-fan.service.
"""
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

HOT = 100  # CPU melambat sendiri; laptop mati paksa di 110
NEAR = 97  # CPU yang melambat berayun di sekitar 100, jadi hitungan baru diulang di bawah ini
CRITICAL = 105
COOL = 90
HOT_SECONDS, COOL_SECONDS, SNOOZE = 10, 60, 180
RETRY = 30  # peringatan gagal tampil
SHARE = 0.25  # aplikasi yang memakai kurang dari ini bukan penyebab panasnya
MEASURE = 1  # detik untuk membandingkan pemakaian CPU aplikasi

SYS = Path("/sys")
APPS = SYS / "fs/cgroup/user.slice/user-{0}.slice/user@{0}.service/app.slice".format(os.getuid())


def read_temp() -> int:
    """Suhu tertinggi. Sensor Intel berhenti di 100, sensor Acer bisa lebih tinggi. 0 jika tidak ada."""
    temp = 0
    for name in SYS.glob("class/hwmon/hwmon*/name"):
        try:
            if name.read_text().strip() in ("coretemp", "acer"):
                temp = max(temp, int((name.parent / "temp1_input").read_text()) // 1000)
        except (OSError, ValueError):
            pass
    return temp


class Alarm:
    """Menentukan kapan peringatan muncul."""

    def __init__(self):
        self.since = None
        self.critical_reads = 0
        self.quiet_until = float("-inf")
        self.quiet_critical = False

    def check(self, temp: int, now: float) -> bool:
        if temp >= HOT:
            self.since = now if self.since is None else self.since
        elif temp < NEAR:
            self.since = None
        # Dua kali berturut-turut, supaya satu bacaan sensor yang salah tidak dihitung.
        self.critical_reads = self.critical_reads + 1 if temp >= CRITICAL else 0
        quiet = now < self.quiet_until
        if self.critical_reads >= 2 and not (quiet and self.quiet_critical):
            return True
        return not quiet and self.since is not None and now - self.since >= HOT_SECONDS

    def snooze(self, now: float, critical: bool, seconds: int = SNOOZE) -> None:
        self.quiet_until, self.quiet_critical = now + seconds, critical


def usage() -> dict:
    """Nama unit aplikasi -> (pemakaian CPU, pid). "total" adalah pemakaian seluruh laptop."""
    out = {}
    try:
        out["total"] = int((SYS / "fs/cgroup/cpu.stat").read_text().split()[1]), []
    except (OSError, ValueError, IndexError):
        pass
    for folder in [*APPS.glob("app-*.scope"), *APPS.glob("app-*.service"), *APPS.glob("kitty-*.scope")]:
        if folder.name.endswith("@autostart.service"):
            continue  # berjalan di latar, tanpa jendela
        try:
            usec = int((folder / "cpu.stat").read_text().split()[1])
            out[folder.name] = usec, [int(p) for p in (folder / "cgroup.procs").read_text().split()]
        except (OSError, ValueError, IndexError):
            pass
    return out


def app_name(unit: str) -> str:
    """app-org.chromium.Chromium-123.scope -> Chromium"""
    app = re.sub(r"^app-(flatpak-)?|(@[^@]*\.service|-\d+\.scope|\.service|\.scope)$", "", unit)
    app = re.sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), app)
    home = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    for data in (home, *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")):
        try:
            for line in (Path(data) / f"applications/{app}.desktop").read_text().splitlines():
                if line.startswith("Name="):
                    return line[5:].strip()
        except (OSError, UnicodeDecodeError):
            pass
    return app.rsplit(".", 1)[-1]


def heaviest(before: dict, after: dict):
    """(nama, pid) aplikasi yang paling banyak memakai CPU di antara dua pembacaan.

    None jika penyebabnya bukan aplikasi, misalnya Docker, Ollama, atau Plasma sendiri."""
    names = {unit: app_name(unit) for unit in after if unit.startswith("app-")}
    owner = {pid: names[unit] for unit in names for pid in after[unit][1]}
    total, pids = {}, {}
    for unit, (usec, members) in after.items():
        # Isi terminal kitty ada di unit sendiri: kitty-<pid kitty>-<nomor>.scope
        name = names.get(unit) or owner.get(int(re.match(r"kitty-(\d+)|", unit)[1] or 0))
        if name:
            total[name] = total.get(name, 0) + usec - before.get(unit, (usec,))[0]
            pids.setdefault(name, []).extend(members)
    name = max(total, key=total.get, default=None)
    whole = after["total"][0] - before["total"][0] if "total" in before and "total" in after else sum(total.values())
    return (name, sorted(pids[name])) if name and total[name] > 0 and total[name] >= SHARE * whole else None


def busctl(*args) -> str:
    r = subprocess.run(["busctl", "--user", "call", *args], capture_output=True, text=True, timeout=10)
    if r.returncode:
        print(f"busctl {args[0]}: {r.stderr.strip()}", file=sys.stderr)
    return r.stdout


def close_windows(pids: list[int]) -> None:
    """Minta jendelanya menutup, sama seperti tombol X, supaya aplikasi bisa meminta simpan."""
    script = Path(os.environ["XDG_RUNTIME_DIR"]) / "chino-heat-guard.js"
    script.write_text(f"const pids = {json.dumps(pids)}\n"
                      "workspace.windowList().filter(w => pids.includes(w.pid)).forEach(w => w.closeWindow())\n")
    kwin = ("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting")
    number = busctl(*kwin, "loadScript", "ss", str(script), "chino-heat-guard").split()
    if len(number) == 2 and number[1].isdigit():
        busctl("org.kde.KWin", f"/Scripting/Script{number[1]}", "org.kde.kwin.Script", "run")
    busctl(*kwin, "unloadScript", "s", "chino-heat-guard")
    script.unlink(missing_ok=True)


class Guard:
    def __init__(self):
        self.alarm = Alarm()
        self.warning = None  # proses notify-send selama peringatan tampil
        self.app = None
        self.critical = False
        self.cool_since = None
        self.withdrawn = False

    def tick(self, temp: int, now: float) -> int:
        """Satu pemeriksaan. Mengembalikan jeda sampai pemeriksaan berikutnya."""
        due = self.alarm.check(temp, now)
        if self.warning:
            self.follow(temp, now)
        elif due:
            self.warn(temp, now)
        return 2 if self.warning or temp >= COOL else 5

    def warn(self, temp: int, now: float) -> None:
        before = usage()
        time.sleep(MEASURE)
        self.app, self.critical = heaviest(before, usage()), temp >= CRITICAL
        self.cool_since, self.withdrawn = None, False
        actions = ["--action=tutup=Tutup app"] if self.app else []
        heavy = f"Paling berat: {self.app[0]}. " if self.app else ""
        try:
            self.warning = subprocess.Popen(
                ["notify-send", "--app-name=Suhu laptop", "--urgency=critical", "--icon=dialog-warning", *actions,
                 "--action=tunda=Tunda", "--action=matikan=Matikan", f"CPU terlalu panas: {temp} °C",
                 f"Laptop mati paksa pada 110 °C. {heavy}Tunda: ingatkan lagi dalam 3 menit."], stdout=subprocess.PIPE, text=True)
        except OSError as e:
            print(f"Peringatan tidak bisa ditampilkan: {e}", file=sys.stderr)
            self.alarm.snooze(now, self.critical, RETRY)

    def follow(self, temp: int, now: float) -> None:
        if self.warning.poll() is None:
            self.cool_since = None if temp >= COOL else now if self.cool_since is None else self.cool_since
            if self.cool_since is not None and now - self.cool_since >= COOL_SECONDS:
                self.warning.send_signal(signal.SIGINT)  # notify-send menutup peringatannya
                self.withdrawn = True
            return
        choice, failed = self.warning.communicate()[0].strip(), self.warning.returncode != 0
        self.warning = None
        if not self.withdrawn:
            self.alarm.snooze(now, self.critical, RETRY if failed else SNOOZE)
        if choice == "tutup":
            close_windows(self.app[1])
        elif choice == "matikan":  # layar konfirmasi Plasma
            busctl("org.kde.LogoutPrompt", "/LogoutPrompt", "org.kde.LogoutPrompt", "promptShutDown")


def main() -> None:
    guard = Guard()
    while True:
        time.sleep(guard.tick(read_temp(), time.monotonic()))


if __name__ == "__main__":
    main()
