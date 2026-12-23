"""Kunci akses AI bridge: token bersama dan pemeriksaan permintaan.

Bridge hanya boleh dipanggil program milik pengguna, bukan halaman web. Browser selalu
mengirim Origin pada permintaan lintas situs, dan Host asing menandakan DNS rebinding.
"""
from __future__ import annotations

import hmac
import os
import secrets
from collections.abc import Mapping
from pathlib import Path

TOKEN_FILE = Path.home() / ".config/chino/bridge-token"
TOKEN_HEADER = "X-Chino-Token"
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


def load_or_create_token(path: Path = TOKEN_FILE) -> str:
    try:
        token = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        token = ""
    if token:
        return token
    token = secrets.token_urlsafe(32)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(token + "\n")
    os.replace(tmp, path)
    return token


def check_request(method: str, headers: Mapping[str, str], token: str) -> tuple[int, str] | None:
    """Kembalikan (kode, pesan) jika permintaan ditolak, atau None jika diizinkan."""
    if headers.get("Origin") is not None:
        return 403, "Permintaan dari halaman web ditolak"
    if (headers.get("Host") or "").rsplit(":", 1)[0] not in ALLOWED_HOSTS:
        return 403, "Host tidak dikenal"
    sent = headers.get(TOKEN_HEADER) or ""
    if not token or not hmac.compare_digest(sent.encode("utf-8", "surrogateescape"), token.encode("utf-8")):
        return 401, "Token bridge salah atau tidak ada"
    if method == "POST":
        content_type = (headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            return 415, "Content-Type harus application/json"
    return None
