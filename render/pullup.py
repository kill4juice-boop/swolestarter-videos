"""WORLD RECORD CHECK: how many pull-ups can a human do in 24 hours? swolestarter Reel, 1080x1920, 30 fps.
Counter races up with rank tiers, FAKE ENDING at 8,940 (2024 world record, Kenta Adachi, Guinness),
then "BUT IN 2026..." and it blasts to 12,345 (Enrique Zapata, Mexico, 31 Jan 2026, Guinness).
Pillow visuals + kokoro voiceover (bm_george) + the series sound kit (make3).
usage (from render/): python pullup.py  -> OUT_DIR/pullup-record.mp4   |  PREVIEW=1,5,9 python pullup.py
"""
import json, math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import make3 as M

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_pullup"))
os.makedirs(OUT, exist_ok=True)
FINAL = os.path.join(OUT, "pullup-record.mp4")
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
BLUE = (96, 180, 255)

OLD_REC, NEW_REC = 8940, 12345
TIERS = [  # (from count, name, colour)
    (0, "NPC", (150, 152, 165)),
    (100, "GYM RAT", (214, 134, 62)),
    (500, "BEAST", (205, 212, 224)),
    (2000, "MACHINE", GOLD),
    (5000, "LEGEND", (70, 224, 200)),
    (OLD_REC, "2024 RECORD", BLUE),
    (NEW_REC, "FINAL BOSS", (255, 64, 40)),
]
VO_LINES = [
    "How many pull-ups can a human do in one day? Guess before it stops.",
    "That was the world record.",
    "But in twenty twenty six",
    "Twelve thousand three hundred and forty five!",
    "That's one every seven seconds, for a whole day. What was your guess?",
]
VO_SPEED = [1.32, 1.38, 1.3, 1.3, 1.34]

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
    key = (col, cy, rad, round(a, 2))
    if key not in _bg_cache:
        d = np.sqrt((_xx - W / 2) ** 2 + ((_yy - cy) / 1.15) ** 2) / rad
        k = (np.clip(1 - d, 0, 1) ** 1.6 * a)[..., None]
        img = np.array(BG, np.float32) * (1 - k) + np.array(col, np.float32) * k
        _bg_cache[key] = Image.fromarray(np.clip(img * _VIG, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        if len(_bg_cache) > 60:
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

def badge(img, cx, cy, r, ti):
    d = ImageDraw.Draw(img)
    col = TIERS[ti][2]
    boss = ti == len(TIERS) - 1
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

# ---------- character on the bar (sprite units 380 x 620; bar at y=80, centre x=190) ----------
S = 3
OUTL = (43, 29, 20)
SKIN = (243, 154, 58)
BAR_Y = 240
SPR_W, SPR_H = 380, 780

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

def elbow(sh, hn, L, side):
    dx, dy = hn[0] - sh[0], hn[1] - sh[1]
    dd = math.hypot(dx, dy)
    mx, my = (sh[0] + hn[0]) / 2, (sh[1] + hn[1]) / 2
    h = math.sqrt(max(0.0, L * L - (dd / 2) ** 2))
    nx, ny = -dy / dd, dx / dd
    if nx * side < 0:
        nx, ny = -nx, -ny
    return (mx + nx * h, my + ny * h)

def make_hang(p, face):
    """p: 0 = dead hang, 1 = chin over the bar."""
    im = Image.new("RGBA", (SPR_W * S, SPR_H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    sy = BAR_Y + 120 - 96 * p            # shoulder line
    dy = sy - 258                         # shift of the standard body (shoulders at 258)
    kick = 10 * p                         # knees lift a touch at the top
    # arms (behind the head and torso)
    for side in (-1, 1):
        sh = (190 + side * 46, sy)
        hn = (190 + side * 74, BAR_Y)
        el = elbow(sh, hn, 63, side)
        capsule(d, sh, el, 32, SKIN)
        capsule(d, el, hn, 30, SKIN)
    # legs and shoes, hanging
    rrect(d, (147, 400 + dy, 181, 472 + dy - kick), 4, SKIN)
    rrect(d, (199, 400 + dy, 233, 472 + dy - kick), 4, SKIN)
    oval(d, (128, 458 + dy - kick, 186, 492 + dy - kick), (247, 247, 244))
    oval(d, (194, 458 + dy - kick, 252, 492 + dy - kick), (247, 247, 244))
    rrect(d, (130, 342 + dy, 250, 412 + dy), 7, (51, 58, 68))
    d.line([P(190, 384 + dy), P(190, 412 + dy)], fill=OUTL, width=3 * S)
    rrect(d, (137, 236 + dy, 243, 350 + dy), 10, (243, 240, 232))
    # head
    hx, hy = 190, 170 + dy
    oval(d, (hx - 78, hy - 78, hx + 78, hy + 78), SKIN)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.rectangle(P(90, hy - 60, 290, hy - 28), fill=(250, 248, 244, 255))
    ld.rectangle(P(90, hy - 52, 290, hy - 47), fill=(240, 120, 80, 255))
    ld.rectangle(P(90, hy - 40, 290, hy - 35), fill=(240, 120, 80, 255))
    ld.line([P(90, hy - 60), P(290, hy - 60)], fill=OUTL, width=3 * S)
    ld.line([P(90, hy - 28), P(290, hy - 28)], fill=OUTL, width=3 * S)
    red = 150 if face == "strain" else 120
    ld.ellipse(P(hx - 64, hy + 30, hx - 36, hy + 43), fill=(240, 100, 100, red))
    ld.ellipse(P(hx + 36, hy + 30, hx + 64, hy + 43), fill=(240, 100, 100, red))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse(P(hx - 75.5, hy - 75.5, hx + 75.5, hy + 75.5), fill=255)
    lay.putalpha(Image.fromarray(np.minimum(np.array(lay.split()[3]), np.array(mask))))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    d.ellipse(P(hx - 78, hy - 78, hx + 78, hy + 78), outline=OUTL, width=3 * S)
    for sgn in (-1, 1):
        ex, ey = hx + sgn * 30, hy + 6
        if face == "boss":
            d.arc(P(ex - 17, ey - 8, ex + 17, ey + 20), 200, 340, fill=OUTL, width=5 * S)
        elif face == "strain":   # squeezed > <
            d.line([P(ex - 14 * sgn, ey - 10), P(ex + 10 * sgn, ey), P(ex - 14 * sgn, ey + 10)], fill=OUTL, width=5 * S, joint="curve")
        else:
            oval(d, (ex - 21, ey - 20, ex + 21, ey + 22), (255, 255, 255))
            py = -8 if face == "focus" else 6
            d.ellipse(P(ex - 8, ey + py - 8, ex + 8, ey + py + 8), fill=(28, 35, 64))
            d.ellipse(P(ex - 5, ey + py - 6, ex - 1, ey + py - 2), fill=(255, 255, 255))
            if face == "tired":
                d.chord(P(ex - 21, ey - 20, ex + 21, ey + 22), 180, 360, fill=SKIN, outline=OUTL, width=3 * S)
                d.line([P(ex - 20, ey + 1), P(ex + 20, ey + 1)], fill=OUTL, width=3 * S)
    if face in ("focus", "strain"):
        d.line([P(hx - 49, hy - 22), P(hx - 16, hy - 13)], fill=OUTL, width=6 * S)
        d.line([P(hx + 16, hy - 13), P(hx + 49, hy - 22)], fill=OUTL, width=6 * S)
    if face == "strain":      # gritted teeth
        rrect(d, (hx - 24, hy + 38, hx + 24, hy + 60), 6, (250, 250, 250))
        for x in (-12, 0, 12):
            d.line([P(hx + x, hy + 39), P(hx + x, hy + 59)], fill=OUTL, width=2 * S)
        d.line([P(hx - 23, hy + 49), P(hx + 23, hy + 49)], fill=OUTL, width=2 * S)
    elif face == "focus":
        d.line([P(hx - 14, hy + 50), P(hx + 14, hy + 50)], fill=OUTL, width=5 * S)
    elif face == "tired":
        oval(d, (hx - 14, hy + 38, hx + 14, hy + 66), (142, 43, 43))
        oval(d, (hx - 9, hy + 52, hx + 9, hy + 76), (240, 120, 130))
    elif face == "boss":
        d.pieslice(P(hx - 22, hy + 24, hx + 22, hy + 68), 0, 180, fill=(142, 43, 43), outline=OUTL, width=3 * S)
        d.chord(P(hx - 11, hy + 44, hx + 11, hy + 64), 0, 180, fill=(240, 120, 130))
        draw_crown(d, hx * S, (hy - 66) * S, 92 * S, 56 * S, ow=3 * S)
    # hands gripping the bar (on top of it)
    for side in (-1, 1):
        x = 190 + side * 74
        oval(d, (x - 21, BAR_Y - 20, x + 21, BAR_Y + 20), SKIN)
    im = im.resize((SPR_W, SPR_H), Image.LANCZOS)
    a = im.split()[3]
    out = Image.new("RGBA", (SPR_W, SPR_H), (0, 0, 0, 0))
    out.paste(Image.new("RGBA", (SPR_W, SPR_H), (250, 250, 248, 255)), (0, 0), a.filter(ImageFilter.MaxFilter(13)))
    out.alpha_composite(im)
    return out

NP = 7
FACES = ("focus", "strain", "tired", "boss")
SPR = {f: [make_hang(i / (NP - 1), f) for i in range(NP)] for f in FACES}
CS = 1.05                        # character scale
BAR_SCREEN_Y = 1080              # bar height on screen

def draw_bar(d, glow=False):
    y = BAR_SCREEN_Y
    for x in (200, 880):         # posts
        d.rounded_rectangle((x - 14, y - 10, x + 14, 1560), 8, fill=(58, 62, 70), outline=(20, 20, 22), width=3)
    d.rounded_rectangle((180, y - 13, 900, y + 13), 13, fill=(190, 194, 202) if not glow else GOLD, outline=(20, 20, 22), width=4)

def put_hang(img, p, face, t, speed_k, jx=0.0):
    idx = int(round(min(max(p, 0), 1) * (NP - 1)))
    spr = SPR[face][idx]
    if CS != 1.0:
        spr = spr.resize((int(SPR_W * CS), int(SPR_H * CS)), Image.LANCZOS)
    ox = 540 - 190 * CS + jx
    oy = BAR_SCREEN_Y - BAR_Y * CS
    # speed ghost: a faint copy at the other end of the rep when he's flying
    if speed_k > 0.35:
        g = SPR[face][NP - 1 - idx]
        if CS != 1.0:
            g = g.resize(spr.size, Image.LANCZOS)
        g = g.copy()
        g.putalpha(g.split()[3].point(lambda v: int(v * 0.28 * min(1, (speed_k - 0.35) * 2))))
        img.alpha_composite(g, (int(ox), int(oy)))
    img.alpha_composite(spr, (int(ox), int(oy)))

def speed_lines(img, t, k, col=(255, 255, 255)):
    if k <= 0:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    rnd = random.Random(int(t * 30))
    for _ in range(int(18 * k)):
        x = rnd.choice([rnd.uniform(60, 330), rnd.uniform(750, 1020)])
        y = rnd.uniform(1100, 1600)
        ln = rnd.uniform(60, 180) * k
        ld.line([(x, y), (x, y - ln)], fill=col + (int(110 * k),), width=4)
    img.alpha_composite(lay)

def confetti(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    cols = [GOLD, (255, 64, 40), (96, 180, 255), (70, 224, 200), WHITE]
    for k in range(70):
        rnd = random.Random(k * 13)
        x0 = rnd.uniform(0, W)
        vy = rnd.uniform(500, 900)
        y = -40 + vy * t + rnd.uniform(-300, 0)
        if y < -40 or y > H:
            continue
        x = x0 + math.sin(t * rnd.uniform(2, 5) + k) * 40
        a = t * rnd.uniform(4, 9) + k
        w_, h_ = 16, 9
        pts = [(x + w_ * math.cos(a) - h_ * math.sin(a), y + w_ * math.sin(a) + h_ * math.cos(a)) for (w_, h_) in
               ((8, 4), (-8, 4), (-8, -4), (8, -4))]
        ld.polygon(pts, fill=rnd.choice(cols))
    img.alpha_composite(lay)

def pill(d, y, txt):
    f = F(POP_B, 36)
    w = d.textlength(txt, font=f)
    d.rounded_rectangle((W / 2 - w / 2 - 36, y, W / 2 + w / 2 + 36, y + 66), radius=33, fill=(36, 36, 40))
    bb = d.textbbox((0, 0), txt, font=f)
    d.text((W / 2 - w / 2, y + 33 - (bb[1] + bb[3]) / 2), txt, font=f, fill=WHITE)

def stamp(img, txt, sub, col, cx, cy, k, rot=-7):
    """rubber-stamp slam: scales down from 1.6x to 1x as k goes 0 -> 1."""
    f = fit(txt, ANTON, 96, 760)
    fs = F(POP_B, 34)
    tw = _D.textlength(txt, font=f)
    sw = _D.textlength(sub, font=fs) if sub else 0
    bw = int(max(tw, sw) + 80)
    bh = 190 if sub else 140
    lay = Image.new("RGBA", (bw + 40, bh + 40), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.rounded_rectangle((20, 20, 20 + bw, 20 + bh), 18, fill=col + (255,), outline=WHITE + (255,), width=8)
    bb = ld.textbbox((0, 0), txt, font=f)
    ld.text((20 + bw / 2 - (bb[2] - bb[0]) / 2 - bb[0], 20 + (70 if sub else bh / 2) - (bb[1] + bb[3]) / 2), txt, font=f, fill=INK + (255,))
    if sub:
        bb = ld.textbbox((0, 0), sub, font=fs)
        ld.text((20 + bw / 2 - (bb[2] - bb[0]) / 2 - bb[0], 20 + 146 - (bb[1] + bb[3]) / 2), sub, font=fs, fill=INK + (255,))
    sc = 1.0 + 0.6 * (1 - ease(k))
    lay = lay.rotate(rot, resample=Image.BICUBIC, expand=True)
    lay = lay.resize((int(lay.width * sc), int(lay.height * sc)), Image.LANCZOS)
    if k < 1:
        lay.putalpha(lay.split()[3].point(lambda v: int(v * min(1, k * 3))))
    img.alpha_composite(lay, (int(cx - lay.width / 2), int(cy - lay.height / 2)))

# ---------- voiceover + timeline ----------
def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(os.path.join(HERE, "tts", "kokoro.onnx"), os.path.join(HERE, "tts", "voices.bin"))
    lens = []
    for i, line in enumerate(VO_LINES):
        try:   # tight pauses: no dead air for the viewer to swipe in
            s, sr = k.create(line, voice=M.VOICE, speed=VO_SPEED[i], lang="en-gb", sentence_pause=0.12, clause_pause=0.04)
        except TypeError:
            s, sr = k.create(line, voice=M.VOICE, speed=VO_SPEED[i], lang="en-gb")
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(os.path.join(OUT, f"vo_{i}.npy"), s)
        lens.append(len(s) / SR)
    # the hook line keeps talking while the counter starts climbing; only the fake ending waits for the voice
    ph = dict(
        hook=2.2,
        climb=max(4.2, lens[0] - 2.2 + 1.6),
        freeze=max(1.3, lens[1] + 0.12),
        but=max(0.8, lens[2] + 0.05),
        blast=1.7,
        final=max(1.6, lens[3] + 0.2),
        cta=max(2.6, lens[4] + 0.3),
    )
    tl = dict(phases=ph, vo=lens)
    json.dump(tl, open(os.path.join(OUT, "timeline.json"), "w"))
    print("total %.2fs" % sum(ph.values()), {k_: round(v, 2) for k_, v in ph.items()}, [round(x, 2) for x in lens], flush=True)
    return tl

ORDER = ("hook", "climb", "freeze", "but", "blast", "final", "cta")

def phase_at(tl, T):
    t0 = 0.0
    for name in ORDER:
        d = tl["phases"][name]
        if T < t0 + d or name == ORDER[-1]:
            return name, T - t0, d, t0
        t0 += d

def phase_start(tl, name):
    return sum(tl["phases"][n] for n in ORDER[:ORDER.index(name)])

def count_at(tl, T):
    name, lt, D, _ = phase_at(tl, T)
    u = min(1.0, lt / D)
    if name == "hook":
        return int(60 * u ** 1.2)
    if name == "climb":
        return int(round(60 * (OLD_REC / 60) ** (u ** 0.85)))
    if name == "freeze":
        return OLD_REC
    if name == "but":
        return OLD_REC + int(60 * u ** 2)
    if name == "blast":   # fast then crawling over the last digits for drama
        v = 1 - (1 - u) ** 3.2
        return min(NEW_REC, OLD_REC + 60 + int(round((NEW_REC - OLD_REC - 60) * v)))
    return NEW_REC

def tier_of(c, name):
    if name in ("final", "cta"):
        return len(TIERS) - 1
    ti = 0
    for i, (lo, _, _) in enumerate(TIERS[:-1]):
        if c >= lo:
            ti = i
    return ti

def tier_change_times(tl):
    """first frame time each tier is reached (for flashes and sound)."""
    out, last = {}, -1
    for f in range(int(sum(tl["phases"].values()) * FPS)):
        T = f / FPS
        ti = tier_of(count_at(tl, T), phase_at(tl, T)[0])
        if ti != last:
            out[ti] = T
            last = ti
    return out

# ---------- frame ----------
f_count = F(ANTON, 300)

def frame_at(tl, T, tier_times):
    name, lt, D, t0 = phase_at(tl, T)
    c = count_at(tl, T)
    ti = tier_of(c, name)
    tcol = TIERS[ti][2]
    boss = name in ("final", "cta")
    # how fast he is going (0..1)
    if name == "hook":
        sk = 0.0
    elif name == "climb":
        sk = min(1, (lt / D) ** 1.3)
    elif name in ("freeze", "but"):
        sk = 0.0
    elif name == "blast":
        sk = 1.0 - 0.6 * (lt / D) ** 2
    else:
        sk = 0.0
    img = bg(GOLD if boss else tcol, 1250, 600 if not boss else 760, 0.12 + 0.18 * sk if not boss else 0.38)
    since = T - tier_times.get(ti, -9)
    if 0 <= since < 0.16:
        img.alpha_composite(Image.new("RGBA", (W, H), tcol + (int(60 * (1 - since / 0.16)),)))
    if name == "freeze":       # dim everything: is it over?
        img.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(90 * ease(lt / 0.3)))))
    speed_lines(img, T, sk if name in ("climb", "blast") else 0, GOLD if name == "blast" else (255, 255, 255))
    if boss:
        confetti(img, T - phase_start(tl, "final"))
    d = ImageDraw.Draw(img)
    draw_bar(d, glow=boss)
    # rep animation: rep rate follows speed
    if name == "hook":
        phase = T * 1.3
    else:
        phase = 1.3 * phase_start(tl, "climb") + (T - phase_start(tl, "climb")) * (1.3 + 3.0 * sk)
    if name == "freeze":
        p = 0.0
        face = "tired"
    elif name == "but":
        p = ease(lt / D) * 0.4
        face = "focus"
    elif boss:
        p = 1.0
        face = "boss"
    else:
        p = 0.5 - 0.5 * math.cos(2 * PI * phase)
        face = "strain" if (sk > 0.45 or p > 0.7) else "focus"
    jx = shake(T, 4 * sk) if sk > 0.5 else 0.0
    if not boss:
        put_hang(img, p, face, T, sk if name in ("climb", "blast") else 0, jx)
    d = ImageDraw.Draw(img)
    # header
    pill(d, 108, "WORLD RECORD CHECK")
    ctext(d, 214, "HOW MANY PULL-UPS", ANTON, 116, WHITE)
    d.rectangle((110, 352, 970, 498), fill=ACC)
    box_text(d, 352, 146, "IN 24 HOURS?", 124, INK, 820)
    # big counter
    txt = f"{c:,}"
    jy = shake(T * 2, 6) if (name in ("climb", "blast") and sk > 0.6) else 0
    num_col = GOLD if boss else (BLUE if name == "freeze" else WHITE)
    fc = fit(txt, ANTON, 270, 900)
    bb = d.textbbox((0, 0), txt, font=fc)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], 790 + jy - bb[3]), txt, font=fc, fill=num_col)
    # tier row
    tname = TIERS[ti][1]
    fn = fit(tname, ANTON, 96, 640)
    tw = d.textlength(tname, font=fn)
    br, cy = 40, 862
    x0 = (W - (2 * br + 26 + tw)) / 2
    badge(img, x0 + br, cy, br * (1 + 0.25 * math.sin(PI * min(1.0, max(0, since) / 0.25))), ti)
    d = ImageDraw.Draw(img)
    nb = d.textbbox((0, 0), tname, font=fn)
    d.text((x0 + 2 * br + 26 - nb[0], cy - (nb[1] + nb[3]) / 2), tname, font=fn, fill=tcol)
    w_, gap = 112, 10
    lx = (W - (len(TIERS) * w_ + (len(TIERS) - 1) * gap)) / 2
    for j in range(len(TIERS)):
        d.rounded_rectangle((lx + j * (w_ + gap), 928, lx + j * (w_ + gap) + w_, 952), 9,
                            fill=TIERS[j][2] if j <= ti else TRACK)
    if boss:   # at the climax he goes in front of the rank bar so the crown shows
        put_hang(img, p, face, T, 0, 0.0)
        d = ImageDraw.Draw(img)
        for (sx, sy, sr, ph_) in ((250, 1150, 26, 0.0), (830, 1190, 30, 0.4), (860, 1380, 18, 0.8), (220, 1400, 16, 0.2)):
            sparkle(d, sx, sy, sr * (0.6 + 0.4 * abs(math.sin(T * 5 + ph_ * 6))))
    # overlays per phase
    if name == "freeze":
        stamp(img, "2024 WORLD RECORD", "KENTA ADACHI · JAPAN", BLUE, 540, 410, lt / 0.25)
    if name == "but":
        k = ease(lt / 0.2)
        lay = Image.new("RGBA", (W, 330), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.rectangle((0, 40, W, 290), fill=(12, 12, 14, 235))
        fb = F(ANTON, 170)
        bb = ld.textbbox((0, 0), "BUT IN 2026...", font=fb)
        ld.text(((W - (bb[2] - bb[0])) / 2 - bb[0], 165 - (bb[1] + bb[3]) / 2), "BUT IN 2026...", font=fb, fill=GOLD)
        sc = 1.0 + 0.5 * (1 - k)
        lay = lay.resize((int(W * sc), int(330 * sc)), Image.LANCZOS)
        img.alpha_composite(lay, (int(540 - lay.width / 2), int(410 - lay.height / 2)))
    if name == "final":
        stamp(img, "WORLD RECORD", "ENRIQUE ZAPATA · MEXICO · 2026", GOLD, 540, 410, lt / 0.22, rot=5)
    d = ImageDraw.Draw(img)
    # bottom text
    if name in ("hook", "climb", "but", "blast"):
        ctext(d, 1606, "Comment your guess before it stops.", POP_B, 50, WHITE)
        ctext(d, 1676, "Don't scroll. It's not over.", POP_B, 42, GOLD)
    elif name == "freeze":
        ctext(d, 1606, "Is that it?", POP_B, 56, WHITE)
    elif name == "final":
        ctext(d, 1606, "Source: Guinness World Records", POP_B, 36, DIM)
    elif name == "cta":
        k = ease(lt / 0.25)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle((70, 812, 1010, 1236), 30, fill=(14, 14, 16, int(238 * k)))
        img.alpha_composite(lay)
        d = ImageDraw.Draw(img)
        if k > 0.5:
            ctext(d, 846, "1 PULL-UP EVERY 7 SECONDS", ANTON, 84, WHITE, 880)
            ctext(d, 958, "FOR 24 HOURS STRAIGHT", ANTON, 84, GOLD, 880)
        if lt > 0.9:
            d.rectangle((110, 1078, 970, 1204), fill=ACC)
            box_text(d, 1078, 126, "WHAT WAS YOUR GUESS?", 100, INK, 820)
        if lt > 1.3:
            ctext(d, 1606, "Send this to a mate who can't do one.", POP_B, 48, WHITE)
    return img

# ---------- audio ----------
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

def build_audio(tl, total, tier_times):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    st = {name: phase_start(tl, name) for name in ORDER}
    fz0, fz1 = st["freeze"], st["but"]
    beat = 0.36
    roots = [-31, -34, -29, -27]
    melody = [12, 19, 15, 19, 12, 17, 15, 10]
    b = 0
    while b * beat < total:
        at = b * beat
        if fz0 - 0.02 <= at < st["blast"]:      # the music cuts out on the fake ending
            b += 1
            continue
        bar, pos = divmod(b, 4)
        root = roots[bar % 4]
        hot = at >= st["blast"]
        for e in range(2):
            M.put(music, M.pluck(M.hz(root + 36 + melody[(b * 2 + e) % 8])), at + e * beat / 2, 0.6)
        if at >= st["climb"] - 1e-6:
            if pos in (0, 2) or hot:
                M.put(music, M.k808(M.hz(root), beat * 1.4), at, 1.0)
            if pos in (1, 3):
                M.put(music, M.snare(), at, 1.0)
                M.put(music, M.clap(), at, 1.0)
            steps = 4 if (hot or at > st["climb"] + tl["phases"]["climb"] * 0.6) else 2
            for s in range(steps):
                M.put(music, M.hat(), at + s * beat / steps, 1.0 if s % 2 == 0 else 0.7)
        else:
            M.put(music, M.hat(), at + beat / 2, 0.6)
        b += 1
    M.put(music, M.riser(tl["phases"]["climb"]), st["climb"], 0.6)
    M.put(music, M.riser(tl["phases"]["but"] + 0.3), st["but"] - 0.3, 0.9)
    # counter ticks (capped rate), silent during the freeze
    last_c, last_tick = -1, -1.0
    for f in range(int(total * FPS)):
        T = f / FPS
        nm = phase_at(tl, T)[0]
        c = count_at(tl, T)
        if c != last_c and nm in ("hook", "climb", "but", "blast") and T - last_tick >= 0.045:
            M.put(sfx, blip(M.hz(12 + 10 * min(1, c / NEW_REC))), T, 1.0)
            last_tick = T
        last_c = c
    for ti, T in tier_times.items():
        if T <= 0.01:
            continue
        M.put(sfx, M.whoosh(0.16), max(0, T - 0.1), 0.5)
        M.put(sfx, chirp(M.hz(-12 + 2 * ti), M.hz(2 * ti)), T, 1.0)
        M.put(sfx, M.ding(M.hz(-3 + 2 * ti)), T + 0.02, 0.55)
    M.put(sfx, M.impact(), 0.0, 0.5)
    M.put(sfx, M.impact(), fz0, 1.0)                 # the freeze slam
    M.put(sfx, M.impact(), st["but"], 0.8)
    M.put(sfx, M.whoosh(0.3), st["but"], 0.8)
    M.put(sfx, M.impact(), st["final"], 1.0)
    M.put(sfx, stab([M.hz(-21), M.hz(-14), M.hz(-9), M.hz(3)]), st["final"], 1.0)
    M.put(sfx, M.sparkle(M.hz(15)), st["final"] + 0.2, 0.8)
    M.put(sfx, M.pop(), st["cta"] + 0.9, 0.8)
    vo_at = [0.05, fz0 + 0.12, st["but"] + 0.02, st["final"] + 0.1, st["cta"] + 0.15]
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
    out = os.path.join(OUT, "pullup.wav")
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out

def render(tl):
    total = sum(tl["phases"].values())
    nf = int(round(total * FPS))
    tt = tier_change_times(tl)
    vtmp = os.path.join(OUT, "video.part.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", vtmp], stdin=subprocess.PIPE)
    for f in range(nf):
        p.stdin.write(frame_at(tl, f / FPS, tt).convert("RGB").tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("video encode failed")
    wav = build_audio(tl, nf / FPS, tt)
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
        tt = tier_change_times(tl)
        for s_ in os.environ["PREVIEW"].split(","):
            frame_at(tl, float(s_), tt).convert("RGB").save(os.path.join(OUT, "still_%05.2f.png" % float(s_)))
        sys.exit(0)
    render(tl)
