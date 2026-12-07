"""PUSH-UP DUEL, low-skip cut: you vs your mate. Both pause; the higher number does that many push-ups.
This cut rebuilds the first 3 seconds, because every reel on the page that passed 20k views has a skip rate
of 41% or less and the ones made with a calm voice over a near-silent bed sit at 45-54%:
a hit of sound and a red alarm flash on frame 0, a fast urgent voice, the count already racing from the first
frame, your mate taunting from the start, and 0 arrives at about 3 seconds. The voice still sits well clear.
The bold change from Zero or Push-ups: the game needs a second player, so sending it is part of playing.
Your mate (the blue one) stands beside you waiting his turn, and points and laughs when your number lands on you.
Built on ZERO OR PUSH-UPS, version 3:
Version 3 adds the punchline: the number hovers over him while he does push-ups, and if you miss 0 it drops on
him (thud, dust, stars, the crowd goes "oh no!") while the voice says "Too slow! Send it to a mate." That gag
is what keeps people to the end and carries the send line; the loop is still under 6 seconds.
Version 2 adds: the 100 slams in on every restart, the count starts dropping sooner, a verdict that changes with
the number (COOKED / OUCH / LIGHT WORK / SO CLOSE / SAFE!) and colours it, a bar that drains towards 0 so you can
see it coming, and a crowd groaning "oh no!" when you miss.
It counts down from 100, slowly at first, then faster and faster. Exactly ONE frame shows 0 (the crown).
Pause on anything else and you owe that many push-ups. After 0 it shoots back up to 99 and the video loops
straight into the next countdown from 100: a seamless 5-second loop with no end card, so people keep trying.
Why this one: the result is a dare (comment what you owe, make a mate do theirs), there is one number and one
rule, and the mascot is doing the push-ups the whole time.
1080x1920, 30 fps.  usage: pushzero.py vo | stills | render | info
"""
import json, math, os, subprocess, sys, wave
import numpy as np
import cairo
from PIL import Image, ImageChops, ImageDraw
import reels2 as R
import make3 as M
import levels as L
import ranks as K
import skit as S

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_pushduel2"))
FINAL = os.path.join(OUT, "push-duel-2.mp4")
SR = M.SR
FPS = R.FPS
PI = math.pi
GOLD = K.GOLD
START = 100                  # push-ups owed on the first frame
SLOW = 1.8                   # seconds at the slow rate, while the voice gives the rule
R0, R1 = 14.0, 90.0          # push-ups per second: slow rate, top rate (3 per frame)
RAMP_T = 1.2                 # seconds to go from R0 to R1
AFTER = 70                   # frames after 0: back up to 99, then the loop restarts at 100
LAND, DROP = 7, 300          # miss, and the number lands on him LAND frames later, DROP pixels down
FLOOR = 1440
LINES = ["You versus your mate! Loser does the push-ups!", "Too slow! Now send it to your mate!"]
SPEEDS = [1.32, 1.25]
CROWD_VOICES = ["am_adam", "am_michael", "am_eric", "am_liam", "bm_lewis", "bm_daniel", "af_bella", "bf_emma",
                "af_sarah", "am_puck"]
GREEN, ORANGE, RED = (80, 230, 140), (255, 140, 50), (255, 64, 52)
BL = (56, 150, 255)          # your mate's colour: the mascot with red and blue swapped
YOU_X, MATE_X, SC = 470, 860, 0.62
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def rnd(seed):
    x = math.sin(seed * 12.9898 + 78.233) * 43758.5453
    return x - math.floor(x)


# ---------- the number ----------
def _dist(t):
    """Push-ups counted off after t seconds."""
    if t <= SLOW:
        return R0 * t
    x, a = t - SLOW, (R1 - R0) / RAMP_T
    if x <= RAMP_T:
        return R0 * SLOW + R0 * x + a * x * x / 2
    return R0 * SLOW + R0 * RAMP_T + a * RAMP_T * RAMP_T / 2 + R1 * (x - RAMP_T)


def rate(t):
    return R0 if t <= SLOW else min(R0 + (R1 - R0) * (t - SLOW) / RAMP_T, R1)


def _table():
    """What you owe on every frame. Exactly one frame is 0; the frames beside it are 3."""
    lo, hi = 0.0, 20.0
    for _ in range(60):                               # the moment the count reaches START
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _dist(mid) < START else (lo, mid)
    hit = round(lo * FPS)
    shift = lo - hit / FPS                            # nudge time so frame `hit` lands exactly on 0
    vals = [max(1, round(START - _dist(f / FPS + shift))) for f in range(hit)] + [0]
    vals += [max(1, round((START - 1) * k / AFTER)) for k in range(1, AFTER + 1)]
    assert vals.count(0) == 1 and vals[hit] == 0 and vals[0] == START
    assert all(b <= a for a, b in zip(vals[:hit + 1], vals[1:hit + 1]))
    assert all(b >= a for a, b in zip(vals[hit:], vals[hit + 1:]))
    return vals, hit


OWED, TARGET = _table()      # TARGET is the frame that shows 0
FRAMES = len(OWED)
MISS = TARGET + 5            # the header flips to TOO SLOW
SLOW_F = round(SLOW * FPS)
REPS = [0.0]                 # the mascot's push-up clock: he speeds up with the count
DRIFT = [0.0]
for _f in range(1, FRAMES):
    _r = rate(_f / FPS) if _f <= TARGET else R1
    REPS.append(REPS[-1] + min(3.0, 1.5 + (_r - R0) / R0 * 0.3) / FPS)
    DRIFT.append(DRIFT[-1] + (30 + 60 * (_r / R0 - 1)) / FPS)
SPECKS = [(rnd(i * 3 + 2) * 1080, rnd(i * 3 + 4) * 1920, 0.7 + rnd(i * 3 + 6) * 1.7, rnd(i * 7 + 9)) for i in range(110)]


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly, fftconvolve
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    lens = []
    for i, line in enumerate(LINES):
        s, sr = k.create(line, voice=M.VOICE, speed=SPEEDS[i], lang="en-gb")
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(f"{OUT}/vo_{i}.npy", s)
        lens.append(len(s) / SR)
    # a crowd going "oh no!": ten voices, slightly different pitch and timing, in a small room
    rng = np.random.default_rng(7)
    crowd = np.zeros(int(1.6 * SR))
    for v in CROWD_VOICES:
        s, sr = k.create("Oh no!", voice=v, speed=float(rng.uniform(0.95, 1.15)), lang="en-gb" if v[0] == "b" else "en-us")
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, int(round(SR * rng.uniform(0.93, 1.07))), sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * rng.uniform(0.55, 1.0)
        at = int(rng.uniform(0, 0.12) * SR)
        crowd[at: at + len(s)] += s[: len(crowd) - at]
    tir = np.arange(int(0.4 * SR)) / SR
    ir = rng.normal(size=len(tir)) * np.exp(-tir / 0.09) * 0.25
    ir[0] = 1.0
    crowd = fftconvolve(crowd, ir)[: len(crowd)]
    np.save(f"{OUT}/crowd.npy", crowd / (np.max(np.abs(crowd)) + 1e-9) * 0.8)
    v0 = 0.3                                          # the voice comes in on the back of the opening hit
    v1 = TARGET / FPS + 0.35                          # "Too slow!" as the number lands on him
    assert v1 + lens[1] < FRAMES / FPS, "the last line has to finish before the loop"
    json.dump(dict(vo=lens, at=[v0, v1]), open(f"{OUT}/timeline.json", "w"))
    print("total %.2fs (%d frames)" % (FRAMES / FPS, FRAMES), [round(x, 2) for x in lens],
          "line 0 ends %.2fs (speeds up at %.2fs), zero at %.2fs (frame %d), line 1 at %.2fs to %.2fs"
          % (v0 + lens[0], SLOW, TARGET / FPS, TARGET, v1, v1 + lens[1]))


# ---------- drawing ----------
def backdrop(ctx, f, t, boss, v):
    g = cairo.LinearGradient(0, 0, 0, R.H)
    g.add_color_stop_rgb(0.0, 0.17, 0.04, 0.07)
    g.add_color_stop_rgb(0.5, 0.085, 0.035, 0.06)
    g.add_color_stop_rgb(1.0, 0.04, 0.04, 0.055)
    ctx.set_source(g)
    ctx.paint()
    off = DRIFT[min(f, len(DRIFT) - 1)]
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for x, y, r, ph in SPECKS:
        depth = 0.35 + r / 2.4
        yy = (y + off * depth) % R.H
        a = (0.35 + 0.45 * (0.5 + 0.5 * math.sin(t * 3.1 + ph * 2 * PI))) * (0.6 + 0.4 * depth)
        streak = 0.0 if boss else (v - 1) * 7 * depth  # on the 0 frame time stops: the lines are specks again
        if streak >= 2.5:
            a *= 0.7
        R.rgb(ctx, (255, 244, 214) if boss else (255, 226, 214), a)
        ctx.new_path()
        if streak < 2.5:
            ctx.arc(x, yy, r, 0, 2 * PI)
            ctx.fill()
        else:
            ctx.set_line_width(r * 1.5)
            ctx.move_to(x, yy - streak)
            ctx.line_to(x, yy)
            ctx.stroke()


def burst(ctx, cx, cy):
    for k in range(18):
        a = k * 2 * PI / 18 + 0.2
        r1, r2, w = 300, 620 + 70 * math.sin(k * 2.3), 0.07
        ctx.new_path()
        ctx.move_to(cx + math.cos(a - w) * r1, cy + math.sin(a - w) * r1)
        ctx.line_to(cx + math.cos(a) * r2, cy + math.sin(a) * r2)
        ctx.line_to(cx + math.cos(a + w) * r1, cy + math.sin(a + w) * r1)
        ctx.close_path()
        R.rgb(ctx, GOLD, 0.26)
        ctx.fill()


def number(d, y_bottom, txt, size, col, ox=0.0, oy=0.0):
    f = R.F(R.ANTON, size)
    cw = max(d.textlength(c, font=f) for c in "0123456789")
    x = (R.W - cw * len(txt)) / 2 + ox
    for c in txt:
        bb = d.textbbox((0, 0), c, font=f)
        d.text((x + (cw - (bb[2] - bb[0])) / 2 - bb[0], y_bottom - bb[3] + oy), c, font=f, fill=col)
        x += cw


def warn(ctx, cx, cy, s):
    ctx.new_path()
    ctx.move_to(cx, cy - s * 0.5); ctx.line_to(cx + s * 0.56, cy + s * 0.44); ctx.line_to(cx - s * 0.56, cy + s * 0.44)
    ctx.close_path()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    R.rgb(ctx, GOLD); ctx.set_line_width(8); ctx.stroke_preserve(); ctx.fill()
    R.rgb(ctx, R.BG)
    ctx.rectangle(cx - 3.5, cy - s * 0.2, 7, s * 0.34); ctx.fill()
    ctx.new_path(); ctx.arc(cx, cy + s * 0.29, 4.6, 0, 2 * PI); ctx.fill()


def pill2(d, y):
    f = R.F(R.POP, 38)
    a, b = "PUSH-UP DUEL  ", "·  2 PLAYERS"
    wa, wb = d.textlength(a, font=f), d.textlength(b, font=f)
    w = wa + wb + 60
    d.rounded_rectangle([(R.W - w) / 2, y, (R.W + w) / 2, y + 62], 31, fill=R.TRACK)
    bb = d.textbbox((0, 0), a.strip(), font=f)
    ty = y + 31 - (bb[1] + bb[3]) / 2
    d.text(((R.W - wa - wb) / 2, ty), a, font=f, fill=R.WHITE)
    d.text(((R.W - wa - wb) / 2 + wa, ty), b, font=f, fill=GOLD)


def verdict(owe):
    if owe == 0:
        return "UNBEATABLE", GOLD
    if owe <= 9:
        return "HARD TO BEAT", GREEN
    if owe <= 29:
        return "DECENT", R.WHITE
    if owe <= 59:
        return "RISKY", ORANGE
    return "COOKED", RED


def blue_char(ctx, pz, eff, t, floor_y, scale, cx):
    """Your mate: the same mascot with red and blue swapped (only the warm pixels flip)."""
    tmp = cairo.ImageSurface(cairo.FORMAT_ARGB32, R.W, R.H)
    c2 = cairo.Context(tmp)
    R.place(c2, floor_y, scale, (cx - 540) / scale)
    L.draw_char(c2, pz, eff, t)
    c2.restore()
    tmp.flush()
    a = np.ndarray((R.H, R.W, 4), np.uint8, buffer=tmp.get_data())
    ch_b, ch_r = a[..., 0], a[..., 2]                 # memory order is B, G, R (premultiplied)
    m = ch_r > ch_b
    keep = ch_b[m].copy()
    ch_b[m] = ch_r[m]
    ch_r[m] = keep
    tmp.mark_dirty()
    ctx.set_source_surface(tmp, 0, 0)
    ctx.paint()


def mate_pose(t, boss, landed):
    if boss:                                          # you hit 0: he can't believe it
        return S.stand([(-150, -400), (-78, -470)], [(150, -400), (78, -470)], look=(-0.5, 0.2))
    if landed:                                        # you missed: he's pointing at you and laughing
        b = R.rep(t, 0.22) * 12
        return S.stand([(-150, -330 - b), (-232, -338 - b)], [(96, -262 - b), (30, -232 - b)], bob=-b, look=(-0.8, 0.3))
    b = R.rep(t, 0.45) * 9                            # taunting you from the first frame: pointing, bouncing
    return S.stand([(-150, -330 - b), (-232, -338 - b)], [(96, -262 - b), (30, -232 - b)], bob=-b, look=(-0.8, 0.3))


def drop(k):
    """How far the number has fallen k frames after 0: it lands on him at k = LAND, with one small bounce."""
    if k <= 0:
        return 0.0
    if k <= LAND:
        return DROP * (k / LAND) ** 2
    return DROP - 26 * math.sin(min(k - LAND, 6) / 6 * PI)


def draw(f):
    t = f / FPS
    k = f - TARGET                                    # frames since the 0 frame
    landed = k >= LAND
    owe = OWED[f]
    boss = f == TARGET
    late = f > TARGET
    r = R1 if late else rate(t)
    v = r / R0                                        # how many times faster than the start
    heat = min(1.0, (v - 1) / 5)
    near = max(0.0, 1 - abs(f - TARGET) / 45)
    slow = f < SLOW_F
    line = "IT SPEEDS UP"
    surf, ctx = R.frame()
    backdrop(ctx, f, t, boss, v)
    if boss:
        R.rgb(ctx, GOLD, 0.16)
        ctx.paint()
        burst(ctx, 540, 790)
        ctx.save()
        ctx.translate(540, FLOOR + 10); ctx.scale(0.7, 0.7); ctx.translate(-540, -(FLOOR + 10))
        K.flames(ctx, t, base=FLOOR + 10)
        ctx.restore()
    if f < 5:                                         # every restart opens with a flash
        R.rgb(ctx, (255, 255, 255), 0.3 * (1 - f / 5))
        ctx.paint()
    if f < 20:                                        # and two pulses of red alarm light
        R.rgb(ctx, (255, 40, 40), 0.22 * abs(math.sin(PI * f / 10)) * (1 - f / 20))
        ctx.paint()
    if 0 <= f - SLOW_F < 6:                           # a kick of colour the moment it speeds up
        R.rgb(ctx, R.ACC, 0.3 * (1 - (f - SLOW_F) / 6))
        ctx.paint()
    if heat > 0 and not boss:
        K.glow(ctx, 540, 790, 760, R.ACC, 0.2 * heat * (0.8 + 0.2 * math.sin(t * 2 * PI * 3)))
    K.glow(ctx, 540, 790, 380 + 160 * near, GOLD if not late else R.ACC, 0.06 + 0.2 * near)
    xo = (YOU_X - 540) / SC - 35                      # the push-up drawing sits 35 units right of its origin
    if boss:                                          # the one frame: you're up, flexing, crowned
        R.place(ctx, FLOOR, SC, (YOU_X - 540) / SC)
        pz, _ = S.flex(t)
        L.draw_char(ctx, pz, 0.0, t)
        K.crown_on_head(ctx, pz)
        ctx.restore()
    elif landed:                                      # too slow: your number has landed on you
        flat = R.pose_pushup(0.45)                    # the bottom of a rep, then squashed
        sq = 0.44
        R.place(ctx, FLOOR, SC, xo)
        ctx.scale(1.12, sq)
        R.draw_character(ctx, flat, 1.0, t)
        ctx.restore()
        j = k - LAND
        if j < 12:                                    # dust kicked out either side
            for sx in (-1, 1):
                for q in range(3):
                    ctx.new_path()
                    ctx.arc(YOU_X + sx * (170 + 16 * j + 46 * q), FLOOR - 18 - (3 + 2 * q) * j, 26 + 5 * j + 8 * q, 0, 2 * PI)
                    R.rgb(ctx, (214, 200, 190), 0.5 * (1 - j / 12))
                    ctx.fill()
        hx, hy = flat["head"][0]                      # stars circling your head
        X, Y = 540 + xo * SC + SC * 1.12 * hx, FLOOR + SC * sq * hy
        for q in range(3):
            a = t * 7 + q * 2 * PI / 3
            R.sparkle(ctx, X + 52 * math.cos(a), Y - 46 + 15 * math.sin(a), 15)
    else:                                             # every other frame you're doing push-ups, faster and faster
        R.place(ctx, FLOOR, SC, xo)
        R.draw_character(ctx, R.pose_pushup(REPS[f]), 0.25 + 0.75 * heat, t)
        ctx.restore()
    blue_char(ctx, mate_pose(t, boss, landed), 0.0, t, FLOOR, SC, MATE_X)   # your mate, watching
    if slow and int(t * 3) % 2 == 0:                  # blinking warning signs either side of the line
        lw = _D.textlength(line, font=R.F(R.ANTON, 68))
        for sx in (-1, 1):
            warn(ctx, 540 + sx * (lw / 2 + 50), 520, 52)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill2(d, 100)
    tf = R.F(R.POP, 34)                               # who's who
    for txt, cx, tcol in (("YOU", YOU_X, R.ACC), ("YOUR MATE", MATE_X, BL)):
        d.text((cx - d.textlength(txt, font=tf) / 2, 1443), txt, font=tf, fill=tcol)
    if f < MISS:
        R.ctext(d, 186, "YOU VS YOUR MATE", R.ANTON, 124, R.WHITE)
        d.rectangle([110, 330, 970, 474], fill=R.ACC)
        R.box_text(d, 330, 144, "LOSER DOES THE PUSH-UPS", R.ANTON, 112, R.BG, 820)
    else:
        R.ctext(d, 186, "TOO SLOW!", R.ANTON, 124, R.WHITE)
        d.rectangle([110, 330, 970, 474], fill=R.WHITE)
        R.box_text(d, 330, 144, "YOUR MATE'S TURN", R.ANTON, 112, R.BG, 820)
    word, vcol = verdict(owe)
    if slow:
        R.box_text(d, 484, 72, line, R.ANTON, 68, GOLD, 900)
    else:                                             # the verdict on what you'd owe right now
        sf = R.F(R.ANTON, 76 if boss else 70 + int(round(10 * math.sin(t * 2 * PI * 3) ** 2)))
        bb = d.textbbox((0, 0), word, font=sf)
        jx = 0 if boss else R.shake(t + 3.3, 1 + 3 * heat)
        d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0] + jx, 520 - (bb[1] + bb[3]) / 2), word, font=sf, fill=vcol)
    R.ctext(d, 574, "IF YOU PAUSE NOW, YOUR NUMBER:", R.POP, 40, R.DIM)
    amp = 0.0 if boss else max(2.2, min(5.0, (v - 1) * 1.1))   # it is shaking from the first frame
    col = R.WHITE if slow else vcol
    size = int(350 * (1 + 0.25 * (1 - R.ease(f / 5))))  # the 100 slams in
    dy = drop(k) if late else 0.0 if boss else 7 * math.sin(t * 5)   # it hovers over him, then it drops
    if landed:
        amp = 0.0
    number(d, 782 + 0.4365 * size + dy, str(owe), size, col, R.shake(t, amp), R.shake(t + 9.1, amp))
    R.ctext(d, 935 + dy, "PUSH-UP" if owe == 1 else "PUSH-UPS", R.ANTON, 100, col)
    bx0, bx1, by = 160, 920, 1066                     # a bar that drains towards 0: you can see it coming
    if not late:
        d.rounded_rectangle([bx0, by, bx1, by + 22], 11, fill=R.TRACK)
        if owe:
            d.rounded_rectangle([bx0, by, bx0 + max(22, (bx1 - bx0) * owe / START), by + 22], 11, fill=col)
        else:
            d.rounded_rectangle([bx0, by, bx1, by + 22], 11, outline=GOLD, width=4)
    if landed:
        R.ctext(d, 1486, "SEND IT TO YOUR MATE", R.ANTON, 64, R.WHITE, maxw=820)
        R.ctext(d, 1564, "Higher number does the push-ups.", R.POP, 40, GOLD, maxw=820)
        if k - LAND < 5:                              # the whole screen jolts when it lands
            im = ImageChops.offset(im, int(R.shake(t, 12)), int(16 * (1 - (k - LAND) / 5)))
        return im
    if boss:
        R.ctext(d, 1486, "ZERO. UNBEATABLE", R.ANTON, 64, GOLD, maxw=820)
        R.ctext(d, 1564, "Screenshot it. Send it to your mate.", R.POP, 40, R.WHITE, maxw=820)
    else:
        R.ctext(d, 1486, "HOLD TO PAUSE. THEN SEND IT.", R.ANTON, 64, R.WHITE, maxw=820)
        R.ctext(d, 1564, "Higher number does the push-ups.", R.POP, 40, GOLD, maxw=820)
    return im


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    T = TARGET / FPS
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    b, t0 = 0, 0.0
    while t0 < T - 1e-6:                               # a pulse that doubles up as 0 gets closer
        rem = T - t0
        k = t0 / T
        M.put(music, M.k808(M.hz(-33), 0.3), t0, 0.45 + 0.55 * k)
        M.put(music, M.hat(), t0, 0.8)
        if rem > 1.6:
            M.put(music, M.pluck(M.hz(3 + melody[b % 8])), t0, 0.45)
            M.put(music, M.pluck(M.hz(3 + melody[(b + 4) % 8])), t0 + 0.5, 0.3)
            M.put(music, M.hat(), t0 + 0.5, 0.5)
        t0 += 0.5 if rem > 1.5 else 0.25 if rem > 0.6 else 0.125
        b += 1
    last = OWED[0]
    for f in range(1, TARGET):                         # a tick as it counts: every number, then every fifth
        step = 1 if f < SLOW_F else 5
        if OWED[f] // step != last // step:
            M.put(sfx, K.blip(M.hz(22 - 12 * OWED[f] / START)) * 2.2, f / FPS, 1.0)
        last = OWED[f]
    M.put(sfx, M.whoosh(0.35), SLOW - 0.12, 0.8)       # it speeds up
    M.put(music, M.riser(T - SLOW), SLOW, 1.0)
    M.put(sfx, M.impact(), 0.0, 1.0)                   # the opening hit: this is what the loop lands on
    M.put(music, M.k808(M.hz(-33), 0.5), 0.0, 1.0)
    M.put(music, M.clap(), 0.0, 0.9)
    for q in range(2):                                 # two alarm beeps before the voice
        tb = M.tv(0.085)
        M.put(sfx, np.sign(np.sin(2 * np.pi * 1568 * tb)) * np.minimum(1, tb * 900) * np.exp(-tb * 16) * 0.3, 0.03 + q * 0.13, 1.0)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.5)
    M.put(sfx, M.impact(), T, 1.0)                     # exactly 0
    M.put(sfx, M.ding(M.hz(15)), T, 0.8)
    M.put(sfx, M.sparkle(M.hz(15)), T + 0.05, 0.6)
    M.put(sfx, np.load(f"{OUT}/crowd.npy"), T + 0.08, 0.9)  # the crowd: "oh no!"
    M.put(sfx, M.impact(), T + LAND / FPS, 1.0)        # it lands on him
    M.put(music, M.k808(M.hz(-38), 0.6), T + LAND / FPS, 1.0)
    for i, st in enumerate(tl["at"]):
        M.put(vo, np.load(f"{OUT}/vo_{i}.npy"), st, 1.0)
    env = M.lp(np.abs(vo), 0.0015)                     # the clear-voice mix: everything ducks under the voice
    env = env / (env.max() + 1e-9)
    on = np.clip(env * 3, 0, 1)
    on = np.maximum(on, np.concatenate([on[int(0.12 * SR):], np.zeros(int(0.12 * SR))]))
    bed = music * 0.5 * (1 - 0.78 * on) + sfx * 0.6 * (1 - 0.62 * on)   # livelier under the voice, still clear
    mix = (bed + vo)[:n]
    for i, st in enumerate(tl["at"]):
        a, b_ = int(st * SR), min(n, int((st + tl["vo"][i]) * SR))
        m = on[a:b_] > 0.5
        snr = 20 * np.log10(np.sqrt(np.mean(vo[a:b_][m] ** 2)) / (np.sqrt(np.mean(bed[a:b_][m] ** 2)) + 1e-9))
        print("line %d: voice %.1f dB over the background" % (i, snr))
    fl = int(0.04 * SR)                                # a very short fade, so the loop is tight
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{OUT}/pushduel2.wav"
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


def render():
    tl = timeline()
    silent, tmp = f"{OUT}/silent.mp4", f"{OUT}/silent.tmp.mp4"
    p = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{R.W}x{R.H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for f in range(FRAMES):
        p.stdin.write(draw(f).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("ffmpeg failed")
    os.replace(tmp, silent)
    total = FRAMES / FPS
    wav = build_audio(tl, total)
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
                           "-ar", "44100", "-shortest", "-movflags", "+faststart", FINAL[:-4] + ".tmp.mp4"])
    os.replace(FINAL[:-4] + ".tmp.mp4", FINAL)
    print("done", FINAL, "%.2fs" % total, "zero frame", TARGET)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "info":
        print("zero frame", TARGET, "at %.2fs" % (TARGET / FPS), "| frames", FRAMES, "= %.2fs" % (FRAMES / FPS))
        print("first second:", OWED[:31:5], "| at the speed-up:", OWED[SLOW_F], "| around zero:", OWED[TARGET - 6:TARGET + 7],
              "| last frames:", OWED[-3:])
    elif mode == "vo":
        make_vo()
    elif mode == "stills":
        fr = [0, 40, SLOW_F + 3, TARGET - 20, TARGET - 6, TARGET - 1, TARGET, TARGET + 1, TARGET + 4, MISS + 2,
              TARGET + 20, FRAMES - 1]
        if len(sys.argv) > 2:
            fr = [int(x) for x in sys.argv[2].split(",")]
        tiles = [draw(f) for f in fr]
        tw, th = 270, 480
        cols = 6
        s = Image.new("RGB", (tw * cols, th * ((len(tiles) + cols - 1) // cols)), (60, 60, 60))
        for k, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k % cols) * tw + 2, (k // cols) * th + 2))
        s.save(f"{OUT}/sheet.png")
        for k, im in enumerate(tiles):
            im.save(f"{OUT}/still_{k:02d}.png")
        print("frames", fr)
    elif mode == "render":
        render()
