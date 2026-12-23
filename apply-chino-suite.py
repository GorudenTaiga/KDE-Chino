#!/usr/bin/env python3
"""Apply ClearClock + plaintop + Kurve (CAVA) + Dynamic Island + Chino Photo Cards."""
import json
import shutil
import subprocess
import time
from pathlib import Path

APPLETSRC = Path.home() / ".config/plasma-org.kde.plasma.desktop-appletsrc"
BACKUP = Path.home() / ".config/backups-pre-rice/appletsrc.pre-suite"
WP_DIR = Path.home() / "Pictures/Wallpapers"


def load_ini(path: Path) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {}
    current = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            sections.setdefault(current, {})
        elif current is not None and "=" in raw:
            k, v = raw.split("=", 1)
            sections[current][k] = v
    return sections


def dump_ini(sections: dict[str, dict[str, str]], path: Path) -> None:
    lines = []
    for sec, kv in sections.items():
        lines.append(f"[{sec}]")
        for k, v in kv.items():
            lines.append(f"{k}={v}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(APPLETSRC, BACKUP)

    print("Stopping plasmashell...")
    subprocess.run(["systemctl", "--user", "stop", "plasma-plasmashell"], check=False)
    time.sleep(1.5)

    sec = load_ini(APPLETSRC)

    # Clear all old desktop applets on Containment 1 (so zero duplicates/ugly boxes remain)
    for k in [k for k in list(sec.keys()) if k.startswith("Containments][1][Applets][")]:
        del sec[k]

    # Exact clean layout on DP-2 (1920x1080):
    # - Left column (x=48..432): ClearClock, compact plaintop HUD, Kurve audio visualizer, 2 Polaroid Chino cards
    # - Bottom-right accent (x=1664, y=720): 1 tilted Rabbit House Chino Polaroid card
    geom = (
        "Applet-59:48,72,384,160,0;"
        "Applet-65:56,248,368,264,0;"
        "Applet-70:48,544,384,128,0;"
        "Applet-71:48,720,184,224,0;"
        "Applet-72:248,720,184,224,0;"
        "Applet-73:1664,720,208,240,0;"
    )
    sec["Containments][1"]["ItemGeometries-1920x1080"] = geom
    sec["Containments][1"]["ItemGeometriesHorizontal"] = geom

    # 1. ClearClock (Outfit-Bold navy + Smooch cursive Sapphire day + Outfit date)
    sec["Containments][1][Applets][59"] = {
        "immutability": "1",
        "plugin": "org.kde.plasma.clearclock",
    }
    sec["Containments][1][Applets][59][Configuration][Appearance"] = {
        "clockUse24hFormat": "true",
        "clockShowSeconds": "false",
        "clockSeparator": ":",
        "clockFontColor": "#313244",
        "clockFontFamily": "ccdefault",
        "clockBoldText": "true",
        "clockFontSize": "112",
        "clockShadowEnabled": "true",
        "clockShadowColor": "#4074c7ec",
        "clockShadowRadius": "14",
        "showDayDisplay": "true",
        "dayFontColor": "#74c7ec",
        "dayFontFamily": "ccdefault",
        "dayFontSize": "54",
        "dayShadowEnabled": "true",
        "dayShadowColor": "#d0ffffff",
        "dayShadowRadius": "6",
        "showDateDisplay": "true",
        "dateCustomDateFormat": "d MMMM yyyy",
        "dateFontColor": "#45475a",
        "dateFontFamily": "ccdefault",
        "dateBoldText": "true",
        "dateFontSize": "15",
        "dateLetterSpacing": "3",
        "dateShadowEnabled": "false",
    }

    # 2. plaintop — COMPACT minimalist HUD (only CPU, RAM, GPU, Disk, Net, Battery — NO duplicate clock/journal/passport!)
    compact_blocks = json.dumps([
        {
            "id": "cpu",
            "type": "cpu",
            "enabled": True,
            "params": {
                "per_socket": False,
                "model_line": False,
                "frequency": False,
                "top_processes": 0,
                "fans": [],
                "warn": 90,
                "warn_temp": 85,
                "history": 0,
            },
        },
        {
            "id": "mem",
            "type": "memory",
            "enabled": True,
            "params": {
                "totals": True,
                "top_processes": 0,
                "warn": 90,
                "history": 0,
            },
        },
        {
            "id": "gpu",
            "type": "gpu",
            "enabled": True,
            "params": {
                "details": True,
                "warn": 95,
                "warn_temp": 90,
                "history": 0,
            },
        },
        {
            "id": "sep1",
            "type": "separator",
            "enabled": True,
            "params": {},
        },
        {
            "id": "disks",
            "type": "disks",
            "enabled": True,
            "params": {
                "mounts": ["/"],
                "nvme_temp": True,
                "nvmeSensor": "",
                "warn": 90,
            },
        },
        {
            "id": "net",
            "type": "network",
            "enabled": True,
            "params": {
                "interface": "",
                "address": False,
                "totals": False,
                "signal": False,
                "history": 0,
            },
        },
        {
            "id": "battery",
            "type": "battery",
            "enabled": True,
            "params": {
                "warn_low": 15,
            },
        },
    ])
    sec["Containments][1][Applets][65"] = {
        "immutability": "1",
        "plugin": "org.s1dd1.plaintop",
    }
    sec["Containments][1][Applets][65][Configuration][General"] = {
        "clickThrough": "true",
        "colorMode": "custom",
        "paperOpacity": "0",
        "colorPaper": "#FBFBF8",
        "colorFg": "#313244",
        "colorValue": "#1e66f5",
        "colorAccent": "#7287fd",
        "colorDim": "#6c6f85",
        "fontFamily": "JetBrainsMono Nerd Font Mono",
        "fontSize": "9",
        "barWidth": "16",
        "padLeft": "4",
        "padTop": "4",
        "widgetWidth": "368",
        "widgetHeight": "264",
        "blocksJson": compact_blocks,
    }

    # 3. Kurve / Plasma Audio Visualizer (vibrant pastel Sky -> Sapphire -> Lavender -> Pink bars on light bg)
    bar_colors = json.dumps({
        "enabled": True,
        "lightness": 0.5,
        "saturation": 0.5,
        "alpha": 0.92,
        "systemColor": "highlightColor",
        "systemColorSet": "Window",
        "custom": "#04a5e5",
        "list": ["#04a5e5", "#74c7ec", "#7287fd", "#ea76cb"],
        "reverseList": False,
        "followColor": 0,
        "saturationEnabled": False,
        "lightnessEnabled": False,
        "sourceType": 2,
        "smoothGradient": True,
        "colorsOrientation": 0,
        "image": {"source": "", "fillMode": 2},
        "hueStart": 0,
        "hueEnd": 360,
    })
    sec["Containments][1][Applets][70"] = {
        "immutability": "1",
        "plugin": "luisbocanegra.audio.visualizer",
    }
    sec["Containments][1][Applets][70][Configuration][General"] = {
        "inputMethod": "pulse",
        "inputSource": "auto",
        "cavaSleepTimer": "0",
        "pauseOnMaximizedWindow": "false",
        "pauseOnFullScreenWindow": "false",
        "visualizerStyle": "0",
        "roundedBars": "true",
        "barCount": "28",
        "barWidth": "6",
        "barGap": "6",
        "desktopWidgetBg": "0",
        "hideWhenIdle": "false",
        "barColors": bar_colors,
        "waveFillColors": bar_colors,
    }

    # 4. Chino Photo Cards (rounded Polaroid cards, click cycles photos!)
    sp_dir = Path.home() / "Pictures/Chino-Sprites"
    all_imgs = ";".join([
        f"file://{WP_DIR / 'chino-kafuu-mocha-16x10.png'}",
        f"file://{WP_DIR / 'chino-kafuu-dark-blue-hd.jpg'}",
        f"file://{WP_DIR / 'chino-kafuu-blue-1080p.png'}",
        f"file://{WP_DIR / 'chino-kafuu-2k.png'}",
        f"file://{sp_dir / 'chino_2026_chara.webp'}",
        f"file://{sp_dir / 'chino_2023_conductor.webp'}",
        f"file://{sp_dir / 'chino_2021_sins.png'}",
        f"file://{sp_dir / 'chino_2022_egg.png'}",
        f"file://{sp_dir / 'chino_2022_special.png'}",
        f"file://{sp_dir / 'chino_2020_regene.png'}",
        f"file://{sp_dir / 'chino_2018_daydream.png'}",
        f"file://{sp_dir / 'chino_2015_magical.png'}",
    ])

    def add_card(aid, primary_img, caption, accent, bg, rot):
        # Put primary image first in rotation list
        rest = [p for p in all_imgs.split(";") if p != f"file://{WP_DIR / primary_img}"]
        imgs = ";".join([f"file://{WP_DIR / primary_img}"] + rest)
        sec[f"Containments][1][Applets][{aid}"] = {
            "immutability": "1",
            "plugin": "local.chino.photocard",
        }
        sec[f"Containments][1][Applets][{aid}][Configuration][General"] = {
            "imagePaths": imgs,
            "caption": caption,
            "accentColor": accent,
            "cardBgColor": bg,
            "cardRotation": str(rot),
        }

    add_card("71", "chino-kafuu-mocha-16x10.png", "Chino · Rainy Day", "#74c7ec", "#eef7fc", -2.2)
    add_card("72", "chino-kafuu-dark-blue-hd.jpg", "Chimame-tai ★", "#b4befe", "#f2f1fc", 1.8)
    add_card("73", "chino-kafuu-blue-1080p.png", "Rabbit House ☕", "#f5c2e7", "#fdf2f9", -1.6)

    # 5. Add Dynamic Island to Top Bar (Containment 29, replacing plain mediacontroller applet 36 if present)
    top_general = sec.get("Containments][29][General", {})
    order_raw = top_general.get("AppletOrder", "")
    order = [x for x in order_raw.split(";") if x]
    # Remove previous dynamic island applet if any
    for k in [k for k in list(sec.keys()) if k.startswith("Containments][29][Applets][74")]:
        del sec[k]
    order = [x for x in order if x != "74"]

    sec["Containments][29][Applets][74"] = {
        "immutability": "1",
        "plugin": "com.arvin.dynamicisland",
    }
    # Place Dynamic Island right after the clock (or before panelspacer/systemtray)
    if "34" in order:
        idx = order.index("34") + 1
        order.insert(idx, "74")
    else:
        order.append("74")
    # Remove redundant static mediacontroller (36) from top bar since Dynamic Island handles Media!
    if "36" in order:
        order.remove("36")
        for k in [k for k in list(sec.keys()) if k == "Containments][29][Applets][36" or k.startswith("Containments][29][Applets][36][")]:
            del sec[k]
    sec["Containments][29][General"]["AppletOrder"] = ";".join(order)

    # Keep wallpaper razor-sharp on both screens
    for cid in ("1", "2"):
        wp = f"Containments][{cid}][Wallpaper][luisbocanegra.smart.video.wallpaper.reborn][General"
        if wp in sec:
            sec[wp]["BlurMode"] = "5"
            sec[wp]["MuteMode"] = "5"
            sec[wp]["Volume"] = "0"

    dump_ini(sec, APPLETSRC)

    print("Starting plasmashell...")
    subprocess.run(["systemctl", "--user", "start", "plasma-plasmashell"], check=True)
    time.sleep(4)
    print("Done! ClearClock + plaintop + Kurve + Dynamic Island + Chino Photo Cards applied.")


if __name__ == "__main__":
    main()
