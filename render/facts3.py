"""SOUNDS FAKE BUT IT'S TRUE: 3 gym facts, countdown to #1. swolestarter Reel, 1080x1920, 30 fps.
#3 treadmills were invented (1818, William Cubitt) to punish prisoners  (Britannica: treadwheel)
#2 train only one arm and the other gets stronger too (cross-education)
#1 a man held a plank for 9:38:47 (Josef Sálek, Guinness, 20 May 2023) and started training in a prison cell
   (wrongly jailed in the UAE: Guinness World Records, NPR)
Pillow visuals + kokoro voiceover (bm_george) + the series sound kit (make3).
usage (from render/): python facts3.py -> OUT_DIR/three-facts.mp4  |  PREVIEW=1,5 python facts3.py
"""
import json, math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import make3 as M

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_facts3"))
os.makedirs(OUT, exist_ok=True)
FINAL = os.path.join(OUT, "three-facts.mp4")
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
RED = (240, 64, 48)

VO_LINES = [
    "Three gym facts that sound fake. Number one is insane.",
    "Number three. Treadmills were invented to punish prisoners.",
    "Now we pay for them.",
    "Number two. Train only your left arm, and your right arm gets stronger too.",
    "Number one. A man held a plank for nine hours and thirty eight minutes.",
    "And he started training in a prison cell.",
    "Which one did you know? Comment three, two, or one.",
]
VO_SPEED = [1.38, 1.32, 1.3, 1.36, 1.32, 1.22, 1.32]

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

_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
_VIG = (1 - 0.45 * np.clip(np.sqrt(((_xx - W / 2) / W) ** 2 + ((_yy - H / 2) / H) ** 2) * 1.6, 0, 1) ** 2)[..., None]
_bg_cache = {}

def bg(col, cy, rad, a):
    key = (col, cy, rad, round(a, 2))
    if key not in _bg_cache:
        d = np.sqrt((_xx - W / 2) ** 2 + ((_yy - cy) / 1.15) ** 2) / rad
        k = (np.clip(1 - d, 0, 1) ** 1.6 * a)[..., None]
        img = np.array(BG, np.float32) * (1 - k) + np.array(col, np.float32) * k
        _bg_cache[key] = Image.fromarray(np.clip(img * _VIG, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        if len(_bg_cache) > 30:
            _bg_cache.pop(next(iter(_bg_cache)))
    return _bg_cache[key].copy()

def draw_crown(d, cx, base_y, w, h, fill=GOLD, outline=(43, 29, 20), ow=4):
    x0, x1, top = cx - w / 2, cx + w / 2, base_y - h
    poly = [(x0, base_y), (x0, top), (cx - w / 4, base_y - h * 0.45), (cx, top - h * 0.12),
            (cx + w / 4, base_y - h * 0.45), (x1, top), (x1, base_y)]
    d.polygon(poly, fill=fill, outline=outline, width=ow)

# ---------- character pieces (sprite units, S x supersampled) ----------
S = 3
OUTL = (43, 29, 20)
SKIN = (243, 154, 58)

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

def finish(im, cw, chh):
    im = im.resize((cw, chh), Image.LANCZOS)
    a = im.split()[3]
    out = Image.new("RGBA", (cw, chh), (0, 0, 0, 0))
    out.paste(Image.new("RGBA", (cw, chh), (250, 250, 248, 255)), (0, 0), a.filter(ImageFilter.MaxFilter(13)))
    out.alpha_composite(im)
    return out

def head_front(im, hx, hy, face):
    d = ImageDraw.Draw(im)
    oval(d, (hx - 78, hy - 78, hx + 78, hy + 78), SKIN)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.rectangle(P(hx - 100, hy - 60, hx + 100, hy - 28), fill=(250, 248, 244, 255))
    ld.rectangle(P(hx - 100, hy - 52, hx + 100, hy - 47), fill=(240, 120, 80, 255))
    ld.rectangle(P(hx - 100, hy - 40, hx + 100, hy - 35), fill=(240, 120, 80, 255))
    ld.line([P(hx - 100, hy - 60), P(hx + 100, hy - 60)], fill=OUTL, width=3 * S)
    ld.line([P(hx - 100, hy - 28), P(hx + 100, hy - 28)], fill=OUTL, width=3 * S)
    ld.ellipse(P(hx - 64, hy + 30, hx - 36, hy + 43), fill=(240, 100, 100, 140))
    ld.ellipse(P(hx + 36, hy + 30, hx + 64, hy + 43), fill=(240, 100, 100, 140))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse(P(hx - 75.5, hy - 75.5, hx + 75.5, hy + 75.5), fill=255)
    lay.putalpha(Image.fromarray(np.minimum(np.array(lay.split()[3]), np.array(mask))))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    d.ellipse(P(hx - 78, hy - 78, hx + 78, hy + 78), outline=OUTL, width=3 * S)
    for sgn in (-1, 1):
        ex, ey = hx + sgn * 30, hy + 6
        if face == "happy":
            d.arc(P(ex - 17, ey - 8, ex + 17, ey + 20), 200, 340, fill=OUTL, width=5 * S)
            continue
        if face == "strain":
            d.line([P(ex - 14 * sgn, ey - 10), P(ex + 10 * sgn, ey), P(ex - 14 * sgn, ey + 10)], fill=OUTL, width=5 * S, joint="curve")
            continue
        big = 25 if face == "shock" else 21
        oval(d, (ex - big, ey - big, ex + big, ey + big), (255, 255, 255))
        pr = 6 if face == "shock" else 8
        dx = {"side": 7}.get(face, 0)
        dy = {"sad": 8, "side": -4}.get(face, 0)
        d.ellipse(P(ex + dx - pr, ey + dy - pr, ex + dx + pr, ey + dy + pr), fill=(28, 35, 64))
        d.ellipse(P(ex + dx - pr + 2, ey + dy - pr + 1, ex + dx - pr + 6, ey + dy - pr + 5), fill=(255, 255, 255))
    if face == "shock":
        d.arc(P(hx - 52, hy - 40, hx - 12, hy - 18), 200, 340, fill=OUTL, width=5 * S)
        d.arc(P(hx + 12, hy - 40, hx + 52, hy - 18), 200, 340, fill=OUTL, width=5 * S)
        oval(d, (hx - 17, hy + 32, hx + 17, hy + 72), (142, 43, 43))
        oval(d, (hx - 10, hy + 52, hx + 10, hy + 70), (240, 120, 130))
    elif face == "sad":
        d.line([P(hx - 49, hy - 18), P(hx - 18, hy - 26)], fill=OUTL, width=5 * S)
        d.line([P(hx + 18, hy - 26), P(hx + 49, hy - 18)], fill=OUTL, width=5 * S)
        d.arc(P(hx - 18, hy + 46, hx + 18, hy + 70), 200, 340, fill=OUTL, width=5 * S)
    elif face in ("determined", "side"):
        d.line([P(hx - 49, hy - 22), P(hx - 16, hy - 13)], fill=OUTL, width=6 * S)
        d.line([P(hx + 16, hy - 13), P(hx + 49, hy - 22)], fill=OUTL, width=6 * S)
        if face == "side":
            oval(d, (hx - 9, hy + 40, hx + 9, hy + 58), (142, 43, 43))
        else:
            d.line([P(hx - 14, hy + 50), P(hx + 14, hy + 50)], fill=OUTL, width=5 * S)
    elif face == "strain":
        rrect(d, (hx - 24, hy + 38, hx + 24, hy + 60), 6, (250, 250, 250))
        for x in (-12, 0, 12):
            d.line([P(hx + x, hy + 39), P(hx + x, hy + 59)], fill=OUTL, width=2 * S)
    elif face == "happy":
        d.pieslice(P(hx - 22, hy + 24, hx + 22, hy + 68), 0, 180, fill=(142, 43, 43), outline=OUTL, width=3 * S)
        d.chord(P(hx - 11, hy + 44, hx + 11, hy + 64), 0, 180, fill=(240, 120, 130))

def body_front(im, stripes=False, walk=0):
    """legs, shoes, shorts and vest. walk: -1 / 0 / 1 lifts one leg."""
    d = ImageDraw.Draw(im)
    for side, x0 in ((-1, 147), (1, 199)):
        lift = 18 if walk == side else 0
        rrect(d, (x0, 400, x0 + 34, 472 - lift), 4, SKIN)
        oval(d, (x0 - 21 + side * 2, 456 - lift, x0 + 41 + side * 2, 494 - lift), (247, 247, 244))
    rrect(d, (130, 342, 250, 412), 7, (51, 58, 68))
    d.line([P(190, 384), P(190, 412)], fill=OUTL, width=3 * S)
    rrect(d, (137, 236, 243, 350), 10, (243, 240, 232))
    if stripes:
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        for y in range(250, 350, 26):
            ld.rectangle(P(130, y, 250, y + 12), fill=(30, 30, 34, 255))
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).rounded_rectangle(P(140, 239, 240, 347), radius=8 * S, fill=255)
        lay.putalpha(Image.fromarray(np.minimum(np.array(lay.split()[3]), np.array(m))))
        im.alpha_composite(lay)

def make_front(face, arms="nervous", stripes=False, walk=0, curl=0.0, bicep=0):
    cw, chh = 380, 540
    im = Image.new("RGBA", (cw * S, chh * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    Y = 20   # everything shifted down 20 for headroom
    im2 = Image.new("RGBA", im.size, (0, 0, 0, 0))   # draw at native coords, paste shifted
    d = ImageDraw.Draw(im2)
    if arms == "nervous":
        pass
    elif arms == "walk":
        for sgn in (-1, 1):
            capsule(d, (190 + sgn * 50, 258), (190 + sgn * 70, 340), 30, SKIN)
            hand(d, 190 + sgn * 72, 348)
    elif arms == "cross":
        # his right arm (viewer's left) flexes, getting bigger; his left arm (viewer's right) curls
        capsule(d, (144, 262), (88, 258), 36 + bicep * 5, SKIN)
        capsule(d, (88, 258), (94, 182), 30, SKIN)
        bb = 22 + bicep * 7
        oval(d, (114 - bb, 248 - bb * 0.85, 114 + bb, 262 + bb * 0.6), SKIN)
        hand(d, 94, 172, 23)
    body_front(im2, stripes, walk)
    if arms == "nervous":
        for sgn in (-1, 1):
            ex, hx_ = 190 + sgn * 80, 190 + sgn * 40
            capsule(d, (ex, 338), (hx_, 266), 32, SKIN)
            hand(d, hx_ + sgn * 2, 259, 23)
    head_front(im2, 190, 170, face)
    d = ImageDraw.Draw(im2)
    if arms == "nervous":   # hands over the cheeks (shock)
        for sgn in (-1, 1):
            capsule(d, (190 + sgn * 70, 330), (190 + sgn * 74, 236), 30, SKIN)
            hand(d, 190 + sgn * 72, 226, 23)
    if arms == "cross":
        # curling arm: elbow by the side, forearm rotates up with the dumbbell
        ang = math.radians(90 - 150 * curl)    # 90 = hanging down, -60 = curled up
        el = (262, 330)
        hn = (el[0] + 70 * math.cos(ang) * 0.55 + 6, el[1] + 70 * math.sin(ang))
        capsule(d, (238, 262), el, 32, SKIN)
        capsule(d, el, hn, 30, SKIN)
        rrect(d, (hn[0] - 6, hn[1] - 36, hn[0] + 6, hn[1] + 36), 3, (120, 124, 132))
        for sy in (-1, 1):
            rrect(d, (hn[0] - 20, hn[1] + sy * 36 - 9, hn[0] + 20, hn[1] + sy * 36 + 9), 4, (58, 62, 70))
        hand(d, hn[0], hn[1], 21)
    im.alpha_composite(im2, (0, Y * S))
    return finish(im, cw, chh)

def make_plank(face_phase=0):
    """side-view plank, facing right. sprite 640 x 300, ground at y = 280."""
    cw, chh = 640, 300
    im = Image.new("RGBA", (cw * S, chh * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    g = 280
    # one straight line from shoulders to heels: shoulder (440), hip (275), ankle (70)
    capsule(d, (432, g - 130), (446, g - 22), 28, (214, 130, 46))      # far arm (behind)
    capsule(d, (446, g - 20), (530, g - 20), 26, (214, 130, 46))
    capsule(d, (262, g - 98), (78, g - 58), 32, SKIN)                  # legs
    oval(d, (26, g - 74, 92, g - 20), (247, 247, 244))                 # shoe, toes on the floor
    capsule(d, (440, g - 130), (300, g - 106), 76, (243, 240, 232))    # vest
    capsule(d, (318, g - 106), (258, g - 97), 72, (51, 58, 68))        # shorts
    capsule(d, (444, g - 128), (456, g - 22), 32, SKIN)                # near upper arm down to the elbow
    capsule(d, (456, g - 20), (540, g - 20), 30, SKIN)                 # forearm flat on the floor
    hand(d, 550, g - 22, 19)
    # head (side view), looking forward/down
    hx, hy = 522, g - 166
    oval(d, (hx - 62, hy - 62, hx + 62, hy + 62), SKIN)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.rectangle(P(hx - 80, hy - 48, hx + 80, hy - 22), fill=(250, 248, 244, 255))
    ld.rectangle(P(hx - 80, hy - 41, hx + 80, hy - 37), fill=(240, 120, 80, 255))
    ld.rectangle(P(hx - 80, hy - 31, hx + 80, hy - 27), fill=(240, 120, 80, 255))
    ld.line([P(hx - 80, hy - 48), P(hx + 80, hy - 48)], fill=OUTL, width=3 * S)
    ld.line([P(hx - 80, hy - 22), P(hx + 80, hy - 22)], fill=OUTL, width=3 * S)
    ld.ellipse(P(hx + 14, hy + 20, hx + 40, hy + 32), fill=(240, 100, 100, 150))
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).ellipse(P(hx - 59.5, hy - 59.5, hx + 59.5, hy + 59.5), fill=255)
    lay.putalpha(Image.fromarray(np.minimum(np.array(lay.split()[3]), np.array(m))))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    d.ellipse(P(hx - 62, hy - 62, hx + 62, hy + 62), outline=OUTL, width=3 * S)
    ex, ey = hx + 30, hy + 2
    if face_phase == 0:
        oval(d, (ex - 16, ey - 16, ex + 16, ey + 16), (255, 255, 255))
        d.ellipse(P(ex + 2, ey - 3, ex + 12, ey + 7), fill=(28, 35, 64))
    else:
        d.line([P(ex - 12, ey - 8), P(ex + 8, ey), P(ex - 12, ey + 8)], fill=OUTL, width=5 * S, joint="curve")
    d.line([P(ex - 18, ey - 24), P(ex + 14, ey - 16)], fill=OUTL, width=6 * S)
    rrect(d, (hx + 18, hy + 30, hx + 52, hy + 46), 5, (250, 250, 250))
    d.line([P(hx + 35, hy + 31), P(hx + 35, hy + 45)], fill=OUTL, width=2 * S)
    return finish(im, cw, chh)

SPR = {
    "shock": make_front("shock", "nervous"),
    "walk_a": make_front("sad", "walk", stripes=True, walk=-1),
    "walk_b": make_front("sad", "walk", stripes=True, walk=1),
    "end": make_front("happy", "walk"),
}
CROSS = {(c, b): make_front("determined" if b < 2 else "shock", "cross", curl=c, bicep=b) for c in (0.0, 0.5, 1.0) for b in (0, 1, 2)}
PLANK = [make_plank(0), make_plank(1)]

def put(img, spr, cx, ground, scale=1.0, jx=0.0, jy=0.0):
    if scale != 1.0:
        spr = spr.resize((int(spr.width * scale), int(spr.height * scale)), Image.LANCZOS)
    img.alpha_composite(spr, (int(cx - spr.width / 2 + jx), int(ground - spr.height + jy)))

# ---------- props ----------
def treadwheel(img, cx, cy, r, ang):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    wood, wood_d = (150, 96, 52), (104, 64, 34)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(20, 14, 10), width=10)
    d.ellipse((cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6), outline=wood, width=34)
    d.ellipse((cx - r * 0.25, cy - r * 0.25, cx + r * 0.25, cy + r * 0.25), fill=wood_d, outline=(20, 14, 10), width=6)
    for k in range(10):
        a = ang + k * 2 * PI / 10
        d.line([(cx, cy), (cx + (r - 30) * math.cos(a), cy + (r - 30) * math.sin(a))], fill=wood_d, width=16)
    for k in range(24):                      # step slats around the rim
        a = ang + k * 2 * PI / 24
        x, y = cx + (r + 6) * math.cos(a), cy + (r + 6) * math.sin(a)
        tx, ty = -math.sin(a), math.cos(a)
        nx, ny = math.cos(a), math.sin(a)
        pts = [(x - tx * 22 - nx * 10, y - ty * 22 - ny * 10), (x + tx * 22 - nx * 10, y + ty * 22 - ny * 10),
               (x + tx * 22 + nx * 14, y + ty * 22 + ny * 14), (x - tx * 22 + nx * 14, y - ty * 22 + ny * 14)]
        d.polygon(pts, fill=wood, outline=(20, 14, 10))
    img.alpha_composite(lay)

def brain(d, cx, cy, s, glow):
    if glow:
        for r_, a_ in ((90, 50), (70, 80)):
            d.ellipse((cx - r_ * s, cy - r_ * s * 0.8, cx + r_ * s, cy + r_ * s * 0.8), fill=(255, 140, 200, a_))
    pink, pd = (250, 150, 190), (200, 90, 140)
    for (dx, dy, r_) in ((-28, -6, 30), (0, -18, 32), (28, -6, 30), (-18, 14, 28), (18, 14, 28)):
        d.ellipse((cx + (dx - r_) * s, cy + (dy - r_) * s, cx + (dx + r_) * s, cy + (dy + r_) * s), fill=pink, outline=(43, 29, 20), width=3)
    d.line([(cx, cy - 40 * s), (cx, cy + 36 * s)], fill=pd, width=4)
    d.arc((cx - 40 * s, cy - 20 * s, cx - 6 * s, cy + 14 * s), 300, 60, fill=pd, width=4)
    d.arc((cx + 6 * s, cy - 20 * s, cx + 40 * s, cy + 14 * s), 120, 240, fill=pd, width=4)

def bolt(d, x0, y0, x1, y1, t, col=GOLD):
    rnd = random.Random(int(t * 15))
    pts = [(x0, y0)]
    for i in range(1, 6):
        u = i / 6
        pts.append((x0 + (x1 - x0) * u + rnd.uniform(-22, 22), y0 + (y1 - y0) * u + rnd.uniform(-14, 14)))
    pts.append((x1, y1))
    d.line(pts, fill=col, width=9, joint="curve")
    d.line(pts, fill=(255, 255, 230), width=3, joint="curve")

def bars(img, k):
    """prison bars slamming down from the top."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    top = 700
    bottom = top + (1480 - top) * ease(k)
    d.rectangle((40, top - 30, W - 40, top + 4), fill=(60, 64, 72, 255), outline=(15, 15, 18), width=4)
    for x in range(110, W - 60, 110):
        d.rounded_rectangle((x - 13, top, x + 13, bottom), 10, fill=(70, 74, 84, 255), outline=(15, 15, 18), width=4)
        d.line([(x - 5, top + 6), (x - 5, bottom - 6)], fill=(130, 136, 148, 255), width=4)
    img.alpha_composite(lay)

def stamp(img, txt, sub, col, cx, cy, k, rot=-7):
    f = fit(txt, ANTON, 96, 760)
    fs = F(POP_B, 32)
    tw = _D.textlength(txt, font=f)
    sw = _D.textlength(sub, font=fs) if sub else 0
    bw, bh = int(max(tw, sw) + 70), (180 if sub else 130)
    lay = Image.new("RGBA", (bw + 40, bh + 40), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.rounded_rectangle((20, 20, 20 + bw, 20 + bh), 18, fill=col + (255,), outline=WHITE + (255,), width=8)
    bb = ld.textbbox((0, 0), txt, font=f)
    ld.text((20 + bw / 2 - (bb[2] - bb[0]) / 2 - bb[0], 20 + (66 if sub else bh / 2) - (bb[1] + bb[3]) / 2), txt, font=f, fill=INK + (255,))
    if sub:
        bb = ld.textbbox((0, 0), sub, font=fs)
        ld.text((20 + bw / 2 - (bb[2] - bb[0]) / 2 - bb[0], 20 + 140 - (bb[1] + bb[3]) / 2), sub, font=fs, fill=INK + (255,))
    sc = 1.0 + 0.6 * (1 - ease(k))
    lay = lay.rotate(rot, resample=Image.BICUBIC, expand=True)
    lay = lay.resize((int(lay.width * sc), int(lay.height * sc)), Image.LANCZOS)
    if k < 1:
        lay.putalpha(lay.split()[3].point(lambda v: int(v * min(1, k * 3))))
    img.alpha_composite(lay, (int(cx - lay.width / 2), int(cy - lay.height / 2)))

def pill(d, y, txt):
    f = F(POP_B, 36)
    w = d.textlength(txt, font=f)
    d.rounded_rectangle((W / 2 - w / 2 - 36, y, W / 2 + w / 2 + 36, y + 66), radius=33, fill=(36, 36, 40))
    bb = d.textbbox((0, 0), txt, font=f)
    d.text((W / 2 - w / 2, y + 33 - (bb[1] + bb[3]) / 2), txt, font=f, fill=WHITE)

def progress(d, cur):
    """#3 #2 #1 chips under the pill; cur = index 0..2 of the fact on screen (-1 = none)."""
    f = F(ANTON, 46)
    labels = ["#3", "#2", "#1"]
    w_, gap = 150, 18
    x0 = W / 2 - (3 * w_ + 2 * gap) / 2
    for i, lab in enumerate(labels):
        x = x0 + i * (w_ + gap)
        on = i == cur
        done = cur > i
        col = ACC if on else ((70, 70, 76) if done else TRACK)
        if i == 2 and not on and not done:
            col = (90, 30, 26)
        d.rounded_rectangle((x, 196, x + w_, 256), 16, fill=col)
        bb = d.textbbox((0, 0), lab, font=f)
        d.text((x + w_ / 2 - (bb[2] - bb[0]) / 2 - bb[0], 226 - (bb[1] + bb[3]) / 2), lab, font=f,
               fill=INK if on else (WHITE if not done else (150, 150, 156)))

def headline(d, t, white, banner, banner_col=ACC, banner_ink=INK):
    k1 = ease(t / 0.18)
    k2 = ease((t - 0.12) / 0.2)
    if k1 > 0:
        ctext(d, 292 + (1 - k1) * 30, white, ANTON, 92, WHITE, 960)
    if k2 > 0:
        bw = int(880 * k2)
        d.rectangle(((W - bw) // 2, 410, (W + bw) // 2, 546), fill=banner_col)
        if k2 > 0.6:
            box_text(d, 410, 136, banner, 112, banner_ink, 830)

# ---------- voiceover + timeline ----------
def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(os.path.join(HERE, "tts", "kokoro.onnx"), os.path.join(HERE, "tts", "voices.bin"))
    lens = []
    for i, line in enumerate(VO_LINES):
        try:
            s, sr = k.create(line, voice=M.VOICE, speed=VO_SPEED[i], lang="en-gb", sentence_pause=0.14, clause_pause=0.05)
        except TypeError:
            s, sr = k.create(line, voice=M.VOICE, speed=VO_SPEED[i], lang="en-gb")
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(os.path.join(OUT, f"vo_{i}.npy"), s)
        lens.append(len(s) / SR)
    ph = dict(
        hook=max(2.0, lens[0] + 0.1),
        f3=lens[1] + lens[2] + 0.45,
        f2=max(3.8, lens[3] + 0.55),
        f1=lens[4] + lens[5] + 0.9,
        end=max(2.6, lens[6] + 0.45),
    )
    tl = dict(phases=ph, vo=lens)
    json.dump(tl, open(os.path.join(OUT, "timeline.json"), "w"))
    print("total %.2fs" % sum(ph.values()), {a: round(b, 2) for a, b in ph.items()}, [round(x, 2) for x in lens], flush=True)
    return tl

ORDER = ("hook", "f3", "f2", "f1", "end")

def phase_at(tl, T):
    t0 = 0.0
    for name in ORDER:
        d = tl["phases"][name]
        if T < t0 + d or name == ORDER[-1]:
            return name, T - t0, d
        t0 += d

def phase_start(tl, name):
    return sum(tl["phases"][n] for n in ORDER[:ORDER.index(name)])

def fmt_hms(sec):
    sec = int(sec)
    return "%d:%02d:%02d" % (sec // 3600, (sec // 60) % 60, sec % 60)

REC = 9 * 3600 + 38 * 60 + 47

# ---------- scenes ----------
def scene_hook(tl, t):
    img = bg((78, 34, 12), 1250, 760, 1.0)
    d = ImageDraw.Draw(img)
    pill(d, 108, "SOUNDS FAKE BUT IT'S TRUE")
    progress(d, -1)
    k1, k2 = ease(t / 0.2), ease((t - 0.15) / 0.2)
    ctext(d, 300 + (1 - k1) * 40, "3 GYM FACTS", ANTON, 150, WHITE)
    if k2 > 0:
        bw = int(880 * k2)
        d.rectangle(((W - bw) // 2, 500, (W + bw) // 2, 650), fill=ACC)
        if k2 > 0.6:
            box_text(d, 500, 150, "THAT SOUND FAKE", 120, INK, 820)
    if t > 0.7:   # "#1 is insane" tag, pulsing
        k = ease((t - 0.7) / 0.2)
        pul = 1 + 0.06 * math.sin(t * 12)
        f = F(ANTON, 84 * pul)
        txt = "#1 IS INSANE"
        tw = d.textlength(txt, font=f)
        d.rounded_rectangle((W / 2 - tw / 2 - 30, 690, W / 2 + tw / 2 + 30, 800), 20, fill=RED)
        bb = d.textbbox((0, 0), txt, font=f)
        d.text((W / 2 - (bb[2] - bb[0]) / 2 - bb[0], 745 - (bb[1] + bb[3]) / 2), txt, font=f, fill=WHITE)
    put(img, SPR["shock"], 540 + shake(t, 3), 1440, 1.25)
    d = ImageDraw.Draw(img)
    d.line([(260, 1442), (820, 1442)], fill=(110, 104, 98), width=4)
    ctext(d, 1520, "Wait for #1.", POP_B, 56, GOLD)
    return img

def scene_f3(tl, t, D):
    vo = tl["vo"]
    img = bg((110, 70, 30), 1200, 720, 0.55)
    d = ImageDraw.Draw(img)
    treadwheel(img, 540, 1130, 370, t * 1.6)
    step = int(t * 4) % 2
    put(img, SPR["walk_a" if step else "walk_b"], 540, 1450 + (6 if step else 0), 1.15)
    d = ImageDraw.Draw(img)
    pill(d, 108, "SOUNDS FAKE BUT IT'S TRUE")
    progress(d, 0)
    headline(d, t, "TREADMILLS WERE INVENTED", "TO PUNISH PRISONERS")
    if t > 0.9:
        stamp(img, "1818", "BRITAIN", GOLD, 860, 700, (t - 0.9) / 0.22, rot=8)
    d = ImageDraw.Draw(img)
    punch_at = vo[1] + 0.12
    if t > punch_at:
        k = ease((t - punch_at) / 0.18)
        f = F(ANTON, 104)
        txt = "NOW WE PAY FOR THEM"
        tw = d.textlength(txt, font=f)
        y = 1500 + (1 - k) * 60
        d.rounded_rectangle((W / 2 - tw / 2 - 30, y, W / 2 + tw / 2 + 30, y + 140), 22, fill=GOLD)
        bb = d.textbbox((0, 0), txt, font=f)
        d.text((W / 2 - (bb[2] - bb[0]) / 2 - bb[0], y + 70 - (bb[1] + bb[3]) / 2), txt, font=f, fill=INK)
    else:
        ctext(d, 1520, "Invented by William Cubitt", POP_B, 46, WHITE)
    return img

def scene_f2(tl, t, D):
    img = bg((150, 70, 160), 1180, 700, 0.35)
    curl = 0.5 - 0.5 * math.cos(2 * PI * t * 1.4)
    c = 0.0 if curl < 0.33 else (0.5 if curl < 0.66 else 1.0)
    b = 0 if t < D * 0.33 else (1 if t < D * 0.6 else 2)
    put(img, CROSS[(c, b)], 540, 1450, 1.15)
    d = ImageDraw.Draw(img, "RGBA")
    # brain above his head, zapping the arm that isn't training
    bx, by = 540, 760
    brain(d, bx, by, 1.0, glow=t > 0.6)
    if t > 0.6:
        bolt(d, bx - 40, by + 30, 390, 1060, t)
        f = F(ANTON, 64)
        k = ease((t - 0.6) / 0.2)
        txt = "+ STRONGER"
        d.text((120, 990 - 30 * k), txt, font=f, fill=(120, 255, 160))
    d = ImageDraw.Draw(img)
    pill(d, 108, "SOUNDS FAKE BUT IT'S TRUE")
    progress(d, 1)
    headline(d, t, "TRAIN ONLY YOUR LEFT ARM", "RIGHT ARM GETS STRONGER")
    ctext(d, 1520, "It's called cross-education.", POP_B, 50, WHITE)
    ctext(d, 1592, "Your brain trains both sides.", POP_B, 42, GOLD)
    return img

def scene_f1(tl, t, D):
    vo = tl["vo"]
    twist = vo[4] + 0.25
    img = bg((240, 64, 48) if t < twist else (40, 46, 60), 1250, 720, 0.28)
    d = ImageDraw.Draw(img)
    # floor mat
    d.rounded_rectangle((150, 1388, 930, 1412), 10, fill=(60, 64, 120), outline=(20, 20, 22), width=3)
    phase = 1 if (t * 3) % 2 > 1 else 0
    put(img, PLANK[phase], 540, 1400, 1.25, jx=shake(t, 3), jy=0)
    d = ImageDraw.Draw(img)
    # sweat
    for i in range(3):
        u = ((t * 1.3 + i * 0.33) % 1.0)
        x, y = 905 + i * 24, 1050 + u * 60
        d.ellipse((x - 7, y - 6, x + 7, y + 8), fill=(127, 182, 240))
    pill(d, 108, "SOUNDS FAKE BUT IT'S TRUE")
    progress(d, 2)
    # timer banner
    run = min(1.0, t / max(0.8, vo[4] - 0.2))
    secs = REC * (1 - (1 - run) ** 2.4) if run < 1 else REC
    k1 = ease(t / 0.18)
    ctext(d, 292 + (1 - k1) * 30, "A MAN HELD A PLANK FOR", ANTON, 92, WHITE, 960)
    d.rectangle((100, 410, 980, 600), fill=GOLD if run >= 1 else ACC)
    box_text(d, 410, 190, fmt_hms(secs), 170, INK, 820)
    if run >= 1:
        ctext(d, 620, "9 HOURS 38 MINUTES 47 SECONDS", ANTON, 56, WHITE, 900)
    if t > twist:
        bars(img, (t - twist) / 0.25)
        d = ImageDraw.Draw(img)
        k = ease((t - twist - 0.15) / 0.2)
        if k > 0:
            lay = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ld.rectangle((0, 20, W, 280), fill=(12, 12, 14, 235))
            f = fit("HE STARTED TRAINING", ANTON, 110, 980)
            bb = ld.textbbox((0, 0), "HE STARTED TRAINING", font=f)
            ld.text(((W - (bb[2] - bb[0])) / 2 - bb[0], 90 - (bb[1] + bb[3]) / 2), "HE STARTED TRAINING", font=f, fill=WHITE)
            f2 = fit("IN A PRISON CELL", ANTON, 120, 980)
            bb = ld.textbbox((0, 0), "IN A PRISON CELL", font=f2)
            ld.text(((W - (bb[2] - bb[0])) / 2 - bb[0], 210 - (bb[1] + bb[3]) / 2), "IN A PRISON CELL", font=f2, fill=GOLD)
            sc = 1 + 0.4 * (1 - k)
            lay = lay.resize((int(W * sc), int(300 * sc)), Image.LANCZOS)
            img.alpha_composite(lay, (int(540 - lay.width / 2), int(860 - lay.height / 2)))
        d = ImageDraw.Draw(img)
        ctext(d, 1520, "Wrongly jailed. Mistaken identity.", POP_B, 48, WHITE)
        ctext(d, 1592, "Josef Šálek · Guinness World Records", POP_B, 38, DIM)
    else:
        ctext(d, 1520, "How long can YOU hold one?", POP_B, 52, WHITE)
    return img

def scene_end(tl, t, D):
    img = bg(GOLD, 1200, 560, 0.18)
    put(img, SPR["end"], 540, 1440, 1.15)
    d = ImageDraw.Draw(img)
    d.line([(260, 1442), (820, 1442)], fill=(110, 104, 98), width=4)
    pill(d, 108, "SOUNDS FAKE BUT IT'S TRUE")
    progress(d, 3)
    ctext(d, 300 + (1 - ease(t / 0.2)) * 60, "WHICH ONE DID", ANTON, 130, WHITE)
    if t > 0.15:
        b = ease((t - 0.15) / 0.2)
        bw = int(900 * b)
        d.rectangle(((W - bw) // 2, 470, (W + bw) // 2, 640), fill=ACC)
        if b > 0.6:
            box_text(d, 470, 170, "YOU KNOW?", 140, INK, 820)
    if t > 0.5:
        f = F(ANTON, 120)
        for i, lab in enumerate(("3", "2", "1")):
            x = 540 + (i - 1) * 220
            k = ease((t - 0.5 - i * 0.1) / 0.18)
            if k <= 0:
                continue
            r = 80 * k
            d.ellipse((x - r, 760 - r, x + r, 760 + r), fill=(36, 36, 40), outline=GOLD, width=6)
            if k > 0.6:
                bb = d.textbbox((0, 0), lab, font=f)
                d.text((x - (bb[2] - bb[0]) / 2 - bb[0], 760 - (bb[1] + bb[3]) / 2), lab, font=f, fill=GOLD)
    if t > 0.9:
        ctext(d, 1520, "Comment 3, 2 or 1", POP_B, 56, WHITE)
        ctext(d, 1596, "Send this to your gym mate", POP_B, 44, GOLD)
    return img

def frame_at(tl, T):
    name, lt, D = phase_at(tl, T)
    if name == "hook":
        img = scene_hook(tl, lt)
    elif name == "f3":
        img = scene_f3(tl, lt, D)
    elif name == "f2":
        img = scene_f2(tl, lt, D)
    elif name == "f1":
        img = scene_f1(tl, lt, D)
    else:
        img = scene_end(tl, lt, D)
    if lt < 0.12 and name != "hook":   # whip flash on every cut
        img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(120 * (1 - lt / 0.12)))))
    return img

# ---------- audio ----------
def scratch():
    t = M.tv(0.32)
    f = 900 * np.exp(-t * 9) + 120
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.5 + np.random.default_rng(3).uniform(-1, 1, len(t)) * 0.5) * np.exp(-t * 7) * 0.45

def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    st = {nm: phase_start(tl, nm) for nm in ORDER}
    twist = st["f1"] + tl["vo"][4] + 0.25
    beat = 0.38
    roots = [-31, -34, -29, -27]
    melody = [12, 19, 15, 19, 12, 17, 15, 10]
    b = 0
    while b * beat < total:
        at = b * beat
        if twist - 0.02 <= at < twist + 0.75:     # the beat drops out for the twist
            b += 1
            continue
        bar, pos = divmod(b, 4)
        root = roots[bar % 4]
        for e in range(2):
            M.put(music, M.pluck(M.hz(root + 36 + melody[(b * 2 + e) % 8])), at + e * beat / 2, 0.6)
        if at >= st["f3"] - 1e-6:
            if pos in (0, 2):
                M.put(music, M.k808(M.hz(root), beat * 1.5), at, 1.0)
            if pos in (1, 3):
                M.put(music, M.snare(), at, 1.0)
                M.put(music, M.clap(), at, 1.0)
            steps = 4 if at >= st["f1"] else 2
            for s in range(steps):
                M.put(music, M.hat(), at + s * beat / steps, 1.0 if s % 2 == 0 else 0.7)
        else:
            M.put(music, M.hat(), at + beat / 2, 0.6)
        b += 1
    M.put(music, M.riser(tl["phases"]["f2"] * 0.6), st["f1"] - tl["phases"]["f2"] * 0.6, 0.7)
    M.put(sfx, M.impact(), 0.0, 0.6)
    for nm in ("f3", "f2", "f1", "end"):
        M.put(sfx, M.whoosh(0.2), max(0, st[nm] - 0.12), 0.8)
        M.put(sfx, M.impact(), st[nm], 0.7)
    M.put(sfx, M.impact(), st["f3"] + 0.9, 0.6)                      # 1818 stamp
    M.put(sfx, M.pop(), st["f3"] + tl["vo"][1] + 0.12, 0.8)          # punchline
    M.put(sfx, M.sparkle(M.hz(10)), st["f2"] + 0.6, 0.6)             # brain zap
    run_end = st["f1"] + max(0.8, tl["vo"][4] - 0.2)
    k = 0
    while st["f1"] + k * 0.05 < run_end:                              # timer ticks
        M.put(sfx, M.tick(), st["f1"] + k * 0.05, 0.5)
        k += 1
    M.put(sfx, M.ding(M.hz(5)), run_end, 0.8)
    M.put(sfx, scratch(), twist - 0.05, 1.0)                          # record scratch
    M.put(sfx, M.impact(), twist + 0.05, 1.0)
    M.put(sfx, M.pop(), st["end"] + 0.5, 0.6)
    vo_at = [0.05, st["f3"] + 0.05, st["f3"] + tl["vo"][1] + 0.12, st["f2"] + 0.05, st["f1"] + 0.05,
             twist + 0.12, st["end"] + 0.1]
    for i, at in enumerate(vo_at):
        M.put(vo, np.load(os.path.join(OUT, f"vo_{i}.npy")), at, 1.0)
    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.55 * np.clip(env * 3, 0, 1)
    mix = music * 0.5 * duck + sfx * 0.6 * (1 - 0.3 * np.clip(env * 3, 0, 1)) + vo
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.2)
    mix /= np.max(np.abs(mix)) / 0.89
    out = os.path.join(OUT, "facts.wav")
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out

def render(tl):
    total = sum(tl["phases"].values())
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
