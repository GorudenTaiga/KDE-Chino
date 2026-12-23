#!/usr/bin/env python3
"""Generate Kafuu Chino fastfetch logos (transparent cutout + typographic text-mosaic PNGs + ANSI art)."""
from __future__ import annotations

import html
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_DIR / "home/.config/fastfetch"
_PIC_SPRITE = Path.home() / "Pictures/Chino-Sprites/chino_2020_regene.png"
_REPO_SPRITE = REPO_DIR / "assets/chino-sprites/chino_2020_regene.png"
SRC_SPRITE = _PIC_SPRITE if _PIC_SPRITE.is_file() else _REPO_SPRITE

# Typographic density ramp (dark/edges -> midtones -> highlights)
RAMP_DARK = "@#%&$WM"
RAMP_MID = "*+=?cno"
RAMP_LIGHT = ":-.~'"


def build_base_crop(src_png: Path, out_png: Path, crop_top_pct: int = 74) -> None:
    """Create cleanly cropped, trimmed transparent portrait PNG."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "magick",
            str(src_png),
            "-gravity",
            "North",
            "-crop",
            f"100%x{crop_top_pct}%+0+0",
            "+repage",
            "-trim",
            "+repage",
            "-resize",
            "960x960>",
            str(out_png),
        ],
        check=True,
    )


def add_sapphire_glow(in_png: Path, out_png: Path) -> None:
    """Add soft Catppuccin Sapphire rim-glow around transparent PNG."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "magick",
            str(in_png),
            "-bordercolor",
            "none",
            "-border",
            "18",
            "(",
            "+clone",
            "-background",
            "#74c7ec",
            "-shadow",
            "45x10+0+0",
            ")",
            "+swap",
            "-background",
            "none",
            "-layers",
            "merge",
            "+repage",
            str(out_png),
        ],
        check=True,
    )


def sample_grid(base_png: Path, cols: int, rows: int) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    """Sample RGBA pixel grid from exact same cropped portrait image."""
    with tempfile.TemporaryDirectory() as tmp:
        resized = Path(tmp) / "grid.png"
        subprocess.run(
            ["magick", str(base_png), "-resize", f"{cols}x{rows}", str(resized)],
            check=True,
        )
        dims = subprocess.check_output(
            ["magick", "identify", "-format", "%w %h", str(resized)],
            text=True,
        ).strip().split()
        w, h = int(dims[0]), int(dims[1])
        raw = subprocess.check_output(["magick", str(resized), "-depth", "8", "rgba:-"])
        pixels = [(raw[i], raw[i + 1], raw[i + 2], raw[i + 3]) for i in range(0, len(raw), 4)]
        return w, h, pixels


def pick_char(x: int, y: int, lum: float, edge_score: float) -> str:
    """Pick character based on edge strength and luminance."""
    seq = x * 3 + y * 5
    if edge_score > 0.22 or lum < 0.26:
        return RAMP_DARK[seq % len(RAMP_DARK)]
    if lum < 0.72:
        return RAMP_MID[seq % len(RAMP_MID)]
    return RAMP_LIGHT[seq % len(RAMP_LIGHT)]


def render_text_mosaic_png(
    base_png: Path,
    out_png: Path,
    cols: int = 64,
    rows: int = 62,
    underlay_opacity: float = 0.0,
    text_opacity_scale: float = 1.0,
) -> None:
    """Render pixel-aligned typographic mosaic PNG over optional soft silhouette."""
    w, h, pixels = sample_grid(base_png, cols=cols, rows=rows)

    # Match exact source aspect ratio inside each grid cell
    src_dims = subprocess.check_output(
        ["magick", "identify", "-format", "%w %h", str(base_png)],
        text=True,
    ).strip().split()
    src_w, src_h = int(src_dims[0]), int(src_dims[1])

    cell_w = 16
    inner_w = w * cell_w
    inner_h = max(1, round(inner_w * (src_h / src_w)))
    cell_h = inner_h / h
    font_sz = max(12, round(min(cell_w, cell_h) * 1.06))
    pad = 16
    svg_w = inner_w + pad * 2
    svg_h = inner_h + pad * 2

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}" viewBox="0 0 {svg_w} {svg_h}">',
        "<style>",
        f'text {{ font-family: "JetBrainsMono Nerd Font Mono", "JetBrainsMono NF", monospace; font-weight: 800; font-size: {font_sz}px; dominant-baseline: middle; text-anchor: middle; }}',
        "</style>",
    ]

    for y in range(h):
        for x in range(w):
            r, g, b, a = pixels[y * w + x]
            if a < 28:
                continue
            lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
            edge = 0.0
            if 0 < x < w - 1 and 0 < y < h - 1:
                lr, lg, lb, la = pixels[y * w + (x - 1)]
                tr, tg, tb, ta = pixels[(y - 1) * w + x]
                if la >= 28 and ta >= 28:
                    edge = (
                        abs(r - lr) + abs(g - lg) + abs(b - lb)
                        + abs(r - tr) + abs(g - tg) + abs(b - tb)
                    ) / (6.0 * 255.0)
                else:
                    edge = 0.35

            ch = pick_char(x, y, lum, edge)

            if lum < 0.20:
                r = min(255, int(r * 1.45 + 26))
                g = min(255, int(g * 1.45 + 32))
                b = min(255, int(b * 1.45 + 48))

            alpha_f = min(1.0, (a / 255.0) * text_opacity_scale)
            cx = pad + x * cell_w + cell_w / 2
            cy = pad + y * cell_h + cell_h / 2
            lines.append(
                f'<text x="{cx:.1f}" y="{cy:.1f}" fill="rgb({r},{g},{b})" fill-opacity="{alpha_f:.2f}">{html.escape(ch)}</text>'
            )

    lines.append("</svg>")

    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        svg_path = Path(tmp) / "mosaic.svg"
        raw_mosaic = Path(tmp) / "mosaic.png"
        composed = Path(tmp) / "composed.png"
        svg_path.write_text("\n".join(lines), encoding="utf-8")
        subprocess.run(["rsvg-convert", "-o", str(raw_mosaic), str(svg_path)], check=True)

        if underlay_opacity > 0.0:
            under_scaled = Path(tmp) / "under.png"
            subprocess.run(
                [
                    "magick",
                    str(base_png),
                    "-resize",
                    f"{inner_w}x{inner_h}!",
                    "-bordercolor",
                    "none",
                    "-border",
                    f"{pad}",
                    "-alpha",
                    "set",
                    "-channel",
                    "A",
                    "-evaluate",
                    "multiply",
                    f"{underlay_opacity:.2f}",
                    "+channel",
                    str(under_scaled),
                ],
                check=True,
            )
            subprocess.run(
                [
                    "magick",
                    str(under_scaled),
                    str(raw_mosaic),
                    "-compose",
                    "Over",
                    "-composite",
                    str(composed),
                ],
                check=True,
            )
            add_sapphire_glow(composed, out_png)
        else:
            shutil.copy2(raw_mosaic, out_png)


def build_ansi_text(cutout_png: Path, out_txt: Path) -> None:
    if not shutil.which("chafa"):
        return
    txt = subprocess.check_output(
        [
            "chafa",
            "--format=symbols",
            "--symbols=braille+half+ascii",
            "--color-space=din99d",
            "-c",
            "full",
            "--size=34x18",
            str(cutout_png),
        ],
        text=True,
    )
    out_txt.write_text(txt, encoding="utf-8")


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else SRC_SPRITE
    if not src.is_file():
        raise SystemExit(f"Sprite tidak ditemukan: {src}")

    cutout = OUT_DIR / "chino-cutout.png"
    text_pure = OUT_DIR / "chino-text-pure.png"
    text_hybrid = OUT_DIR / "chino-text-mosaic.png"
    ansi_txt = OUT_DIR / "chino-ansi.txt"

    with tempfile.TemporaryDirectory() as tmp:
        base_crop = Path(tmp) / "base.png"
        build_base_crop(src, base_crop)

        add_sapphire_glow(base_crop, cutout)
        print(f"[fastfetch] Built {cutout}")

        render_text_mosaic_png(
            base_crop,
            text_pure,
            cols=56,
            rows=58,
            underlay_opacity=0.0,
            text_opacity_scale=1.0,
        )
        print(f"[fastfetch] Built {text_pure}")

        render_text_mosaic_png(
            base_crop,
            text_hybrid,
            cols=62,
            rows=64,
            underlay_opacity=0.58,
            text_opacity_scale=0.82,
        )
        print(f"[fastfetch] Built {text_hybrid}")

        build_ansi_text(base_crop, ansi_txt)
        print(f"[fastfetch] Built {ansi_txt}")


if __name__ == "__main__":
    main()
