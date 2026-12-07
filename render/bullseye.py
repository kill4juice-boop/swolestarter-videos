"""BULLSEYE: pause when the dart is on the bullseye. One challenge, one frame, one short loop.
A new game, not another number: a glowing dart circles a dartboard and spirals in towards the middle, slowly
while the voice gives the rule, then faster and faster, like a coin in a funnel. Exactly ONE frame is on the
bullseye (gold, the crown, the flames). Then it spirals back out ("TOO SLOW? GO AGAIN") and the loop restarts
where it began: no end card, so people keep trying.
Why this one: you can see the middle coming the whole way in, so there is no dead second; every pause gives a
real darts score (so "what did you score?" has an answer); and 50 is the top score in this game, so
"you vs your mate: highest score wins" is the whole rule. The path never lands on a treble worth 50 or more.
From the research on Instagram's ranking: TAP to pause (a single tap pauses a Reel since March 2026), the
promise on screen from frame 0 so it reads muted, a near miss that says how near, and nothing that asks
anyone to send, tag or comment a word. The opening is the loud one that got the skip rate down.
1080x1920, 30 fps.  usage: bullseye.py vo | stills | render | info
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

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_bullseye"))
FINAL = os.path.join(OUT, "pause-bullseye.mp4")
SR = M.SR
FPS = R.FPS
PI = math.pi
GOLD = K.GOLD
TARGET = 102                 # the frame the dart is on the bullseye (3.4 s)
AFTER = 28                   # frames it takes to spiral back out to where it started
FRAMES = TARGET + 1 + AFTER
MISS = TARGET + 3            # the header flips to TOO SLOW? GO AGAIN
SLOW_F = 39                  # the voice gives the rule while it is still slow
CX, CY = 540, 830            # the middle of the board
R_BULL, R_OUTER, R_T0, R_T1, R_D0, R_D1, R_NUM = 31, 62, 161, 175, 245, 266, 331
ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]   # clockwise from the top
RS = 257                     # the dart starts (and ends) out in the double ring
W0, W1 = 0.10, 0.60          # radians a frame at the start, and how much it has gained by the bullseye
P_IN, P_OUT = 0.42, 0.6      # how the radius falls on the way in and climbs on the way out
C_OUT = (2 * PI * 7 - (W0 * TARGET + W1 * TARGET / 3)) / (AFTER + 1)   # so the loop joins up exactly
NEAR = 4                     # this many frames either side still counts as close
FLOOR, SC, MX = 1420, 0.5, 165   # the mascot stands bottom left, clear of the board and the score
LINES = ["Pause on the bullseye! It speeds up!", "Go again!"]
SPEEDS = [1.3, 1.25]
ORANGE, GREY, CYAN = (255, 140, 50), (170, 170, 180), (70, 225, 255)
RED, GREEN, DARK, CREAM = (214, 44, 40), (38, 150, 84), (34, 34, 38), (240, 228, 200)
_BOARD = []


def rnd(seed):
    x = math.sin(seed * 12.9898 + 78.233) * 43758.5453
    return x - math.floor(x)


# ---------- where the dart is ----------
def polar(x, th0):
    """Radius and angle (clockwise from the top) of the dart at frame x; x can be between frames."""
    x = x % FRAMES
    if x <= TARGET:
        return RS * ((TARGET - x) / TARGET) ** P_IN, th0 + W0 * x + W1 * x ** 3 / (3 * TARGET ** 2)
    k = x - TARGET
    return RS * (k / (AFTER + 1)) ** P_OUT, th0 + W0 * TARGET + W1 * TARGET / 3 + C_OUT * k


def score(r, th):
    n = ORDER[int(round((th % (2 * PI)) / (PI / 10))) % 20]
    if r <= R_BULL:
        return 50, "BULLSEYE"
    if r <= R_OUTER:
        return 25, "OUTER BULL"
    if R_T0 <= r <= R_T1:
        return 3 * n, "TREBLE %d" % n
    if R_D0 <= r <= R_D1:
        return 2 * n, "DOUBLE %d" % n
    return (0, "OFF THE BOARD") if r > R_D1 else (n, "SINGLE %d" % n)


def _table():
    """Pick the starting angle so the bullseye is the only 50 and nothing else scores as much."""
    for deg in (129, *range(360)):                    # 129 is the angle the checked render used; the rest are a fallback
        th0 = math.radians(deg)
        tab = [score(*polar(f, th0)) for f in range(FRAMES)]
        if tab[TARGET][0] == 50 and all(s[0] < 50 for i, s in enumerate(tab) if i != TARGET) and min(s[0] for s in tab) > 0:
            return th0, tab
    raise SystemExit("no starting angle keeps every other frame under 50")


TH0, SCORES = _table()
DRIFT = [0.0]
for _f in range(1, FRAMES):
    DRIFT.append(DRIFT[-1] + (30 + 360 * min(1.0, _f / TARGET) ** 2) / FPS)
SPECKS = [(rnd(i * 3 + 2) * 1080, rnd(i * 3 + 4) * 1920, 0.7 + rnd(i * 3 + 6) * 1.7, rnd(i * 7 + 9)) for i in range(110)]


def xy(x):
    r, th = polar(x, TH0)
    return CX + r * math.sin(th), CY - r * math.cos(th)


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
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
    v0 = 0.28                                         # the voice comes in on the back of the opening hit
    v1 = TARGET / FPS + 0.1                           # "Go again!" as soon as the bullseye has gone
    room = FRAMES / FPS - 0.02 - v1                   # the voice comes out a few ms different on each machine:
    if lens[1] > room:                                # a last line that runs long is cut at the loop, never a crash
        np.save(f"{OUT}/vo_1.npy", np.load(f"{OUT}/vo_1.npy")[: int(room * SR)])
        lens[1] = room
    if v0 + lens[0] > TARGET / FPS - 0.3:
        print("note: the rule ends only %.2fs before the bullseye" % (TARGET / FPS - v0 - lens[0]))
    json.dump(dict(vo=lens, at=[v0, v1]), open(f"{OUT}/timeline.json", "w"))
    print("total %.2fs (%d frames)" % (FRAMES / FPS, FRAMES), [round(x, 2) for x in lens],
          "line 0 ends %.2fs, bullseye at %.2fs (frame %d), line 1 at %.2fs to %.2fs"
          % (v0 + lens[0], TARGET / FPS, TARGET, v1, v1 + lens[1]))


# ---------- drawing ----------
def mix3(h):
    """Background colour for heat h: calm teal, then amber, then red."""
    a, b, c = (0.03, 0.14, 0.12), (0.17, 0.085, 0.03), (0.2, 0.04, 0.07)
    u, v, k = (a, b, h * 2) if h < 0.5 else (b, c, h * 2 - 1)
    return tuple(u[i] + (v[i] - u[i]) * k for i in range(3))


def backdrop(ctx, f, t, boss, heat):
    top = mix3(heat)
    g = cairo.LinearGradient(0, 0, 0, R.H)
    g.add_color_stop_rgb(0.0, *top)
    g.add_color_stop_rgb(0.5, *(0.5 * x + 0.02 for x in top))
    g.add_color_stop_rgb(1.0, 0.04, 0.04, 0.055)
    ctx.set_source(g)
    ctx.paint()
    off = DRIFT[f]
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for x, y, r, ph in SPECKS:
        depth = 0.35 + r / 2.4
        yy = (y + off * depth) % R.H
        a = (0.35 + 0.45 * (0.5 + 0.5 * math.sin(t * 3.1 + ph * 2 * PI))) * (0.6 + 0.4 * depth)
        streak = 0.0 if boss else 36 * heat * depth    # on the bullseye frame time stops: the lines are specks again
        if streak >= 2.5:
            a *= 0.7
        R.rgb(ctx, (255, 244, 214) if boss else (236, 238, 232), a)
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


def sector(ctx, r0, r1, a0, a1):
    """A slice of a ring; angles are clockwise from the top."""
    ctx.new_path()
    ctx.arc(CX, CY, r1, a0 - PI / 2, a1 - PI / 2)
    ctx.arc_negative(CX, CY, r0, a1 - PI / 2, a0 - PI / 2)
    ctx.close_path()


def board():
    """The dartboard, drawn once: 20 wedges, double and treble rings, outer bull and bullseye."""
    if not _BOARD:
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, R.W, R.H)
        c = cairo.Context(s)
        c.new_path(); c.arc(CX, CY, R_NUM, 0, 2 * PI)
        R.rgb(c, R.STK); c.set_line_width(26); c.stroke_preserve()
        R.rgb(c, R.INK); c.set_line_width(12); c.stroke_preserve()
        R.rgb(c, (26, 26, 30)); c.fill()
        for i in range(20):
            a0, a1 = (i - 0.5) * PI / 10, (i + 0.5) * PI / 10
            dark = i % 2 == 0
            for r0, r1, ring in ((R_D0, R_D1, True), (R_T1, R_D0, False), (R_T0, R_T1, True), (R_OUTER, R_T0, False)):
                sector(c, r0, r1, a0, a1)
                R.rgb(c, (RED if dark else GREEN) if ring else (DARK if dark else CREAM))
                c.fill()
        R.rgb(c, (190, 194, 200))
        c.set_line_width(2)
        for i in range(20):                           # the wires
            a = (i + 0.5) * PI / 10 - PI / 2
            c.new_path()
            c.move_to(CX + R_OUTER * math.cos(a), CY + R_OUTER * math.sin(a))
            c.line_to(CX + R_D1 * math.cos(a), CY + R_D1 * math.sin(a))
            c.stroke()
        for rr in (R_T0, R_T1, R_D0, R_D1):
            c.new_path(); c.arc(CX, CY, rr, 0, 2 * PI); c.stroke()
        for rr, col in ((R_OUTER, GREEN), (R_BULL, RED)):
            c.new_path(); c.arc(CX, CY, rr, 0, 2 * PI)
            R.rgb(c, col); c.fill_preserve()
            R.rgb(c, (190, 194, 200)); c.stroke()
        s.flush()
        _BOARD.append(s)
    return _BOARD[0]


def dart(ctx, f, boss):
    """The dart: a bright dot with a tail showing where it has just been."""
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    pts = [xy(f - 5 + q * 0.2) for q in range(26)]
    for q in range(25):
        a = (q + 1) / 25
        ctx.new_path()
        ctx.move_to(*pts[q]); ctx.line_to(*pts[q + 1])
        R.rgb(ctx, CYAN, 0.6 * a * a)
        ctx.set_line_width(5 + 22 * a)
        ctx.stroke()
    x, y = pts[-1]
    if boss:                                          # the one frame: the middle of the board goes gold
        K.glow(ctx, x, y, 200, GOLD, 0.7)
        ctx.new_path(); ctx.arc(x, y, 58, 0, 2 * PI)
        R.rgb(ctx, R.INK); ctx.set_line_width(12); ctx.stroke_preserve()
        R.rgb(ctx, GOLD); ctx.fill()
    else:
        K.glow(ctx, x, y, 84, CYAN, 0.5)
    ctx.new_path(); ctx.arc(x, y, 20, 0, 2 * PI)
    R.rgb(ctx, R.INK); ctx.set_line_width(10); ctx.stroke_preserve()
    R.rgb(ctx, R.WHITE if boss else CYAN); ctx.fill()
    ctx.new_path(); ctx.arc(x, y, 7, 0, 2 * PI)
    R.rgb(ctx, R.INK); ctx.fill()


def confetti(ctx):
    for i in range(80):
        x, y = 30 + rnd(i * 5 + 1) * 1020, 500 + rnd(i * 5 + 2) * 980
        if math.hypot(x - CX, y - CY) < R_NUM + 24 or (310 < x < 910 and 1160 < y < 1380) or (x < 330 and y > 1090):
            continue                                  # nothing over the board, the score or the mascot
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(rnd(i * 5 + 3) * PI)
        R.rgb(ctx, (GOLD, R.WHITE, R.ACC, CYAN)[i % 4])
        ctx.rectangle(-13, -6, 26, 12)
        ctx.fill()
        ctx.restore()


def text_at(d, cx, y, txt, path, size, fill, maxw):
    """Text centred on cx (the score sits right of the mascot, not on the middle of the screen)."""
    f = R.fit(d, txt, path, size, maxw)
    d.text((cx - d.textlength(txt, font=f) / 2, y), txt, font=f, fill=fill)


def pill2(d, y):
    f = R.F(R.POP, 38)
    a, b = "BULLSEYE CHALLENGE  ", "·  REACTION TEST"
    wa, wb = d.textlength(a, font=f), d.textlength(b, font=f)
    w = wa + wb + 60
    d.rounded_rectangle([(R.W - w) / 2, y, (R.W + w) / 2, y + 62], 31, fill=R.TRACK)
    bb = d.textbbox((0, 0), a.strip(), font=f)
    ty = y + 31 - (bb[1] + bb[3]) / 2
    d.text(((R.W - wa - wb) / 2, ty), a, font=f, fill=R.WHITE)
    d.text(((R.W - wa - wb) / 2 + wa, ty), b, font=f, fill=GOLD)


def pose(f, t, heat):
    k = f - TARGET
    if k == 0:                                        # the one frame: flexing, the crown goes on top
        return S.flex(t)[0], 0.0
    if k > 0 or k >= -8:                              # just before and after: hands on head
        j = R.shake(t, 6) if k < 0 else 0.0
        return S.stand([(-150 + j, -400), (-78 + j, -470)], [(150 + j, -400), (78 + j, -470)], bob=j, look=(0, 0.6)), 0.9
    if f < SLOW_F:                                    # slow: relaxed, arms down, bobbing
        b = R.rep(t, 0.5) * 6
        return S.stand([(-96, -262), (-104, -178)], [(96, -262), (104, -178)], bob=-b), 0.1
    j = R.shake(t, 2 + 7 * heat)                      # speeding up: fists up, shaking more and more
    return S.stand([(-140 + j, -290), (-82 + j, -360)], [(140 + j, -290), (82 + j, -360)], bob=j), 0.3 + 0.6 * heat


def draw(f):
    t = f / FPS
    k = f - TARGET                                    # frames since the bullseye frame
    boss, late = k == 0, k > 0
    heat = 1.0 if late else (f / TARGET) ** 2         # it speeds up all the way in
    near = max(0.0, 1 - abs(k) / 45)
    pts, what = SCORES[f]
    surf, ctx = R.frame()
    backdrop(ctx, f, t, boss, heat)
    if boss:
        R.rgb(ctx, GOLD, 0.16)
        ctx.paint()
        burst(ctx, CX, CY)
        ctx.save()
        ctx.translate(MX, FLOOR + 6); ctx.scale(0.4, 0.4); ctx.translate(-540, -(FLOOR + 6))
        K.flames(ctx, t, base=FLOOR + 6)
        ctx.restore()
    if f < 5:                                         # every restart opens with a flash
        R.rgb(ctx, (255, 255, 255), 0.3 * (1 - f / 5))
        ctx.paint()
    if f < 20:                                        # and two pulses of red alarm light
        R.rgb(ctx, (255, 40, 40), 0.22 * abs(math.sin(PI * f / 10)) * (1 - f / 20))
        ctx.paint()
    if 0 <= f - SLOW_F < 6:                           # a kick of colour as it starts to wind up
        R.rgb(ctx, R.ACC, 0.3 * (1 - (f - SLOW_F) / 6))
        ctx.paint()
    K.glow(ctx, CX, CY, 600, GOLD if not late else R.ACC, 0.08 + 0.22 * near)
    ctx.set_source_surface(board(), 0, 0)
    ctx.paint()
    dart(ctx, f, boss)
    if boss:
        confetti(ctx)
    pz, eff = pose(f, t, heat)
    R.place(ctx, FLOOR, SC, (MX - 540) / SC)
    L.draw_char(ctx, pz, eff, t)
    if boss:
        K.crown_on_head(ctx, pz)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill2(d, 100)
    if boss:                                          # the one frame
        R.box_text(d, 196, 124, "BULLSEYE!", R.ANTON, 150, GOLD, 960)
        d.rectangle([110, 330, 970, 474], fill=GOLD)
        R.box_text(d, 330, 144, "YOU HIT THE ONE FRAME", R.ANTON, 112, R.BG, 820)
    elif f < MISS:                                    # the promise is on screen from the first frame
        R.box_text(d, 196, 124, "HIT THE BULLSEYE", R.ANTON, 124, R.WHITE, 960)
        d.rectangle([110, 330, 970, 474], fill=R.ACC)
        R.box_text(d, 330, 144, "ONLY 1 FRAME", R.ANTON, 112, R.BG, 820)
    else:
        R.box_text(d, 196, 124, "TOO SLOW?", R.ANTON, 124, R.WHITE, 960)
        d.rectangle([110, 330, 970, 474], fill=R.WHITE)
        R.box_text(d, 330, 144, "GO AGAIN", R.ANTON, 112, R.BG, 820)
    nf = R.F(R.ANTON, 38)                             # the numbers round the board
    for i, n in enumerate(ORDER):
        a = i * PI / 10
        bb = d.textbbox((0, 0), str(n), font=nf)
        d.text((CX + 298 * math.sin(a) - (bb[0] + bb[2]) / 2, CY - 298 * math.cos(a) - (bb[1] + bb[3]) / 2), str(n),
               font=nf, fill=CREAM)
    close = 0 < abs(k) <= NEAR
    col = GOLD if boss else ORANGE if close else GREY if late else R.WHITE
    text_at(d, 610, 1172, "SCORE: %d" % pts, R.ANTON, 112, col, 560)
    if boss:
        what = "BULLSEYE  ·  RANK: GOD TIER"
    elif close:                                       # a near miss says exactly how near
        what += "  ·  %d FRAME%s %s!" % (abs(k), "" if abs(k) == 1 else "S", "EARLY" if k < 0 else "LATE")
    text_at(d, 610, 1312, what, R.POP, 42, col, 560)
    if boss:
        R.ctext(d, 1486, "BULLSEYE! 50 POINTS", R.ANTON, 64, GOLD, maxw=820)
        R.ctext(d, 1564, "Screenshot it. You beat the game.", R.POP, 40, R.WHITE, maxw=820)
    else:
        R.ctext(d, 1486, "TAP THE SCREEN TO PAUSE", R.ANTON, 64, R.WHITE, maxw=820)
        R.ctext(d, 1564, "You vs your mate: highest score wins.", R.POP, 40, GOLD, maxw=820)
    return im


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    T = TARGET / FPS
    SLOW = SLOW_F / FPS
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    b, t0 = 0, 0.0
    while t0 < T - 1e-6:                               # a pulse that doubles up as the bullseye gets closer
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
    last, lastf = SCORES[0][1], -9
    for f in range(1, TARGET):                         # a tick each time it crosses a wire, climbing as it closes in
        if SCORES[f][1] != last and f - lastf >= 2:
            r = polar(f, TH0)[0]
            M.put(sfx, K.blip(M.hz(10 + 12 * (1 - r / RS))) * 2.2, f / FPS, 1.0)
            lastf = f
        last = SCORES[f][1]
    M.put(sfx, M.whoosh(0.35), SLOW - 0.12, 0.8)       # it starts to wind up
    M.put(music, M.riser(T - SLOW), SLOW, 1.0)
    M.put(sfx, M.impact(), 0.0, 1.0)                   # the opening hit: this is what the loop lands on
    M.put(music, M.k808(M.hz(-33), 0.5), 0.0, 1.0)
    M.put(music, M.clap(), 0.0, 0.9)
    for q in range(2):                                 # two alarm beeps before the voice
        tb = M.tv(0.085)
        M.put(sfx, np.sign(np.sin(2 * np.pi * 1568 * tb)) * np.minimum(1, tb * 900) * np.exp(-tb * 16) * 0.3, 0.03 + q * 0.13, 1.0)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.5)
    M.put(sfx, M.impact(), T, 1.0)                     # exactly on the bullseye
    M.put(sfx, M.ding(M.hz(15)), T, 0.8)
    M.put(sfx, M.sparkle(M.hz(15)), T + 0.05, 0.6)
    t1 = T + 1 / FPS                                   # after it: a beat that falls away into the restart
    while t1 < total - 0.05:
        M.put(music, M.k808(M.hz(-38), 0.25), t1, 0.7)
        M.put(music, M.hat(), t1, 0.6)
        t1 += 0.25
    for i, st in enumerate(tl["at"]):
        M.put(vo, np.load(f"{OUT}/vo_{i}.npy"), st, 1.0)
    env = M.lp(np.abs(vo), 0.0015)                     # the clear-voice mix: everything ducks under the voice
    env = env / (env.max() + 1e-9)
    on = np.clip(env * 3, 0, 1)
    on = np.maximum(on, np.concatenate([on[int(0.12 * SR):], np.zeros(int(0.12 * SR))]))
    bed = music * 0.5 * (1 - 0.78 * on) + sfx * 0.6 * (1 - 0.62 * on)
    for i, st in enumerate(tl["at"]):                  # then each line is set 12 dB clear of what is under it
        a, b_ = int((st - 0.12) * SR), min(n, int((st + tl["vo"][i]) * SR))
        m = on[a:b_] > 0.5
        snr = 20 * np.log10(np.sqrt(np.mean(vo[a:b_][m] ** 2)) / (np.sqrt(np.mean(bed[a:b_][m] ** 2)) + 1e-9))
        bed[a:b_] *= 1 - (1 - min(1.3, 10 ** ((snr - 12.0) / 20))) * on[a:b_]
    mix = (bed + vo)[:n]
    for i, st in enumerate(tl["at"]):
        a, b_ = int(st * SR), min(n, int((st + tl["vo"][i]) * SR))
        m = on[a:b_] > 0.5
        snr = 20 * np.log10(np.sqrt(np.mean(vo[a:b_][m] ** 2)) / (np.sqrt(np.mean(bed[a:b_][m] ** 2)) + 1e-9))
        print("line %d: voice %.1f dB over the background" % (i, snr))
    fl = int(0.04 * SR)                                # a very short fade, so the loop is tight
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{OUT}/bullseye.wav"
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
    print("done", FINAL, "%.2fs" % total, "bullseye frame", TARGET)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "info":
        print("bullseye frame", TARGET, "at %.2fs" % (TARGET / FPS), "| frames", FRAMES, "= %.2fs" % (FRAMES / FPS),
              "| starting angle %.0f degrees" % math.degrees(TH0))
        print("scores:", [s[0] for s in SCORES])
        print("around the bullseye:", SCORES[TARGET - 5:TARGET + 4])
        print("top score off the bullseye:", max(s[0] for i, s in enumerate(SCORES) if i != TARGET))
    elif mode == "vo":
        make_vo()
    elif mode == "stills":
        fr = [0, 3, 20, SLOW_F + 3, TARGET - 30, TARGET - 7, TARGET - 2, TARGET - 1, TARGET, TARGET + 1, TARGET + 2,
              MISS + 1, TARGET + 12, FRAMES - 1]
        if len(sys.argv) > 2:
            fr = [int(x) for x in sys.argv[2].split(",")]
        tiles = [draw(f) for f in fr]
        tw, th = 270, 480
        cols = 7
        s = Image.new("RGB", (tw * cols, th * ((len(tiles) + cols - 1) // cols)), (60, 60, 60))
        for q, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((q % cols) * tw + 2, (q // cols) * th + 2))
        s.save(f"{OUT}/sheet.png")
        for q, im in enumerate(tiles):
            im.save(f"{OUT}/still_{q:02d}.png")
        print("frames", fr)
    elif mode == "render":
        render()
