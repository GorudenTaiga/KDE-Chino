#!/usr/bin/env python3
"""Enable Catppuccin Mocha Sapphire Panel Colorizer presets & add aesthetic desktop widgets."""
import json
import os
import subprocess
import sys
from pathlib import Path

PRESETS_SRC = Path("/usr/share/plasma/plasmoids/luisbocanegra.panel.colorizer/contents/ui/presets")
PRESETS_DST = Path.home() / ".config/panel-colorizer/presets"

# Catppuccin Mocha Sapphire palette
BASE = "#1e1e2e"
SURFACE0 = "#313244"
SAPPHIRE = "#74c7ec"
LAVENDER = "#b4befe"
TEXT = "#cdd6f4"


def set_color(color_obj, hex_code, alpha=1.0):
    color_obj["sourceType"] = 0  # 0 = custom hex
    color_obj["custom"] = hex_code
    color_obj["alpha"] = alpha
    color_obj["enabled"] = True


def build_topbar_settings():
    cfg = json.loads((PRESETS_SRC / "Rounded Widgets Floating" / "settings.json").read_text())
    gs = cfg["globalSettings"]

    # Outer panel pill: translucent Catppuccin Mocha + blur + thin Sapphire border
    p = gs["panel"]["normal"]
    p["enabled"] = True
    p["blurBehind"] = True
    set_color(p["backgroundColor"], BASE, 0.72)
    p["radius"]["enabled"] = True
    p["radius"]["corner"] = {"topLeft": 14, "topRight": 14, "bottomRight": 14, "bottomLeft": 14}
    p["border"]["enabled"] = True
    p["border"]["width"] = 1
    set_color(p["border"]["color"], SAPPHIRE, 0.45)

    # Inner widget pills: soft Surface0 rounded islands
    w = gs["widgets"]["normal"]
    w["enabled"] = True
    w["blurBehind"] = False
    set_color(w["backgroundColor"], SURFACE0, 0.58)
    w["radius"]["enabled"] = True
    w["radius"]["corner"] = {"topLeft": 10, "topRight": 10, "bottomRight": 10, "bottomLeft": 10}
    w["border"]["enabled"] = True
    w["border"]["width"] = 1
    set_color(w["border"]["color"], LAVENDER, 0.25)

    # Tray sub-widgets subtle highlight
    t = gs["trayWidgets"]["normal"]
    t["enabled"] = True
    set_color(t["backgroundColor"], BASE, 0.35)
    t["radius"]["enabled"] = True
    t["radius"]["corner"] = {"topLeft": 8, "topRight": 8, "bottomRight": 8, "bottomLeft": 8}

    gs["nativePanel"]["background"]["enabled"] = True
    gs["nativePanel"]["background"]["opacity"] = 0
    gs["nativePanel"]["background"]["shadow"] = False

    return cfg


def build_dock_settings():
    cfg = json.loads((PRESETS_SRC / "Dock" / "settings.json").read_text())
    gs = cfg["globalSettings"]

    p = gs["panel"]["normal"]
    p["enabled"] = True
    p["blurBehind"] = True
    set_color(p["backgroundColor"], BASE, 0.70)
    p["radius"]["enabled"] = True
    p["radius"]["corner"] = {"topLeft": 18, "topRight": 18, "bottomRight": 18, "bottomLeft": 18}
    p["border"]["enabled"] = True
    p["border"]["width"] = 1
    set_color(p["border"]["color"], LAVENDER, 0.45)

    w = gs["widgets"]["normal"]
    w["enabled"] = False

    gs["nativePanel"]["background"]["enabled"] = True
    gs["nativePanel"]["background"]["opacity"] = 0
    gs["nativePanel"]["background"]["shadow"] = False

    return cfg


def save_preset(name, cfg):
    out_dir = PRESETS_DST / name
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "settings.json").write_text(json.dumps(cfg, indent=2))
    print(f"Saved preset: {out_dir / 'settings.json'}")


def run_plasma_js(js_code):
    proc = subprocess.run(
        ["qdbus6", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", js_code],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        print("qdbus6 ERROR:", proc.stderr, file=sys.stderr)
        sys.exit(proc.returncode)
    if proc.stdout.strip():
        print("PlasmaJS:", proc.stdout.strip())


def main():
    top_cfg = build_topbar_settings()
    dock_cfg = build_dock_settings()

    save_preset("Catppuccin-Chino-TopBar", top_cfg)
    save_preset("Catppuccin-Chino-Dock", dock_cfg)

    top_js_str = json.dumps(json.dumps(top_cfg["globalSettings"]))
    dock_js_str = json.dumps(json.dumps(dock_cfg["globalSettings"]))

    js = f"""
var msgs = [];

// 1. Enable & style Panel Colorizer on Top Bar and Bottom Dock
var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {{
    var p = allPanels[i];
    var isTop = (p.location === 'top');
    var widgets = p.widgets();
    for (var j = 0; j < widgets.length; j++) {{
        var w = widgets[j];
        if (w.type === 'luisbocanegra.panel.colorizer') {{
            w.currentConfigGroup = ['General'];
            w.writeConfig('globalSettings', isTop ? {top_js_str} : {dock_js_str});
            w.writeConfig('isEnabled', true);
            msgs.push('enabled panel-colorizer on ' + p.location);
        }}
    }}
}}

// 2. Add aesthetic desktop widgets on Primary Screen (DP-2, screen 0, left side so Chino stays visible!)
var allDesktops = desktops();
var primary = null;
for (var i = 0; i < allDesktops.length; i++) {{
    if (allDesktops[i].screen === 0) {{
        primary = allDesktops[i];
        break;
    }}
}}
if (!primary && allDesktops.length > 0) {{
    primary = allDesktops[0];
}}

if (primary) {{
    var existingTypes = {{}};
    var dw = primary.widgets();
    for (var k = 0; k < dw.length; k++) {{
        existingTypes[dw[k].type] = true;
    }}

    if (!existingTypes['org.kde.plasma.digitalclock']) {{
        var clk = primary.addWidget('org.kde.plasma.digitalclock', 48, 72, 340, 140);
        clk.currentConfigGroup = ['Appearance'];
        clk.writeConfig('showDate', true);
        clk.writeConfig('dateFormat', 'longDate');
        clk.writeConfig('showSeconds', 2);
        clk.writeConfig('use24hFormat', 2);
        clk.writeConfig('fontFamily', 'Nunito');
        clk.writeConfig('boldText', true);
        msgs.push('added desktop clock');
    }}

    if (!existingTypes['org.kde.plasma.systemmonitor.cpu']) {{
        var cpu = primary.addWidget('org.kde.plasma.systemmonitor.cpu', 48, 228, 162, 162);
        cpu.currentConfigGroup = ['Appearance'];
        cpu.writeConfig('title', 'CPU');
        cpu.writeConfig('showTitle', true);
        msgs.push('added desktop cpu monitor');
    }}

    if (!existingTypes['org.kde.plasma.systemmonitor.memory']) {{
        var mem = primary.addWidget('org.kde.plasma.systemmonitor.memory', 226, 228, 162, 162);
        mem.currentConfigGroup = ['Appearance'];
        mem.writeConfig('title', 'RAM');
        mem.writeConfig('showTitle', true);
        msgs.push('added desktop memory monitor');
    }}

    if (!existingTypes['org.kde.plasma.systemmonitor.net']) {{
        var net = primary.addWidget('org.kde.plasma.systemmonitor.net', 48, 408, 340, 145);
        net.currentConfigGroup = ['Appearance'];
        net.writeConfig('title', 'Network');
        net.writeConfig('showTitle', true);
        msgs.push('added desktop net monitor');
    }}

    if (!existingTypes['org.kde.plasma.mediacontroller']) {{
        var mc = primary.addWidget('org.kde.plasma.mediacontroller', 48, 570, 340, 128);
        msgs.push('added desktop media controller');
    }}
}}

print(msgs.join(' | '));
"""
    run_plasma_js(js)
    print("Done! Panel Colorizer enabled & aesthetic desktop widgets applied.")


if __name__ == "__main__":
    main()
