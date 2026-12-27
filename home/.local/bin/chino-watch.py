#!/usr/bin/env python3
"""Pengumpul kabar untuk maskot: sisa RAM, backup, dan lama di depan laptop.

Hanya menulis fakta ke $XDG_RUNTIME_DIR/chino/kabar.json. Maskot yang memutuskan kapan menyampaikannya.
"""
import json
import os
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
from chino_apps import APPS, folders, owners  # noqa: E402

LOW, RECOVERED, LOW_SECONDS = 10, 15, 30  # persen, persen, detik
BREAK = 300  # detik tanpa mouse dan keyboard yang dihitung sebagai istirahat
BACKUP_EVERY = 1800
CALM, ALERT = 30, 5  # jeda pemeriksaan; lebih sering saat RAM mulai menipis
AUTO_MODE_CFG = Path.home() / ".config/chino/auto-mode.json"


def ac_online(power_dir: Path = Path("/sys/class/power_supply")) -> bool | None:
    """Kembalikan status charger AC (True=tercolok, False=baterai, None=tidak ada info)."""
    if not power_dir.is_dir():
        return None
    for entry in sorted(power_dir.iterdir()):
        try:
            ptype = (entry / "type").read_text(encoding="utf-8").strip()
            if ptype == "Mains" or entry.name.startswith(("AC", "ADP")):
                return (entry / "online").read_text(encoding="utf-8").strip() == "1"
        except (OSError, ValueError):
            continue
    return None


class PowerWatcher:
    """Pantau perpindahan charger AC -> baterai untuk tawarkan/jalankan mode Hemat."""

    def __init__(self, power_dir: Path = Path("/sys/class/power_supply"), cfg_path: Path = AUTO_MODE_CFG):
        self.power_dir = power_dir
        self.cfg_path = cfg_path
        self.last: bool | None = None
        self.last_prompt_at: float = float("-inf")

    def _auto_battery(self) -> bool:
        try:
            return bool(json.loads(self.cfg_path.read_text(encoding="utf-8")).get("auto_battery", False))
        except (OSError, ValueError):
            return False

    def check(self, current_time: float) -> str:
        online = ac_online(self.power_dir)
        if online is None:
            return ""
        prev, self.last = self.last, online
        if prev is not True or online is not False:
            return ""
        if current_time - self.last_prompt_at < 60:
            return ""
        self.last_prompt_at = current_time
        mode_bin = str(Path.home() / ".local/bin/chino-mode")
        if self._auto_battery():
            subprocess.Popen([mode_bin, "hemat"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.Popen(
                ["notify-send", "-a", "Chino Daya", "-i", "battery-low", "Charger dicabut", "Mode Hemat diaktifkan otomatis."],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return "auto"
        cmd = (
            'ans=$(notify-send -a "Chino Daya" -i battery-caution -t 12000 '
            '--action=hemat="Aktifkan Mode Hemat" "Charger dicabut" '
            '"Beralih ke Mode Hemat (60Hz + Power Saver)?"); '
            f'[ "$ans" = "hemat" ] && "{mode_bin}" hemat'
        )
        subprocess.Popen(["sh", "-c", cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "prompt"


def now() -> float:
    """Jam yang ikut berjalan saat laptop tidur."""
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def ram_percent(path: Path = Path("/proc/meminfo")) -> float:
    info = {k: int(v.split()[0]) for k, v in (line.split(":") for line in path.read_text().splitlines())}
    return 100 * info["MemAvailable"] / info["MemTotal"]


def biggest() -> str:
    """"Chromium, 3,1 GB". Cache tidak dihitung karena kernel bisa melepasnya kapan saja."""
    used, pids = {}, {}
    for folder in folders(APPS):
        try:
            stat = dict(line.split() for line in (folder / "memory.stat").read_text().splitlines())
            used[folder.name] = int(stat["anon"]) + int(stat["shmem"])
            pids[folder.name] = [int(p) for p in (folder / "cgroup.procs").read_text().split()]
        except (OSError, ValueError, KeyError):
            pass
    total = {}
    for unit, name in owners(pids).items():
        total[name] = total.get(name, 0) + used[unit]
    name = max(total, key=total.get, default=None)
    return f"{name}, {total[name] / 2**30:.1f} GB".replace(".", ",") if name else ""


class Ram:
    def __init__(self, biggest=biggest):
        self.biggest = biggest
        self.since = None
        self.text = ""  # tetap selama menipis, supaya balon maskot tidak berubah-ubah

    def check(self, percent: float, now: float) -> dict:
        if percent >= LOW:
            self.since = None
        elif self.since is None:
            self.since = now
        if self.text and percent > RECOVERED:
            self.text = ""
        elif not self.text and self.since is not None and now - self.since >= LOW_SECONDS:
            app = self.biggest()
            self.text = f"RAM tersisa {percent:.0f}%." + (f" Pemakai terbesar: {app}." if app else "")
        return {"low": bool(self.text), "text": self.text}


class Activity:
    """Lama di depan laptop sejak jeda terakhir."""

    def __init__(self, now: float):
        self.start = self.last = now

    def idle(self) -> None:
        self.start = None

    def resume(self, now: float) -> None:
        self.start = self.last = now

    def minutes(self, now: float) -> int:
        if self.start is not None and now - self.last >= BREAK:
            self.start = now  # laptop tidur
        self.last = now
        return 0 if self.start is None else int(now - self.start) // 60


def backup(script: Path) -> dict:
    good = {"bad": False, "text": ""}
    if not script.is_file():
        return good
    try:
        status = subprocess.run([script, "status"], capture_output=True, text=True, timeout=20)
        failed = subprocess.run(["systemctl", "--user", "--quiet", "is-failed", "chino-backup.service"],
                                capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"Backup tidak bisa diperiksa: {e}", file=sys.stderr)
        return good
    text = " ".join(status.stdout.split())
    if status.returncode:
        late = "Sudah lebih dari 3 hari tanpa backup. " if text.startswith("Backup terakhir") else ""
        return {"bad": True, "text": late + (text or "Status backup tidak bisa dibaca.")}
    return {"bad": True, "text": f"Backup barusan gagal. {text}"} if failed else good


class News:
    def __init__(self, path: Path):
        self.path, self.saved = path, None

    def write(self, facts: dict) -> None:
        if facts == self.saved:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        draft = self.path.with_name(f".{self.path.name}.{os.getpid()}")
        draft.write_text(json.dumps(facts, ensure_ascii=False), encoding="utf-8")
        draft.replace(self.path)
        self.saved = json.loads(json.dumps(facts))


class Idle:
    """Diam dan kembali, langsung dari KWin lewat ext_idle_notifier_v1."""
    DISPLAY, REGISTRY, SYNC, SEAT, NOTIFIER, WATCH = 1, 2, 3, 4, 5, 6

    def __init__(self, path: Path, milliseconds: int = BREAK * 1000):
        self.data = b""
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.settimeout(10)
        self.socket.connect(str(path))
        self._send(self.DISPLAY, 1, struct.pack("<I", self.REGISTRY))
        self._send(self.DISPLAY, 0, struct.pack("<I", self.SYNC))
        found, done = {}, False
        while not done:
            for target, opcode, body in self._read():
                if target == self.REGISTRY and opcode == 0:
                    name, length = struct.unpack("<II", body[:8])
                    found[body[8:7 + length].decode()] = name, struct.unpack("<I", body[-4:])[0]
                done = done or target == self.SYNC
        try:
            version = min(found["ext_idle_notifier_v1"][1], 2)
            self._bind(found["wl_seat"][0], b"wl_seat\0", 1, self.SEAT)
            self._bind(found["ext_idle_notifier_v1"][0], b"ext_idle_notifier_v1\0", version, self.NOTIFIER)
        except KeyError as e:
            raise ConnectionError(f"KWin tidak menyediakan {e}") from None
        # Versi 2 hanya melihat mouse dan keyboard. Versi 1 menganggap video yang diputar sebagai tidak diam.
        self._send(self.NOTIFIER, version, struct.pack("<III", self.WATCH, milliseconds, self.SEAT))

    def _bind(self, name: int, interface: bytes, version: int, new: int) -> None:
        text = interface + b"\0" * (-len(interface) % 4)
        self._send(self.REGISTRY, 0, struct.pack("<II", name, len(interface)) + text + struct.pack("<II", version, new))

    def _send(self, target: int, opcode: int, body: bytes) -> None:
        self.socket.sendall(struct.pack("<II", target, (8 + len(body)) << 16 | opcode) + body)

    def _read(self) -> list:
        new = self.socket.recv(65536)
        if not new:
            raise ConnectionError("KWin menutup sambungan")
        self.data += new
        out = []
        while len(self.data) >= 8:
            target, word = struct.unpack("<II", self.data[:8])
            if len(self.data) < word >> 16:
                break
            body, self.data = self.data[8:word >> 16], self.data[word >> 16:]
            if target == self.DISPLAY and word & 0xFFFF == 0:
                raise ConnectionError(f"KWin menolak: {body[12:].rstrip(bytes(1)).decode(errors='replace')}")
            out.append((target, word & 0xFFFF, body))
        return out

    def wait(self, seconds: float) -> list[str]:
        """Tidur sampai ada perubahan atau waktunya habis."""
        self.socket.settimeout(seconds)
        try:
            return [("idle", "resume")[opcode] for target, opcode, _ in self._read() if target == self.WATCH]
        except TimeoutError:
            return []


def main() -> None:
    run = Path(os.environ["XDG_RUNTIME_DIR"])
    idle = Idle(run / os.environ.get("WAYLAND_DISPLAY", "wayland-0"))
    script = Path.home() / ".local/bin/chino-backup"
    news, ram, activity = News(run / "chino/kabar.json"), Ram(), Activity(now())
    power = PowerWatcher()
    checked, saved = float("-inf"), {}
    while True:
        t, percent = now(), ram_percent()
        if t - checked >= BACKUP_EVERY:
            checked, saved = t, backup(script)
        power.check(t)
        news.write({"ram": ram.check(percent, t), "backup": saved, "activeMinutes": activity.minutes(t)})
        for event in idle.wait(ALERT if percent < RECOVERED else CALM):
            activity.idle() if event == "idle" else activity.resume(now())


if __name__ == "__main__":
    try:
        main()
    except (ConnectionError, FileNotFoundError, TimeoutError) as e:
        sys.exit(f"chino-watch berhenti: {e}")
