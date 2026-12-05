"""DOPAMINE RANK CHECK: what's your daily screen time? swolestarter rank-check Reel. 1080x1920, 30 fps.
8 ranks from BRAINROT (12h a day) up to MONK MODE (under 1h). The guy goes from phone zombie to crowned.
Pillow visuals + kokoro voiceover (bm_george) + the series sound kit (make3).
usage (from render/):  python dopamine.py            -> OUT_DIR/dopamine-rank-check.mp4
                       PREVIEW=0.5,4.0 python dopamine.py -> PNG stills at those seconds
"""
import json, math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import make3 as M

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_dopamine"))
os.makedirs(OUT, exist_ok=True)
FINAL = os.path.join(OUT, "dopamine-rank-check.mp4")
FONT_DIR = os.environ.get("FONT_DIR", os.path.join(HERE, "fonts"))
ANTON = os.path.join(FONT_DIR, "Anton-Regular.ttf")
POP_B = os.path.join(FONT_DIR, "Poppins-Bold.ttf")
SR = M.SR
W, H, FPS = 1080, 1920, 30
PI = math.pi

BG = (11, 11, 12)
ACC = (238, 93, 52)
INK = (26, 20, 16)
WHITE = (246, 244, 238)
DIM = (128, 128, 136)
TRACK = (42, 42, 46)
GOLD = (255, 204, 51)

# name, spoken, from (min), to (min), colour
RANKS = [
    ("BRAINROT", "Brain rot.", 720, 480, (150, 152, 165)),
    ("ZOMBIE", "Zombie.", 479, 360, (214, 134, 62)),
    ("ADDICTED", "Addicted.", 359, 300, (205, 212, 224)),
    ("HOOKED", "Hooked.", 299, 240, GOLD),
    ("NORMIE", "Normie.", 239, 180, (70, 224, 200)),
    ("FOCUSED", "Focused.", 179, 120, (96, 180, 255)),
    ("LOCKED IN", "Locked in.", 119, 60, (190, 112, 255)),
    ("MONK MODE", "Monk mode!", 59, 0, (255, 64, 40)),
]
NR = len(RANKS)
HOOK_VO = "What's your dopamine rank? Check your screen time."
END_VO = "Comment your rank, then send this to a mate."
SERIES = "DOPAMINE RANK CHECK"
# exact sounds for lines the voice gets wrong: en-gb reads "dopamine" as DOP-a-meen, we want DOH-puh-meen
VO_PHONEMES = {HOOK_VO: "wˌɒts jɔː dˈəʊpɐmˌiːn ɹˈaŋk? tʃˈɛk jɔː skɹˈiːn tˈaɪm."}
VO_RESPELL = {HOOK_VO: "What's your dohpameen rank? Check your screen time."}

def F(path, size):
    return ImageFont.truetype(path, int(size))

_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))

def fit(txt, path, size, max_w):
    s = size
    while s > 10 and _D.textlength(txt, font=F(path, s)) > max_w:
        s -= 2
    return F(path, s)

def ctext(d, y, txt, path, size, fill, max_w=980):
    f = fit(txt, path, size, max_w)
    bb = d.textbbox((0, 0), txt, font=f)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], y - bb[1]), txt, font=f, fill=fill)

def box_text(d, y, h, txt, size, fill, max_w):
    f = fit(txt, ANTON, size, max_w)
    bb = d.textbbox((0, 0), txt, font=f)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], y + h / 2 - (bb[1] + bb[3]) / 2), txt, font=f, fill=fill)

def ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3

def shake(t, amp):
    return amp * (math.sin(t * 91.3) * 0.6 + math.sin(t * 57.1 + 1.3) * 0.4)

# ---------- backgrounds ----------
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
_VIG = (1 - 0.45 * np.clip(np.sqrt(((_xx - W / 2) / W) ** 2 + ((_yy - H / 2) / H) ** 2) * 1.6, 0, 1) ** 2)[..., None]
_bg_cache = {}

def bg(col, cy, rad, a):
    key = (col, cy, rad, round(a, 3))
    if key not in _bg_cache:
        d = np.sqrt((_xx - W / 2) ** 2 + ((_yy - cy) / 1.15) ** 2) / rad
        k = (np.clip(1 - d, 0, 1) ** 1.6 * a)[..., None]
        img = np.array(BG, np.float32) * (1 - k) + np.array(col, np.float32) * k
        _bg_cache[key] = Image.fromarray(np.clip(img * _VIG, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        if len(_bg_cache) > 40:
            _bg_cache.pop(next(iter(_bg_cache)))
    return _bg_cache[key].copy()

# ---------- shapes ----------
def hexagon(cx, cy, r, rot=90):
    return [(cx + r * math.cos(math.radians(rot + 60 * i)), cy + r * math.sin(math.radians(rot + 60 * i))) for i in range(6)]

def star(cx, cy, r1, r2, n=5, rot=-90):
    return [(cx + (r1 if i % 2 == 0 else r2) * math.cos(math.radians(rot + i * 180 / n)),
             cy + (r1 if i % 2 == 0 else r2) * math.sin(math.radians(rot + i * 180 / n))) for i in range(n * 2)]

def draw_crown(d, cx, base_y, w, h, fill=GOLD, outline=(43, 29, 20), ow=4):
    x0, x1, top = cx - w / 2, cx + w / 2, base_y - h
    poly = [(x0, base_y), (x0, top), (cx - w / 4, base_y - h * 0.45), (cx, top - h * 0.12),
            (cx + w / 4, base_y - h * 0.45), (x1, top), (x1, base_y)]
    d.polygon(poly, fill=fill, outline=outline, width=ow)
    br = w * 0.07
    for (px, py) in (poly[1], poly[3], poly[5]):
        d.ellipse((px - br, py - br, px + br, py + br), fill=fill, outline=outline, width=max(2, ow - 1))
    jr = w * 0.06
    d.ellipse((cx - jr, base_y - h * 0.32 - jr, cx + jr, base_y - h * 0.32 + jr), fill=(232, 70, 60))

def badge(img, cx, cy, r, i):
    d = ImageDraw.Draw(img)
    col = RANKS[i][4]
    boss = i == NR - 1
    d.polygon(hexagon(cx, cy, r + 6), fill=(245, 245, 245))
    d.polygon(hexagon(cx, cy, r), fill=col)
    inner = (36, 26, 30) if boss else tuple(int(c * 0.35 + 235 * 0.65) for c in col)
    d.polygon(hexagon(cx, cy, r * 0.72), fill=inner)
    if boss:
        draw_crown(d, cx, cy + r * 0.26, r * 0.78, r * 0.52, fill=col, outline=(20, 14, 14), ow=3)
    else:
        d.polygon(star(cx, cy + 1, r * 0.36, r * 0.15), fill=(25, 25, 28))

def sparkle(d, x, y, r, col=GOLD):
    d.polygon([(x, y - r), (x + r * .25, y - r * .25), (x + r, y), (x + r * .25, y + r * .25),
               (x, y + r), (x - r * .25, y + r * .25), (x - r, y), (x - r * .25, y - r * .25)], fill=col)

def heart(d, x, y, r, col):
    d.ellipse((x - r, y - r * 0.9, x, y + r * 0.1), fill=col)
    d.ellipse((x, y - r * 0.9, x + r, y + r * 0.1), fill=col)
    d.polygon([(x - r * 0.98, y - r * 0.25), (x + r * 0.98, y - r * 0.25), (x, y + r)], fill=col)

# ---------- character (sprite units: 380 x 520, head centre 190,170) ----------
S = 3
OUTL = (43, 29, 20)
SKIN = (243, 154, 58)
PHONE = (32, 36, 48)

def P(*v):
    return tuple(x * S for x in v)

def capsule(d, p0, p1, w, fill):
    for ww, col in ((w + 6, OUTL), (w, fill)):
        d.line([P(*p0), P(*p1)], fill=col, width=int(ww * S))
        for p in (p0, p1):
            r = ww / 2
            d.ellipse(P(p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=col)

def oval(d, box, fill, ow=3):
    d.ellipse(P(*box), fill=fill, outline=OUTL, width=ow * S)

def rrect(d, box, r, fill, ow=3):
    d.rounded_rectangle(P(*box), radius=r * S, fill=fill, outline=OUTL, width=ow * S)

def hand(d, x, y, r=22):
    oval(d, (x - r, y - r, x + r, y + r), SKIN)

def phone(d, cx, cy, w, h, ang=0):
    # back of the phone facing us, with a glow spilling from the screen side
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    poly = [P(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]
    d.polygon(poly, fill=PHONE, outline=OUTL, width=3 * S)
    lx, ly = -w / 2 + 11, -h / 2 + 11
    d.ellipse(P(cx + lx * ca - ly * sa - 5, cy + lx * sa + ly * ca - 5, cx + lx * ca - ly * sa + 5, cy + lx * sa + ly * ca + 5), fill=(90, 96, 112))

def dumbbell(d, cx, cy):
    rrect(d, (cx - 34, cy - 5, cx + 34, cy + 5), 3, (120, 124, 132))
    for sx in (-1, 1):
        rrect(d, (cx + sx * 34 - 9, cy - 22, cx + sx * 34 + 9, cy + 22), 4, (58, 62, 70))

def make_char(cfg):
    cw, chh = 380, 520
    im = Image.new("RGBA", (cw * S, chh * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    arms = cfg["arms"]
    hx, hy = 190, 170 + cfg.get("slouch", 0)
    # arms behind the body
    if arms == "up":
        for sgn in (-1, 1):
            capsule(d, (190 + sgn * 48, 268), (190 + sgn * 92, 104), 32, SKIN)
            hand(d, 190 + sgn * 94, 93)
    elif arms == "flex":
        for sgn in (-1, 1):
            capsule(d, (190 + sgn * 46, 262), (190 + sgn * 104, 250), 36, SKIN)
            capsule(d, (190 + sgn * 104, 250), (190 + sgn * 98, 178), 30, SKIN)
            oval(d, (190 + sgn * 76 - 22, 228, 190 + sgn * 76 + 22, 262), SKIN)  # biceps
            hand(d, 190 + sgn * 98, 170, 23)
    if arms in ("phone_hand", "phone_down", "curl"):
        capsule(d, (246, 258), (262, 350), 30, SKIN)          # his left arm hangs
        hand(d, 264, 358)
    if arms in ("phone_down", "curl"):
        capsule(d, (134, 258), (118, 350), 30, SKIN) if arms == "phone_down" else None
    # legs, shoes, shorts, torso
    rrect(d, (147, 400, 181, 472), 4, SKIN)
    rrect(d, (199, 400, 233, 472), 4, SKIN)
    oval(d, (126, 456, 188, 494), (247, 247, 244))
    oval(d, (192, 456, 254, 494), (247, 247, 244))
    rrect(d, (130, 342, 250, 412), 7, (51, 58, 68))
    d.line([P(190, 384), P(190, 412)], fill=OUTL, width=3 * S)
    rrect(d, (137, 236, 243, 350), 10, (243, 240, 232))
    if arms == "phone_down":
        phone(d, 112, 384, 34, 60, 8)
        hand(d, 116, 360)
    # head
    oval(d, (hx - 78, hy - 78, hx + 78, hy + 78), SKIN)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rectangle(P(90, hy - 60, 290, hy - 28), fill=(250, 248, 244, 255))
    ld.rectangle(P(90, hy - 52, 290, hy - 47), fill=(240, 120, 80, 255))
    ld.rectangle(P(90, hy - 40, 290, hy - 35), fill=(240, 120, 80, 255))
    ld.line([P(90, hy - 60), P(290, hy - 60)], fill=OUTL, width=3 * S)
    ld.line([P(90, hy - 28), P(290, hy - 28)], fill=OUTL, width=3 * S)
    if cfg.get("glow"):
        ld.ellipse(P(hx - 70, hy + 4, hx + 70, hy + 96), fill=(120, 200, 255, 105))
    ld.ellipse(P(hx - 64, hy + 30, hx - 36, hy + 43), fill=(240, 110, 110, 140))
    ld.ellipse(P(hx + 36, hy + 30, hx + 64, hy + 43), fill=(240, 110, 110, 140))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse(P(hx - 75.5, hy - 75.5, hx + 75.5, hy + 75.5), fill=255)
    layer.putalpha(Image.fromarray(np.minimum(np.array(layer.split()[3]), np.array(mask))))
    im.alpha_composite(layer)
    d = ImageDraw.Draw(im)
    d.ellipse(P(hx - 78, hy - 78, hx + 78, hy + 78), outline=OUTL, width=3 * S)
    # eyes
    eyes = cfg["eyes"]
    for sgn in (-1, 1):
        ex, ey = hx + sgn * 30, hy + 6
        if eyes == "happy":
            d.arc(P(ex - 17, ey - 8, ex + 17, ey + 20), 200, 340, fill=OUTL, width=5 * S)
            continue
        oval(d, (ex - 21, ey - 20, ex + 21, ey + 22), (255, 255, 255))
        if eyes == "spiral":
            pts = []
            for k in range(60):
                a = k * 0.42 * (1 if sgn > 0 else -1)
                r = 1.5 + k * 0.28
                pts.append(P(ex + r * math.cos(a), ey + 1 + r * math.sin(a)))
            d.line(pts, fill=(28, 35, 64), width=int(3.2 * S), joint="curve")
        else:
            dx, dy = {"down": (0, 9), "dead": (0, 10), "side": (-8, 8), "neutral": (0, 2),
                      "determined": (0, 1)}[eyes]
            d.ellipse(P(ex + dx - 8, ey + dy - 8, ex + dx + 8, ey + dy + 8), fill=(28, 35, 64))
            d.ellipse(P(ex + dx - 5, ey + dy - 6, ex + dx - 1, ey + dy - 2), fill=(255, 255, 255))
            if eyes == "dead":   # heavy lids
                d.chord(P(ex - 21, ey - 20, ex + 21, ey + 22), 180, 360, fill=SKIN, outline=OUTL, width=3 * S)
                d.line([P(ex - 20, ey + 1), P(ex + 20, ey + 1)], fill=OUTL, width=3 * S)
        bags = cfg.get("bags", 0)
        if bags:
            for b in range(bags):
                d.arc(P(ex - 18, ey + 12 + b * 6, ex + 18, ey + 30 + b * 6), 20, 160, fill=(122, 74, 120), width=3 * S)
    brows = cfg.get("brows", "none")
    if brows == "angry":
        d.line([P(hx - 49, hy - 22), P(hx - 16, hy - 13)], fill=OUTL, width=6 * S)
        d.line([P(hx + 16, hy - 13), P(hx + 49, hy - 22)], fill=OUTL, width=6 * S)
    elif brows == "worried":
        d.line([P(hx - 49, hy - 18), P(hx - 18, hy - 26)], fill=OUTL, width=5 * S)
        d.line([P(hx + 18, hy - 26), P(hx + 49, hy - 18)], fill=OUTL, width=5 * S)
    elif brows == "flat":
        d.line([P(hx - 48, hy - 22), P(hx - 16, hy - 22)], fill=OUTL, width=5 * S)
        d.line([P(hx + 16, hy - 22), P(hx + 48, hy - 22)], fill=OUTL, width=5 * S)
    mouth = cfg.get("mouth", "flat")
    if mouth == "slack":
        oval(d, (hx - 12, hy + 40, hx + 12, hy + 68), (142, 43, 43))
    elif mouth == "o":
        oval(d, (hx - 10, hy + 36, hx + 10, hy + 60), (142, 43, 43))
    elif mouth == "flat":
        d.line([P(hx - 14, hy + 50), P(hx + 14, hy + 50)], fill=OUTL, width=5 * S)
    elif mouth == "smirk":
        d.arc(P(hx - 20, hy + 30, hx + 22, hy + 56), 20, 150, fill=OUTL, width=5 * S)
    elif mouth == "smile":
        d.pieslice(P(hx - 20, hy + 26, hx + 20, hy + 66), 0, 180, fill=(142, 43, 43), outline=OUTL, width=3 * S)
        d.chord(P(hx - 10, hy + 44, hx + 10, hy + 62), 0, 180, fill=(240, 120, 130))
    if cfg.get("crown"):
        draw_crown(d, hx * S, (hy - 66) * S, 92 * S, 56 * S, ow=3 * S)
    # arms in front
    if arms == "phone_face":
        py = 258 + cfg.get("slouch", 0) * 0.5
        capsule(d, (118, 336), (164, py + 30), 32, SKIN)
        capsule(d, (262, 336), (216, py + 30), 32, SKIN)
        phone(d, 190, py, 64, 104)
        hand(d, 162, py + 32)
        hand(d, 218, py + 32)
    elif arms == "phone_hand":
        capsule(d, (120, 338), (156, 290), 32, SKIN)
        phone(d, 160, 262, 50, 84, -10)
        hand(d, 156, 292)
    elif arms == "curl":
        capsule(d, (134, 258), (106, 322), 32, SKIN)        # upper arm out
        capsule(d, (106, 322), (118, 252), 30, SKIN)        # forearm up
        dumbbell(d, 118, 236)
        hand(d, 118, 246, 21)
    im = im.resize((cw, chh), Image.LANCZOS)
    a = im.split()[3]
    out = Image.new("RGBA", (cw, chh), (0, 0, 0, 0))
    out.paste(Image.new("RGBA", (cw, chh), (250, 250, 248, 255)), (0, 0), a.filter(ImageFilter.MaxFilter(13)))
    out.alpha_composite(im)
    return out

POSES = [
    dict(arms="phone_face", eyes="spiral", bags=2, slouch=16, mouth="slack", glow=True),
    dict(arms="phone_face", eyes="dead", bags=2, slouch=11, mouth="flat", glow=True),
    dict(arms="phone_face", eyes="down", bags=1, slouch=6, mouth="o", glow=True, brows="worried"),
    dict(arms="phone_hand", eyes="side", bags=1, mouth="flat"),
    dict(arms="phone_down", eyes="neutral", mouth="flat", brows="flat"),
    dict(arms="curl", eyes="determined", mouth="flat", brows="angry"),
    dict(arms="flex", eyes="determined", mouth="smirk", brows="angry"),
    dict(arms="up", eyes="happy", mouth="smile", crown=True),
]
# where the phone is (sprite units) for the dopamine hits flying out of it
PHONE_AT = [(190, 266), (190, 263), (190, 261), (160, 262), (112, 384), None, None, None]
SPRITES = [make_char(c) for c in POSES]

def put_char(img, i, cx, ground, scale, t, jx=0.0, jy=0.0):
    spr = SPRITES[i]
    if scale != 1.0:
        spr = spr.resize((int(spr.width * scale), int(spr.height * scale)), Image.LANCZOS)
    sway = 0.0
    if i <= 2:
        sway = math.sin(t * 2 * PI * 0.7) * (5 - i) * scale
    bob = math.sin(t * 2 * PI * (1.6 if i >= 5 else 1.0)) * (6 if i >= 5 else 3) * scale
    ox = cx - spr.width / 2 + sway + jx
    oy = ground - spr.height + 6 * scale + bob + jy
    img.alpha_composite(spr, (int(ox), int(oy)))
    return ox, oy

def dopamine_hits(img, i, ox, oy, scale, t):
    """little like / notification bubbles flying out of the phone: the dopamine."""
    if PHONE_AT[i] is None or i > 3:
        return
    px, py = ox + PHONE_AT[i][0] * scale, oy + (PHONE_AT[i][1] - 40) * scale
    rate = [9.0, 6.5, 4.5, 2.6][i]
    life = 0.9
    d = ImageDraw.Draw(img)
    k0 = int((t - life) * rate) - 1
    for k in range(max(0, k0), int(t * rate) + 1):
        born = k / rate
        u = (t - born) / life
        if not (0 <= u < 1):
            continue
        rnd = random.Random(k * 31 + i * 977)
        side = -1 if k % 2 == 0 else 1
        ang = -PI / 2 + side * rnd.uniform(0.75, 1.35)
        dist = (110 + rnd.uniform(0, 150)) * scale * (0.25 + 0.75 * ease(u))
        x = px + side * 85 * scale + math.cos(ang) * dist
        y = py + math.sin(ang) * dist - 50 * scale * u
        r = (20 + 6 * math.sin(min(1, u * 4) * PI)) * scale
        a = int(255 * (1 - max(0, u - 0.6) / 0.4))
        kind = rnd.random()
        lay = Image.new("RGBA", (int(r * 4), int(r * 4)), (0, 0, 0, 0))
        ldd = ImageDraw.Draw(lay)
        c = r * 2
        ldd.ellipse((c - r, c - r, c + r, c + r), fill=(240, 52, 72, a))
        if kind < 0.55:
            heart(ldd, c, c, r * 0.5, (255, 255, 255, a))
        else:
            txt = rnd.choice(["+1", "99+", "+5"])
            f = F(POP_B, r * (0.8 if len(txt) < 3 else 0.62))
            bb = ldd.textbbox((0, 0), txt, font=f)
            ldd.text((c - (bb[2] - bb[0]) / 2 - bb[0], c - (bb[3] - bb[1]) / 2 - bb[1]), txt, font=f, fill=(255, 255, 255, a))
        img.alpha_composite(lay, (int(x - c), int(y - c)))

def pill(d, y, txt):
    f = F(POP_B, 36)
    w = d.textlength(txt, font=f)
    d.rounded_rectangle((W / 2 - w / 2 - 36, y, W / 2 + w / 2 + 36, y + 66), radius=33, fill=(36, 36, 40))
    bb = d.textbbox((0, 0), txt, font=f)
    d.text((W / 2 - w / 2, y + 33 - (bb[1] + bb[3]) / 2), txt, font=f, fill=WHITE)

def rays(img, cx, cy, t, col, alpha):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for k in range(14):
        a0 = t * 0.6 + k * 2 * PI / 14
        ld.polygon([(cx, cy), (cx + 1400 * math.cos(a0), cy + 1400 * math.sin(a0)),
                    (cx + 1400 * math.cos(a0 + 0.12), cy + 1400 * math.sin(a0 + 0.12))], fill=col + (alpha,))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(6)))

# ---------- timeline ----------
def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(os.path.join(HERE, "tts", "kokoro.onnx"), os.path.join(HERE, "tts", "voices.bin"))
    lines = [HOOK_VO] + [r[1] for r in RANKS] + [END_VO]
    lens = []
    for i, line in enumerate(lines):
        speed = 1.1 if i == 0 else 1.25
        if line in VO_PHONEMES:
            try:
                s, sr = k.create(VO_PHONEMES[line], voice=M.VOICE, speed=speed, lang="en-gb", is_phonemes=True)
            except TypeError:  # older kokoro-onnx without is_phonemes
                s, sr = k.create(VO_RESPELL[line], voice=M.VOICE, speed=speed, lang="en-gb")
        else:
            s, sr = k.create(line, voice=M.VOICE, speed=speed, lang="en-gb")
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(os.path.join(OUT, f"vo_{i}.npy"), s)
        lens.append(len(s) / SR)
    seg = round(max(0.84, max(lens[1:NR]) + 0.08), 2)
    beat = seg / 2
    hook = beat * math.ceil((lens[0] + 0.15) / beat)
    boss = beat * max(4, math.ceil((lens[NR] + 0.8) / beat))
    end = beat * math.ceil((lens[NR + 1] + 0.5) / beat)
    tl = dict(hook=hook, segs=[seg] * (NR - 1) + [boss], end=end, beat=beat, vo=lens)
    json.dump(tl, open(os.path.join(OUT, "timeline.json"), "w"))
    print("total %.2fs beat %.3fs" % (hook + seg * (NR - 1) + boss + end, beat), [round(x, 2) for x in lens], flush=True)
    return tl

def rank_at(tl, t):
    starts = np.cumsum([0] + tl["segs"][:-1])
    i = int(min(NR - 1, np.searchsorted(starts, t, side="right") - 1))
    return i, t - starts[i], tl["segs"][i]

def fmt(mins):
    return "%dH %02dM" % (mins // 60, mins % 60)

# ---------- scenes ----------
f_count = F(ANTON, 300)
CS = 1.15  # character scale in the rank and end scenes

def scene_hook(tl, t):
    img = bg((78, 34, 12), 1300, 820, 1.0)
    ox, oy = put_char(img, 0, 540, 1430, 0.66, t)
    dopamine_hits(img, 0, ox, oy, 0.66, t)
    d = ImageDraw.Draw(img)
    d.line([(300, 1432), (780, 1432)], fill=(110, 104, 98), width=4)
    pill(d, 108, SERIES)
    ctext(d, 214, "WHAT'S YOUR", ANTON, 128, WHITE)
    d.rectangle((110, 372, 970, 548), fill=ACC)
    box_text(d, 372, 176, "DOPAMINE RANK?", 150, INK, 820)
    f = F(ANTON, 44)
    for j in range(NR):
        at = 0.06 * j
        if t < at:
            continue
        k = ease((t - at) / 0.14)
        name, col = RANKS[j][0], RANKS[j][4]
        top = j == NR - 1
        y = 600 + (NR - 1 - j) * 74
        if top:
            col = tuple(int(v * (0.75 + 0.25 * math.sin(t * 14))) for v in col)
        d.rounded_rectangle((152, y, 152 + max(60, (300 + 66 * j) * k), y + 64), 14, fill=col)
        if k > 0.7:
            txt = "? ? ?" if top else name
            bb = d.textbbox((0, 0), txt, font=f)
            d.text((176 - bb[0], y + 32 - (bb[1] + bb[3]) / 2), txt, font=f, fill=INK)
    if t > 0.75:   # pointer at ADDICTED
        k = ease((t - 0.75) / 0.2)
        j = 2
        y = 600 + (NR - 1 - j) * 74 + 32
        x = 152 + 300 + 66 * j + 26 + (1 - k) * 60
        d.polygon([(x, y), (x + 22, y - 15), (x + 22, y + 15)], fill=GOLD)
        bb = d.textbbox((0, 0), "BE HONEST", font=F(ANTON, 46))
        d.text((x + 34 - bb[0], y - (bb[1] + bb[3]) / 2), "BE HONEST", font=F(ANTON, 46), fill=WHITE)
    ctext(d, 1470, "Check your screen time.", POP_B, 50, WHITE)
    return img

def scene_ranks(tl, t):
    i, lt, D = rank_at(tl, t)
    name, _, hi, lo, col = RANKS[i]
    boss = i == NR - 1
    img = bg(GOLD if boss else col, 1180, 560 + 30 * i, 0.10 + 0.04 * i if not boss else 0.42)
    if boss:
        rays(img, 540, 1180, t, GOLD, 34)
    if lt < 0.16:
        fl = Image.new("RGBA", (W, H), col + (int(56 * (1 - lt / 0.16)),))
        img.alpha_composite(fl)
    jx = jy = 0.0
    if lt < 0.12:
        jx, jy = shake(t * 3, 7), shake(t * 3 + 2, 7)
    ox, oy = put_char(img, i, 540, 1400, CS, t, jx, jy)
    dopamine_hits(img, i, ox, oy, CS, lt + i * 3.1)
    d = ImageDraw.Draw(img)
    if boss:
        for (sx, sy, sr, ph) in ((300, 980, 26, 0.0), (785, 1030, 32, 0.4), (815, 1210, 18, 0.8), (270, 1240, 16, 0.2)):
            s_ = sr * (0.6 + 0.4 * abs(math.sin(t * 5 + ph * 6)))
            sparkle(d, sx, sy, s_)
    d.line([(262, 1402), (819, 1402)], fill=(110, 104, 98), width=4)
    pill(d, 108, SERIES)
    ctext(d, 204, "HOW MUCH SCREEN TIME A DAY?", ANTON, 66, DIM)
    if boss:
        count = "UNDER 1H"
    else:
        span = hi - lo
        count = fmt(int(round(hi - span * min(1.0, lt / (D * 0.9)))))
    fc = fit(count, ANTON, 300, 940)
    bb = d.textbbox((0, 0), count, font=fc)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], 600 - bb[3]), count, font=fc, fill=GOLD if boss else WHITE)
    fn = fit(name, ANTON, 150, 620)
    tw = d.textlength(name, font=fn)
    br, cy = 58, 704
    x0 = (W - (2 * br + 34 + tw)) / 2
    if lt < 0.35:
        k = lt / 0.35
        rr = br * (1 + 2.2 * k)
        d.ellipse((x0 + br - rr, cy - rr, x0 + br + rr, cy + rr), outline=col, width=int(12 * (1 - k) + 2))
    badge(img, x0 + br, cy, br * (1 + 0.25 * math.sin(PI * min(1.0, lt / 0.25))), i)
    d = ImageDraw.Draw(img)
    nb = d.textbbox((0, 0), name, font=fn)
    d.text((x0 + 2 * br + 34 - nb[0], cy - (nb[1] + nb[3]) / 2), name, font=fn, fill=col)
    w, gap = 96, 10
    lx = (W - (NR * w + (NR - 1) * gap)) / 2
    for j in range(NR):
        on = j < i or (j == i and lt > 0.06)
        d.rounded_rectangle((lx + j * (w + gap), 812, lx + j * (w + gap) + w, 842), 9, fill=RANKS[j][4] if on else TRACK)
    ctext(d, 1440, "Check your screen time. Be honest.", POP_B, 52, WHITE)
    ctext(d, 1514, "Lowest rank does 20 push-ups.", POP_B, 46, col)
    return img

def scene_end(tl, t):
    v = tl["vo"][NR + 1]
    img = bg(GOLD, 1200, 520, 0.16)
    put_char(img, 6, 540, 1400, CS, t)
    d = ImageDraw.Draw(img)
    d.line([(262, 1402), (819, 1402)], fill=(110, 104, 98), width=4)
    ctext(d, 200 + (1 - ease(t / 0.2)) * 90, "COMMENT", ANTON, 190, WHITE)
    if t > 0.22:
        b = ease((t - 0.22) / 0.2)
        bw = int(900 * b)
        d.rectangle(((W - bw) // 2, 452, (W + bw) // 2, 652), fill=ACC)
        if b > 0.6:
            box_text(d, 452, 200, "YOUR RANK", 170, INK, 820)
    if t > 0.08 + v * 0.3:
        ctext(d, 694, "then send this to a mate", POP_B, 58, WHITE)
    if t > 0.08 + v * 0.75:
        ctext(d, 772, "Brainrot does 20 push-ups", POP_B, 54, GOLD)
    if t > 0.35:
        d.rounded_rectangle((130, 1446, 950, 1530), 20, fill=ACC)
        box_text(d, 1446, 84, "FOLLOW FOR MORE RANK CHECKS", 60, INK, 760)
    return img

def frame_at(tl, T):
    hook, segs, end = tl["hook"], tl["segs"], tl["end"]
    if T < hook:
        return scene_hook(tl, T)
    if T < hook + sum(segs):
        return scene_ranks(tl, T - hook)
    return scene_end(tl, T - hook - sum(segs))

# ---------- audio (series kit) ----------
def chirp(f0, f1, dur=0.14):
    t = M.tv(dur)
    f = f0 + (f1 - f0) * (t / dur) ** 0.7
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, t * 300) * np.exp(-t * 9) * 0.3

def blip(freq):
    t = M.tv(0.03)
    return np.sin(2 * np.pi * freq * t) * np.exp(-t * 150) * 0.14

def stab(freqs, dur=0.8):
    t = M.tv(dur)
    s = sum(2 * ((t * f) % 1) - 1 for f in freqs)
    return M.lp(s, 0.2) * np.exp(-t * 5) * np.minimum(1, t * 400) * 0.12

def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    hook, segs, beat = tl["hook"], tl["segs"], tl["beat"]
    starts = hook + np.cumsum([0] + segs[:-1])
    boss0, end0 = starts[-1], hook + sum(segs)
    roots = [-31, -34, -29, -27]
    melody = [12, 19, 15, 19, 12, 17, 15, 10]
    b = 0
    while b * beat < total:
        at = b * beat
        full = at >= hook - 1e-6
        rel = int(round((at - hook) / beat)) if full else b
        bar, pos = divmod(rel, 4)
        root = roots[bar % 4]
        hot = boss0 - 1e-6 <= at < end0 - 1e-6
        for e in range(2):
            M.put(music, M.pluck(M.hz(root + 36 + melody[(b * 2 + e) % 8])), at + e * beat / 2, 0.6 if full else 0.9)
        if full:
            if pos in (0, 2) or hot:
                M.put(music, M.k808(M.hz(root), beat * (1.6 if pos in (0, 2) else 0.9)), at, 1.0)
            if pos in (1, 3):
                M.put(music, M.snare(), at, 1.0)
                M.put(music, M.clap(), at, 1.0)
            steps = 6 if (pos == 3 and bar % 2 == 1) else (4 if hot else 2)
            for s in range(steps):
                M.put(music, M.hat(), at + s * beat / steps, 1.0 if s % 2 == 0 else 0.7)
        else:
            M.put(music, M.hat(), at + beat / 2, 0.6)
        b += 1
    M.put(music, M.riser(hook - 0.1), 0.1, 0.6)
    M.put(music, M.riser(segs[NR - 2]), starts[NR - 2], 0.7)
    vo_at = [0.05] + [s + 0.03 for s in starts] + [end0 + 0.08]
    for i, st in enumerate(vo_at):
        M.put(vo, np.load(os.path.join(OUT, f"vo_{i}.npy")), st, 1.0)
    M.put(sfx, M.impact(), 0.0, 0.5)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    for j in range(NR):
        M.put(sfx, blip(M.hz(2 * j)) * 2.5, 0.06 * j, 1.0)
    for i, st in enumerate(starts):
        M.put(sfx, M.whoosh(0.16), max(0, st - 0.1), 0.5)
        M.put(sfx, chirp(M.hz(-12 + 2 * i), M.hz(2 * i)), st, 1.0)
        M.put(sfx, M.ding(M.hz(-3 + 2 * i)), st + 0.02, 0.55)
        if i < NR - 1:   # the screen time counting down
            for c in range(10):
                M.put(sfx, blip(M.hz(12 + 1.5 * i)), st + segs[i] * 0.9 * c / 10, 1.0)
    M.put(sfx, M.impact(), hook, 0.8)
    M.put(sfx, M.impact(), boss0, 1.0)
    M.put(sfx, stab([M.hz(-21), M.hz(-14), M.hz(-9), M.hz(3)]), boss0, 1.0)
    M.put(sfx, M.sparkle(M.hz(15)), boss0 + 0.25, 0.7)
    M.put(sfx, M.impact(), end0, 0.6)
    M.put(sfx, M.pop(), end0 + 0.08 + tl["vo"][NR + 1] * 0.3, 0.8)
    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.55 * np.clip(env * 3, 0, 1)
    mix = music * 0.5 * duck + sfx * 0.6 * (1 - 0.3 * np.clip(env * 3, 0, 1)) + vo
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.2)
    mix /= np.max(np.abs(mix)) / 0.89
    out = os.path.join(OUT, "ranks.wav")
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out

def render(tl):
    total = tl["hook"] + sum(tl["segs"]) + tl["end"]
    nf = int(round(total * FPS))
    vtmp = os.path.join(OUT, "video.part.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", vtmp], stdin=subprocess.PIPE)
    for f in range(nf):
        p.stdin.write(frame_at(tl, f / FPS).convert("RGB").tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("video encode failed")
    wav = build_audio(tl, nf / FPS)
    ftmp = os.path.join(OUT, "final.part.mp4")
    rc = subprocess.call(["ffmpeg", "-y", "-loglevel", "error", "-i", vtmp, "-i", wav, "-map", "0:v", "-map", "1:a",
                          "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", ftmp])
    if rc != 0:
        sys.exit("mux failed")
    os.replace(ftmp, FINAL)
    print("ok", FINAL, "%.2fs" % (nf / FPS))

if __name__ == "__main__":
    tlp = os.path.join(OUT, "timeline.json")
    tl = json.load(open(tlp)) if (os.environ.get("REUSE_VO") and os.path.exists(tlp)) else make_vo()
    if os.environ.get("PREVIEW"):
        for s_ in os.environ["PREVIEW"].split(","):
            frame_at(tl, float(s_)).convert("RGB").save(os.path.join(OUT, "still_%05.2f.png" % float(s_)))
        sys.exit(0)
    render(tl)
