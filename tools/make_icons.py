"""Draw the app icons in static/icons from the logo in index.html. Needs Pillow; run: python tools/make_icons.py"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "static" / "icons"
TOP, BOTTOM = (0xA7, 0x8B, 0xFA), (0x6D, 0x28, 0xD9)  # the logo's gradient, top left to bottom right
# Sound-wave bars on the logo's 32-unit grid: x, y from, y to
BARS = [(8, 13, 19), (12.5, 10, 22), (17, 7.5, 24.5), (21.5, 11, 21), (26, 14, 18)]
SS = 4  # draw 4x larger, then shrink, for smooth edges


def gradient(n):
    img = Image.new("RGB", (n, n))
    px = img.load()
    for y in range(n):
        for x in range(n):
            f = (x + y) / (2 * (n - 1))
            px[x, y] = tuple(round(a + (b - a) * f) for a, b in zip(TOP, BOTTOM))
    return img


def icon(size, rounded, art):
    """rounded: corner radius as in the logo (transparent outside); art: how much of the width the 32-unit logo spans."""
    n = size * SS
    img = gradient(n).convert("RGBA")
    if rounded:
        mask = Image.new("L", (n, n), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, n - 1, n - 1), radius=n * 9 / 32, fill=255)
        img.putalpha(mask)
    draw, unit = ImageDraw.Draw(img), n * art / 32
    off = (n - 32 * unit) / 2
    width = 2.4 * unit
    for x, y0, y1 in BARS:
        cx, a, b = off + x * unit, off + y0 * unit, off + y1 * unit
        # a bar with round caps, as stroke-linecap="round" draws it
        draw.rounded_rectangle((cx - width / 2, a - width / 2, cx + width / 2, b + width / 2), radius=width / 2, fill="white")
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    icon(192, True, 1).save(OUT / "icon-192.png", optimize=True)
    icon(512, True, 1).save(OUT / "icon-512.png", optimize=True)
    # Maskable: full-bleed background, the waves inside the central safe zone (launchers crop to any shape)
    icon(512, False, 0.62).save(OUT / "maskable-512.png", optimize=True)
    # iOS rounds the corners itself and turns transparency black, so this one is square and opaque
    icon(180, False, 0.8).convert("RGB").save(OUT / "apple-touch-icon.png", optimize=True)
    icon(32, True, 1).save(OUT / "favicon-32.png", optimize=True)
