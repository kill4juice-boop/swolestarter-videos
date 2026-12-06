"""REACTION RANK CHECK, PART 8: THE LIFT. The cable snaps and the lift free-falls 100 floors, faster and faster.
Pause at EXACTLY floor 0 to stop it: the only crown frame, and the last frame before it hits the bottom.
One frame late: CRASH (flash, dust, debris, a crowd 'oh no', a knocked-out lifter).
1080x1920, 30 fps.  usage: lift.py info | vo | stills | render
"""
import json, math, os, subprocess, sys, wave
import numpy as np
import cairo
from PIL import Image, ImageDraw
import reels2 as R
import make3 as M
import levels as L
import ranks as K
import skit as S
import ptimer as P1

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_lift"))
FINAL = os.path.join(OUT, "part8-lift.mp4")
SR = M.SR
FPS = R.FPS
PI = math.pi
START = 100                            # floors
SERIES, PART = "REACTION RANK CHECK", "PART 8"
NEXT = "FOLLOW FOR PART 9"
LADDER = P1.LADDER
NR = len(LADDER)
LINES = ["The cable snapped! Stop the lift at exactly floor zero!", "One frame late, and it crashes!",
         "Too slow? Watch again.", "Comment your floor, then send this to a mate. Bet they can't."]
SPEEDS = [1.42, 1.4, 1.3, 1.4]
CROWD_VOICES = ["am_adam", "am_michael", "am_eric", "am_liam", "bm_lewis", "bm_daniel", "af_bella", "bf_emma",
                "af_sarah", "am_puck"]
GOLD = K.GOLD
RED = (255, 38, 30)
CRASHRED = (200, 30, 26)
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))

# ---------- the fall: floors per second grows fast ----------
V0, VA, VB, VMAX = 2.5, 3.0, 1.3, 90.0
M_PER_FLOOR = 3.0


def fall_speed(t):
    return min(VMAX, V0 + VA * t + VB * t * t)


def _table(n=400):
    dt = 1 / FPS / 20
    cont, fl, tt = [], float(START), 0.0
    for f in range(n):
        cont.append(fl)
        for _ in range(20):
            fl -= fall_speed(tt) * dt
            tt += dt
    hit = min((f for f in range(n) if cont[f] > -3), key=lambda f: abs(cont[f]))
    delta = -cont[hit]
    adj = [c + delta * min(1.0, f / hit) for f, c in enumerate(cont)]
    adj[hit] = 0.0
    vals = [max(0, int(round(c))) for c in adj]
    assert vals[hit] == 0 and vals[:hit + 1].count(0) == 1
    assert all(b <= a for a, b in zip(vals[:hit + 1], vals[1:hit + 1]))
    assert fall_speed(hit / FPS) / FPS > 1.0, "the next frame must already be below floor 0"
    return adj, vals, hit


FL, FLOOR_NO, TARGET = _table()
CRASH = TARGET + 1
MISS = TARGET + 7
STOP = TARGET + 37


def tier(f):
    if f > TARGET:
        return -1
    d = TARGET - f
    best = 0
    for i, (_, _, lim) in enumerate(LADDER):
        if d <= lim:
            best = i
    return best


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


# ---------- voice + crowd ----------
def _trim(s):
    s = np.asarray(s, dtype=np.float64)
    idx = np.where(np.abs(s) > 0.02)[0]
    return s[max(0, idx[0] - 300): idx[-1] + 900]


def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly, fftconvolve
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    lens = []
    for i, line in enumerate(LINES):
        s, sr = k.create(line, voice=M.VOICE, speed=SPEEDS[i], lang="en-gb")
        s = resample_poly(_trim(s), SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(f"{OUT}/vo_{i}.npy", s)
        lens.append(len(s) / SR)
    rng = np.random.default_rng(7)
    crowd = np.zeros(int(2.2 * SR))
    for v in CROWD_VOICES:
        s, sr = k.create("Oh no!", voice=v, speed=float(rng.uniform(0.9, 1.1)), lang="en-gb" if v[0] == "b" else "en-us")
        s = _trim(s)
        s = resample_poly(s, int(round(SR * rng.uniform(0.93, 1.07))), sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * rng.uniform(0.55, 1.0)
        at = int(rng.uniform(0, 0.14) * SR)
        crowd[at: at + len(s)] += s[: len(crowd) - at]
    tir = np.arange(int(0.4 * SR)) / SR
    ir = rng.normal(size=len(tir)) * np.exp(-tir / 0.09) * 0.25
    ir[0] = 1.0
    crowd = fftconvolve(crowd, ir)[: len(crowd)]
    crowd = crowd / (np.max(np.abs(crowd)) + 1e-9) * 0.8
    np.save(f"{OUT}/crowd.npy", crowd)
    T, Tc, Ts = TARGET / FPS, CRASH / FPS, STOP / FPS
    v0 = 0.15
    v1 = v0 + lens[0] + 0.1
    v2 = Tc + 0.72
    v3 = max(Ts + 0.1, v2 + lens[2] + 0.1)
    end = math.ceil((v3 - Ts + lens[3] + 0.45) * 10) / 10
    json.dump(dict(vo=lens, at=[v0, v1, v2, v3], end=end), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % (Ts + end), [round(x, 2) for x in lens], "line1 %.2f-%.2f" % (v1, v1 + lens[1]),
          "crown %.2fs" % T)
    if v1 + lens[1] > T - 0.25:
        print("NOTE: line 1 ends close to the crown")


# ---------- drawing helpers ----------
def grad_radial(cx, cy, r0, r1, stops):
    g = cairo.RadialGradient(cx, cy, r0, cx, cy, r1)
    for o, c, a in stops:
        g.add_color_stop_rgba(o, c[0] / 255, c[1] / 255, c[2] / 255, a)
    return g


def grad_linear(x0, y0, x1, y1, stops):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    for o, c, a in stops:
        g.add_color_stop_rgba(o, c[0] / 255, c[1] / 255, c[2] / 255, a)
    return g


def poly(ctx, pts):
    ctx.new_path()
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()


def rrect(ctx, x, y, w, h, r):
    ctx.new_path()
    ctx.arc(x + w - r, y + r, r, -PI / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, PI / 2)
    ctx.arc(x + r, y + h - r, r, PI / 2, PI)
    ctx.arc(x + r, y + r, r, PI, 1.5 * PI)
    ctx.close_path()


def hexagon(cx, cy, r, rot=90):
    return [(cx + r * math.cos(math.radians(rot + 60 * i)), cy + r * math.sin(math.radians(rot + 60 * i))) for i in range(6)]


def rnd(seed):
    x = math.sin(seed * 12.9898 + 78.233) * 43758.5453
    return x - math.floor(x)


def warn(ctx, cx, cy, s):
    poly(ctx, [(cx, cy - s * 0.5), (cx + s * 0.56, cy + s * 0.44), (cx - s * 0.56, cy + s * 0.44)])
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    R.rgb(ctx, GOLD); ctx.set_line_width(8); ctx.stroke_preserve(); ctx.fill()
    R.rgb(ctx, R.BG)
    ctx.rectangle(cx - 3.5, cy - s * 0.2, 7, s * 0.34); ctx.fill()
    ctx.new_path(); ctx.arc(cx, cy + s * 0.29, 4.6, 0, 2 * PI); ctx.fill()


# ---------- 7-segment LED ----------
SEGS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
        "8": "abcdefg", "9": "abcdfg", "-": "g", " ": ""}
SLANT = 0.08


def seg_shapes(x0, y0, w, h, th, gap=3.0):
    hw = th / 2

    def hseg(y, xa, xb):
        return [(xa + hw + gap, y), (xa + th + gap, y - hw), (xb - th - gap, y - hw), (xb - hw - gap, y),
                (xb - th - gap, y + hw), (xa + th + gap, y + hw)], ((xa + th + gap, y), (xb - th - gap, y))

    def vseg(x, ya, yb):
        return [(x, ya + hw + gap), (x + hw, ya + th + gap), (x + hw, yb - th - gap), (x, yb - hw - gap),
                (x - hw, yb - th - gap), (x - hw, ya + th + gap)], ((x, ya + th + gap), (x, yb - th - gap))

    raw = {"a": hseg(hw, 0, w), "g": hseg(h / 2, 0, w), "d": hseg(h - hw, 0, w), "f": vseg(hw, 0, h / 2),
           "b": vseg(w - hw, 0, h / 2), "e": vseg(hw, h / 2, h), "c": vseg(w - hw, h / 2, h)}
    tf = lambda p: (x0 + p[0] + (h - p[1]) * SLANT, y0 + p[1])
    return {k: ([tf(p) for p in pts], (tf(c[0]), tf(c[1]))) for k, (pts, c) in raw.items()}


def led(ctx, txt, x0, cy, col, dw, dh, th, gap, glow=1.0, ghost=0.075):
    x = x0
    y0 = cy - dh / 2
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    lit_shapes = []
    for ch in txt:
        shapes = seg_shapes(x, y0, dw, dh, th)
        lit = SEGS.get(ch, "")
        for k, (pts, c) in shapes.items():
            if k in lit:
                lit_shapes.append((pts, c))
            elif ghost > 0:
                poly(ctx, pts)
                R.rgb(ctx, col, ghost)
                ctx.fill()
        x += dw + gap
    for lw, a in ((th * 2.1, 0.06), (th * 1.2, 0.12), (th * 0.6, 0.2)):
        for pts, _ in lit_shapes:
            poly(ctx, pts)
            R.rgb(ctx, col, a * glow)
            ctx.set_line_width(lw)
            ctx.stroke()
    for pts, _ in lit_shapes:
        poly(ctx, pts)
        R.rgb(ctx, col)
        ctx.fill()
    hot = tuple(min(255, int(c + (255 - c) * 0.55)) for c in col)
    for pts, c in lit_shapes:
        ctx.move_to(*c[0]); ctx.line_to(*c[1])
        R.rgb(ctx, hot, 0.8)
        ctx.set_line_width(th * 0.28)
        ctx.stroke()


# ---------- the scene ----------
SC_TOP, SC_BOT = 470, 1290             # the shaft is visible between these
CX0, CX1 = 250, 830                    # the cabin
BEAM0, BEAM1 = 476, 664                # its top beam with the floor display
BOX1 = 1168                            # cabin bottom
CFLOOR = 1150                          # where he stands
RAIL_L, RAIL_R = 214, 866
FPX = 300                              # one floor of shaft, px
CSCALE = 0.6
CARD = (150, 1304, 930, 1462)


def speed_k(f):
    """0 at the start, 1 at the crown frame."""
    v = fall_speed(min(f, TARGET) / FPS)
    return min(1.0, (v - V0) / (fall_speed(TARGET / FPS) - V0))


def shaft(ctx, f, t, crash_te):
    fl = FL[min(f, TARGET)] if crash_te is None else 0.0
    ctx.save()
    ctx.rectangle(0, SC_TOP, R.W, SC_BOT - SC_TOP); ctx.clip()
    ctx.set_source(grad_linear(0, 0, R.W, 0, [(0, (26, 26, 32), 1), (0.5, (40, 40, 48), 1), (1, (26, 26, 32), 1)]))
    ctx.paint()
    for i in range(14):                                   # concrete texture streaks
        x = 40 + 1000 * rnd(i + 700)
        R.rgb(ctx, (255, 255, 255), 0.018 + 0.02 * rnd(i + 720))
        ctx.rectangle(x, SC_TOP, 3 + 6 * rnd(i + 740), SC_BOT - SC_TOP); ctx.fill()
    step = fall_speed(min(f, TARGET) / FPS) / FPS * FPX if crash_te is None else 0.0
    first = int(math.floor(fl + (CFLOOR - SC_TOP) / FPX)) + 2
    last = int(math.floor(fl - (SC_BOT - CFLOOR) / FPX)) - 1
    fnt_scale = 1.0
    for n in range(first, last - 1, -1):                 # floor slabs and painted numbers, moving up as it falls
        if n < 0:
            continue
        y = CFLOOR - (n - fl) * FPX + 40
        trail = min(900.0, step)
        if trail > 6:
            ctx.rectangle(0, y, R.W, trail)
            ctx.set_source(grad_linear(0, y, 0, y + trail, [(0, (90, 90, 100), 0.55), (1, (90, 90, 100), 0.0)]))
            ctx.fill()
        ctx.rectangle(0, y - 26, R.W, 36)
        ctx.set_source(grad_linear(0, y - 26, 0, y + 10, [(0, (118, 118, 128), 1), (0.25, (78, 78, 88), 1), (1, (44, 44, 52), 1)]))
        ctx.fill()
        R.rgb(ctx, (200, 160, 40), 0.75)
        for k in range(12):
            x = 20 + k * 92
            poly(ctx, [(x, y - 26), (x + 30, y - 26), (x + 50, y + 10), (x + 20, y + 10)])
            ctx.fill()
        if step < 260:
            a = 0.5 * max(0.0, 1 - step / 260)
            for xx in (96, 984):
                txt = str(n)
                ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(86 * fnt_scale)
                ext = ctx.text_extents(txt)
                ctx.move_to(xx - ext.width / 2 - ext.x_bearing, y - 70)
                R.rgb(ctx, (230, 230, 236), a)
                ctx.show_text(txt)
    k = speed_k(f) if crash_te is None else 0.0
    for i in range(30):                                   # speed streaks
        if k < 0.15:
            break
        x = 20 + 1040 * rnd(i + 900)
        ln = 120 + 380 * k * rnd(i + 920)
        y = SC_BOT - ((t * (900 + 2600 * k) + 1400 * rnd(i + 940)) % (SC_BOT - SC_TOP + ln))
        R.rgb(ctx, (255, 255, 255), 0.12 * k * (0.5 + rnd(i + 960)))
        ctx.set_line_width(3)
        ctx.move_to(x, y); ctx.line_to(x, y + ln); ctx.stroke()
    for rx in (RAIL_L, RAIL_R):                           # guide rails
        ctx.rectangle(rx - 12, SC_TOP, 24, SC_BOT - SC_TOP)
        ctx.set_source(grad_linear(rx - 12, 0, rx + 12, 0, [(0, (70, 72, 80), 1), (0.45, (170, 172, 182), 1), (1, (60, 62, 70), 1)]))
        ctx.fill()
        off = (fl * FPX) % 120
        R.rgb(ctx, (40, 40, 46))
        for yy in range(int(SC_TOP - 120 + off), SC_BOT, 120):
            ctx.new_path(); ctx.arc(rx, yy, 5, 0, 2 * PI); ctx.fill()
    T = TARGET / FPS
    if crash_te is not None or t > T - 0.5:               # the bottom of the shaft rushes up
        u = 0.0 if crash_te is not None else max(0.0, (T - t) / 0.5)
        top = BOX1 + 2 + 140 * u ** 1.4
        if f == TARGET:
            top = BOX1 + 2
        ctx.rectangle(0, top + 70, R.W, SC_BOT - top)
        ctx.set_source(grad_linear(0, top + 70, 0, SC_BOT, [(0, (70, 70, 78), 1), (1, (30, 30, 36), 1)]))
        ctx.fill()
        ctx.rectangle(0, top + 70, R.W, 22)
        R.rgb(ctx, (30, 30, 30)); ctx.fill()
        R.rgb(ctx, (240, 200, 40))
        for kx in range(-1, 24):
            x = kx * 50
            poly(ctx, [(x, top + 70), (x + 25, top + 70), (x + 47, top + 92), (x + 22, top + 92)])
            ctx.fill()
        for bx in (CX0 + 80, CX1 - 80):                   # buffer springs
            ctx.set_line_width(9)
            R.rgb(ctx, (200, 40, 40))
            ctx.move_to(bx - 26, top + 70)
            for q in range(6):
                ctx.line_to(bx + (26 if q % 2 == 0 else -26), top + 70 - (q + 1) * 11.5)
            ctx.stroke()
    ctx.restore()


def cabin(ctx, f, t, boss, crash_te, k):
    jx = 0.0 if (boss or crash_te is not None) else R.shake(t * 1.3, 2 + 7 * k)
    squash = 1.0 if crash_te is None else 0.9 + 0.1 * (1 - math.exp(-crash_te * 2))
    ctx.save()
    ctx.translate(jx, 0)
    ctx.translate(540, BOX1)
    ctx.scale(1.0, squash)
    ctx.translate(-540, -BOX1)
    # back wall
    ctx.rectangle(CX0, BEAM1, CX1 - CX0, BOX1 - BEAM1)
    ctx.set_source(grad_linear(CX0, 0, CX1, 0, [(0, (96, 98, 108), 1), (0.5, (150, 152, 162), 1), (1, (90, 92, 102), 1)]))
    ctx.fill()
    for xx in (CX0 + 145, CX0 + 290, CX0 + 435):          # panel seams
        R.rgb(ctx, (60, 60, 68), 0.7); ctx.set_line_width(3)
        ctx.move_to(xx, BEAM1); ctx.line_to(xx, CFLOOR); ctx.stroke()
    lit = 1.0 if crash_te is None else 0.0
    flick = 1.0 if (int(t * 17) % 7) else 0.35
    if crash_te is None:                                   # ceiling light + red emergency glow
        ctx.rectangle(CX0 + 150, BEAM1 + 4, 280, 16)
        R.rgb(ctx, (255, 255, 240), 0.9 * flick * lit); ctx.fill()
        K.glow(ctx, 540, BEAM1 + 30, 300, (255, 250, 230), 0.25 * flick)
        pul = 0.5 + 0.5 * math.sin(t * 2 * PI * (1.5 + 4 * k))
        K.glow(ctx, 540, (BEAM1 + BOX1) / 2, 420, RED, (0.12 + 0.3 * k) * pul)
    else:
        R.rgb(ctx, (0, 0, 0), 0.45)
        ctx.rectangle(CX0, BEAM1, CX1 - CX0, BOX1 - BEAM1); ctx.fill()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)                 # handrail
    R.rgb(ctx, R.INK); ctx.set_line_width(16)
    ctx.move_to(CX0 + 40, 930); ctx.line_to(CX1 - 40, 930); ctx.stroke()
    R.rgb(ctx, (210, 212, 220)); ctx.set_line_width(9)
    ctx.move_to(CX0 + 40, 930); ctx.line_to(CX1 - 40, 930); ctx.stroke()
    ctx.rectangle(CX0, CFLOOR, CX1 - CX0, BOX1 - CFLOOR)   # floor plate
    R.rgb(ctx, (70, 70, 78)); ctx.fill()
    ctx.restore()
    return jx, squash


def cabin_frame(ctx, f, t, boss, crash_te, k, jx, squash):
    ctx.save()
    ctx.translate(jx, 0)
    ctx.translate(540, BOX1)
    ctx.scale(1.0, squash)
    ctx.translate(-540, -BOX1)
    for x0 in (CX0 - 22, CX1):                              # side pillars
        ctx.rectangle(x0, BEAM0, 22, BOX1 - BEAM0)
        ctx.set_source(grad_linear(x0, 0, x0 + 22, 0, [(0, (60, 62, 70), 1), (0.5, (130, 132, 142), 1), (1, (50, 52, 60), 1)]))
        ctx.fill()
    ctx.rectangle(CX0 - 22, BOX1 - 6, CX1 - CX0 + 44, 22)   # sill
    R.rgb(ctx, (54, 56, 64)); ctx.fill()
    rrect(ctx, CX0 - 30, BEAM0, CX1 - CX0 + 60, BEAM1 - BEAM0, 18)   # top beam
    ctx.set_source(grad_linear(0, BEAM0, 0, BEAM1, [(0, (130, 134, 146), 1), (0.5, (78, 82, 92), 1), (1, (44, 46, 54), 1)]))
    ctx.fill_preserve()
    R.rgb(ctx, R.INK); ctx.set_line_width(6); ctx.stroke()
    for sx, sy in ((CX0 - 10, BEAM0 + 18), (CX1 + 10, BEAM0 + 18), (CX0 - 10, BEAM1 - 18), (CX1 + 10, BEAM1 - 18)):
        ctx.new_path(); ctx.arc(sx, sy, 8, 0, 2 * PI)
        ctx.set_source(grad_radial(sx - 3, sy - 3, 1, 9, [(0, (220, 222, 228), 1), (1, (90, 92, 100), 1)]))
        ctx.fill()
    gx, gy, gw, gh = 310, BEAM0 + 20, 460, BEAM1 - BEAM0 - 40   # display glass
    rrect(ctx, gx, gy, gw, gh, 14)
    R.rgb(ctx, (12, 6, 8)); ctx.fill_preserve()
    col = GOLD if boss else RED
    ctx.set_source(grad_radial(540, gy + gh / 2, 10, 300, [(0, col, 0.12 + 0.1 * k), (1, (0, 0, 0), 0)]))
    ctx.fill()
    if crash_te is None:
        n = FLOOR_NO[min(f, TARGET)]
        txt = "%3d" % n
        blink = (t * (2 + 9 * k)) % 1.0 < 0.55
        if not boss and blink:                             # down arrow
            ax, ay = gx + 62, gy + gh / 2
            poly(ctx, [(ax - 34, ay - 22), (ax + 34, ay - 22), (ax, ay + 32)])
            R.rgb(ctx, RED, 0.25); ctx.set_line_width(14); ctx.stroke_preserve()
            R.rgb(ctx, RED); ctx.fill()
        led(ctx, txt, gx + 132, gy + gh / 2, col, 76, 118, 18, 18, glow=1.0 + 0.6 * k + (0.3 if boss else 0))
    else:
        led(ctx, "---", gx + 132, gy + gh / 2, (120, 30, 30), 76, 118, 18, 18, glow=0.4, ghost=0.04)
    poly(ctx, [(gx + 8, gy + 6), (gx + gw * 0.5, gy + 6), (gx + gw * 0.32, gy + gh - 6), (gx + 8, gy + gh - 6)])
    R.rgb(ctx, (255, 255, 255), 0.045); ctx.fill()
    ctx.restore()
    # brake shoes on the rails, throwing sparks (they're losing)
    for sx_, rx in ((-1, RAIL_L), (1, RAIL_R)):
        for by in (BEAM1 + 40, BOX1 - 50):
            bx0 = min(rx, CX0 - 22 if sx_ < 0 else CX1 + 22)
            ctx.rectangle(bx0 + jx, by - 20, abs((CX0 - 22 if sx_ < 0 else CX1 + 22) - rx) + 12, 40)
            R.rgb(ctx, (46, 46, 54)); ctx.fill()
            if crash_te is None and not boss and k > 0.05:
                for i in range(10):
                    life = 0.25 + 0.2 * rnd(i + by)
                    age = ((t / life) + rnd(i + 3 * by)) % 1.0
                    ang = -PI / 2 + sx_ * (0.25 + 0.9 * rnd(i + by + int(t / life) * 7))
                    sp = (300 + 500 * rnd(i + 2 * by)) * (0.4 + k)
                    x = rx + jx + math.cos(ang) * sp * age * life
                    y = by + math.sin(ang) * sp * age * life + 400 * (age * life) ** 2
                    R.rgb(ctx, (255, 220 - int(110 * age), 90 - int(60 * age)), (1 - age) * min(1.0, k * 2))
                    ctx.set_line_width(4)
                    ctx.move_to(x, y); ctx.line_to(x - math.cos(ang) * 16, y - math.sin(ang) * 16); ctx.stroke()
            if boss:                                       # brakes bite: a burst of sparks
                for i in range(14):
                    ang = -PI / 2 + sx_ * (0.2 + 1.2 * rnd(i + by))
                    r0, r1 = 20, 60 + 90 * rnd(i + by + 5)
                    R.rgb(ctx, (255, 230, 120))
                    ctx.set_line_width(5)
                    ctx.move_to(rx + math.cos(ang) * r0, by + math.sin(ang) * r0)
                    ctx.line_to(rx + math.cos(ang) * r1, by + math.sin(ang) * r1)
                    ctx.stroke()


def dazed_char(ctx, pz, eff, t, te):
    L.draw_char(ctx, pz, eff, t)
    (hx, hy), _ = pz["head"]
    for sx, sy, rx, ry in ((-52, 22, 20, 11), (46, -40, 16, 9), (8, 52, 14, 8)):
        ctx.save()
        ctx.translate(hx + sx, hy + sy)
        ctx.scale(1, ry / rx)
        ctx.new_path(); ctx.arc(0, 0, rx, 0, 2 * PI)
        R.rgb(ctx, (70, 66, 64), 0.55); ctx.fill()
        ctx.restore()
    for sx in (-1, 1):
        ex, ey = hx + sx * 31, hy - 8
        ctx.save()
        ctx.translate(ex, ey)
        ctx.scale(1, 26 / 21)
        ctx.new_path(); ctx.arc(0, 0, 21, 0, 2 * PI)
        R.rgb(ctx, (255, 255, 255)); ctx.fill_preserve()
        R.rgb(ctx, R.INK); ctx.set_line_width(4.5); ctx.stroke()
        ctx.restore()
        R.rgb(ctx, R.INK); ctx.set_line_width(7); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(ex - 11, ey - 13); ctx.line_to(ex + 11, ey + 13)
        ctx.move_to(ex - 11, ey + 13); ctx.line_to(ex + 11, ey - 13)
        ctx.stroke()
    for k in range(3):
        a = te * 5 + k * 2 * PI / 3
        x, y = hx + 120 * math.cos(a), hy - 120 + 28 * math.sin(a)
        K.ngon(ctx, x, y, K.star(26))
        R.rgb(ctx, R.INK); ctx.set_line_width(5); ctx.stroke_preserve()
        R.rgb(ctx, (255, 214, 60)); ctx.fill()


def lifter(ctx, f, t, boss, crash_te, k, jx, squash):
    if boss:
        lift_px = 0.0
    elif crash_te is not None:
        lift_px = 0.0
    else:
        lift_px = 150 * min(1.0, max(0.0, (t - 0.5) / 3.4)) ** 1.25 + (6 * math.sin(t * 5) if t > 0.8 else 0)
    floor_y = BOX1 - (BOX1 - CFLOOR) * squash
    R.place(ctx, floor_y - lift_px, CSCALE, (540 + jx - 540) / CSCALE)
    if boss:
        pz, eff = S.flex(t)
        pz["look"] = (0, -0.9)
        L.draw_char(ctx, pz, eff, t)
        K.crown_on_head(ctx, pz)
    elif crash_te is not None:
        pz = S.stand([(-110, -230), (-130, -150)], [(110, -230), (130, -150)], bob=math.sin(crash_te * 4) * 6, look=(0, 0))
        dazed_char(ctx, pz, 0.2, t, crash_te)
    else:
        w = math.sin(t * (6 + 10 * k)) * (20 + 50 * k)
        if k < 0.04:
            pz = S.stand([(-120, -300), (-150, -230)], [(120, -300), (150, -230)], look=(0, -0.95))
            eff = 0.3
        else:
            pz = S.stand([(-160, -420 + w), (-130, -540 + w)], [(160, -420 - w), (130, -540 - w)], bob=w * 0.15,
                         look=(0, -1.0))
            eff = 0.45 + 0.5 * k
        L.draw_char(ctx, pz, eff, t)
        if k > 0.1:                                          # sweat floats up: he's weightless
            (hx, hy), _ = pz["head"]
            for q in range(3):
                ph = (t * (1.2 + k) + q / 3) % 1.0
                x = hx + (-1 if q % 2 else 1) * (70 + 50 * ph)
                y = hy - 40 - 220 * ph
                ctx.new_path()
                ctx.move_to(x, y - 16)
                ctx.curve_to(x + 12, y, x + 9, y + 12, x, y + 12)
                ctx.curve_to(x - 9, y + 12, x - 12, y, x, y - 16)
                R.rgb(ctx, (130, 200, 255), 1 - ph); ctx.fill()
    ctx.restore()


def crash_fx(ctx, te):
    cx, cy = 540, BOX1
    for i in range(18):                                     # dust
        a0 = PI + PI * rnd(i + 300)
        d = (160 + 360 * rnd(i + 330)) * R.ease(min(1.0, te / 0.5))
        x = cx + math.cos(a0) * d * 1.3
        y = cy + math.sin(a0) * d * 0.5 + 40 - 60 * te
        r = (90 + 110 * rnd(i + 360)) * (0.5 + 0.8 * min(1.0, te / 0.8))
        al = max(0.0, 0.85 - 0.5 * te) * min(1.0, te / 0.08)
        ctx.new_path(); ctx.arc(x, y, r, 0, 2 * PI)
        ctx.set_source(grad_radial(x - r * 0.3, y - r * 0.3, 0, r * 1.1, [(0, (170, 160, 150), al), (1, (80, 74, 70), 0)]))
        ctx.fill()
    for i in range(24):                                     # debris + sparks
        a0 = PI + PI * rnd(i + 500)
        sp = 600 + 900 * rnd(i + 520)
        x = cx + math.cos(a0) * sp * te
        y = cy + math.sin(a0) * sp * te * 0.8 + 1100 * te * te
        if i % 3 == 0:
            R.rgb(ctx, (255, 210, 110), max(0.0, 1 - te / 0.5))
            ctx.set_line_width(5)
            ctx.move_to(x, y); ctx.line_to(x - math.cos(a0) * 36, y - math.sin(a0) * 36); ctx.stroke()
        else:
            s = 10 + 14 * rnd(i + 540)
            rot = te * (6 + 10 * rnd(i + 560))
            poly(ctx, [(x + s * math.cos(rot + q * 2.1), y + s * 0.8 * math.sin(rot + q * 2.1)) for q in range(3)])
            R.rgb(ctx, (60, 60, 68), max(0.0, 1 - te / 1.1))
            ctx.fill()
    if te < 0.35:                                           # shock ring on the floor
        rr = 60 + 1800 * te
        ctx.save()
        ctx.translate(cx, cy + 20)
        ctx.scale(1.0, 0.25)
        ctx.new_path(); ctx.arc(0, 0, rr, 0, 2 * PI)
        ctx.restore()
        R.rgb(ctx, (255, 240, 210), 0.7 * (1 - te / 0.35))
        ctx.set_line_width(14)
        ctx.stroke()


def spaced(d, y, txt, font, fill, track):
    ws = [d.textlength(c, font=font) for c in txt]
    x = (R.W - (sum(ws) + track * (len(txt) - 1))) / 2
    bb = d.textbbox((0, 0), txt, font=font)
    for c, w in zip(txt, ws):
        d.text((x, y - bb[1]), c, font=font, fill=fill)
        x += w + track


def pill2(d, y):
    f = R.F(R.POP, 38)
    a, b = SERIES + "  ", "·  " + PART
    wa, wb = d.textlength(a, font=f), d.textlength(b, font=f)
    w = wa + wb + 60
    d.rounded_rectangle([(R.W - w) / 2, y, (R.W + w) / 2, y + 62], 31, fill=R.TRACK)
    bb = d.textbbox((0, 0), SERIES, font=f)
    ty = y + 31 - (bb[1] + bb[3]) / 2
    d.text(((R.W - wa - wb) / 2, ty), a, font=f, fill=R.WHITE)
    d.text(((R.W - wa - wb) / 2 + wa, ty), b, font=f, fill=R.ACC)


def stamp(im, txt, cx, cy, size, fill, stroke, rot, scale=1.0, box=None):
    f = R.F(R.ANTON, int(size * scale))
    tmp = Image.new("RGBA", (1100, 500), (0, 0, 0, 0))
    dd = ImageDraw.Draw(tmp)
    bb = dd.textbbox((0, 0), txt, font=f, stroke_width=int(10 * scale))
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    ox, oy = (1100 - tw) / 2 - bb[0], (500 - th) / 2 - bb[1]
    if box:
        dd.rounded_rectangle([(1100 - tw) / 2 - 34, (500 - th) / 2 - 22, (1100 + tw) / 2 + 34, (500 + th) / 2 + 22],
                             22, fill=box, outline=R.INK, width=8)
        dd.text((ox, oy), txt, font=f, fill=fill)
    else:
        dd.text((ox, oy), txt, font=f, fill=fill, stroke_width=int(10 * scale), stroke_fill=stroke)
    tmp = tmp.rotate(rot, resample=Image.BICUBIC, expand=False)
    im.paste(tmp, (int(cx - 550), int(cy - 250)), tmp)


def clock_scene(f, t):
    boss = f == TARGET
    crash_te = (f - CRASH) / FPS if f >= CRASH else None
    i = tier(f)
    name, col = (LADDER[i][0], LADDER[i][1]) if i >= 0 else ("CRASHED", CRASHRED)
    k = speed_k(f) if crash_te is None else 0.0
    near = max(0.0, 1 - (TARGET - f) / 75) if f <= TARGET else 0.0
    surf, ctx = R.frame()
    ctx.set_source(grad_linear(0, 0, 0, R.H, [(0, (20, 12, 18), 1), (0.6, (12, 10, 14), 1), (1, (8, 8, 10), 1)]))
    ctx.paint()
    if boss:
        R.rgb(ctx, GOLD, 0.14); ctx.paint()
    shx = shy = 0.0
    if crash_te is not None:
        a = 32 * math.exp(-crash_te * 5.5)
        shx, shy = R.shake(t, a), R.shake(t + 1.3, a)
    elif not boss:
        a = 6 * k ** 2
        shx, shy = R.shake(t * 1.7, a), R.shake(t * 1.7 + 2.1, a)
    ctx.save()
    ctx.translate(shx, shy)
    shaft(ctx, f, t, crash_te)
    if boss:
        ctx.save()
        ctx.rectangle(0, SC_TOP, R.W, SC_BOT - SC_TOP); ctx.clip()
        for q in range(16):
            a0 = q * 2 * PI / 16 + 0.1
            poly(ctx, [(540, 900), (540 + 1400 * math.cos(a0), 900 + 1400 * math.sin(a0)),
                       (540 + 1400 * math.cos(a0 + 0.17), 900 + 1400 * math.sin(a0 + 0.17))])
            R.rgb(ctx, GOLD, 0.2); ctx.fill()
        ctx.restore()
    jx, squash = cabin(ctx, f, t, boss, crash_te, k)
    lifter(ctx, f, t, boss, crash_te, k, jx, squash)
    cabin_frame(ctx, f, t, boss, crash_te, k, jx, squash)
    if crash_te is not None:
        crash_fx(ctx, crash_te)
    ctx.restore()
    if crash_te is not None and crash_te < 0.25:
        R.rgb(ctx, (255, 248, 230), max(0.0, 1 - crash_te / 0.25)); ctx.paint()
    if near > 0.45 and crash_te is None and not boss:       # red pulse at the edges
        p = (near - 0.45) / 0.55 * (0.5 + 0.5 * math.sin(t * 2 * PI * (3 + 5 * near)))
        g = cairo.RadialGradient(540, 960, 520, 540, 960, 1250)
        g.add_color_stop_rgba(0, 1, 0.1, 0.05, 0)
        g.add_color_stop_rgba(1, 1, 0.1, 0.05, 0.35 * p)
        ctx.set_source(g); ctx.paint()
    cx0, cy0, cx1, cy1 = CARD                               # rank card
    K.glow(ctx, 540, (cy0 + cy1) / 2, 380, col, 0.10 + (0.18 if boss else 0))
    rrect(ctx, cx0, cy0, cx1 - cx0, cy1 - cy0, 30)
    R.rgb(ctx, (16, 16, 21), 0.92); ctx.fill_preserve()
    R.rgb(ctx, col, 0.6); ctx.set_line_width(3); ctx.stroke()
    fnt = R.fit(_D, name, R.ANTON, 70, 560)
    tw = _D.textlength(name, font=fnt)
    br, cy = 29, cy0 + 88
    x0 = (R.W - (2 * br + 22 + tw)) / 2
    if i >= 0:
        K.badge(ctx, x0 + br, cy, br, col, i == NR - 1)
    else:
        poly(ctx, hexagon(x0 + br, cy, br + 5)); R.rgb(ctx, (245, 245, 245)); ctx.fill()
        poly(ctx, hexagon(x0 + br, cy, br)); R.rgb(ctx, col); ctx.fill()
        R.rgb(ctx, (255, 255, 255)); ctx.set_line_width(8); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for s1, s2 in (((-1, -1), (1, 1)), ((-1, 1), (1, -1))):
            ctx.move_to(x0 + br + s1[0] * 13, cy + s1[1] * 13); ctx.line_to(x0 + br + s2[0] * 13, cy + s2[1] * 13)
        ctx.stroke()
    slow = t < 2.0 and crash_te is None
    line = "THE CABLE SNAPPED"
    if slow and int(t * 3) % 2 == 0:
        lw = _D.textlength(line, font=R.F(R.ANTON, 60))
        for sx in (-1, 1):
            warn(ctx, 540 + sx * (lw / 2 + 46), 430, 46)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill2(d, 88)
    if f < MISS:
        R.ctext(d, 146, "PAUSE AT", R.ANTON, 104, R.WHITE)
        d.rectangle([110, 272, 970, 394], fill=R.ACC)
        R.box_text(d, 272, 122, "EXACTLY FLOOR 0", R.ANTON, 108, R.BG, 820)
    else:
        R.ctext(d, 146, "TOO SLOW?", R.ANTON, 104, R.WHITE)
        d.rectangle([110, 272, 970, 394], fill=R.WHITE)
        R.box_text(d, 272, 122, "GO AGAIN", R.ANTON, 108, R.BG, 820)
    if slow:
        R.box_text(d, 400, 60, line, R.ANTON, 60, GOLD, 900)
    elif crash_te is None:
        v = fall_speed(min(f, TARGET) / FPS) * M_PER_FLOOR * 3.6
        scol = GOLD if boss else tuple(int(a + (b - a) * k) for a, b in zip(GOLD, (255, 60, 40)))
        sf = R.F(R.ANTON, 64 + int(10 * k * (0.5 + 0.5 * math.sin(t * 2 * PI * 4))))
        txt = "FALL SPEED %d KM/H" % round(v)
        bb = d.textbbox((0, 0), txt, font=sf)
        jx = 0 if boss else R.shake(t + 3.3, 1 + 4 * k)
        d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0] + jx, 430 - (bb[1] + bb[3]) / 2), txt, font=sf, fill=scol)
    spaced(d, cy0 + 16, "IF YOU PAUSE NOW", R.F(R.POP, 26), (178, 178, 192), 4)
    nb_ = d.textbbox((0, 0), name, font=fnt)
    d.text((x0 + 2 * br + 22 - nb_[0], cy - (nb_[1] + nb_[3]) / 2), name, font=fnt, fill=col)
    w, gap = 78, 9
    lx = (R.W - (NR * w + (NR - 1) * gap)) / 2
    for j in range(NR):
        fillc = (LADDER[j][1] if j <= i else (44, 44, 52)) if i >= 0 else (110, 26, 24)
        d.rounded_rectangle([lx + j * (w + gap), cy0 + 136, lx + j * (w + gap) + w, cy0 + 150], 7, fill=fillc)
    if boss:
        stamp(im, "SAFE!", 432, 572, 80, (255, 255, 255), None, -6, box=(40, 190, 90))
        R.ctext(d, 1484, "YOU FOUND THE CROWN", R.ANTON, 62, GOLD)
        R.ctext(d, 1560, "Screenshot it. Comment FLOOR 0.", R.POP, 40, R.WHITE)
    else:
        R.ctext(d, 1484, "HOLD THE SCREEN TO PAUSE", R.ANTON, 62, R.WHITE)
        R.ctext(d, 1560, "Only 1 frame has the crown. Find it.", R.POP, 40, GOLD)
    if crash_te is not None and crash_te > 0.03:
        sc = 1.0 + 0.5 * math.exp(-crash_te * 14)
        stamp(im, "CRASH!", 540 + shx, 880 + shy, 200, (255, 214, 50), R.INK, 7, scale=sc)
    return im


def end_scene(tl, te, t):
    v = tl["vo"][3]
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1200, 480, R.ACC, 0.14)
    R.place(ctx, 1440, 1.0, 0)
    b = R.rep(t, 0.8) * 6
    pz = S.stand([(-150, -300), (-222, -350)], [(150, -300), (222, -350)], bob=-b, look=(0, 0.1))
    L.draw_char(ctx, pz, 0.35, t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 200 + (1 - R.ease(te / 0.2)) * 90, "COMMENT", R.ANTON, 190, R.WHITE)
    if te > 0.18:
        k = R.ease((te - 0.18) / 0.18)
        bw = int(900 * k)
        d.rectangle([(R.W - bw) // 2, 452, (R.W + bw) // 2, 652], fill=R.ACC)
        if k > 0.6:
            R.box_text(d, 452, 200, "YOUR FLOOR", R.ANTON, 170, R.BG, 820)
    if te > 0.1 + v * 0.4:
        R.ctext(d, 694, "then send this to a mate", R.POP, 58, R.WHITE)
    if te > 0.1 + v * 0.75:
        R.ctext(d, 772, "Bet they can't stop it", R.POP, 54, GOLD)
    if te > 0.3:
        d.rounded_rectangle([130, 1470, 950, 1554], 20, fill=R.ACC)
        R.box_text(d, 1470, 84, NEXT, R.ANTON, 60, R.BG, 760)
    return im


def draw(tl, f):
    t = f / FPS
    if f <= STOP:
        return clock_scene(f, t)
    return end_scene(tl, (f - STOP) / FPS, t)


# ---------- audio ----------
def tone_env(freq, dur, decay, g=0.3, partials=((1, 1.0),)):
    t = M.tv(dur)
    s = sum(a * np.sin(2 * np.pi * freq * m * t) for m, a in partials)
    return s * np.exp(-t * decay) * np.minimum(1, t * 1500) * g


def lift_ding():
    out = tone_env(1318.5, 1.2, 3.2, 0.35, ((1, 1.0), (2.01, 0.25), (3.02, 0.1)))
    low = tone_env(1046.5, 1.0, 3.2, 0.3, ((1, 1.0), (2.01, 0.25)))
    off = int(0.18 * SR)
    out[off: off + len(low)] += low[: len(out) - off]
    return out


def snap():
    t = M.tv(0.8)
    rng = np.random.default_rng(21)
    twang = np.sin(2 * np.pi * np.cumsum(420 * np.exp(-t * 6) + 90) / SR) * np.exp(-t * 5)
    crack = rng.uniform(-1, 1, len(t)) * np.exp(-t * 40)
    return (twang * 0.6 + crack * 0.8) * np.minimum(1, t * 3000)


def wind(dur, T):
    t = M.tv(dur)
    rng = np.random.default_rng(31)
    nz = rng.uniform(-1, 1, len(t))
    out = np.zeros(len(t))
    lo = M.lp(nz, 0.02)
    mid = M.lp(nz, 0.12)
    k = np.clip(t / T, 0, 1) ** 1.5
    out = lo / (np.max(np.abs(lo)) + 1e-9) * (0.2 + 0.8 * k) + mid / (np.max(np.abs(mid)) + 1e-9) * 0.6 * k
    return out * 0.5


def screech(dur, T):
    t = M.tv(dur)
    rng = np.random.default_rng(41)
    nz = rng.uniform(-1, 1, len(t))
    hp = nz - M.lp(nz, 0.35)
    k = np.clip((t - 0.5) / (T - 0.5), 0, 1) ** 1.3
    wob = 0.6 + 0.4 * np.sin(2 * np.pi * 23 * t) * np.sin(2 * np.pi * 3.1 * t)
    tone = np.sin(2 * np.pi * np.cumsum(2900 + 600 * np.sin(2 * np.pi * 1.7 * t)) / SR)
    return (hp * 0.5 + tone * 0.18) * k * wob * 0.35


def alarm_bell(dur):
    t = M.tv(dur)
    s = sum(a * np.sin(2 * np.pi * 940 * m * t) for m, a in ((1, 1.0), (2.76, 0.5), (5.4, 0.25)))
    trem = (np.sin(2 * np.pi * 22 * t) > 0).astype(float)
    return s * trem * 0.12


def heartbeat():
    t = M.tv(0.42)
    one = np.sin(2 * np.pi * np.cumsum(52 + 30 * np.exp(-t * 30)) / SR) * np.exp(-t * 16)
    out = one.copy()
    d2 = int(0.17 * SR)
    out[d2:] += one[: len(out) - d2] * 0.7
    return out * 0.85


def metal_crash():
    t = M.tv(2.4)
    rng = np.random.default_rng(5)
    sub = np.sin(2 * np.pi * np.cumsum(95 * np.exp(-t * 3) + 32) / SR) * np.exp(-t * 1.6)
    nz = rng.uniform(-1, 1, len(t))
    body = M.lp(nz, 0.06)
    body = body / (np.max(np.abs(body)) + 1e-9) * np.exp(-t * 3)
    clang = sum(np.sin(2 * np.pi * f0 * t + rng.uniform(0, 6)) * np.exp(-t * d0) for f0, d0 in
                ((310, 4), (523, 5), (847, 6), (1210, 7), (1690, 9), (2333, 11)))
    glass = (nz - M.lp(nz, 0.4)) * np.exp(-t * 7)
    s = sub * 1.0 + body * 1.1 + clang * 0.22 + glass * 0.5
    return s / (np.max(np.abs(s)) + 1e-9) * np.minimum(1, t * 3000)


def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    T, Tc, Tm, Ts = TARGET / FPS, CRASH / FPS, MISS / FPS, STOP / FPS
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    # the beat follows the floors: kick every 10 floors, snare on the 5s, hats in between
    marks = []
    for f in range(1, TARGET + 1):
        a, b_ = FL[f - 1], FL[f]
        for q in range(int(math.floor(b_ / 2.5)) + 1, int(math.floor(a / 2.5)) + 1):
            frac = (a - q * 2.5) / max(1e-6, a - b_)
            marks.append((q, (f - 1 + frac) / FPS))
    for q, at in marks:
        if at < 0.6 or at >= T:
            continue
        k = at / T
        if q % 4 == 0:
            M.put(music, M.k808(M.hz(-33), 0.3), at, 0.5 + 0.5 * k)
            M.put(music, M.pluck(M.hz(3 + melody[(q // 4) % 8])), at, 0.35)
        elif q % 2 == 0:
            M.put(music, M.snare(), at, 0.75)
            M.put(music, M.clap(), at, 0.65)
        else:
            M.put(music, M.hat(), at, 0.8)
    M.put(sfx, lift_ding(), 0.0, 0.8)
    M.put(sfx, snap(), 0.12, 1.0)
    M.put(sfx, M.impact(), 0.14, 0.7)
    M.put(sfx, wind(Tc, T), 0.15, 0.9)
    M.put(sfx, screech(Tc, T), 0.0, 1.0)
    for bt in np.arange(0.6, T - 0.2, 1.25):
        M.put(sfx, alarm_bell(0.55), float(bt), 0.8)
    tt = 2.8
    while tt < T - 0.05:
        M.put(sfx, heartbeat(), tt, 0.8)
        tt += max(0.27, 0.6 - 0.13 * (tt - 2.8))
    M.put(music, M.riser(min(2.2, T - 0.4)), T - min(2.2, T - 0.4), 1.0)
    M.put(sfx, lift_ding(), T, 0.6)                          # the arrival ding (cut off if you're late)
    M.put(sfx, metal_crash(), Tc, 1.6)
    M.put(sfx, np.load(f"{OUT}/crowd.npy"), Tc + 0.16, 0.9)
    M.put(sfx, M.impact(), Ts, 0.6)
    roots, beat, bb = [-33, -36, -31, -29], 0.45, 0
    while Ts + bb * beat < total:
        at = Ts + bb * beat
        root = roots[(bb // 4) % 4]
        for e in range(2):
            M.put(music, M.pluck(M.hz(root + 36 + melody[(bb * 2 + e) % 8])), at + e * beat / 2, 0.55)
            M.put(music, M.hat(), at + e * beat / 2, 0.7)
        if bb % 2 == 0:
            M.put(music, M.k808(M.hz(root), beat * 1.6), at, 1.0)
        else:
            M.put(music, M.snare(), at, 1.0)
            M.put(music, M.clap(), at, 1.0)
        bb += 1
    for i, st in enumerate(tl["at"]):
        M.put(vo, np.load(f"{OUT}/vo_{i}.npy"), st, 1.0)
    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.55 * np.clip(env * 3, 0, 1)
    mix = music * 0.55 * duck + sfx * 0.62 * (1 - 0.3 * np.clip(env * 3, 0, 1)) + vo
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.25)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{OUT}/part8.wav"
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


def render():
    tl = timeline()
    frames = STOP + 1 + round(tl["end"] * FPS)
    silent, tmp = f"{OUT}/silent.mp4", f"{OUT}/silent.tmp.mp4"
    p = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{R.W}x{R.H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for f in range(frames):
        p.stdin.write(draw(tl, f).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("ffmpeg failed")
    os.replace(tmp, silent)
    total = frames / FPS
    wav = build_audio(tl, total)
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
                           "-ar", "44100", "-shortest", "-movflags", "+faststart", FINAL[:-4] + ".tmp.mp4"])
    os.replace(FINAL[:-4] + ".tmp.mp4", FINAL)
    print("done", FINAL, "%.1fs" % total, "crown frame", TARGET)


def info():
    print("crown frame %d (%.2fs), floor %d, %.1f floors/frame; floors before: %s" % (
        TARGET, TARGET / FPS, FLOOR_NO[TARGET], fall_speed(TARGET / FPS) / FPS, FLOOR_NO[TARGET - 8: TARGET + 1]))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "info":
        info()
    elif mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        fr = [0, 15, 45, 75, 100, TARGET - 12, TARGET - 3, TARGET, CRASH, CRASH + 3, CRASH + 9, MISS + 10,
              STOP + 10, STOP + round(tl["end"] * FPS)]
        tiles = [draw(tl, f) for f in fr]
        tw, th = 216, 384
        s = Image.new("RGB", (tw * 7, th * 2), (60, 60, 60))
        for k_, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k_ % 7) * tw + 2, (k_ // 7) * th + 2))
        s.save(f"{OUT}/sheet.png")
        for nm, fi in (("first", 0), ("mid", 75), ("fast", TARGET - 6), ("crown", TARGET), ("crash", CRASH + 4)):
            draw(tl, fi).save(f"{OUT}/{nm}.png")
    elif mode == "render":
        render()
