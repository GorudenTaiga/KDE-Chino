#!/usr/bin/env python3
"""Chino AI v2.1 OS Tool-Calling Bridge (localhost:18789).

Features:
- 33 Safe Arch Linux & KDE Plasma OS Tools (inkl. Theme, DevEnv Docker, Power Profile, ddcutil, KWin, Git Diff)
- Persistent Memory / Notes (~/.local/share/chino-ai/memory.json) auto-injected into system prompt
- Persistent Chat History (~/.local/share/chino-ai/history.json)
- Vision / Screenshot ("Tanya Layar Ini" full/active/region) via Spectacle + base64 image payloads
- True Streaming responses (POST /chat_stream, NDJSON chunks) + non-streaming POST /chat
- Multi-provider: Ollama local (native + JSON-in-content fallback), OpenRouter, Custom BYOK
"""
from __future__ import annotations

import base64
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from chino_bridge_auth import check_request, load_or_create_token

HOST = "127.0.0.1"
PORT = 18789
ENV_FILE = Path.home() / ".config/ai-agents/providers.env"
DATA_DIR = Path.home() / ".local/share/chino-ai"
PLUGINS_DIR = DATA_DIR / "plugins"
HISTORY_FILE = DATA_DIR / "history.json"
MEMORY_FILE = DATA_DIR / "memory.json"
SHOT_FILE = Path("/tmp/chino-ai-screenshot.png")
MAX_TOOL_ROUNDS = 6
MAX_HISTORY_ITEMS = 60
BRIDGE_TOKEN = ""  # diisi main(); selama kosong semua permintaan ditolak

DATA_DIR.mkdir(parents=True, exist_ok=True)

SENSITIVE_PATTERNS = (
    "providers.env",
    "/.ssh/",
    "/.gnupg/",
    "/.aws/",
    "/etc/shadow",
    "/etc/sudoers",
    "/.bashrc",
    "/.zshrc",
    "/.bash_profile",
    "/.config/chino/",
    "/.config/ai-agents/",
)

BLOCKED_CMD_PATTERNS = [
    r"\bsudo\b",
    r"\bsu\b\s",
    r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(/|\*|~|\$HOME)\b",
    r"\brm\s+-[a-zA-Z]*f[a-zA-Z]*r?\s+(/|\*|~|\$HOME)\b",
    r"\bmkfs\b",
    r"\bdd\s+if=",
    r"\bshutdown\b",
    r"\breboot\b",
    r"\bpoweroff\b",
    r"\bchmod\s+-R\s+777\s+/",
    r":\(\)\s*\{",
    r">\s*/dev/sd",
    r">\s*/dev/nvme",
]

TOOLS = [
    # --- Memory & Notes (#9) ---
    {
        "type": "function",
        "function": {
            "name": "save_memory",
            "description": "Save a persistent personal note, preference, reminder, or project fact for the user across sessions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "note": {"type": "string", "description": "Short fact/note to remember"},
                    "tag": {"type": "string", "description": "Optional category e.g. 'project', 'pref', 'todo', 'general'"},
                },
                "required": ["note"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_memories",
            "description": "List saved personal notes/memories.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_memory",
            "description": "Delete a saved memory by its numeric ID.",
            "parameters": {
                "type": "object",
                "properties": {"id": {"type": "integer", "description": "Memory ID to delete"}},
                "required": ["id"],
            },
        },
    },
    # --- File & Filesystem ---
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "List files and folders inside a directory path (supports ~).",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read text contents of a file (supports ~). Secrets are protected.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "max_lines": {"type": "integer"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create, overwrite, or append a text file inside ~ or /tmp (sensitive configs protected).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                    "append": {"type": "boolean"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search user files/folders by filename inside ~. For installed app/program location use find_package_or_binary.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "path": {"type": "string"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_text_in_files",
            "description": "Search text/code inside files using ripgrep (rg).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "path": {"type": "string"},
                },
                "required": ["query"],
            },
        },
    },
    # --- Package & Installation Inspection ---
    {
        "type": "function",
        "function": {
            "name": "find_package_or_binary",
            "description": "Find the REAL installation directory, executable path, version, and pacman files of any installed app (code, kitty, chromium, vesktop, dolphin, etc.).",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_updates",
            "description": "Check pending Arch Linux (pacman) and Flatpak package updates.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_packages",
            "description": "Search Arch official repositories (pacman -Ss).",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    # --- System, Hardware, Services, & Logs ---
    {
        "type": "function",
        "function": {
            "name": "get_system_info",
            "description": "Get live CPU, RAM, Disk /, NVIDIA RTX 4050 GPU VRAM/temp/util, battery, uptime, kernel.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_processes",
            "description": "List top running processes sorted by cpu or memory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sort_by": {"type": "string", "enum": ["cpu", "memory"]},
                    "limit": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "service_status",
            "description": "Check systemd service status (system or user scope).",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "scope": {"type": "string", "enum": ["system", "user"]},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_logs",
            "description": "Read recent journalctl logs (system or user scope).",
            "parameters": {
                "type": "object",
                "properties": {
                    "unit": {"type": "string"},
                    "lines": {"type": "integer"},
                    "scope": {"type": "string", "enum": ["user", "system"]},
                },
            },
        },
    },
    # --- Desktop, Clipboard, Media, Network, Theme, Notifications ---
    {
        "type": "function",
        "function": {
            "name": "open_app_or_url",
            "description": "Launch a GUI app (kitty, chromium, code, vesktop, dolphin, bruno, dbeaver, opencode), open a URL, or open a folder path.",
            "parameters": {
                "type": "object",
                "properties": {"target": {"type": "string"}},
                "required": ["target"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "media_control",
            "description": "Control or inspect playing media via playerctl.",
            "parameters": {
                "type": "object",
                "properties": {"action": {"type": "string", "enum": ["status", "play-pause", "next", "previous"]}},
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "volume_or_brightness",
            "description": "Get or set audio volume (wpctl) or screen brightness (brightnessctl).",
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": ["volume", "brightness"]},
                    "value": {"type": "string"},
                },
                "required": ["kind"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "clipboard_tool",
            "description": "Read or write the Wayland clipboard (wl-paste / wl-copy).",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["read", "write"]},
                    "text": {"type": "string"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "send_notification",
            "description": "Show a KDE desktop notification popup (notify-send).",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["title", "body"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "network_info",
            "description": "Get local IP address, active WiFi SSID / connection.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    # --- Dev & Safe Shell ---
    {
        "type": "function",
        "function": {
            "name": "git_status",
            "description": "Check git branch, status, and latest commit for a repo folder.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_diff_summary",
            "description": "Inspect unstaged/staged git diff summary and short patch for a repo folder.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
            },
        },
    },
    # --- Workstation & KDE Controls ---
    {
        "type": "function",
        "function": {
            "name": "theme_control",
            "description": "Get or switch Catppuccin Latte (Day) / Mocha (Night) workstation theme.",
            "parameters": {
                "type": "object",
                "properties": {"action": {"type": "string", "enum": ["status", "mocha", "latte", "toggle"]}},
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "devenv_control",
            "description": "Check status, start (up), or stop Docker Compose database containers in ~/Projects/dev-env (postgres, mysql, sqlserver, redis, mongo, adminer).",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["status", "up", "stop"]},
                    "service": {"type": "string", "description": "Optional single service name"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "power_profile",
            "description": "Get or set system power profile via powerprofilesctl (power-saver, balanced, performance).",
            "parameters": {
                "type": "object",
                "properties": {"profile": {"type": "string", "enum": ["power-saver", "balanced", "performance"]}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "external_brightness",
            "description": "Get or set external monitor brightness via ddcutil (0-100).",
            "parameters": {
                "type": "object",
                "properties": {"value": {"type": "integer", "description": "Optional brightness 0-100"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "kwin_control",
            "description": "Control KDE KWin workspace/tiling: toggle Krohnkite tiling, switch virtual desktop, or open Overview.",
            "parameters": {
                "type": "object",
                "properties": {"action": {"type": "string", "enum": ["status", "toggle_tiling", "next_desktop", "prev_desktop", "overview"]}},
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "Run a safe, non-destructive shell command (no sudo, no rm -rf /, etc.). The user must approve it first.",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
            },
        },
    },
]

TOOL_NAMES = {t["function"]["name"] for t in TOOLS}


def load_json_file(path: Path, default):
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json_file(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_memories() -> list[dict]:
    return load_json_file(MEMORY_FILE, [])


def load_history() -> list[dict]:
    return load_json_file(HISTORY_FILE, [])


def save_history(items: list[dict]) -> None:
    save_json_file(HISTORY_FILE, items[-MAX_HISTORY_ITEMS:])


def format_memories_for_prompt() -> str:
    mems = load_memories()
    if not mems:
        return ""
    lines = [f"- [#{m['id']}] ({m.get('tag','general')}) {m['note']}" for m in mems[-25:]]
    return "\n\nMEMORI / CATATAN TERSIMPAN TENTANG PENGGUNA:\n" + "\n".join(lines)


def load_env() -> dict[str, str]:
    env = {
        "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
        "OPENROUTER_API_KEY": "",
        "CUSTOM_OPENAI_BASE_URL": "",
        "CUSTOM_OPENAI_API_KEY": "",
    }
    if ENV_FILE.is_file():
        for raw in ENV_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line)
            if m:
                env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    env["OLLAMA_BASE_URL"] = env["OLLAMA_BASE_URL"].rstrip("/")
    env["CUSTOM_OPENAI_BASE_URL"] = env["CUSTOM_OPENAI_BASE_URL"].rstrip("/")
    return env


def run_short(cmd: list[str], timeout: int = 8, cwd: str | None = None) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        out = (r.stdout + ("\n" + r.stderr if r.stderr else "")).strip()
        return out[:3200] if out else f"(exit {r.returncode}, no output)"
    except Exception as e:
        return f"Error: {e}"


PLUGIN_TOOL_HANDLERS: list = []
PLUGIN_POST_ROUTES: dict = {}
PLUGIN_KEYWORD_GROUPS: list[tuple[tuple[str, ...], list[str], bool]] = []
PLUGIN_PROMPT_BLOCKS: list[str] = []


def is_sensitive(path: Path) -> bool:
    """Garis miring di akhir membuat folder rahasia itu sendiri ikut cocok, bukan hanya isinya."""
    return any(pat in f"{path}/" for pat in SENSITIVE_PATTERNS)


def ask_user(confirm: Callable[[str], bool] | None, text: str) -> str:
    """Kembalikan "" jika pengguna setuju, atau alasan penolakan."""
    if confirm is None:
        return "Perintah tidak dijalankan karena butuh persetujuan pengguna. Buka widget Chino AI untuk menyetujuinya."
    if not confirm(text):
        return "Perintah dibatalkan: pengguna menolak atau tidak menjawab."
    return ""


# Config sebuah repo bisa menyuruh git menjalankan program lain; matikan itu untuk tool yang hanya membaca.
SAFE_GIT = ["git", "-c", "core.fsmonitor=false"]
SAFE_DIFF = [*SAFE_GIT, "diff", "--no-ext-diff", "--no-textconv"]


def resolve_path_smart(raw_path: str) -> tuple[Path, str]:
    """Resolve ~ and handle Linux case-sensitivity / minor singular-plural mismatches cleanly."""
    p = Path(os.path.expanduser(raw_path or "~")).resolve()
    if p.exists():
        return p, ""
    parent = p.parent
    if not parent.is_dir():
        return p, ""
    name_low = p.name.lower()
    # 1. Exact case-insensitive match (e.g. ~/projects -> ~/Projects)
    exact_ci = [e for e in parent.iterdir() if e.name.lower() == name_low]
    if len(exact_ci) == 1:
        return exact_ci[0], f" (otomatis diarahkan dari '{p.name}' ke '{exact_ci[0].name}')"
    # 2. Singular/plural or prefix match (e.g. ~/project -> ~/Projects)
    near = [
        e for e in parent.iterdir()
        if not e.name.startswith(".") and (
            e.name.lower() == name_low + "s"
            or e.name.lower() + "s" == name_low
            or (len(name_low) >= 4 and e.name.lower().startswith(name_low))
        )
    ]
    if len(near) == 1:
        return near[0], f" (otomatis diarahkan dari '{p.name}' ke '{near[0].name}')"
    return p, ""


class ConfirmBroker:
    """Menahan perintah sampai pengguna menjawab lewat POST /confirm. Tiap id hanya berlaku sekali."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pending: dict[str, tuple[threading.Event, list[bool]]] = {}

    def create(self, command: str) -> str:
        confirm_id = secrets.token_urlsafe(12)
        with self._lock:
            self._pending[confirm_id] = (threading.Event(), [])
        return confirm_id

    def wait(self, confirm_id: str, timeout: float = 60.0) -> bool:
        with self._lock:
            entry = self._pending.get(confirm_id)
        if entry is None:
            return False
        event, answer = entry
        event.wait(timeout)
        with self._lock:
            self._pending.pop(confirm_id, None)
            return answer == [True]

    def resolve(self, confirm_id: str, approved: bool) -> bool:
        with self._lock:
            entry = self._pending.get(confirm_id)
            if entry is None or entry[1]:
                return False
            entry[1].append(approved is True)
        entry[0].set()
        return True


CONFIRMS = ConfirmBroker()


def exec_tool(name: str, args: dict, confirm: Callable[[str], bool] | None = None) -> str:
    if not isinstance(args, dict):
        args = {}

    if name == "save_memory":
        note = str(args.get("note") or "").strip()
        tag = str(args.get("tag") or "general").strip()[:24]
        if not note:
            return "Catatan kosong."
        mems = load_memories()
        next_id = (max((m.get("id", 0) for m in mems), default=0)) + 1
        mems.append({"id": next_id, "tag": tag, "note": note[:500], "ts": int(time.time())})
        save_json_file(MEMORY_FILE, mems[-100:])
        return f"Memori disimpan sebagai #{next_id} [{tag}]: {note}"

    if name == "list_memories":
        mems = load_memories()
        if not mems:
            return "Belum ada catatan/memori tersimpan."
        return "Memori tersimpan:\n" + "\n".join(f"- #{m['id']} [{m.get('tag','general')}] {m['note']}" for m in mems)

    if name == "delete_memory":
        mid = int(args.get("id") or -1)
        mems = load_memories()
        new_mems = [m for m in mems if m.get("id") != mid]
        if len(new_mems) == len(mems):
            return f"Memori #{mid} tidak ditemukan."
        save_json_file(MEMORY_FILE, new_mems)
        return f"Memori #{mid} berhasil dihapus."

    if name == "list_directory":
        p, note = resolve_path_smart(str(args.get("path") or "~"))
        if not p.exists():
            return f"Path tidak ditemukan: {p}"
        if not p.is_dir():
            return f"Bukan direktori: {p}"
        try:
            entries = sorted(p.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))
            items = [f"{('[DIR]' if e.is_dir() else str(e.stat().st_size)+'B'):8} {e.name}" for e in entries[:100]]
            extra = f"\n... (+{len(entries) - 100} item)" if len(entries) > 100 else ""
            return f"Isi {p}{note} ({len(entries)} item):\n" + ("\n".join(items) or "(kosong)") + extra
        except Exception as e:
            return f"Gagal membaca {p}: {e}"

    if name == "read_file":
        p, note = resolve_path_smart(str(args.get("path") or ""))
        if is_sensitive(p):
            return "Diblokir demi keamanan: file ini sensitif/berpotensi berisi kredensial."
        if not p.is_file():
            return f"File tidak ditemukan: {p}"
        max_lines = min(max(int(args.get("max_lines") or 120), 1), 300)
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            more = f"\n... (+{len(lines) - max_lines} baris)" if len(lines) > max_lines else ""
            return f"Isi {p}{note}:\n" + "\n".join(lines[:max_lines]) + more
        except Exception as e:
            return f"Gagal membaca file: {e}"

    if name == "write_file":
        raw_p = str(args.get("path") or "").strip()
        content = str(args.get("content") or "")
        append = bool(args.get("append", False))
        p = Path(os.path.expanduser(raw_p)).resolve()
        home = Path.home().resolve()
        if not str(p).startswith(str(home) + "/") and not str(p).startswith("/tmp/"):
            return "Diblokir demi keamanan: write_file hanya boleh menulis di dalam ~ atau /tmp."
        if is_sensitive(p):
            return "Diblokir demi keamanan: tidak boleh mengubah file kredensial/konfigurasi shell sensitif."
        refused = ask_user(confirm, f"{'Tambahkan ke' if append else 'Tulis'} file {p}\n\n{content}")
        if refused:
            return refused
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a" if append else "w", encoding="utf-8") as f:
                f.write(content)
            return f"Berhasil {'menambahkan ke' if append else 'menulis'} {p} ({len(content)} karakter)."
        except Exception as e:
            return f"Gagal menulis file: {e}"

    if name == "search_files":
        q = str(args.get("query") or "").strip()
        base = str(Path(os.path.expanduser(str(args.get("path") or "~"))).resolve())
        if not q:
            return "Query kosong."
        if shutil.which("fd"):
            return run_short(["fd", "--max-results", "30", "--hidden", "--exclude", ".git", "--exclude", "node_modules", "--", q, base])
        return run_short(["find", base, "-maxdepth", "4", "-iname", f"*{q}*"])

    if name == "search_text_in_files":
        q = str(args.get("query") or "").strip()
        base = str(Path(os.path.expanduser(str(args.get("path") or "~"))).resolve())
        if not q:
            return "Query kosong."
        if shutil.which("rg"):
            if is_sensitive(Path(base)):
                return "Diblokir demi keamanan: lokasi ini berisi kredensial."
            hidden = [a for pat in SENSITIVE_PATTERNS for a in ("-g", f"!**/{pat.strip('/')}")]
            return run_short(["rg", "-n", "--max-count", "3", "--max-filesize", "1M", "-g", "!.git", "-g", "!node_modules", *hidden, "-e", q, "--", base])
        return "ripgrep (rg) tidak ditemukan."

    if name == "find_package_or_binary":
        target = str(args.get("name") or "").strip()
        if not target or not re.match(r"^[A-Za-z0-9@._+-]+$", target):
            return "Nama aplikasi/paket tidak valid."
        parts = []
        bin_path = shutil.which(target)
        parts.append(f"Executable (which {target}): {bin_path or 'tidak ada di PATH'}")
        pkg_name = target
        qi = subprocess.run(["pacman", "-Qi", pkg_name], capture_output=True, text=True)
        if qi.returncode != 0 and bin_path:
            qo = subprocess.run(["pacman", "-Qoq", bin_path], capture_output=True, text=True)
            if qo.returncode == 0 and qo.stdout.strip():
                pkg_name = qo.stdout.strip().splitlines()[0]
                qi = subprocess.run(["pacman", "-Qi", pkg_name], capture_output=True, text=True)
        if qi.returncode == 0:
            info = [l for l in qi.stdout.splitlines() if l.startswith(("Name", "Version", "Description", "Installed Size", "URL"))]
            parts.append("Paket Arch:\n" + "\n".join(info))
            ql = subprocess.run(["pacman", "-Ql", pkg_name], capture_output=True, text=True)
            if ql.returncode == 0:
                files = [l.split(" ", 1)[1].strip() for l in ql.stdout.splitlines() if " " in l]
                top_dirs = sorted({
                    "/".join(f.split("/")[:4])
                    for f in files
                    if f.startswith(("/usr/bin/", "/usr/lib/", "/opt/", "/usr/share/applications/"))
                })
                parts.append("Lokasi instalasi utama:\n" + ("\n".join(top_dirs[:20]) or "(lihat pacman -Ql)"))
        else:
            parts.append(f"Paket '{target}' tidak ditemukan di database pacman lokal.")
        match_keys = {target.lower(), pkg_name.lower()}
        cfg_matches = [
            str(p) for p in sorted((Path.home() / ".config").iterdir())
            if any(re.search(rf"(?<![a-z0-9]){re.escape(k)}(?![a-z0-9])", p.name.lower()) for k in match_keys)
        ][:5]
        if cfg_matches:
            parts.append("Folder config/data user (BUKAN instalasi): " + ", ".join(cfg_matches))
        return "\n".join(parts)

    if name == "check_updates":
        pac = run_short(["pacman", "-Qu"], timeout=10)
        lines = [l for l in pac.splitlines() if l and not l.startswith("(exit")]
        flat = run_short(["flatpak", "remote-ls", "--updates", "--columns=application,version"], timeout=15) if shutil.which("flatpak") else ""
        return f"Pacman updates ({len(lines)}):\n" + ("\n".join(lines[:25]) or "Sudah terbaru.") + (f"\n\nFlatpak updates:\n{flat}" if flat else "")

    if name == "search_packages":
        q = str(args.get("query") or "").strip()
        if not q or not re.match(r"^[A-Za-z0-9@._+-]+$", q):
            return "Kata kunci paket tidak valid."
        return "\n".join(run_short(["pacman", "-Ss", q], timeout=10).splitlines()[:30])

    if name == "get_system_info":
        parts = [
            "Kernel: " + run_short(["uname", "-srm"]),
            "Uptime: " + run_short(["uptime", "-p"]),
            "RAM:\n" + run_short(["free", "-h"]),
            "Disk /:\n" + run_short(["df", "-h", "/"]),
        ]
        if shutil.which("nvidia-smi"):
            parts.append("GPU: " + run_short([
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
                "--format=csv,noheader",
            ]))
        bat = Path("/sys/class/power_supply")
        if bat.is_dir():
            for d in bat.glob("BAT*"):
                cap = (d / "capacity").read_text().strip() if (d / "capacity").is_file() else "?"
                st = (d / "status").read_text().strip() if (d / "status").is_file() else "?"
                parts.append(f"Battery ({d.name}): {cap}% ({st})")
        return "\n".join(parts)

    if name == "list_processes":
        sort_by = str(args.get("sort_by") or "cpu")
        limit = min(max(int(args.get("limit") or 10), 1), 25)
        key = "-%mem" if sort_by == "memory" else "-%cpu"
        return "\n".join(run_short(["ps", "-eo", "pid,comm,%cpu,%mem", f"--sort={key}"]).splitlines()[: limit + 1])

    if name == "service_status":
        svc = str(args.get("name") or "").strip()
        scope = str(args.get("scope") or "system")
        if not svc or not re.match(r"^[A-Za-z0-9@._:-]+$", svc):
            return "Nama service tidak valid."
        cmd = ["systemctl"] + (["--user"] if scope == "user" else []) + ["is-active", svc]
        return f"Service {svc} ({scope}): {run_short(cmd)}"

    if name == "read_logs":
        unit = str(args.get("unit") or "").strip()
        lines = min(max(int(args.get("lines") or 25), 5), 80)
        scope = str(args.get("scope") or "user")
        cmd = ["journalctl"] + (["--user"] if scope == "user" else [])
        if unit:
            if not re.match(r"^[A-Za-z0-9@._:-]+$", unit):
                return "Nama unit tidak valid."
            cmd += ["-u", unit]
        cmd += ["-n", str(lines), "--no-pager"]
        return run_short(cmd, timeout=10)

    if name == "open_app_or_url":
        target = str(args.get("target") or "").strip()
        if not target:
            return "Target kosong."
        if target.startswith(("http://", "https://")) or target.startswith(("~", "/")):
            real = os.path.expanduser(target) if target.startswith("~") else target
            subprocess.Popen(["xdg-open", real], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"Membuka {real}..."
        allowed_apps = {
            "kitty": ["kitty"], "code": ["code"], "code-oss": ["code"], "vscode": ["code"],
            "chromium": ["chromium"], "browser": ["chromium"], "discord": ["vesktop"],
            "vesktop": ["vesktop"], "dolphin": ["dolphin"], "bruno": ["bruno"],
            "dbeaver": ["dbeaver"], "opencode": ["opencode-desktop"],
            "opencode-desktop": ["opencode-desktop"], "konsole": ["konsole"],
            "btop": ["kitty", "btop"], "nvtop": ["kitty", "nvtop"],
        }
        key = target.lower()
        if key in allowed_apps and shutil.which(allowed_apps[key][0]):
            subprocess.Popen(allowed_apps[key], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"Meluncurkan aplikasi: {key}"
        if shutil.which(target):
            if any(re.search(pat, target) for pat in BLOCKED_CMD_PATTERNS):
                return f"'{target}' diblokir demi keamanan. Jalankan manual di Kitty."
            refused = ask_user(confirm, target)
            if refused:
                return refused
            subprocess.Popen([target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"Meluncurkan: {target}"
        return f"Aplikasi '{target}' tidak ditemukan."

    if name == "media_control":
        action = str(args.get("action") or "status")
        if not shutil.which("playerctl"):
            return "playerctl tidak terinstall."
        if action == "status":
            return run_short(["playerctl", "metadata", "--format", "{{status}} | {{artist}} - {{title}} ({{playerName}})"])
        if action in ("play-pause", "next", "previous"):
            return run_short(["playerctl", action]) + f" ({action} dikirim)"
        return "Aksi media tidak valid."

    if name == "volume_or_brightness":
        kind = str(args.get("kind") or "volume")
        val = str(args.get("value") or "").strip()
        if kind == "volume":
            if not val:
                return run_short(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
            if val.lower() == "mute":
                return run_short(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"]) + " | " + run_short(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
            return run_short(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", val]) + " | " + run_short(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        else:
            if not val:
                return run_short(["brightnessctl", "-m"])
            if re.match(r"^[+-]?\d+%?$", val):
                return run_short(["brightnessctl", "set", val])
            return "Nilai brightness tidak valid (contoh: '60%', '+10%', '10%-')."

    if name == "clipboard_tool":
        action = str(args.get("action") or "read")
        if action == "read":
            return run_short(["wl-paste", "--no-newline"])[:2000]
        if action == "write":
            text = str(args.get("text") or "")
            subprocess.run(["wl-copy"], input=text, text=True, timeout=5)
            return f"Disalin ke clipboard ({len(text)} karakter)."
        return "Aksi clipboard tidak valid."

    if name == "send_notification":
        title = str(args.get("title") or "Chino AI")[:80]
        body = str(args.get("body") or "")[:300]
        if shutil.which("notify-send"):
            subprocess.Popen(["notify-send", "-a", "Chino AI", title, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"Notifikasi dikirim: {title}"
        return "notify-send tidak ditemukan."

    if name == "network_info":
        parts = []
        if shutil.which("nmcli"):
            parts.append("Koneksi aktif:\n" + run_short(["nmcli", "-t", "-f", "NAME,TYPE,DEVICE,STATE", "con", "show", "--active"]))
            parts.append("WiFi:\n" + run_short(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "dev", "wifi", "list"]))
        parts.append("IP:\n" + run_short(["ip", "-brief", "addr", "show"]))
        return "\n".join(parts)[:2500]

    if name == "git_status":
        p_obj, _ = resolve_path_smart(str(args.get("path") or "."))
        p = str(p_obj)
        if not p_obj.is_dir():
            return f"Direktori tidak ditemukan: {p}"
        return f"Status ({p}):\n{run_short([*SAFE_GIT, 'status', '-sb'], cwd=p)}\n\nCommit terakhir:\n{run_short([*SAFE_GIT, 'log', '-n', '3', '--oneline'], cwd=p)}"

    if name == "run_command":
        cmd = str(args.get("command") or "").strip()
        if not cmd:
            return "Command kosong."
        for pat in BLOCKED_CMD_PATTERNS:
            if re.search(pat, cmd):
                return "Command diblokir demi keamanan (sudo / operasi destruktif). Jalankan manual di Kitty."
        refused = ask_user(confirm, cmd)
        if refused:
            return refused
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10, cwd=str(Path.home()))
            out = (r.stdout + ("\nSTDERR:\n" + r.stderr if r.stderr else "")).strip()
            return out[:3500] if out else f"(exit {r.returncode}, tanpa output)"
        except subprocess.TimeoutExpired:
            return "Command timeout (>10 detik)."
        except Exception as e:
            return f"Error: {e}"

    if name == "git_diff_summary":
        p_obj, _ = resolve_path_smart(str(args.get("path") or "."))
        if not p_obj.is_dir():
            return f"Direktori tidak ditemukan: {p_obj}"
        p = str(p_obj)
        stat = run_short([*SAFE_DIFF, "--stat"], cwd=p)
        patch = run_short([*SAFE_DIFF, "--unified=2"], cwd=p)
        return f"Diff Stat ({p}):\n{stat}\n\nPatch:\n{patch[:2200]}"

    if name == "theme_control":
        act = str(args.get("action") or "status").lower()
        state_file = Path.home() / ".config/chino-theme-state"
        cur = state_file.read_text(encoding="utf-8").strip() if state_file.is_file() else "mocha"
        if act == "status":
            return f"Tema aktif saat ini: {cur}"
        if act not in ("mocha", "latte", "toggle"):
            return "Action harus status, mocha, latte, atau toggle."
        script = Path.home() / ".local/bin/chino-theme"
        if not script.is_file():
            return "chino-theme tidak ditemukan."
        return run_short(["python3", str(script), act], timeout=15)

    if name == "devenv_control":
        act = str(args.get("action") or "status").lower()
        svc = str(args.get("service") or "").strip().lower()
        allowed = {"", "postgres", "mysql", "sqlserver", "redis", "mongo", "adminer"}
        if svc not in allowed:
            return f"Service tidak dikenal: {svc}"
        devenv = Path.home() / ".local/bin/devenv"
        if not devenv.is_file():
            return "CLI devenv tidak ditemukan."
        cmd = [str(devenv), act] + ([svc] if svc and act in ("up", "stop") else [])
        return run_short(cmd, timeout=45)

    if name == "power_profile":
        prof = str(args.get("profile") or "").strip()
        if not shutil.which("powerprofilesctl"):
            return "powerprofilesctl tidak ditemukan."
        if not prof:
            return "Power profile aktif: " + run_short(["powerprofilesctl", "get"])
        if prof not in ("power-saver", "balanced", "performance"):
            return "Profile harus power-saver, balanced, atau performance."
        return run_short(["powerprofilesctl", "set", prof]) + " -> " + run_short(["powerprofilesctl", "get"])

    if name == "external_brightness":
        if not shutil.which("ddcutil"):
            return "ddcutil tidak ditemukan."
        val = args.get("value")
        if val is None or val == "":
            return run_short(["ddcutil", "getvcp", "10", "--brief"], timeout=6)
        pct = max(0, min(100, int(val)))
        return run_short(["ddcutil", "setvcp", "10", str(pct)], timeout=6)

    if name == "kwin_control":
        act = str(args.get("action") or "status").lower()
        if act == "status":
            kar = run_short(["kreadconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "karouselEnabled", "--default", "false"])
            kro = run_short(["kreadconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "krohnkiteEnabled", "--default", "false"])
            desktop = run_short(["qdbus6", "org.kde.KWin", "/KWin", "currentDesktop"])
            return f"Karousel: {kar} | Krohnkite: {kro} | Desktop aktif: {desktop}"
        if act == "toggle_tiling":
            kar = run_short(["kreadconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "karouselEnabled", "--default", "false"]).strip().lower() == "true"
            kro = run_short(["kreadconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "krohnkiteEnabled", "--default", "false"]).strip().lower() == "true"
            if kar or kro:
                run_short(["kwriteconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "karouselEnabled", "false"])
                run_short(["kwriteconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "krohnkiteEnabled", "false"])
                msg = "Window tiling dimatikan"
            elif Path("/usr/share/kwin/scripts/karousel").is_dir():
                run_short(["kwriteconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "karouselEnabled", "true"])
                run_short(["kwriteconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "krohnkiteEnabled", "false"])
                msg = "Karousel scrolling tiling diaktifkan"
            else:
                run_short(["kwriteconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "krohnkiteEnabled", "true"])
                msg = "Krohnkite tiling diaktifkan"
            run_short(["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"])
            return msg
        if act == "next_desktop":
            return run_short(["qdbus6", "org.kde.KWin", "/KWin", "nextDesktop"])
        if act == "prev_desktop":
            return run_short(["qdbus6", "org.kde.KWin", "/KWin", "previousDesktop"])
        if act == "overview":
            return run_short(["qdbus6", "org.kde.kglobalaccel", "/component/kwin", "invokeShortcut", "Overview"])
        return "Aksi KWin tidak dikenal."

    for plugin_handler in PLUGIN_TOOL_HANDLERS:
        res = plugin_handler(name, args)
        if res is not None:
            return res

    return f"Tool tidak dikenal: {name}"


def parse_json_tool_calls_from_text(content: str) -> list[dict]:
    text = (content or "").strip()
    if not text:
        return []
    candidates = [m.group(1) for m in re.finditer(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)]
    if text.startswith("{") and text.endswith("}"):
        candidates.append(text)
    calls = []
    for raw in candidates:
        try:
            obj = json.loads(raw)
        except Exception:
            continue
        if isinstance(obj, dict) and obj.get("name") in TOOL_NAMES and isinstance(obj.get("arguments", {}), dict):
            calls.append({"function": {"name": obj["name"], "arguments": obj.get("arguments", {})}})
    return calls


def http_post_json(url: str, payload: dict, headers: dict[str, str], timeout: int = 180) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


TOOL_BY_NAME = {t["function"]["name"]: t for t in TOOLS}


def select_active_tools(user_text: str, provider: str) -> list[dict]:
    """Keep Ollama tool payloads compact so 7B fits comfortably inside 4096 ctx with zero truncation."""
    if provider != "ollama":
        return TOOLS

    low = (user_text or "").lower()

    # Meta/help questions about tools: answer directly from system prompt catalog (fast streaming!)
    if re.search(r"\b(tools?|alat|fitur|kemampuan)\b", low) and re.search(
        r"\b(list|daftar|apa saja|yang dapat|yang bisa|jelaskan|kegunaan|fungsi|cara|bagaimana|pakai|menggunakan|integrasi|beritau|beritahu|sebutkan)\b",
        low,
    ):
        return []
    if any(p in low for p in ("bisa ngapain", "bisa apa saja", "kemampuanmu", "fiturmu")):
        return []

    chosen: list[str] = []

    def add(*names: str):
        for n in names:
            if n in TOOL_BY_NAME and n not in chosen:
                chosen.append(n)

    for keywords, tnames, _ in PLUGIN_KEYWORD_GROUPS:
        if any(k in low for k in keywords):
            add(*tnames)
    if any(k in low for k in ("ingat", "memori", "memory", "catatan", "note", "simpan", "hapus catatan")):
        add("save_memory", "list_memories", "delete_memory")
    if any(k in low for k in ("folder", "direktori", "directory", "ls ", "isi ", "file", "baca", "tulis", "cari", "find", "kode", "grep", "search")):
        add("list_directory", "read_file", "write_file", "search_files", "search_text_in_files")
    if any(k in low for k in ("install", "instalasi", "lokasi", "dimana", "di mana", "paket", "package", "pacman", "update", "aplikasi")):
        add("find_package_or_binary", "check_updates", "search_packages")
    if any(k in low for k in ("cpu", "ram", "disk", "gpu", "suhu", "baterai", "battery", "sistem", "system", "proses", "process", "service", "systemctl", "log", "journal")):
        add("get_system_info", "list_processes", "service_status", "read_logs")
    if any(k in low for k in ("buka", "open", "launch", "lagu", "musik", "media", "play", "pause", "volume", "suara", "bright", "cerah", "clipboard", "salin", "paste", "notif")):
        add("open_app_or_url", "media_control", "volume_or_brightness", "clipboard_tool", "send_notification")
    if any(k in low for k in ("wifi", "ip ", "jaringan", "network", "koneksi")):
        add("network_info")
    if any(k in low for k in ("git", "branch", "commit", "repo", "diff")):
        add("git_status", "git_diff_summary")
    if any(k in low for k in ("tema", "theme", "latte", "mocha", "dark", "light", "terang", "gelap")):
        add("theme_control")
    if any(k in low for k in ("devenv", "docker", "postgres", "mysql", "sqlserver", "redis", "mongo", "adminer", "database", "container")):
        add("devenv_control")
    if any(k in low for k in ("power", "hemat", "performance", "balanced", "kecerahan", "brightness", "monitor", "ddcutil", "tiling", "krohnkite", "workspace", "desktop")):
        add("power_profile", "external_brightness", "kwin_control", "volume_or_brightness")
    if any(k in low for k in ("command", "terminal", "shell", "jalankan", "cek ")):
        add("run_command")

    # No specific keyword: offer small core set (safe for 4096 ctx)
    if not chosen:
        for _, tnames, inc_def in PLUGIN_KEYWORD_GROUPS:
            if inc_def and tnames:
                add(tnames[0])
        add("list_directory", "get_system_info", "find_package_or_binary", "save_memory", "open_app_or_url", "run_command")

    return [TOOL_BY_NAME[n] for n in chosen[:8]]


def get_ollama_models(ollama_url: str) -> list[str]:
    try:
        with urllib.request.urlopen(f"{ollama_url}/api/tags", timeout=3) as resp:
            return [m["name"] for m in json.loads(resp.read().decode("utf-8")).get("models", [])]
    except Exception:
        return []


def ollama_answers(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/version", timeout=1):
            return True
    except (OSError, ValueError):
        return False


def ensure_ollama(url: str, timeout: float = 15) -> dict:
    """Nyalakan layanan Ollama jika belum menjawab. Izinnya dari 49-chino-ollama.rules, tanpa password."""
    if ollama_answers(url):
        return {"ok": True, "started": False, "error": ""}
    if urllib.parse.urlsplit(url).hostname not in ("127.0.0.1", "localhost", "::1"):
        return {"ok": False, "started": False, "error": f"Ollama di {url} tidak menjawab"}
    failed = {"ok": False, "started": False, "error": "Ollama mati. Nyalakan dengan: sudo systemctl start ollama"}
    try:
        r = subprocess.run(["systemctl", "--no-ask-password", "start", "ollama.service"],
                           capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return failed
    if r.returncode:
        return failed
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if ollama_answers(url):
            return {"ok": True, "started": True, "error": ""}
        time.sleep(0.2)
    return {"ok": False, "started": True, "error": "Ollama belum menjawab. Lihat: systemctl status ollama"}


def take_screenshot(mode: str = "fullscreen") -> dict:
    if not shutil.which("spectacle"):
        return {"error": "spectacle tidak ditemukan."}
    try:
        SHOT_FILE.unlink(missing_ok=True)
    except Exception:
        pass
    flag = "-a" if mode == "active" else ("-r" if mode == "region" else "-f")
    r = subprocess.run(["spectacle", "-b", "-n", flag, "-o", str(SHOT_FILE)], capture_output=True, text=True, timeout=30)
    if r.returncode != 0 or not SHOT_FILE.is_file():
        return {"error": f"Gagal ambil screenshot: {r.stderr.strip()}"}
    b64 = base64.b64encode(SHOT_FILE.read_bytes()).decode("ascii")
    return {"ok": True, "path": str(SHOT_FILE), "mime": "image/png", "size": SHOT_FILE.stat().st_size, "image_b64": b64}


CLIP_IMG_MIME_ORDER = [
    ("image/png", ".png"),
    ("image/jpeg", ".jpg"),
    ("image/webp", ".webp"),
    ("image/gif", ".gif"),
    ("image/bmp", ".bmp"),
]
IMG_EXT_TO_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
}
MAX_IMG_BYTES = 15 * 1024 * 1024


def read_image_file_payload(path_str: str) -> dict:
    from urllib.parse import unquote, urlparse
    raw = (path_str or "").strip()
    if raw.startswith("file://"):
        raw = unquote(urlparse(raw).path)
    p = Path(os.path.expanduser(raw)).resolve()
    if is_sensitive(p):
        return {"ok": False, "has_image": False, "error": "Path diblokir demi keamanan."}
    if not p.is_file():
        return {"ok": False, "has_image": False, "error": f"File tidak ditemukan: {p}"}
    mime = IMG_EXT_TO_MIME.get(p.suffix.lower())
    if not mime:
        return {"ok": False, "has_image": False, "error": "Bukan file gambar yang didukung."}
    data = p.read_bytes()
    if len(data) > MAX_IMG_BYTES:
        return {"ok": False, "has_image": False, "error": "Ukuran gambar terlalu besar (>15 MB)."}
    return {
        "ok": True,
        "has_image": True,
        "path": str(p),
        "mime": mime,
        "size": len(data),
        "image_b64": base64.b64encode(data).decode("ascii"),
    }


def read_clipboard_image() -> dict:
    if not shutil.which("wl-paste"):
        return {"ok": False, "has_image": False, "error": "wl-paste tidak ditemukan."}
    try:
        types_out = subprocess.run(
            ["wl-paste", "--list-types"],
            capture_output=True, text=True, timeout=4,
        )
        types = [ln.strip() for ln in (types_out.stdout or "").splitlines() if ln.strip()]
    except Exception as e:
        return {"ok": False, "has_image": False, "error": str(e)}

    # 1. Direct image bytes in clipboard (Spectacle, Chromium Copy Image, Discord, etc.)
    for mime, ext in CLIP_IMG_MIME_ORDER:
        if mime in types:
            try:
                r = subprocess.run(
                    ["wl-paste", "--type", mime],
                    capture_output=True, timeout=8,
                )
                if r.returncode == 0 and r.stdout:
                    if len(r.stdout) > MAX_IMG_BYTES:
                        return {"ok": False, "has_image": False, "error": "Gambar clipboard terlalu besar (>15 MB)."}
                    out_file = Path(f"/tmp/chino-ai-clipboard{ext}")
                    out_file.write_bytes(r.stdout)
                    return {
                        "ok": True,
                        "has_image": True,
                        "path": str(out_file),
                        "mime": mime,
                        "size": len(r.stdout),
                        "image_b64": base64.b64encode(r.stdout).decode("ascii"),
                    }
            except Exception as e:
                return {"ok": False, "has_image": False, "error": str(e)}

    # 2. Copied image file URI from Dolphin / file manager (text/uri-list)
    if "text/uri-list" in types:
        try:
            r = subprocess.run(
                ["wl-paste", "--type", "text/uri-list"],
                capture_output=True, text=True, timeout=4,
            )
            for ln in (r.stdout or "").splitlines():
                ln = ln.strip()
                if ln and not ln.startswith("#"):
                    res = read_image_file_payload(ln)
                    if res.get("has_image"):
                        return res
        except Exception:
            pass

    return {"ok": False, "has_image": False}


def build_sys_prompt(has_image: bool = False) -> str:
    plugin_block = ("\n" + "\n".join(PLUGIN_PROMPT_BLOCKS)) if PLUGIN_PROMPT_BLOCKS else ""
    base = (
        "Kamu adalah Chino AI, asisten desktop pribadi yang ramah, ringkas, dan akurat di Arch Linux (KDE Plasma 6). "
        f"Kamu memiliki {len(TOOLS)} tools nyata:{plugin_block}\n"
        "- Memori: `save_memory`, `list_memories`, `delete_memory`.\n"
        "- File & Kode: `list_directory`, `read_file`, `write_file`, `search_files`, `search_text_in_files`.\n"
        "- Paket & Sistem: `find_package_or_binary`, `check_updates`, `search_packages`, `get_system_info`, `list_processes`, `service_status`, `read_logs`.\n"
        "- Desktop, Tiling & Stack: `open_app_or_url`, `media_control`, `volume_or_brightness`, `external_brightness`, `theme_control`, `devenv_control`, `power_profile`, `kwin_control`, `clipboard_tool`, `send_notification`, `network_info`, `git_status`, `git_diff_summary`, `run_command`.\n"
        "ATURAN:\n"
        "- Lokasi instalasi aplikasi -> pakai `find_package_or_binary`.\n"
        f"- Home folder user adalah `{Path.home()}`. JANGAN pernah mengarang path placeholder seperti `/home/user/...` atau `your_directory`!\n"
        "- Jika user meminta cek/analisa ulang folder atau data, SELALU panggil tool lagi (jangan hanya mengulang error dari riwayat chat sebelumnya).\n"
        "- Jangan pernah memanggil tool saat user hanya meminta daftar/penjelasan tools. Jawab ringkas & akurat dalam Bahasa Indonesia."
    )
    if has_image:
        base += "\nGambar/screenshot SUDAH terlampir pada pesan terakhir pengguna. JANGAN pernah mengatakan gambar belum diunggah/dilampirkan — langsung jelaskan atau jawab berdasarkan isi visual dan teks pada gambar tersebut secara akurat."
    return base + format_memories_for_prompt()


def resolve_endpoint(provider: str, env: dict[str, str]):
    if provider == "ollama":
        return f"{env['OLLAMA_BASE_URL']}/api/chat", {}, None
    if provider == "openrouter":
        if not env["OPENROUTER_API_KEY"]:
            return None, None, "OPENROUTER_API_KEY masih kosong. Isi di ~/.config/ai-agents/providers.env"
        return "https://openrouter.ai/api/v1/chat/completions", {"Authorization": f"Bearer {env['OPENROUTER_API_KEY']}"}, None
    if not env["CUSTOM_OPENAI_BASE_URL"] or not env["CUSTOM_OPENAI_API_KEY"] or "example.com" in env["CUSTOM_OPENAI_BASE_URL"]:
        return None, None, "Atur CUSTOM_OPENAI_BASE_URL & CUSTOM_OPENAI_API_KEY di ~/.config/ai-agents/providers.env"
    return f"{env['CUSTOM_OPENAI_BASE_URL']}/chat/completions", {"Authorization": f"Bearer {env['CUSTOM_OPENAI_API_KEY']}"}, None


def inject_image_into_last_user(messages: list[dict], provider: str, image_b64: str, image_mime: str = "image/png") -> list[dict]:
    out = [dict(m) for m in messages]
    for i in range(len(out) - 1, -1, -1):
        if out[i].get("role") == "user":
            if provider == "ollama":
                out[i]["images"] = [image_b64]
            else:
                text = str(out[i].get("content") or "")
                out[i]["content"] = [
                    {"type": "text", "text": text},
                    {"type": "image_url", "image_url": {"url": f"data:{image_mime};base64,{image_b64}"}},
                ]
            break
    return out


def stream_ndjson(write_event, req_body: dict, confirm: Callable[[str], bool] | None = None) -> None:
    env = load_env()
    provider = str(req_body.get("provider") or "ollama")
    model = str(req_body.get("model") or "gemma4:e4b")
    use_tools = bool(req_body.get("use_tools", True))
    image_b64 = str(req_body.get("image_b64") or "").strip()
    image_mime = str(req_body.get("image_mime") or "image/png").strip() or "image/png"
    user_messages = list(req_body.get("messages") or [])

    url, headers, err = resolve_endpoint(provider, env)
    if err:
        write_event({"type": "error", "error": err})
        return

    # Auto-pick vision model on Ollama if user attached screenshot and has gemma3/llava/qwen2.5vl
    if image_b64 and provider == "ollama":
        models = get_ollama_models(env["OLLAMA_BASE_URL"])
        vision_candidates = [m for m in models if any(v in m.lower() for v in ("gemma4", "gemma3", "llava", "vl", "vision", "minicpm"))]
        if vision_candidates and not any(v in model.lower() for v in ("gemma4", "gemma3", "llava", "vl", "vision", "minicpm")):
            model = vision_candidates[0]
            write_event({"type": "status", "text": f"Switch ke model vision: {model}"})
        elif not vision_candidates and not any(v in model.lower() for v in ("gemma4", "gemma3", "llava", "vl", "vision", "minicpm")):
            write_event({"type": "error", "error": "Belum ada model vision lokal di Ollama. Jalankan: `ollama pull gemma3:4b` (atau switch provider ke OpenRouter)."})
            return
        use_tools = False  # Vision turn: answer directly from screenshot

    # Keep recent chat history compact on Ollama to prevent 4096 ctx truncation
    if provider == "ollama" and len(user_messages) > 6:
        user_messages = user_messages[-6:]

    last_user_text = str(user_messages[-1].get("content") or "") if user_messages else ""
    active_tools = select_active_tools(last_user_text, provider) if use_tools else []
    effective_use_tools = bool(use_tools and active_tools)

    messages = [{"role": "system", "content": build_sys_prompt(has_image=bool(image_b64))}] + user_messages
    if image_b64:
        messages = inject_image_into_last_user(messages, provider, image_b64, image_mime)

    tool_calls_made: list[str] = []
    final_reply = ""

    for _round in range(MAX_TOOL_ROUNDS):
        if provider == "ollama" and not effective_use_tools:
            payload = {"model": model, "messages": messages, "stream": True}
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
            acc = []
            with urllib.request.urlopen(req, timeout=180) as resp:
                for raw_line in resp:
                    if not raw_line.strip():
                        continue
                    chunk = json.loads(raw_line.decode("utf-8"))
                    delta = (chunk.get("message") or {}).get("content") or ""
                    if delta:
                        acc.append(delta)
                        write_event({"type": "delta", "text": delta})
                    if chunk.get("done"):
                        break
            final_reply = "".join(acc).strip() or "(Tidak ada balasan teks)"
            break

        payload = {"model": model, "messages": messages, "stream": False}
        if effective_use_tools:
            payload["tools"] = active_tools
        res = http_post_json(url, payload, headers)

        msg = (res.get("message") or {}) if provider == "ollama" else ((res.get("choices") or [{}])[0].get("message", {}))
        raw_calls = msg.get("tool_calls") or []
        parsed_from_text = False
        if not raw_calls and effective_use_tools:
            raw_calls = parse_json_tool_calls_from_text(msg.get("content", ""))
            parsed_from_text = bool(raw_calls)

        if not raw_calls:
            final_reply = (msg.get("content") or "").strip() or "(Tidak ada balasan teks)"
            # Stream in smooth chunks to QML UI for fluid typing feel!
            for i in range(0, len(final_reply), 18):
                write_event({"type": "delta", "text": final_reply[i:i + 18]})
                time.sleep(0.012)
            break

        if provider == "ollama" and parsed_from_text:
            messages.append({"role": "assistant", "content": msg.get("content", "")})
        else:
            messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": raw_calls})

        for tc in raw_calls:
            fn = tc.get("function") or {}
            tname = str(fn.get("name") or "")
            targs = fn.get("arguments") or {}
            if isinstance(targs, str):
                try:
                    targs = json.loads(targs)
                except Exception:
                    targs = {}
            short_arg = ""
            if targs:
                first_v = str(next(iter(targs.values())))
                short_arg = first_v[:26] + ("…" if len(first_v) > 26 else "")
            badge = f"{tname}({short_arg})" if short_arg else f"{tname}()"
            tool_calls_made.append(badge)
            write_event({"type": "tool", "name": badge})

            result = exec_tool(tname, targs, confirm)
            if provider == "ollama" and parsed_from_text:
                messages.append({
                    "role": "user",
                    "content": f"[TOOL RESULT {tname}]:\n{result}\n\nJawab ringkas & akurat dalam bahasa pengguna berdasarkan data nyata di atas. Jangan keluarkan JSON tool call lagi kecuali masih perlu tool lain.",
                })
            elif provider == "ollama":
                messages.append({"role": "tool", "name": tname, "content": result})
            else:
                messages.append({"role": "tool", "tool_call_id": tc.get("id", "call_0"), "name": tname, "content": result})
    else:
        final_reply = "Batas iterasi tool_calling tercapai. Coba persempit pertanyaanmu."
        write_event({"type": "delta", "text": final_reply})

    # Persist chat history (#7)
    hist = load_history()
    if user_messages:
        last_user = user_messages[-1]
        u_text = str(last_user.get("content") or "")
        if image_b64:
            u_text = "📷 " + u_text
        hist.append({"role": "user", "content": u_text, "toolsUsed": ""})
    hist.append({"role": "assistant", "content": final_reply, "toolsUsed": "  ·  ".join(tool_calls_made)})
    save_history(hist)

    write_event({
        "type": "done",
        "reply": final_reply,
        "tool_calls_made": tool_calls_made,
        "model": model,
        "provider": provider,
    })


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def send_json(self, code: int, obj: dict):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def rejected(self) -> bool:
        problem = check_request(self.command, self.headers, BRIDGE_TOKEN)
        if problem is None:
            return False
        self.send_json(problem[0], {"ok": False, "error": problem[1]})
        return True

    def do_GET(self):
        if self.rejected():
            return
        if self.path == "/health":
            env = load_env()
            return self.send_json(200, {
                "ok": True,
                "tools": sorted(TOOL_NAMES),
                "ollama_models": get_ollama_models(env["OLLAMA_BASE_URL"]),
                "memories_count": len(load_memories()),
                "history_count": len(load_history()),
            })
        if self.path == "/history":
            return self.send_json(200, {"messages": load_history()})
        if self.path == "/memories":
            return self.send_json(200, {"memories": load_memories()})
        return self.send_json(404, {"error": "not found"})

    def do_DELETE(self):
        if self.rejected():
            return
        if self.path == "/history":
            save_history([])
            return self.send_json(200, {"ok": True})
        return self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.rejected():
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            req_body = json.loads(raw)
        except Exception as e:
            return self.send_json(400, {"error": f"Invalid JSON: {e}"})

        if self.path == "/ollama/start":
            return self.send_json(200, ensure_ollama(load_env()["OLLAMA_BASE_URL"]))

        if self.path == "/screenshot":
            mode = str(req_body.get("mode") or "fullscreen")
            res = take_screenshot(mode)
            return self.send_json(200 if res.get("ok") else 500, res)

        if self.path == "/clipboard_image":
            res = read_clipboard_image()
            return self.send_json(200, res)

        if self.path == "/image_file":
            res = read_image_file_payload(str(req_body.get("path") or ""))
            return self.send_json(200 if res.get("has_image") else 400, res)

        if self.path == "/confirm":
            found = CONFIRMS.resolve(str(req_body.get("id") or ""), req_body.get("approve") is True)
            return self.send_json(200 if found else 404, {"ok": found})

        if self.path in PLUGIN_POST_ROUTES:
            try:
                code, res = PLUGIN_POST_ROUTES[self.path](req_body)
                return self.send_json(code, res)
            except urllib.error.HTTPError as e:
                return self.send_json(502, {"ok": False, "error": f"Provider HTTP {e.code}"})
            except Exception as e:
                return self.send_json(500, {"ok": False, "error": str(e)})

        if self.path == "/chat_stream":
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()

            def write_event(obj: dict):
                line = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
                self.wfile.write(line)
                self.wfile.flush()

            def confirm(command: str) -> bool:
                confirm_id = CONFIRMS.create(command)
                write_event({"type": "confirm", "id": confirm_id, "command": command})
                return CONFIRMS.wait(confirm_id)

            try:
                stream_ndjson(write_event, req_body, confirm)
            except urllib.error.HTTPError as e:
                write_event({"type": "error", "error": f"Provider HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')[:260]}"})
            except Exception as e:
                write_event({"type": "error", "error": str(e)})
            return

        if self.path == "/chat":
            events: list[dict] = []
            try:
                stream_ndjson(events.append, req_body)
            except urllib.error.HTTPError as e:
                return self.send_json(502, {"error": f"Provider HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')[:260]}"})
            except Exception as e:
                return self.send_json(500, {"error": str(e)})
            for ev in reversed(events):
                if ev.get("type") == "error":
                    return self.send_json(400, {"error": ev["error"]})
                if ev.get("type") == "done":
                    return self.send_json(200, {
                        "reply": ev["reply"],
                        "tool_calls_made": ev["tool_calls_made"],
                        "model": ev["model"],
                        "provider": ev["provider"],
                    })
            return self.send_json(500, {"error": "No response"})

        return self.send_json(404, {"error": "not found"})


def load_plugins() -> None:
    if not PLUGINS_DIR.is_dir():
        return

    def add_tools(tools_list, handler):
        for t in tools_list:
            n = t["function"]["name"]
            if n not in TOOL_NAMES:
                TOOLS.append(t)
                TOOL_NAMES.add(n)
                TOOL_BY_NAME[n] = t
        PLUGIN_TOOL_HANDLERS.append(handler)

    def add_keyword_group(keywords, tool_names, include_default=False):
        PLUGIN_KEYWORD_GROUPS.append((tuple(keywords), list(tool_names), include_default))

    def add_post_route(route, handler):
        PLUGIN_POST_ROUTES[route] = handler

    def add_prompt_block(text):
        if text:
            PLUGIN_PROMPT_BLOCKS.append(text)

    ctx = {
        "load_env": load_env,
        "resolve_endpoint": resolve_endpoint,
        "http_post_json": http_post_json,
        "add_tools": add_tools,
        "add_keyword_group": add_keyword_group,
        "add_post_route": add_post_route,
        "add_prompt_block": add_prompt_block,
    }
    for pfile in sorted(PLUGINS_DIR.glob("*.py")):
        if pfile.name.startswith("_"):
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"chino_plugin_{pfile.stem}", pfile)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                if callable(getattr(mod, "register", None)):
                    mod.register(ctx)
        except Exception as e:
            print(f"[plugin] Failed loading {pfile.name}: {e}", flush=True)


def main():
    global BRIDGE_TOKEN
    BRIDGE_TOKEN = load_or_create_token()
    load_plugins()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Chino AI v2 Bridge ({len(TOOLS)} tools + memory + vision + streaming) on http://{HOST}:{PORT}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
