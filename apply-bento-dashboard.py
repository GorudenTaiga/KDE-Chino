#!/usr/bin/env python3
"""Apply symmetrical Catppuccin Mocha Sapphire Bento Dashboard + Utterly-Round + ClearClock."""
import configparser
import shutil
import subprocess
import time
from pathlib import Path

APPLETSRC = Path.home() / ".config/plasma-org.kde.plasma.desktop-appletsrc"
BACKUP = Path.home() / ".config/backups-pre-rice/appletsrc.pre-bento"


def load_ini(path: Path) -> dict[str, dict[str, str]]:
    """Order-preserving raw INI parser (avoids configparser lowercasing/interpolation bugs)."""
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

    # 1. Clean exact 2-column Bento grid (x=48, width=400, 16px gutters, 16px grid-aligned!)
    geom = (
        "Applet-59:48,64,400,176,0;"
        "Applet-60:48,256,192,192,0;"
        "Applet-61:256,256,192,192,0;"
        "Applet-62:48,464,400,144,0;"
        "Applet-64:48,624,400,128,0;"
    )
    sec["Containments][1"]["ItemGeometries-1920x1080"] = geom
    sec["Containments][1"]["ItemGeometriesHorizontal"] = geom

    # Remove old Applet-59 / 60 / 61 / 62 / 64 sub-sections so config is spotless
    drop_prefixes = (
        "Containments][1][Applets][59",
        "Containments][1][Applets][60",
        "Containments][1][Applets][61",
        "Containments][1][Applets][62",
        "Containments][1][Applets][64",
    )
    for k in [k for k in list(sec.keys()) if any(k == p or k.startswith(p + "][") for p in drop_prefixes)]:
        del sec[k]

    # Row 1: ClearClock (editorial anime clock: Outfit-Bold navy + Smooch cursive Sapphire day + Outfit date)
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
        "clockFontSize": "116",
        "clockShadowEnabled": "true",
        "clockShadowColor": "#4574c7ec",
        "clockShadowRadius": "14",
        "showDayDisplay": "true",
        "dayFontColor": "#74c7ec",
        "dayFontFamily": "ccdefault",
        "dayFontSize": "58",
        "dayShadowEnabled": "true",
        "dayShadowColor": "#c0ffffff",
        "dayShadowRadius": "6",
        "showDateDisplay": "true",
        "dateCustomDateFormat": "d MMMM yyyy",
        "dateFontColor": "#45475a",
        "dateFontFamily": "ccdefault",
        "dateBoldText": "true",
        "dateFontSize": "16",
        "dateLetterSpacing": "3",
        "dateShadowEnabled": "false",
    }

    # Row 2 Left: CPU ring gauge (Sapphire #74c7ec, clean ring, no legend clutter)
    sec["Containments][1][Applets][60"] = {
        "immutability": "1",
        "plugin": "org.kde.plasma.systemmonitor.cpu",
    }
    sec["Containments][1][Applets][60][Configuration"] = {
        "CurrentPreset": "org.kde.plasma.systemmonitor",
    }
    sec["Containments][1][Applets][60][Configuration][Appearance"] = {
        "chartFace": "org.kde.ksysguard.piechart",
        "showTitle": "true",
        "title": "CPU",
    }
    sec["Containments][1][Applets][60][Configuration][SensorColors"] = {
        "cpu/all/usage": "116,199,236",
    }
    sec["Containments][1][Applets][60][Configuration][Sensors"] = {
        "highPrioritySensorIds": '["cpu/all/usage"]',
        "lowPrioritySensorIds": '["cpu/all/coreCount"]',
        "totalSensors": '["cpu/all/usage"]',
    }
    sec["Containments][1][Applets][60][Configuration][org.kde.ksysguard.piechart][General"] = {
        "rangeAuto": "false",
        "rangeFrom": "0",
        "rangeTo": "100",
        "smoothEnds": "true",
        "showLegend": "false",
    }

    # Row 2 Right: RAM ring gauge (Lavender #b4befe, matching twin ring!)
    sec["Containments][1][Applets][61"] = {
        "immutability": "1",
        "plugin": "org.kde.plasma.systemmonitor.memory",
    }
    sec["Containments][1][Applets][61][Configuration"] = {
        "CurrentPreset": "org.kde.plasma.systemmonitor",
    }
    sec["Containments][1][Applets][61][Configuration][Appearance"] = {
        "chartFace": "org.kde.ksysguard.piechart",
        "showTitle": "true",
        "title": "RAM",
    }
    sec["Containments][1][Applets][61][Configuration][SensorColors"] = {
        "memory/physical/used": "180,190,254",
    }
    sec["Containments][1][Applets][61][Configuration][Sensors"] = {
        "highPrioritySensorIds": '["memory/physical/used"]',
        "lowPrioritySensorIds": '["memory/physical/total"]',
        "totalSensors": '["memory/physical/usedPercent"]',
    }
    sec["Containments][1][Applets][61][Configuration][org.kde.ksysguard.piechart][General"] = {
        "rangeAuto": "false",
        "rangeFrom": "0",
        "rangeTo": "100",
        "smoothEnds": "true",
        "showLegend": "false",
    }

    # Row 3: Network (Sky #89dceb Download + Sakura Pink #f5c2e7 Upload, smooth filled waves!)
    sec["Containments][1][Applets][62"] = {
        "immutability": "1",
        "plugin": "org.kde.plasma.systemmonitor.net",
    }
    sec["Containments][1][Applets][62][Configuration"] = {
        "CurrentPreset": "org.kde.plasma.systemmonitor",
    }
    sec["Containments][1][Applets][62][Configuration][Appearance"] = {
        "chartFace": "org.kde.ksysguard.linechart",
        "showTitle": "true",
        "title": "Network",
    }
    sec["Containments][1][Applets][62][Configuration][SensorColors"] = {
        "network/all/download": "137,220,235",
        "network/all/upload": "245,194,231",
    }
    sec["Containments][1][Applets][62][Configuration][Sensors"] = {
        "highPrioritySensorIds": '["network/all/download","network/all/upload"]',
    }
    sec["Containments][1][Applets][62][Configuration][org.kde.ksysguard.linechart][General"] = {
        "lineChartSmooth": "true",
        "lineChartFillOpacity": "45",
        "showGridLines": "false",
        "showLegend": "true",
        "showYAxisLabels": "true",
    }

    # Row 4: Storage (Mauve #cba6f7, single clean bar, no duplicate!)
    sec["Containments][1][Applets][64"] = {
        "immutability": "1",
        "plugin": "org.kde.plasma.systemmonitor.diskusage",
    }
    sec["Containments][1][Applets][64][Configuration"] = {
        "CurrentPreset": "org.kde.plasma.systemmonitor",
    }
    sec["Containments][1][Applets][64][Configuration][Appearance"] = {
        "chartFace": "org.kde.ksysguard.horizontalbars",
        "showTitle": "true",
        "title": "Storage",
    }
    sec["Containments][1][Applets][64][Configuration][SensorColors"] = {
        "disk/all/usedPercent": "203,166,247",
    }
    sec["Containments][1][Applets][64][Configuration][Sensors"] = {
        "highPrioritySensorIds": '["disk/all/usedPercent"]',
        "lowPrioritySensorIds": '["disk/all/free","disk/all/total"]',
        "totalSensors": '["disk/all/usedPercent"]',
    }

    # Keep wallpaper razor-sharp (BlurMode=5, MuteMode=5, Volume=0) on both screens
    for cid in ("1", "2"):
        wp = f"Containments][{cid}][Wallpaper][luisbocanegra.smart.video.wallpaper.reborn][General"
        if wp in sec:
            sec[wp]["BlurMode"] = "5"
            sec[wp]["MuteMode"] = "5"
            sec[wp]["Volume"] = "0"

    # Top Bar Digital Clock (crisp single line: "Mon, 21 Dec  22:12")
    top_clk = "Containments][29][Applets][34][Configuration][Appearance"
    sec[top_clk] = {
        "boldText": "true",
        "customDateFormat": "ddd, d MMM",
        "dateDisplayFormat": "BesideTime",
        "dateFormat": "custom",
        "fontFamily": "Nunito",
        "showDate": "true",
        "use24hFormat": "2",
    }

    dump_ini(sec, APPLETSRC)

    # Set Utterly-Round frosted-glass rounded Plasma Style
    subprocess.run(
        ["kwriteconfig6", "--file", "plasmarc", "--group", "Theme", "--key", "name", "Utterly-Round"],
        check=True,
    )

    print("Starting plasmashell...")
    subprocess.run(["systemctl", "--user", "start", "plasma-plasmashell"], check=True)
    time.sleep(3.5)
    print("Done! Bento dashboard + ClearClock + Utterly-Round applied.")


if __name__ == "__main__":
    main()
