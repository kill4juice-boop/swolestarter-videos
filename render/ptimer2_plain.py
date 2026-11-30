"""REACTION RANK CHECK, PART 2 - first cut (Pillow only, ticking soundtrack, 9 s loop).
Kept as the fallback for the part 2 post; ptimer2.py is the full version built on the shared kit.
usage: ptimer2_plain.py render
"""
import math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = f"{HERE}/out_ptimer2_plain"
W, H, FPS, N = 1080, 1920, 30, 270
G = '/usr/share/fonts/truetype/google-fonts/'
FONT_DIR = os.environ.get('FONT_DIR')
ANTON = FONT_DIR + '/Anton-Regular.ttf' if FONT_DIR else G + 'ofl/anton/Anton-Regular.ttf'
POP = FONT_DIR + '/Poppins-Bold.ttf' if FONT_DIR else G + 'Poppins-Bold.ttf'
SS = 4  # supersample for vector shapes

# ---------- palette (sampled from Part 1) ----------
BG = (11, 13, 14)
OFFWHITE = (245, 246, 239)
ORANGE = (235, 92, 61)
YELLOW = (242, 196, 56)
GREY_TXT = (140, 140, 147)
PILL = (38, 39, 44)
SEG_DARK = (40, 40, 46)
INK = (16, 15, 15)
RANKS = [
    ('NPC', (153, 153, 164)),
    ('BRONZE', (201, 143, 79)),
    ('SILVER', (203, 208, 217)),
    ('GOLD', (242, 196, 56)),
    ('PLATINUM', (111, 219, 200)),
    ('DIAMOND', (112, 178, 255)),
    ('MASTER', (178, 116, 255)),
    ('FINAL BOSS', (255, 98, 64)),
]

# ---------- timer model ----------
TARGET = 777          # hundredths
RAMP_START = 5.0      # seconds of video: normal speed until here
ACC = 1.2             # speed gained per second after that
VMAX = 3.4


def speed_at(tau):
    return 1.0 if tau <= RAMP_START else min(1 + ACC * (tau - RAMP_START), VMAX)


def _disp_cont(tau):
    if tau <= RAMP_START:
        return tau
    t = tau - RAMP_START
    t_cap = (VMAX - 1) / ACC
    if t <= t_cap:
        return RAMP_START + t + ACC * t * t / 2
    return RAMP_START + t_cap + ACC * t_cap * t_cap / 2 + VMAX * (t - t_cap)


def build_table():
    cont = [_disp_cont(n / FPS) for n in range(N)]
    crown = min(range(N), key=lambda n: abs(cont[n] - TARGET / 100))
    delta = TARGET / 100 - cont[crown]
    start = int(RAMP_START * FPS)
    vals = []
    for n in range(N):
        w = 0.0 if n <= start else min(1.0, (n - start) / (crown - start))
        vals.append(int(round((cont[n] + delta * w) * 100)))
    assert vals[crown] == TARGET
    assert vals.count(TARGET) == 1
    assert all(b > a for a, b in zip(vals, vals[1:])), 'timer must strictly increase'
    return vals, crown


VALS, CROWN = build_table()


def rank_of(n):
    d = n - CROWN
    a = abs(d)
    if a == 0: return 7
    if a == 1: return 6
    if a <= 3: return 5
    if a <= 7: return 4
    if a <= 15: return 3
    if a <= 30: return 2
    if d < 0 and a <= 75: return 1
    if d > 0 and a <= 45: return 1
    return 0


OUTRO_START = CROWN + 20

# ---------- font helpers ----------
_fc = {}


def font(path, size):
    k = (path, int(round(size)))
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, k[1])
    return _fc[k]


def cap_ratio(path):
    f = font(path, 1000)
    return -f.getbbox('H', anchor='ls')[1] / 1000


CAP_A, CAP_P = cap_ratio(ANTON), cap_ratio(POP)


def anton(cap):
    return font(ANTON, cap / CAP_A)


def pop(cap):
    return font(POP, cap / CAP_P)


def text_c(d, cx, cap_top, cap, txt, path, fill):
    """draw txt centred on cx with its capital letters spanning cap_top..cap_top+cap"""
    f = font(path, cap / (CAP_A if path == ANTON else CAP_P))
    d.text((cx, cap_top + cap), txt, font=f, fill=fill, anchor='ms')
    return f


def ss_layer(w, h):
    im = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def down(im):
    return im.resize((im.width // SS, im.height // SS), Image.LANCZOS)


# ---------- backgrounds ----------
def glow(cx, cy, radius, colour, power=1.6):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / radius
    f = np.clip(1 - r, 0, 1) ** power
    return f[..., None] * np.array(colour, np.float32)[None, None, :]


def make_backgrounds():
    base = np.zeros((H, W, 3), np.float32) + np.array(BG, np.float32)
    base += glow(540, 980, 900, (12, 7, 2))
    base += glow(540, 1310, 380, (26, 14, 5))
    hot = base + glow(540, 760, 1000, (70, 10, 4), 1.3) + glow(540, 1310, 420, (40, 6, 0))
    gold = base + glow(540, 760, 1100, (120, 86, 10), 1.1) + glow(540, 1280, 520, (90, 60, 0))
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 0.6, (H, W, 1)).astype(np.float32)   # hides banding
    to = lambda a: Image.fromarray(np.clip(a + noise, 0, 255).astype(np.uint8))
    return to(base), to(hot), to(gold)


# ---------- small vector icons ----------
def hex_pts(cx, cy, r, rot=-90):
    return [(cx + r * math.cos(math.radians(rot + 60 * i)), cy + r * math.sin(math.radians(rot + 60 * i))) for i in range(6)]


def star_pts(cx, cy, r, inner=0.42):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * inner
        a = math.radians(-90 + 36 * i)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def crown_pts(cx, cy, w, h):
    """simple 3-point crown, centred on (cx, cy)"""
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    return [(x0, y1), (x0 - w * 0.04, y0 + h * 0.18), (cx - w * 0.24, y0 + h * 0.55), (cx, y0),
            (cx + w * 0.24, y0 + h * 0.55), (x1 + w * 0.04, y0 + h * 0.18), (x1, y1)]


def lighten(c, k):
    return tuple(int(v + (255 - v) * k) for v in c)


def badge(colour, boss=False, size=124):
    im, d = ss_layer(size, size)
    c = size * SS / 2
    R = size * SS / 2 - 2
    d.polygon(hex_pts(c, c, R), fill=(255, 255, 255, 255))
    d.polygon(hex_pts(c, c, R * 0.865), fill=INK + (255,))
    d.polygon(hex_pts(c, c, R * 0.79), fill=colour + (255,))
    d.polygon(hex_pts(c, c, R * 0.52), fill=lighten(colour, 0.45) + (255,))
    if boss:
        d.polygon(crown_pts(c, c + R * 0.02, R * 0.62, R * 0.42), fill=INK + (255,))
    else:
        d.polygon(star_pts(c, c + R * 0.02, R * 0.3), fill=INK + (255,))
    return down(im)


def warn_icon(size=62, colour=YELLOW):
    im, d = ss_layer(size, size)
    s = size * SS
    d.polygon([(s * 0.5, s * 0.06), (s * 0.97, s * 0.9), (s * 0.03, s * 0.9)], fill=colour + (255,))
    d.rounded_rectangle([s * 0.455, s * 0.36, s * 0.545, s * 0.66], radius=s * 0.04, fill=INK + (255,))
    d.ellipse([s * 0.445, s * 0.71, s * 0.555, s * 0.82], fill=INK + (255,))
    return down(im)


# ---------- pre-rendered UI rows ----------
def rank_row(i):
    name, colour = RANKS[i]
    cap = 92
    f = anton(cap)
    tw = f.getlength(name)
    bsz, gap = 124, 22
    total = bsz + gap + tw
    im = Image.new('RGBA', (W, 140), (0, 0, 0, 0))
    x0 = (W - total) / 2
    im.alpha_composite(badge(colour, boss=(i == 7), size=bsz), (int(x0), 8))
    ImageDraw.Draw(im).text((x0 + bsz + gap, 24 + cap), name, font=f, fill=colour, anchor='ls')
    return im


BAR_X0, BAR_X1, BAR_H = 120, 960, 25


def bar_row(i):
    w = BAR_X1 - BAR_X0
    im, d = ss_layer(w, BAR_H)
    gap = 10
    seg = (w - 7 * gap) / 8
    for k in range(8):
        x = k * (seg + gap)
        col = RANKS[k][1] if k <= i else SEG_DARK
        d.rounded_rectangle([x * SS, 0, (x + seg) * SS, BAR_H * SS - 1], radius=BAR_H * SS / 2, fill=col + (255,))
    return down(im)


def static_layer():
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    # pill
    cap = 26
    f = pop(cap)
    a, b = 'REACTION RANK CHECK  ', '·  PART 2'
    wa, wb = f.getlength(a), f.getlength(b)
    pw, ph, cy = int(wa + wb + 76), 66, 142
    pl, pd = ss_layer(pw, ph)
    pd.rounded_rectangle([0, 0, pw * SS - 1, ph * SS - 1], radius=ph * SS / 2, fill=PILL + (255,))
    im.alpha_composite(down(pl), ((W - pw) // 2, cy - ph // 2))
    d = ImageDraw.Draw(im)
    tx = (W - (wa + wb)) / 2
    d.text((tx, cy + cap / 2), a, font=f, fill=(255, 255, 255), anchor='ls')
    d.text((tx + wa, cy + cap / 2), b, font=f, fill=(255, 122, 92), anchor='ls')
    # title
    text_c(d, 540, 232, 98, 'PAUSE AT', ANTON, OFFWHITE)
    d.rectangle([110, 344, 970, 492], fill=ORANGE)
    text_c(d, 540, 369, 98, 'EXACTLY 7.77', ANTON, INK)
    # labels
    text_c(d, 540, 880, 25, 'IF YOU PAUSE NOW:', POP, GREY_TXT)
    d.rectangle([282, 1474, 798, 1476], fill=(96, 96, 100))
    return im


# ---------- character ----------
SKIN = (241, 148, 62)
OUT = (43, 27, 18)
TANK = (245, 246, 239)
SHORTS = (52, 54, 64)
SWEAT = (125, 172, 238)
CU = 0.34            # character units -> output pixels
CW, CH = 981, 1300   # canvas in units
OY = 130             # head-room for the crown


def draw_char(brows='angry', eyes='normal', mouth='smile', arms='fists', sweat=1, crown=False):
    k = CU * SS
    im = Image.new('RGBA', (int(CW * k), int(CH * k)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = lambda x, y: (x * k, (y + OY) * k)
    ow = 6 * k

    def box(x0, y0, x1, y1):
        return [x0 * k, (y0 + OY) * k, x1 * k, (y1 + OY) * k]

    def capsule(a, b, r, fill):
        a, b, r = P(*a), P(*b), r * k
        for rr, col in ((r + ow, OUT), (r, fill)):
            d.line([a, b], fill=col + (255,), width=int(2 * rr))
            for p in (a, b):
                d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=col + (255,))

    def circ(cx, cy, r, fill, outline=True):
        if outline:
            d.ellipse(box(cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6), fill=OUT + (255,))
        d.ellipse(box(cx - r, cy - r, cx + r, cy + r), fill=fill + (255,))

    def rrect(x0, y0, x1, y1, rad, fill):
        d.rounded_rectangle(box(x0 - 6, y0 - 6, x1 + 6, y1 + 6), radius=(rad + 6) * k, fill=OUT + (255,))
        d.rounded_rectangle(box(x0, y0, x1, y1), radius=rad * k, fill=fill + (255,))

    M = lambda x: 974 - x   # mirror around the body centre (487)

    # arms that sit behind the body
    if arms == 'down':
        capsule((372, 470), (322, 660), 40, SKIN)
        capsule((M(372), 470), (M(322), 660), 40, SKIN)
    if arms == 'up':
        capsule((385, 480), (268, 300), 40, SKIN)
        capsule((M(385), 480), (M(268), 300), 40, SKIN)
    # legs + shoes
    rrect(378, 800, 468, 1070, 22, SKIN)
    rrect(506, 800, 596, 1070, 22, SKIN)
    for cx in (412, 562):
        d.ellipse(box(cx - 64, 1048 - 6, cx + 64, 1128 + 6), fill=OUT + (255,))
        d.ellipse(box(cx - 58, 1048, cx + 58, 1128), fill=(250, 250, 246, 255))
    # shorts + tank
    rrect(357, 640, 617, 835, 14, SHORTS)
    d.line([P(487, 792), P(487, 838)], fill=OUT + (255,), width=int(6 * k))
    rrect(377, 425, 597, 652, 10, TANK)
    # raised fists in front of the body
    if arms == 'fists':
        capsule((338, 458), (240, 585), 40, SKIN)
        capsule((M(338), 458), (M(240), 585), 40, SKIN)
        circ(336, 448, 48, SKIN)
        circ(M(336), 448, 48, SKIN)
    if arms == 'up':
        circ(262, 290, 50, SKIN)
        circ(M(262), 290, 50, SKIN)
    if arms == 'down':
        circ(320, 668, 46, SKIN)
        circ(M(320), 668, 46, SKIN)
    # head
    hx, hy, hr = 487, 290, 160
    circ(hx, hy, hr, SKIN)
    # headband clipped to the head
    band = Image.new('RGBA', im.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    bd.rectangle(box(hx - hr, 150, hx + hr, 214), fill=(250, 250, 246, 255))
    bd.rectangle(box(hx - hr, 164, hx + hr, 172), fill=ORANGE + (255,))
    bd.rectangle(box(hx - hr, 180, hx + hr, 188), fill=ORANGE + (255,))
    bd.rectangle(box(hx - hr, 146, hx + hr, 150), fill=OUT + (255,))
    bd.rectangle(box(hx - hr, 214, hx + hr, 218), fill=OUT + (255,))
    hm = Image.new('L', im.size, 0)
    ImageDraw.Draw(hm).ellipse(box(hx - hr, hy - hr, hx + hr, hy + hr), fill=255)
    band.putalpha(ImageChops.multiply(band.getchannel('A'), hm))
    im.alpha_composite(band)
    d = ImageDraw.Draw(im)
    # cheeks
    for cx in (392, M(392)):
        d.ellipse(box(cx - 27, 352 - 15, cx + 27, 352 + 15), fill=(238, 112, 84, 255))
    # eyes
    ex = (430, M(430))
    if eyes == 'happy':
        for cx in ex:
            d.arc(box(cx - 36, 268, cx + 36, 332), 200, 340, fill=OUT + (255,), width=int(13 * k))
    else:
        er, pr = (46, 15) if eyes == 'wide' else (40, 21)
        for i, cx in enumerate(ex):
            circ(cx, 292, er, (255, 255, 255))
            dx = 6 if i == 0 else -6
            dy = 14 if eyes == 'down' else (0 if eyes == 'wide' else 4)
            if eyes == 'wide':
                dx = 0
            d.ellipse(box(cx + dx - pr, 292 + dy - pr, cx + dx + pr, 292 + dy + pr), fill=(30, 34, 60, 255))
            d.ellipse(box(cx + dx - 14, 292 + dy - 15, cx + dx - 2, 292 + dy - 3), fill=(255, 255, 255, 255))
    # brows
    def brow(a, b):
        a, b = P(*a), P(*b)
        w = 15 * k
        d.line([a, b], fill=OUT + (255,), width=int(w))
        for p in (a, b):
            d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=OUT + (255,))
    if brows == 'angry':
        brow((396, 212), (458, 240)); brow((M(396), 212), (M(458), 240))
    elif brows == 'worried':
        brow((392, 236), (452, 214)); brow((M(392), 236), (M(452), 214))
    elif brows == 'sad':
        brow((390, 244), (454, 222)); brow((M(390), 244), (M(454), 222))
    # mouth
    if mouth == 'smile':
        d.arc(box(455, 330, 519, 388), 20, 160, fill=OUT + (255,), width=int(9 * k))
    elif mouth == 'frown':
        d.arc(box(455, 368, 519, 424), 200, 340, fill=OUT + (255,), width=int(9 * k))
    elif mouth == 'o':
        d.ellipse(box(462, 352, 512, 412), fill=OUT + (255,))
        d.ellipse(box(472, 376, 502, 406), fill=(206, 78, 70, 255))
    elif mouth == 'grin':
        d.pieslice(box(440, 318, 534, 412), 0, 180, fill=OUT + (255,))
        d.pieslice(box(452, 330, 522, 400), 0, 180, fill=(255, 255, 255, 255))
    # crown
    if crown:
        pts = [P(*p) for p in crown_pts(487, 96, 232, 116)]
        d.polygon(pts, fill=OUT + (255,))
        inner = [P(*p) for p in crown_pts(487, 98, 206, 94)]
        d.polygon(inner, fill=(250, 204, 60, 255))
        d.rectangle(box(386, 132, 588, 146), fill=(232, 170, 30, 255))
        for cx, cy in ((487, 44), (374, 62), (600, 62)):
            circ(cx, cy, 14, (250, 204, 60))
        circ(487, 108, 13, ORANGE)
    # white sticker outline
    a = im.getchannel('A')
    grow = a.filter(ImageFilter.GaussianBlur(7 * k)).point(lambda v: 255 if v > 26 else 0)
    grow = grow.filter(ImageFilter.GaussianBlur(1.2 * k)).point(lambda v: min(255, int(max(0, v - 96) * 4)))
    sticker = Image.new('RGBA', im.size, (255, 255, 255, 0))
    sticker.putalpha(grow)
    sticker.alpha_composite(im)
    d = ImageDraw.Draw(sticker)
    # sweat drops (outside the sticker edge, like Part 1)
    drops = [(286, 246, 1.0), (700, 200, 0.85), (262, 150, 0.7)][:sweat]
    for sx, sy, sc in drops:
        r = 15 * sc
        d.polygon([P(sx, sy - 34 * sc), P(sx - r * 0.92, sy - 4 * sc), P(sx + r * 0.92, sy - 4 * sc)], fill=SWEAT + (255,))
        d.ellipse(box(sx - r, sy - r, sx + r, sy + r), fill=SWEAT + (255,))
    return down(sticker)


CHAR_X = 540 - int(487 * CU)
FLOOR_Y = 1475
CHAR_Y = FLOOR_Y - int((1128 + OY + 22) * CU)


# ---------- frame renderer ----------
class Renderer:
    def __init__(self):
        self.bg, self.hot, self.gold = make_backgrounds()
        self.static = static_layer()
        self.rank_rows = [rank_row(i) for i in range(8)]
        self.bars = [bar_row(i) for i in range(8)]
        self.warn = warn_icon()
        self.poses = {
            'ready': draw_char('angry', 'normal', 'smile', 'fists', 1),
            'panic': draw_char('worried', 'wide', 'o', 'fists', 3),
            'crown': draw_char('none', 'happy', 'grin', 'up', 0, crown=True),
            'late': draw_char('sad', 'down', 'frown', 'down', 1),
        }
        self.f_timer = anton(250)
        self.cell = max(self.f_timer.getlength(c) for c in '0123456789') + 6
        self.dot = self.f_timer.getlength('.') + 2
        self.rng = random.Random(42)

    def frame(self, n):
        tau = n / FPS
        v = speed_at(tau)
        heat = min(1.0, max(0.0, (v - 1) / 1.9))
        is_crown = n == CROWN
        r = self.rng
        jit = lambda amp: (r.uniform(-amp, amp), r.uniform(-amp, amp))
        # background
        if is_crown:
            im = self.gold.copy()
        else:
            pulse = 0.82 + 0.18 * math.sin(tau * 2 * math.pi * 3)
            im = Image.blend(self.bg, self.hot, heat * pulse) if heat > 0 else self.bg.copy()
        im = im.convert('RGBA')
        im.alpha_composite(self.static)
        d = ImageDraw.Draw(im)
        # twist line
        if tau < RAMP_START:
            cap = 50
            f = anton(cap)
            txt = 'THE TIMER SPEEDS UP'
            tw = f.getlength(txt)
            d.text((540, 517 + cap), txt, font=f, fill=YELLOW, anchor='ms')
            if int(tau * 3) % 2 == 0:
                for x in (540 - tw / 2 - 84, 540 + tw / 2 + 22):
                    im.alpha_composite(self.warn, (int(x), 511))
        else:
            k = min(1.0, (v - 1) / (VMAX - 1))
            col = tuple(int(a + (b - a) * k) for a, b in zip(YELLOW, (255, 64, 48)))
            if is_crown:
                col = YELLOW
            cap = 54 + 8 * math.sin(tau * 2 * math.pi * 3) ** 2
            dx, dy = jit(1 + 3 * k)
            d.text((540 + dx, 542 + cap / 2 + dy), f'{v:.1f}X SPEED', font=anton(cap), fill=col, anchor='ms')
        # timer
        val = VALS[n]
        s = f'{val // 100:02d}.{val % 100:02d}'
        widths = [self.dot if c == '.' else self.cell for c in s]
        x = 540 - sum(widths) / 2
        dx, dy = jit(max(0.0, min(6.0, (v - 1.25) * 3.2))) if not is_crown else (0, 0)
        col = (255, 214, 74) if is_crown else OFFWHITE
        for c, w in zip(s, widths):
            d.text((x + w / 2 + dx, 592 + 250 + dy), c, font=self.f_timer, fill=col, anchor='ms')
            x += w
        # rank + bar
        rk = rank_of(n)
        im.alpha_composite(self.rank_rows[rk], (0, 912))
        im.alpha_composite(self.bars[rk], (BAR_X0, 1054))
        # character
        if is_crown:
            pose, ox, oy = 'crown', 0, 0
        elif n >= OUTRO_START:
            pose, ox, oy = 'late', 0, 2 * math.sin(tau * 2 * math.pi * 1.2)
        elif tau >= RAMP_START:
            a = 2 + 5 * heat
            pose, ox, oy = 'panic', r.uniform(-a, a), r.uniform(-a * 0.4, a * 0.4)
        else:
            pose, ox, oy = 'ready', 0, 3 * math.sin(tau * 2 * math.pi * 1.5)
        im.alpha_composite(self.poses[pose], (int(CHAR_X + ox), int(CHAR_Y + oy)))
        # bottom copy
        if is_crown:
            text_c(d, 540, 1512, 54, 'YOU FOUND THE CROWN', ANTON, (255, 214, 74))
            text_c(d, 540, 1586, 25, 'Screenshot it. Comment 7.77.', POP, OFFWHITE)
        elif n >= OUTRO_START:
            text_c(d, 540, 1512, 54, 'TOO SLOW? IT LOOPS. GO AGAIN.', ANTON, OFFWHITE)
            text_c(d, 540, 1586, 25, 'Comment your time. Follow for Part 3.', POP, YELLOW)
        else:
            text_c(d, 540, 1512, 54, 'HOLD THE SCREEN TO PAUSE', ANTON, OFFWHITE)
            text_c(d, 540, 1586, 25, 'Only 1 frame has the crown. Find it.', POP, YELLOW)
        return im.convert('RGB')


# ---------- audio: one tick per second on the clock, faster ticks and a riser once it speeds up ----------
SR = 44100


def build_audio(path):
    t = np.arange(int(SR * N / FPS)) / SR
    out = np.zeros_like(t)
    rng = np.random.default_rng(3)

    def add(sig, at):
        i = int(at * SR)
        j = min(len(out), i + len(sig))
        out[i:j] += sig[:j - i]

    def tick(freq, amp, decay=0.014, noise=0.5):
        n = int(SR * 0.09)
        x = np.arange(n) / SR
        s = np.sin(2 * np.pi * freq * x) * np.exp(-x / decay)
        s += noise * rng.normal(0, 1, n) * np.exp(-x / 0.003)
        return amp * s

    def thump(amp):
        n = int(SR * 0.22)
        x = np.arange(n) / SR
        f = 95 * np.exp(-x / 0.06) + 42
        return amp * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x / 0.08)

    def crossings(step):
        res, nxt = [], step
        for n in range(N):
            while VALS[n] >= nxt:
                res.append((n / FPS, nxt))
                nxt += step
        return res

    add(tick(1320, 0.5, 0.03, 0.2), 0.0)
    for at, v in crossings(100):
        fade = 1.0 if at < 7.3 else max(0.0, 1 - (at - 7.3) / 0.9)
        k = min(1.0, max(0.0, (speed_at(at) - 1) / 2.4))
        add(tick(1750 + 500 * k, 0.75 * fade), at)
        add(thump(0.8 * fade), at)
    for at, v in crossings(25):
        if RAMP_START + 0.05 < at < OUTRO_START / FPS and v % 100:
            k = min(1.0, (speed_at(at) - 1) / 2.0)
            add(tick(2600, 0.16 + 0.2 * k, 0.006, 0.3), at)
    r0, r1 = RAMP_START, OUTRO_START / FPS
    m = (t >= r0) & (t < r1)
    sp = np.array([speed_at(x) for x in t[m]])
    ph = 2 * np.pi * np.cumsum(150 * sp ** 1.55) / SR
    env = ((t[m] - r0) / (r1 - r0)) ** 1.6 * np.clip((r1 - t[m]) / 0.05, 0, 1)
    ris = (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.2 * np.sin(3.01 * ph)) * env * 0.26
    out[m] += ris * (0.75 + 0.25 * np.sin(2 * np.pi * 9 * t[m]))
    for i, fr in enumerate((392.0, 330.0, 262.0)):
        n = int(SR * 0.24)
        x = np.arange(n) / SR
        s = (np.sin(2 * np.pi * fr * x) + 0.4 * np.sin(4 * np.pi * fr * x)) * np.exp(-x / 0.11) * np.clip(x / 0.004, 0, 1)
        add(0.34 * s, OUTRO_START / FPS + 0.03 + i * 0.2)
    out /= np.max(np.abs(out)) / 0.82
    out[-int(SR * 0.02):] *= np.linspace(1, 0, int(SR * 0.02))
    pcm = (np.stack([out, out], 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def render():
    os.makedirs(OUT_DIR, exist_ok=True)
    R = Renderer()
    silent, tmp = f"{OUT_DIR}/silent.mp4", f"{OUT_DIR}/silent.tmp.mp4"
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                          '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '15',
                          '-preset', 'medium', '-pix_fmt', 'yuv420p', '-r', str(FPS), tmp], stdin=subprocess.PIPE)
    for n in range(N):
        p.stdin.write(R.frame(n).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit('ffmpeg failed')
    os.replace(tmp, silent)
    wav = f"{OUT_DIR}/ticks.wav"
    build_audio(wav)
    final = f"{OUT_DIR}/pause-777-plain.mp4"
    subprocess.check_call(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', wav, '-map', '0:v', '-map', '1:a',
                           '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
                           final[:-4] + '.tmp.mp4'])
    os.replace(final[:-4] + '.tmp.mp4', final)
    print('done', final, 'crown frame', CROWN)


if __name__ == '__main__':
    if sys.argv[1] == 'render':
        render()
