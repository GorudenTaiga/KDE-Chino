"""Plugin Chino AI: inspeksi port dev lokal, log container devenv, dan git staged diff."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

DEV_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "dev_ports",
            "description": "Lihat daftar server pengembangan lokal yang sedang mendengarkan port TCP.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "devenv_logs",
            "description": "Baca 40 baris log terakhir dari container dev-env (postgres, mysql, redis, mongo, minio, mailpit, dll.).",
            "parameters": {
                "type": "object",
                "properties": {"service": {"type": "string", "description": "Nama service devenv"}},
                "required": ["service"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_staged_diff",
            "description": "Baca ringkasan perubahan git staged di sebuah folder proyek untuk membuat pesan commit.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Path folder repo git (mendukung ~)"}},
                "required": ["path"],
            },
        },
    },
]

ALLOWED_SVCS = {"postgres", "mysql", "sqlserver", "redis", "mongo", "adminer", "mailpit", "minio", "dozzle", "qdrant"}


def handle(name: str, args: dict) -> str | None:
    if name == "dev_ports":
        r = subprocess.run(["ss", "-Hltnp"], capture_output=True, text=True, timeout=6)
        rows = []
        for line in r.stdout.splitlines():
            cols = line.split()
            if len(cols) < 4:
                continue
            port = cols[3].rpartition(":")[2]
            if not port.isdigit() or int(port) >= 32768:
                continue
            m = re.search(r'"([^"]+)",pid=(\d+)', line)
            proc = f"{m.group(1)} (pid {m.group(2)})" if m else "proses"
            rows.append(f"- :{port} -> {proc}")
        return "\n".join(sorted(set(rows))) or "Tidak ada port dev lokal aktif."

    if name == "devenv_logs":
        svc = str(args.get("service", "")).strip().lower()
        if svc not in ALLOWED_SVCS:
            return f"Service tidak dikenal. Pilihan: {', '.join(sorted(ALLOWED_SVCS))}"
        r = subprocess.run(["docker", "logs", "--tail", "40", f"dev-{svc}"], capture_output=True, text=True, timeout=10)
        out = (r.stdout + "\n" + r.stderr).strip()
        return out[-4000:] if out else f"Container dev-{svc} belum punya log atau tidak ada."

    if name == "git_staged_diff":
        target = Path(str(args.get("path", ""))).expanduser()
        if not (target / ".git").exists():
            return f"Bukan repo git: {target}"
        r = subprocess.run(["git", "-C", str(target), "diff", "--cached", "--stat", "-p"], capture_output=True, text=True, timeout=10)
        return r.stdout[:5000] if r.stdout.strip() else "Belum ada perubahan di git staging area."

    return None


def register(ctx: dict) -> None:
    ctx["add_tools"](DEV_TOOLS, handle)
    ctx["add_keyword_group"](("port", "server", "docker", "log", "devenv", "commit", "diff"), [t["function"]["name"] for t in DEV_TOOLS], True)
