"""Gambar penanda aplikasi di dock: bulat, tanpa garis tepi, dengan garis kecil di bawah.

python3 tools/gambar_dock.py > home/.local/share/plasma/desktoptheme/chino/widgets/tasks.svg
"""
R, IN = 9, 3  # sudut dan jarak ke tepi
M = 8                    # bagian tengah


def frame(name, x0, fill, opacity, bar=None, C=16, dim=1):
    SIZE = 2 * C + M
    out = []
    a, b = IN, SIZE - IN
    def piece(suffix, x, y, w, h, body):
        out.append(f'<g id="{name}-{suffix}" transform="translate({x0} 0)"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none"/>{body}</g>')
    f = f'class="{fill}" fill="currentColor" fill-opacity="{opacity}"'
    e = C + M
    def corner(cx, cy):  # cx, cy: 0 atau 1
        x, y = (a, C) if not cx else (b, e), None
        x0_, x1_ = x
        y0_, y1_ = (a, C) if not cy else (b, e)
        sweep = 1 if cx == cy else 0
        return f'<path {f} d="M{x0_} {y1_}V{y0_ + (R if not cy else -R)}A{R} {R} 0 0 {sweep} {x0_ + (R if not cx else -R)} {y0_}H{x1_}V{y1_}Z"/>'
    BH = 3; by = b - 2 - BH
    left = right = mid = ""
    if bar:
        g = f'class="{bar}" fill="currentColor" fill-opacity="{dim}"'
        s = C - 3
        left = f'<path {g} d="M{C} {by}H{s + 1.5}a1.5 1.5 0 0 0 0 3H{C}Z"/>'
        right = f'<path {g} d="M{e} {by}H{SIZE - s - 1.5}a1.5 1.5 0 0 1 0 3H{e}Z"/>'
        mid = f'<rect {g} x="{C}" y="{by}" width="{M}" height="{BH}"/>'
    piece("topleft", 0, 0, C, C, corner(0, 0)); piece("topright", e, 0, C, C, corner(1, 0))
    piece("bottomleft", 0, e, C, C, corner(0, 1) + left); piece("bottomright", e, e, C, C, corner(1, 1) + right)
    piece("top", C, 0, M, C, f'<rect {f} x="{C}" y="{a}" width="{M}" height="{C - a}"/>')
    piece("bottom", C, e, M, C, f'<rect {f} x="{C}" y="{e}" width="{M}" height="{b - e}"/>' + mid)
    piece("left", 0, C, C, M, f'<rect {f} x="{a}" y="{C}" width="{C - a}" height="{M}"/>')
    piece("right", e, C, C, M, f'<rect {f} x="{e}" y="{C}" width="{b - e}" height="{M}"/>')
    piece("center", C, C, M, M, f'<rect {f} x="{C}" y="{C}" width="{M}" height="{M}"/>')
    return "\n".join(out)
T, H, N = "ColorScheme-Text", "ColorScheme-Highlight", "ColorScheme-NeutralText"
states = [("normal", T, 0, T), ("minimized", T, 0, T), ("focus", T, .14, H), ("hover", T, .10, None), ("attention", N, .22, N), ("progress", H, .30, None)]
body = "\n".join(frame(n, i * 60, c, o, b, *((21, .6) if n in ("normal", "minimized") else ())) for i, (n, c, o, b) in enumerate(states))
hints = "".join(f'<rect id="normal-hint-{s}-margin" x="0" y="60" width="4" height="4" fill="none"/>' for s in ("left", "right", "top", "bottom"))
arrows = "".join(f'<g id="group-expander-{n}"><rect x="{400 + 20*i}" y="0" width="8" height="8" fill="none"/><circle class="{H}" fill="currentColor" cx="{404 + 20*i}" cy="4" r="2"/></g>' for i, n in enumerate(("top", "bottom", "left", "right")))
print(f'''<svg xmlns="http://www.w3.org/2000/svg" width="500" height="70" viewBox="0 0 500 70">
<style id="current-color-scheme" type="text/css">
.ColorScheme-Text {{ color: #cdd6f4; }}
.ColorScheme-Highlight {{ color: #74c7ec; }}
.ColorScheme-NeutralText {{ color: #fab387; }}
</style>
{body}
{hints}
{arrows}
</svg>''')
