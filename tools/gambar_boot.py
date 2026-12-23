#!/usr/bin/env python3
"""Gambar untuk animasi boot.

  tools/gambar_boot.py tema                 gambar ulang bagian tetap di repo (butuh rsvg-convert dan font Nunito)
  tools/gambar_boot.py awal BERKAS.bmp      gambar pertama, sebelum animasi mulai
  tools/gambar_boot.py latar BERKAS.raw     latar polos animasi, siap disalin ke /dev/fb0
  tools/gambar_boot.py menu FOLDER          gambar dan font untuk menu pilihan (butuh grub dan font Nunito)
  tools/gambar_boot.py tokoh KOLAM KELUAR   ubah gambar splash di laptop menjadi tokoh-0.png, tokoh-1.png, ...
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / "boot/usr/share/plymouth/themes/chino-rabbit-house"
TIPPY = ROOT / "home/.local/share/plasma/look-and-feel/Chino-Rabbit-House/contents/splash/images/tippy.svg"
FONTS = Path("/usr/share/fonts/ttf-nunito")
LINES = ["Membuka pintu Rabbit House…", "Menggiling biji kopi…", "Menyeduh pelan-pelan…", "Membangunkan Tippy…", "Menata meja…", "Selamat datang", "Sampai jumpa…"]
R = 128  # jari-jari lencana, sama dengan Splash.qml
WIDTH, HEIGHT, PICTURE = 2 * R, 2 * R + 90, 332


def svg(name: str, width: int, height: int, body: str) -> None:
    text = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}">{body}</svg>'
    subprocess.run(["rsvg-convert", "-o", THEME / f"{name}.png"], input=text.encode(), check=True)


def text(name: str, words: str, font: str, size: int, colour: str) -> None:
    subprocess.run(["magick", "-background", "none", "-fill", colour, "-font", FONTS / f"Nunito-{font}.ttf", "-pointsize", str(size),
                    f"label:{words}", f"PNG32:{THEME / name}.png"], check=True)


def theme() -> None:
    for old in THEME.glob("*.png"):
        old.unlink()
    svg("lencana", WIDTH, WIDTH, '<defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#c9ecff"/><stop offset=".55" stop-color="#8fb7f7"/>'
        f'<stop offset="1" stop-color="#8e7fe0"/></linearGradient></defs><circle cx="{R}" cy="{R}" r="{R}" fill="url(#g)"/>')
    # Plymouth memutar gambar pada titik tengahnya, jadi pangkal telinga ada di tengah kanvas.
    svg("telinga", 320, 320, '<rect x="130" y="10" width="60" height="150" rx="30" fill="#f4f3ff"/><rect x="146" y="28" width="28" height="116" rx="14" fill="#f5a9cb"/>')
    for i, colour in enumerate(("#74c7ec", "#b4befe", "#f5a9cb", "#74a8f5")):
        r = (230, 300, 260, 200)[i]
        svg(f"cahaya-{i}", 2 * r, 2 * r, f'<defs><radialGradient id="g"><stop stop-color="{colour}" stop-opacity=".26"/><stop offset="1" stop-color="{colour}" stop-opacity="0"/>'
            f'</radialGradient></defs><circle cx="{r}" cy="{r}" r="{r}" fill="url(#g)"/>')
    svg("bintang", 5, 5, '<circle cx="2.5" cy="2.5" r="2.2" fill="#e6e9ff"/>')
    for i, colour in enumerate(("#b4befe", "#f5c2e7")):
        svg(f"kelopak-{i}", 26, 26, f'<path d="M4 8h13a5 5 0 0 1 0 10H9a5 5 0 0 1-5-5z" fill="{colour}"/>')
    r = R + 16
    svg("jalur", 2 * r + 10, r + 60, f'<path d="M{r + 5 - .9848 * r} {30 - .1736 * r + 0}A{r} {r} 0 1 0 {r + 5 + .9848 * r} {30 - .1736 * r}" fill="none" stroke="#4a4a78" stroke-width="9" stroke-linecap="round"/>')
    svg("titik", 9, 9, '<circle cx="4.5" cy="4.5" r="4.5" fill="#74c7ec"/>')
    svg("tippy", 60, 60, f'<image x="6" y="6" width="48" height="48" xlink:href="data:image/svg+xml;base64,{__import__("base64").b64encode(TIPPY.read_bytes()).decode()}"/>')
    svg("tippy-besar", WIDTH, HEIGHT, f'<image x="28" y="112" width="200" height="200" xlink:href="data:image/svg+xml;base64,{__import__("base64").b64encode(TIPPY.read_bytes()).decode()}"/>')
    for i, letter in enumerate("Rabbit House"):
        text(f"huruf-{i}", "\u00a0" if letter == " " else letter, "ExtraBold", 38, "#f4f3ff")
    for i, line in enumerate(LINES):
        text(f"pesan-{i}", line, "SemiBold", 18, "#c5ccff")


def pictures(pool: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("tokoh-*.png"):
        old.unlink()
    mask = f"path 'M0,0 H{WIDTH} V{HEIGHT - R} A{R},{R} 0 0 1 0,{HEIGHT - R} Z'"
    number = 0
    for source in sorted(pool.glob("*.webp")):
        r = subprocess.run(["magick", source, "-resize", f"x{PICTURE}", "-background", "none", "-gravity", "South", "-geometry", "+0-4", "-size", f"{WIDTH}x{HEIGHT}", "xc:none",
                            "+swap", "-composite", "(", "-size", f"{WIDTH}x{HEIGHT}", "xc:none", "-fill", "white", "-draw", mask, ")", "-gravity", "NorthWest", "-geometry", "+0+0",
                            "-compose", "DstIn", "-composite", "-strip", f"PNG32:{out / f'tokoh-{number}.png'}"], capture_output=True, text=True)
        if r.returncode:
            (out / f"tokoh-{number}.png").unlink(missing_ok=True)
            print(f"dilewati, bukan gambar: {source.name}", file=sys.stderr)
            continue
        number += 1
    print(f"{number} gambar")


def first_frame(out: Path) -> None:
    subprocess.run(["magick", "-size", "420x420", "xc:#1f2145", THEME / "lencana.png", "-gravity", "Center", "-composite", THEME / "tippy-besar.png",
                    "-geometry", "+0-45", "-composite", "-type", "TrueColor", f"BMP3:{out}"], check=True)


def backdrop() -> list:
    """Sama dengan latar di chino-rabbit-house.script: gradasi dan empat cahaya."""
    w, h = 1920, 1200
    glows = []
    for i, (x, y) in enumerate(((0.16, 0.22), (0.84, 0.30), (0.72, 0.86), (0.24, 0.84))):
        r = (230, 300, 260, 200)[i]
        glows += [THEME / f"cahaya-{i}.png", "-geometry", f"{int(w * x - r):+d}{int(h * y - r):+d}", "-composite"]
    return ["magick", "-size", f"{w}x{h}", "gradient:#141427-#3a2f5c", *glows, "-alpha", "opaque", "-depth", "8"]


def background(out: Path) -> None:
    subprocess.run([*backdrop(), f"BGRA:{out}"], check=True)


def box(out: Path, name: str, colour: str, r: int) -> None:
    """Kotak bersudut bulat dalam sembilan potong: GRUB mengulur bagian tengahnya."""
    size = 2 * r + 8
    pieces = {"nw": (r, r, 0, 0), "n": (8, r, r, 0), "ne": (r, r, r + 8, 0), "w": (r, 8, 0, r), "c": (8, 8, r, r), "e": (r, 8, r + 8, r),
              "sw": (r, r, 0, r + 8), "s": (8, r, r, r + 8), "se": (r, r, r + 8, r + 8)}
    for piece, (w, h, x, y) in pieces.items():
        subprocess.run(["magick", "-size", f"{size}x{size}", "xc:none", "-fill", colour, "-draw", f"roundrectangle 0,0 {size - 1},{size - 1} {r},{r}",
                        "-crop", f"{w}x{h}+{x}+{y}", "+repage", "-strip", f"PNG32:{out / f'{name}_{piece}.png'}"], check=True)


def menu(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run([*backdrop(), "-strip", f"PNG24:{out / 'polos.png'}"], check=True)
    subprocess.run(["magick", out / "polos.png", "-gravity", "North", THEME / "lencana.png", "-geometry", "+0+170", "-composite", THEME / "tippy-besar.png", "-geometry", "+0+80", "-composite",
                    "-font", FONTS / "Nunito-ExtraBold.ttf", "-pointsize", "54", "-fill", "#f4f3ff", "-annotate", "+0+470", "Rabbit House", "-strip", f"PNG24:{out / 'latar.png'}"], check=True)
    box(out, "panel", "#ffffff0d", 24)
    box(out, "pilih", "#b4befe40", 12)
    for name, weight, size in (("menu", "Bold", 28), ("kecil", "SemiBold", 20)):
        subprocess.run(["grub-mkfont", "-s", str(size), "-r", "0x20-0x7e", "-n", "Nunito", "-o", out / f"{name}.pf2", FONTS / f"Nunito-{weight}.ttf"], check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["tema"]:
        theme()
    elif len(sys.argv) == 3 and sys.argv[1] == "awal":
        first_frame(Path(sys.argv[2]))
    elif len(sys.argv) == 3 and sys.argv[1] == "latar":
        background(Path(sys.argv[2]))
    elif len(sys.argv) == 3 and sys.argv[1] == "menu":
        menu(Path(sys.argv[2]))
    elif len(sys.argv) == 4 and sys.argv[1] == "tokoh":
        pictures(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        sys.exit(__doc__)
