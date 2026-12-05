"""swolestarter trial reel: Reaction Rank Check - METER MODE (v2).
A needle swings across a rank meter and speeds up every swing. Pause at EXACTLY 100%.
Exactly one frame lands dead centre (100.0%, the crown frame). Pillow + numpy + ffmpeg.
Usage: python meter.py            -> OUT_DIR/meter-mode.mp4
       PREVIEW=0,326 python meter.py  -> PNG previews only
"""
import math, random, subprocess, sys, os, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FPS = 30
DUR = 15.0
N = int(DUR * FPS)
OUT_DIR = os.environ.get("OUT_DIR", "out_meter")
os.makedirs(OUT_DIR, exist_ok=True)
OUT = os.path.join(OUT_DIR, "meter-mode.mp4")
PREVIEW = os.environ.get("PREVIEW")

FONT_DIR = os.environ.get("FONT_DIR")
if FONT_DIR:
    ANTON = os.path.join(FONT_DIR, "Anton-Regular.ttf")
    POP_B = os.path.join(FONT_DIR, "Poppins-Bold.ttf")
else:
    ANTON = "/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf"
    POP_B = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"

def font(path, size):
    return ImageFont.truetype(path, size)

# ---------- palette ----------
BG = (11, 11, 12)
ORANGE = (238, 93, 52)
DARK_TXT = (26, 20, 16)
WHITE = (246, 244, 238)
YEL = (247, 197, 49)
GREY_TXT = (120, 120, 128)
UNLIT = (42, 42, 46)
RANKS = [
    ("IRON", (154, 154, 160)),
    ("BRONZE", (201, 138, 69)),
    ("SILVER", (201, 203, 210)),
    ("GOLD", (245, 195, 44)),
    ("PLATINUM", (63, 208, 192)),
    ("DIAMOND", (77, 163, 245)),
    ("ELITE", (176, 124, 240)),
    ("FINAL BOSS", (240, 83, 47)),
]
ZONE_HALF = {6: 22, 5: 60, 4: 110, 3: 175, 2: 250, 1: 340, 0: 450}

# ---------- layout ----------
TRACK_X0, TRACK_X1 = 90, 990
TRACK_W = TRACK_X1 - TRACK_X0
CX = TRACK_X0 + TRACK_W / 2
TRACK_Y0, TRACK_Y1 = 842, 916
Y_SPEED = 506
Y_NUM = 584          # top of big % number
NUM_CAP = 182
Y_IFP = 980
Y_RANK = 1050        # centre line of badge + rank name
Y_DOTS = 1102
GROUND = 1474
Y_HOLD = 1508
Y_SUB = 1572
CHAR_SCALE = 0.72

# ---------- needle schedule ----------
def mult(t):
    return 1.0 + 3.2 * min(t / 14.0, 1.0) ** 1.7

V0 = 13.0
s = np.zeros(N)
s[0] = 120.0
for f in range(1, N):
    s[f] = s[f - 1] + V0 * mult(f / FPS)

def tri(sv):
    m = sv % (2 * TRACK_W)
    return m if m <= TRACK_W else 2 * TRACK_W - m

target = int(11.2 * FPS)
half = TRACK_W / 2
best = None
for f in range(1, N):
    k0 = math.floor((s[f - 1] - half) / TRACK_W)
    k1 = math.floor((s[f] - half) / TRACK_W)
    if k1 > k0:
        cval = half + k1 * TRACK_W
        fsnap = f if abs(s[f] - cval) <= abs(s[f - 1] - cval) else f - 1
        if best is None or abs(fsnap - target) < abs(best[0] - target):
            best = (fsnap, cval)
CROWN_F, cval = best
s += cval - s[CROWN_F]
xs = np.array([tri(v) for v in s])
off = xs - half
MIN_GAP = 2.7  # closest a non-crown frame gets: 99.4%
for f in range(N):
    if f == CROWN_F:
        off[f] = 0.0
        continue
    if abs(off[f]) < MIN_GAP:
        side = 1.0 if off[f] > 0 else -1.0
        off[f] = side * MIN_GAP
xs = off + half
assert [f for f in range(N) if off[f] == 0.0] == [CROWN_F]

def pct(f):
    return 100.0 - abs(off[f]) / half * 100.0

def pct_text(f):
    if f == CROWN_F:
        return "100.0%"
    v = math.floor(pct(f) * 10) / 10  # never round up to 100.0
    return f"{v:.1f}%"

assert sum(1 for f in range(N) if pct_text(f) == "100.0%") == 1

def rank_of(f):
    if f == CROWN_F:
        return 7
    a = abs(off[f])
    for idx in (6, 5, 4, 3, 2, 1):
        if a <= ZONE_HALF[idx]:
            return idx
    return 0

bounces = []
for f in range(1, N - 1):
    if (xs[f] - xs[f - 1]) * (xs[f + 1] - xs[f]) < 0 and (xs[f] < 120 or xs[f] > TRACK_W - 120):
        bounces.append(f)
bounce_set = set(bounces)

# speed label pops when the multiplier crosses 2, 3, 4
pops = []
for f in range(1, N):
    if math.floor(mult(f / FPS)) > math.floor(mult((f - 1) / FPS)):
        pops.append(f)

# ---------- drawing helpers ----------
def text_center(d, cx, y_top, txt, fnt, fill):
    l, t, r, b = d.textbbox((0, 0), txt, font=fnt)
    d.text((cx - (r - l) / 2 - l, y_top - t), txt, font=fnt, fill=fill)
    return r - l

def fit_font(path, txt, cap_h):
    lo, hi = 10, 700
    while lo < hi:
        mid = (lo + hi + 1) // 2
        l, t, r, b = font(path, mid).getbbox(txt)
        if b - t <= cap_h:
            lo = mid
        else:
            hi = mid - 1
    return font(path, lo)

def radial_bg(color, cy, rad):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((xx - W / 2) ** 2 + ((yy - cy) / 1.15) ** 2) / rad
    a = np.clip(1.0 - d, 0, 1) ** 1.6
    base = np.array(BG, np.float32)
    col = np.array(color, np.float32)
    img = base[None, None, :] * (1 - a[..., None]) + col[None, None, :] * a[..., None]
    v = np.clip(np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 1.6, 0, 1)
    img *= (1 - 0.45 * v[..., None] ** 2)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")

def hexagon(cx, cy, r, rot=90):
    return [(cx + r * math.cos(math.radians(rot + 60 * i)), cy + r * math.sin(math.radians(rot + 60 * i))) for i in range(6)]

def star(cx, cy, r1, r2, n=5, rot=-90):
    pts = []
    for i in range(n * 2):
        r = r1 if i % 2 == 0 else r2
        a = math.radians(rot + i * 180 / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def crown_poly(cx, base_y, w, h):
    x0, x1 = cx - w / 2, cx + w / 2
    top = base_y - h
    return [(x0, base_y), (x0, top), (cx - w / 4, base_y - h * 0.45), (cx, top - h * 0.12),
            (cx + w / 4, base_y - h * 0.45), (x1, top), (x1, base_y)]

def draw_crown(d, cx, base_y, w, h, fill=YEL, outline=(43, 29, 20), ow=4):
    poly = crown_poly(cx, base_y, w, h)
    d.polygon(poly, fill=fill, outline=outline, width=ow)
    br = w * 0.07
    for (px, py) in (poly[1], poly[3], poly[5]):
        d.ellipse((px - br, py - br, px + br, py + br), fill=fill, outline=outline, width=max(2, ow - 1))
    jr = w * 0.06
    d.ellipse((cx - jr, base_y - h * 0.32 - jr, cx + jr, base_y - h * 0.32 + jr), fill=(232, 70, 60))

def draw_badge(img, cx, cy, r, ridx):
    d = ImageDraw.Draw(img)
    col = RANKS[ridx][1]
    d.polygon(hexagon(cx, cy, r + 5), fill=(245, 245, 245))
    d.polygon(hexagon(cx, cy, r), fill=col)
    inner = tuple(int(c * 0.35 + 235 * 0.65) for c in col) if ridx != 7 else (36, 26, 30)
    d.polygon(hexagon(cx, cy, r * 0.72), fill=inner)
    if ridx == 7:
        draw_crown(d, cx, cy + r * 0.26, r * 0.78, r * 0.52, fill=col, outline=(20, 14, 14), ow=3)
    else:
        d.polygon(star(cx, cy + 1, r * 0.36, r * 0.15), fill=(25, 25, 28))

# ---------- character ----------
S = 3
OUTL = (43, 29, 20)
SKIN = (243, 154, 58)
EYES = ((160, 176), (220, 176))  # sprite units before CHAR_SCALE

def P(*v):
    return tuple(x * S for x in v)

def capsule(d, p0, p1, w, fill):
    d.line([P(*p0), P(*p1)], fill=OUTL, width=int((w + 6) * S))
    for p in (p0, p1):
        r = (w + 6) / 2
        d.ellipse(P(p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=OUTL)
    d.line([P(*p0), P(*p1)], fill=fill, width=int(w * S))
    for p in (p0, p1):
        r = w / 2
        d.ellipse(P(p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=fill)

def oval(d, box, fill, ow=3):
    d.ellipse(P(*box), fill=fill, outline=OUTL, width=ow * S)

def rrect(d, box, r, fill, ow=3):
    d.rounded_rectangle(P(*box), radius=r * S, fill=fill, outline=OUTL, width=ow * S)

def make_character(pose):
    cw, chh = 380, 520
    im = Image.new("RGBA", (cw * S, chh * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def arms_nervous():
        for sgn in (-1, 1):
            ex, hx = 190 + sgn * 80, 190 + sgn * 40
            capsule(d, (ex, 338), (hx, 266), 32, SKIN)
            oval(d, (hx - 23 + sgn * 2, 236, hx + 23 + sgn * 2, 282), SKIN)

    def arms_up():
        for sgn in (-1, 1):
            capsule(d, (190 + sgn * 48, 268), (190 + sgn * 92, 104), 32, SKIN)
            hx = 190 + sgn * 94
            oval(d, (hx - 23, 70, hx + 23, 116), SKIN)

    if pose == "crown":
        arms_up()
    rrect(d, (147, 400, 181, 472), 4, SKIN)
    rrect(d, (199, 400, 233, 472), 4, SKIN)
    oval(d, (126, 456, 188, 494), (247, 247, 244))
    oval(d, (192, 456, 254, 494), (247, 247, 244))
    rrect(d, (130, 342, 250, 412), 7, (51, 58, 68))
    d.line([P(190, 384), P(190, 412)], fill=OUTL, width=3 * S)
    rrect(d, (137, 236, 243, 350), 10, (243, 240, 232))
    oval(d, (112, 92, 268, 248), SKIN)
    band = Image.new("RGBA", im.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    bd.rectangle(P(100, 110, 280, 142), fill=(250, 248, 244, 255))
    bd.rectangle(P(100, 118, 280, 123), fill=(240, 120, 80, 255))
    bd.rectangle(P(100, 130, 280, 135), fill=(240, 120, 80, 255))
    bd.line([P(100, 110), P(280, 110)], fill=OUTL, width=3 * S)
    bd.line([P(100, 142), P(280, 142)], fill=OUTL, width=3 * S)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse(P(114.5, 94.5, 265.5, 245.5), fill=255)
    band.putalpha(Image.fromarray(np.minimum(np.array(band.split()[3]), np.array(mask))))
    im.alpha_composite(band)
    d = ImageDraw.Draw(im)
    d.ellipse(P(112, 92, 268, 248), outline=OUTL, width=3 * S)
    blush = Image.new("RGBA", im.size, (0, 0, 0, 0))
    bl = ImageDraw.Draw(blush)
    for bx in (140, 240):
        bl.ellipse(P(bx - 14, 200, bx + 14, 213), fill=(240, 110, 110, 140))
    im.alpha_composite(blush)
    d = ImageDraw.Draw(im)
    if pose == "crown":
        for ex in (160, 220):
            d.arc(P(ex - 17, 168, ex + 17, 196), 200, 340, fill=OUTL, width=5 * S)
        d.pieslice(P(170, 196, 210, 236), 0, 180, fill=(142, 43, 43), outline=OUTL, width=3 * S)
        d.chord(P(180, 214, 200, 232), 0, 180, fill=(240, 120, 130))
        draw_crown(d, 190 * S, 104 * S, 92 * S, 56 * S, ow=3 * S)
    else:
        # eye whites only: pupils are drawn per frame so he can watch the needle
        for ex, ey in EYES:
            oval(d, (ex - 21, ey - 20, ex + 21, ey + 22), (255, 255, 255))
        d.line([P(141, 150), P(172, 142)], fill=OUTL, width=5 * S)
        d.line([P(208, 142), P(239, 150)], fill=OUTL, width=5 * S)
        oval(d, (180, 204, 200, 230), (142, 43, 43))
        d.ellipse(P(184, 216, 196, 227), fill=(240, 120, 130))
    if pose == "nervous":
        arms_nervous()
    im = im.resize((cw, chh), Image.LANCZOS)
    a = im.split()[3]
    border = a.filter(ImageFilter.MaxFilter(13))
    out = Image.new("RGBA", (cw, chh), (0, 0, 0, 0))
    out.paste(Image.new("RGBA", (cw, chh), (250, 250, 248, 255)), (0, 0), border)
    out.alpha_composite(im)
    return out.resize((int(cw * CHAR_SCALE), int(chh * CHAR_SCALE)), Image.LANCZOS)

def drop(d, x, y, sc=1.0):
    col = (127, 182, 240)
    d.polygon([(x, y - 14 * sc), (x - 7 * sc, y), (x + 7 * sc, y)], fill=col)
    d.ellipse((x - 7 * sc, y - 6 * sc, x + 7 * sc, y + 8 * sc), fill=col)

def sparkle(d, x, y, r, col=YEL):
    d.polygon([(x, y - r), (x + r * 0.25, y - r * 0.25), (x + r, y), (x + r * 0.25, y + r * 0.25),
               (x, y + r), (x - r * 0.25, y + r * 0.25), (x - r, y), (x - r * 0.25, y - r * 0.25)], fill=col)

# ---------- fonts ----------
f_pill = font(POP_B, 34)
f_pause = fit_font(ANTON, "PAUSE AT", 100)
f_banner = fit_font(ANTON, "EXACTLY 100%", 100)
f_speed = fit_font(ANTON, "1.0X SPEED", 52)
f_num = fit_font(ANTON, "88.8%", NUM_CAP)
f_ifp = font(POP_B, 30)
f_rank = fit_font(ANTON, "SILVER", 80)
f_hold = fit_font(ANTON, "HOLD THE SCREEN TO PAUSE", 54)
f_sub = font(POP_B, 38)

# ---------- static layers ----------
def static_layer(gold):
    img = radial_bg((150, 108, 12), 1000, 900) if gold else radial_bg((78, 34, 12), 1000, 820)
    d = ImageDraw.Draw(img)
    t1, t2 = "REACTION RANK CHECK", "  ·  METER MODE"
    w1 = d.textlength(t1, font=f_pill); w2 = d.textlength(t2, font=f_pill)
    pw = w1 + w2 + 70
    d.rounded_rectangle((W / 2 - pw / 2, 108, W / 2 + pw / 2, 174), radius=33, fill=(36, 36, 40))
    x = W / 2 - (w1 + w2) / 2
    d.text((x, 118), t1, font=f_pill, fill=WHITE)
    d.text((x + w1, 118), t2, font=f_pill, fill=ORANGE)
    text_center(d, W / 2, 226, "PAUSE AT", f_pause, WHITE)
    d.rectangle((112, 344, 968, 486), fill=ORANGE)
    text_center(d, W / 2, 366, "EXACTLY 100%", f_banner, DARK_TXT)
    # meter
    d.rounded_rectangle((TRACK_X0 - 10, TRACK_Y0 - 10, TRACK_X1 + 10, TRACK_Y1 + 10), radius=24, fill=(30, 30, 34))
    for idx in (0, 1, 2, 3, 4, 5, 6):
        hw = ZONE_HALF[idx]
        col = tuple(int(c * 0.82) for c in RANKS[idx][1])
        d.rectangle((CX - hw, TRACK_Y0, CX + hw, TRACK_Y1), fill=col)
    for idx in (1, 2, 3, 4, 5, 6):
        hw = ZONE_HALF[idx]
        for sx in (CX - hw, CX + hw):
            d.line([(sx, TRACK_Y0), (sx, TRACK_Y1)], fill=(18, 18, 20), width=3)
    d.rectangle((CX - 4, TRACK_Y0, CX + 4, TRACK_Y1), fill=RANKS[7][1])
    d.rounded_rectangle((TRACK_X0 - 10, TRACK_Y0 - 10, TRACK_X1 + 10, TRACK_Y1 + 10), radius=24, outline=(30, 30, 34), width=12)
    draw_crown(d, CX, 812, 56, 34, ow=4)
    d.polygon([(CX - 11, 818), (CX + 11, 818), (CX, 832)], fill=YEL)
    text_center(d, W / 2, Y_IFP, "IF YOU PAUSE NOW:", f_ifp, GREY_TXT if not gold else (70, 52, 12))
    d.line([(282, GROUND), (799, GROUND)], fill=(110, 104, 98), width=4)
    return img

LAYER_N = static_layer(False)
LAYER_G = static_layer(True)
CHAR_N = make_character("nervous")
CHAR_C = make_character("crown")

def needle_sprite(col, glow_col):
    sw, sh = 110, 190
    im = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    g = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle((sw / 2 - 15, 18, sw / 2 + 15, sh - 18), radius=15, fill=glow_col + (170,))
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(13)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((sw / 2 - 9, 26, sw / 2 + 9, sh - 46), radius=9, fill=col, outline=(20, 20, 22), width=3)
    d.polygon([(sw / 2 - 19, sh - 20), (sw / 2 + 19, sh - 20), (sw / 2, sh - 46)], fill=col, outline=(20, 20, 22))
    return im

NEEDLE = needle_sprite((250, 250, 250), (255, 255, 255))
NEEDLE_G = needle_sprite((255, 214, 64), (255, 200, 40))
NEEDLE_Y = TRACK_Y0 - 26 - 26 + 2

def ghost_sprite(alpha):
    g = Image.new("RGBA", (24, 100), (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle((3, 0, 21, 100), radius=9, fill=(255, 255, 255, alpha))
    return g

GHOSTS = [ghost_sprite(a) for a in (95, 65, 40, 20)]

def speed_label(text, col, scale):
    l, t, r, b = f_speed.getbbox(text)
    im = Image.new("RGBA", (r - l + 20, b - t + 20), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - l, 10 - t), text, font=f_speed, fill=col)
    if scale != 1.0:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    return im

def frame(f):
    t = f / FPS
    crown = f == CROWN_F
    img = (LAYER_G if crown else LAYER_N).copy().convert("RGBA")
    m = mult(t)
    # speed label with pop at 2x/3x/4x
    k = min((m - 1) / 3.2, 1)
    scol = (int(242 - 2 * k), int(169 - 89 * k), int(59 - 14 * k))
    sc = 1.0
    for p in pops:
        if 0 <= f - p < 9:
            u = (f - p) / 9
            sc = 1.0 + 0.4 * (1 - u) ** 2
            if f - p < 3:
                scol = WHITE
    lab = speed_label(f"{m:.1f}X SPEED", scol, sc)
    img.alpha_composite(lab, (int(W / 2 - lab.width / 2), int(Y_SPEED + 34 - lab.height / 2)))
    d = ImageDraw.Draw(img)
    # big % number
    num_col = YEL if crown else WHITE
    text_center(d, W / 2, Y_NUM, pct_text(f), f_num, num_col)
    # edge flash
    for b in bounces:
        if 0 <= f - b < 4:
            side_x = TRACK_X0 if xs[b] < TRACK_W / 2 else TRACK_X1
            a = int(150 * (1 - (f - b) / 4))
            fl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            cy = (TRACK_Y0 + TRACK_Y1) / 2
            ImageDraw.Draw(fl).ellipse((side_x - 70, cy - 80, side_x + 70, cy + 80), fill=(255, 255, 255, a))
            img.alpha_composite(fl.filter(ImageFilter.GaussianBlur(18)))
    # motion trail between last frame and this one
    if f > 0 and m >= 1.8 and f not in bounce_set and (f - 1) not in bounce_set:
        x_prev, x_now = TRACK_X0 + xs[f - 1], TRACK_X0 + xs[f]
        for i, g in enumerate(GHOSTS):
            u = (i + 1) / (len(GHOSTS) + 1)
            gx = x_now + (x_prev - x_now) * u
            img.alpha_composite(g, (int(round(gx - 12)), TRACK_Y0 - 13))
    nx = TRACK_X0 + xs[f]
    spr = NEEDLE_G if crown else NEEDLE
    img.alpha_composite(spr, (int(round(nx - spr.width / 2)), NEEDLE_Y))
    d = ImageDraw.Draw(img)
    # rank readout
    r = rank_of(f)
    name, col = RANKS[r]
    tw = d.textlength(name, font=f_rank)
    bw = 92
    total = bw + 16 + tw
    x0 = W / 2 - total / 2
    draw_badge(img, x0 + bw / 2, Y_RANK, 41, r)
    d = ImageDraw.Draw(img)
    l, tp, rr, bb = d.textbbox((0, 0), name, font=f_rank)
    d.text((x0 + bw + 16 - l, Y_RANK - (bb - tp) / 2 - tp), name, font=f_rank, fill=col)
    dw, gap = 92, 14
    dx0 = W / 2 - (8 * dw + 7 * gap) / 2
    for i in range(8):
        c = RANKS[i][1] if i <= r else UNLIT
        d.rounded_rectangle((dx0 + i * (dw + gap), Y_DOTS, dx0 + i * (dw + gap) + dw, Y_DOTS + 22), radius=11, fill=c)
    # character
    cx_ = 540
    if crown:
        ch = CHAR_C
        img.alpha_composite(ch, (int(cx_ - ch.width / 2), int(GROUND - ch.height + 5)))
        d = ImageDraw.Draw(img)
        for (sx, sy, sr) in ((424, 1215, 17), (660, 1235, 22), (676, 1310, 13), (408, 1325, 11)):
            sparkle(d, sx, sy, sr)
    else:
        rnd = random.Random(f * 7919)
        shake = (m - 1) * 2.0
        jx = rnd.uniform(-shake, shake)
        bob = math.sin(t * 2 * math.pi * 1.2) * 4
        ch = CHAR_N
        ox, oy = cx_ - ch.width / 2 + jx, GROUND - ch.height + 5 + bob
        img.alpha_composite(ch, (int(ox), int(oy)))
        d = ImageDraw.Draw(img)
        # pupils follow the needle (he looks up at the meter)
        look = (xs[f] - half) / half  # -1..1
        for ex, ey in EYES:
            px = ox + (ex + look * 9) * CHAR_SCALE
            py = oy + (ey - 4) * CHAR_SCALE
            pr = 8 * CHAR_SCALE
            d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(28, 35, 64))
            hr = 2.6 * CHAR_SCALE
            d.ellipse((px - pr * 0.45 - hr, py - pr * 0.45 - hr, px - pr * 0.45 + hr, py - pr * 0.45 + hr), fill=(255, 255, 255))
        ndrops = 1 + int(m > 1.8) + int(m > 2.8)
        spots = [(-88, 128), (90, 112), (-100, 176)]
        for i in range(ndrops):
            sx, sy = spots[i][0] * CHAR_SCALE, spots[i][1] * CHAR_SCALE
            ph = ((t * 1.5 + i * 0.37) % 1.0)
            drop(d, cx_ + jx + sx, oy + sy + ph * 20, 0.9)
    # bottom text
    if crown:
        text_center(d, W / 2, Y_HOLD, "YOU FOUND THE CROWN", f_hold, YEL)
        text_center(d, W / 2, Y_SUB, "Screenshot it. Comment 100%.", f_sub, WHITE)
    elif f >= N - 22:
        text_center(d, W / 2, Y_HOLD, "MISSED IT? REWATCH.", f_hold, YEL)
        text_center(d, W / 2, Y_SUB, "Comment your %.", f_sub, WHITE)
    else:
        text_center(d, W / 2, Y_HOLD, "HOLD THE SCREEN TO PAUSE", f_hold, WHITE)
        text_center(d, W / 2, Y_SUB, "Only 1 frame hits 100%. Find it.", f_sub, YEL)
    return img.convert("RGB")

# ---------- audio ----------
def make_audio(path):
    SR = 44100
    n = int(SR * DUR)
    t = np.arange(n) / SR
    m = 1.0 + 3.2 * np.minimum(t / 14.0, 1.0) ** 1.7
    out = np.zeros(n)
    rng = np.random.default_rng(7)
    # riser pad
    f0 = 55 * (1 + (m - 1) / 3.2)
    ph = 2 * np.pi * np.cumsum(f0) / SR
    out += 0.07 * (np.sin(ph) + 0.5 * np.sin(2.003 * ph) + 0.3 * np.sin(3.01 * ph)) * (0.5 + 0.5 * (m - 1) / 3.2)
    # beat: tempo follows the needle speed, 100 -> 180 bpm
    bpm = 100 + 80 * (m - 1) / 3.2
    beat = np.cumsum(bpm / 60) / SR
    halfbeat = beat * 2
    beat_idx = np.where(np.diff(np.floor(beat)) > 0)[0] + 1
    hat_idx = np.where(np.diff(np.floor(halfbeat)) > 0)[0] + 1
    kl = int(0.2 * SR)
    kt = np.arange(kl) / SR
    kick = np.sin(2 * np.pi * np.cumsum(45 + 95 * np.exp(-kt / 0.03)) / SR) * np.exp(-kt / 0.09)
    hl = int(0.04 * SR)
    hat_env = np.exp(-np.arange(hl) / (0.008 * SR))
    bass_notes = [55.0, 55.0, 65.41, 49.0]
    bl = int(0.22 * SR)
    bt = np.arange(bl) / SR
    for j, i in enumerate(beat_idx):
        e = min(i + kl, n); out[i:e] += 0.55 * kick[:e - i]
        fr = bass_notes[(j // 2) % 4]
        bass = (np.sin(2 * np.pi * fr * bt) + 0.35 * np.sin(4 * np.pi * fr * bt)) * np.minimum(1, bt / 0.005) * np.exp(-bt / 0.12)
        e = min(i + bl, n); out[i:e] += 0.22 * bass[:e - i]
    for j, i in enumerate(hat_idx):
        if j % 2 == 0:
            continue  # off-beats only
        e = min(i + hl, n)
        noise = rng.uniform(-1, 1, e - i)
        noise = np.diff(np.concatenate([[0], noise]))  # crude high-pass
        out[i:e] += 0.16 * hat_env[:e - i] * noise
    # thock on wall bounce
    tl = int(0.1 * SR)
    tenv = np.exp(-np.arange(tl) / (0.02 * SR))
    for b in bounces:
        i = int(b / FPS * SR)
        e = min(i + tl, n)
        k = e - i
        fr = 300 * np.exp(-np.arange(k) / (0.03 * SR)) + 110
        out[i:e] += 0.3 * tenv[:k] * np.sin(2 * np.pi * np.cumsum(fr) / SR)
    # end buzzer
    i = int((N - 22) / FPS * SR)
    k = min(int(0.45 * SR), n - i)
    zt = np.arange(k) / SR
    buzz = 0.5 * np.sign(np.sin(2 * np.pi * 98 * zt)) + 0.5 * np.sign(np.sin(2 * np.pi * 103 * zt))
    out[i:i + k] += 0.2 * buzz * np.minimum(1, zt / 0.01) * np.exp(-zt / 0.3)
    fade = int(0.02 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    out = np.tanh(out * 1.4)
    out = out / np.max(np.abs(out)) * 0.9
    pcm = (out * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.stack([pcm, pcm], axis=1).tobytes())

if __name__ == "__main__":
    print(f"crown frame {CROWN_F} t={CROWN_F / FPS:.3f}s speed {mult(CROWN_F / FPS):.2f}x; "
          f"neighbours {pct_text(CROWN_F - 1)} {pct_text(CROWN_F + 1)}; best miss "
          f"{max(pct(f) for f in range(N) if f != CROWN_F):.2f}%; bounces {len(bounces)}; pops {pops}", flush=True)
    if PREVIEW:
        for fs in PREVIEW.split(","):
            fi = int(fs)
            frame(fi).save(os.path.join(OUT_DIR, f"preview_{fi:03d}.png"))
        sys.exit(0)
    vtmp = os.path.join(OUT_DIR, "video_only.part.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "18", "-pix_fmt", "yuv420p", vtmp], stdin=subprocess.PIPE)
    for f in range(N):
        p.stdin.write(frame(f).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("video encode failed")
    wav = os.path.join(OUT_DIR, "audio.wav")
    make_audio(wav)
    ftmp = os.path.join(OUT_DIR, "meter-mode.part.mp4")
    rc = subprocess.call(["ffmpeg", "-y", "-loglevel", "error", "-i", vtmp, "-i", wav, "-map", "0:v", "-map", "1:a",
                          "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", ftmp])
    if rc != 0:
        sys.exit("mux failed")
    os.replace(ftmp, OUT)
    print("ok", OUT)
