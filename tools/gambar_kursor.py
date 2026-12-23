#!/usr/bin/env python3
"""Menggambar tema kursor "Kelinci malam" ke home/.local/share/icons.

    tools/gambar_kursor.py          gambar ulang semua bentuk
    tools/gambar_kursor.py LEMBAR   sekaligus membuat gambar contoh LEMBAR.png

Semua bentuk vektor di kanvas 32 x 32 untuk kursor ukuran 24. Bentuk yang sama memakai tautan.
"""
import json
import math
import shutil
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

THEME = Path(__file__).resolve().parent.parent / "home/.local/share/icons/chino-kelinci-malam"
NIGHT, OUTER, FACE, PINK, RED = "#1e1e2e", "#0b0b14", "#cdd6f4", "#f5a9cb", "#f38ba8"
DEFS = f"""<defs><linearGradient id="i" x1="0" y1="0" x2=".75" y2="1"><stop offset="0" stop-color="#2b2b45"/><stop offset=".55" stop-color="{NIGHT}"/></linearGradient>
<linearGradient id="t" gradientUnits="userSpaceOnUse" x1="3" y1="3" x2="26" y2="27"><stop offset="0" stop-color="#74c7ec"/><stop offset=".55" stop-color="#b4befe"/><stop offset="1" stop-color="{PINK}"/></linearGradient></defs>"""
ROUND = 'stroke-linejoin="round" stroke-linecap="round"'


def body(d, w=1.9, edge="url(#t)"):
    """Isi gelap, garis tepi bergradasi, garis luar tipis supaya terlihat di latar putih."""
    return (f'<path d="{d}" fill="{OUTER}" stroke="{OUTER}" stroke-width="{w * 2 + 1.6}" {ROUND}/>'
            f'<path d="{d}" fill="{edge}" stroke="{edge}" stroke-width="{w * 2}" {ROUND}/>'
            f'<path d="{d}" fill="url(#i)" stroke="url(#i)" stroke-width=".5" {ROUND}/>')


def line(d, w=2.2, edge="url(#t)"):
    return (f'<path d="{d}" fill="none" stroke="{OUTER}" stroke-width="{w + 2.4}" {ROUND}/>'
            f'<path d="{d}" fill="none" stroke="{edge}" stroke-width="{w}" {ROUND}/>')


def turn(angle, content, x=16, y=16):
    return f'<g transform="rotate({angle} {x} {y})">{content}</g>'


def oval(x, y, rx, ry):
    return f"M{x - rx} {y}a{rx} {ry} 0 1 0 {2 * rx} 0a{rx} {ry} 0 1 0 {-2 * rx} 0z"


def rabbit(x, y, s=1.0, asleep=False):
    def ear(cx, r):
        return (f'<g transform="rotate({r} {cx} -3)"><ellipse cx="{cx}" cy="-5" rx="1.45" ry="3.6" fill="{FACE}" stroke="{NIGHT}" stroke-width=".8"/>'
                f'<ellipse cx="{cx}" cy="-4.8" rx=".6" ry="2.3" fill="{PINK}"/></g>')
    eyes = "".join(f'<path d="M{a - .7} .3q.7 .7 1.4 0" fill="none" stroke="{NIGHT}" stroke-width=".6" stroke-linecap="round"/>' if asleep
                   else f'<circle cx="{a}" cy=".2" r=".65" fill="{NIGHT}"/>' for a in (-1.5, 1.5))
    return (f'<g transform="translate({x} {y}) scale({s})">{ear(-1.7, -12)}{ear(1.7, 14)}<ellipse rx="4" ry="3.4" fill="{FACE}" stroke="{NIGHT}" stroke-width=".8"/>'
            f'{eyes}<circle cx="-2.6" cy="1.4" r=".6" fill="{PINK}"/><circle cx="2.6" cy="1.4" r=".6" fill="{PINK}"/></g>')


def pads(x, y, dots):
    return f'<ellipse cx="{x}" cy="{y}" rx="2.7" ry="2.05" fill="{PINK}"/>' + "".join(
        f'<circle cx="{a}" cy="{b}" r=".95" fill="{PINK}"/>' for a, b in dots)


def cup(phase):
    """Cangkir dengan uap; `phase` 0 sampai 1 menggeser gelombang uapnya."""
    d = "M7 14H22V20.5Q22 26 16.5 26H12.5Q7 26 7 20.5z"
    handle = "M22 16.2h2.2q2.6 0 2.6 2.7t-2.8 2.7H21.6"
    steam = "".join("M" + "L".join(f"{x + 1.15 * math.sin(2 * math.pi * (y / 6.8 + phase)):.2f} {y:.1f}"
                                   for y in (10.5 - 0.68 * i for i in range(11))) for n, x in enumerate((10.8, 14.5, 18.2)))
    return (line(handle, 1.9) + line(d, 2) + f'<path d="{d}" fill="url(#i)" stroke="url(#t)" stroke-width="1.9" stroke-linejoin="round"/>' + line(steam, 1.5)
            + f'<path d="M10.6 19.3q1 1 2 0M16.4 19.3q1 1 2 0" fill="none" stroke="{FACE}" stroke-width="1" stroke-linecap="round"/><circle cx="14.5" cy="21.4" r=".75" fill="{PINK}"/>')


ARROW = body("M4.5 4.5V21.5Q4.8 23.2 6.2 22L10.5 18.3Q11.4 17.5 12.6 17.4L18.6 17Q20.4 16.7 19.2 15.4L6.3 4.1Q4.8 3 4.5 4.5z")
FIST = ("M8.2 15.2Q8.4 12.6 10.6 12.8Q11.6 10.8 13.6 11.4Q15.2 9.8 17 11.2Q19 10.4 20.2 12.2Q22.8 12 23.2 14.6L23.4 19Q23 26.4 16 26.4Q9 26.4 8.2 19.6z")
BEAM = "M16 10V25.4M13.2 27.2Q15.7 27.2 16 25.4Q16.3 27.2 18.8 27.2"
DOUBLE = body("M3.4 16L9.4 10.2V14H22.6V10.2L28.6 16L22.6 21.8V18H9.4V21.8z", 1.5)
SPLIT = body("M3.4 16L8.6 11V14.4H11V17.6H8.6V21zM28.6 16L23.4 11V14.4H21V17.6H23.4V21z", 1.4) + line("M16 6.5V25.5")
UP = body("M16 4.4L23 12.2H18.4V27H13.6V12.2H9z", 1.6)
LENS = (f'<circle cx="14" cy="14" r="8.4" fill="{NIGHT}" fill-opacity=".45"/>' + line("M20.6 20.6L26.6 26.6", 3) + line(oval(14, 14, 8.4, 8.4), 2.2))


def badge(symbol, edge="url(#t)"):
    return (ARROW + f'<circle cx="22.8" cy="23.2" r="7" fill="{OUTER}"/><circle cx="22.8" cy="23.2" r="6.2" fill="{NIGHT}" stroke="{edge}" stroke-width="1.7"/>'
            + f'<path d="{symbol}" fill="none" stroke="{FACE}" stroke-width="1.8" {ROUND}/>')


def small_cup(phase):
    return ARROW + f'<g transform="translate(13.6 13.6) scale(.62)">{cup(phase)}</g>'


# nama: (titik klik, gambar) atau (titik klik, daftar gambar bergerak)
SHAPES = {
    "default": ((3, 3), ARROW + rabbit(22.5, 24.3, 1.15)),
    "pointer": ((12, 2), body("M10.5 5.6Q10.6 3.4 12.4 3.4T14.4 5.6V12.6Q15.4 11.4 16.9 12T18.4 13.8Q19.6 12.8 21 13.6T22.2 15.4Q23.4 14.8 24.4 15.8T25 18.4Q25 27 17.4 27.2"
                              "Q12.4 27.3 10 23.6L6.2 18.2Q5 16.2 6.6 15.2T9.6 15.9L10.5 17z") + pads(17, 21.6, ((13.6, 18.6), (16.6, 17.4), (19.9, 18.3)))),
    "text": ((16, 18), line(BEAM) + rabbit(16, 8, 0.8)),
    "vertical-text": ((16, 16), turn(90, line("M13.2 6.8Q15.7 6.8 16 8.6Q16.3 6.8 18.8 6.8M16 8.6V23.4M13.2 25.2Q15.7 25.2 16 23.4Q16.3 25.2 18.8 25.2"))),
    "wait": ((15, 18), [cup(i / 8) for i in range(8)]),
    "progress": ((3, 3), [small_cup(i / 8) for i in range(8)]),
    "closedhand": ((16, 17), body(FIST) + pads(15.8, 20.8, ((12.2, 17.6), (15.6, 16.4), (19.2, 17.4)))),
    "openhand": ((16, 17), body(oval(16, 20.4, 6.6, 5.8) + oval(8, 14, 1.9, 3) + oval(13.2, 9, 1.9, 3.2) + oval(18.8, 9, 1.9, 3.2) + oval(24, 14, 1.9, 3), 1.6)
                 + pads(16, 21.4, ((12.6, 18.4), (16, 17.2), (19.4, 18.4)))),
    "not-allowed": ((16, 16), f'<circle cx="16" cy="16" r="11.6" fill="{OUTER}"/><circle cx="16" cy="16" r="10.6" fill="{NIGHT}"/>' + rabbit(16, 18.2, 1.05, True)
                    + f'<circle cx="16" cy="16" r="9.2" fill="none" stroke="{RED}" stroke-width="2.6"/><path d="M9.6 22.4L22.4 9.6" stroke="{RED}" stroke-width="2.6"/>'),
    "copy": ((3, 3), badge("M22.8 20.2V26.2M19.8 23.2H25.8", "#a6e3a1")),
    "alias": ((3, 3), badge("M20.2 25.8L25.2 20.8M21.4 20.6H25.4V24.6")),
    "help": ((3, 3), badge("M20.8 21.6Q20.9 19.8 22.8 19.8T24.8 21.5Q24.8 22.6 22.8 23.8M22.8 26.5V26.6")),
    "context-menu": ((3, 3), badge("M20.1 20.8H25.5M20.1 23.2H25.5M20.1 25.6H25.5")),
    "size_hor": ((16, 16), DOUBLE), "size_ver": ((16, 16), turn(90, DOUBLE)),
    "size_fdiag": ((16, 16), turn(45, DOUBLE)), "size_bdiag": ((16, 16), turn(-45, DOUBLE)),
    "col-resize": ((16, 16), SPLIT), "row-resize": ((16, 16), turn(90, SPLIT)),
    "fleur": ((16, 16), body("M16 3.4L20.4 8.2H17.7V14.3H23.8V11.6L28.6 16L23.8 20.4V17.7H17.7V23.8H20.4L16 28.6L11.6 23.8H14.3V17.7H8.2V20.4L3.4 16L8.2 11.6V14.3H14.3V8.2H11.6z", 1.4)),
    "up-arrow": ((16, 3), UP), "right-arrow": ((29, 16), turn(90, UP)), "down-arrow": ((16, 29), turn(180, UP)), "left-arrow": ((3, 16), turn(270, UP)),
    "right_ptr": ((29, 3), f'<g transform="translate(32 0) scale(-1 1)">{ARROW}</g>'),
    "crosshair": ((16, 16), line("M16 4V11.6M16 20.4V28M4 16H11.6M20.4 16H28", 2) + f'<circle cx="16" cy="16" r="2.4" fill="{OUTER}"/><circle cx="16" cy="16" r="1.4" fill="{PINK}"/>'),
    "cell": ((16, 16), body("M13.6 5.4H18.4V13.6H26.6V18.4H18.4V26.6H13.6V18.4H5.4V13.6H13.6z", 1.6)),
    "zoom-in": ((14, 14), LENS + line("M14 10.4V17.6M10.4 14H17.6", 1.8)), "zoom-out": ((14, 14), LENS + line("M10.4 14H17.6", 1.8)),
    "pencil": ((4, 28), body("M5 27L7 20L20.5 6.5Q22 5 23.5 6.5L25.5 8.5Q27 10 25.5 11.5L12 25z", 1.6) + f'<path d="M18.6 9.6L22.4 13.4" stroke="{PINK}" stroke-width="1.6" stroke-linecap="round"/>'),
    "color-picker": ((4, 28), body("M5 27L6.4 22L15.6 12.8L19.2 16.4L10 25.6z", 1.6) + body(oval(22.4, 9.6, 3.6, 3.6), 1.6) + line("M14.4 10.6L21.4 17.6", 2.4)),
    "x-cursor": ((16, 16), line("M8 8L24 24M24 8L8 24", 3, RED)),
}

SAME = {
    "default": "arrow left_ptr top_left_arrow size-bdiag size-fdiag size-hor size-ver wayland-cursor",
    "pointer": "hand1 hand2 pointing_hand 9d800788f1b08800ae810202380a0822 e29285e634086352946a0e7090d73106",
    "text": "ibeam xterm", "wait": "watch",
    "progress": "half-busy left_ptr_watch 00000000000000020006000e7e9ffc3f 08e8e1c95fe2fc01f976f1e063a24ccd 3ecb610c1bf2410f44200f48c40d3599",
    "closedhand": "grabbing move dnd-move dnd-none 4498f0e0c1937ffe01fd06f973665830 9081237383d90e509aa00f00170e968f fcf21c00b30f7e3f83fe0dfd12e71cff",
    "openhand": "grab",
    "not-allowed": "circle crossed_circle forbidden no-drop dnd-no-drop 03b6e0fcb3499374a867c041f52298f0",
    "copy": "dnd-copy 1081e37283d90000800003c07f3ef6bf 6407b0e94181790501fd1e167b474872 b66166c04f8c3109214a4fbd64a50fc8",
    "alias": "link 3085a0e285430894940527032f8b26df 640fb0e74195791501fd1ed57b41487f a2a266d0498c3104214a47bd64ab0fc8",
    "help": "left_ptr_help question_arrow whats_this 5c6cd98b3f3ebcb1f9c7f1c204630408 d9ce0ab605698f320427677b458ad60b",
    "size_hor": "e-resize w-resize ew-resize h_double_arrow sb_h_double_arrow left_side right_side",
    "size_ver": "n-resize s-resize ns-resize v_double_arrow sb_v_double_arrow top_side bottom_side 00008160000006810000408080010102",
    "size_fdiag": "nw-resize se-resize nwse-resize top_left_corner bottom_right_corner",
    "size_bdiag": "ne-resize sw-resize nesw-resize top_right_corner bottom_left_corner",
    "col-resize": "split_h", "row-resize": "split_v", "fleur": "size_all all-scroll", "crosshair": "cross tcross", "cell": "plus",
    "up-arrow": "center_ptr", "pencil": "draft", "x-cursor": "pirate",
}


def frames(name):
    pictures = SHAPES[name][1]
    pictures = pictures if isinstance(pictures, list) else [pictures]
    return [(f"{name}-{i:02}.svg" if len(pictures) > 1 else f"{name}.svg",
             f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">{DEFS}{picture}</svg>\n') for i, picture in enumerate(pictures, 1)]


def old_format(name):
    """Berkas XCursor untuk aplikasi yang belum membaca SVG: tiap ukuran digambar sendiri."""
    (x, y), images = SHAPES[name][0], []
    for size in (24, 36, 48):
        px = size * 32 // 24
        for file, _ in frames(name):
            png = subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), THEME / "cursors_scalable" / name / file], check=True, capture_output=True).stdout
            rgba = subprocess.run(["magick", "png:-", "-depth", "8", "RGBA:-"], input=png, check=True, capture_output=True).stdout
            argb = bytearray()
            for r, g, b, a in zip(*[iter(rgba)] * 4):
                argb += bytes((b * a // 255, g * a // 255, r * a // 255, a))
            head = struct.pack("<9I", 36, 0xFFFD0002, size, 1, px, px, round(x * px / 32), round(y * px / 32), 110)
            images.append((size, head + argb))
    position = 16 + 12 * len(images)
    toc = b""
    for size, data in images:
        toc += struct.pack("<3I", 0xFFFD0002, size, position)
        position += len(data)
    (THEME / "cursors" / name).write_bytes(struct.pack("<4s3I", b"Xcur", 16, 0x10000, len(images)) + toc + b"".join(data for _, data in images))


def draw():
    shutil.rmtree(THEME, ignore_errors=True)
    for name, ((x, y), _) in SHAPES.items():
        folder = THEME / "cursors_scalable" / name
        folder.mkdir(parents=True)
        pictures = frames(name)
        info = [{"filename": file, **({"delay": 110} if len(pictures) > 1 else {}), "hotspot_x": x, "hotspot_y": y, "nominal_size": 24} for file, _ in pictures]
        for file, svg in pictures:
            (folder / file).write_text(svg)
        (folder / "metadata.json").write_text(json.dumps(info, indent=1) + "\n")
    (THEME / "cursors").mkdir()
    with ThreadPoolExecutor() as pool:
        list(pool.map(old_format, SHAPES))
    for name, others in SAME.items():
        for other in others.split():
            for folder in ("cursors", "cursors_scalable"):
                (THEME / folder / other).symlink_to(name)
    (THEME / "index.theme").write_text("[Icon Theme]\nName=Kelinci Malam\nComment=Kursor Rabbit House: isi gelap, tepi biru ke merah muda\nInherits=breeze_cursors\n")


def sheet(out: Path):
    """Semua bentuk di latar gelap dan putih: besar, lalu ukuran sebenarnya."""
    work = out.with_suffix("")
    work.mkdir(parents=True, exist_ok=True)
    rows = []
    for back in ("#1e1e2e", "#ffffff"):
        big, small = [], []
        for name in SHAPES:
            svg = THEME / "cursors_scalable" / name / frames(name)[0][0]
            for px, group in ((96, big), (32, small)):
                png = work / f"{name}-{px}.png"
                subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), svg, "-o", png], check=True)
                group.append(png)
        for group, tile in ((big, "10x"), (small, "30x")):
            row = work / f"baris-{len(rows)}.png"
            subprocess.run(["magick", "montage", *group, "-background", back, "-tile", tile, "-geometry", "+16+12" if group is big else "+10+8", row], check=True)
            rows.append(row)
    subprocess.run(["magick", *rows, "-background", "#11111b", "-append", out], check=True)
    shutil.rmtree(work)


if __name__ == "__main__":
    draw()
    if sys.argv[1:]:
        sheet(Path(sys.argv[1]))
