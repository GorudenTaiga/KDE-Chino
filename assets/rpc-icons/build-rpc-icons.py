#!/usr/bin/env python3
"""Generate 512x512 Catppuccin Mocha Discord Rich Presence icons from local Chino sprites."""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SPRITES = ROOT / "assets/chino-sprites"
OUT = ROOT / "assets/rpc-icons"

SPECS = [
    {
        "out": "chino-workstation.png",
        "src": "chino_2026_chara.webp",
        "accent": "#74c7ec",
        "bg": "#1e1e2e",
        "glow": "#313244",
        "crop": "800x800+0+0",
        "resize": "456x456",
        "gravity": "south",
    },
    {
        "out": "pomodoro-focus.png",
        "src": "chino_2023_conductor.webp",
        "accent": "#fab387",
        "bg": "#1e1e2e",
        "glow": "#3b2c2a",
        "crop": "1200x1200+65+20",
        "resize": "456x456",
        "gravity": "south",
    },
    {
        "out": "pomodoro-break.png",
        "src": "tippy_2023_op1.png",
        "accent": "#a6e3a1",
        "bg": "#1e1e2e",
        "glow": "#25382e",
        "crop": None,
        "resize": "390x390",
        "gravity": "center",
    },
    {
        "out": "chino-music.png",
        "src": "chino_2024_top.png",
        "accent": "#f5c2e7",
        "bg": "#1e1e2e",
        "glow": "#36293b",
        "crop": "860x860+0+0",
        "resize": "456x456",
        "gravity": "south",
    },
    {
        "out": "devenv-docker.png",
        "src": "chino_2020_regene.png",
        "accent": "#89b4fa",
        "bg": "#1e1e2e",
        "glow": "#25304a",
        "crop": "1100x1100+40+0",
        "resize": "456x456",
        "gravity": "south",
    },
    {
        "out": "arch-kde.png",
        "src": "chino_2019_clockwork.png",
        "accent": "#b4befe",
        "bg": "#1e1e2e",
        "glow": "#2c2e48",
        "crop": "860x860+4+0",
        "resize": "456x456",
        "gravity": "south",
    },
]


def build_icon(spec: dict) -> Path:
    src = SPRITES / spec["src"]
    dst = OUT / spec["out"]
    bg = spec["bg"]
    glow = spec["glow"]
    accent = spec["accent"]

    # Create radial Mocha backdrop + rounded border ring, then composite cropped sprite cleanly inside clip mask
    fg_cmd = [str(src)]
    if spec["crop"]:
        fg_cmd += ["-crop", spec["crop"], "+repage"]
    fg_cmd += ["-resize", spec["resize"]]

    cmd = [
        "magick",
        "-size", "512x512",
        f"radial-gradient:{glow}-{bg}",
        "(",
        "-size", "512x512", "xc:none",
        "-fill", "white",
        "-draw", "roundrectangle 8,8 504,504 112,112",
        ")",
        "-alpha", "set",
        "-compose", "DstIn", "-composite",
        "(",
        *fg_cmd,
        ")",
        "-gravity", spec["gravity"],
        "-compose", "Over", "-composite",
        "(",
        "-size", "512x512", "xc:none",
        "-fill", "white",
        "-draw", "roundrectangle 8,8 504,504 112,112",
        ")",
        "-compose", "DstIn", "-composite",
        "(",
        "-size", "512x512", "xc:none",
        "-fill", "none",
        "-stroke", accent,
        "-strokewidth", "10",
        "-draw", "roundrectangle 12,12 500,500 108,108",
        ")",
        "-compose", "Over", "-composite",
        str(dst),
    ]
    subprocess.run(cmd, check=True)
    return dst


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for spec in SPECS:
        path = build_icon(spec)
        print(f"Generated {path.name}")


if __name__ == "__main__":
    main()
