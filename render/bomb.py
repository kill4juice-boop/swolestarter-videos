"""REACTION RANK CHECK, PART 7: DEFUSE IT. A glossy cartoon bomb counts down from 10.00 and speeds up.
Pause at EXACTLY 0.07 to defuse it: that is the only crown frame, and it is the last frame before it blows.
One frame late: KABOOM (fireball, shockwave, debris, smoke, crowd 'oh no', a sooty lifter).
1080x1920, 30 fps.  usage: bomb.py info | vo | stills | render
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
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_bomb"))
FINAL = os.path.join(OUT, "part7-bomb.mp4")
SR = M.SR
FPS = R.FPS
PI = math.pi
START, GOAL = 1000, 7                 # 10.00 down to the crown at 0.07
SERIES, PART = "REACTION RANK CHECK", "PART 7"
NEXT = "FOLLOW FOR PART 8"
LADDER = P1.LADDER
NR = len(LADDER)
LINES = ["Defuse it at exactly zero point zero seven!", "One frame late, and it blows!",
         "Too slow? Watch again.", "Comment your time, then send this to a mate. Bet they can't."]
SPEEDS = [1.3, 1.35, 1.3, 1.4]
CROWD_VOICES = ["am_adam", "am_michael", "am_eric", "am_liam", "bm_lewis", "bm_daniel", "af_bella", "bf_emma",
                "af_sarah", "am_puck"]
GOLD = K.GOLD
RED = (255, 38, 30)
BOOMRED = (200, 30, 26)
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))

# ---------- the countdown: 1x for 2.6 s, then it accelerates ----------
T0, A_, B_, VMAX = 2.6, 0.75, 0.35, 6.0


def speed(t):
    if t < T0:
        return 1.0
    x = t - T0
    return min(VMAX, 1 + A_ * x + B_ * x * x)


def _table(n=400):
    dt = 1 / FPS / 20
    cont, r, tt = [], START / 100, 0.0
    for f in range(n):
        cont.append(r)
        for _ in range(20):
            r -= speed(tt) * dt
            tt += dt
    hit = min((f for f in range(n) if cont[f] > -0.2), key=lambda f: abs(cont[f] - GOAL / 100))
    r0 = int(T0 * FPS)
    delta = GOAL / 100 - cont[hit]
    adj = [c + delta * min(1.0, max(0.0, (f - r0) / (hit - r0))) for f, c in enumerate(cont)]
    adj[hit] = GOAL / 100
    vals = [max(0, int(round(c * 100))) for c in adj]
    assert vals[hit] == GOAL and vals[:hit + 1].count(GOAL) == 1
    assert all(b < a for a, b in zip(vals[:hit + 1], vals[1:hit + 1]))
    assert speed(hit / FPS) / FPS * 100 > GOAL, "the next frame must already be past zero"
    return adj, vals, hit


CLK, CLOCK, TARGET = _table()
BOOM = TARGET + 1                     # one frame late: it blows
MISS = TARGET + 7                     # "too slow?"
STOP = TARGET + 37                    # end card after this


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
    # a crowd going "oh no!": ten voices, slightly different pitch and timing, in a small room
    rng = np.random.default_rng(7)
    crowd = np.zeros(int(2.2 * SR))
    for v in CROWD_VOICES:
        s, sr = k.create("Oh no!", voice=v, speed=float(rng.uniform(0.9, 1.1)), lang="en-gb" if v[0] == "b" else "en-us")
        s = _trim(s)
        up = int(round(SR * rng.uniform(0.93, 1.07)))
        s = resample_poly(s, up, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * rng.uniform(0.55, 1.0)
        at = int(rng.uniform(0, 0.14) * SR)
        crowd[at: at + len(s)] += s[: len(crowd) - at]
    tir = np.arange(int(0.4 * SR)) / SR
    ir = rng.normal(size=len(tir)) * np.exp(-tir / 0.09) * 0.25
    ir[0] = 1.0
    crowd = fftconvolve(crowd, ir)[: len(crowd)]
    crowd = crowd / (np.max(np.abs(crowd)) + 1e-9) * 0.8
    np.save(f"{OUT}/crowd.npy", crowd)
    T, Tb, Ts = TARGET / FPS, BOOM / FPS, STOP / FPS
    v0 = 0.05
    v1 = v0 + lens[0] + 0.12
    v2 = Tb + 0.72
    v3 = max(Ts + 0.1, v2 + lens[2] + 0.1)
    end = math.ceil((v3 - Ts + lens[3] + 0.45) * 10) / 10
    json.dump(dict(vo=lens, at=[v0, v1, v2, v3], end=end), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % (Ts + end), [round(x, 2) for x in lens], "line1 %.2f-%.2f" % (v1, v1 + lens[1]),
          "crown %.2fs, boom %.2fs" % (T, Tb))
    if v1 + lens[1] > T - 0.3:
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
    """Deterministic pseudo-random in [0, 1)."""
    x = math.sin(seed * 12.9898 + 78.233) * 43758.5453
    return x - math.floor(x)


def warn(ctx, cx, cy, s):
    poly(ctx, [(cx, cy - s * 0.5), (cx + s * 0.56, cy + s * 0.44), (cx - s * 0.56, cy + s * 0.44)])
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    R.rgb(ctx, GOLD); ctx.set_line_width(8); ctx.stroke_preserve(); ctx.fill()
    R.rgb(ctx, R.BG)
    ctx.rectangle(cx - 3.5, cy - s * 0.2, 7, s * 0.34); ctx.fill()
    ctx.new_path(); ctx.arc(cx, cy + s * 0.29, 4.6, 0, 2 * PI); ctx.fill()


# ---------- 7-segment LED digits ----------
SEGS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
        "8": "abcdefg", "9": "abcdfg"}
DIG_W, DIG_H, DIG_T, DIG_GAP, DP_W, SLANT = 90, 152, 21, 22, 34, 0.09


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


def led_text(ctx, txt, cx, cy, col, glow=1.0):
    widths = [DP_W if ch == "." else DIG_W for ch in txt]
    total = sum(widths) + DIG_GAP * (len(txt) - 1)
    x = cx - total / 2 - DIG_H * SLANT / 2
    y0 = cy - DIG_H / 2
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    lit_shapes = []
    for ch, w in zip(txt, widths):
        if ch == ".":
            p = (x + w / 2 - DIG_T / 2, y0 + DIG_H - DIG_T)
            sq = [(p[0], p[1]), (p[0] + DIG_T, p[1]), (p[0] + DIG_T, p[1] + DIG_T), (p[0], p[1] + DIG_T)]
            lit_shapes.append((sq, None))
        else:
            shapes = seg_shapes(x, y0, DIG_W, DIG_H, DIG_T)
            lit = SEGS.get(ch, "")
            for k, (pts, c) in shapes.items():
                if k in lit:
                    lit_shapes.append((pts, c))
                else:
                    poly(ctx, pts)
                    R.rgb(ctx, col, 0.075)
                    ctx.fill()
        x += w + DIG_GAP
    for lw, a in ((DIG_T * 2.1, 0.06), (DIG_T * 1.2, 0.12), (DIG_T * 0.6, 0.2)):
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
        if c is None:
            continue
        ctx.move_to(*c[0]); ctx.line_to(*c[1])
        R.rgb(ctx, hot, 0.8)
        ctx.set_line_width(DIG_T * 0.28)
        ctx.stroke()


# ---------- the scene ----------
BCX, BCY, BR = 540, 720, 236          # the bomb
PX, PY, PW, PH = 240, 640, 600, 216   # its LED panel
CARD = (150, 976, 930, 1150)          # the rank card
CAP_A = math.radians(-52)
FLOOR, CSCALE = 1462, 0.55
FUSE = [(BCX + (BR + 44) * math.cos(CAP_A), BCY + (BR + 44) * math.sin(CAP_A)), (800, 470), (900, 500), (940, 610)]


def bez(p, u):
    a, b, c, d = p
    m = 1 - u
    return (m ** 3 * a[0] + 3 * m * m * u * b[0] + 3 * m * u * u * c[0] + u ** 3 * d[0],
            m ** 3 * a[1] + 3 * m * m * u * b[1] + 3 * m * u * u * c[1] + u ** 3 * d[1])


FUSE_PTS = [bez(FUSE, i / 80) for i in range(81)]


def background(ctx, t, near, alarm, boss, boom_te):
    ctx.set_source(grad_linear(0, 0, 0, R.H, [(0, (20, 12, 18), 1), (0.55, (12, 10, 14), 1), (1, (8, 8, 10), 1)]))
    ctx.paint()
    if boss:
        R.rgb(ctx, GOLD, 0.16)
        ctx.paint()
    # rotating alarm light from the top
    if boom_te is None:
        th = t * (1.6 + 5 * near)
        for k in (0, 1):
            a = th + k * PI
            sx, sy = 540, -160
            ctx.save()
            ctx.translate(sx, sy)
            ctx.rotate(a)
            ctx.move_to(0, 0)
            ctx.line_to(2600, -340)
            ctx.line_to(2600, 340)
            ctx.close_path()
            ctx.set_source(grad_radial(0, 0, 0, 2400, [(0, RED, 0.16 + 0.14 * alarm), (1, RED, 0.0)]))
            ctx.fill()
            ctx.restore()
    col = GOLD if boss else (255, 70, 40)
    K.glow(ctx, BCX, BCY, 640, col, 0.10 + 0.22 * near * (0.6 + 0.4 * math.sin(t * 2 * PI * (2 + 6 * near))))
    for i in range(28):                                   # drifting embers
        life = 3.5 + 2 * rnd(i)
        ph = (t / life + rnd(i + 40)) % 1.0
        x = 60 + 960 * rnd(i + 80) + 30 * math.sin(t * 1.3 + i)
        y = 1500 - 1350 * ph
        a = (0.25 + 0.5 * rnd(i + 120)) * math.sin(PI * ph) * (0.6 + 0.4 * math.sin(t * 7 + i))
        ctx.new_path(); ctx.arc(x, y, 2 + 3 * rnd(i + 160), 0, 2 * PI)
        R.rgb(ctx, (255, 130, 40), max(0.0, a))
        ctx.fill()
    if near > 0.45 and boom_te is None and not boss:      # red pulse at the edges
        p = (near - 0.45) / 0.55 * (0.5 + 0.5 * math.sin(t * 2 * PI * (3 + 5 * near)))
        g = cairo.RadialGradient(540, 960, 500, 540, 960, 1250)
        g.add_color_stop_rgba(0, 1, 0.1, 0.05, 0)
        g.add_color_stop_rgba(1, 1, 0.1, 0.05, 0.35 * p)
        ctx.set_source(g)
        ctx.paint()


def bomb(ctx, t, f, u, near, boss):
    swell = 1 + 0.05 * near ** 2 + (0.03 * math.sin(t * 2 * PI * 9) * near ** 3 if not boss else 0)
    ctx.save()
    ctx.translate(BCX, BCY)
    ctx.scale(swell, swell)
    ctx.translate(-BCX, -BCY)
    # gold rays behind it on the crown frame
    if boss:
        for k in range(16):
            a0 = k * 2 * PI / 16 + 0.1
            poly(ctx, [(BCX, BCY), (BCX + 1400 * math.cos(a0), BCY + 1400 * math.sin(a0)),
                       (BCX + 1400 * math.cos(a0 + 0.17), BCY + 1400 * math.sin(a0 + 0.17))])
            R.rgb(ctx, GOLD, 0.22)
            ctx.fill()
    # cap
    ctx.save()
    ctx.translate(BCX, BCY)
    ctx.rotate(CAP_A)
    rrect(ctx, BR - 16, -42, 62, 84, 10)
    ctx.set_source(grad_linear(0, -42, 0, 42, [(0, (150, 154, 166), 1), (0.45, (90, 94, 106), 1), (1, (40, 42, 50), 1)]))
    ctx.fill_preserve()
    R.rgb(ctx, R.INK); ctx.set_line_width(5); ctx.stroke()
    ctx.restore()
    # body
    ctx.new_path(); ctx.arc(BCX, BCY, BR, 0, 2 * PI)
    ctx.set_source(grad_radial(BCX - 95, BCY - 120, 10, BR * 1.15,
                               [(0, (98, 104, 126), 1), (0.32, (40, 42, 56), 1), (0.75, (14, 14, 20), 1), (1, (4, 4, 8), 1)]))
    ctx.fill_preserve()
    R.rgb(ctx, R.INK); ctx.set_line_width(7); ctx.stroke()
    ctx.new_path(); ctx.arc(BCX, BCY, BR - 9, math.radians(-40), math.radians(70))     # red rim light from the alarm
    R.rgb(ctx, GOLD if boss else RED, 0.45 + 0.3 * near)
    ctx.set_line_width(9); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    ctx.save()                                             # soft highlight
    ctx.translate(BCX - 100, BCY - 128)
    ctx.rotate(-0.5)
    ctx.scale(1.0, 0.62)
    ctx.new_path(); ctx.arc(0, 0, 78, 0, 2 * PI)
    ctx.set_source(grad_radial(0, 0, 0, 78, [(0, (255, 255, 255), 0.55), (1, (255, 255, 255), 0.0)]))
    ctx.fill()
    ctx.restore()
    ctx.new_path(); ctx.arc(BCX - 128, BCY - 150, 11, 0, 2 * PI)
    R.rgb(ctx, (255, 255, 255), 0.85); ctx.fill()
    # wires from the panel into the bomb
    for (x0, x1, c) in ((300, 330, (230, 40, 40)), (780, 752, (50, 110, 240))):
        ctx.new_path()
        ctx.move_to(x0, PY + PH - 8)
        ctx.curve_to(x0 - 30, PY + PH + 70, x1 + 40, PY + PH + 90, x1, PY + PH + 104)
        R.rgb(ctx, R.INK); ctx.set_line_width(20); ctx.stroke_preserve()
        R.rgb(ctx, c); ctx.set_line_width(13); ctx.stroke_preserve()
        R.rgb(ctx, (255, 255, 255), 0.35); ctx.set_line_width(4); ctx.stroke()
    # panel: metal bezel, screws, glass
    rrect(ctx, PX, PY, PW, PH, 26)
    ctx.set_source(grad_linear(0, PY, 0, PY + PH, [(0, (142, 146, 158), 1), (0.5, (86, 90, 100), 1), (1, (46, 48, 56), 1)]))
    ctx.fill_preserve()
    R.rgb(ctx, R.INK); ctx.set_line_width(6); ctx.stroke()
    for sx, sy in ((PX + 20, PY + 20), (PX + PW - 20, PY + 20), (PX + 20, PY + PH - 20), (PX + PW - 20, PY + PH - 20)):
        ctx.new_path(); ctx.arc(sx, sy, 8, 0, 2 * PI)
        ctx.set_source(grad_radial(sx - 3, sy - 3, 1, 9, [(0, (220, 222, 228), 1), (1, (90, 92, 100), 1)]))
        ctx.fill_preserve()
        R.rgb(ctx, R.INK); ctx.set_line_width(2.5); ctx.stroke()
        ctx.move_to(sx - 5, sy + 2); ctx.line_to(sx + 5, sy - 2); ctx.stroke()
    gx, gy, gw, gh = PX + 36, PY + 18, PW - 72, PH - 36
    rrect(ctx, gx, gy, gw, gh, 14)
    R.rgb(ctx, (12, 6, 8)); ctx.fill_preserve()
    ctx.set_source(grad_radial(BCX, PY + PH / 2, 10, 320, [(0, (GOLD if boss else RED), 0.10 + 0.12 * near), (1, (0, 0, 0), 0)]))
    ctx.fill()
    txt = "%02d.%02d" % divmod(CLOCK[f], 100)
    led_text(ctx, txt, BCX + 6, PY + PH / 2, GOLD if boss else RED, glow=1.0 + 0.6 * near + (0.4 if boss else 0))
    poly(ctx, [(gx + 8, gy + 6), (gx + gw * 0.55, gy + 6), (gx + gw * 0.35, gy + gh - 6), (gx + 8, gy + gh - 6)])
    R.rgb(ctx, (255, 255, 255), 0.045); ctx.fill()                                        # glass reflection
    blink = (t * (1.5 + 8 * near)) % 1.0 < 0.5
    ctx.new_path(); ctx.arc(PX + PW - 48, PY + 9, 6, 0, 2 * PI)
    R.rgb(ctx, (60, 255, 120) if boss else (RED if blink else (70, 20, 20))); ctx.fill()
    ctx.restore()
    # fuse, shortened as the clock runs down
    n = max(2, int(round(u * (len(FUSE_PTS) - 1))) + 1)
    pts = FUSE_PTS[:n]
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for lw, col in ((22, R.INK), (14, (214, 178, 118))):
        ctx.new_path(); ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        R.rgb(ctx, col); ctx.set_line_width(lw); ctx.stroke()
    R.rgb(ctx, (120, 88, 50))
    ctx.set_line_width(3)
    for i in range(2, n - 2, 3):
        (x0, y0), (x1, y1) = pts[i - 1], pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln, dx / ln
        ctx.move_to(pts[i][0] - nx * 6 - dx / ln * 3, pts[i][1] - ny * 6 - dy / ln * 3)
        ctx.line_to(pts[i][0] + nx * 6 + dx / ln * 3, pts[i][1] + ny * 6 + dy / ln * 3)
    ctx.stroke()
    tip = pts[-1]
    if not boss:
        fl = 1 + 0.25 * math.sin(t * 47) + 0.15 * math.sin(t * 83)
        ctx.new_path(); ctx.arc(tip[0], tip[1], 70 * fl, 0, 2 * PI)
        ctx.set_source(grad_radial(tip[0], tip[1], 0, 70 * fl, [(0, (255, 250, 210), 0.95), (0.25, (255, 190, 60), 0.6), (1, (255, 90, 20), 0)]))
        ctx.fill()
        for i in range(18):                               # sparks
            life = 0.35 + 0.25 * rnd(i)
            age = ((t / life) + rnd(i + 7)) % 1.0
            ang = 2 * PI * rnd(i + 31 + int(t / life) * 3)
            sp = 130 + 160 * rnd(i + 57)
            px_ = tip[0] + math.cos(ang) * sp * age * life
            py_ = tip[1] + math.sin(ang) * sp * age * life + 260 * (age * life) ** 2
            tx_, ty_ = px_ - math.cos(ang) * 14, py_ - math.sin(ang) * 14
            R.rgb(ctx, (255, 230 - int(120 * age), 80 - int(60 * age)), 1 - age)
            ctx.set_line_width(4)
            ctx.move_to(tx_, ty_); ctx.line_to(px_, py_); ctx.stroke()
        ctx.new_path(); ctx.arc(tip[0], tip[1], 9, 0, 2 * PI)
        R.rgb(ctx, (255, 255, 255)); ctx.fill()
    else:
        for k in range(3):                                # snuffed: a wisp of smoke
            ctx.new_path(); ctx.arc(tip[0] + 8 * k, tip[1] - 26 * k - 10, 12 + 6 * k, 0, 2 * PI)
            R.rgb(ctx, (200, 200, 205), 0.35 - 0.08 * k); ctx.fill()


def explosion(ctx, te):
    cx, cy = BCX, BCY
    for i in range(16):                                   # smoke, rising and spreading
        a0 = 2 * PI * rnd(i + 300)
        d = (120 + 240 * rnd(i + 330)) * R.ease(min(1.0, te / 0.6))
        x = cx + math.cos(a0) * d
        y = cy + math.sin(a0) * d * 0.7 - 120 * te
        r = (110 + 90 * rnd(i + 360)) * (0.6 + 0.9 * min(1.0, te / 0.9))
        al = max(0.0, 0.75 - 0.45 * te) * min(1.0, te / 0.12)
        ctx.new_path(); ctx.arc(x, y, r, 0, 2 * PI)
        ctx.set_source(grad_radial(x - r * 0.3, y - r * 0.3, 0, r * 1.1, [(0, (120, 112, 108), al), (1, (40, 36, 36), 0)]))
        ctx.fill()
    if te < 0.7:                                          # fireball
        k = te / 0.7
        for i in range(18):
            a0 = 2 * PI * i / 18 + rnd(i) * 0.5
            d = (40 + 190 * rnd(i + 20)) * R.ease(min(1.0, te / 0.25))
            x, y = cx + math.cos(a0) * d, cy + math.sin(a0) * d
            r = (130 + 110 * rnd(i + 40)) * (0.5 + 0.9 * R.ease(min(1.0, te / 0.3)))
            hotc = (255, 250, 220) if te < 0.08 else (255, 220, 90)
            ctx.new_path(); ctx.arc(x, y, r, 0, 2 * PI)
            ctx.set_source(grad_radial(x, y, 0, r, [(0, hotc, 0.95 * (1 - k)), (0.45, (255, 140, 30), 0.85 * (1 - k)),
                                                     (0.8, (200, 40, 20), 0.5 * (1 - k)), (1, (60, 20, 10), 0)]))
            ctx.fill()
    if te < 0.45:                                         # shockwave
        rr = 80 + 2400 * te
        ctx.new_path(); ctx.arc(cx, cy, rr, 0, 2 * PI)
        R.rgb(ctx, (255, 240, 200), 0.7 * (1 - te / 0.45))
        ctx.set_line_width(36 * (1 - te / 0.45) + 4)
        ctx.stroke()
    for i in range(26):                                   # debris and sparks
        a0 = 2 * PI * rnd(i + 500)
        sp = 700 + 900 * rnd(i + 520)
        x = cx + math.cos(a0) * sp * te
        y = cy + math.sin(a0) * sp * te + 900 * te * te
        if i % 3 == 0:
            R.rgb(ctx, (255, 200, 90), max(0.0, 1 - te / 0.6))
            ctx.set_line_width(5)
            ctx.move_to(x, y); ctx.line_to(x - math.cos(a0) * 40, y - math.sin(a0) * 40 - 30 * te); ctx.stroke()
        else:
            s = 12 + 14 * rnd(i + 540)
            rot = te * (6 + 10 * rnd(i + 560))
            pts = [(x + s * math.cos(rot + q * 2.1), y + s * 0.8 * math.sin(rot + q * 2.1)) for q in range(3)]
            poly(ctx, pts)
            R.rgb(ctx, (34, 34, 42), max(0.0, 1 - te / 1.1))
            ctx.fill()


def dazed_char(ctx, pz, eff, t, te):
    """Knocked out by the blast: X eyes, a few ash smudges, stars circling, smoke off his head."""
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
    for k in range(3):                                    # stars circling his head
        a = te * 5 + k * 2 * PI / 3
        x, y = hx + 120 * math.cos(a), hy - 120 + 28 * math.sin(a)
        K.ngon(ctx, x, y, K.star(26) if hasattr(K, "star") else [(26 * (1 if q % 2 == 0 else 0.45) * math.cos(-PI / 2 + q * PI / 5),
                                                                   26 * (1 if q % 2 == 0 else 0.45) * math.sin(-PI / 2 + q * PI / 5)) for q in range(10)])
        R.rgb(ctx, R.INK); ctx.set_line_width(5); ctx.stroke_preserve()
        R.rgb(ctx, (255, 214, 60)); ctx.fill()
    for k in range(4):                                    # smoke off his head
        ph = (te * 0.9 + k * 0.25) % 1.0
        ctx.new_path(); ctx.arc(hx - 40 + 26 * k + 20 * math.sin(te * 3 + k), hy - 130 - 160 * ph, 22 + 26 * ph, 0, 2 * PI)
        R.rgb(ctx, (150, 146, 144), 0.5 * (1 - ph)); ctx.fill()


def mascot(ctx, f, t, heat, boss, boom_te):
    R.place(ctx, FLOOR, CSCALE, 0)
    if boss:
        pz, eff = S.flex(t)
        pz["look"] = (0, -0.9)
        L.draw_char(ctx, pz, eff, t)
        K.crown_on_head(ctx, pz)
    elif boom_te is not None:
        sway = math.sin(boom_te * 4) * 6
        pz = S.stand([(-110, -230), (-130, -150)], [(110, -230), (130, -150)], bob=sway, look=(0, 0))
        dazed_char(ctx, pz, 0.2, t, boom_te)
    else:
        if heat < 0.05:
            b = R.rep(t, 1.0) * 5
            pz = S.stand([(-96, -262), (-104, -178)], [(96, -262), (104, -178)], bob=-b, look=(0, -0.85))
            eff = 0.15
        else:
            j = R.shake(t, 2 + 9 * heat)
            pz = S.stand([(-140 + j, -290), (-82 + j, -360)], [(140 + j, -290), (82 + j, -360)], bob=j * 0.6,
                         look=(0, -0.9))
            eff = 0.3 + 0.65 * heat
        L.draw_char(ctx, pz, eff, t)
        if heat > 0.1:                                    # sweat
            (hx, hy), _ = pz["head"]
            for k in range(3):
                ph = (t * (1.4 + heat) + k / 3) % 1.0
                sx = -1 if k % 2 else 1
                x = hx + sx * (70 + 90 * ph)
                y = hy - 60 - 70 * ph + 160 * ph * ph
                ctx.new_path()
                ctx.move_to(x, y - 16)
                ctx.curve_to(x + 12, y, x + 9, y + 12, x, y + 12)
                ctx.curve_to(x - 9, y + 12, x - 12, y, x, y - 16)
                R.rgb(ctx, (130, 200, 255), 1 - ph); ctx.fill()
    ctx.restore()


def spaced(d, y, txt, font, fill, track):
    """Centred text with letter spacing."""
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
    boom_te = (f - BOOM) / FPS if f >= BOOM else None
    i = tier(f)
    name, col = (LADDER[i][0], LADDER[i][1]) if i >= 0 else ("KABOOM", BOOMRED)
    v = speed(min(f, TARGET) / FPS)
    heat = min(1.0, (v - 1) / 2.6)
    near = max(0.0, 1 - (TARGET - f) / 75) if f <= TARGET else 0.0
    alarm = near
    u = max(0.0, CLK[min(f, TARGET)] / (START / 100))
    surf, ctx = R.frame()
    shx = shy = 0.0
    if boom_te is not None:
        a = 30 * math.exp(-boom_te * 5.5)
        shx, shy = R.shake(t, a), R.shake(t + 1.3, a)
    elif not boss:
        a = 5 * heat ** 2
        shx, shy = R.shake(t * 1.7, a), R.shake(t * 1.7 + 2.1, a)
    ctx.save()
    ctx.translate(shx, shy)
    background(ctx, t, near, alarm, boss, boom_te)
    if boom_te is None:
        bomb(ctx, t, f, u, near, boss)
    else:
        explosion(ctx, boom_te)
    ctx.restore()
    if boom_te is not None and boom_te < 0.25:            # the flash
        R.rgb(ctx, (255, 248, 230), max(0.0, 1 - boom_te / 0.25))
        ctx.paint()
    cx0, cy0, cx1, cy1 = CARD
    K.glow(ctx, 540, (cy0 + cy1) / 2, 380, col, 0.10 + (0.18 if boss else 0))
    rrect(ctx, cx0, cy0, cx1 - cx0, cy1 - cy0, 30)
    R.rgb(ctx, (16, 16, 21), 0.9); ctx.fill_preserve()
    R.rgb(ctx, col, 0.6); ctx.set_line_width(3); ctx.stroke()
    fnt = R.fit(_D, name, R.ANTON, 70, 560)
    tw = _D.textlength(name, font=fnt)
    br, cy = 29, 1064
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
    mascot(ctx, f, t, heat, boss, boom_te)
    slow = t < 2.2 and boom_te is None
    line = "ONE FRAME LATE = BOOM"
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
        R.box_text(d, 272, 122, "EXACTLY 0.07", R.ANTON, 108, R.BG, 820)
    else:
        R.ctext(d, 146, "TOO SLOW?", R.ANTON, 104, R.WHITE)
        d.rectangle([110, 272, 970, 394], fill=R.WHITE)
        R.box_text(d, 272, 122, "GO AGAIN", R.ANTON, 108, R.BG, 820)
    if slow:
        R.box_text(d, 400, 60, line, R.ANTON, 60, GOLD, 900)
    elif boom_te is None:
        k = min(1.0, (v - 1) / (speed(TARGET / FPS) - 1))
        scol = GOLD if boss else tuple(int(a + (b - a) * k) for a, b in zip(GOLD, (255, 60, 40)))
        sf = R.F(R.ANTON, 64 + int(10 * k * (0.5 + 0.5 * math.sin(t * 2 * PI * 4))))
        txt = "%.1fX SPEED" % v
        bb = d.textbbox((0, 0), txt, font=sf)
        jx = 0 if boss else R.shake(t + 3.3, 1 + 4 * k)
        d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0] + jx, 430 - (bb[1] + bb[3]) / 2), txt, font=sf, fill=scol)
    spaced(d, 992, "IF YOU PAUSE NOW", R.F(R.POP, 26), (178, 178, 192), 4)
    nb_ = d.textbbox((0, 0), name, font=fnt)
    d.text((x0 + 2 * br + 22 - nb_[0], cy - (nb_[1] + nb_[3]) / 2), name, font=fnt, fill=col)
    w, gap = 78, 9
    lx = (R.W - (NR * w + (NR - 1) * gap)) / 2
    for j in range(NR):
        fillc = (LADDER[j][1] if j <= i else (44, 44, 52)) if i >= 0 else (110, 26, 24)
        d.rounded_rectangle([lx + j * (w + gap), 1114, lx + j * (w + gap) + w, 1128], 7, fill=fillc)
    if boss:
        stamp(im, "DEFUSED", BCX - 40, PY - 62, 84, (255, 255, 255), None, 6, box=(40, 190, 90))
        R.ctext(d, 1478, "YOU FOUND THE CROWN", R.ANTON, 62, GOLD)
        R.ctext(d, 1556, "Screenshot it. Comment 0.07.", R.POP, 40, R.WHITE)
    else:
        R.ctext(d, 1478, "HOLD THE SCREEN TO PAUSE", R.ANTON, 62, R.WHITE)
        R.ctext(d, 1556, "Only 1 frame has the crown. Find it.", R.POP, 40, GOLD)
    if boom_te is not None and boom_te > 0.03:
        sc = 1.0 + 0.5 * math.exp(-boom_te * 14)
        stamp(im, "KABOOM!", BCX + shx, BCY - 20 + shy, 190, (255, 214, 50), R.INK, 8, scale=sc)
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
            R.box_text(d, 452, 200, "YOUR TIME", R.ANTON, 170, R.BG, 820)
    if te > 0.1 + v * 0.4:
        R.ctext(d, 694, "then send this to a mate", R.POP, 58, R.WHITE)
    if te > 0.1 + v * 0.75:
        R.ctext(d, 772, "Bet they can't defuse it", R.POP, 54, GOLD)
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
def beep(freq=2093.0, dur=0.075, g=0.32):
    t = M.tv(dur)
    return np.sin(2 * np.pi * freq * t) * np.exp(-t * 30) * np.minimum(1, t * 2000) * g


def heartbeat():
    t = M.tv(0.42)
    one = np.sin(2 * np.pi * np.cumsum(52 + 30 * np.exp(-t * 30)) / SR) * np.exp(-t * 16)
    out = one.copy()
    d2 = int(0.17 * SR)
    out[d2:] += one[: len(out) - d2] * 0.7
    return out * 0.85


def kaboom():
    t = M.tv(2.6)
    rng = np.random.default_rng(3)
    sub = np.sin(2 * np.pi * np.cumsum(110 * np.exp(-t * 2.4) + 30) / SR) * np.exp(-t * 1.3)
    nz = rng.uniform(-1, 1, len(t))
    body = M.lp(nz, 0.05)
    body = body / (np.max(np.abs(body)) + 1e-9) * np.exp(-t * 2.2)
    crack = nz * np.exp(-t * 16)
    crackle = np.zeros(len(t))
    for k in range(70):
        at = int(SR * (0.05 + 1.6 * rng.random() ** 1.6))
        n = int(SR * 0.012)
        crackle[at: at + n] += rng.uniform(-1, 1, len(crackle[at: at + n])) * np.exp(-np.arange(len(crackle[at: at + n])) / (SR * 0.003)) * rng.uniform(0.2, 0.7)
    s = sub * 1.0 + body * 1.2 + crack * 0.45 + crackle * np.exp(-t * 1.5) * 0.6
    return s / (np.max(np.abs(s)) + 1e-9) * np.minimum(1, t * 3000)


def sizzle(dur):
    t = M.tv(dur)
    rng = np.random.default_rng(11)
    nz = rng.uniform(-1, 1, len(t))
    hp = nz - M.lp(nz, 0.25)
    pops = (rng.random(len(t)) < 0.0012).astype(float)
    pops = np.convolve(pops, np.exp(-np.arange(200) / 30), mode="same")
    return hp * (0.25 + 0.75 * np.minimum(1, pops)) * 0.22


def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    T, Tb, Tm, Ts = TARGET / FPS, BOOM / FPS, MISS / FPS, STOP / FPS
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    # the beat follows the clock: kick each clock-second, snare on the half, hats on the quarters
    marks = {}
    for f in range(TARGET + 1):
        a = CLK[f - 1] if f > 0 else START / 100 + 1e-6
        b_ = CLK[f]
        for q in range(int(math.floor(b_ * 8)) + 1, int(math.floor(a * 8)) + 1):
            frac = (a - q / 8) / max(1e-6, a - b_)
            marks[q] = (f - 1 + frac) / FPS if f > 0 else 0.0
    for q, at in sorted(marks.items(), key=lambda kv: kv[1]):
        if at >= T + 0.02:
            continue
        k = at / T
        if q % 8 == 0:
            M.put(music, M.k808(M.hz(-33), 0.32), at, 0.55 + 0.45 * k)
            M.put(sfx, beep(2093.0 if q > 16 else 2349.0), at, 1.0)
            M.put(music, M.pluck(M.hz(3 + melody[(q // 8) % 8])), at, 0.4)
        elif q % 4 == 0:
            M.put(music, M.snare(), at, 0.8)
            M.put(music, M.clap(), at, 0.7)
            if q < 16:
                M.put(sfx, beep(2349.0, 0.05, 0.22), at, 1.0)
        elif q % 2 == 0:
            M.put(music, M.hat(), at, 0.8)
        elif speed(at) > 2.4:
            M.put(music, M.hat(), at, 0.55)
    M.put(sfx, sizzle(Tb), 0.0, 0.8)
    hb, tt = 3.0, 3.0
    while tt < T - 0.05:
        M.put(sfx, heartbeat(), tt, 0.8)
        tt += max(0.28, 0.62 - 0.12 * (tt - hb))
    M.put(music, M.riser(min(2.2, T - 0.4)), T - min(2.2, T - 0.4), 1.0)
    M.put(sfx, M.impact(), 0.0, 0.6)
    M.put(sfx, M.whoosh(0.25), 0.02, 0.7)
    M.put(sfx, M.ding(M.hz(15)), T, 0.5)                  # the defuse chime (cut off by the blast if you're late)
    M.put(sfx, kaboom(), Tb, 1.6)
    crowd = np.load(f"{OUT}/crowd.npy")
    M.put(sfx, crowd, Tb + 0.16, 0.9)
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
    out = f"{OUT}/part7.wav"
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
    print("crown frame %d (%.2fs) shows %d, speed %.2fx, next frame boom; readings before: %s" % (
        TARGET, TARGET / FPS, CLOCK[TARGET], speed(TARGET / FPS), CLOCK[TARGET - 6: TARGET + 1]))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "info":
        info()
    elif mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        fr = [0, 20, 60, 95, TARGET - 30, TARGET - 10, TARGET - 2, TARGET, BOOM, BOOM + 2, BOOM + 8, MISS + 10,
              STOP + 10, STOP + round(tl["end"] * FPS)]
        tiles = [draw(tl, f) for f in fr]
        tw, th = 216, 384
        s = Image.new("RGB", (tw * 7, th * 2), (60, 60, 60))
        for k, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k % 7) * tw + 2, (k // 7) * th + 2))
        s.save(f"{OUT}/sheet.png")
        for nm, fi in (("first", 0), ("crown", TARGET), ("boom", BOOM + 4), ("late", MISS + 10), ("tense", TARGET - 8)):
            draw(tl, fi).save(f"{OUT}/{nm}.png")
    elif mode == "render":
        render()
