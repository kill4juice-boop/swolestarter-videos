#!/usr/bin/env python3
"""Swole Reflex Test reel renderer (1080x1920, 30 fps).

Usage:
  python3 reflex.py frames A 0 100 150      -> PNG stills of chosen frames
  python3 reflex.py video A out.mp4          -> silent video
"""
import math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
GF = "/usr/share/fonts/truetype/google-fonts/ofl"
FD = os.environ.get("FONT_DIR")
if FD:
    ANTON = f"{FD}/Anton-Regular.ttf"
    FIRA_B = f"{FD}/FiraSans-Bold.ttf"
    FIRA_XB = f"{FD}/FiraSans-ExtraBold.ttf"
else:
    ANTON = f"{GF}/anton/Anton-Regular.ttf"
    FIRA_B = f"{GF}/firasans/FiraSans-Bold.ttf"
    FIRA_XB = f"{GF}/firasans/FiraSans-ExtraBold.ttf"

CREAM = (246, 240, 228)
ORANGE = (236, 98, 60)
YELLOW = (245, 184, 61)
GREY = (150, 144, 138)
INK = (24, 16, 14)
MASCOT = (242, 149, 47)
SHORTS = (54, 59, 71)
SHIRT = (244, 239, 228)
OUTLINE = (248, 242, 230)
DARKFACE = (58, 26, 24)
PUPIL = (31, 42, 68)

_fonts = {}
def F(path, size):
    k = (path, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]

# ---------------------------------------------------------------- timing
LIGHT_TIMES = [0.0, 0.75, 1.5, 2.25, 3.0]
VARIANTS = {
    # go: frame the lights go out. flick: (start, nframes) of fake lights-out.
    "A": dict(go=134, flick=None),
    "B": dict(go=168, flick=(120, 4)),
}
COUNT_FRAMES = 38      # how long the ms counter runs after lights out
END_FRAMES = 84        # end card length

def total_frames(v):
    return VARIANTS[v]["go"] + COUNT_FRAMES + END_FRAMES

def lights_on(v, f):
    cfg = VARIANTS[v]
    if f >= cfg["go"]:
        return 0
    if cfg["flick"]:
        s, n = cfg["flick"]
        if s <= f < s + n:
            return 0
    t = f / FPS
    return sum(1 for lt in LIGHT_TIMES if t >= lt - 1e-6)

# ---------------------------------------------------------------- tiers
TIERS = [
    # key, name, max_ms (exclusive), colour, band text
    ("god",    "SWOLE GOD",     200, (255, 203, 64),  "UNDER 200 MS"),
    ("prince", "PUMP PRINCE",   300, (196, 150, 255), "200-299 MS"),
    ("rookie", "REP ROOKIE",    400, (150, 200, 240), "300-399 MS"),
    ("wanda",  "WARM-UP WANDA", 500, (222, 146, 86),  "400-499 MS"),
    ("couch",  "COUCH POTATO",  10**9, (170, 140, 112), "500+ MS"),
]
JUMP = ("jump", "JUMP START", 0, (255, 72, 60), "")

def tier_for(ms):
    for t in TIERS:
        if ms < t[2]:
            return t
    return TIERS[-1]

# ---------------------------------------------------------------- helpers
def text_w(font, s):
    b = font.getbbox(s)
    return b[2] - b[0]

def draw_text(d, s, font, x, top, fill, anchor="c"):
    """Draw so the glyph box's top sits at `top`. anchor c/l/r on x."""
    b = font.getbbox(s)
    w = b[2] - b[0]
    if anchor == "c":
        x0 = x - w / 2
    elif anchor == "r":
        x0 = x - w
    else:
        x0 = x
    d.text((x0 - b[0], top - b[1]), s, font=font, fill=fill)
    return b[3] - b[1]

def down(img, k):
    return img.resize((img.width // k, img.height // k), Image.LANCZOS)

def capsule(d, p1, p2, w, fill):
    d.line([p1, p2], fill=fill, width=int(round(w)))
    r = w / 2
    for (x, y) in (p1, p2):
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

def hexagon(cx, cy, r):
    return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
            for a in range(-90, 270, 60)]

def star(cx, cy, r1, r2, n=5):
    pts = []
    for i in range(n * 2):
        r = r1 if i % 2 == 0 else r2
        a = math.radians(-90 + i * 180 / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def crown_pts(cx, cy, w, h):
    x0, x1 = cx - w / 2, cx + w / 2
    y0, y1 = cy - h / 2, cy + h / 2
    return [(x0, y1), (x0, y0 + h * 0.15), (x0 + w * 0.25, y0 + h * 0.55),
            (cx, y0 - h * 0.05), (x1 - w * 0.25, y0 + h * 0.55),
            (x1, y0 + h * 0.15), (x1, y1)]

def lighten(c, a):
    return tuple(int(v + (255 - v) * a) for v in c)

def darken(c, a):
    return tuple(int(v * (1 - a)) for v in c)

# ---------------------------------------------------------------- background
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
def radial(cx, cy, sx, sy):
    return np.exp(-(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2))

BASE = np.array([12, 10, 10], np.float32)
G_WARM = radial(540, 900, 560, 820)[..., None] * np.array([66, 32, 14], np.float32)
G_RED = radial(540, 670, 620, 520)[..., None] * np.array([120, 14, 10], np.float32)
VIGN = (1 - 0.35 * (1 - radial(540, 960, 900, 1300)))[..., None]

def background(red_amt):
    img = (BASE + G_WARM + G_RED * red_amt) * VIGN
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

# ---------------------------------------------------------------- static layers
SS = 2

def pill(d, k, cx, top, left_txt, right_txt):
    f = F(FIRA_XB, 34 * k)
    sep = "  •  "
    wl, ws, wr = text_w(f, left_txt), text_w(f, sep), text_w(f, right_txt)
    tw = wl + ws + wr
    pw, ph = tw + 64 * k, 62 * k
    x0 = cx * k - pw / 2
    d.rounded_rectangle([x0, top * k, x0 + pw, top * k + ph], radius=ph / 2, fill=(34, 34, 38))
    ty = top * k + (ph - (f.getbbox("H")[3] - f.getbbox("H")[1])) / 2
    x = x0 + 32 * k
    draw_text(d, left_txt, f, x, ty, CREAM, "l"); x += wl
    draw_text(d, sep, f, x, ty, GREY, "l"); x += ws
    draw_text(d, right_txt, f, x, ty, ORANGE, "l")

def build_static_main():
    k = SS
    img = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pill(d, k, 540, 158, "SWOLE REFLEX TEST", "GYM LIGHTS")
    draw_text(d, "PAUSE WHEN THE", F(ANTON, 104 * k), 540 * k, 250 * k, CREAM)
    d.rectangle([150 * k, 368 * k, 930 * k, 492 * k], fill=ORANGE)
    draw_text(d, "LIGHTS GO OUT", F(ANTON, 112 * k), 540 * k, 380 * k, INK)
    draw_text(d, "AVERAGE HUMAN: 273 MS", F(ANTON, 54 * k), 540 * k, 512 * k, YELLOW)
    draw_text(d, "IF YOU PAUSE NOW:", F(FIRA_B, 38 * k), 540 * k, 1016 * k, GREY)
    d.line([380 * k, 1470 * k, 700 * k, 1470 * k], fill=(78, 66, 60), width=3 * k)
    draw_text(d, "HOLD THE SCREEN TO PAUSE", F(ANTON, 64 * k), 540 * k, 1492 * k, CREAM)
    draw_text(d, "Under 200 ms = Swole God. Comment your time.", F(FIRA_B, 36 * k),
              540 * k, 1570 * k, YELLOW)
    return down(img, k)

# ---------------------------------------------------------------- gantry
GANTRY_Y = 670
LAMP_R = 60
LAMP_X = [540 + (i - 2) * 172 for i in range(5)]

def lamp_on_sprite(R):
    k = 3
    s = int(R * 2 * k + 4)
    c = s / 2
    y, x = np.mgrid[0:s, 0:s].astype(np.float32)
    dist = np.sqrt((x - c) ** 2 + (y - c) ** 2) / (R * k)
    hl = np.sqrt((x - c + R * k * 0.3) ** 2 + (y - c + R * k * 0.35) ** 2) / (R * k)
    base = np.array([226, 24, 20], np.float32)
    hot = np.array([255, 196, 176], np.float32)
    mix = np.clip(1 - hl / 0.75, 0, 1) ** 1.6
    col = base * (1 - mix[..., None]) + hot * mix[..., None]
    col *= (1 - 0.35 * np.clip(dist - 0.6, 0, 1))[..., None]
    alpha = np.clip((1 - dist) * R * k * 0.5, 0, 1) * 255
    arr = np.dstack([np.clip(col, 0, 255), alpha]).astype(np.uint8)
    return down(Image.fromarray(arr, "RGBA"), k)

def lamp_off_sprite(R):
    k = 3
    s = int(R * 2 * k + 4)
    c = s / 2
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rk = R * k
    d.ellipse([c - rk, c - rk, c + rk, c + rk], fill=(74, 72, 80))
    r2 = rk - 7 * k
    d.ellipse([c - r2, c - r2, c + r2, c + r2], fill=(40, 14, 14))
    r3 = r2 * 0.55
    d.ellipse([c - r2 * 0.75 - r3 * 0.2, c - r2 * 0.8, c - r2 * 0.75 + r3, c - r2 * 0.8 + r3 * 0.7],
              fill=(255, 255, 255, 22))
    return down(img, k)

def build_gantries():
    k = SS
    housing = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(housing)
    x0, x1 = 92, 988
    y0, y1 = GANTRY_Y - 86, GANTRY_Y + 86
    d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], radius=34 * k, fill=(20, 20, 24),
                        outline=(54, 54, 60), width=4 * k)
    housing = down(housing, k)
    on_s, off_s = lamp_on_sprite(LAMP_R), lamp_off_sprite(LAMP_R)
    states = []
    for n in range(6):
        img = housing.copy()
        if n:
            glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            for i in range(n):
                cx = LAMP_X[i]
                gd.ellipse([cx - 112, GANTRY_Y - 112, cx + 112, GANTRY_Y + 112], fill=(255, 40, 24, 150))
            glow = glow.filter(ImageFilter.GaussianBlur(46))
            img.alpha_composite(glow)
        for i in range(5):
            spr = on_s if i < n else off_s
            img.alpha_composite(spr, (int(LAMP_X[i] - spr.width / 2), int(GANTRY_Y - spr.height / 2)))
        states.append(img)
    return states

# ---------------------------------------------------------------- badges / readout
def badge(tier, r):
    k = 4
    key, _, _, col, _ = tier
    s = int(r * 2.3 * k)
    c = s / 2
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rk = r * k
    d.polygon(hexagon(c, c, rk), fill=lighten(col, 0.55))
    d.polygon(hexagon(c, c, rk * 0.84), fill=col)
    d.polygon(hexagon(c, c, rk * 0.66), fill=darken(col, 0.18))
    ic = (255, 255, 255) if key == "jump" else (30, 24, 22)
    if key == "god":
        d.polygon(crown_pts(c, c + rk * 0.04, rk * 0.78, rk * 0.5), fill=ic)
    elif key == "jump":
        a = rk * 0.28
        capsule(d, (c - a, c - a), (c + a, c + a), rk * 0.16, ic)
        capsule(d, (c - a, c + a), (c + a, c - a), rk * 0.16, ic)
    elif key == "couch":
        f = F(ANTON, int(rk * 0.62))
        draw_text(d, "Zz", f, c, c - rk * 0.25, ic)
    else:
        d.polygon(star(c, c + rk * 0.03, rk * 0.42, rk * 0.18), fill=ic)
    return down(img, k)

def readout_sprite(tier):
    k = SS
    f = F(ANTON, 88 * k)
    b = badge(tier, 44 * k)
    name = tier[1]
    tw = text_w(f, name)
    gap = 22 * k
    w = b.width + gap + tw + 8 * k
    h = max(b.height, 120 * k)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    img.alpha_composite(b, (0, (h - b.height) // 2))
    d = ImageDraw.Draw(img)
    cap = f.getbbox("H")
    th = cap[3] - cap[1]
    draw_text(d, name, f, b.width + gap, (h - th) / 2, tier[3], "l")
    return down(img, k)

GAUGE_X0, GAUGE_X1, GAUGE_Y = 190, 890, 1170
GAUGE_MAX = 700
def ms_x(ms):
    return GAUGE_X0 + (GAUGE_X1 - GAUGE_X0) * min(ms, GAUGE_MAX) / GAUGE_MAX

def gauge_sprite(active):
    k = SS
    img = Image.new("RGBA", (W * k, 80 * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lo = 0
    for i, t in enumerate(TIERS):
        hi = min(t[2], GAUGE_MAX)
        xa, xb = ms_x(lo) + 4, ms_x(hi) - 4
        col = t[3] if t[0] == active else darken(t[3], 0.62)
        d.rounded_rectangle([xa * k, 30 * k, xb * k, 52 * k], radius=11 * k, fill=col)
        lo = hi
    return down(img, k)

def marker_sprite():
    k = 4
    img = Image.new("RGBA", (40 * k, 70 * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(6 * k, 2 * k), (34 * k, 2 * k), (20 * k, 22 * k)], fill=CREAM)
    d.rounded_rectangle([17 * k, 18 * k, 23 * k, 62 * k], radius=3 * k, fill=CREAM)
    return down(img, k)

# ---------------------------------------------------------------- mascot
U = 3  # supersample units -> px in the drawing canvas
CANVAS_U = (320, 500)
OX, OY = 10, 70  # origin offset inside the canvas (units)
OL = 5           # outline thickness (units)

def P(x, y):
    return ((x + OX) * U, (y + OY) * U)

def part_capsule(d, p1, p2, w, col):
    capsule(d, P(*p1), P(*p2), (w + 2 * OL) * U, OUTLINE)
    capsule(d, P(*p1), P(*p2), w * U, col)

def part_circle(d, cx, cy, r, col):
    x, y = P(cx, cy)
    ro = (r + OL) * U
    d.ellipse([x - ro, y - ro, x + ro, y + ro], fill=OUTLINE)
    ri = r * U
    d.ellipse([x - ri, y - ri, x + ri, y + ri], fill=col)

def part_rrect(d, x0, y0, x1, y1, rad, col):
    a, b = P(x0, y0), P(x1, y1)
    d.rounded_rectangle([a[0] - OL * U, a[1] - OL * U, b[0] + OL * U, b[1] + OL * U],
                        radius=(rad + OL) * U, fill=OUTLINE)
    d.rounded_rectangle([a[0], a[1], b[0], b[1]], radius=rad * U, fill=col)

def part_ellipse(d, x0, y0, x1, y1, col):
    a, b = P(x0, y0), P(x1, y1)
    d.ellipse([a[0] - OL * U, a[1] - OL * U, b[0] + OL * U, b[1] + OL * U], fill=OUTLINE)
    d.ellipse([a[0], a[1], b[0], b[1]], fill=col)

HEAD = (150, 95, 68)

def draw_head(img, face):
    cx, cy, r = HEAD
    d = ImageDraw.Draw(img)
    part_circle(d, cx, cy, r, MASCOT)
    # headband, clipped to the head circle
    band = Image.new("RGBA", img.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    a, b = P(cx - r - 2, cy - r * 0.82), P(cx + r + 2, cy - r * 0.42)
    bd.rectangle([a[0], a[1], b[0], b[1]], fill=SHIRT)
    for yy_ in (cy - r * 0.71, cy - r * 0.55):
        p, q = P(cx - r, yy_), P(cx + r, yy_ + r * 0.06)
        bd.rectangle([p[0], p[1], q[0], q[1]], fill=(232, 112, 92))
    mask = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(mask)
    hx, hy = P(cx, cy)
    md.ellipse([hx - r * U, hy - r * U, hx + r * U, hy + r * U], fill=255)
    img.paste(band, (0, 0), Image.composite(band, Image.new("RGBA", img.size, (0, 0, 0, 0)), mask))
    d = ImageDraw.Draw(img)
    # blush
    blush = Image.new("RGBA", img.size, (0, 0, 0, 0))
    bl = ImageDraw.Draw(blush)
    for sx in (-1, 1):
        p, q = P(cx + sx * r * 0.6 - r * 0.13, cy + r * 0.3), P(cx + sx * r * 0.6 + r * 0.13, cy + r * 0.44)
        bl.ellipse([p[0], p[1], q[0], q[1]], fill=(240, 110, 110, 150))
    img.alpha_composite(blush)
    d = ImageDraw.Draw(img)
    ex = r * 0.38
    ey = cy + r * 0.06
    er = r * 0.26
    eyes = face.get("eyes", "open")
    for sx in (-1, 1):
        x = cx + sx * ex
        if eyes == "happy":
            p, q = P(x - er, ey - er * 0.6), P(x + er, ey + er * 1.2)
            d.arc([p[0], p[1], q[0], q[1]], 200, 340, fill=DARKFACE, width=int(5 * U))
            continue
        p, q = P(x - er, ey - er), P(x + er, ey + er)
        d.ellipse([p[0], p[1], q[0], q[1]], fill=(255, 255, 255), outline=(60, 40, 30), width=int(1.6 * U))
        pr = r * (0.09 if eyes == "small" else 0.12)
        dx = face.get("look", (0, 0))
        px, py = x + dx[0] * er * 0.3, ey + dx[1] * er * 0.3
        p, q = P(px - pr, py - pr), P(px + pr, py + pr)
        d.ellipse([p[0], p[1], q[0], q[1]], fill=PUPIL)
        hr = r * 0.04
        p, q = P(px + pr * 0.25 - hr, py - pr * 0.45 - hr), P(px + pr * 0.25 + hr, py - pr * 0.45 + hr)
        d.ellipse([p[0], p[1], q[0], q[1]], fill=(255, 255, 255))
    brows = face.get("brows", "worried")
    for sx in (-1, 1):
        if brows == "worried":
            o, i = (cx + sx * r * 0.58, cy - r * 0.2), (cx + sx * r * 0.2, cy - r * 0.31)
        elif brows == "mad":
            o, i = (cx + sx * r * 0.6, cy - r * 0.34), (cx + sx * r * 0.18, cy - r * 0.2)
        elif brows == "high":
            o, i = (cx + sx * r * 0.58, cy - r * 0.36), (cx + sx * r * 0.2, cy - r * 0.42)
        else:
            continue
        capsule(d, P(*o), P(*i), 4.5 * U, (88, 46, 20))
    mouth = face.get("mouth", "o")
    mx, my = cx, cy + r * 0.48
    if mouth in ("o", "O"):
        mw, mh = (r * 0.11, r * 0.14) if mouth == "o" else (r * 0.17, r * 0.22)
        p, q = P(mx - mw, my - mh), P(mx + mw, my + mh)
        d.ellipse([p[0], p[1], q[0], q[1]], fill=DARKFACE)
        p, q = P(mx - mw * 0.6, my + mh * 0.1), P(mx + mw * 0.6, my + mh * 0.85)
        d.ellipse([p[0], p[1], q[0], q[1]], fill=(236, 110, 116))
    elif mouth == "grit":
        p, q = P(mx - r * 0.24, my - r * 0.09), P(mx + r * 0.24, my + r * 0.09)
        d.rounded_rectangle([p[0], p[1], q[0], q[1]], radius=4 * U, fill=(255, 255, 255),
                            outline=DARKFACE, width=int(2.2 * U))
        a_, b_ = P(mx - r * 0.24, my), P(mx + r * 0.24, my)
        d.line([a_, b_], fill=DARKFACE, width=int(1.6 * U))
    elif mouth == "smile":
        p, q = P(mx - r * 0.26, my - r * 0.2), P(mx + r * 0.26, my + r * 0.2)
        d.pieslice([p[0], p[1], q[0], q[1]], 0, 180, fill=DARKFACE)
        p, q = P(mx - r * 0.14, my + r * 0.04), P(mx + r * 0.14, my + r * 0.2)
        d.chord([p[0], p[1], q[0], q[1]], 180, 360, fill=(236, 110, 116))

def sweat(d, x, y, s):
    a, b, c_ = P(x, y - s * 1.3), P(x - s * 0.7, y), P(x + s * 0.7, y)
    d.polygon([a, b, c_], fill=(120, 178, 236))
    p, q = P(x - s * 0.72, y - s * 0.7), P(x + s * 0.72, y + s * 0.74)
    d.ellipse([p[0], p[1], q[0], q[1]], fill=(120, 178, 236))

def mascot_sprite(pose, sweat_n=0, crown=False):
    img = Image.new("RGBA", (CANVAS_U[0] * U, CANVAS_U[1] * U), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    face = dict(eyes="open", brows="worried", mouth="o")
    # legs + shoes
    if pose.startswith("run"):
        up = 0 if pose == "run1" else 1
        for i, x in enumerate((128, 172)):
            if i == up:
                part_capsule(d, (x, 300), (x + (-10 if i == 0 else 10), 342), 36, MASCOT)
                part_ellipse(d, x - 34 + (-8 if i == 0 else 8), 330, x + 18 + (-8 if i == 0 else 8) + 16, 360, (250, 248, 242))
            else:
                part_capsule(d, (x, 300), (x, 386), 36, MASCOT)
                part_ellipse(d, x - 28, 378, x + 26, 408, (250, 248, 242))
        face = dict(eyes="open", brows="mad", mouth="grit", look=(0.4, 0))
    else:
        part_capsule(d, (128, 300), (128, 386), 36, MASCOT)
        part_capsule(d, (172, 300), (172, 386), 36, MASCOT)
        part_ellipse(d, 100, 378, 154, 408, (250, 248, 242))
        part_ellipse(d, 146, 378, 200, 408, (250, 248, 242))
    part_rrect(d, 98, 244, 202, 312, 14, SHORTS)
    part_rrect(d, 104, 150, 196, 258, 20, SHIRT)
    # arms
    if pose == "nervous":
        arms = [((110, 178), (70, 244)), ((190, 178), (230, 244))]
        fists = [(110, 178), (190, 178)]
    elif pose == "flinch":
        arms = [((112, 168), (66, 104)), ((188, 168), (234, 104))]
        fists = [(66, 104), (234, 104)]
        face = dict(eyes="small", brows="high", mouth="O")
    elif pose == "cheer":
        arms = [((112, 166), (60, 92)), ((188, 166), (240, 92))]
        fists = [(60, 92), (240, 92)]
        face = dict(eyes="happy", brows="none", mouth="smile")
    elif pose == "run1":
        arms = [((112, 168), (78, 214)), ((188, 170), (226, 250))]
        fists = [(78, 200), (228, 252)]
    else:  # run2
        arms = [((112, 170), (74, 250)), ((188, 168), (222, 214))]
        fists = [(72, 252), (222, 200)]
    for a, b in arms:
        part_capsule(d, a, b, 30, MASCOT)
    for (x, y) in fists:
        part_circle(d, x, y, 19, MASCOT)
    draw_head(img, face)
    d = ImageDraw.Draw(img)
    drops = [(70, 30, 9), (232, 40, 9), (62, 62, 7)]
    for (x, y, s) in drops[:sweat_n]:
        sweat(d, x, y, s)
    if crown:
        pts = [P(*p) for p in crown_pts(150, 4, 92, 54)]
        d.polygon(pts, fill=(255, 203, 64), outline=(255, 238, 170))
        for gx in (126, 150, 174):
            p, q = P(gx - 5, 14), P(gx + 5, 24)
            d.ellipse([p[0], p[1], q[0], q[1]], fill=(236, 98, 60))
    return img

MASCOT_PX_PER_U = 0.63
def mascot_final(pose, sweat_n=0, crown=False, scale=None):
    big = mascot_sprite(pose, sweat_n, crown)
    sc = scale or MASCOT_PX_PER_U
    w = int(CANVAS_U[0] * sc)
    h = int(CANVAS_U[1] * sc)
    return big.resize((w, h), Image.LANCZOS)

FLOOR_Y = 1470
def place_mascot(frame, spr, dx=0, dy=0):
    # sprite's foot line is unit y=408 -> canvas (408+OY)
    foot = (408 + OY) * spr.width / CANVAS_U[0]
    x = int(540 - spr.width / 2 + dx)
    y = int(FLOOR_Y - foot + dy)
    frame.alpha_composite(spr, (x, y))

# ---------------------------------------------------------------- end card
def build_end_static():
    k = SS
    img = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pill(d, k, 540, 158, "SWOLE REFLEX TEST", "GYM LIGHTS")
    draw_text(d, "WHAT DID YOU GET?", F(ANTON, 108 * k), 540 * k, 250 * k, CREAM)
    draw_text(d, "Average human: 273 ms", F(FIRA_B, 40 * k), 540 * k, 378 * k, YELLOW)
    d.line([380 * k, FLOOR_Y * k, 700 * k, FLOOR_Y * k], fill=(78, 66, 60), width=3 * k)
    draw_text(d, "REPLAY IT. BEAT 273 MS.", F(ANTON, 64 * k), 540 * k, 1492 * k, CREAM)
    draw_text(d, "Send it to your gym partner. Who's faster?", F(FIRA_B, 36 * k),
              540 * k, 1570 * k, YELLOW)
    return down(img, k)

ROW_Y0, ROW_STEP, ROW_H = 432, 112, 98
def row_sprite(tier):
    k = SS
    w, h = 840, ROW_H
    img = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    god = tier[0] == "god"
    d.rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=24 * k,
                        fill=(44, 34, 22) if god else (30, 27, 26),
                        outline=tier[3] if god else (52, 48, 46), width=(4 if god else 2) * k)
    b = badge(tier, 32 * k)
    img.alpha_composite(b, (22 * k, (h * k - b.height) // 2))
    fn = F(ANTON, 60 * k)
    cap = fn.getbbox("H")
    th = cap[3] - cap[1]
    draw_text(d, tier[1], fn, 22 * k + b.width + 18 * k, (h * k - th) / 2, tier[3], "l")
    fb = F(ANTON, 48 * k)
    capb = fb.getbbox("H")
    draw_text(d, tier[4], fb, (w - 30) * k, (h * k - (capb[3] - capb[1])) / 2, CREAM, "r")
    return down(img, k)

def box_sprite():
    k = SS
    img = Image.new("RGBA", (780 * k, 124 * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 780 * k, 124 * k], fill=ORANGE)
    f = F(ANTON, 100 * k)
    cap = f.getbbox("H")
    draw_text(d, "TYPE YOUR TIME", f, 390 * k, (124 * k - (cap[3] - cap[1])) / 2, INK)
    return down(img, k)

def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3

# ---------------------------------------------------------------- assets
class Assets:
    def __init__(self):
        self.static = build_static_main()
        self.gantry = build_gantries()
        self.readout = {t[0]: readout_sprite(t) for t in TIERS + [JUMP]}
        self.gauge = {t[0]: gauge_sprite(t[0]) for t in TIERS}
        self.gauge["none"] = gauge_sprite("none")
        self.marker = marker_sprite()
        self.m = {}
        for pose in ("nervous", "flinch", "run1", "run2", "cheer"):
            for sw in range(4):
                if pose in ("nervous", "flinch") or sw == 0:
                    self.m[(pose, sw)] = mascot_final(pose, sw)
        self.m[("cheer", "crown")] = mascot_final("cheer", 0, crown=True, scale=0.56)
        self.end = build_end_static()
        self.rows = [row_sprite(t) for t in TIERS]
        self.box = box_sprite()
        f = F(ANTON, 250)
        self.digit_font = f
        self.cell = max(text_w(f, str(i)) for i in range(10)) + 6
        self.ms_font = F(ANTON, 84)

# ---------------------------------------------------------------- frame
def draw_counter(frame, A, ms, live):
    d = ImageDraw.Draw(frame)
    s = f"{ms:03d}"
    f = A.digit_font
    gap = 16
    ms_w = text_w(A.ms_font, "MS")
    total = len(s) * A.cell + gap + ms_w
    x = 540 - total / 2
    top = 784
    col = CREAM if live else (78, 70, 64)
    for ch in s:
        draw_text(d, ch, f, x + A.cell / 2, top, col)
        x += A.cell
    digit_h = f.getbbox("0")[3] - f.getbbox("0")[1]
    mh = A.ms_font.getbbox("MS")[3] - A.ms_font.getbbox("MS")[1]
    draw_text(d, "MS", A.ms_font, x + gap, top + digit_h - mh, (210, 196, 182) if live else (78, 70, 64), "l")

def speed_lines(frame, f):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    rnd = random.Random(f * 7 + 3)
    for i in range(7):
        y = 1250 + i * 30 + rnd.randint(-6, 6)
        L = rnd.randint(70, 150)
        phase = (f * 46 + i * 97) % 380
        for side in (-1, 1):
            x = 540 + side * (150 + phase)
            d.line([(x, y), (x + side * L, y)], fill=(246, 240, 228, 120), width=5)
    frame.alpha_composite(ov)

def render_frame(A, v, f):
    cfg = VARIANTS[v]
    go = cfg["go"]
    end_start = go + COUNT_FRAMES
    rnd = random.Random(f * 31 + 11)

    if f >= end_start:
        e = f - end_start
        frame = background(0.0)
        frame.alpha_composite(A.end)
        for i, spr in enumerate(A.rows):
            p = ease_out((e - i * 3) / 7)
            if p <= 0:
                continue
            y = ROW_Y0 + i * ROW_STEP + int((1 - p) * 60)
            r = spr.copy()
            if p < 1:
                r.putalpha(r.getchannel("A").point(lambda a, p=p: int(a * p)))
            frame.alpha_composite(r, (120, y))
        p = ease_out((e - 15) / 6)
        if p > 0:
            b = A.box
            sc = 0.8 + 0.2 * p + 0.04 * math.sin(min(1, p) * math.pi)
            bb = b.resize((int(b.width * sc), int(b.height * sc)), Image.LANCZOS)
            if p < 1:
                bb.putalpha(bb.getchannel("A").point(lambda a, p=p: int(a * p)))
            frame.alpha_composite(bb, (int(540 - bb.width / 2), int(1004 + 62 - bb.height / 2)))
        bounce = -abs(math.sin(e / FPS * math.pi * 2.2)) * 14
        place_mascot(frame, A.m[("cheer", "crown")], 0, bounce)
        return frame.convert("RGB")

    n = lights_on(v, f)
    flick = cfg["flick"]
    in_flick = bool(flick) and flick[0] <= f < flick[0] + flick[1]
    if f < go:
        red = 0.17 * n
    else:
        red = 0.85 * max(0.0, 1 - (f - go) / 4)
    frame = background(red)
    frame.alpha_composite(A.static)
    frame.alpha_composite(A.gantry[n])

    if f < go:
        draw_counter(frame, A, 0, live=False)
        tier = JUMP
    else:
        ms = int(round((f - go) * 1000 / FPS))
        draw_counter(frame, A, ms, live=True)
        tier = tier_for(ms)
    ro = A.readout[tier[0]]
    frame.alpha_composite(ro, (int(540 - ro.width / 2), 1064 + (100 - ro.height) // 2))
    if f < go:
        frame.alpha_composite(A.gauge["none"], (0, GAUGE_Y - 30))
    else:
        frame.alpha_composite(A.gauge[tier[0]], (0, GAUGE_Y - 30))
        mx = ms_x(ms)
        frame.alpha_composite(A.marker, (int(mx - A.marker.width / 2), GAUGE_Y - 22))

    # mascot
    if f < go:
        sw = min(3, (n + 1) // 2)
        recently_flicked = flick and flick[0] <= f < flick[0] + 14
        if recently_flicked:
            k_ = f - flick[0]
            hop = -math.sin(min(1.0, k_ / 8) * math.pi) * 46 if k_ < 8 else 0
            place_mascot(frame, A.m[("flinch", 3)], 0, hop)
        else:
            j = 0.9 * n
            place_mascot(frame, A.m[("nervous", sw)], rnd.uniform(-j, j), rnd.uniform(-j, j) * 0.5)
    else:
        speed_lines(frame, f)
        pose = "run1" if ((f - go) // 3) % 2 == 0 else "run2"
        place_mascot(frame, A.m[(pose, 0)], 0, -8 if pose == "run1" else 0)
    return frame.convert("RGB")

# ---------------------------------------------------------------- main
def main():
    mode, v = sys.argv[1], sys.argv[2]
    A = Assets()
    if mode == "frames":
        os.makedirs("stills", exist_ok=True)
        for s in sys.argv[3:]:
            f = int(s)
            render_frame(A, v, f).save(f"stills/{v}_{f:04d}.png")
            print("saved", f)
        return
    out = sys.argv[3]
    tmp = out[:-4] + ".part.mp4"
    n = total_frames(v)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                          "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmp],
                         stdin=subprocess.PIPE)
    for f in range(n):
        p.stdin.write(render_frame(A, v, f).tobytes())
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, out)
        print("wrote", out, n, "frames")
    else:
        sys.exit("ffmpeg failed")

if __name__ == "__main__":
    main()
