#!/usr/bin/env python3
"""Generate unpacked Catppuccin Mocha & Latte Sapphire Chromium themes
with custom textures for tab strip, navbar, active/inactive tabs, omnibox,
toolbar icons, and full Kafuu Chino gallery assets for Chromium New Tab.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent
_PIC_WP_M = Path.home() / "Pictures/Wallpapers/chino-kafuu-mocha-16x10.png"
_PIC_WP_L = Path.home() / "Pictures/Wallpapers/chino-kafuu-2k.png"
_PIC_SPR = Path.home() / "Pictures/Chino-Sprites"
_PIC_WP_DIR = Path.home() / "Pictures/Wallpapers"
_PIC_KOLEKSI = Path.home() / "Pictures/Koleksi-Chino"
WP_MOCHA = _PIC_WP_M if _PIC_WP_M.is_file() else (REPO_DIR / "assets/wallpapers/chino-kafuu-mocha-16x10.png")
WP_LATTE = _PIC_WP_L if _PIC_WP_L.is_file() else (REPO_DIR / "assets/wallpapers/chino-kafuu-2k.png")
WALLPAPERS_DIR = _PIC_WP_DIR if _PIC_WP_DIR.is_dir() else (REPO_DIR / "assets/wallpapers")
SPRITES_DIR = _PIC_SPR if _PIC_SPR.is_dir() else (REPO_DIR / "assets/chino-sprites")
AVATAR_SRC = SPRITES_DIR / "chino_2025_maid.png"
NEWTAB_OUT = Path.home() / ".local/share/chino-chromium-newtab"
OUT_ROOT = Path.home() / ".local/share/chino-chromium-themes"
IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

SPECS = {
    "chino-mocha": {
        "name": "Chino Rabbit House (Catppuccin Mocha Sapphire)",
        "description": "Catppuccin Mocha Sapphire theme for Chromium: styled tabs, navbar, omnibox, Sapphire icons, and Kafuu Chino backdrop.",
        "src_wp": WP_MOCHA,
        "darken_overlay": "rgba(17,17,27,0.44)",
        "frame_top_grad": "gradient:#11111b-#161622",
        "frame_secondary": "#b4befe",
        "toolbar_bg": "#1e1e2e",
        "toolbar_accent": "rgba(116,199,236,0.52)",
        "toolbar_top_hl": "rgba(180,190,254,0.16)",
        "tab_bg_top": "#181825",
        "tab_bg_bot": "#1e1e2e",
        "btn_bg_rgba": "rgba(49,50,68,0.82)",
        "colors": {
            "frame": [17, 17, 27],
            "frame_inactive": [24, 24, 37],
            "frame_incognito": [24, 20, 38],
            "frame_incognito_inactive": [30, 26, 46],
            "toolbar": [30, 30, 46],
            "toolbar_text": [205, 214, 244],
            "toolbar_button_icon": [116, 199, 236],
            "tab_text": [116, 199, 236],
            "tab_background_text": [166, 173, 200],
            "tab_background_text_inactive": [127, 132, 156],
            "tab_background_text_incognito": [180, 190, 254],
            "background_tab": [24, 24, 37],
            "background_tab_inactive": [17, 17, 27],
            "background_tab_incognito": [34, 28, 52],
            "bookmark_text": [180, 190, 254],
            "omnibox_background": [17, 17, 27],
            "omnibox_text": [205, 214, 244],
            "button_background": [49, 50, 68, 0.88],
            "ntp_header": [30, 30, 46],
            "ntp_background": [24, 24, 37],
            "ntp_text": [205, 214, 244],
            "ntp_link": [116, 199, 236],
        },
        "tints": {
            "buttons": [0.55, 0.78, 0.76],
            "frame": [-1.0, -1.0, -1.0],
            "frame_inactive": [-1.0, -1.0, 0.45],
            "background_tab": [-1.0, -1.0, -1.0],
        },
    },
    "chino-latte": {
        "name": "Chino Rabbit House (Catppuccin Latte Sapphire)",
        "description": "Catppuccin Latte Sapphire theme for Chromium: styled tabs, navbar, omnibox, Sapphire icons, and Kafuu Chino backdrop.",
        "src_wp": WP_LATTE,
        "darken_overlay": "rgba(239,241,245,0.46)",
        "frame_top_grad": "gradient:#dce0e8-#e6e9ef",
        "frame_secondary": "#7287fd",
        "toolbar_bg": "#eff1f5",
        "toolbar_accent": "rgba(32,159,181,0.45)",
        "toolbar_top_hl": "rgba(255,255,255,0.78)",
        "tab_bg_top": "#e6e9ef",
        "tab_bg_bot": "#dce0e8",
        "btn_bg_rgba": "rgba(204,208,218,0.84)",
        "colors": {
            "frame": [220, 224, 232],
            "frame_inactive": [230, 233, 239],
            "frame_incognito": [49, 50, 68],
            "frame_incognito_inactive": [69, 71, 90],
            "toolbar": [239, 241, 245],
            "toolbar_text": [76, 79, 105],
            "toolbar_button_icon": [32, 159, 181],
            "tab_text": [32, 159, 181],
            "tab_background_text": [92, 95, 119],
            "tab_background_text_inactive": [124, 127, 147],
            "tab_background_text_incognito": [205, 214, 244],
            "background_tab": [230, 233, 239],
            "background_tab_inactive": [220, 224, 232],
            "background_tab_incognito": [69, 71, 90],
            "bookmark_text": [114, 135, 253],
            "omnibox_background": [255, 255, 255],
            "omnibox_text": [76, 79, 105],
            "button_background": [204, 208, 218, 0.85],
            "ntp_header": [230, 233, 239],
            "ntp_background": [239, 241, 245],
            "ntp_text": [76, 79, 105],
            "ntp_link": [32, 159, 181],
        },
        "tints": {
            "buttons": [0.53, 0.75, 0.44],
            "frame": [-1.0, -1.0, -1.0],
            "frame_inactive": [-1.0, -1.0, 0.55],
            "background_tab": [-1.0, -1.0, -1.0],
        },
    },
}


def build_ntp_image(src: Path, dst: Path, overlay: str) -> bool:
    if not src.is_file():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("magick"):
        res = subprocess.run(
            [
                "magick",
                str(src),
                "-resize",
                "1920x1200>",
                "-fill",
                overlay,
                "-colorize",
                "42%",
                "-quality",
                "90",
                str(dst),
            ],
            check=False,
        )
        if res.returncode == 0 and dst.is_file():
            return True
    shutil.copy2(src, dst)
    return True


def build_chrome_textures(img_dir: Path, spec: dict) -> dict[str, str]:
    """Build subtle Catppuccin Sapphire accent textures for frame, toolbar, tabs, and buttons."""
    img_dir.mkdir(parents=True, exist_ok=True)
    images: dict[str, str] = {}
    if not shutil.which("magick"):
        return images

    # 1. Bingkai polos bergradasi halus (tanpa garis tepi atas agar jendela mengambang tetap bersih)
    frame_path = img_dir / "frame.png"
    subprocess.run(
        ["magick", "-size", "400x120", spec["frame_top_grad"], str(frame_path)],
        check=False,
    )
    if frame_path.is_file():
        images["theme_frame"] = "images/frame.png"

    # 2. Toolbar / Navbar texture (top highlight + crisp Sapphire hairline along bottom edge)
    toolbar_path = img_dir / "toolbar.png"
    subprocess.run(
        [
            "magick",
            "-size",
            "400x120",
            f"xc:{spec['toolbar_bg']}",
            "-fill",
            spec["toolbar_top_hl"],
            "-draw",
            "rectangle 0,0 400,1",
            "-fill",
            spec["toolbar_accent"],
            "-draw",
            "rectangle 0,118 400,119",
            str(toolbar_path),
        ],
        check=False,
    )
    if toolbar_path.is_file():
        images["theme_toolbar"] = "images/toolbar.png"

    # 3. Inactive Tab texture
    tab_path = img_dir / "tab_bg.png"
    subprocess.run(
        ["magick", "-size", "400x120", f"gradient:{spec['tab_bg_top']}-{spec['tab_bg_bot']}", str(tab_path)],
        check=False,
    )
    if tab_path.is_file():
        images["theme_tab_background"] = "images/tab_bg.png"

    # 4. Button background texture
    btn_path = img_dir / "button_bg.png"
    subprocess.run(
        ["magick", "-size", "64x64", f"xc:{spec['btn_bg_rgba']}", str(btn_path)],
        check=False,
    )
    if btn_path.is_file():
        images["theme_button_background"] = "images/button_bg.png"

    return images


def _sync_asset(src: Path, dst: Path, resize_arg: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime:
        return
    if shutil.which("magick"):
        res = subprocess.run(["magick", str(src), "-resize", resize_arg, str(dst)], check=False)
        if res.returncode == 0 and dst.is_file():
            return
    shutil.copy2(src, dst)


def pretty_name(stem: str) -> str:
    clean = stem.replace("chino_kafuu_", "").replace("chino-kafuu-", "").replace("chino_", "Chino ").replace("tippy_", "Tippy ")
    return " ".join(w.capitalize() for w in clean.replace("-", " ").replace("_", " ").split())


def main() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    for folder, spec in SPECS.items():
        theme_dir = OUT_ROOT / folder
        img_dir = theme_dir / "images"
        theme_dir.mkdir(parents=True, exist_ok=True)

        images = build_chrome_textures(img_dir, spec)
        ntp_rel = "images/ntp_bg.png"
        if build_ntp_image(spec["src_wp"], theme_dir / ntp_rel, spec["darken_overlay"]):
            images["theme_ntp_background"] = ntp_rel

        manifest: dict = {
            "manifest_version": 3,
            "version": "1.2.0",
            "name": spec["name"],
            "description": spec["description"],
            "theme": {
                "colors": spec["colors"],
                "tints": spec["tints"],
                "images": images,
                "properties": {
                    "ntp_background_alignment": "center",
                    "ntp_background_repeat": "no-repeat",
                    "ntp_logo_alternate": 0,
                },
            },
        }

        (theme_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"[chromium-theme] Built {theme_dir}")

    build_newtab_extension()


def build_newtab_extension() -> None:
    """Siapkan seluruh wallpaper & sprite Kafuu Chino + indeks gallery.json untuk New Tab."""
    NEWTAB_OUT.mkdir(parents=True, exist_ok=True)
    assets_dir = NEWTAB_OUT / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    for src, dst_name, resize_arg in (
        (WP_MOCHA, "bg-mocha.png", "1920x1200>"),
        (WP_LATTE, "bg-latte.png", "1920x1200>"),
        (AVATAR_SRC, "icon128.png", "128x128"),
        (SPRITES_DIR / "chino_2026_chara.webp", "mascot-witch.png", "720x720>"),
        (SPRITES_DIR / "chino_2023_conductor.webp", "mascot-conductor.png", "720x720>"),
        (SPRITES_DIR / "chino_2024_clockwork2.png", "mascot-clockwork.png", "720x720>"),
        (SPRITES_DIR / "chino_2017_chronicle.png", "mascot-chronicle.png", "720x720>"),
        (SPRITES_DIR / "chino_2015_magical.png", "mascot-magical.png", "720x720>"),
    ):
        if src.is_file():
            _sync_asset(src, assets_dir / dst_name, resize_arg)

    default_mascot = assets_dir / "mascot-witch.png"
    if default_mascot.is_file():
        shutil.copy2(default_mascot, assets_dir / "chino-cutout.png")

    gallery_wallpapers = []
    if WALLPAPERS_DIR.is_dir():
        wp_out = assets_dir / "wallpapers"
        for src in sorted(WALLPAPERS_DIR.iterdir(), key=lambda p: p.name.casefold()):
            if src.is_file() and src.suffix.lower() in IMG_EXTS:
                dst_name = src.stem + ".png" if src.suffix.lower() not in (".png", ".jpg", ".webp") else src.name
                _sync_asset(src, wp_out / dst_name, "1920x1200>")
                gallery_wallpapers.append({
                    "id": src.name,
                    "name": pretty_name(src.stem),
                    "src": f"assets/wallpapers/{dst_name}",
                    "kind": "wallpaper",
                })

    if _PIC_KOLEKSI.is_dir():
        kol_out = assets_dir / "koleksi"
        for src in sorted(_PIC_KOLEKSI.iterdir(), key=lambda p: p.name.casefold())[:24]:
            if src.is_file() and src.suffix.lower() in IMG_EXTS:
                _sync_asset(src, kol_out / src.name, "1920x1200>")
                gallery_wallpapers.append({
                    "id": f"koleksi/{src.name}",
                    "name": f"Koleksi · {pretty_name(src.stem)}",
                    "src": f"assets/koleksi/{src.name}",
                    "kind": "koleksi",
                })

    gallery_sprites = []
    if SPRITES_DIR.is_dir():
        spr_out = assets_dir / "sprites"
        for src in sorted(SPRITES_DIR.iterdir(), key=lambda p: p.name.casefold()):
            if src.is_file() and src.suffix.lower() in IMG_EXTS:
                _sync_asset(src, spr_out / src.name, "720x720>")
                gallery_sprites.append({
                    "id": src.name,
                    "name": pretty_name(src.stem),
                    "src": f"assets/sprites/{src.name}",
                })

    gallery = {"wallpapers": gallery_wallpapers, "sprites": gallery_sprites}
    (assets_dir / "gallery.json").write_text(json.dumps(gallery, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    bg_state = NEWTAB_OUT / "bg-state.json"
    if not bg_state.is_file():
        bg_state.write_text(
            json.dumps({
                "mode": "chino",
                "wallpaper": "chino-kafuu-mocha-16x10.png",
                "mascot": "chino_2026_chara.webp",
                "blur": 8,
                "dim": 68,
            }, indent=2) + "\n",
            encoding="utf-8",
        )

    print(f"[chromium-newtab] Built {NEWTAB_OUT} ({len(gallery_wallpapers)} wallpapers, {len(gallery_sprites)} sprites)")


if __name__ == "__main__":
    main()
