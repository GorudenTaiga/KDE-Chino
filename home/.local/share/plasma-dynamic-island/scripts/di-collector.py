#!/usr/bin/env python3
"""Persistent single-process Dynamic Island collector (zero NVMe writes, tmpfs only).

Replaces the bash fork+exec loop in di-v13-collector.sh:
- Writes JSON snapshots exclusively to $XDG_RUNTIME_DIR/chino/di/ (RAM tmpfs)
- Reads /proc/stat, /proc/meminfo, /proc/[pid]/cmdline directly in-process
- Queries NVIDIA GPU utilization directly via libnvidia-ml.so.1 (ctypes, zero nvidia-smi spawns)
- Polls MPRIS/speaker only when needed and skips Ollama/LM Studio HTTP calls when idle
"""
from __future__ import annotations

import ctypes
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True

HOME = Path.home()
RUNTIME_ROOT = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
OUT_DIR = Path(os.environ.get("DI_OUT_DIR") or (RUNTIME_ROOT / "chino/di"))
PROC = Path(os.environ.get("DI_PROC") or "/proc")
ENV_FILE = HOME / ".config/dynamic-island.env"

TERMINAL_RE = re.compile(
    r"konsole|kitty|alacritty|ghostty|tilix|yakuake|wezterm|foot|gnome-terminal|xfce4-terminal|terminator",
    re.I,
)
INSTALL_PATTERNS = (
    ("pacman", re.compile(r"(^|/)pacman$")),
    ("yay", re.compile(r"(^|/)(yay|paru)$")),
    ("uv", re.compile(r"\buv\s+(tool\s+|pip\s+)?(install|uninstall)\b")),
    ("pip", re.compile(r"\bpip3?\s+(install|uninstall)\b")),
    ("js", re.compile(r"\b(pnpm|bun|npm)\s+(add|install|remove|uninstall)\b")),
    ("compose", re.compile(r"\bdocker[\s-]+compose\s+.*(pull|build|up)\b")),
    ("flatpak", re.compile(r"\bflatpak\s+(install|uninstall)\b")),
)

_RUNNING = True


def _stop(_sig, _frame):
    global _RUNNING
    _RUNNING = False


class _NvmlUtil(ctypes.Structure):
    _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]


class NvmlReader:
    """Zero-fork NVIDIA GPU utilization sampler via libnvidia-ml.so.1."""

    def __init__(self) -> None:
        self.lib = None
        self.handles: list[tuple[str, ctypes.c_void_p]] = []
        self._init()

    def _init(self) -> None:
        for soname in ("libnvidia-ml.so.1", "libnvidia-ml.so"):
            try:
                lib = ctypes.CDLL(soname)
                if lib.nvmlInit_v2() != 0:
                    continue
                count = ctypes.c_uint(0)
                if lib.nvmlDeviceGetCount_v2(ctypes.byref(count)) != 0 or count.value == 0:
                    lib.nvmlShutdown()
                    continue
                handles = []
                for idx in range(count.value):
                    h = ctypes.c_void_p()
                    if lib.nvmlDeviceGetHandleByIndex_v2(idx, ctypes.byref(h)) == 0:
                        buf = ctypes.create_string_buffer(96)
                        name = f"NVIDIA GPU {idx}"
                        if lib.nvmlDeviceGetName(h, buf, len(buf)) == 0:
                            name = buf.value.decode("utf-8", "replace").strip() or name
                        handles.append((name, h))
                if handles:
                    self.lib = lib
                    self.handles = handles
                    return
                lib.nvmlShutdown()
            except OSError:
                continue

    def sample(self) -> list[dict]:
        if not self.lib or not self.handles:
            return []
        rows = []
        util = _NvmlUtil()
        for name, h in self.handles:
            val = None
            if self.lib.nvmlDeviceGetUtilizationRates(h, ctypes.byref(util)) == 0:
                val = float(util.gpu)
            rows.append({"name": name, "util": val})
        return rows

    def close(self) -> None:
        if self.lib:
            try:
                self.lib.nvmlShutdown()
            except Exception:
                pass
            self.lib = None


class Writer:
    def __init__(self, out_dir: Path) -> None:
        self.out_dir = out_dir
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.written: dict[str, str] = {}

    def write(self, name: str, payload: dict) -> None:
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n"
        path = self.out_dir / name
        if self.written.get(name) == body and path.exists():
            return
        tmp = self.out_dir / f".{name}.{os.getpid()}"
        try:
            tmp.write_text(body, encoding="utf-8")
            os.replace(tmp, path)
            self.written[name] = body
        except OSError:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def run_short(cmd: list[str], timeout: float = 1.5) -> str:
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL, timeout=timeout).strip()
    except Exception:
        return ""


def read_user_name(cache: dict) -> str:
    try:
        st = ENV_FILE.stat()
        key = (st.st_mtime_ns, st.st_size)
        if cache.get("key") == key:
            return cache["val"]
        raw = ""
        for line in ENV_FILE.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^\s*(?:export\s+)?DI_USER_NAME\s*=\s*(.+?)\s*$", line)
            if m:
                raw = m.group(1).strip().strip('"').strip("'")
        cache["key"], cache["val"] = key, raw
        return raw
    except OSError:
        return ""


def read_cpu(state: dict) -> float | None:
    try:
        parts = (PROC / "stat").read_text().splitlines()[0].split()
        vals = [int(x) for x in parts[1:11]]
        idle = vals[3] + vals[4]
        total = sum(vals[:8])
    except Exception:
        return None
    prev_idle = state.get("idle", 0)
    prev_total = state.get("total", 0)
    state["idle"], state["total"] = idle, total
    dt = total - prev_total
    di = idle - prev_idle
    if dt > 0 and 0 <= di <= dt:
        return round(100.0 * (dt - di) / dt, 1)
    return None


def read_ram() -> float:
    total = avail = 0
    try:
        for line in (PROC / "meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                total = int(line.split()[1])
            elif line.startswith("MemAvailable:"):
                avail = int(line.split()[1])
                break
    except OSError:
        return 0.0
    return round(100.0 * (total - avail) / total, 1) if total > 0 else 0.0


def find_terminal_pid(pid: int) -> int:
    cur = pid
    for _ in range(12):
        if cur <= 1:
            break
        try:
            comm = (PROC / f"{cur}/comm").read_text().strip()
            if TERMINAL_RE.search(comm):
                return cur
            st = (PROC / f"{cur}/stat").read_text()
            ppid = int(st[st.rfind(")") + 2:].split()[1])
            if ppid == cur:
                break
            cur = ppid
        except Exception:
            break
    return 0


def scan_procs_for_install_and_llm() -> tuple[dict | None, bool, bool]:
    """Single /proc pass for both package installs and active Ollama/LM Studio inference."""
    install = None
    ollama_busy = False
    lms_present = False
    my_pid = os.getpid()

    for entry in os.scandir(PROC):
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid == my_pid:
            continue
        try:
            comm = Path(entry.path, "comm").read_text().strip()
        except OSError:
            continue

        if comm == "ollama":
            for cf in glob.glob(f"{entry.path}/task/*/children"):
                try:
                    if Path(cf).read_text().strip():
                        ollama_busy = True
                        break
                except OSError:
                    pass
            continue

        if comm in ("llama-server", "lms"):
            lms_present = True

        if install is None and comm in ("pacman", "yay", "paru", "uv", "pip", "pip3", "pnpm", "bun", "npm", "docker", "flatpak"):
            try:
                raw = Path(entry.path, "cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "replace").strip()
            except OSError:
                continue
            if not raw:
                continue
            for kind, pat in INSTALL_PATTERNS:
                if (kind in ("pacman", "yay") and pat.search(comm)) or pat.search(raw):
                    action = "removing" if re.search(r"(-[Rr]\b|\b(uninstall|remove)\b)", raw) else "installing"
                    if kind == "compose":
                        pkg = "docker-compose"
                    elif kind in ("pacman", "yay"):
                        toks = [t for t in raw.split() if not t.startswith("-")]
                        pkg = toks[-1] if len(toks) > 1 else ""
                    else:
                        m = re.search(r"(?:add|install|remove|uninstall)\s+(\S+)", raw)
                        pkg = m.group(1) if m else ""
                    install = {
                        "action": action,
                        "package": pkg,
                        "command": raw[:180],
                        "pid": pid,
                        "terminal_pid": find_terminal_pid(pid),
                        "completed_at": 0,
                    }
                    break

    if not lms_present:
        for tcp in (PROC / "net/tcp", PROC / "net/tcp6"):
            try:
                if ":04D2 " in tcp.read_text():
                    lms_present = True
                    break
            except OSError:
                pass
    return install, ollama_busy, lms_present


def sample_ollama() -> dict | None:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=0.4) as r:
            data = json.load(r)
        models = data.get("models") or []
        if not models:
            return None
        m = models[0]
        vram = int(m.get("size_vram") or m.get("size") or 0)
        return {
            "updated_ms": int(time.time() * 1000),
            "model": m.get("name") or m.get("model") or "",
            "context": m.get("context_length") or "",
            "runner": "ollama",
            "cpu": 0.0,
            "ram": 0.0,
            "ram_mb": round(vram / (1024 * 1024), 1),
            "size_mb": round(vram / (1024 * 1024), 1),
            "gpu": 0.0,
            "phase": "busy",
            "tokens_per_second": 0.0,
            "loaded": True,
        }
    except Exception:
        return None


def sample_media(state: dict, now: float) -> dict | None:
    status = run_short(["playerctl", "status"], timeout=1.0)
    if status != "Playing" and status == state.get("status") and now < state.get("next", 0.0):
        return None
    state["status"] = status
    state["next"] = now + 30.0

    title = artist = source = ""
    playing = False
    if status in ("Playing", "Paused"):
        playing = status == "Playing"
        meta = run_short(["playerctl", "metadata", "--format", "{{title}}\n{{artist}}\n{{playerName}}"], timeout=1.0)
        parts = meta.splitlines()
        title = parts[0] if len(parts) > 0 else ""
        artist = parts[1] if len(parts) > 1 else ""
        source = parts[2] if len(parts) > 2 else ""

    if now >= state.get("speaker_next", 0.0) or not state.get("speaker"):
        speaker = ""
        insp = run_short(["wpctl", "inspect", "@DEFAULT_AUDIO_SINK@"], timeout=1.0)
        for line in insp.splitlines():
            if "node.description" in line and '"' in line:
                speaker = line.split('"')[1]
                break
        state["speaker"] = speaker
        state["speaker_next"] = now + 30.0

    return {
        "title": title,
        "artist": artist,
        "source": source,
        "bus_name": source,
        "speaker": state.get("speaker", ""),
        "playing": playing,
    }


def main() -> int:
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    writer = Writer(OUT_DIR)
    nvml = NvmlReader()
    cpu_state: dict = {}
    user_cache: dict = {}
    media_state: dict = {"status": "-", "next": 0.0, "speaker": "", "speaker_next": 0.0}
    gpu_rows: list[dict] = []
    gpu_next = 0.0
    last_install: dict | None = None
    last_install_done = 0.0
    llm_idle_payload: dict | None = None

    # Prime CPU delta
    read_cpu(cpu_state)
    time.sleep(0.2)

    tick = 0
    try:
        while _RUNNING:
            now = time.monotonic()
            install, ollama_busy, lms_present = (None, False, False)
            if tick % 2 == 0:
                install, ollama_busy, lms_present = scan_procs_for_install_and_llm()

                # Install state with 5s completion grace
                if install:
                    last_install = install
                    last_install_done = 0.0
                    writer.write("dynamic-island-install.json", install)
                elif last_install:
                    if last_install_done == 0.0:
                        last_install_done = time.time()
                        la = "installed" if last_install["action"] == "installing" else "removed"
                        last_install = {**last_install, "action": la, "completed_at": int(last_install_done)}
                    if time.time() - last_install_done <= 5.0:
                        writer.write("dynamic-island-install.json", last_install)
                    else:
                        last_install = None
                        last_install_done = 0.0
                        writer.write("dynamic-island-install.json", {
                            "action": "none", "package": "", "command": "", "pid": 0, "terminal_pid": 0, "completed_at": 0
                        })
                else:
                    writer.write("dynamic-island-install.json", {
                        "action": "none", "package": "", "command": "", "pid": 0, "terminal_pid": 0, "completed_at": 0
                    })

                # System CPU / RAM / GPU (NVML every 6s, zero subprocess forks)
                if now >= gpu_next:
                    gpu_rows = nvml.sample()
                    gpu_next = now + 6.0
                writer.write("dynamic-island-sys.json", {
                    "cpu": read_cpu(cpu_state),
                    "ram": read_ram(),
                    "gpus": gpu_rows,
                    "user_name": read_user_name(user_cache),
                })

                # Media
                m = sample_media(media_state, now)
                if m is not None:
                    writer.write("dynamic-island-media.json", m)

                # LLM (only queries HTTP when Ollama child or LM Studio port exists)
                llm = sample_ollama() if ollama_busy else None
                if llm:
                    if gpu_rows and gpu_rows[0].get("util") is not None:
                        llm["gpu"] = gpu_rows[0]["util"]
                    llm_idle_payload = None
                    writer.write("dynamic-island-llm.json", llm)
                else:
                    if llm_idle_payload is None:
                        llm_idle_payload = {
                            "updated_ms": int(time.time() * 1000),
                            "model": "", "context": "", "runner": "",
                            "cpu": 0, "ram": 0, "ram_mb": 0, "size_mb": 0, "gpu": 0,
                            "phase": "idle", "tokens_per_second": 0, "loaded": False,
                        }
                    writer.write("dynamic-island-llm.json", llm_idle_payload)

            tick += 1
            time.sleep(1.5)
    finally:
        nvml.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
