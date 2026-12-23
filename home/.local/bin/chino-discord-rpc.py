#!/usr/bin/env python3
"""Configurable Discord IPC Rich Presence daemon & CLI for Vesktop on Arch KDE Wayland.

Priority sources (configurable via ~/.config/chino-rpc-config.json):
  - pomodoro: Rabbit House Pomodoro timer (~/.cache/chino-pomodoro-state.json)
  - mpris: Active MPRIS media player via playerctl (Listening type=2)
  - dev_context: Active dev workstation window via kdotool + DevEnv Docker status

Run with no arguments as `chino-discord-rpc.py` (or `--daemon`) to run the background
service. Run via `chino-rpc <command>` (or pass CLI args) to inspect, toggle items,
apply visibility presets, or configure custom branding/client_id interactively.
"""
from __future__ import annotations

import argparse
import copy
import glob
import json
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

DEFAULT_CLIENT_ID = "383226320970055681"
POMODORO_STATE = Path.home() / ".cache/chino-pomodoro-state.json"
CONFIG_FILE = Path.home() / ".config/chino-rpc-config.json"
RUNTIME_FILE = Path.home() / ".cache/chino-rpc-runtime.json"
TEST_STATE_FILE = Path.home() / ".cache/chino-rpc-test.json"
TRANSIENT_INSPECT_CLASSES = {"vesktop", "discord", "krunner", "systemsettings", "plasmashell"}

# Verified public HTTP 200 image/png URLs (Discord Rich Presence rejects SVGs and local file:// paths)
EXTERNAL_ASSETS: dict[str, str] = {
    "workstation": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/arch-linux.png",
    "pomodoro_focus": "https://cdn.jsdelivr.net/gh/twitter/twemoji@latest/assets/72x72/2615.png",
    "pomodoro_break": "https://cdn.jsdelivr.net/gh/twitter/twemoji@latest/assets/72x72/1f33f.png",
    "mpris_fallback": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/music.png",
    "spotify": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/spotify.png",
    "youtube_music": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/youtube-music.png",
    "youtube": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/youtube.png",
    "firefox": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/firefox.png",
    "code_oss": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/visual-studio-code.png",
    "kitty": "https://raw.githubusercontent.com/kovidgoyal/kitty/master/logo/kitty.png",
    "terminal": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/terminal.png",
    "neovim": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/neovim.png",
    "jetbrains": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/jetbrains-toolbox.png",
    "obsidian": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/obsidian.png",
    "antigravity": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/visual-studio-code.png",
    "devenv": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/docker.png",
    "arch_kde": "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/arch-linux.png",
}

GITHUB_ICON_FILES: dict[str, str] = {
    "workstation": "chino-workstation.png",
    "pomodoro_focus": "pomodoro-focus.png",
    "pomodoro_break": "pomodoro-break.png",
    "mpris_fallback": "chino-music.png",
    "devenv": "devenv-docker.png",
    "arch_kde": "arch-kde.png",
}

PORTAL_ASSET_KEYS: dict[str, str] = {
    "workstation": "chino_workstation",
    "pomodoro_focus": "pomodoro_focus",
    "pomodoro_break": "pomodoro_break",
    "mpris_fallback": "chino_music",
    "spotify": "chino_music",
    "youtube_music": "chino_music",
    "youtube": "chino_music",
    "firefox": "chino_music",
    "code_oss": "chino_workstation",
    "kitty": "chino_workstation",
    "terminal": "chino_workstation",
    "neovim": "chino_workstation",
    "jetbrains": "chino_workstation",
    "obsidian": "chino_workstation",
    "antigravity": "chino_workstation",
    "devenv": "devenv_docker",
    "arch_kde": "arch_kde",
}

DEFAULT_CONFIG: dict[str, Any] = {
    "enabled": True,
    "client_id": DEFAULT_CLIENT_ID,
    "poll_interval": 4.0,
    "priority": ["pomodoro", "mpris", "dev_context"],
    "display": {
        "pomodoro": True,
        "pomodoro_note": True,
        "pomodoro_timer": True,
        "mpris": True,
        "mpris_title": True,
        "mpris_artist": True,
        "mpris_album_art": True,
        "mpris_timestamps": True,
        "mpris_player_name": True,
        "dev_context": True,
        "dev_app_name": True,
        "dev_project_name": False,
        "dev_devenv_count": True,
        "dev_timestamps": True,
        "dev_grace_seconds": 120,
        "small_icon": True,
        "idle_fallback": False,
        "status_display_type": 2,
    },
    "privacy": {
        "redact_project_names": [],
        "redact_keywords": ["secret", "private", "token", "password"],
        "skip_players": ["vesktop", "discord", "chromium"],
        "allowed_dev_apps": [
            "code-oss",
            "code",
            "kitty",
            "kitty-scratchpad",
            "neovim",
            "neovide",
            "zed",
            "jetbrains",
            "antigravity",
            "obsidian",
        ],
    },
    "branding": {
        "app_name_pomodoro": "Rabbit House Timer",
        "app_name_mpris": "Rabbit House Audio",
        "app_name_dev": "Chino Workstation",
        "idle_details": "Chino Workstation",
        "idle_state": "Arch Linux · KDE Plasma",
        "asset_mode": "auto",  # auto | external | github_raw | discord_portal
        "github_raw_base": "https://raw.githubusercontent.com/GorudenTaiga/KDE-Chino/main/assets/rpc-icons",
        "github_repo_public": False,
        "images": {k: "" for k in (
            "workstation", "pomodoro_focus", "pomodoro_break", "mpris_fallback",
            "code_oss", "kitty", "neovim", "jetbrains", "obsidian", "antigravity",
            "devenv", "arch_kde",
        )},
        "buttons": [],
    },
}

PRESETS: dict[str, dict[str, Any]] = {
    "full": {
        "enabled": True,
        "display": {
            "pomodoro": True, "pomodoro_note": True, "pomodoro_timer": True,
            "mpris": True, "mpris_title": True, "mpris_artist": True,
            "mpris_album_art": True, "mpris_timestamps": True, "mpris_player_name": True,
            "dev_context": True, "dev_app_name": True, "dev_project_name": True,
            "dev_devenv_count": True, "dev_timestamps": True,
            "small_icon": True, "idle_fallback": True,
        },
    },
    "balanced": {
        "enabled": True,
        "display": {
            "pomodoro": True, "pomodoro_note": True, "pomodoro_timer": True,
            "mpris": True, "mpris_title": True, "mpris_artist": True,
            "mpris_album_art": True, "mpris_timestamps": True, "mpris_player_name": True,
            "dev_context": True, "dev_app_name": True, "dev_project_name": False,
            "dev_devenv_count": True, "dev_timestamps": True,
            "small_icon": True, "idle_fallback": False,
        },
    },
    "privacy": {
        "enabled": True,
        "display": {
            "pomodoro": True, "pomodoro_note": False, "pomodoro_timer": False,
            "mpris": True, "mpris_title": False, "mpris_artist": False,
            "mpris_album_art": False, "mpris_timestamps": False, "mpris_player_name": False,
            "dev_context": True, "dev_app_name": False, "dev_project_name": False,
            "dev_devenv_count": False, "dev_timestamps": False,
            "small_icon": True, "idle_fallback": False,
        },
    },
    "minimal": {
        "enabled": True,
        "display": {
            "pomodoro": True, "pomodoro_note": False, "pomodoro_timer": True,
            "mpris": True, "mpris_title": True, "mpris_artist": False,
            "mpris_album_art": False, "mpris_timestamps": False, "mpris_player_name": True,
            "dev_context": False, "dev_app_name": False, "dev_project_name": False,
            "dev_devenv_count": False, "dev_timestamps": False,
            "small_icon": False, "idle_fallback": False,
        },
    },
    "focus-only": {
        "enabled": True,
        "display": {
            "pomodoro": True, "pomodoro_note": True, "pomodoro_timer": True,
            "mpris": False, "dev_context": False, "small_icon": True, "idle_fallback": False,
        },
    },
    "music-only": {
        "enabled": True,
        "display": {
            "pomodoro": False, "mpris": True, "mpris_title": True, "mpris_artist": True,
            "mpris_album_art": True, "mpris_timestamps": True, "mpris_player_name": True,
            "dev_context": False, "small_icon": True, "idle_fallback": False,
        },
    },
}

TOGGLE_LABELS: list[tuple[str, str]] = [
    ("enabled", "Master Rich Presence Aktif"),
    ("display.pomodoro", "Tampilkan Pomodoro Timer"),
    ("display.pomodoro_note", "Pomodoro: Tampilkan Catatan Tugas"),
    ("display.pomodoro_timer", "Pomodoro: Tampilkan Countdown"),
    ("display.mpris", "Tampilkan Musik / Media Aktif (MPRIS)"),
    ("display.mpris_title", "Musik: Tampilkan Judul Lagu"),
    ("display.mpris_artist", "Musik: Tampilkan Nama Artis/Album"),
    ("display.mpris_album_art", "Musik: Tampilkan Cover Album"),
    ("display.mpris_timestamps", "Musik: Tampilkan Durasi Lagu"),
    ("display.mpris_player_name", "Musik: Tampilkan Nama Player"),
    ("display.dev_context", "Tampilkan Status Coding / Workstation"),
    ("display.dev_app_name", "Workstation: Tampilkan Nama Editor/Terminal"),
    ("display.dev_project_name", "Workstation: Tampilkan Nama Project/Folder"),
    ("display.dev_devenv_count", "Workstation: Tampilkan Jumlah Container DevEnv"),
    ("display.dev_timestamps", "Workstation: Tampilkan Timer Durasi Kerja"),
    ("display.small_icon", "Tampilkan Badge Kecil (OS / DevEnv / Player)"),
    ("display.idle_fallback", "Tampilkan Status Idle Saat Tidak Coding/Musik"),
]

_RUNNING = True
_DEV_SESSION_START = int(time.time())
_LAST_DEV_CACHE: dict[str, Any] = {"activity": None, "at": 0.0}


def _handle_sig(_signum: int, _frame: Any) -> None:
    global _RUNNING
    _RUNNING = False


signal.signal(signal.SIGTERM, _handle_sig)
signal.signal(signal.SIGINT, _handle_sig)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_config(path: Path = CONFIG_FILE) -> dict[str, Any]:
    """Load configuration, merging defaults and migrating legacy top-level keys."""
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                # Support legacy flat config {pomodoro, mpris, dev_context}
                for legacy_key in ("pomodoro", "mpris", "dev_context"):
                    if legacy_key in raw and isinstance(raw[legacy_key], bool):
                        cfg["display"][legacy_key] = raw[legacy_key]
                cleaned = {k: v for k, v in raw.items() if k not in ("pomodoro", "mpris", "dev_context")}
                cfg = _deep_merge(cfg, cleaned)
        except Exception:
            pass
    return cfg


def save_config(cfg: dict[str, Any], path: Path = CONFIG_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _write_runtime(data: dict[str, Any]) -> None:
    try:
        RUNTIME_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = RUNTIME_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, RUNTIME_FILE)
    except Exception:
        pass


class DiscordIPC:
    def __init__(self, client_id: str) -> None:
        self.client_id = str(client_id).strip()
        self.sock: socket.socket | None = None
        self.connected_socket: str = ""
        self.last_error: str = ""
        self.last_ack_ok: bool = False
        self.last_dispatch: dict[str, Any] = {}

    def _find_sockets(self) -> list[str]:
        uid = os.getuid()
        runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}"
        patterns = [
            f"{runtime}/discord-ipc-*",
            f"/run/user/{uid}/discord-ipc-*",
            "/tmp/discord-ipc-*",
            f"/run/user/{uid}/app/dev.vencord.Vesktop/discord-ipc-*",
            f"/run/user/{uid}/app/com.discordapp.Discord/discord-ipc-*",
        ]
        seen: list[str] = []
        for pat in patterns:
            for p in sorted(glob.glob(pat)):
                if p not in seen:
                    seen.append(p)
        return seen

    def connect(self) -> bool:
        self.close()
        if not re.fullmatch(r"\d{17,22}", self.client_id):
            self.last_error = (
                f"Client ID tidak valid ({self.client_id!r}): harus berupa 17-22 digit angka Application ID Discord"
            )
            return False

        sockets = self._find_sockets()
        if not sockets:
            self.last_error = (
                "Tidak ada socket discord-ipc-* (/run/user/*/discord-ipc-*). "
                "Pastikan Vesktop berjalan dan 'Enable Rich Presence via arRPC' diaktifkan."
            )
            return False

        errors: list[str] = []
        for path in sockets:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(3.0)
            try:
                s.connect(path)
                self._send(s, 0, {"v": 1, "client_id": self.client_id})
                op, resp = self._recv(s)
                if op == 1 and resp.get("cmd") == "DISPATCH":
                    self.sock = s
                    self.connected_socket = path
                    self.last_error = ""
                    self.last_dispatch = resp.get("data", {}) if isinstance(resp.get("data"), dict) else {}
                    return True
                errors.append(f"{path}: handshake {resp}")
            except Exception as exc:
                errors.append(f"{path}: {type(exc).__name__}: {exc}")
            try:
                s.close()
            except Exception:
                pass
        self.last_error = "; ".join(errors) if errors else "Gagal terhubung ke socket discord-ipc"
        return False

    def close(self) -> None:
        if self.sock is not None:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
        self.connected_socket = ""

    def _send(self, sock: socket.socket, opcode: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        sock.sendall(struct.pack("<II", opcode, len(raw)) + raw)

    def _recv(self, sock: socket.socket) -> tuple[int, dict[str, Any]]:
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

    def set_activity(self, activity: dict[str, Any] | None) -> bool:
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
            if resp.get("evt") == "ERROR":
                msg = resp.get("data", {}).get("message") if isinstance(resp.get("data"), dict) else str(resp)
                self.last_error = f"SET_ACTIVITY ERROR: {msg}"
                self.last_ack_ok = False
                return False
            self.last_error = ""
            self.last_ack_ok = True
            return True
        except Exception as exc:
            self.last_error = f"SET_ACTIVITY {type(exc).__name__}: {exc}"
            self.last_ack_ok = False
            self.close()
            return False


def resolve_asset(key: str, cfg: dict[str, Any], override_url: str = "") -> str:
    """Resolve an icon asset URL or Discord Portal key without ever falling back to empty."""
    if override_url and override_url.startswith(("https://", "http://", "mp:")):
        return override_url[:256]

    branding = cfg.get("branding", {})
    custom_map = branding.get("images", {})
    custom = str(custom_map.get(key) or "").strip()
    if custom:
        return custom[:256]

    mode = str(branding.get("asset_mode") or "auto").lower()
    if mode == "discord_portal":
        return PORTAL_ASSET_KEYS.get(key, "chino_workstation")[:256]

    repo_public = bool(branding.get("github_repo_public", False))
    base = str(branding.get("github_raw_base") or "").rstrip("/")
    use_github = (mode == "github_raw" or (mode == "auto" and repo_public)) and base.startswith("https://")
    if use_github and key in GITHUB_ICON_FILES:
        return f"{base}/{GITHUB_ICON_FILES[key]}"[:256]

    return EXTERNAL_ASSETS.get(key, EXTERNAL_ASSETS["arch_kde"])[:256]


def build_assets(
    cfg: dict[str, Any],
    large_key: str,
    large_text: str,
    small_key: str = "arch_kde",
    small_text: str = "Arch Linux · KDE Wayland",
    large_url_override: str = "",
) -> dict[str, str]:
    assets: dict[str, str] = {
        "large_image": resolve_asset(large_key, cfg, large_url_override),
        "large_text": (large_text or "Chino Workstation")[:128],
    }
    if cfg.get("display", {}).get("small_icon", True) and small_key:
        assets["small_image"] = resolve_asset(small_key, cfg)
        assets["small_text"] = (small_text or "Arch Linux")[:128]
    return assets


def build_buttons(cfg: dict[str, Any]) -> list[dict[str, str]]:
    raw = cfg.get("branding", {}).get("buttons", [])
    out: list[dict[str, str]] = []
    if not isinstance(raw, list):
        return out
    for item in raw[:2]:
        if isinstance(item, dict):
            label = str(item.get("label") or "").strip()[:32]
            url = str(item.get("url") or "").strip()[:512]
            if label and url.startswith(("https://", "http://")):
                out.append({"label": label, "url": url})
    return out


def _attach_extras(act: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    btns = build_buttons(cfg)
    if btns:
        act["buttons"] = btns
    return act


def get_pomodoro_activity(cfg: dict[str, Any], state_path: Path = POMODORO_STATE) -> dict[str, Any] | None:
    if not state_path.is_file():
        return None
    try:
        st = json.loads(state_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not st.get("running"):
        return None
    now = int(time.time())
    end_epoch = int(st.get("endEpoch") or 0)
    if end_epoch <= now:
        return None

    disp = cfg.get("display", {})
    brand = cfg.get("branding", {})
    mode = str(st.get("mode") or "focus")
    note = str(st.get("note") or "").strip()

    is_break = mode in ("short", "long")
    labels = {
        "focus": "☕ Fokus (Rabbit House)",
        "deep": "☕ Deep Focus Session",
        "short": "🌿 Istirahat Singkat",
        "long": "🌿 Istirahat Panjang",
    }
    if disp.get("pomodoro_note", True) and note:
        state_line = note
    else:
        state_line = "Istirahat Sebentar" if is_break else "Arch KDE · Fokus Produktif"

    asset_key = "pomodoro_break" if is_break else "pomodoro_focus"
    act: dict[str, Any] = {
        "type": 0,
        "name": str(brand.get("app_name_pomodoro") or "Rabbit House Timer")[:128],
        "details": labels.get(mode, "☕ Rabbit House Timer")[:128],
        "state": state_line[:128],
        "assets": build_assets(
            cfg,
            large_key=asset_key,
            large_text="Rabbit House Break" if is_break else "Rabbit House Focus",
            small_key="arch_kde",
            small_text="Arch KDE · Wayland",
        ),
    }
    if disp.get("pomodoro_timer", True):
        act["timestamps"] = {"end": end_epoch}
    return _attach_extras(act, cfg)


def _match_mpris_icon(player_low: str) -> str:
    if "spotify" in player_low:
        return "spotify"
    if "youtube" in player_low and "music" in player_low:
        return "youtube_music"
    if "youtube" in player_low or "mpv" in player_low:
        return "youtube" if "youtube" in player_low else "mpris_fallback"
    if "firefox" in player_low:
        return "firefox"
    return "mpris_fallback"


def _query_mpris_lines() -> list[str]:
    if not shutil.which("playerctl"):
        return []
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
        return out.splitlines()
    except Exception:
        return []


def get_mpris_activity(cfg: dict[str, Any], lines: list[str] | None = None) -> dict[str, Any] | None:
    disp = cfg.get("display", {})
    priv = cfg.get("privacy", {})
    brand = cfg.get("branding", {})
    skip_players = [str(x).lower() for x in priv.get("skip_players", [])]

    raw_lines = _query_mpris_lines() if lines is None else lines
    for line in raw_lines:
        parts = line.split("\x1f")
        if len(parts) < 8:
            continue
        status, player, title, artist, album, length_us, pos_us, art_url = [p.strip() for p in parts[:8]]
        if status != "Playing" or not title:
            continue
        p_low = player.lower()
        if any(skip in p_low for skip in skip_players):
            continue

        nice_player = {
            "spotify": "Spotify",
            "mpv": "mpv",
            "vlc": "VLC",
            "firefox": "Firefox Media",
            "amberol": "Amberol",
            "elisa": "Elisa",
            "youtube-music": "YouTube Music",
        }.get(p_low, player.capitalize() or "Music")

        player_display = nice_player if disp.get("mpris_player_name", True) else str(brand.get("app_name_mpris") or "Rabbit House Audio")
        details_text = title if disp.get("mpris_title", True) else "Mendengarkan Musik"
        if disp.get("mpris_artist", True):
            state_text = f"oleh {artist}" if artist else (album or player_display)
        else:
            state_text = player_display

        player_icon_key = _match_mpris_icon(p_low)
        use_art = disp.get("mpris_album_art", True) and art_url.startswith(("https://", "http://"))
        if use_art:
            assets = build_assets(
                cfg,
                large_key=player_icon_key,
                large_text=(album or (title if disp.get("mpris_title", True) else player_display)),
                small_key=player_icon_key,
                small_text=player_display,
                large_url_override=art_url,
            )
        else:
            assets = build_assets(
                cfg,
                large_key=player_icon_key if disp.get("mpris_player_name", True) else "mpris_fallback",
                large_text=player_display,
                small_key="arch_kde",
                small_text="Arch KDE · Audio",
            )

        act: dict[str, Any] = {
            "type": 2,
            "name": player_display[:128],
            "status_display_type": int(disp.get("status_display_type", 2) or 2),
            "details": details_text[:128],
            "state": state_text[:128],
            "assets": assets,
        }
        if disp.get("mpris_timestamps", True):
            try:
                dur_s = int(length_us) // 1_000_000 if length_us else 0
                pos_s = int(pos_us) // 1_000_000 if pos_us else 0
                if dur_s > 0:
                    now = int(time.time())
                    start_s = ((now - pos_s) // 5) * 5
                    act["timestamps"] = {"start": start_s, "end": start_s + dur_s}
            except ValueError:
                pass
        return _attach_extras(act, cfg)
    return None


def _get_active_window_info() -> tuple[str, str]:
    if not shutil.which("kdotool"):
        return "", ""
    try:
        wid = subprocess.check_output(
            ["kdotool", "getactivewindow"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
        ).strip()
        if not wid:
            return "", ""
        cls = subprocess.check_output(
            ["kdotool", "getwindowclassname", wid],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
        ).strip().lower()
        title = subprocess.check_output(
            ["kdotool", "getwindowname", wid],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
        ).strip()
        return cls, title
    except Exception:
        return "", ""


def _count_devenv_containers() -> int:
    if not shutil.which("docker"):
        return 0
    try:
        cnt = subprocess.check_output(
            ["docker", "ps", "--filter", "name=dev-", "-q"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
        ).strip()
        return len([x for x in cnt.splitlines() if x.strip()]) if cnt else 0
    except Exception:
        return 0


def _sanitize_project_name(title: str, cfg: dict[str, Any]) -> str:
    """Extract clean workspace/folder hint from window title while respecting redaction rules."""
    if not title:
        return ""
    candidate = re.sub(
        r"\s+[—-]\s+(Code - OSS|Visual Studio Code|Antigravity|Obsidian|Zed)$",
        "",
        title.strip(),
        flags=re.IGNORECASE,
    ).strip()
    for sep in (" — ", " - "):
        if sep in candidate:
            parts = [p.strip() for p in candidate.split(sep) if p.strip()]
            if parts:
                candidate = parts[-1]
            break
    candidate = re.sub(r"^(nvim|vim|hx|zellij)\s+", "", candidate, flags=re.IGNORECASE).strip()
    if len(candidate) < 2 or candidate.lower() in {"visual studio code", "code - oss", "kitty", "neovim"}:
        return ""

    priv = cfg.get("privacy", {})
    low = candidate.lower()
    for hidden in priv.get("redact_project_names", []):
        if hidden and str(hidden).lower() in low:
            return "Private Workspace"
    for kw in priv.get("redact_keywords", []):
        if kw and str(kw).lower() in low:
            return "Private Workspace"
    return candidate[:48]


def _classify_dev_app(cls: str, title: str) -> tuple[str, str, str]:
    """Return (normalized_id, display_label, asset_key)."""
    title_low = title.lower()
    if "antigravity" in cls or "antigravity" in title_low:
        return "antigravity", "Ngoding di Antigravity", "antigravity"
    if cls in ("code-oss", "code"):
        return cls, "Ngoding di Code - OSS", "code_oss"
    if cls.startswith("neovide") or ("nvim" in title_low and cls.startswith("kitty")) or cls == "neovim":
        return "neovim", "Ngoding di Neovim", "neovim"
    if cls.startswith("kitty"):
        return "kitty", "Terminal (Kitty / Zellij)", "kitty"
    if cls.startswith("jetbrains"):
        return "jetbrains", "Ngoding di JetBrains IDE", "jetbrains"
    if cls == "obsidian":
        return "obsidian", "Catatan di Obsidian", "obsidian"
    if cls == "zed":
        return "zed", "Ngoding di Zed", "terminal"
    return cls, f"Ngoding di {cls}", "workstation"


def get_dev_activity(
    cfg: dict[str, Any],
    window_info: tuple[str, str] | None = None,
    container_count: int | None = None,
) -> dict[str, Any] | None:
    live_mode = window_info is None
    cls, title = _get_active_window_info() if live_mode else window_info
    disp = cfg.get("display", {})
    grace_sec = max(0, int(disp.get("dev_grace_seconds", 120) or 0))
    now_mono = time.monotonic()

    if live_mode and (cls in TRANSIENT_INSPECT_CLASSES or not cls):
        cached = _LAST_DEV_CACHE.get("activity")
        age = now_mono - float(_LAST_DEV_CACHE.get("at") or 0.0)
        if cached is not None and (cls in TRANSIENT_INSPECT_CLASSES or age <= grace_sec):
            return cached
        return None

    if not cls:
        return None

    priv = cfg.get("privacy", {})
    brand = cfg.get("branding", {})
    allowed = [str(x).lower() for x in priv.get("allowed_dev_apps", [])]

    norm_app, app_label, asset_key = _classify_dev_app(cls, title)
    matched = (
        cls in allowed
        or norm_app in allowed
        or any(cls.startswith(prefix) for prefix in allowed if prefix)
    )
    if not matched:
        if live_mode:
            cached = _LAST_DEV_CACHE.get("activity")
            age = now_mono - float(_LAST_DEV_CACHE.get("at") or 0.0)
            if cached is not None and age <= grace_sec:
                return cached
        return None

    if disp.get("dev_app_name", True):
        details = app_label
        large_key = asset_key
        large_text = app_label
    else:
        details = "Sedang Bekerja / Coding"
        large_key = "workstation"
        large_text = str(brand.get("app_name_dev") or "Chino Workstation")

    if disp.get("dev_project_name", False):
        proj = _sanitize_project_name(title, cfg)
        if proj:
            details = f"{details} · {proj}" if disp.get("dev_app_name", True) else f"Project: {proj}"

    n_containers = _count_devenv_containers() if container_count is None else container_count
    show_devenv = disp.get("dev_devenv_count", True) and n_containers > 0
    if show_devenv:
        state = f"DevEnv aktif ({n_containers} container) · KDE Wayland"
        small_key = "devenv"
        small_text = f"Docker DevEnv ({n_containers} aktif)"
    else:
        state = "Arch Linux · KDE Wayland"
        small_key = "arch_kde"
        small_text = "Arch Linux · KDE Wayland"

    act: dict[str, Any] = {
        "type": 0,
        "name": str(brand.get("app_name_dev") or "Chino Workstation")[:128],
        "details": details[:128],
        "state": state[:128],
        "assets": build_assets(
            cfg,
            large_key=large_key,
            large_text=large_text,
            small_key=small_key,
            small_text=small_text,
        ),
    }
    if disp.get("dev_timestamps", True):
        act["timestamps"] = {"start": _DEV_SESSION_START}
    final_act = _attach_extras(act, cfg)
    if live_mode:
        _LAST_DEV_CACHE["activity"] = final_act
        _LAST_DEV_CACHE["at"] = now_mono
    return final_act


def get_idle_activity(cfg: dict[str, Any]) -> dict[str, Any] | None:
    if not cfg.get("display", {}).get("idle_fallback", False):
        return None
    brand = cfg.get("branding", {})
    return _attach_extras({
        "type": 0,
        "name": str(brand.get("app_name_dev") or "Chino Workstation")[:128],
        "details": str(brand.get("idle_details") or "Chino Workstation")[:128],
        "state": str(brand.get("idle_state") or "Arch Linux · KDE Plasma")[:128],
        "assets": build_assets(
            cfg,
            large_key="workstation",
            large_text="Chino Workstation · Arch KDE",
            small_key="arch_kde",
            small_text="Catppuccin Mocha",
        ),
    }, cfg)


def compute_activity(cfg: dict[str, Any]) -> dict[str, Any] | None:
    if not cfg.get("enabled", True):
        return None
    if TEST_STATE_FILE.is_file():
        try:
            tdata = json.loads(TEST_STATE_FILE.read_text(encoding="utf-8"))
            if int(tdata.get("expires_at") or 0) > int(time.time()) and isinstance(tdata.get("activity"), dict):
                return tdata["activity"]
        except Exception:
            pass
    disp = cfg.get("display", {})
    providers = {
        "pomodoro": lambda: get_pomodoro_activity(cfg) if disp.get("pomodoro", True) else None,
        "mpris": lambda: get_mpris_activity(cfg) if disp.get("mpris", True) else None,
        "dev_context": lambda: get_dev_activity(cfg) if disp.get("dev_context", True) else None,
    }
    for source in cfg.get("priority", ["pomodoro", "mpris", "dev_context"]):
        fn = providers.get(source)
        if fn is not None:
            act = fn()
            if act is not None:
                return act
    return get_idle_activity(cfg)


def _set_dotted_key(cfg: dict[str, Any], key: str, raw_val: str) -> Any:
    val_low = raw_val.strip().lower()
    if val_low in ("true", "1", "on", "yes"):
        parsed: Any = True
    elif val_low in ("false", "0", "off", "no"):
        parsed = False
    elif key == "priority":
        parsed = [p.strip() for p in raw_val.split(",") if p.strip()]
    elif re.fullmatch(r"\d+(\.\d+)?", raw_val.strip()) and key != "client_id":
        parsed = float(raw_val) if "." in raw_val else int(raw_val)
    elif raw_val.strip().startswith(("[", "{")):
        parsed = json.loads(raw_val)
    else:
        parsed = raw_val.strip()

    # Shorthand: allow bare display key like "pomodoro_note"
    if "." not in key and key in cfg.get("display", {}):
        key = f"display.{key}"

    parts = key.split(".")
    cur: Any = cfg
    for part in parts[:-1]:
        if part not in cur or not isinstance(cur[part], dict):
            cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = parsed
    return parsed


def _resolve_toggle_key(cfg: dict[str, Any], target: str) -> str | None:
    if target == "enabled":
        return "enabled"
    if target.startswith("display.") and target[8:] in cfg.get("display", {}):
        return target
    if target in cfg.get("display", {}):
        return f"display.{target}"
    return None


def _get_dotted_bool(cfg: dict[str, Any], path: str) -> bool:
    cur: Any = cfg
    for part in path.split("."):
        if not isinstance(cur, dict):
            return False
        cur = cur.get(part)
    return bool(cur)


def _service_active() -> bool:
    if not shutil.which("systemctl"):
        return False
    res = subprocess.run(
        ["systemctl", "--user", "is-active", "--quiet", "chino-discord-rpc.service"],
        stderr=subprocess.DEVNULL,
    )
    return res.returncode == 0


def _read_runtime() -> dict[str, Any]:
    if RUNTIME_FILE.is_file():
        try:
            data = json.loads(RUNTIME_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def cmd_status(cfg: dict[str, Any], as_json: bool = False) -> int:
    act = compute_activity(cfg)
    active = _service_active()
    rt = _read_runtime()
    if as_json:
        print(json.dumps({
            "service_active": active,
            "runtime": rt,
            "config_path": str(CONFIG_FILE),
            "config": cfg,
            "preview_activity": act,
        }, indent=2, ensure_ascii=False))
        return 0

    c_cyan, c_green, c_red, c_yellow, c_dim, c_rst = "\033[36m", "\033[32m", "\033[31m", "\033[33m", "\033[2m", "\033[0m"
    svc_badge = f"{c_green}AKTIF{c_rst}" if active else f"{c_red}NONAKTIF{c_rst}"
    ipc_ok = bool(rt.get("connected"))
    if rt:
        ipc_badge = (
            f"{c_green}TERHUBUNG{c_rst} ({rt.get('socket_path')})"
            if ipc_ok
            else f"{c_red}GAGAL{c_rst} ({rt.get('last_error') or 'unknown'})"
        )
    else:
        ipc_badge = f"{c_yellow}BELUM ADA TELEMETRI{c_rst} (jalankan: chino-rpc doctor)"

    print(f"{c_cyan}=== Chino Vesktop Rich Presence ==={c_rst}")
    print(f"Service   : {svc_badge}  |  Master Config: {'ON' if cfg.get('enabled') else 'OFF'}")
    print(f"IPC Status: {ipc_badge}")
    print(f"Client ID : {cfg.get('client_id')}  |  Asset Mode: {cfg['branding'].get('asset_mode')} (GitHub public={cfg['branding'].get('github_repo_public')})")
    print(f"Prioritas : {' -> '.join(cfg.get('priority', []))}")
    print(f"\n{c_cyan}Elemen yang Ditampilkan:{c_rst}")
    for key, desc in TOGGLE_LABELS:
        val = _get_dotted_bool(cfg, key)
        mark = f"{c_green}[ON ]{c_rst}" if val else f"{c_dim}[OFF]{c_rst}"
        print(f"  {mark} {key:<28} {desc}")
    print(f"\n{c_cyan}Preview Payload Saat Ini:{c_rst}")
    print(json.dumps(act, indent=2, ensure_ascii=False))
    return 0


def cmd_doctor(cfg: dict[str, Any]) -> int:
    c_cyan, c_green, c_red, c_yellow, c_rst = "\033[36m", "\033[32m", "\033[31m", "\033[33m", "\033[0m"
    ok_tag = f"{c_green}[OK ]{c_rst}"
    warn_tag = f"{c_yellow}[WRN]{c_rst}"
    fail_tag = f"{c_red}[ERR]{c_rst}"
    fixes: list[str] = []

    print(f"{c_cyan}=== Chino RPC Doctor (Diagnostik Koneksi Vesktop) ==={c_rst}")

    # 1. Client ID validation
    cid = str(cfg.get("client_id") or "").strip()
    if re.fullmatch(r"\d{17,22}", cid):
        print(f"{ok_tag} Client ID valid: {cid}")
    else:
        print(f"{fail_tag} Client ID tidak valid: {cid!r} (harus 17-22 digit angka dari Developer Portal)")
        fixes.append("Jalankan: chino-rpc set client_id <APPLICATION_ID_ANGKA>  (atau 383226320970055681 untuk default)")

    # 2. Deployed script vs repo check
    deployed = Path.home() / ".local/bin/chino-discord-rpc.py"
    repo_script = Path(__file__).resolve()
    if not deployed.is_file():
        print(f"{fail_tag} Script daemon belum terpasang di {deployed}")
        fixes.append("Jalankan: cd ~/Projects/arch-setup && python3 apply-v2-desktop.py --preserve-kwin")
    elif deployed != repo_script and deployed.read_bytes() != repo_script.read_bytes():
        print(f"{warn_tag} {deployed} berbeda dengan versi terbaru di repo!")
        fixes.append("Jalankan: cd ~/Projects/arch-setup && python3 apply-v2-desktop.py --preserve-kwin")
    else:
        print(f"{ok_tag} Daemon script sinkron di {deployed}")

    # 3. systemd service check
    if _service_active():
        print(f"{ok_tag} systemd service chino-discord-rpc.service berjalan")
    else:
        print(f"{fail_tag} systemd service chino-discord-rpc.service tidak aktif")
        fixes.append("Jalankan: systemctl --user enable --now chino-discord-rpc.service")

    # 4. Vesktop process & arRPC setting
    vesktop_procs = subprocess.run(["pgrep", "-fa", "vesktop"], capture_output=True, text=True)
    if vesktop_procs.returncode == 0 and vesktop_procs.stdout.strip():
        print(f"{ok_tag} Vesktop sedang berjalan")
    else:
        print(f"{fail_tag} Vesktop tidak berjalan")
        fixes.append("Buka Vesktop terlebih dahulu sebelum menguji Rich Presence")

    v_app_cfg = Path.home() / ".config/vesktop/settings.json"
    if v_app_cfg.is_file():
        try:
            vdata = json.loads(v_app_cfg.read_text(encoding="utf-8"))
            if vdata.get("arRPC") is True:
                print(f"{ok_tag} Vesktop settings.json: arRPC = true")
            else:
                print(f"{fail_tag} Vesktop settings.json: arRPC belum true ({vdata.get('arRPC')!r})")
                fixes.append("Di Vesktop -> Settings -> Vesktop Settings -> aktifkan 'Enable Rich Presence via arRPC' (atau jalankan apply-v2-desktop.py --preserve-kwin), lalu restart Vesktop")
        except Exception as exc:
            print(f"{warn_tag} Gagal baca {v_app_cfg}: {exc}")
    else:
        print(f"{warn_tag} {v_app_cfg} belum ada; cek di UI Vesktop -> Settings -> Vesktop Settings -> Enable Rich Presence via arRPC")

    v_plugin_cfg = Path.home() / ".config/vesktop/settings/settings.json"
    if v_plugin_cfg.is_file():
        try:
            pdata = json.loads(v_plugin_cfg.read_text(encoding="utf-8")).get("plugins", {})
            wrp = pdata.get("WebRichPresence (arRPC)", {})
            if wrp.get("enabled") is True:
                print(f"{warn_tag} Plugin Vencord WebRichPresence (arRPC) aktif — matikan jika memakai arRPC bawaan Vesktop agar tidak bentrok")
                fixes.append("Matikan plugin 'WebRichPresence' di Settings -> Plugins (cukup pakai 'Enable Rich Presence via arRPC' di Vesktop Settings)")
            else:
                print(f"{ok_tag} Plugin Vencord WebRichPresence (arRPC) nonaktif (tidak bentrok dengan arRPC bawaan)")
        except Exception:
            pass

    # 5. Live IPC socket + SET_ACTIVITY handshake test
    probe = DiscordIPC(cid)
    sockets = probe._find_sockets()
    if sockets:
        print(f"{ok_tag} Socket IPC ditemukan: {', '.join(sockets)}")
    else:
        print(f"{fail_tag} Tidak ada socket discord-ipc-* di $XDG_RUNTIME_DIR maupun /tmp")
        fixes.append("Pastikan bukan memakai Vesktop Flatpak & tidak ada proses discord resmi yang bentrok; hapus sisa socket lama `rm -f $XDG_RUNTIME_DIR/discord-ipc-*` lalu restart Vesktop")

    if probe.connect():
        print(f"{ok_tag} Handshake DISPATCH ke {probe.connected_socket} berhasil!")
        test_act = {
            "type": 0,
            "details": "Chino RPC Diagnostic Probe",
            "state": "Uji koneksi Vesktop IPC berhasil",
            "assets": build_assets(cfg, "workstation", "Chino Workstation", "arch_kde", "Arch KDE"),
        }
        if probe.set_activity(test_act):
            print(f"{ok_tag} SET_ACTIVITY diterima oleh Vesktop (tidak ada ERROR)")
            probe.set_activity(compute_activity(cfg))
        else:
            print(f"{fail_tag} SET_ACTIVITY ditolak Vesktop: {probe.last_error}")
            fixes.append(f"Periksa respon error Vesktop: {probe.last_error}")
        probe.close()
    elif sockets:
        print(f"{fail_tag} Gagal handshake ke socket IPC: {probe.last_error}")
        fixes.append("Restart Vesktop (tutup total termasuk tray icon) agar arRPC membuka ulang discord-ipc-0")

    # 6. Asset mode & current activity check
    if cfg.get("branding", {}).get("asset_mode") == "discord_portal":
        print(f"{warn_tag} asset_mode='discord_portal': pastikan 6 asset PNG sudah diupload + Save Changes di Developer Portal -> Art Assets (propagasi Discord 5-15 menit)")
    act = compute_activity(cfg)
    if act is None:
        cls, _ = _get_active_window_info()
        print(f"{warn_tag} compute_activity() = None (jendela aktif: {cls or 'tidak terdeteksi'}, idle_fallback={cfg['display'].get('idle_fallback')})")
        print("      Tips: coba jalankan `chino-rpc test` untuk mengirim status uji selama 20 detik, atau aktifkan `chino-rpc toggle idle_fallback`.")
    else:
        print(f"{ok_tag} Aktivitas aktif siap kirim: {act.get('details')} — {act.get('state')}")

    print(f"\n{warn_tag} Pengingat di Vesktop: Settings -> Activity Privacy -> pastikan 'Share your detected activities with others' = ON!")
    if fixes:
        print(f"\n{c_cyan}Langkah Perbaikan yang Disarankan:{c_rst}")
        for idx, step in enumerate(fixes, 1):
            print(f"  {idx}. {step}")
        return 1
    print(f"\n{c_green}Semua jalur koneksi Vesktop Rich Presence sehat!{c_rst}")
    return 0


def cmd_test(cfg: dict[str, Any], seconds: int = 20) -> int:
    seconds = max(5, min(300, seconds))
    act = {
        "type": 0,
        "name": str(cfg.get("branding", {}).get("app_name_dev") or "Chino Workstation")[:128],
        "details": "☕ Chino RPC Test Connected!",
        "state": f"Uji Rich Presence aktif ({seconds}d) · Arch KDE",
        "assets": build_assets(cfg, "workstation", "Chino Workstation", "arch_kde", "Arch Linux · KDE Wayland"),
        "timestamps": {"end": int(time.time()) + seconds},
    }
    TEST_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    TEST_STATE_FILE.write_text(json.dumps({
        "expires_at": int(time.time()) + seconds,
        "activity": act,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    ipc = DiscordIPC(str(cfg.get("client_id") or DEFAULT_CLIENT_ID))
    if not ipc.connect():
        print(f"Gagal konek IPC langsung: {ipc.last_error}", file=sys.stderr)
        return 1
    ok = ipc.set_activity(act)
    err = ipc.last_error
    sock = ipc.connected_socket
    ipc.close()
    if not ok:
        print(f"SET_ACTIVITY ditolak oleh {sock}: {err}", file=sys.stderr)
        return 1
    print(f"OK! Status test dikirim via {sock} untuk {seconds} detik (Client ID: {cfg.get('client_id')}).")
    print("Cek profil Vesktop kamu sekarang — jika masih belum tampak, cek Settings -> Activity Privacy!")
    return 0


def cmd_setup_interactive(cfg: dict[str, Any]) -> int:
    while True:
        print("\033c", end="")
        print("=== Konfigurasi Vesktop Rich Presence (KDE-Chino) ===")
        print(f"Client ID : {cfg.get('client_id')}  |  Mode Aset: {cfg['branding'].get('asset_mode')}\n")
        for idx, (key, desc) in enumerate(TOGGLE_LABELS, 1):
            mark = "\033[32m[✓]\033[0m" if _get_dotted_bool(cfg, key) else "\033[31m[✗]\033[0m"
            print(f"  {idx:2d}. {mark} {desc}")
        print("\nPreset Cepat: [f] full  [b] balanced  [p] privacy  [m] minimal")
        print("Aksi Lain   : [c] ubah Client ID  [g] toggle GitHub Public Icons  [v] preview  [q] keluar")
        choice = input("\nPilih nomor toggle atau aksi: ").strip().lower()
        if choice in ("q", "exit", ""):
            break
        if choice.isdigit():
            n = int(choice)
            if 1 <= n <= len(TOGGLE_LABELS):
                path = TOGGLE_LABELS[n - 1][0]
                new_val = not _get_dotted_bool(cfg, path)
                _set_dotted_key(cfg, path, "true" if new_val else "false")
                save_config(cfg)
        elif choice in ("f", "b", "p", "m"):
            pmap = {"f": "full", "b": "balanced", "p": "privacy", "m": "minimal"}
            cfg = _deep_merge(cfg, PRESETS[pmap[choice]])
            save_config(cfg)
        elif choice == "c":
            cid = input("Masukkan Discord Application Client ID (kosong = batal): ").strip()
            if cid:
                cfg["client_id"] = cid
                save_config(cfg)
        elif choice == "g":
            cur = bool(cfg["branding"].get("github_repo_public", False))
            cfg["branding"]["github_repo_public"] = not cur
            save_config(cfg)
        elif choice == "v":
            print(json.dumps(compute_activity(cfg), indent=2, ensure_ascii=False))
            input("\nTekan Enter untuk lanjut...")
    return 0


def cmd_setup_app() -> int:
    icons_dir = Path(__file__).resolve().parent.parent / "assets/rpc-icons"
    print(f"""
Panduan Mengganti Nama App & Ikon Header Discord App (Pengganti Ikon VS Code / Discord):
  0. WAJIB dulu: deploy pembaruan repo ke sistem:
       cd ~/Projects/arch-setup && python3 apply-v2-desktop.py --preserve-kwin
  1. Buka https://discord.com/developers/applications -> "New Application"
  2. Beri nama misalnya "Chino Workstation" (atau "KDE-Chino")
  3. Di menu "General Information", upload App Icon dari:
       {icons_dir / 'chino-workstation.png'}
     lalu klik Save Changes.
  4. (Opsional) Di menu "Rich Presence -> Art Assets", upload PNG dari:
       {icons_dir}/
     dengan nama asset persis:
       chino_workstation, pomodoro_focus, pomodoro_break, chino_music, devenv_docker, arch_kde
     (WAJIB klik Save Changes & tunggu 5-15 menit agar Discord propagasi) lalu jalankan:
       chino-rpc set branding.asset_mode discord_portal
     *Catatan: Jika belum upload Art Assets, biarkan asset_mode=auto.*
  5. Salin Application ID (angka 17-20 digit di General Information) lalu jalankan:
       chino-rpc set client_id <APPLICATION_ID_KAMU>
     lalu verifikasi koneksi langsung dengan:
       chino-rpc doctor && chino-rpc test

Catatan Vesktop:
  - Pastikan Vesktop -> Settings -> Vesktop Settings -> "Enable Rich Presence via arRPC" = ON (lalu restart Vesktop).
  - Pastikan Settings -> Activity Privacy -> "Share your detected activities with others" = ON.
""".strip())
    return 0


def run_daemon() -> None:
    cfg = load_config()
    active_client_id = str(cfg.get("client_id") or DEFAULT_CLIENT_ID).strip()
    ipc = DiscordIPC(active_client_id)
    last_sent_key: str | None = "__init__"
    last_logged_err = ""

    while _RUNNING:
        cfg = load_config()
        desired_client_id = str(cfg.get("client_id") or DEFAULT_CLIENT_ID).strip()
        if desired_client_id != active_client_id:
            ipc.close()
            active_client_id = desired_client_id
            ipc = DiscordIPC(active_client_id)
            last_sent_key = "__init__"

        if ipc.sock is None:
            if not ipc.connect():
                if ipc.last_error and ipc.last_error != last_logged_err:
                    print(f"[chino-rpc] connect failed: {ipc.last_error}", file=sys.stderr, flush=True)
                    last_logged_err = ipc.last_error
                _write_runtime({
                    "connected": False,
                    "socket_path": "",
                    "client_id": active_client_id,
                    "last_error": ipc.last_error,
                    "last_ack_ok": False,
                    "updated_at": int(time.time()),
                })
                last_sent_key = "__init__"
                time.sleep(5.0)
                continue
            print(f"[chino-rpc] connected to {ipc.connected_socket} (client_id={active_client_id})", file=sys.stderr, flush=True)
            last_logged_err = ""

        act = compute_activity(cfg)
        key = json.dumps(act, sort_keys=True) if act is not None else "null"
        if key != last_sent_key:
            if ipc.set_activity(act):
                last_sent_key = key
                last_logged_err = ""
            else:
                if ipc.last_error and ipc.last_error != last_logged_err:
                    print(f"[chino-rpc] {ipc.last_error}", file=sys.stderr, flush=True)
                    last_logged_err = ipc.last_error
                last_sent_key = "__init__"

        _write_runtime({
            "connected": ipc.sock is not None,
            "socket_path": ipc.connected_socket,
            "client_id": active_client_id,
            "last_error": ipc.last_error,
            "last_ack_ok": ipc.last_ack_ok,
            "last_activity_details": (act.get("details") if isinstance(act, dict) else None),
            "updated_at": int(time.time()),
        })

        poll = max(2.0, min(60.0, float(cfg.get("poll_interval") or 4.0)))
        time.sleep(poll)

    if ipc.sock is not None:
        ipc.set_activity(None)
        ipc.close()


def main() -> int:
    invoked_as_cli = Path(sys.argv[0]).name == "chino-rpc"
    if len(sys.argv) == 1 and not invoked_as_cli:
        run_daemon()
        return 0

    parser = argparse.ArgumentParser(
        prog="chino-rpc",
        description="Konfigurasi & monitor Vesktop Rich Presence untuk KDE-Chino.",
    )
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("daemon", help="Jalankan daemon RPC di foreground")
    p_status = sub.add_parser("status", help="Lihat status, opsi aktif, dan preview RPC")
    p_status.add_argument("--json", action="store_true", help="Output JSON untuk integrasi UI")
    sub.add_parser("preview", help="Cetak JSON payload Rich Presence saat ini")

    p_tog = sub.add_parser("toggle", help="Toggle ON/OFF sebuah fitur Rich Presence")
    p_tog.add_argument("target", help="Contoh: enabled, pomodoro, mpris, dev_context, dev_project_name, mpris_album_art")

    p_set = sub.add_parser("set", help="Set nilai konfigurasi tertentu")
    p_set.add_argument("key", help="Dotted key, misal client_id, branding.github_repo_public, priority")
    p_set.add_argument("value", help="Nilai baru")

    p_pre = sub.add_parser("preset", help="Terapkan profil tampilan Rich Presence")
    p_pre.add_argument("name", choices=sorted(PRESETS.keys()))

    sub.add_parser("setup", help="Wizard interaktif di terminal untuk memilih apa saja yang tampil")
    sub.add_parser("setup-app", help="Panduan mengganti Discord App ID & App Icon dengan Kafuu Chino")
    sub.add_parser("doctor", help="Diagnosa koneksi IPC Vesktop, arRPC, & status service")
    p_test = sub.add_parser("test", help="Kirim Rich Presence uji langsung ke Vesktop")
    p_test.add_argument("seconds", nargs="?", type=int, default=20, help="Durasi test (detik)")
    sub.add_parser("reset", help="Kembalikan konfigurasi ke default")

    args = parser.parse_args(sys.argv[1:] if sys.argv[1:] else ["status"])
    if args.cmd == "daemon":
        run_daemon()
        return 0

    cfg = load_config()
    if args.cmd == "status":
        return cmd_status(cfg, as_json=args.json)
    if args.cmd == "preview":
        print(json.dumps(compute_activity(cfg), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "toggle":
        if args.target == "timestamps":
            disp = cfg.get("display", {})
            new_val = not (disp.get("pomodoro_timer", True) or disp.get("mpris_timestamps", True) or disp.get("dev_timestamps", True))
            for k in ("pomodoro_timer", "mpris_timestamps", "dev_timestamps"):
                disp[k] = new_val
            save_config(cfg)
            print(f"timestamps -> {'ON' if new_val else 'OFF'}")
            return 0
        resolved = _resolve_toggle_key(cfg, args.target)
        if not resolved:
            print(f"Key tidak dikenal: {args.target}", file=sys.stderr)
            return 1
        new_val = not _get_dotted_bool(cfg, resolved)
        _set_dotted_key(cfg, resolved, "true" if new_val else "false")
        save_config(cfg)
        print(f"{resolved} -> {'ON' if new_val else 'OFF'}")
        return 0
    if args.cmd == "set":
        if args.key == "client_id":
            cleaned_cid = args.value.strip()
            if not re.fullmatch(r"\d{17,22}", cleaned_cid):
                print(
                    f"Error: client_id harus 17-22 digit angka Application ID dari Discord Developer Portal (dapat: {cleaned_cid!r}).",
                    file=sys.stderr,
                )
                return 1
        parsed = _set_dotted_key(cfg, args.key, args.value)
        save_config(cfg)
        print(f"{args.key} = {parsed!r}")
        if args.key == "client_id" and _service_active():
            subprocess.run(["systemctl", "--user", "restart", "chino-discord-rpc.service"], check=False)
        return 0
    if args.cmd == "preset":
        cfg = _deep_merge(cfg, PRESETS[args.name])
        save_config(cfg)
        print(f"Preset '{args.name}' diterapkan ke {CONFIG_FILE}")
        return 0
    if args.cmd == "setup":
        return cmd_setup_interactive(cfg)
    if args.cmd == "setup-app":
        return cmd_setup_app()
    if args.cmd == "doctor":
        return cmd_doctor(cfg)
    if args.cmd == "test":
        return cmd_test(cfg, args.seconds)
    if args.cmd == "reset":
        save_config(copy.deepcopy(DEFAULT_CONFIG))
        print(f"Konfigurasi dikembalikan ke default: {CONFIG_FILE}")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
