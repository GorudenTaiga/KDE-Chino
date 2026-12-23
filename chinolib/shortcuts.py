"""Pintasan global di sesi yang sedang berjalan.

Layanan pintasan KDE menulis ulang kglobalshortcutsrc dari ingatannya sendiri, jadi perubahan
di file saja bisa hilang lagi sebelum login berikutnya.
"""
import json
import subprocess

from .errors import ChinoError

FILE = "kglobalshortcutsrc"
_MODIFIERS = {"Shift": 0x02000000, "Ctrl": 0x04000000, "Alt": 0x08000000, "Meta": 0x10000000}
_NAMED = {"Space": 0x20}
_SAVE = "6"  # SetPresent | NoAutoloading


def codes(text: str) -> list[int]:
    """Kode tombol Qt, misalnya "Alt+Space\tMeta+P" menjadi dua angka."""
    out = []
    for combo in text.split("\t"):
        if combo in ("", "none"):
            continue
        *modifiers, key = combo.split("+")
        try:
            code = _NAMED[key] if key in _NAMED else ord(key) if key.isascii() and key.isalnum() and key == key.upper() else None
            out.append(code + sum(_MODIFIERS[m] for m in modifiers))
        except (KeyError, TypeError):
            raise ChinoError(f"pintasan {combo!r} tidak dikenal") from None
    return out


def _call(method: str, signature: str, *args) -> list | None:
    r = subprocess.run(["busctl", "--user", "--json=short", "call", "org.kde.kglobalaccel", "/kglobalaccel",
                        "org.kde.KGlobalAccel", method, signature, *map(str, args)], capture_output=True, text=True)
    return json.loads(r.stdout or '{"data": []}')["data"] if r.returncode == 0 else None


def owners(combo: str) -> list[str]:
    data = _call("getGlobalShortcutsByKey", "i", codes(combo)[0])
    return [row[2] for row in data[0]] if data else []


def push(changes: list) -> None:
    items = [c.item for c in changes if c.item.file == FILE]
    if not items or _call("allComponents", "") is None:
        return
    # Yang dilepas lebih dulu, supaya tombolnya bebas untuk pemilik baru.
    for i in sorted(items, key=lambda i: bool(i.value) and i.value != "none"):
        component = i.group[-1]
        if i.value is None:
            _call("unregister", "ss", component, i.key)
            continue
        name = component.removesuffix(".desktop")
        action = ("4", component, i.key, name, name)
        _call("doRegister", "as", *action)
        keys = codes(i.value)
        _call("setShortcutKeys", "asa(ai)u", *action, len(keys), *(n for k in keys for n in (4, k, 0, 0, 0)), _SAVE)
