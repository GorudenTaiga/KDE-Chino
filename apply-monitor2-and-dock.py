#!/usr/bin/env python3
"""Setup & polish Monitor 2 (eDP-1, 1920x1200) with Catppuccin Mocha Sapphire
frosted-glass left dashboard column (ClearClock + Glass Calendar + Glass Note
+ 2 dark Polaroid Chino cards), clean floating navbar (visible launcher icon,
no dead pager), and floating dock (Dolphin pinned). Primary monitor DP-2 is untouched."""
import json
import shutil
import subprocess
import time
from pathlib import Path

APPLETSRC = Path.home() / ".config/plasma-org.kde.plasma.desktop-appletsrc"
PLASMASHELLRC = Path.home() / ".config/plasmashellrc"
BACKUP = Path.home() / ".config/backups-pre-rice/appletsrc.pre-m2-polish"
TOP_PRESET = Path.home() / ".config/panel-colorizer/presets/Catppuccin-Chino-TopBar/settings.json"
DOCK_PRESET = Path.home() / ".config/panel-colorizer/presets/Catppuccin-Chino-Dock/settings.json"
WP_DIR = Path.home() / "Pictures/Wallpapers"


def load_ini(path: Path) -> dict[str, dict[str, str]]:
    secs, cur = {}, None
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s:
            continue
        if s.startswith("[") and s.endswith("]"):
            cur = s[1:-1]
            secs.setdefault(cur, {})
        elif cur is not None and "=" in raw:
            k, v = raw.split("=", 1)
            secs[cur][k] = v
    return secs


def dump_ini(secs: dict[str, dict[str, str]], path: Path) -> None:
    out = []
    for k, kv in secs.items():
        out.append(f"[{k}]")
        for kk, vv in kv.items():
            out.append(f"{kk}={vv}")
        out.append("")
    path.write_text("\n".join(out), encoding="utf-8")


def main():
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(APPLETSRC, BACKUP)

    top_gs = json.dumps(json.loads(TOP_PRESET.read_text())["globalSettings"])
    dock_gs = json.dumps(json.loads(DOCK_PRESET.read_text())["globalSettings"])

    launchers = ",".join([
        "applications:kitty.desktop",
        "applications:code-oss.desktop",
        "applications:org.kde.dolphin.desktop",
        "applications:chromium.desktop",
        "applications:vesktop.desktop",
        "applications:ai.opencode.desktop.desktop",
        "applications:bruno.desktop",
    ])

    print("Stopping plasmashell...")
    subprocess.run(["systemctl", "--user", "stop", "plasma-plasmashell"], check=False)
    time.sleep(1.5)

    sec = load_ini(APPLETSRC)

    # 1. Monitor 2 (Containment 2, eDP-1, 1920x1200)
    #    Strict left rail: x=44, width=344 (ends x=388), uniform 16px gaps.
    #    Keeps Chino + umbrella + bubbles (x~520+) and artist signature (y~1050+) completely clear.
    if "Containments][2" in sec:
        sec["Containments][2"]["wallpaperplugin"] = "org.kde.image"
        sec["Containments][2][Wallpaper][org.kde.image][General"] = {
            "Image": f"file://{WP_DIR / 'chino-kafuu-mocha-16x10.png'}",
            "FillMode": "2",
        }

        for k in [k for k in list(sec.keys()) if k.startswith("Containments][2][Applets][")]:
            del sec[k]

        geom2 = ";".join([
            "Applet-80:48,64,336,144,0",
            "Applet-81:48,224,336,288,0",
            "Applet-82:48,528,336,224,0",
            "Applet-83:48,768,160,192,0",
            "Applet-84:224,768,160,192,0",
        ]) + ";"
        sec["Containments][2"]["ItemGeometries-1920x1200"] = geom2
        sec["Containments][2"]["ItemGeometriesHorizontal"] = geom2

        # Applet 80: ClearClock (dark-wallpaper Sapphire palette)
        sec["Containments][2][Applets][80"] = {
            "immutability": "1",
            "plugin": "org.kde.plasma.clearclock",
        }
        sec["Containments][2][Applets][80][Configuration][Appearance"] = {
            "clockBoldText": "true",
            "clockFontColor": "#cdd6f4",
            "clockFontFamily": "ccdefault",
            "clockFontSize": "84",
            "clockSeparator": ":",
            "clockShadowColor": "#a611111b",
            "clockShadowEnabled": "true",
            "clockShadowRadius": "14",
            "clockShowSeconds": "false",
            "clockUse24hFormat": "true",
            "dateBoldText": "true",
            "dateCustomDateFormat": "d MMMM yyyy",
            "dateFontColor": "#bac2de",
            "dateFontFamily": "ccdefault",
            "dateFontSize": "13",
            "dateLetterSpacing": "2",
            "dateShadowColor": "#b311111b",
            "dateShadowEnabled": "true",
            "dateShadowRadius": "6",
            "dayFontColor": "#89dceb",
            "dayFontFamily": "ccdefault",
            "dayFontSize": "42",
            "dayShadowColor": "#b311111b",
            "dayShadowEnabled": "true",
            "dayShadowRadius": "8",
            "showDateDisplay": "true",
            "showDayDisplay": "true",
        }

        # Applet 81: Custom frosted Catppuccin Mocha Sapphire Glass Calendar
        sec["Containments][2][Applets][81"] = {
            "immutability": "1",
            "plugin": "local.chino.glasscalendar",
        }
        sec["Containments][2][Applets][81][Configuration][General"] = {
            "accentColor": "#74c7ec",
            "bgColor": "#de1e1e2e",
            "borderColor": "#6674c7ec",
            "dimColor": "#585b70",
            "textColor": "#cdd6f4",
            "weekendColor": "#f38ba8",
        }

        # Applet 82: Custom frosted Catppuccin Mocha Glass Note (replaces blank blue sticky note)
        sec["Containments][2][Applets][82"] = {
            "immutability": "1",
            "plugin": "local.chino.glassnote",
        }
        sec["Containments][2][Applets][82][Configuration][General"] = {
            "accentColor": "#b4befe",
            "bgColor": "#de1e1e2e",
            "borderColor": "#66b4befe",
            "noteText": "• Cek agenda & tugas hari ini\\n• Jangan lupa istirahat & ngopi ☕\\n• Meta + P → Spotlight Search\\n• Meta + A → Chino AI Assistant",
            "textColor": "#cdd6f4",
            "title": "☕ Rabbit House Notes",
        }

        # Applet 83 & 84: Dark Mocha Polaroid Chino Cards (click to cycle images!)
        sp_dir = Path.home() / "Pictures/Chino-Sprites"
        extra_sprites = [
            f"file://{sp_dir / 'chino_2026_chara.webp'}",
            f"file://{sp_dir / 'chino_2023_conductor.webp'}",
            f"file://{sp_dir / 'chino_2021_sins.png'}",
            f"file://{sp_dir / 'chino_2022_egg.png'}",
            f"file://{sp_dir / 'chino_2022_special.png'}",
            f"file://{sp_dir / 'chino_2020_regene.png'}",
            f"file://{sp_dir / 'chino_2018_daydream.png'}",
            f"file://{sp_dir / 'chino_2015_magical.png'}",
        ]
        sec["Containments][2][Applets][83"] = {
            "immutability": "1",
            "plugin": "local.chino.photocard",
        }
        sec["Containments][2][Applets][83][Configuration][General"] = {
            "accentColor": "#74c7ec",
            "borderWidth": "1.5",
            "caption": "Chimame-tai ★",
            "captionColor": "#cdd6f4",
            "cardBgColor": "#e61e1e2e",
            "cardRotation": "-1.5",
            "imagePaths": ";".join([
                f"file://{WP_DIR / 'chino-kafuu-dark-blue-hd.jpg'}",
                f"file://{WP_DIR / 'chino-kafuu-2k.png'}",
                f"file://{WP_DIR / 'chino-kafuu-blue-1080p.png'}",
                f"file://{WP_DIR / 'chino-kafuu-mocha-16x10.png'}",
            ] + extra_sprites),
        }

        sec["Containments][2][Applets][84"] = {
            "immutability": "1",
            "plugin": "local.chino.photocard",
        }
        sec["Containments][2][Applets][84][Configuration][General"] = {
            "accentColor": "#f5c2e7",
            "borderWidth": "1.5",
            "caption": "Rabbit House ☕",
            "captionColor": "#cdd6f4",
            "cardBgColor": "#e61e1e2e",
            "cardRotation": "1.5",
            "imagePaths": ";".join([
                f"file://{WP_DIR / 'chino-kafuu-2k.png'}",
                f"file://{WP_DIR / 'chino-kafuu-blue-1080p.png'}",
                f"file://{WP_DIR / 'chino-kafuu-dark-blue-hd.jpg'}",
                f"file://{WP_DIR / 'chino-kafuu-mocha-16x10.png'}",
            ] + extra_sprites),
        }

    # 2. Rebuild Monitor 2 Top Floating Bar (Containment 90, lastScreen=1, location=3)
    #    - Visible monochrome launcher icon (start-here-symbolic exists in Tela-circle-blue-dark!)
    #    - Drop invisible empty pager (only 1 virtual desktop)
    #    - Balanced margins & centered Clock + Dynamic Island + right Chino AI
    for k in [k for k in list(sec.keys()) if k == "Containments][90" or k.startswith("Containments][90][")]:
        del sec[k]

    sec["Containments][90"] = {
        "activityId": "",
        "formfactor": "2",
        "immutability": "1",
        "lastScreen": "1",
        "location": "3",
        "plugin": "org.kde.panel",
        "wallpaperplugin": "org.kde.image",
    }
    sec["Containments][90][Applets][901"] = {"immutability": "1", "plugin": "org.kde.plasma.kickoff"}
    sec["Containments][90][Applets][901][Configuration][General"] = {
        "favoritesPortedToKAstats": "true",
        "icon": "start-here-symbolic",
    }
    sec["Containments][90][Applets][902"] = {"immutability": "1", "plugin": "org.kde.plasma.marginsseparator"}
    sec["Containments][90][Applets][903"] = {"immutability": "1", "plugin": "org.kde.plasma.panelspacer"}
    sec["Containments][90][Applets][904"] = {"immutability": "1", "plugin": "org.kde.plasma.digitalclock"}
    sec["Containments][90][Applets][904][Configuration][Appearance"] = {
        "boldText": "true",
        "customDateFormat": "ddd, d MMM",
        "dateDisplayFormat": "BesideTime",
        "dateFormat": "custom",
        "fontFamily": "Nunito",
        "showDate": "true",
        "use24hFormat": "2",
    }
    sec["Containments][90][Applets][905"] = {"immutability": "1", "plugin": "org.kde.plasma.panelspacer"}
    sec["Containments][90][Applets][905][Configuration][General"] = {"expanding": "false", "length": "12"}
    sec["Containments][90][Applets][906"] = {"immutability": "1", "plugin": "com.arvin.dynamicisland"}
    sec["Containments][90][Applets][906][Configuration][General"] = {
        "theme": "midnight",
        "showSystem": "true",
        "showMedia": "true",
        "showLlm": "true",
        "showInstall": "true",
    }
    sec["Containments][90][Applets][907"] = {"immutability": "1", "plugin": "org.kde.plasma.panelspacer"}
    sec["Containments][90][Applets][908"] = {"immutability": "1", "plugin": "local.chino.ai"}
    sec["Containments][90][Applets][909"] = {"immutability": "1", "plugin": "luisbocanegra.panel.colorizer"}
    sec["Containments][90][Applets][909][Configuration][General"] = {
        "globalSettings": top_gs,
        "isEnabled": "true",
        "hideWidget": "true",
    }
    sec["Containments][90][General"] = {"AppletOrder": "901;902;903;904;905;906;907;908;909"}

    # 3. Keep Monitor 2 Bottom Dock (Containment 91) clean & idempotent
    for k in [k for k in list(sec.keys()) if k == "Containments][91" or k.startswith("Containments][91][")]:
        del sec[k]

    sec["Containments][91"] = {
        "activityId": "",
        "formfactor": "2",
        "immutability": "1",
        "lastScreen": "1",
        "location": "4",
        "plugin": "org.kde.panel",
        "wallpaperplugin": "org.kde.image",
    }
    sec["Containments][91][Applets][911"] = {"immutability": "1", "plugin": "org.kde.plasma.icontasks"}
    sec["Containments][91][Applets][911][Configuration][General"] = {"launchers": launchers}
    sec["Containments][91][Applets][912"] = {"immutability": "1", "plugin": "luisbocanegra.panel.colorizer"}
    sec["Containments][91][Applets][912][Configuration][General"] = {
        "globalSettings": dock_gs,
        "isEnabled": "true",
        "hideWidget": "true",
    }
    sec["Containments][91][General"] = {"AppletOrder": "911;912"}

    dump_ini(sec, APPLETSRC)

    ps = load_ini(PLASMASHELLRC)
    ps["PlasmaViews][Panel 90"] = {"floating": "1", "shell": "org.kde.plasma.desktop"}
    ps["PlasmaViews][Panel 90][Defaults"] = {"thickness": "34"}
    ps["PlasmaViews][Panel 91"] = {"floating": "1", "panelLengthMode": "1", "panelVisibility": "2", "shell": "org.kde.plasma.desktop"}
    ps["PlasmaViews][Panel 91][Defaults"] = {"thickness": "56"}
    dump_ini(ps, PLASMASHELLRC)

    print("Starting plasmashell...")
    subprocess.run(["systemctl", "--user", "start", "plasma-plasmashell"], check=True)
    time.sleep(4)
    print("Done! Monitor 2 polished cleanly.")


if __name__ == "__main__":
    main()
