#!/usr/bin/env python3
"""Ukur CPU plasmashell dan KWin, dalam persen dari satu core.

    tools/ukur_widget.py desktop [DETIK]         desktop yang sedang berjalan
    tools/ukur_widget.py sesi [--tanpa NAMA]...  susunan repo di sesi Plasma terpisah, lalu tanpa tiap NAMA
"""
import argparse
import contextlib
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from chinolib import layout  # noqa: E402
from tests import plasma_session  # noqa: E402


def _ticks(pid: int) -> int:
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return int(fields[11]) + int(fields[12])


def cpu_percent(pid: int, seconds: float) -> float:
    before, start = _ticks(pid), time.monotonic()
    time.sleep(seconds)
    return (_ticks(pid) - before) / os.sysconf("SC_CLK_TCK") / (time.monotonic() - start) * 100


def arrangement(keep, screens: int = 1) -> dict:
    """Susunan repo dengan widget yang lolos `keep(nama)`, tanpa wallpaper video."""
    data = json.loads((ROOT / "layout/plasma.json").read_text())
    for kind in ("desktops", "panels"):
        data[kind] = [c for c in data[kind] if c["screen"] < screens]
        for c in data[kind]:
            c["widgets"] = [w for w in c["widgets"] if keep(w["plugin"])]
            if "wallpaper" in c:
                c["wallpaper"] = {"plugin": "org.kde.color", "config": {}}
    return data


@contextlib.contextmanager
def session(data: dict, screens: int = 1, prepare=None):
    def fill(home: Path):
        shutil.copytree(ROOT / "home/.local/share/plasma", home / ".local/share/plasma")
        (home / "Pictures").mkdir()
        (home / "Pictures/Chino-Sprites").symlink_to(ROOT / "assets/chino-sprites")
        if prepare:
            prepare(home)

    with plasma_session.PlasmaSession(outputs=screens, prepare=fill) as s:
        layout.apply(data, s.home, s.home / "cadangan", reset=True, stop=s.stop_shell, start=s.start_shell)
        time.sleep(4)
        yield s


def _measure(pids: dict, seconds: float) -> str:
    with ThreadPoolExecutor() as pool:
        values = pool.map(lambda p: cpu_percent(p, seconds), pids.values())
        return "  ".join(f"{n} {v:5.1f}%" for n, v in zip(pids, values))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("desktop").add_argument("seconds", nargs="?", type=float, default=20)
    sub.add_parser("sesi").add_argument("--tanpa", action="append", default=[])
    args = parser.parse_args()
    if args.mode == "desktop":
        def pid(name):
            return int(subprocess.run(["pgrep", "-n", "-u", str(os.getuid()), "-x", name],
                                      capture_output=True, text=True, check=True).stdout)
        print(_measure({n: pid(n) for n in ("plasmashell", "kwin_wayland")}, args.seconds))
        return

    def one(without):
        with session(arrangement(lambda name: not without or without not in name)) as s:
            return _measure({"plasmashell": s.shell.pid, "kwin_wayland": s.kwin.pid}, 8)

    with ThreadPoolExecutor(4) as pool:
        for without, text in zip(["", *args.tanpa], pool.map(one, ["", *args.tanpa])):
            print(f"{text}  {'tanpa ' + without if without else 'semua widget'}")


if __name__ == "__main__":
    main()
