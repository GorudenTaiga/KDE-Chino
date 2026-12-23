#!/usr/bin/env python3
"""Lightweight Discord IPC Rich Presence bridge for Vesktop on Arch KDE Wayland.

Priority order:
  1. Rabbit House Pomodoro timer (~/.cache/chino-pomodoro-state.json)
  2. Active MPRIS media player via playerctl (Listening type=2)
  3. Active dev workstation context (Code - OSS / Kitty / DevEnv)
"""
from __future__ import annotations

import glob
import json
import os
import signal
import shutil
import socket
import struct
import subprocess
import time
import uuid
from pathlib import Path

CLIENT_ID = "383226320970055681"
POLL_INTERVAL = 4.0
POMODORO_STATE = Path.home() / ".cache/chino-pomodoro-state.json"
CONFIG_FILE = Path.home() / ".config/chino-rpc-config.json"

SKIP_PLAYERS = {"vesktop", "discord", "chromium"}
DEV_CLASSES = {"code-oss", "code", "kitty", "kitty-scratchpad", "neovide", "zed"}

_RUNNING = True
_DEV_SESSION_START = int(time.time())


def _handle_sig(_signum, _frame):
    global _RUNNING
    _RUNNING = False


signal.signal(signal.SIGTERM, _handle_sig)
signal.signal(signal.SIGINT, _handle_sig)


class DiscordIPC:
    def __init__(self, client_id: str) -> None:
        self.client_id = client_id
        self.sock: socket.socket | None = None

    def _find_sockets(self) -> list[str]:
        uid = os.getuid()
        runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}"
        candidates = sorted(glob.glob(f"{runtime}/discord-ipc-*"))
        if not candidates:
            candidates = sorted(glob.glob(f"/run/user/{uid}/discord-ipc-*"))
        return candidates

    def connect(self) -> bool:
        self.close()
        for path in self._find_sockets():
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(3.0)
            try:
                s.connect(path)
                self._send(s, 0, {"v": 1, "client_id": self.client_id})
                op, resp = self._recv(s)
                if op == 1 and resp.get("cmd") == "DISPATCH":
                    self.sock = s
                    return True
            except Exception:
                pass
            try:
                s.close()
            except Exception:
                pass
        return False

    def close(self) -> None:
        if self.sock is not None:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None

    def _send(self, sock: socket.socket, opcode: int, payload: dict) -> None:
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        sock.sendall(struct.pack("<II", opcode, len(raw)) + raw)

    def _recv(self, sock: socket.socket) -> tuple[int, dict]:
        hdr = self._recv_exact(sock, 8)
        op, length = struct.unpack("<II", hdr)
        body = self._recv_exact(sock, length).decode("utf-8", errors="ignore")
        return op, json.loads(body) if body else {}

    def _recv_exact(self, sock: socket.socket, n: int) -> bytes:
        chunks = bytearray()
        while len(chunks) < n:
            part = sock.recv(n - len(chunks))
            if not part:
                raise EOFError("IPC socket closed")
            chunks.extend(part)
        return bytes(chunks)

    def set_activity(self, activity: dict | None) -> bool:
        if self.sock is None:
            return False
        payload = {
            "cmd": "SET_ACTIVITY",
            "args": {"pid": os.getpid(), "activity": activity},
            "nonce": str(uuid.uuid4()),
        }
        try:
            self._send(self.sock, 1, payload)
            _op, resp = self._recv(self.sock)
            return resp.get("evt") != "ERROR"
        except Exception:
            self.close()
            return False


def load_config() -> dict:
    defaults = {"pomodoro": True, "mpris": True, "dev_context": True}
    if CONFIG_FILE.is_file():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            defaults.update({k: bool(v) for k, v in data.items() if k in defaults})
        except Exception:
            pass
    return defaults


def get_pomodoro_activity() -> dict | None:
    if not POMODORO_STATE.is_file():
        return None
    try:
        st = json.loads(POMODORO_STATE.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not st.get("running"):
        return None
    now = int(time.time())
    end_epoch = int(st.get("endEpoch") or 0)
    if end_epoch <= now:
        return None
    mode = str(st.get("mode") or "focus")
    note = str(st.get("note") or "").strip()
    labels = {
        "focus": "☕ Fokus (Rabbit House)",
        "deep": "☕ Deep Focus",
        "short": "🌿 Istirahat Singkat",
        "long": "🌿 Istirahat Panjang",
    }
    act: dict = {
        "type": 0,
        "name": "Rabbit House Timer",
        "details": labels.get(mode, "☕ Rabbit House Timer")[:128],
        "state": (note if note else "Arch KDE · Fokus Produktif")[:128],
        "timestamps": {"end": end_epoch},
    }
    return act


def get_mpris_activity() -> dict | None:
    if not shutil.which("playerctl"):
        return None
    sep = "\x1f"
    fmt = sep.join([
        "{{status}}",
        "{{playerName}}",
        "{{title}}",
        "{{artist}}",
        "{{album}}",
        "{{mpris:length}}",
        "{{position}}",
        "{{mpris:artUrl}}",
    ])
    try:
        out = subprocess.check_output(
            ["playerctl", "-a", "metadata", "--format", fmt],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.0,
        )
    except Exception:
        return None

    for line in out.splitlines():
        parts = line.split(sep)
        if len(parts) < 8:
            continue
        status, player, title, artist, album, length_us, pos_us, art_url = [p.strip() for p in parts[:8]]
        if status != "Playing" or not title:
            continue
        p_low = player.lower()
        if any(skip in p_low for skip in SKIP_PLAYERS):
            continue

        nice_player = {
            "spotify": "Spotify",
            "mpv": "mpv",
            "vlc": "VLC",
            "firefox": "Firefox Media",
            "amberol": "Amberol",
            "elisa": "Elisa",
        }.get(p_low, player.capitalize() or "Music")

        act: dict = {
            "type": 2,
            "name": nice_player[:128],
            "status_display_type": 2,
            "details": title[:128],
            "state": (f"oleh {artist}" if artist else (album or nice_player))[:128],
        }
        try:
            dur_s = int(length_us) // 1_000_000 if length_us else 0
            pos_s = int(pos_us) // 1_000_000 if pos_us else 0
            if dur_s > 0:
                now = int(time.time())
                # Quantize start/end to 5s buckets so normal playback doesn't spam SET_ACTIVITY
                start_s = ((now - pos_s) // 5) * 5
                act["timestamps"] = {"start": start_s, "end": start_s + dur_s}
        except ValueError:
            pass
        if art_url.startswith(("https://", "http://")):
            act["assets"] = {"large_image": art_url[:256], "large_text": (album or title)[:128]}
        return act
    return None


def get_dev_activity() -> dict | None:
    if not shutil.which("kdotool"):
        return None
    try:
        wid = subprocess.check_output(
            ["kdotool", "getactivewindow"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
        ).strip()
        if not wid:
            return None
        cls = subprocess.check_output(
            ["kdotool", "getwindowclassname", wid],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
        ).strip().lower()
    except Exception:
        return None

    if cls not in DEV_CLASSES and not cls.startswith("jetbrains"):
        return None

    if cls in ("code-oss", "code"):
        label = "Ngoding di Code - OSS"
    elif cls.startswith("kitty"):
        label = "Terminal (Kitty / Zellij)"
    else:
        label = f"Ngoding di {cls}"

    # Check if DevEnv Docker stack has running containers
    state = "Arch Linux · KDE Wayland"
    if shutil.which("docker"):
        try:
            cnt = subprocess.check_output(
                ["docker", "ps", "--filter", "name=dev-", "-q"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=1.5,
            ).strip()
            if cnt:
                n = len([x for x in cnt.splitlines() if x.strip()])
                state = f"DevEnv aktif ({n} container) · KDE Wayland"
        except Exception:
            pass

    return {
        "type": 0,
        "name": "Chino Workstation",
        "details": label[:128],
        "state": state[:128],
        "timestamps": {"start": _DEV_SESSION_START},
    }


def compute_activity(cfg: dict) -> dict | None:
    if cfg.get("pomodoro"):
        act = get_pomodoro_activity()
        if act is not None:
            return act
    if cfg.get("mpris"):
        act = get_mpris_activity()
        if act is not None:
            return act
    if cfg.get("dev_context"):
        act = get_dev_activity()
        if act is not None:
            return act
    return None


def main() -> None:
    ipc = DiscordIPC(CLIENT_ID)
    last_sent_key: str | None = "__init__"

    while _RUNNING:
        if ipc.sock is None:
            if not ipc.connect():
                last_sent_key = "__init__"
                time.sleep(5.0)
                continue

        cfg = load_config()
        act = compute_activity(cfg)
        key = json.dumps(act, sort_keys=True) if act is not None else "null"
        if key != last_sent_key:
            if ipc.set_activity(act):
                last_sent_key = key
            else:
                last_sent_key = "__init__"
        time.sleep(POLL_INTERVAL)

    if ipc.sock is not None:
        ipc.set_activity(None)
        ipc.close()


if __name__ == "__main__":
    main()
