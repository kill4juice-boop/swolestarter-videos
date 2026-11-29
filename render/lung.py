"""LUNG RANK CHECK: hold-your-breath play-along Reel with the swolestarter character. 1080x1920, 30 fps.
usage: lung.py vo | stills | render
"""
import bisect, json, math, os, subprocess, sys, wave
import numpy as np
import cairo
from PIL import Image, ImageDraw, ImageFilter
import reels2 as R
import make3 as M
import ranks as K

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_lung"
SR = M.SR
PI = math.pi
HOLD = 60.0
CX, CY, RR, SCL = 540, 870, 280, 1.62
SERIES = "LUNG RANK CHECK"
NEXT = "FOLLOW FOR MORE RANK CHECKS"

# starts at (s), name, colour, line on screen, line spoken
RANKS = [
    (0, "UNRANKED", (150, 152, 165), "10 seconds for Bronze.", "Ten seconds for bronze."),
    (10, "BRONZE", (214, 134, 62), "Easy... for now.", "Easy. For now."),
    (20, "SILVER", (205, 212, 224), "Your mate already quit.", "Your mate already quit."),
    (30, "GOLD", K.GOLD, "Lungs on fire yet?", "Lungs on fire yet?"),
    (40, "PLATINUM", (70, 224, 200), "Still here? Respect.", "Still here? Respect."),
    (50, "DIAMOND", (96, 180, 255), "DON'T. BREATHE.", "Don't. Breathe."),
    (60, "CHAMPION", (255, 64, 40), "", ""),
]
LINES = (["How long can you hold your breath?", "Deep breath in.", "Three.", "Two.", "One.", "Hold!"]
         + ["Bronze.", "Silver.", "Gold.", "Platinum.", "Diamond.", "Champion! Breathe!"]
         + [r[4] for r in RANKS[:6]] + ["Comment your rank, then send this to a mate."])
FACE = [(0, R.SKIN), (24, R.SKIN), (38, (255, 112, 64)), (48, (236, 74, 66)), (56, (200, 70, 110)), (60, (170, 78, 140))]


_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))
_GC = {}
NIGHT = (14, 18, 40)


def beat_times():
    out, t = [], 0.4
    while t < HOLD - 0.2:
        out.append(t)
        t += 60 / R.lerp(58, 132, (t / HOLD) ** 1.2)
    return out


BEATS = beat_times()                                 # heartbeat times, shared by picture and sound


def pulse(s):
    i = bisect.bisect_right(BEATS, s) - 1
    return math.exp(-6 * (s - BEATS[i])) if i >= 0 else 0.0


def make_bg():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, R.W, R.H)
    ctx = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, R.H)
    g.add_color_stop_rgb(0, 0.045, 0.06, 0.15)
    g.add_color_stop_rgb(0.55, 0.03, 0.04, 0.10)
    g.add_color_stop_rgb(1, 0.02, 0.025, 0.06)
    ctx.set_source(g)
    ctx.paint()
    v = cairo.RadialGradient(CX, CY, 300, CX, CY, 1150)
    v.add_color_stop_rgba(0, 0, 0, 0, 0)
    v.add_color_stop_rgba(1, 0, 0, 0, 0.55)
    ctx.set_source(v)
    ctx.paint()
    rng = np.random.default_rng(5)
    stars = [(rng.uniform(0, R.W), rng.uniform(0, R.H), rng.uniform(1.2, 3.2), rng.uniform(0.15, 0.55), rng.uniform(0, 6.28))
             for _ in range(150)]
    return surf, stars


BG_SURF, STARS = make_bg()


def frame(t):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, R.W, R.H)
    ctx = cairo.Context(surf)
    ctx.set_source_surface(BG_SURF, 0, 0)
    ctx.paint()
    for x, y, r, a, p in STARS:
        R.rgb(ctx, (200, 215, 255), a * (0.6 + 0.4 * math.sin(t * 2.2 + p)))
        ctx.new_path(); ctx.arc(x, y, r, 0, 2 * PI); ctx.fill()
    return surf, ctx


def glow_text(im, y, txt, size, fill, maxw=960):
    """Centred Anton text with a neon glow; y is the text origin, like R.ctext."""
    key = (txt, size, fill)
    if key not in _GC:
        f = R.fit(_D, txt, R.ANTON, size, maxw)
        bb = _D.textbbox((0, 0), txt, font=f)
        w, h, pad = bb[2] - bb[0], bb[3] - bb[1], 54
        layer = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((pad - bb[0], pad - bb[1]), txt, font=f, fill=tuple(fill) + (255,))
        g = layer.filter(ImageFilter.GaussianBlur(18))
        g.putalpha(g.getchannel("A").point(lambda a: min(255, int(a * 1.5))))
        _GC[key] = (Image.alpha_composite(g, layer), w, pad, bb[1])
    out, w, pad, top = _GC[key]
    im.paste(out, (int((R.W - w) / 2 - pad), int(y + top - pad)), out)


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    lens = []
    for i, line in enumerate(LINES):
        s, sr = k.create(line, voice=M.VOICE, speed=1.25, lang="en-gb")
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(f"{OUT}/vo_{i}.npy", s)
        lens.append(len(s) / SR)
    q_at = 0.05
    in_at = q_at + lens[0] + 0.15
    c3 = in_at + lens[1] + 0.2
    step = 0.7
    hold0 = round((c3 + 3 * step) * 30) / 30
    end = math.ceil((0.05 + lens[11] + 0.2 + lens[18] + 0.7) * 2) / 2
    json.dump(dict(q_at=q_at, in_at=in_at, c3=c3, step=step, hold0=hold0, end=end, vo=lens),
              open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs  hold starts %.2fs  end %.1fs" % (hold0 + HOLD + end, hold0, end))


# ---------- drawing ----------
def frac(x):
    return x - math.floor(x)


def lerpc(c1, c2, k):
    return tuple(a + (b - a) * k for a, b in zip(c1, c2))


def face_colour(s):
    for (s0, c0), (s1, c1) in zip(FACE, FACE[1:]):
        if s <= s1:
            return lerpc(c0, c1, (s - s0) / (s1 - s0))
    return FACE[-1][1]


def ang(sec):
    return -PI / 2 + 2 * PI * sec / HOLD


def ring(ctx, s, p):
    ctx.set_line_cap(cairo.LINE_CAP_BUTT)
    ctx.set_line_width(26)
    R.rgb(ctx, (255, 255, 255), 0.07)
    ctx.new_path(); ctx.arc(CX, CY, RR, 0, 2 * PI); ctx.stroke()
    for i in range(6):
        a1 = min(s, 10 * (i + 1))
        if a1 > 10 * i:
            for wd, al in ((70 + 14 * p, 0.10), (46 + 8 * p, 0.2), (26, 1.0)):
                R.rgb(ctx, RANKS[i + 1][2], al)
                ctx.set_line_width(wd)
                ctx.new_path(); ctx.arc(CX, CY, RR, ang(10 * i), ang(a1)); ctx.stroke()
    if 0 < s < HOLD:
        x, y = CX + RR * math.cos(ang(s)), CY + RR * math.sin(ang(s))
        K.glow(ctx, x, y, 50, (255, 255, 255), 0.55)
        R.rgb(ctx, (255, 255, 255)); ctx.new_path(); ctx.arc(x, y, 15, 0, 2 * PI); ctx.fill()
    for i in range(1, 7):
        x, y = CX + RR * math.cos(ang(10 * i)), CY + RR * math.sin(ang(10 * i))
        on = s >= 10 * i
        ctx.new_path(); ctx.arc(x, y, 25, 0, 2 * PI)
        R.rgb(ctx, RANKS[i][2] if on else NIGHT); ctx.fill_preserve()
        R.rgb(ctx, RANKS[i][2] if on else (86, 86, 98)); ctx.set_line_width(5); ctx.stroke()


def ring_labels(d, s):
    fn, fl = R.F(R.POP, 22), R.F(R.POP, 30)
    for i in range(1, 7):
        a = ang(10 * i)
        x, y = CX + RR * math.cos(a), CY + RR * math.sin(a)
        on = s >= 10 * i
        num, name = str(10 * i), RANKS[i][1]
        bb = d.textbbox((0, 0), num, font=fn)
        d.text((x - (bb[2] - bb[0]) / 2 - bb[0], y - (bb[1] + bb[3]) / 2), num, font=fn, fill=R.BG if on else R.DIM)
        bb = d.textbbox((0, 0), name, font=fl)
        w, mid = bb[2] - bb[0], (bb[1] + bb[3]) / 2
        if math.cos(a) > 0.3:
            pos = (x + 40 - bb[0], y - mid)
        elif math.cos(a) < -0.3:
            pos = (x - 40 - w - bb[0], y - mid)
        elif math.sin(a) > 0:
            pos = (x - w / 2 - bb[0], y + 50 - mid)
        else:
            pos = (x - w / 2 - bb[0], y - 50 - mid)
        d.text(pos, name, font=fl, fill=RANKS[i][2] if on else R.DIM)


def embers(ctx, s, t, col):
    for i in range(int(max(0.0, (s - 15) / 45) * 34)):
        h1, h2, h3 = frac(math.sin(i * 12.9898) * 43758.5453), frac(math.sin(i * 78.233) * 12543.137), frac(math.sin(i * 39.425) * 2543.77)
        f = frac(t * (0.18 + 0.3 * h2) + h3)
        R.rgb(ctx, col, 0.55 * (1 - f))
        ctx.new_path(); ctx.arc(CX + (h1 - 0.5) * 760 + 24 * math.sin(t * 2 + i), CY + 380 - f * 820, 3 + 3 * h2, 0, 2 * PI); ctx.fill()


def shock(ctx, lt, col):
    k = lt / 0.5
    R.rgb(ctx, col, 0.7 * (1 - k))
    ctx.set_line_width(12 * (1 - k) + 2)
    ctx.new_path(); ctx.arc(CX, CY, RR + 30 + 300 * R.ease(k), 0, 2 * PI); ctx.stroke()


def head(ctx, s, t, mode, k, p=0.0):
    """mode ready: k = how far through the breath in (0..1). hold: s seconds held. free: k = seconds since the end."""
    amp = max(0.0, (s - 18) / 42) * 5 if mode == "hold" else 0.0
    ctx.save()
    ctx.translate(CX + R.shake(t, amp), CY + R.shake(t + 3, amp))
    ctx.scale(SCL * (1 + 0.025 * p), SCL * (1 + 0.025 * p))
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if mode == "hold":
        col = face_colour(s)
        rc = 44 + 8 * min(1.0, s / 45) + (1.5 * math.sin(t * 22) if s > 40 else 0)
        stage = 0 if s < 10 else 1 if s < 30 else 2 if s < 45 else 3
    elif mode == "ready":
        col, rc, stage = R.SKIN, 30 + 14 * k, 0
    else:
        col, rc, stage = lerpc(face_colour(HOLD), R.SKIN, min(1.0, k / 1.5)), 30, 0
    tails = [[(78, -60), (78 + ln * 0.55, -52 + dy * 0.5 + 4 * math.sin(t * 7)), (78 + ln, -36 + dy + 8 * math.sin(t * 7 + 1))]
             for dy, ln in ((-6, 72), (14, 58))]
    blobs = [(0, 0, 90), (-56, 36, rc), (56, 36, rc)]
    for grow, c in ((R.O + R.S, R.STK), (R.O, R.INK), (0, None)):
        for pts in tails:
            R.poly(ctx, pts)
            R.rgb(ctx, c or R.TANK)
            ctx.set_line_width(18 + 2 * grow)
            ctx.stroke()
    for grow, c in ((R.O + R.S, R.STK), (R.O, R.INK), (0, None)):
        R.rgb(ctx, c or col)
        for x, y, r in blobs:
            ctx.new_path(); ctx.arc(x, y, r + grow, 0, 2 * PI); ctx.fill()
    R.ellipse(ctx, -34, -22, 36, 20)                # soft highlight
    R.rgb(ctx, (255, 255, 255), 0.16); ctx.fill()
    ctx.save()                                      # headband
    ctx.new_path(); ctx.arc(0, 0, 90, 0, 2 * PI); ctx.clip()
    R.rgb(ctx, R.TANK); ctx.rectangle(-95, -80, 190, 32); ctx.fill()
    R.rgb(ctx, R.ACC); ctx.rectangle(-95, -67, 190, 7); ctx.fill()
    R.rgb(ctx, R.INK); ctx.set_line_width(4)
    for yy in (-80, -48):
        ctx.move_to(-90, yy); ctx.line_to(90, yy); ctx.stroke()
    ctx.restore()
    for sx in (-1, 1):
        R.ellipse(ctx, sx * 58, 42, 17, 10)
        R.rgb(ctx, R.ACC, 0.4); ctx.fill()
    ey = -8
    for sx in (-1, 1):                              # eyes and brows
        ex = sx * 31
        if mode == "free":
            ctx.new_path(); ctx.arc(ex, ey + 8, 17, PI, 2 * PI)
            R.rgb(ctx, R.INK); ctx.set_line_width(8); ctx.stroke()
            continue
        if stage == 3:
            R.poly(ctx, [(ex + sx * 14, ey - 13), (ex - sx * 11, ey), (ex + sx * 14, ey + 13)])
            R.rgb(ctx, R.INK); ctx.set_line_width(8); ctx.stroke()
        else:
            rx, ry, pr = (25, 31, 7) if stage == 2 else (21, 26, 11)
            R.ellipse(ctx, ex, ey, rx, ry)
            R.rgb(ctx, (255, 255, 255)); ctx.fill_preserve()
            R.rgb(ctx, R.INK); ctx.set_line_width(5); ctx.stroke()
            ctx.new_path(); ctx.arc(ex, ey + 2, pr, 0, 2 * PI); R.rgb(ctx, R.INK); ctx.fill()
            ctx.new_path(); ctx.arc(ex + 4, ey - 3, pr * 0.36, 0, 2 * PI); R.rgb(ctx, (255, 255, 255)); ctx.fill()
        e = (0.2, 0.9, -0.7, 1.0)[stage]
        R.poly(ctx, [(ex - sx * 12, ey - 38 + 12 * e), (ex + sx * 16, ey - 46 - 4 * e)])
        R.rgb(ctx, R.INK); ctx.set_line_width(10); ctx.stroke()
    if mode == "ready":                             # mouth
        R.ellipse(ctx, 0, 46, 9 + 9 * k, 11 + 11 * k)
        R.rgb(ctx, R.INK); ctx.fill()
    elif mode == "free":
        R.ellipse(ctx, 0, 48, 24, 26)
        R.rgb(ctx, R.INK); ctx.fill()
        R.ellipse(ctx, 0, 60, 13, 9)
        R.rgb(ctx, R.ACC); ctx.fill()
    else:
        w = 20 + 6 * min(1.0, s / 50)
        R.poly(ctx, [(-w + i * w / 2, 44 + (5 if i % 2 else -5)) for i in range(5)])
        R.rgb(ctx, R.INK); ctx.set_line_width(7); ctx.stroke()
    drops = 2 if mode == "free" else (0 if s < 20 else 1 if s < 30 else 2 if s < 45 else 3) if mode == "hold" else 0
    for i in range(drops):
        f = frac(t * 1.3 + i * 0.37)
        R.drop(ctx, (-1 if i % 2 == 0 else 1) * (R.R + 34 + i * 5), -34 + i * 26 + f * 34, 1 - f * 0.9)
    if mode == "hold" and s >= 45:                  # anger mark
        g = 1 + 0.15 * math.sin(t * 12)
        R.rgb(ctx, (255, 64, 40)); ctx.set_line_width(8)
        for q in range(4):
            a = PI / 4 + q * PI / 2
            ctx.move_to(-84 + 9 * g * math.cos(a), -92 + 9 * g * math.sin(a))
            ctx.line_to(-84 + 22 * g * math.cos(a), -92 + 22 * g * math.sin(a))
            ctx.stroke()
    if mode == "hold" and s >= 50:                  # steam
        for i in range(3):
            f = frac(t * 0.9 + i / 3)
            R.rgb(ctx, (205, 205, 215), 0.5 * (1 - f))
            ctx.new_path(); ctx.arc(-50 + i * 50 + 8 * math.sin(t * 3 + i), -112 - f * 60, 10 + 8 * f, 0, 2 * PI); ctx.fill()
    ctx.restore()


def confetti(ctx, te):
    for k in range(70):
        h1, h2, h3 = frac(math.sin(k * 12.9898) * 43758.5453), frac(math.sin(k * 78.233) * 12543.137), frac(math.sin(k * 39.425) * 2543.77)
        ctx.save()
        ctx.translate(h1 * 1080 + 40 * math.sin(te * 3 + k), -60 + (te * (500 + 500 * h2) + h3 * 900) % 2000)
        ctx.rotate(te * 4 + k)
        R.rgb(ctx, RANKS[1 + k % 6][2])
        ctx.rectangle(-9, -5, 18, 10)
        ctx.fill()
        ctx.restore()


def big(im, d, y_bottom, txt, size, fill, template=None, suffix=None):
    f = R.F(R.ANTON, size)
    bb = d.textbbox((0, 0), template or txt, font=f)
    w = bb[2] - bb[0]
    ws, fs = 0, None
    if suffix:
        fs = R.F(R.ANTON, size // 2)
        sb = d.textbbox((0, 0), suffix, font=fs)
        ws = sb[2] - sb[0] + 12
    x = (R.W - w - ws) / 2
    tb = d.textbbox((0, 0), txt, font=f)
    px, py, pad = x + w - (tb[2] - tb[0]) - tb[0], y_bottom - tb[3], 48
    layer = Image.new("RGBA", (tb[2] - tb[0] + 2 * pad, tb[3] - tb[1] + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((pad - tb[0], pad - tb[1]), txt, font=f, fill=tuple(fill) + (170,))
    g = layer.filter(ImageFilter.GaussianBlur(16))
    im.paste(g, (int(px + tb[0] - pad), int(py + tb[1] - pad)), g)
    d.text((px, py), txt, font=f, fill=fill)
    if suffix:
        d.text((x + w + 12 - sb[0], y_bottom - sb[3]), suffix, font=fs, fill=R.DIM)


def parts_line(d, y, parts, size):
    f = R.F(R.POP, size)
    x = (R.W - sum(d.textlength(p, font=f) for p, _ in parts)) / 2
    for p, c in parts:
        d.text((x, y), p, font=f, fill=c)
        x += d.textlength(p, font=f)


def draw(tl, t):
    hold0 = tl["hold0"]
    end0 = hold0 + HOLD
    mode = "ready" if t < hold0 else "hold" if t < end0 else "free"
    s = 0.0 if mode == "ready" else min(HOLD, t - hold0)
    idx = min(6, int(s // 10))
    name, col = RANKS[idx][1], RANKS[idx][2]
    lt = s - 10 * idx
    te = t - end0
    surf, ctx = frame(t)
    p = pulse(s) if mode == "hold" else 0.0
    if (mode == "hold" and idx > 0 and lt < 0.2) or (mode == "free" and te < 0.2):
        R.rgb(ctx, col, 0.3 * (1 - (lt if mode == "hold" else te) / 0.2))
        ctx.paint()
    K.glow(ctx, CX, CY, 640, R.ACC if mode == "ready" else col, 0.16 + 0.03 * idx + 0.10 * p)
    if mode == "hold":
        embers(ctx, s, t, col)
        if idx > 0 and lt < 0.5:
            shock(ctx, lt, col)
    ring(ctx, s, p)
    k = te if mode == "free" else max(0.0, min(1.0, (t - tl["in_at"]) / (hold0 - tl["in_at"])))
    K.glow(ctx, CX, CY, 300, face_colour(s) if mode == "hold" else R.SKIN, 0.35)
    head(ctx, s, t, mode, k, p)
    if mode == "free":
        confetti(ctx, te)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    K.pill(d, 118, SERIES)
    ring_labels(d, s)
    if mode == "ready":
        glow_text(im, 200, "HOLD YOUR BREATH", 140, R.WHITE)
        glow_text(im, 366, "FIND YOUR RANK", 110, R.ACC)
        if t < tl["in_at"]:
            big(im, d, 1390, "GET READY", 120, R.WHITE)
        elif t < tl["c3"]:
            big(im, d, 1390, "DEEP BREATH IN", 120, R.WHITE)
        else:
            big(im, d, 1420, str(3 - min(2, int((t - tl["c3"]) / tl["step"]))), 230, R.ACC)
        R.ctext(d, 1500, "Sitting down only. Never in water.", R.POP, 36, R.DIM)
    elif mode == "hold":
        if s < 1.3:
            glow_text(im, 220, "HOLD!", 190, R.WHITE)
        else:
            R.ctext(d, 196, "YOUR RANK", R.POP, 38, R.DIM)
            glow_text(im, 232 - (1 - R.ease(lt / 0.16)) * 30 * (idx > 0), name, 150, col)
            if idx < 6 and 2.0 <= lt < 8.5:
                R.ctext(d, 424, RANKS[idx][3], R.POP, 48, R.WHITE)
        big(im, d, 1400, "%.1f" % s, 190, R.WHITE, template="00.0" if s >= 10 else "0.0", suffix="s")
        nxt = RANKS[idx + 1]
        parts_line(d, 1425, [("NEXT ", R.DIM), (nxt[1], nxt[2]), (" in %ds" % math.ceil(nxt[0] - s), R.WHITE)], 44)
        R.ctext(d, 1500, "Gave up? That's your rank. Comment it.", R.POP, 36, R.DIM)
    else:
        if te < 1.3:
            glow_text(im, 220, "BREATHE!", 190, R.WHITE)
        else:
            glow_text(im, 210, "COMMENT YOUR RANK", 130, R.WHITE)
            R.ctext(d, 400, "Send this to a mate. Who lasts longer?", R.POP, 46, R.WHITE)
        big(im, d, 1390, "60.0", 190, col, suffix="s")
        if te > 0.5:
            d.rounded_rectangle([130, 1440, 950, 1524], 20, fill=R.ACC)
            R.box_text(d, 1440, 84, NEXT, R.ANTON, 60, R.BG, 760)
    return im


# ---------- audio ----------
def thump(f0):
    t = M.tv(0.22)
    return np.sin(2 * np.pi * np.cumsum(f0 + 60 * np.exp(-t * 30)) / SR) * np.exp(-t * 16) * np.minimum(1, t * 500)


def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    hold0, lens = tl["hold0"], tl["vo"]
    end0 = hold0 + HOLD
    for bt in BEATS:                                # heartbeat that speeds up
        k = bt / HOLD
        per = 60 / R.lerp(58, 132, k ** 1.2)
        M.put(music, thump(58), hold0 + bt, 0.55 + 0.45 * k)
        M.put(music, thump(48), hold0 + bt + per * 0.28, 0.4 + 0.3 * k)
    td = M.tv(HOLD)                                 # rising drone
    k = td / HOLD
    ph = 2 * np.pi * np.cumsum(55 * 2 ** k) / SR
    dr = sum(np.sin(ph * h) / h for h in (1, 2, 3, 4, 6))
    dr *= (1 + 0.3 * np.sin(2 * np.pi * np.cumsum(2 + 6 * k) / SR)) * (0.04 + 0.12 * k ** 1.5)
    M.put(music, dr, hold0, 1.0)
    M.put(music, M.riser(8.0), end0 - 8.0, 1.0)
    for s in range(1, 60):                          # a tick each second, beeps before each rank
        last3 = s % 10 in (7, 8, 9)
        M.put(sfx, K.blip(M.hz(19 if last3 else 12)) * (2.6 if last3 else 1.2), hold0 + s, 1.0)
    s = 30.0
    while s < HOLD:
        M.put(music, M.hat(), hold0 + s, 0.8)
        s += 0.5 if s < 50 else 0.25
    M.put(sfx, M.impact(), 0.0, 0.6)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    for j in range(3):
        M.put(sfx, K.blip(M.hz(7)) * 3.0, tl["c3"] + j * tl["step"], 1.0)
    M.put(sfx, M.impact(), hold0, 0.9)
    M.put(sfx, K.chirp(M.hz(0), M.hz(12)), hold0, 1.0)
    for i in range(1, 7):
        st = hold0 + 10 * i
        M.put(sfx, M.whoosh(0.16), st - 0.1, 0.5)
        M.put(sfx, K.chirp(M.hz(-12 + 2 * i), M.hz(2 * i)), st, 1.0)
        M.put(sfx, M.ding(M.hz(-3 + 2 * i)), st + 0.02, 0.6)
        M.put(sfx, M.impact(), st, 0.5 if i < 6 else 1.0)
    M.put(sfx, K.stab([M.hz(-21), M.hz(-14), M.hz(-9), M.hz(3)]), end0, 1.0)
    M.put(sfx, M.sparkle(M.hz(15)), end0 + 0.25, 0.7)
    roots, melody, beat, b = [-33, -36, -31, -29], [12, 15, 19, 15, 12, 10, 7, 10], 0.45, 0
    while end0 + b * beat < total:                  # groove for the ending
        at = end0 + b * beat
        root = roots[(b // 4) % 4]
        for e in range(2):
            M.put(music, M.pluck(M.hz(root + 36 + melody[(b * 2 + e) % 8])), at + e * beat / 2, 0.6)
            M.put(music, M.hat(), at + e * beat / 2, 0.8)
        if b % 2 == 0:
            M.put(music, M.k808(M.hz(root), beat * 1.6), at, 1.0)
        else:
            M.put(music, M.snare(), at, 1.0)
            M.put(music, M.clap(), at, 1.0)
        b += 1
    c3, step = tl["c3"], tl["step"]
    vo_at = ([tl["q_at"], tl["in_at"], c3, c3 + step, c3 + 2 * step, hold0 - 0.02]
             + [hold0 + 10 * (i + 1) + 0.05 for i in range(6)]
             + [hold0 + 10 * i + (2.0 if i == 0 else 2.6) for i in range(6)]
             + [end0 + 0.05 + lens[11] + 0.2])
    for i, st in enumerate(vo_at):
        M.put(vo, np.load(f"{OUT}/vo_{i}.npy"), st, 1.0)
    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.5 * np.clip(env * 3, 0, 1)
    mix = music * 0.7 * duck + sfx * 0.5 * (1 - 0.3 * np.clip(env * 3, 0, 1)) + vo * 0.95
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.2)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{OUT}/lung.wav"
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


def render():
    tl = timeline()
    frames = round((tl["hold0"] + HOLD + tl["end"]) * R.FPS)
    silent, tmp = f"{OUT}/silent.mp4", f"{OUT}/silent.tmp.mp4"
    p = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{R.W}x{R.H}",
         "-r", str(R.FPS), "-i", "-", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for f in range(frames):
        p.stdin.write(draw(tl, f / R.FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("ffmpeg failed")
    os.replace(tmp, silent)
    total = frames / R.FPS
    wav = build_audio(tl, total)
    final = f"{OUT}/lung-rank-check.mp4"
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
                           "-ar", "44100", "-shortest", "-movflags", "+faststart", final[:-4] + ".tmp.mp4"])
    os.replace(final[:-4] + ".tmp.mp4", final)
    print("done", final, "%.1fs" % total)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        h = tl["hold0"]
        times = [0.0, tl["in_at"] + 0.5, tl["c3"] + 0.2, h + 0.5, h + 5, h + 13, h + 20.05, h + 34, h + 43, h + 52, h + 59.5,
                 h + 60.6, h + 62.5, h + 64]
        tiles = [draw(tl, t) for t in times]
        tw, th = 216, 384
        s = Image.new("RGB", (tw * 7, th * 2), (60, 60, 60))
        for k, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k % 7) * tw + 2, (k // 7) * th + 2))
        s.save(f"{OUT}/sheet.png")
    elif mode == "render":
        render()
