"""Plugin Chino AI: pencarian dan catatan cepat terintegrasi ke Vault Obsidian."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

HOME = Path.home()
OBS_CONFIG = HOME / ".config/obsidian/obsidian.json"

OBSIDIAN_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "obsidian_search",
            "description": "Cari catatan Markdown di Vault Obsidian milik pengguna berdasarkan kata kunci.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Kata kunci judul atau isi catatan"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "obsidian_append_daily",
            "description": "Tambahkan catatan singkat ke Daily Note hari ini di Vault Obsidian utama pengguna.",
            "parameters": {
                "type": "object",
                "properties": {"note": {"type": "string", "description": "Isi catatan Markdown yang ditambahkan"}},
                "required": ["note"],
            },
        },
    },
]


def _vaults() -> list[Path]:
    if not OBS_CONFIG.is_file():
        return []
    try:
        data = json.loads(OBS_CONFIG.read_text(encoding="utf-8"))
        out = []
        for meta in data.get("vaults", {}).values():
            p = Path(meta.get("path", ""))
            if p.is_dir():
                out.append(p)
        return out
    except (OSError, ValueError):
        return []


def handle(name: str, args: dict) -> str | None:
    if name not in ("obsidian_search", "obsidian_append_daily"):
        return None
    vaults = _vaults()
    if not vaults:
        return "Vault Obsidian tidak ditemukan (buka Obsidian sekali untuk mendaftarkan vault)."

    if name == "obsidian_search":
        q = str(args.get("query", "")).strip().lower()
        if not q:
            return "Kata kunci pencarian kosong."
        hits: list[str] = []
        for vault in vaults:
            for md in vault.rglob("*.md"):
                if ".obsidian" in md.parts or ".trash" in md.parts:
                    continue
                try:
                    text = md.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                if q in md.name.lower() or q in text.lower():
                    snippet = next((ln.strip() for ln in text.splitlines() if q in ln.lower()), "")[:140]
                    hits.append(f"- {md.relative_to(vault)}: {snippet}")
                    if len(hits) >= 12:
                        break
        return "\n".join(hits) if hits else f"Tidak ada catatan Obsidian cocok dengan '{q}'."

    note = str(args.get("note", "")).strip()
    if not note:
        return "Isi catatan kosong."
    vault = vaults[0]
    daily_dir = vault / "Daily Notes" if (vault / "Daily Notes").is_dir() else vault
    today = dt.date.today().strftime("%Y-%m-%d")
    stamp = dt.datetime.now().strftime("%H:%M")
    target = daily_dir / f"{today}.md"
    prefix = "" if target.is_file() else f"# {today}\n\n"
    with target.open("a", encoding="utf-8") as f:
        f.write(f"{prefix}- [{stamp}] {note}\n")
    return f"Tersimpan ke {target.name} ({vault.name})."


def register(ctx: dict) -> None:
    ctx["add_tools"](OBSIDIAN_TOOLS, handle)
    ctx["add_keyword_group"](("obsidian", "vault", "daily note", "catatan"), [t["function"]["name"] for t in OBSIDIAN_TOOLS], True)
