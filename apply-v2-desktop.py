#!/usr/bin/env python3
"""Apply Workstation v2 Upgrades & Tidy Layout:
- Deploy upgraded scripts from ~/Projects/arch-setup/bin/ to ~/.local/bin/
- Install Zellij & systemd user timer configs into ~/.config/ and enable timers
- Keep normal KDE stacking/floating window management by default (opt-in --desktops 4, --tiler, --with-rules)
- Set KSplash to Chino-Rabbit-House
- Tidy top panel widget order cleanly (DevDock, Pomodoro before SystemTray, PanelColorizer last)
- Switch Dynamic Island to 'chino' theme + local Ollama Ambient endpoint
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import time
import uuid
from pathlib import Path

HOME = Path.home()
SETUP_DIR = Path(__file__).resolve().parent
BIN_SRC = SETUP_DIR / "bin"
BIN_DST = HOME / ".local/bin"
CFG_SRC = SETUP_DIR / "configs"
CFG_DST = HOME / ".config"
BACKUP_DIR = CFG_DST / "backups-pre-rice" / f"v2-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}"


def load_ini(path: Path) -> dict[str, dict[str, str]]:
    secs: dict[str, dict[str, str]] = {}
    if not path.is_file():
        return secs
    cur = None
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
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
    path.parent.mkdir(parents=True, exist_ok=True)
    out = []
    for sec, kv in secs.items():
        out.append(f"[{sec}]")
        for k, v in kv.items():
            out.append(f"{k}={v}")
        out.append("")
    path.write_text("\n".join(out), encoding="utf-8")


def backup_file(path: Path) -> None:
    if path.is_file():
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, BACKUP_DIR / path.name)


def deploy_bins() -> None:
    BIN_DST.mkdir(parents=True, exist_ok=True)
    for src in sorted(BIN_SRC.iterdir()):
        if src.is_file():
            dst = BIN_DST / src.name
            shutil.copy2(src, dst)
            dst.chmod(0o755)
            print(f"[bin] {src.name} -> {dst}")


def deploy_configs() -> None:
    pairs = [
        (CFG_SRC / "zellij/config.kdl", CFG_DST / "zellij/config.kdl"),
        (CFG_SRC / "zellij/layouts/dev.kdl", CFG_DST / "zellij/layouts/dev.kdl"),
        (CFG_SRC / "yazi/yazi.toml", CFG_DST / "yazi/yazi.toml"),
        (CFG_SRC / "yazi/theme-mocha.toml", CFG_DST / "yazi/theme.toml"),
        (CFG_SRC / "systemd/user/chino-theme-auto.service", CFG_DST / "systemd/user/chino-theme-auto.service"),
        (CFG_SRC / "systemd/user/chino-theme-auto.timer", CFG_DST / "systemd/user/chino-theme-auto.timer"),
        (CFG_SRC / "systemd/user/chino-discord-rpc.service", CFG_DST / "systemd/user/chino-discord-rpc.service"),
        (CFG_SRC / "icons/vesktop.png", HOME / ".local/share/icons/hicolor/512x512/apps/vesktop.png"),
        (CFG_SRC / "icons/vesktop.png", HOME / ".local/share/icons/hicolor/512x512/apps/dev.vencord.Vesktop.png"),
        (CFG_SRC / "icons/vesktop.svg", HOME / ".local/share/icons/hicolor/scalable/apps/vesktop.svg"),
        (CFG_SRC / "icons/vesktop.svg", HOME / ".local/share/icons/Tela-circle-blue/scalable/apps/vesktop.svg"),
        (CFG_SRC / "icons/vesktop.svg", HOME / ".local/share/icons/Tela-circle-blue-dark/scalable/apps/vesktop.svg"),
        (CFG_SRC / "icons/vesktop-tray.png", CFG_DST / "vesktop/userAssets/tray"),
        (CFG_SRC / "icons/vesktop-tray-unread.png", CFG_DST / "vesktop/userAssets/trayUnread"),
        (CFG_SRC / "chromium/chromium-flags.conf", CFG_DST / "chromium-flags.conf"),
        (CFG_SRC / "code-oss/code-flags.conf", CFG_DST / "code-flags.conf"),
        (CFG_SRC / "delta/catppuccin.gitconfig", CFG_DST / "delta/catppuccin.gitconfig"),
        (CFG_SRC / "atuin/config.toml", CFG_DST / "atuin/config.toml"),
        (CFG_SRC / "backup/excludes.txt", CFG_DST / "chino/backup-excludes.txt"),
        (CFG_SRC / "direnv/direnvrc", CFG_DST / "direnv/direnvrc"),
        (CFG_SRC / "satty/config.toml", CFG_DST / "satty/config.toml"),
        (CFG_SRC / "nvim/init.lua", CFG_DST / "nvim/init.lua"),
        (CFG_SRC / "fastfetch/chino-text-mosaic.png", CFG_DST / "fastfetch/chino-text-mosaic.png"),
        (CFG_SRC / "fastfetch/chino-text-mosaic.png", CFG_DST / "fastfetch/chino-logo.png"),
        (CFG_SRC / "fastfetch/chino-text-pure.png", CFG_DST / "fastfetch/chino-text-pure.png"),
        (CFG_SRC / "fastfetch/chino-cutout.png", CFG_DST / "fastfetch/chino-cutout.png"),
        (CFG_SRC / "fastfetch/chino-ansi.txt", CFG_DST / "fastfetch/chino-ansi.txt"),
        (CFG_SRC / "zsh/completions/_path_commands", CFG_DST / "zsh/completions/_path_commands"),
        (CFG_SRC / "zsh/completions/_command_names", CFG_DST / "zsh/completions/_command_names"),
    ]
    rpc_cfg_dst = CFG_DST / "chino-rpc-config.json"
    rpc_cfg_src = CFG_SRC / "rpc/chino-rpc-config.json"
    if not rpc_cfg_dst.is_file() and rpc_cfg_src.is_file():
        rpc_cfg_dst.parent.mkdir(parents=True, exist_ok=True)
        rpc_cfg_dst.write_text(rpc_cfg_src.read_text(encoding="utf-8"), encoding="utf-8")

    vesktop_app_cfg = CFG_DST / "vesktop/settings.json"
    if vesktop_app_cfg.parent.is_dir():
        try:
            vdata = json.loads(vesktop_app_cfg.read_text(encoding="utf-8")) if vesktop_app_cfg.is_file() else {}
        except Exception:
            vdata = {}
        if isinstance(vdata, dict) and vdata.get("arRPC") is not True:
            vdata["arRPC"] = True
            vesktop_app_cfg.write_text(json.dumps(vdata, indent=4) + "\n", encoding="utf-8")
    for src, dst in pairs:
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            print(f"[cfg] {dst}")

    nvim_theme_src = CFG_SRC / "nvim/lua/chino_theme.lua"
    nvim_theme_dst = CFG_DST / "nvim/lua/chino_theme.lua"
    if nvim_theme_src.is_file() and not nvim_theme_dst.is_file():
        nvim_theme_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(nvim_theme_src, nvim_theme_dst)
        print(f"[cfg] {nvim_theme_dst}")

    chromium_builder = CFG_SRC / "chromium/build-chromium-theme.py"
    if chromium_builder.is_file():
        subprocess.run(["python3", str(chromium_builder)], check=False)

    clues_builder = BIN_DST / "build-zsh-cmd-clues.py"
    if clues_builder.is_file():
        subprocess.run(["python3", str(clues_builder)], check=False)


def configure_kvantum_and_gtk() -> None:
    """Enable frosted-glass translucency in Kvantum and polish GTK cursor/font/theme."""
    for theme_name in ("catppuccin-mocha-sapphire", "catppuccin-latte-sapphire"):
        kv = CFG_DST / "Kvantum" / theme_name / f"{theme_name}.kvconfig"
        if not kv.is_file():
            continue
        backup_file(kv)
        sec = load_ini(kv)
        gen = sec.setdefault("%General", {})
        gen["translucent_windows"] = "true"
        gen["blurring"] = "true"
        gen["popup_blurring"] = "true"
        gen["reduce_window_opacity"] = "16"
        gen["reduce_menu_opacity"] = "14"
        dump_ini(sec, kv)
        print(f"[kvantum] Enabled frosted-glass translucency in {theme_name}")

    # Polish Panel Colorizer frosted glass + Sakura/Sapphire pastel accents
    for name, p_alpha, w_border in (
        ("Catppuccin-Chino-TopBar", 0.68, "#f5c2e7"),
        ("Catppuccin-Chino-Dock", 0.68, "#b4befe"),
    ):
        preset = CFG_DST / "panel-colorizer/presets" / name / "settings.json"
        if preset.is_file():
            data = json.loads(preset.read_text(encoding="utf-8"))
            gs = data["globalSettings"]
            gs["panel"]["normal"]["blurBehind"] = True
            gs["panel"]["normal"]["backgroundColor"]["alpha"] = p_alpha
            if name.endswith("TopBar"):
                gs["widgets"]["normal"]["blurBehind"] = True
                gs["widgets"]["normal"]["backgroundColor"]["alpha"] = 0.56
                gs["widgets"]["normal"]["border"]["color"]["custom"] = w_border
                gs["widgets"]["normal"]["border"]["color"]["alpha"] = 0.34
            preset.write_text(json.dumps(data, indent=2), encoding="utf-8")
            print(f"[panel-colorizer] Updated frosted preset {name}")

    # Align GTK cursor, font weight, and Catppuccin Sapphire GTK theme if installed
    has_cat_gtk = (
        (HOME / ".local/share/themes/catppuccin-mocha-sapphire-standard+default").is_dir()
        or Path("/usr/share/themes/catppuccin-mocha-sapphire-standard+default").is_dir()
    )
    for sub in ("gtk-3.0", "gtk-4.0"):
        ini = CFG_DST / sub / "settings.ini"
        if ini.is_file():
            backup_file(ini)
            sec = load_ini(ini)
            st = sec.setdefault("Settings", {})
            st["gtk-cursor-theme-name"] = "catppuccin-mocha-sapphire-cursors"
            st["gtk-font-name"] = "Nunito 10"
            if sub == "gtk-3.0" and has_cat_gtk:
                st["gtk-theme-name"] = "catppuccin-mocha-sapphire-standard+default"
            dump_ini(sec, ini)
            print(f"[gtk] Polished {sub}/settings.ini")


def configure_kwin_and_desktops(pin_m2: bool, tiler: str, desktops: int) -> dict[int, str]:
    kwinrc = CFG_DST / "kwinrc"
    backup_file(kwinrc)
    sec = load_ini(kwinrc)

    desk = sec.setdefault("Desktops", {})
    desk["Number"] = str(desktops)
    desk["Rows"] = "1"
    uuids: dict[int, str] = {}
    if desktops == 1:
        for idx in (2, 3, 4):
            desk.pop(f"Id_{idx}", None)
            desk.pop(f"Name_{idx}", None)
        desk.pop("Name_1", None)
        if "Id_1" not in desk or not desk["Id_1"].strip():
            desk["Id_1"] = "6f10fd8c-ca6a-4a60-8ba2-66c61dbe722b"
        uuids[1] = desk["Id_1"]
    else:
        desktop_names = {1: "Dev", 2: "Web", 3: "DB & AI", 4: "Chat"}
        for idx in range(1, desktops + 1):
            uid_key = f"Id_{idx}"
            if uid_key not in desk or not desk[uid_key].strip():
                desk[uid_key] = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"chino.desktop.{idx}"))
            if idx in desktop_names:
                desk[f"Name_{idx}"] = desktop_names[idx]
            uuids[idx] = desk[uid_key]

    plugins = sec.setdefault("Plugins", {})
    if desktops > 1:
        plugins["desktopchangeosdEnabled"] = "true"
    else:
        plugins.pop("desktopchangeosdEnabled", None)
    if pin_m2:
        plugins["virtualdesktopsonlyonprimaryEnabled"] = "true"
    else:
        plugins.pop("virtualdesktopsonlyonprimaryEnabled", None)

    has_karousel = Path("/usr/share/kwin/scripts/karousel").is_dir()
    if tiler == "karousel" and has_karousel:
        plugins["karouselEnabled"] = "true"
        plugins["krohnkiteEnabled"] = "false"
    elif tiler == "krohnkite":
        plugins["karouselEnabled"] = "false"
        plugins["krohnkiteEnabled"] = "true"
    else:
        plugins["karouselEnabled"] = "false"
        plugins["krohnkiteEnabled"] = "false"

    # Configure Karousel (8px gaps matching Krohnkite + floating excludes)
    kar = sec.setdefault("Script-karousel", {})
    kar["gapsOuterTop"] = "8"
    kar["gapsOuterBottom"] = "8"
    kar["gapsOuterLeft"] = "8"
    kar["gapsOuterRight"] = "8"
    kar["gapsInnerHorizontal"] = "8"
    kar["gapsInnerVertical"] = "8"
    kar["presetWidths"] = "50%, 65%, 100%"
    kar["untileOnDrag"] = "true"
    kar["windowRules"] = json.dumps([
        {"class": "(org\\.kde\\.)?plasmashell", "tile": False},
        {"class": "(org\\.kde\\.)?polkit-kde-authentication-agent-1", "tile": False},
        {"class": "(org\\.kde\\.)?kded6", "tile": False},
        {"class": "(org\\.kde\\.)?krunner", "tile": False},
        {"class": "(org\\.kde\\.)?spectacle", "tile": False},
        {"class": "kitty-scratchpad", "tile": False},
        {"class": "pavucontrol", "tile": False},
        {"class": "wl-copy|wl-paste", "caption": "wl-clipboard", "tile": False},
    ])

    # Keep Krohnkite ready with identical 8px gaps + floating excludes
    krohn = sec.setdefault("Script-krohnkite", {})
    krohn.setdefault("screenGapTop", "8")
    krohn.setdefault("screenGapBottom", "8")
    krohn.setdefault("screenGapLeft", "8")
    krohn.setdefault("screenGapRight", "8")
    krohn.setdefault("screenGapBetween", "8")
    krohn["floatClasses"] = ",".join([
        "kitty-scratchpad",
        "org.kde.spectacle",
        "pavucontrol",
        "org.kde.krunner",
        "org.kde.polkit-kde-authentication-agent-1",
    ])

    # Pre-configure Better Blur DX (2.6.0+); activate when plugin .so is installed
    bbdx = sec.setdefault("Effect-better-blur-dx", {})
    bbdx.setdefault("BlurStrength", "10")
    bbdx.setdefault("NoiseStrength", "1")
    bbdx.setdefault("CornerRadius", "12")
    bbdx.setdefault("BlurMatching", "true")
    bbdx.setdefault("BlurMenus", "true")
    bbdx.setdefault("WindowClasses", "kitty\\nkitty-scratchpad\\nvesktop")
    if Path("/usr/lib/qt6/plugins/kwin/effects/plugins/better_blur_dx.so").is_file():
        plugins["better_blur_dxEnabled"] = "true"
        plugins["blurEnabled"] = "false"

    dump_ini(sec, kwinrc)
    print(f"[kwin] Configured desktops={desktops} + tiler={tiler}")
    return uuids


def configure_window_rules(uuids: dict[int, str]) -> None:
    rules_path = CFG_DST / "kwinrulesrc"
    backup_file(rules_path)
    sec = load_ini(rules_path)

    gen = sec.setdefault("General", {})
    existing_ids = [x for x in gen.get("rules", "").split(",") if x.strip()]

    def has_desc(desc: str) -> bool:
        return any(sec.get(rid, {}).get("Description") == desc for rid in existing_ids)

    desired = [
        {
            "Description": "Chino Scratchpad (Kitty)",
            "wmclass": "kitty-scratchpad",
            "wmclassmatch": "1",
            "above": "true",
            "aboverule": "2",
            "skippager": "true",
            "skippagerrule": "2",
            "skiptaskbar": "true",
            "skiptaskbarrule": "2",
            "desktops": "",
            "desktopsrule": "2",
            "position": "160,54",
            "positionrule": "3",
            "size": "1600,560",
            "sizerule": "3",
            "opacityactive": "94",
            "opacityactiverule": "2",
        },
        {
            "Description": "Vesktop -> Chat Desktop",
            "wmclass": "vesktop",
            "wmclassmatch": "2",
            "desktops": uuids[4],
            "desktopsrule": "3",
        },
        {
            "Description": "DBeaver -> DB & AI Desktop",
            "wmclass": "dbeaver",
            "wmclassmatch": "2",
            "desktops": uuids[3],
            "desktopsrule": "3",
        },
    ]

    for rule in desired:
        if has_desc(rule["Description"]):
            continue
        rid = str(uuid.uuid4())
        existing_ids.append(rid)
        sec[rid] = rule
        print(f"[kwinrules] Added rule: {rule['Description']}")

    gen["rules"] = ",".join(existing_ids)
    gen["count"] = str(len(existing_ids))
    dump_ini(sec, rules_path)


def configure_ksplash_and_shortcuts() -> None:
    ksplash = CFG_DST / "ksplashrc"
    backup_file(ksplash)
    subprocess.run(["kwriteconfig6", "--file", "ksplashrc", "--group", "KSplash", "--key", "Engine", "KSplashQML"], check=False)
    subprocess.run(["kwriteconfig6", "--file", "ksplashrc", "--group", "KSplash", "--key", "Theme", "Chino-Rabbit-House"], check=False)
    print("[ksplash] Set Theme=Chino-Rabbit-House")

    shortcuts = CFG_DST / "kglobalshortcutsrc"
    backup_file(shortcuts)
    subprocess.run([
        "kwriteconfig6", "--file", "kglobalshortcutsrc",
        "--group", "services", "--group", "chino-theme-toggle.desktop",
        "--key", "_launch", "Meta+Shift+T",
    ], check=False)
    subprocess.run([
        "kwriteconfig6", "--file", "kglobalshortcutsrc",
        "--group", "services", "--group", "chino-kitty-scratchpad.desktop",
        "--key", "_launch", "Meta+grave",
    ], check=False)
    print("[shortcuts] Meta+Shift+T (Theme), Meta+` (Kitty Scratchpad)")


def tidy_panel_appletsrc() -> bool:
    """Ensure utility widgets exist once, Dynamic Island uses 'chino', and AppletOrder is clean."""
    appletsrc = CFG_DST / "plasma-org.kde.plasma.desktop-appletsrc"
    if not appletsrc.is_file():
        return False
    backup_file(appletsrc)
    sec = load_ini(appletsrc)

    # Discover all existing applets across all containments
    top_panels: list[str] = []
    present_plugins: dict[str, list[tuple[str, str]]] = {}

    for key, kv in list(sec.items()):
        if key.startswith("Containments][") and key.count("][") == 1:
            cid = key.split("][")[1]
            if kv.get("plugin") == "org.kde.panel" and kv.get("location") == "3":
                top_panels.append(cid)
        elif key.startswith("Containments][") and "][Applets][" in key and key.count("][") == 3:
            parts = key.split("][")
            cid, aid = parts[1], parts[3]
            plug = kv.get("plugin", "")
            if plug:
                present_plugins.setdefault(plug, []).append((cid, aid))

    if not top_panels:
        return False

    # Pick primary top panel (lastScreen=0 first, else first top panel)
    primary_top = top_panels[0]
    for cid in top_panels:
        if sec.get(f"Containments][{cid}", {}).get("lastScreen", "0") == "0":
            primary_top = cid
            break

    changed = False

    # Update all Dynamic Island instances to 'chino' + local Ollama ambient defaults
    for cid, aid in present_plugins.get("com.arvin.dynamicisland", []):
        gkey = f"Containments][{cid}][Applets][{aid}][Configuration][General"
        gsec = sec.setdefault(gkey, {})
        if gsec.get("theme") != "chino":
            gsec["theme"] = "chino"
            changed = True
        if gsec.get("ambientEndpoint") != "http://127.0.0.1:11434/v1":
            gsec["ambientEndpoint"] = "http://127.0.0.1:11434/v1"
            gsec["ambientModel"] = "gemma4:e4b"
            changed = True

    # Move local.chino.pomodoro off desktop containments onto primary top panel (compact pill widget)
    desktop_cids = [
        key.split("][")[1]
        for key, kv in sec.items()
        if key.startswith("Containments][") and key.count("][") == 1 and kv.get("location") == "0"
    ]
    for plug_move in ("local.chino.pomodoro", "local.chino.devdock"):
        for cid_d, aid_d in list(present_plugins.get(plug_move, [])):
            if cid_d in desktop_cids:
                prefix = f"Containments][{cid_d}][Applets][{aid_d}"
                for k in [k for k in list(sec.keys()) if k == prefix or k.startswith(prefix + "][")]:
                    del sec[k]
                c_sec = sec.get(f"Containments][{cid_d}", {})
                for g_k in list(c_sec.keys()):
                    if g_k.startswith("ItemGeometries"):
                        parts = [p for p in c_sec[g_k].split(";") if p and not p.startswith(f"Applet-{aid_d}:")]
                        c_sec[g_k] = (";".join(parts) + ";") if parts else ""
                present_plugins[plug_move] = [(c, a) for c, a in present_plugins[plug_move] if not (c == cid_d and a == aid_d)]
                changed = True

    # Deduplicate utility widgets if accidentally added twice across panels
    utility_plugins = ("local.chino.devdock", "local.chino.pomodoro")
    used_ids = {
        int(aid)
        for pairs in present_plugins.values()
        for _, aid in pairs
        if aid.isdigit()
    }
    next_id = max(used_ids, default=950) + 1

    for plug in utility_plugins:
        occ = present_plugins.get(plug, [])
        if len(occ) > 1:
            # Keep first occurrence, remove extras
            for cid_ex, aid_ex in occ[1:]:
                prefix = f"Containments][{cid_ex}][Applets][{aid_ex}"
                for k in [k for k in list(sec.keys()) if k == prefix or k.startswith(prefix + "][")]:
                    del sec[k]
                gen_sec = sec.get(f"Containments][{cid_ex}][General", {})
                if "AppletOrder" in gen_sec:
                    ord_list = [x for x in gen_sec["AppletOrder"].split(";") if x and x != aid_ex]
                    gen_sec["AppletOrder"] = ";".join(ord_list)
                changed = True
        elif len(occ) == 0:
            aid_new = str(next_id)
            next_id += 1
            sec[f"Containments][{primary_top}][Applets][{aid_new}"] = {
                "immutability": "1",
                "plugin": plug,
            }
            gen_sec = sec.setdefault(f"Containments][{primary_top}][General", {})
            ord_list = [x for x in gen_sec.get("AppletOrder", "").split(";") if x]
            ord_list.append(aid_new)
            gen_sec["AppletOrder"] = ";".join(ord_list)
            changed = True

    # Install Wallpaper Effects widget onto primary desktop if plasmoid is installed
    has_wp_fx = (
        (HOME / ".local/share/plasma/plasmoids/luisbocanegra.desktop.wallpaper.effects").is_dir()
        or Path("/usr/share/plasma/plasmoids/luisbocanegra.desktop.wallpaper.effects").is_dir()
    )
    if has_wp_fx and desktop_cids:
        target_desk = desktop_cids[0]
        for cid in desktop_cids:
            if sec.get(f"Containments][{cid}", {}).get("lastScreen", "0") == "0":
                target_desk = cid
                break
        if not present_plugins.get("luisbocanegra.desktop.wallpaper.effects"):
            aid_fx = str(next_id)
            next_id += 1
            sec[f"Containments][{target_desk}][Applets][{aid_fx}"] = {
                "immutability": "1",
                "plugin": "luisbocanegra.desktop.wallpaper.effects",
            }
            sec[f"Containments][{target_desk}][Applets][{aid_fx}][Configuration][General"] = {
                "BlurMode": "1",
                "BlurRadius": "42",
                "GrainMode": "4",
                "PixelateMode": "4",
                "autoMargins": "false",
                "borderColor": "#11111b",
                "borderEnabled": "false",
                "borderRadiusBottomLeft": "16",
                "borderRadiusBottomRight": "16",
                "borderRadiusTopLeft": "16",
                "borderRadiusTopRight": "16",
                "colorEffectsMode": "4",
                "hideWidget": "true",
                "isEnabled": "true",
            }
            d_sec = sec[f"Containments][{target_desk}"]
            for g_k in list(d_sec.keys()):
                if g_k.startswith("ItemGeometries"):
                    cur_g = d_sec[g_k]
                    if cur_g and not cur_g.endswith(";"):
                        cur_g += ";"
                    d_sec[g_k] = cur_g + f"Applet-{aid_fx}:16,16,64,64,0;"
            changed = True

    # Tidy primary top bar spacers + AppletOrder:
    # [kickoff, pager, sep, spacer(exp), clock, spacer(12px), dynamicisland, spacer(exp), devdock, pomodoro, chino.ai, systemtray, panel.colorizer]
    if f"Containments][{primary_top}][Applets][35" in sec and f"Containments][{primary_top}][Applets][75" in sec:
        s35 = sec.get(f"Containments][{primary_top}][Applets][35][Configuration][General", {})
        s75 = sec.get(f"Containments][{primary_top}][Applets][75][Configuration][General", {})
        if s35.get("expanding") != "false" or s35.get("length") != "12":
            sec[f"Containments][{primary_top}][Applets][35][Configuration][General"] = {
                "expanding": "false",
                "length": "12",
            }
            changed = True
        if s75.get("expanding") != "true" or "length" in s75:
            sec[f"Containments][{primary_top}][Applets][75][Configuration][General"] = {
                "expanding": "true",
            }
            changed = True

    right_priority = {
        "local.chino.devdock": 1,
        "local.chino.pomodoro": 2,
        "local.chino.ai": 4,
        "org.kde.plasma.systemtray": 5,
        "luisbocanegra.panel.colorizer": 6,
    }
    for cid in top_panels:
        gen_sec = sec.get(f"Containments][{cid}][General", {})
        ord_raw = gen_sec.get("AppletOrder", "")
        if not ord_raw:
            continue
        ord_list = [x for x in ord_raw.split(";") if x]
        left_items: list[str] = []
        right_items: list[tuple[int, str]] = []
        spacers: list[str] = []
        clock_aid = None
        di_aid = None
        for aid in ord_list:
            plug = sec.get(f"Containments][{cid}][Applets][{aid}", {}).get("plugin", "")
            if not plug:
                continue
            if plug in right_priority:
                right_items.append((right_priority[plug], aid))
            elif cid == primary_top and plug == "org.kde.plasma.panelspacer":
                spacers.append(aid)
            elif cid == primary_top and plug == "org.kde.plasma.digitalclock":
                clock_aid = aid
            elif cid == primary_top and plug == "com.arvin.dynamicisland":
                di_aid = aid
            else:
                left_items.append(aid)
        right_items.sort(key=lambda x: x[0])
        if cid == primary_top and len(spacers) >= 3 and clock_aid and di_aid:
            center_group = [spacers[0], clock_aid, spacers[1], di_aid, spacers[2]]
            new_order = left_items + center_group + [aid for _, aid in right_items]
        else:
            # Keep existing relative left/center order on secondary top bar
            new_order = []
            for aid in ord_list:
                plug = sec.get(f"Containments][{cid}][Applets][{aid}", {}).get("plugin", "")
                if plug and plug not in right_priority:
                    new_order.append(aid)
            new_order += [aid for _, aid in right_items]
        new_order_str = ";".join(new_order)
        if new_order_str != ord_raw:
            gen_sec["AppletOrder"] = new_order_str
            changed = True

    # Migrate any pinned discord.desktop launcher in icontasks to vesktop.desktop
    for cid, aid in present_plugins.get("org.kde.plasma.icontasks", []):
        gkey = f"Containments][{cid}][Applets][{aid}][Configuration][General"
        gsec = sec.get(gkey)
        if not gsec or "launchers" not in gsec:
            continue
        items = [x for x in gsec["launchers"].split(",") if x]
        if "applications:discord.desktop" in items:
            migrated = []
            for item in items:
                val = "applications:vesktop.desktop" if item == "applications:discord.desktop" else item
                if val not in migrated:
                    migrated.append(val)
            gsec["launchers"] = ",".join(migrated)
            changed = True

    if changed:
        print("[plasma] Stopping plasmashell to apply tidy panel layout...")
        subprocess.run(["systemctl", "--user", "stop", "plasma-plasmashell"], check=False)
        time.sleep(1.5)
        dump_ini(sec, appletsrc)
        subprocess.run(["systemctl", "--user", "start", "plasma-plasmashell"], check=False)
        time.sleep(3.5)
        print("[plasma] Tidied top panel order & restarted plasmashell")
    else:
        print("[plasma] Panel layout already tidy")
    return True


def reload_services() -> None:
    subprocess.run(["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"], check=False)
    if Path("/usr/lib/qt6/plugins/kwin/effects/plugins/better_blur_dx.so").is_file():
        subprocess.run(["qdbus6", "org.kde.KWin", "/Effects", "unloadEffect", "blur"], check=False)
        subprocess.run(["qdbus6", "org.kde.KWin", "/Effects", "loadEffect", "better_blur_dx"], check=False)
        subprocess.run(["qdbus6", "org.kde.KWin", "/Effects", "reconfigureEffect", "better_blur_dx"], check=False)
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    subprocess.run(["systemctl", "--user", "disable", "--now", "chino-theme-auto.timer"], check=False)
    for unit in ("chino-discord-rpc.service",):
        if (CFG_DST / "systemd/user" / unit).is_file():
            subprocess.run(["systemctl", "--user", "enable", unit], check=False)
            subprocess.run(["systemctl", "--user", "restart", unit], check=False)
    subprocess.run(["systemctl", "--user", "restart", "chino-ai-agent.service"], check=False)
    subprocess.run(["pkill", "-f", "chino-krunner-service.py"], check=False)
    print("[services] Reloaded KWin, enabled user timers & restarted Chino services")


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply Chino Workstation v2 upgrades")
    parser.add_argument("--pin-m2", action="store_true", help="Keep virtual desktops only on primary monitor")
    parser.add_argument("--tiler", choices=("none", "karousel", "krohnkite"), default="none")
    parser.add_argument("--desktops", type=int, default=1, help="Number of virtual desktops (default: 1)")
    parser.add_argument("--with-rules", action="store_true", help="Add opinionated KWin window placement rules")
    parser.add_argument("--preserve-kwin", action="store_true", help="Skip modifying existing kwinrc desktops/tiler settings")
    args = parser.parse_args()

    deploy_bins()
    deploy_configs()
    configure_kvantum_and_gtk()
    if not args.preserve_kwin:
        uuids = configure_kwin_and_desktops(pin_m2=args.pin_m2, tiler=args.tiler, desktops=max(1, args.desktops))
        if args.with_rules and len(uuids) >= 4:
            configure_window_rules(uuids)
        configure_ksplash_and_shortcuts()
    tidy_panel_appletsrc()
    reload_services()
    # Sync Panel Colorizer / Yazi / GTK live via chino-theme
    cur_state = (CFG_DST / "chino-theme-state").read_text(encoding="utf-8").strip() if (CFG_DST / "chino-theme-state").is_file() else "mocha"
    subprocess.run(["python3", str(BIN_DST / "chino-theme"), cur_state], check=False)
    print("\nDone! Semua upgrade v2 telah dirapikan & diterapkan.")


if __name__ == "__main__":
    main()
