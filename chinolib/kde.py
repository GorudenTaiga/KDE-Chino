"""Pengaturan KDE yang tercatat satu per satu di layout/kde.json."""
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from . import files
from .errors import ChinoError

_MISSING = "\x01tidak-ada\x01"


@dataclass(frozen=True)
class Item:
    file: str
    group: tuple
    key: str
    value: str | None  # None: kunci dihapus, jadi KDE memakai nilai bawaannya

    def __str__(self):
        return f"{self.file} {''.join(f'[{g}]' for g in self.group)} {self.key}"


@dataclass(frozen=True)
class KdeChange:
    item: Item
    current: str | None

    def __str__(self):
        def show(v):
            return "(bawaan)" if v is None else repr(v if len(v) < 70 else v[:67] + "...")
        return f"  {self.item}: {show(self.current)} -> {show(self.item.value)}"


def _run(*cmd) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError as e:
        raise ChinoError(f"{cmd[0]} belum terpasang") from e
    if r.returncode:
        raise ChinoError(f"{' '.join(cmd[:6])}...: {r.stderr.strip()}")
    return r.stdout


def _args(item: Item) -> list[str]:
    return ["--file", item.file, *(a for g in item.group for a in ("--group", g)), "--key", item.key]


def _read(item: Item) -> str | None:
    value = _run("kreadconfig6", *_args(item), "--default", _MISSING).removesuffix("\n")
    return None if value == _MISSING else value


def load(path: Path, home: Path) -> list[Item]:
    try:
        rows = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        raise ChinoError(f"{path}: {e}") from e
    return [Item(r["file"], tuple(r["group"]), r["key"],
                 None if r["value"] is None else r["value"].replace("@HOME@", str(home))) for r in rows]


def _expand(item: Item) -> list[Item]:
    """Kunci berakhiran * mewakili semua kunci yang ada di file dengan awalan itu. Hanya untuk menghapus."""
    if not item.key.endswith("*"):
        return [item]
    path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / item.file
    lines = path.read_text(errors="replace").splitlines() if path.is_file() else []
    header, inside, keys = "".join(f"[{g}]" for g in item.group), False, []
    for line in lines:
        if line.startswith("["):
            inside = line == header
        elif inside and "=" in line and line.startswith(item.key[:-1]):
            keys.append(line.split("=", 1)[0])
    return [Item(item.file, item.group, key, None) for key in keys]


def diff(items: list[Item]) -> list[KdeChange]:
    items = [real for item in items for real in _expand(item)]
    with ThreadPoolExecutor(8) as pool:
        current = list(pool.map(_read, items))
    return [KdeChange(i, c) for i, c in zip(items, current) if i.value != c]


def apply(changes: list[KdeChange], backup: Path, home: Path) -> None:
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    for name in {c.item.file for c in changes}:
        if (config / name).is_file():
            files.save_backup(config / name, config.parent, backup)
    for c in changes:
        value = ["--delete", ""] if c.item.value is None else ["--", c.item.value]
        _run("kwriteconfig6", *_args(c.item), *value)
    # kwriteconfig6 tidak melapor jika gagal menulis, misalnya saat disk penuh.
    if left := diff([c.item for c in changes]):
        raise ChinoError("pengaturan KDE ini tidak tersimpan (disk penuh?): " + ", ".join(str(c.item) for c in left))


def collect(path: Path, home: Path) -> tuple[list[KdeChange], bytes]:
    """Yang berubah di laptop, dan isi baru untuk kde.json."""
    changes = diff([i for i in load(path, home) if not i.key.endswith("*")])
    live = {(c.item.file, c.item.group, c.item.key): c.current for c in changes}
    rows = json.loads(path.read_text())
    for r in rows:
        key = (r["file"], tuple(r["group"]), r["key"])
        if key in live:
            r["value"] = None if live[key] is None else live[key].replace(str(home), "@HOME@")
    lines = ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in rows)
    return changes, f"[\n{lines}\n]\n".encode()
