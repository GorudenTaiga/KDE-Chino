"""Aplikasi yang sedang berjalan, dari cgroup systemd. Dipakai peringatan suhu dan pengumpul kabar."""
import os
import re
from pathlib import Path

APPS = Path("/sys/fs/cgroup/user.slice/user-{0}.slice/user@{0}.service/app.slice".format(os.getuid()))


def folders(apps: Path) -> list[Path]:
    """Folder cgroup aplikasi berjendela. Yang berjalan di latar sejak login tidak ikut."""
    return [f for pattern in ("app-*.scope", "app-*.service", "kitty-*.scope") for f in apps.glob(pattern)
            if not f.name.endswith("@autostart.service")]


def app_name(unit: str) -> str:
    """app-org.chromium.Chromium-123.scope -> Chromium"""
    app = re.sub(r"^app-(flatpak-)?|(@[^@]*\.service|-\d+\.scope|\.service|\.scope)$", "", unit)
    app = re.sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), app)
    home = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    for data in (home, *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")):
        try:
            for line in (Path(data) / f"applications/{app}.desktop").read_text().splitlines():
                if line.startswith("Name="):
                    return line[5:].strip()
        except (OSError, UnicodeDecodeError):
            pass
    return app.rsplit(".", 1)[-1]


def owners(units: dict) -> dict:
    """{unit: pid} -> {unit: nama aplikasi}. Isi terminal kitty ada di unit sendiri: kitty-<pid kitty>-<nomor>.scope"""
    names = {unit: app_name(unit) for unit in units if unit.startswith("app-")}
    by_pid = {pid: names[unit] for unit in names for pid in units[unit]}
    for unit in units:
        if match := re.match(r"kitty-(\d+)", unit):
            if name := by_pid.get(int(match[1])):
                names[unit] = name
    return names
