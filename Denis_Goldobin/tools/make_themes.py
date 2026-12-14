"""Background images for the 14 themes of the desk CO2 display.

Each theme gets two 480x320 pictures: normal.raw (weather strip) and game.raw
(game stats strip). They hold only the static art: frames, panels, texture.
The firmware draws the GIF, the readings and all text on top.

Run:   python tools/make_themes.py [theme ...]      (no names = all 14)
       python tools/make_themes.py --preview ds     (also write PNG previews)
Needs: Python 3.9+, Pillow, numpy. Fonts are in tools/fonts/ next to this file.
Output: <repo>/sd_card/themes/<theme>/{normal,game}.raw
        (big-endian RGB565, 307,200 bytes each); previews in <repo>/previews/.
Copy the whole "themes" folder to the root of the SD card (/themes/...).

Panels (match the firmware): GIF frame 6,6 228x144 (GIF box 12,12 216x132),
band 6,150 228x30, air card 242,6 232x172, strip 6,186 468x128.
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
FONTS = HERE / "fonts"
REPO = HERE.parent
OUT = REPO / "sd_card" / "themes"
PREVIEWS = REPO / "previews"

W, H, S = 480, 320, 3  # screen size; everything is drawn at 3x, then scaled down
YY, XX = np.mgrid[0:H * S, 0:W * S] / S  # pixel coordinates (in screen pixels) of the 3x canvas


# =====================================================================
# Drawing helpers
# =====================================================================
_fonts = {}


def font(name, size):
    if (name, size) not in _fonts:
        # basic layout: same text pixels on every PC (Linux Pillow may use Raqm otherwise)
        _fonts[name, size] = ImageFont.truetype(str(FONTS / name), int(size * S),
                                                layout_engine=ImageFont.Layout.BASIC)
    return _fonts[name, size]


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def grad(stops, t):
    """Colour gradient: stops = [(pos, (r, g, b)), ...], t = array of positions 0..1."""
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,), np.float32)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        m = (t >= p0) & (t <= p1)
        f = ((t - p0) / max(p1 - p0, 1e-6))[m][:, None]
        out[m] = np.array(c0) * (1 - f) + np.array(c1) * f
    return Image.fromarray(out.astype(np.uint8))


def M(arr):
    """Array of 0..1 -> mask image."""
    return Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))


class Art:
    """A 3x supersampled canvas. Shapes are drawn into 'L' masks, then filled."""

    def __init__(self, bg=(0, 0, 0)):
        self.im = Image.new("RGB", (W * S, H * S), bg)

    def mask(self):
        return Image.new("L", self.im.size, 0)

    def rr(self, x, y, w, h, r, m=None):  # rounded rectangle
        m = m or self.mask()
        if w * S < 1 or h * S < 1:
            return m
        r = min(r, w / 2, h / 2)
        ImageDraw.Draw(m).rounded_rectangle([x * S, y * S, (x + w) * S - 1, (y + h) * S - 1], r * S, fill=255)
        return m

    def ell(self, cx, cy, r, m=None):  # circle
        m = m or self.mask()
        ImageDraw.Draw(m).ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=255)
        return m

    def tmask(self, s, x, y, f, anchor="ls"):  # text
        m = self.mask()
        ImageDraw.Draw(m).text((x * S, y * S), s, font=f, fill=255, anchor=anchor)
        return m

    def tw(self, s, f):  # text width in screen pixels
        return ImageDraw.Draw(self.im).textlength(s, font=f) / S

    def fill(self, m, col, alpha=1.0):
        if alpha < 1:
            m = m.point(lambda v: int(v * alpha))
        self.im.paste(Image.new("RGB", self.im.size, col), (0, 0), m)

    def fill_img(self, m, img):
        self.im.paste(img, (0, 0), m)

    def shadow(self, m, col, dx, dy, blur, alpha=1.0):
        sm = ImageChops.offset(m, int(dx * S), int(dy * S)).filter(ImageFilter.GaussianBlur(blur * S))
        self.fill(sm, col, alpha)

    def glow(self, m, col, blur, alpha=1.0):  # additive light
        g = m.filter(ImageFilter.GaussianBlur(blur * S))
        if alpha != 1:
            g = g.point(lambda v: min(255, int(v * alpha)))
        layer = Image.new("RGB", self.im.size, col)
        self.im = ImageChops.add(self.im, Image.composite(layer, Image.new("RGB", self.im.size), g))

    def vgrad(self, m, top, bot, y0, y1):  # vertical gradient inside a mask
        g = Image.new("RGB", (1, 256))
        for i in range(256):
            g.putpixel((0, i), mix(top, bot, i / 255))
        g = g.resize((W * S, int((y1 - y0) * S)), Image.BILINEAR)
        full = Image.new("RGB", self.im.size, bot)
        full.paste(Image.new("RGB", (W * S, int(y0 * S)), top), (0, 0))
        full.paste(g, (0, int(y0 * S)))
        self.im.paste(full, (0, 0), m)

    def rect(self, x, y, w, h, col):
        ImageDraw.Draw(self.im).rectangle([x * S, y * S, (x + w) * S - 1, (y + h) * S - 1], fill=col)

    def line(self, pts, col, width=1.0, m=None):
        target = m if m is not None else self.im
        ImageDraw.Draw(target).line([(a * S, b * S) for a, b in pts], fill=255 if m is not None else col,
                                    width=max(1, int(width * S)), joint="curve")
        return m

    def done(self):
        return dither565(self.im.resize((W, H), Image.LANCZOS))


def poly_mask(a, pts):
    m = a.mask()
    ImageDraw.Draw(m).polygon([(x * S, y * S) for x, y in pts], fill=255)
    return m


BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.5


def dither565(img):
    """Ordered (Bayer) dither down to the panel's 5-6-5 bits, so gradients don't band."""
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    t = np.tile(BAYER, (a.shape[0] // 4 + 1, a.shape[1] // 4 + 1))[:a.shape[0], :a.shape[1]]
    out = np.empty_like(a)
    for c, bits in ((0, 5), (1, 6), (2, 5)):
        step = 255 / (2 ** bits - 1)
        out[..., c] = np.clip(np.round(a[..., c] / step + t), 0, 2 ** bits - 1) * step
    return Image.fromarray(out.astype(np.uint8))


def save(img, theme, mode, preview=False):
    """Write <theme>/<mode>.raw as big-endian RGB565."""
    d = OUT / theme
    d.mkdir(parents=True, exist_ok=True)
    a = np.asarray(img.convert("RGB")).astype(np.uint16)
    v = ((a[..., 0] >> 3) << 11) | ((a[..., 1] >> 2) << 5) | (a[..., 2] >> 3)
    (d / f"{mode}.raw").write_bytes(v.astype(">u2").tobytes())
    if preview:
        PREVIEWS.mkdir(exist_ok=True)
        img.save(PREVIEWS / f"theme_{theme}_{mode}.png")
    print(f"{theme}/{mode}.raw")


# =====================================================================
# Shared layout
# =====================================================================
GIFF, BAND, AIR, STRIP = (6, 6, 228, 144), (6, 150, 228, 30), (242, 6, 232, 172), (6, 186, 468, 128)
PANELS = (GIFF, BAND, AIR, STRIP)
COLS = [48 + i * 77 for i in range(6)]  # weather columns (view 0)


def black_gif(a, x=12, y=12, w=216, h=132):
    a.rect(x, y, w, h, (0, 0, 0))


def ring(a, m, w):
    return ImageChops.subtract(m, m.filter(ImageFilter.MinFilter(int(w * S) * 2 + 1)))


def panels(a, r, col, alpha=1.0, border=None, bw=1.0, shadow=None, which=PANELS):
    for x, y, w, h in which:
        m = a.rr(x, y, w, h, r)
        if shadow:
            a.shadow(m, *shadow)
        a.fill(m, col, alpha)
        if border:
            a.fill(ring(a, m, bw), border)


# ---------------- Death Stranding ----------------
def ds(game):
    a = Art((9, 12, 15))
    f = np.sin(XX / 37) + np.cos(YY / 29) + .6 * np.sin((XX + YY) / 23) + .4 * np.cos((XX - 2 * YY) / 41)
    a.fill(M((np.abs(((f * 3) % 1) - .5) > .47) * 1.0), (21, 28, 33))
    for x, y, w, h in PANELS:  # corner dashes, like the game's menus
        for px in (x, x + w - 6):
            for py in (y, y + h - 1.5):
                a.rect(px, py, 6, 1.5, (228, 232, 234))
    a.rect(246, 10, 224, 8, (38, 104, 170)); a.rect(246, 10, 224, 1, (70, 140, 210))  # slim header bars
    a.rect(10, 190, 460, 4, (38, 104, 170))
    black_gif(a)
    return a.done()


# ---------------- Disco Elysium ----------------
def disco(game):
    rng = np.random.default_rng(7)
    base = np.array([[34, 44, 46], [58, 50, 40], [26, 30, 34]], dtype=np.float32)
    low = rng.random((12, 18, 3))
    img = base[(low[..., 0] * 3).astype(int)] * (0.8 + 0.4 * low[..., 1:2])
    a = Art()
    a.im = Image.fromarray(img.astype(np.uint8)).resize((W * S, H * S), Image.BICUBIC).filter(ImageFilter.GaussianBlur(10 * S))
    for _ in range(70):
        x, y, l, ang = rng.random() * W, rng.random() * H, 20 + rng.random() * 60, rng.random() * .6 - .3
        m = a.line([(x, y), (x + l * math.cos(ang), y + l * math.sin(ang))], None, 3 + rng.random() * 5, a.mask())
        a.fill(m.filter(ImageFilter.GaussianBlur(1.5 * S)), tuple(int(v) for v in base[rng.integers(3)] * (0.7 + rng.random() * .7)), .5)
    panels(a, 0, (10, 10, 10), .88)
    for x, y, col in ((248, 12, (92, 168, 232)), (12, 192, (226, 82, 110))):  # skill-colour stripes
        a.rect(x, y, 3, 18, col)
    black_gif(a)
    return a.done()


# ---------------- Nothing ----------------
def nothing(game):
    a = Art((0, 0, 0))
    panels(a, 16, (17, 17, 17))
    black_gif(a)
    return a.done()


# ---------------- Acidwave ----------------
def acidwave(game):
    G, P = (200, 255, 0), (255, 46, 136)
    a = Art((5, 5, 7))
    m = a.mask()
    for k in range(34):
        y0 = k * 10
        a.line([(x, y0 + 9 * math.sin(x / 31 + k * .5) * math.cos(k / 6 + x / 140)) for x in range(-4, W + 6, 3)], None, .55, m)
    a.fill(m, (60, 90, 0), .7)
    blob = np.exp(-(((XX - 455) / 70) ** 2 + ((YY - 300) / 55) ** 2)) + np.exp(-(((XX - 250) / 60) ** 2 + ((YY - 10) / 40) ** 2)) * .7
    a.glow(M(blob), P, 4, .7)
    panels(a, 0, (4, 4, 6), .7, which=(BAND, AIR, STRIP))
    a.rect(16, 16, 216, 132, P)  # pink offset behind the GIF
    black_gif(a)
    for x, y in ((10, 10), (230, 10), (10, 146), (230, 146)):
        a.rect(x, y, 4, 4, G)
    for x, y, w, h in (BAND, AIR, STRIP):
        a.rect(x, y, w, 1, G); a.rect(x, y, 40, 3, P)
    return a.done()


# ---------------- Y2K ----------------
def y2k(game):
    a = Art()
    a.im = grad([(0, (238, 244, 252)), (.6, (206, 220, 240)), (1, (176, 196, 228))], YY / H)
    for cx, cy, r in ((448, 300, 62), (30, 312, 40), (470, 8, 26)):
        d = np.sqrt((XX - cx) ** 2 + (YY - cy) ** 2)
        chrome = grad([(0, (255, 255, 255)), (.35, (150, 165, 200)), (.55, (240, 245, 255)), (.8, (110, 130, 175)), (1, (220, 228, 245))], (YY - cy + r) / (2 * r) + .25 * (XX - cx) / r)
        a.fill_img(M((d < r) * 1.0), chrome)

    def bubble(x, y, w, h, r):
        mk = a.rr(x, y, w, h, r)
        a.shadow(mk, (80, 100, 160), 0, 3, 5, .35)
        a.vgrad(mk, (255, 255, 255), (214, 226, 246), y, y + h)
        a.fill(ImageChops.multiply(mk, a.rr(x + 4, y + 2, w - 8, h * .42, r)), (255, 255, 255), .6)
        a.fill(ring(a, mk, 1), (150, 170, 210))

    bz = a.rr(6, 6, 228, 144, 22)
    a.shadow(bz, (70, 90, 150), 0, 4, 6, .4)
    a.vgrad(bz, (250, 252, 255), (150, 165, 200), 6, 150)
    a.fill(a.rr(12, 12, 216, 132, 14), (0, 0, 0))
    bubble(6, 152, 228, 28, 14)
    bubble(242, 6, 232, 172, 22)
    bubble(6, 186, 468, 128, 26)
    for sx, sy, s in ((476, 182, 4), (238, 4, 4)):
        a.fill(poly_mask(a, [(sx, sy - s), (sx + s * .2, sy - s * .2), (sx + s, sy), (sx + s * .2, sy + s * .2), (sx, sy + s), (sx - s * .2, sy + s * .2), (sx - s, sy), (sx - s * .2, sy - s * .2)]), (255, 255, 255))
    return a.done()


# ---------------- K-design ----------------
def kdesign(game):
    a = Art((255, 247, 240))
    for x, y, r, c in ((474, 182, 4, (140, 190, 255)), (6, 316, 4, (130, 210, 180))):
        a.fill(a.ell(x, y, r), c)
    for (x, y, w, h), col in zip(PANELS, ((255, 233, 240), (255, 240, 246), (255, 255, 255), (255, 255, 255))):
        mk = a.rr(x, y, w, h, 16)
        a.shadow(mk, (240, 200, 196), 0, 4, 6, .8)
        a.fill(mk, col)
    a.fill(a.rr(12, 12, 216, 132, 10), (0, 0, 0))
    s = 8  # star sticker
    a.fill(poly_mask(a, [(226 + s * math.cos(math.radians(90 + i * 36)) * (1 if i % 2 == 0 else .48), 14 - s * math.sin(math.radians(90 + i * 36)) * (1 if i % 2 == 0 else .48)) for i in range(10)]), (255, 206, 110))
    if not game:
        tiles = [(255, 241, 222), (255, 236, 242), (236, 236, 255), (230, 236, 252), (236, 242, 248), (226, 240, 255)]
        for cx, col in zip(COLS, tiles):
            a.fill(a.rr(cx - 34, 210, 68, 98, 14), col)
    return a.done()


# ---------------- Dreamscape ----------------
def dreamscape(game):
    a = Art()
    a.im = grad([(0, (46, 40, 100)), (.4, (128, 98, 178)), (.75, (236, 160, 178)), (1, (255, 214, 182))], YY / H)
    rng = np.random.default_rng(11)
    for _ in range(90):
        x, y = rng.random() * W, rng.random() * 150
        a.fill(a.ell(x, y, .3 + rng.random() * .7), (255, 255, 255), .4 + rng.random() * .6)
    m = a.mask()
    for cx, cy, s in ((60, 250, 1.3), (200, 300, 1.6), (380, 270, 1.4), (470, 230, 1), (300, 200, .8)):
        for dx, dy, r in ((-30, 6, 22), (0, -8, 30), (32, 4, 24), (60, 10, 16), (-55, 12, 14)):
            a.ell(cx + dx * s, cy + dy * s, r * s, m)
    a.fill(m.filter(ImageFilter.GaussianBlur(6 * S)), (255, 236, 244), .55)
    a.glow(a.ell(458, 28, 12), (255, 220, 200), 12, .45)
    a.fill(ImageChops.subtract(a.ell(458, 28, 12), a.ell(463, 24, 10.5)), (255, 244, 226))
    for (x, y, w, h), tint, ta in zip(PANELS, ((255, 255, 255), (60, 40, 110), (60, 40, 110), (60, 40, 110)), (.16, .38, .3, .42)):
        mk = a.rr(x, y, w, h, 16)
        a.fill_img(mk, a.im.filter(ImageFilter.GaussianBlur(8 * S)))
        a.fill(mk, tint, ta)
        a.fill(ring(a, mk, 1), (255, 255, 255), .45)
    a.fill(a.rr(12, 12, 216, 132, 12), (0, 0, 0))
    return a.done()


# ---------------- Halftone ----------------
def halftone(game):
    INK, PAPER, MAG, CYA = (24, 22, 26), (246, 238, 220), (226, 40, 120), (0, 160, 220)
    a = Art(PAPER)

    def dots(col, pitch, angle, rmax, field, alpha=1):
        m = Image.new("L", (W * S, H * S), 0)
        d = ImageDraw.Draw(m)
        ca, sa = math.cos(angle), math.sin(angle)
        for i in range(-60, 120):
            for j in range(-60, 120):
                x, y = (i * ca - j * sa) * pitch, (i * sa + j * ca) * pitch
                if 0 <= x < W and 0 <= y < H:
                    r = rmax * field(x, y)
                    if r > .25:
                        d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=255)
        a.fill(m, col, alpha)

    dots(CYA, 6, .26, 2.4, lambda x, y: max(0, 1 - math.hypot(x - 480, y) / 200), .8)
    dots(MAG, 6, .79, 2.4, lambda x, y: max(0, 1 - math.hypot(x, y - 320) / 220), .8)
    for x, y, w, h in PANELS:
        a.rect(x, y, w, h, INK)
        a.rect(x + 2, y + 2, w - 4, h - 4, PAPER)
    a.rect(9, 9, 222, 138, INK)
    return a.done()


# ---------------- Hyperbloom ----------------
def hyperbloom(game):
    PK, OR, VI = (255, 90, 170), (255, 160, 70), (170, 90, 255)
    a = Art((22, 8, 40))
    for cx, cy, r, col, rot in ((40, 300, 80, PK, .2), (450, 30, 70, OR, .5), (300, 320, 60, VI, 0), (200, 0, 50, (255, 120, 210), .3)):
        pet = a.mask()
        for k in range(7):
            t = rot + k * 2 * math.pi / 7
            a.ell(cx + r * .42 * math.cos(t), cy + r * .42 * math.sin(t), r * .36, pet)
        a.glow(pet, col, 12, 1.0)
        a.fill(pet, col, .35)
        a.glow(a.ell(cx, cy, r * .16), (255, 240, 200), 6, 1)
    edge = grad([(0, PK), (.5, OR), (1, VI)], XX / W)
    for x, y, w, h in PANELS:
        mk = a.rr(x, y, w, h, 14)
        a.fill_img(mk, a.im.filter(ImageFilter.GaussianBlur(10 * S)))
        a.fill(mk, (20, 6, 36), .6)
        a.fill_img(ring(a, mk, 1), edge)
    a.fill(a.rr(12, 12, 216, 132, 10), (0, 0, 0))
    return a.done()


# ---------------- Neo swiss ----------------
def swiss(game):
    a = Art((250, 250, 247))
    for k in range(13):
        a.rect(6 + k * 39, 0, .4, H, (228, 228, 224))
    a.rect(242, 6, 232, 1.4, (12, 12, 12))
    a.rect(6, 150, 228, 1.4, (12, 12, 12))
    a.rect(6, 186, 468, 1.4, (12, 12, 12))
    a.rect(242, 10, 6, 20, (226, 0, 18))  # red marker by the first label
    black_gif(a)
    return a.done()


# ---------------- Vector surreal ----------------
def surreal(game):
    INK, TEAL, ORG, CREAM = (40, 42, 60), (30, 120, 125), (236, 110, 60), (250, 242, 226)
    a = Art()
    a.im = grad([(0, (168, 210, 204)), (.55, (242, 226, 198)), (1, (236, 200, 168))], YY / H)
    a.fill(a.ell(400, 120, 70), ORG)
    for x, y, w, h in PANELS:
        mk = a.rr(x, y, w, h, 4)
        a.shadow(mk, INK, 5, 5, 0, .9)
        a.fill(mk, CREAM, .93)
        a.fill(ring(a, mk, 1.2), INK)
    a.fill(ImageChops.multiply(a.rr(242, 6, 232, 172, 4), a.ell(452, 150, 44)), ORG, .14)  # the sun through the card
    black_gif(a)
    return a.done()


# ---------------- Thermal ----------------
def thermal(game):
    STOPS = [(0, (10, 4, 28)), (.25, (70, 14, 110)), (.5, (170, 30, 100)), (.7, (235, 90, 40)), (.88, (252, 190, 40)), (1, (255, 250, 200))]
    a = Art()
    rng = np.random.default_rng(9)
    f = np.zeros((H * S, W * S), np.float32)
    for _ in range(10):
        cx, cy, r = rng.random() * W, rng.random() * H, 30 + rng.random() * 80
        f += np.exp(-(((XX - cx) ** 2 + (YY - cy) ** 2) / (2 * r * r))) * (.4 + rng.random() * .7)
    f /= f.max()
    a.im = Image.fromarray((np.asarray(grad(STOPS, f)).astype(np.float32) * .42).astype(np.uint8))
    a.fill(M((np.abs(((f * 10) % 1) - .5) > .47) * .5), (255, 200, 150), .3)
    panels(a, 3, (6, 2, 14), .72, which=(BAND, AIR, STRIP))
    black_gif(a)
    m = a.mask()
    for x, y, sx, sy in ((8, 8, 1, 1), (232, 8, -1, 1), (8, 148, 1, -1), (232, 148, -1, -1)):
        a.line([(x, y + sy * 12), (x, y), (x + sx * 12, y)], None, 1.2, m)
    a.fill(m, (245, 240, 236))
    a.fill_img(a.rr(236, 14, 3, 128, 1.5), grad(STOPS, 1 - (YY - 14) / 128))
    return a.done()


# ---------------- Vaporwave ----------------
def vaporwave(game):
    PK, CY, WH, SIL = (255, 113, 206), (1, 236, 255), (255, 240, 255), (198, 198, 214)
    a = Art()
    a.im = grad([(0, (20, 6, 50)), (.45, (100, 30, 130)), (.62, (255, 120, 180)), (.6201, (18, 4, 40)), (1, (6, 0, 18))], YY / H)
    hz = H * .62
    up = hz - YY
    gap = (up < 40) & ((up % 9) < (4 - up / 11))
    disc = ((XX - 360) ** 2 + (YY - hz) ** 2 < 66 ** 2) & (YY < hz) & ~gap
    a.fill_img(M(disc * 1.0), grad([(0, (255, 240, 120)), (1, (255, 60, 150))], (YY - (hz - 66)) / 66))
    m = a.mask()
    for k in range(1, 12):
        y = hz + (H - hz) * (k / 11) ** 1.8
        a.line([(0, y), (W, y)], None, .7, m)
    for k in range(-14, 15):
        a.line([(240 + k * 9, hz), (240 + k * 70, H)], None, .7, m)
    a.glow(m, CY, 1.5, .7); a.fill(m, CY)

    def win(x, y, w, h, title):
        a.rect(x, y, w, h, SIL)
        a.rect(x, y, w, 1, WH); a.rect(x, y, 1, h, WH); a.rect(x + w - 1, y, 1, h, (90, 90, 110)); a.rect(x, y + h - 1, w, 1, (90, 90, 110))
        if title:
            a.vgrad(a.rr(x + 2, y + 2, w - 4, 13, 0), (130, 20, 150), PK, y, y + 15)
            a.fill(a.tmask(title, x + 6, y + 12, font("VT323-Regular.ttf", 12)), WH)
            a.rect(x + w - 14, y + 4, 10, 9, SIL)
            a.rect(x + 3, y + 17, w - 6, h - 20, (16, 4, 34))
        else:
            a.rect(x + 3, y + 3, w - 6, h - 6, (16, 4, 34))

    win(6, 6, 228, 144, "MEDIA.EXE")
    win(6, 150, 228, 30, None)
    win(242, 6, 232, 172, None)
    win(6, 186, 468, 128, None)
    a.rect(9, 23, 222, 124, (0, 0, 0))
    return a.done()


# ---------------- ASCII ----------------
def ascii_(game):
    G, D = (70, 255, 120), (30, 120, 56)
    a = Art((0, 4, 0))
    f = font("ShareTechMono-Regular.ttf", 10)
    cw = a.tw("-", f)

    def box(x, y, w, h, title=""):
        cols = int(w / cw)
        rows = int(h / 11)
        m = a.mask()
        d = ImageDraw.Draw(m)
        top = "+" + ("-[ " + title + " ]" if title else "") + "-" * (cols - 2 - (len(title) + 5 if title else 0)) + "+"
        d.text((x * S, (y + 4) * S), top, font=f, fill=255, anchor="lm")
        d.text((x * S, (y + h - 4) * S), "+" + "-" * (cols - 2) + "+", font=f, fill=255, anchor="lm")
        for r in range(1, rows - 1):
            d.text((x * S, (y + 4 + r * 11) * S), "|", font=f, fill=255, anchor="lm")
            d.text(((x + (cols - 1) * cw) * S, (y + 4 + r * 11) * S), "|", font=f, fill=255, anchor="lm")
        a.fill(m, D)

    box(6, 6, 228, 144, "media")
    box(6, 150, 228, 30)
    box(242, 6, 232, 172, "air")
    box(6, 186, 468, 128, "game" if game else "weather")
    a.rect(16, 24, 208, 120, (0, 0, 0))
    a.fill(Image.fromarray(((YY % 2 < 1) * 40).astype(np.uint8)), (0, 0, 0))  # scanlines
    return a.done()


THEMES = {"ds": ds, "disco": disco, "nothing": nothing, "acidwave": acidwave, "y2k": y2k, "kdesign": kdesign, "dreamscape": dreamscape,
          "halftone": halftone, "hyperbloom": hyperbloom, "swiss": swiss, "surreal": surreal, "thermal": thermal,
          "vaporwave": vaporwave, "ascii": ascii_}

if __name__ == "__main__":
    args = sys.argv[1:]
    preview = "--preview" in args
    names = [n for n in args if n != "--preview"] or list(THEMES)
    for n in names:
        if n not in THEMES:
            sys.exit(f"unknown theme '{n}'; choose from: {', '.join(THEMES)}")
    for name in names:
        for mode, game in (("normal", False), ("game", True)):
            save(THEMES[name](game), name, mode, preview)
