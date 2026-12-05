"""swolestarter - Reaction Rank Check Part 6.
Pause at EXACTLY 6.66. The timer speeds up AND hides at 04.00.
Usage: python3 ptimer6.py stills   -> a few full-size PNGs to check
       python3 ptimer6.py video    -> pause-666.mp4 (with ticking audio)
Env: FONT_DIR (Anton-Regular.ttf, Poppins-Bold.ttf), OUT_DIR, OUT_NAME
"""
import math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
OUT = os.path.abspath(os.environ.get("OUT_DIR", os.path.dirname(os.path.abspath(__file__))))
OUT_NAME = os.environ.get("OUT_NAME", "pause-666.mp4")
_FD = os.environ.get("FONT_DIR")
ANTON = os.path.join(_FD, "Anton-Regular.ttf") if _FD else "/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf"
POP = os.path.join(_FD, "Poppins-Bold.ttf") if _FD else "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"

TARGET = 6.66
HIDE_AT = 4.00
RAMP_FROM, RAMP_TO, MAX_RATE = 3.00, 7.00, 2.5
HOLD_FRAMES = 12
END_T = 8.20
END_FRAMES = 36

CREAM = (245, 241, 230)
ORANGE = (240, 96, 58)
YELLOW = (245, 184, 61)
YELLOW2 = (245, 200, 66)
GREY = (139, 144, 153)
DARK = (26, 26, 26)
PINK = (255, 95, 162)
GOLD = (255, 211, 77)
BODY = (242, 138, 59)
DOT = "·"

# tier: name, colour, max distance from target
TIERS = [
    ("NPC", (156, 163, 175), 99),
    ("BRONZE", (198, 138, 78), 4.0),
    ("SILVER", (201, 206, 214), 3.0),
    ("GOLD", (242, 193, 78), 1.5),
    ("PLATINUM", (127, 209, 199), 0.7),
    ("DIAMOND", (111, 183, 255), 0.3),
    ("MASTER", (181, 123, 255), 0.12),
    ("FINAL BOSS", (229, 72, 59), 0.0),
]

_fc = {}
def font(path, cap):
    """Font sized so capital letters are `cap` px tall."""
    key = (path, cap)
    if key not in _fc:
        probe = ImageFont.truetype(path, 200)
        b = probe.getbbox("H")
        ratio = (b[3] - b[1]) / 200
        _fc[key] = ImageFont.truetype(path, max(8, round(cap / ratio)))
    return _fc[key]

def ctext(d, cx, base, s, f, fill):
    d.text((cx, base), s, font=f, fill=fill, anchor="ms")

# ---------------------------------------------------------------- background
def make_bg():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32)
    img[:] = (13, 13, 14)
    def glow(cx, cy, r, col, k):
        g = np.clip(1 - np.hypot(x - cx, y - cy) / r, 0, 1) ** 2 * k
        return g[..., None] * np.array(col, np.float32)
    img += glow(540, 1280, 720, (95, 42, 12), 1.0)
    img += glow(540, 640, 560, (55, 26, 10), 0.9)
    edge = np.clip(np.abs(x - 540) / 540, 0, 1) ** 3
    img *= (1 - 0.45 * edge)[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")

def triangle(d, cx, cy, size, col):
    h = size * 0.88
    d.polygon([(cx, cy - h / 2), (cx - size / 2, cy + h / 2), (cx + size / 2, cy + h / 2)], fill=col)
    f = font(ANTON, int(size * 0.5))
    d.text((cx, cy + h / 2 - size * 0.1), "!", font=f, fill=DARK, anchor="ms")

def header(img, part="PART 6"):
    d = ImageDraw.Draw(img)
    f = font(POP, 25)
    a, b = "REACTION RANK CHECK", "  " + DOT + "  " + part
    wa, wb = d.textlength(a, font=f), d.textlength(b, font=f)
    w = wa + wb + 76
    d.rounded_rectangle([540 - w / 2, 108, 540 + w / 2, 172], radius=32, fill=(36, 38, 43))
    x0 = 540 - (wa + wb) / 2
    d.text((x0, 152), a, font=f, fill=CREAM, anchor="ls")
    d.text((x0 + wa, 152), b, font=f, fill=ORANGE, anchor="ls")
    ctext(d, 540, 338, "PAUSE AT", font(ANTON, 108), CREAM)
    d.rectangle([111, 348, 969, 494], fill=ORANGE)
    ctext(d, 540, 477, "EXACTLY 6.66", font(ANTON, 112), DARK)

def footer(img, end=False):
    d = ImageDraw.Draw(img)
    d.line([(400, 1470), (680, 1470)], fill=(58, 59, 64), width=4)
    if end:
        ctext(d, 540, 1566, "FOLLOW FOR PART 7", font(ANTON, 62), CREAM)
        ctext(d, 540, 1614, "Replay it. The crown is in there.", font(POP, 29), YELLOW2)
    else:
        ctext(d, 540, 1566, "HOLD THE SCREEN TO PAUSE", font(ANTON, 62), CREAM)
        ctext(d, 540, 1614, "Only 1 frame has the crown. Find it.", font(POP, 29), YELLOW2)

# ---------------------------------------------------------------- badges
def star(cx, cy, r):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts

def hexagon(cx, cy, r):
    return [(cx + r * math.cos(math.radians(90 + 60 * k)), cy + r * math.sin(math.radians(90 + 60 * k))) for k in range(6)]

def crown(d, cx, cy, w, col):
    h = w * 0.72
    l, r, t, b = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    d.polygon([(l, b), (l, t + h * 0.25), (l + w * 0.27, t + h * 0.55), (cx, t), (r - w * 0.27, t + h * 0.55),
               (r, t + h * 0.25), (r, b)], fill=col)
    for px, py in [(l, t + h * 0.25), (cx, t), (r, t + h * 0.25)]:
        d.ellipse([px - w * 0.08, py - w * 0.08, px + w * 0.08, py + w * 0.08], fill=col)
    d.rectangle([l, b - h * 0.12, r, b + h * 0.06], fill=col)

_bc = {}
def badge(kind, size=112):
    if kind in _bc:
        return _bc[kind]
    S = 4
    im = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = size * S / 2
    if kind == "hidden":
        outer, inner = (74, 77, 85), (42, 44, 49)
    elif kind == "crew":
        outer, inner = PINK, (120, 30, 72)
    else:
        col = TIERS[kind][1]
        outer, inner = col, tuple(int(v * 0.5) for v in col)
    d.polygon(hexagon(c, c, c * 0.98), fill=(245, 245, 245) if kind == 7 else outer)
    d.polygon(hexagon(c, c, c * 0.84), fill=outer)
    d.polygon(hexagon(c, c, c * 0.66), fill=inner)
    if kind == "hidden":
        d.text((c, c * 1.32), "?", font=ImageFont.truetype(ANTON, int(c * 1.0)), fill=(150, 154, 162), anchor="ms")
    elif kind == "crew":
        d.text((c, c * 1.2), "7.86", font=ImageFont.truetype(ANTON, int(c * 0.62)), fill=(255, 225, 238), anchor="ms")
    elif kind == 7:
        crown(d, c, c * 1.04, c * 0.82, GOLD)
    else:
        d.polygon(star(c, c * 1.03, c * 0.38), fill=CREAM)
    _bc[kind] = im.resize((size, size), Image.LANCZOS)
    return _bc[kind]

# ---------------------------------------------------------------- character
def make_char(pose):
    s = 2
    im = Image.new("RGBA", (400 * s, 440 * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = lambda *v: [a * s for a in v]
    INK = (27, 27, 27)
    BLUE = (90, 176, 255)
    # legs + shoes
    d.rounded_rectangle(P(168, 296, 192, 396), radius=12 * s, fill=BODY)
    d.rounded_rectangle(P(208, 296, 232, 396), radius=12 * s, fill=BODY)
    d.rounded_rectangle(P(152, 386, 198, 414), radius=14 * s, fill=(250, 250, 250))
    d.rounded_rectangle(P(202, 386, 248, 414), radius=14 * s, fill=(250, 250, 250))
    d.line(P(156, 407, 194, 407), fill=(200, 200, 205), width=3 * s)
    d.line(P(206, 407, 244, 407), fill=(200, 200, 205), width=3 * s)
    # body
    d.rounded_rectangle(P(188, 148, 212, 176), radius=6 * s, fill=BODY)
    d.rounded_rectangle(P(154, 162, 246, 268), radius=30 * s, fill=BODY)
    d.rounded_rectangle(P(164, 174, 236, 270), radius=16 * s, fill=(250, 250, 250))
    d.rounded_rectangle(P(150, 256, 250, 312), radius=14 * s, fill=(43, 43, 46))
    d.line(P(200, 286, 200, 312), fill=(20, 20, 22), width=3 * s)
    # head
    d.ellipse(P(138, 38, 262, 162), fill=BODY)
    band = Image.new("L", im.size, 0)
    ImageDraw.Draw(band).rectangle(P(130, 58, 270, 84), fill=255)
    head = Image.new("L", im.size, 0)
    ImageDraw.Draw(head).ellipse(P(138, 38, 262, 162), fill=255)
    band = Image.fromarray(np.minimum(np.array(band), np.array(head)))
    im.paste((250, 250, 250, 255), (0, 0), band)
    stripes = Image.new("L", im.size, 0)
    sd = ImageDraw.Draw(stripes)
    sd.rectangle(P(130, 65, 270, 68), fill=255)
    sd.rectangle(P(130, 74, 270, 77), fill=255)
    stripes = Image.fromarray(np.minimum(np.array(stripes), np.array(band)))
    im.paste(BODY + (255,), (0, 0), stripes)
    d.polygon(P(146, 62, 98, 36, 112, 60, 146, 70), fill=(250, 250, 250))
    d.polygon(P(146, 72, 94, 74, 108, 88, 146, 80), fill=(250, 250, 250))

    def eyes(kind="open"):
        for ex in (178, 222):
            if kind == "open":
                d.ellipse(P(ex - 13, 92, ex + 13, 120), fill=(255, 255, 255), outline=INK, width=3 * s)
                d.ellipse(P(ex - 6, 102, ex + 6, 116), fill=INK)
            elif kind == "wide":
                d.ellipse(P(ex - 15, 89, ex + 15, 123), fill=(255, 255, 255), outline=INK, width=3 * s)
                d.ellipse(P(ex - 5, 101, ex + 5, 112), fill=INK)
            elif kind == "happy":
                d.arc(P(ex - 13, 98, ex + 13, 120), 200, 340, fill=INK, width=4 * s)
            elif kind == "squeeze":
                d.line(P(ex - 12, 100, ex + 2, 108, ex - 12, 116) if ex < 200 else P(ex + 12, 100, ex - 2, 108, ex + 12, 116),
                       fill=INK, width=4 * s, joint="curve")

    def arm(shoulder, elbow, hand):
        pts = [tuple(a * s for a in p) for p in (shoulder, elbow, hand)]
        d.line(pts, fill=BODY, width=26 * s, joint="curve")
        for p in pts[:2]:
            d.ellipse([p[0] - 13 * s, p[1] - 13 * s, p[0] + 13 * s, p[1] + 13 * s], fill=BODY)
        hx, hy = pts[2]
        d.ellipse([hx - 17 * s, hy - 17 * s, hx + 17 * s, hy + 17 * s], fill=BODY)

    def drop(x, y, r=7, col=BLUE):
        d.polygon(P(x, y - r * 2.2, x - r, y, x + r, y), fill=col)
        d.ellipse(P(x - r, y - r, x + r, y + r), fill=col)

    def brows(angle):
        for ex, sg in ((178, 1), (222, -1)):
            d.line(P(ex - 14, 86 - angle * sg, ex + 14, 86 + angle * sg), fill=INK, width=5 * s)

    LS, RS = (160, 182), (240, 182)
    if pose == "ready":
        eyes("open"); brows(4)
        d.arc(P(186, 126, 214, 144), 20, 160, fill=INK, width=4 * s)
        arm(LS, (140, 228), (150, 268)); arm(RS, (260, 228), (250, 268))
    elif pose == "nervous":
        eyes("wide")
        d.ellipse(P(193, 131, 207, 147), fill=INK)
        drop(128, 70); drop(272, 62); drop(282, 92, 5)
        arm(LS, (128, 222), (150, 172)); arm(RS, (272, 222), (250, 172))
    elif pose == "cover":
        d.line(P(186, 140, 193, 134, 200, 140, 207, 134, 214, 140), fill=INK, width=4 * s, joint="curve")
        drop(276, 64)
        arm(LS, (132, 214), (180, 106)); arm(RS, (268, 214), (220, 106))
    elif pose == "celebrate":
        eyes("happy")
        d.chord(P(180, 120, 220, 152), 0, 180, fill=INK)
        d.chord(P(190, 136, 210, 152), 0, 180, fill=(232, 80, 70))
        arm(LS, (124, 136), (112, 78)); arm(RS, (276, 136), (288, 78))
        for (x, y, r) in ((70, 120, 16), (330, 110, 14), (96, 40, 10), (312, 36, 12)):
            d.polygon(P(x, y - r, x + r * 0.3, y - r * 0.3, x + r, y, x + r * 0.3, y + r * 0.3,
                        x, y + r, x - r * 0.3, y + r * 0.3, x - r, y, x - r * 0.3, y - r * 0.3), fill=GOLD)
    elif pose == "cry":
        eyes("squeeze")
        d.arc(P(184, 134, 216, 156), 200, 340, fill=INK, width=4 * s)
        d.rounded_rectangle(P(160, 112, 170, 160), radius=5 * s, fill=BLUE)
        d.rounded_rectangle(P(230, 112, 240, 160), radius=5 * s, fill=BLUE)
        arm(LS, (140, 230), (152, 274)); arm(RS, (260, 230), (248, 274))
    elif pose == "shocked":
        eyes("wide")
        d.ellipse(P(188, 128, 212, 156), fill=INK)
        arm(LS, (124, 214), (150, 132)); arm(RS, (276, 214), (250, 132))

    alpha = im.split()[3]
    ring = alpha.filter(ImageFilter.MaxFilter(15))
    base = Image.new("RGBA", im.size, (255, 255, 255, 0))
    base.putalpha(ring)
    out = Image.alpha_composite(base, im)
    k = 0.85 / s
    return out.resize((int(out.width * k), int(out.height * k)), Image.LANCZOS)

# ---------------------------------------------------------------- timeline
def timeline():
    vals = [0.0] * HOLD_FRAMES
    t = 0.0
    while t < END_T:
        r = 1.0 if t < RAMP_FROM else min(MAX_RATE, 1 + (MAX_RATE - 1) / (RAMP_TO - RAMP_FROM) * (t - RAMP_FROM))
        t += r / FPS
        vals.append(t)
    h = next(i for i, v in enumerate(vals) if v >= HIDE_AT)
    j = next(i for i, v in enumerate(vals) if v >= TARGET)
    delta = TARGET - vals[j]
    for k in range(h, len(vals)):
        vals[k] += delta * min(1.0, (k - h) / (j - h))
    vals[j] = TARGET
    shown = [round(v + 1e-9, 2) for v in vals]
    rates = [1.0 if v < RAMP_FROM else min(MAX_RATE, 1 + (MAX_RATE - 1) / (RAMP_TO - RAMP_FROM) * (v - RAMP_FROM)) for v in vals]
    return vals, shown, rates, j

def tier_index(v):
    dist = abs(v - TARGET)
    if dist < 0.005:
        return 7
    idx = 0
    for i, (_, _, mx) in enumerate(TIERS[:7]):
        if dist <= mx:
            idx = i
    return idx

# ---------------------------------------------------------------- frames
class Renderer:
    def __init__(self):
        bg = make_bg()
        self.base = bg.copy(); header(self.base); footer(self.base)
        self.base_end = bg.copy(); header(self.base_end); footer(self.base_end, end=True)
        self.poses = {p: make_char(p) for p in ("ready", "nervous", "cover", "celebrate", "cry", "shocked")}
        self.vals, self.shown, self.rates, self.crown_i = timeline()
        self.n_run = len(self.vals)

    def put_char(self, img, pose):
        c = self.poses[pose]
        img.paste(c, (540 - c.width // 2, 1466 - int(414 * 0.85)), c)

    def progress(self, d, lit, col_override=None):
        x, gap = 122, 12
        sw = (836 - 7 * gap) / 8
        for i in range(8):
            col = (42, 43, 47)
            if i <= lit:
                col = col_override or TIERS[i][1]
            d.rounded_rectangle([x + i * (sw + gap), 1050, x + i * (sw + gap) + sw, 1074], radius=12, fill=col)

    def rank_row(self, img, d, label, col, bkind):
        f = font(ANTON, 92)
        b = badge(bkind)
        tw = d.textlength(label, font=f)
        total = b.width + 22 + tw
        x0 = 540 - total / 2
        img.paste(b, (int(x0), 982 - b.height // 2), b)
        d.text((x0 + b.width + 22, 1032), label, font=f, fill=col, anchor="ls")

    def subline(self, d, text, col, warn=True):
        f = font(ANTON, 56)
        tw = d.textlength(text, font=f)
        ctext(d, 540, 575, text, f, col)
        if warn:
            for sx in (540 - tw / 2 - 46, 540 + tw / 2 + 46):
                triangle(d, sx, 546, 60, YELLOW)

    def frame(self, i):
        if i >= self.n_run:
            return self.end_frame()
        img = self.base.copy()
        d = ImageDraw.Draw(img)
        v, shown, rate = self.vals[i], self.shown[i], self.rates[i]
        timer = f"{shown:05.2f}"
        is_crown = i == self.crown_i
        is_crew = i == self.crown_i + 1
        hidden = v >= HIDE_AT and not is_crown
        ti = tier_index(shown)
        big = font(ANTON, 255)
        if is_crown:
            self.subline(d, "YOU CAUGHT THE CROWN", GOLD, warn=False)
            ctext(d, 540, 848, timer, big, GOLD)
            ctext(d, 540, 905, "IF YOU PAUSE NOW:", font(POP, 24), GREY)
            self.rank_row(img, d, "FINAL BOSS", GOLD, 7)
            self.progress(d, 7, GOLD)
            self.put_char(img, "celebrate")
            return img
        if hidden:
            self.subline(d, f"TIMER HIDDEN {DOT} {rate:.1f}X SPEED", YELLOW)
            ctext(d, 540, 848, "??.??", big, (82, 85, 94))
            ctext(d, 540, 905, "IF YOU PAUSE NOW:", font(POP, 24), GREY)
            if is_crew:
                self.rank_row(img, d, "7.86 CREW", PINK, "crew")
                self.progress(d, 6, PINK)
                self.put_char(img, "cry")
            else:
                self.rank_row(img, d, "???", (110, 114, 122), "hidden")
                self.progress(d, -1)
                self.put_char(img, "cover")
            label = "7.86 CREW" if is_crew else TIERS[ti][0]
            ctext(d, 540, 1116, f"you paused at {timer} {DOT} {label}", font(POP, 21), (120, 124, 132))
            return img
        if i < HOLD_FRAMES:
            self.subline(d, "SPEEDS UP + HIDES AT 04.00", YELLOW)
        else:
            self.subline(d, f"HIDES AT 04.00 {DOT} {rate:.1f}X SPEED", YELLOW)
        ctext(d, 540, 848, timer, big, CREAM)
        ctext(d, 540, 905, "IF YOU PAUSE NOW:", font(POP, 24), GREY)
        name, col, _ = TIERS[ti]
        self.rank_row(img, d, name, col, ti)
        self.progress(d, ti)
        self.put_char(img, "ready" if i < HOLD_FRAMES else "nervous")
        return img

    def end_frame(self):
        img = self.base_end.copy()
        d = ImageDraw.Draw(img)
        self.subline(d, "TIME'S UP", YELLOW, warn=False)
        ctext(d, 540, 800, "DID YOU GET IT?", font(ANTON, 122), CREAM)
        ctext(d, 540, 905, "COMMENT YOUR TIME BELOW", font(POP, 30), YELLOW2)
        ctext(d, 540, 1010, "7.86 CREW: THERE'S A FRAME FOR YOU", font(ANTON, 56), PINK)
        self.put_char(img, "shocked")
        return img

# ---------------------------------------------------------------- audio
def make_audio(r, path, n_frames):
    sr = 44100
    total = n_frames / FPS
    a = np.zeros(int(sr * total) + sr // 10, np.float32)
    def add(t0, snd):
        s0 = int(t0 * sr)
        e = min(len(a), s0 + len(snd))
        a[s0:e] += snd[:e - s0]
    def click(freq, vol):
        n = int(0.03 * sr)
        tt = np.arange(n) / sr
        return (np.sin(2 * np.pi * freq * tt) * np.exp(-tt * 160) * vol).astype(np.float32)
    vals = r.vals
    q = 0.25
    k = 1
    for i in range(1, len(vals)):
        while vals[i] >= k * q - 1e-9:
            frac = (k * q - vals[i - 1]) / max(1e-9, vals[i] - vals[i - 1])
            t0 = (i - 1 + min(max(frac, 0), 1)) / FPS
            hi = k % 4 == 0
            add(t0, click(1900 if hi else 1350, 0.55 if hi else 0.35))
            k += 1
    n = int(0.45 * sr)
    tt = np.arange(n) / sr
    buzz = (np.sign(np.sin(2 * np.pi * 150 * tt)) * 0.5 + np.sin(2 * np.pi * 225 * tt) * 0.5)
    buzz *= np.exp(-tt * 5) * 0.35
    add(r.n_run / FPS, buzz.astype(np.float32))
    a = np.clip(a, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((a * 32767).astype(np.int16).tobytes())

# ---------------------------------------------------------------- main
def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    r = Renderer()
    n = r.n_run + END_FRAMES
    print(f"frames={n} duration={n / FPS:.2f}s crown_frame={r.crown_i} shown={r.shown[r.crown_i]}"
          f" before={r.shown[r.crown_i - 1]} after={r.shown[r.crown_i + 1]}")
    if mode == "stills":
        h = next(i for i, v in enumerate(r.vals) if v >= HIDE_AT)
        picks = {"a_hold": 0, "b_silver": h - 3, "c_hidden": h + 15, "d_crown": r.crown_i,
                 "e_crew": r.crown_i + 1, "f_end": r.n_run + 5}
        os.makedirs(os.path.join(OUT, "stills"), exist_ok=True)
        for name, i in picks.items():
            r.frame(i).save(os.path.join(OUT, "stills", f"{name}.png"))
        return
    os.makedirs(OUT, exist_ok=True)
    tmp = os.path.join(OUT, "video_tmp.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "16", "-tune", "animation", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(r.frame(i).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("video encode failed")
    wav = os.path.join(OUT, "ticks.wav")
    make_audio(r, wav, n)
    final_tmp = os.path.join(OUT, "final_tmp.mp4")
    rc = subprocess.call(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", wav, "-map", "0:v", "-map", "1:a",
                          "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", final_tmp])
    if rc != 0:
        sys.exit("mux failed")
    os.replace(final_tmp, os.path.join(OUT, OUT_NAME))
    os.remove(tmp)
    print("done")

if __name__ == "__main__":
    main()
