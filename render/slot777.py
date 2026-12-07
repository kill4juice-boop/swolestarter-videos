"""777 JACKPOT: the 777 challenge on a slot machine. Pause on exactly 777 and it pays out.
The number is the three reels of a cartoon slot machine: the lever is pulled on frame 0, the reels count up
from 000, every 7 on a reel is red, and on the one frame that reads 777 the machine hits the jackpot (gold 7s,
every bulb lit, confetti, the crown and the flames). It is a free reaction game: no money, coins or prizes
are shown, so it does not read as gambling.
The count starts at 0 on the first frame, runs slowly while the voice gives the rule, then speeds up to seven
times the pace. Exactly ONE frame shows 777 (gold, the crown, the flames). It runs on for under a second
("TOO SLOW? GO AGAIN") and loops straight back to 0: no end card, so people keep trying.
One challenge only: three levels in one video was too much to take in.
What the research on Instagram's ranking changed (watch time, likes per reach, sends per reach):
  - TAP, not hold: since March 2026 a single tap pauses a Reel and holding the edge plays it at 2x.
  - The hard promise is on screen from frame 0 ("CAN YOU HIT 777?", "1 FRAME = JACKPOT"), so it reads muted.
  - A miss says how close you were ("1 FRAME EARLY!"), because a near miss is what makes people go again.
  - The game is you against a mate ("closest to 777 wins") and 777 gives a rank worth showing (GOD TIER).
    Nothing on screen or in the voice asks anyone to send, tag or comment a word.
The opening is the one that got the skip rate down: a hit of sound, a flash, an alarm, the number already moving.
1080x1920, 30 fps.  usage: slot777.py vo | stills | render | info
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
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_slot777"))
FINAL = os.path.join(OUT, "jackpot-777.mp4")
SR = M.SR
FPS = R.FPS
PI = math.pi
GOLD = K.GOLD
GOAL = 777
SLOW = 1.3                   # seconds at the slow rate, while the voice gives the rule
R0, R1 = 60.0, 420.0         # counts per second: slow rate (2 a frame), top rate (14 a frame)
RAMP_T = 1.0                 # seconds to go from R0 to R1
AFTER, TAIL = 28, 7          # frames it runs on after 777, and how much it adds per frame
NEAR = 5                     # this many frames either side still counts as close
FLOOR, SC = 1462, 0.58
LINES = ["Pause on triple seven to hit the jackpot!", "Go again!"]
SPEEDS = [1.3, 1.25]
ORANGE, GREY = (255, 140, 50), (170, 170, 180)
REEL_X, REEL_Y, REEL_W, REEL_H = (170, 422, 674), 668, 236, 268   # the three windows of the machine
PAY_Y = 802                  # the line the digits sit on
CREAM, SEVEN, BULB = (250, 246, 232), (224, 36, 36), (255, 236, 150)
_SHADE = []
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def rnd(seed):
    x = math.sin(seed * 12.9898 + 78.233) * 43758.5453
    return x - math.floor(x)


# ---------- the number ----------
def _dist(t):
    """How far it has counted after t seconds."""
    if t <= SLOW:
        return R0 * t
    x, a = t - SLOW, (R1 - R0) / RAMP_T
    if x <= RAMP_T:
        return R0 * SLOW + R0 * x + a * x * x / 2
    return R0 * SLOW + R0 * RAMP_T + a * RAMP_T * RAMP_T / 2 + R1 * (x - RAMP_T)


def rate(t):
    return R0 if t <= SLOW else min(R0 + (R1 - R0) * (t - SLOW) / RAMP_T, R1)


def _table():
    """The number on every frame. Exactly one frame is 777; the frame before it is 14 short."""
    lo, hi = 0.0, 20.0
    for _ in range(60):                               # the moment the count reaches GOAL
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _dist(mid) < GOAL else (lo, mid)
    hit = round(lo * FPS)
    shift = lo - hit / FPS                            # nudge time so frame `hit` lands exactly on 777
    vals = [min(GOAL - 1, max(0, round(_dist(f / FPS + shift)))) for f in range(hit)] + [GOAL]
    vals[0] = 0
    vals += [GOAL + TAIL * k for k in range(1, AFTER + 1)]
    assert vals.count(GOAL) == 1 and vals[hit] == GOAL and max(vals) <= 999
    assert all(b >= a for a, b in zip(vals, vals[1:]))
    return vals, hit


COUNT, TARGET = _table()     # TARGET is the frame that shows 777
FRAMES = len(COUNT)
MISS = TARGET + 3            # the header flips to TOO SLOW? GO AGAIN
SLOW_F = round(SLOW * FPS)
DRIFT = [0.0]
for _f in range(1, FRAMES):
    DRIFT.append(DRIFT[-1] + (30 + 60 * ((rate(_f / FPS) if _f <= TARGET else R1) / R0 - 1)) / FPS)
SPECKS = [(rnd(i * 3 + 2) * 1080, rnd(i * 3 + 4) * 1920, 0.7 + rnd(i * 3 + 6) * 1.7, rnd(i * 7 + 9)) for i in range(110)]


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
    v1 = TARGET / FPS + 0.1                           # "Go again!" as soon as 777 has gone
    room = FRAMES / FPS - 0.02 - v1                   # the voice comes out a few ms different on each machine:
    if lens[1] > room:                                # a last line that runs long is cut at the loop, never a crash
        np.save(f"{OUT}/vo_1.npy", np.load(f"{OUT}/vo_1.npy")[: int(room * SR)])
        lens[1] = room
    if v0 + lens[0] > TARGET / FPS - 0.3:
        print("note: the rule ends only %.2fs before 777" % (TARGET / FPS - v0 - lens[0]))
    json.dump(dict(vo=lens, at=[v0, v1]), open(f"{OUT}/timeline.json", "w"))
    print("total %.2fs (%d frames)" % (FRAMES / FPS, FRAMES), [round(x, 2) for x in lens],
          "line 0 ends %.2fs (speeds up at %.2fs), 777 at %.2fs (frame %d), line 1 at %.2fs to %.2fs"
          % (v0 + lens[0], SLOW, TARGET / FPS, TARGET, v1, v1 + lens[1]))


# ---------- drawing ----------
def mix3(h):
    """Background colour for heat h: calm teal, then amber, then red."""
    a, b, c = (0.03, 0.14, 0.12), (0.17, 0.085, 0.03), (0.2, 0.04, 0.07)
    u, v, k = (a, b, h * 2) if h < 0.5 else (b, c, h * 2 - 1)
    return tuple(u[i] + (v[i] - u[i]) * k for i in range(3))


def backdrop(ctx, f, t, boss, v, heat):
    top = mix3(heat)
    g = cairo.LinearGradient(0, 0, 0, R.H)
    g.add_color_stop_rgb(0.0, *top)
    g.add_color_stop_rgb(0.5, *(0.5 * x + 0.02 for x in top))
    g.add_color_stop_rgb(1.0, 0.04, 0.04, 0.055)
    ctx.set_source(g)
    ctx.paint()
    off = DRIFT[min(f, len(DRIFT) - 1)]
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for x, y, r, ph in SPECKS:
        depth = 0.35 + r / 2.4
        yy = (y + off * depth) % R.H
        a = (0.35 + 0.45 * (0.5 + 0.5 * math.sin(t * 3.1 + ph * 2 * PI))) * (0.6 + 0.4 * depth)
        streak = 0.0 if boss else (v - 1) * 6 * depth  # on the 777 frame time stops: the lines are specks again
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


def rrect(ctx, x0, y0, x1, y1, r):
    ctx.new_path()
    ctx.arc(x1 - r, y0 + r, r, -PI / 2, 0)
    ctx.arc(x1 - r, y1 - r, r, 0, PI / 2)
    ctx.arc(x0 + r, y1 - r, r, PI / 2, PI)
    ctx.arc(x0 + r, y0 + r, r, PI, 1.5 * PI)
    ctx.close_path()


def machine(ctx, f, boss):
    """The slot machine: lever, red body, a sign with chasing bulbs, the reel panel and a read-out under it."""
    pull = 1 - R.ease(f / 8) if f < 8 else 0.0        # the lever is pulled on frame 0 and springs back
    bx, by = 1012, 662 + 150 * pull
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.new_path()
    ctx.move_to(978, 812); ctx.line_to(bx, by)
    R.rgb(ctx, R.INK); ctx.set_line_width(26); ctx.stroke_preserve()
    R.rgb(ctx, (200, 204, 212)); ctx.set_line_width(12); ctx.stroke()
    ctx.new_path(); ctx.arc(bx, by, 30, 0, 2 * PI)
    R.rgb(ctx, R.INK); ctx.set_line_width(14); ctx.stroke_preserve()
    R.rgb(ctx, R.ACC); ctx.fill()
    ctx.new_path(); ctx.arc(bx - 9, by - 10, 8, 0, 2 * PI)
    R.rgb(ctx, (255, 255, 255), 0.7); ctx.fill()
    rrect(ctx, 110, 578, 970, 1052, 44)               # the body, with the mascot's sticker outline
    R.rgb(ctx, R.STK); ctx.set_line_width(30); ctx.stroke_preserve()
    R.rgb(ctx, R.INK); ctx.set_line_width(14); ctx.stroke_preserve()
    g = cairo.LinearGradient(0, 578, 0, 1052)
    g.add_color_stop_rgb(0, 0.86, 0.17, 0.15)
    g.add_color_stop_rgb(1, 0.58, 0.09, 0.12)
    ctx.set_source(g)
    ctx.fill()
    for y0, y1 in ((592, 648), (658, 946), (958, 1038)):   # the sign, the reel panel, the read-out
        rrect(ctx, 150, y0, 930, y1, 18)
        R.rgb(ctx, R.INK); ctx.fill()
    rrect(ctx, 150, 658, 930, 946, 18)
    R.rgb(ctx, GOLD); ctx.set_line_width(6); ctx.stroke()
    for side in (0, 1):                               # bulbs chasing along the sign; all lit on the jackpot
        for i in range(5):
            x = 180 + i * 36 if side == 0 else 900 - i * 36
            lit = boss or (i + f // 3) % 3 == 0
            if lit:
                K.glow(ctx, x, 620, 30, BULB, 0.6)
            ctx.new_path(); ctx.arc(x, 620, 10, 0, 2 * PI)
            R.rgb(ctx, BULB if lit else (112, 86, 32)); ctx.fill()
    for sx, x in ((1, 150), (-1, 930)):               # arrows marking the line
        ctx.new_path()
        ctx.move_to(x - sx * 4, PAY_Y - 20); ctx.line_to(x + sx * 18, PAY_Y); ctx.line_to(x - sx * 4, PAY_Y + 20)
        ctx.close_path()
        R.rgb(ctx, GOLD); ctx.fill()


def confetti(ctx):
    """The jackpot frame: confetti and sparkles round the machine. No coins: this is a game, not a payout."""
    for i in range(70):
        x, y = 30 + rnd(i * 5 + 1) * 1020, 520 + rnd(i * 5 + 2) * 960
        if 96 < x < 984 and 564 < y < 1066:           # nothing over the machine itself
            continue
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(rnd(i * 5 + 3) * PI)
        R.rgb(ctx, (GOLD, R.WHITE, R.ACC, BULB)[i % 4])
        ctx.rectangle(-13, -6, 26, 12)
        ctx.fill()
        ctx.restore()
    for i in range(8):
        x = (58, 1022)[i % 2]
        R.sparkle(ctx, x, 600 + i * 58, 18 + 6 * (i % 3))


def reel(digit, moving, boss):
    """One window: the digit on the line, its neighbours peeking in above and below, a smear if it is turning."""
    if not _SHADE:                                    # the curve of the drum: darker towards top and bottom
        a = np.zeros((REEL_H, REEL_W, 4), np.uint8)
        a[..., 3] = ((np.abs(np.linspace(-1, 1, REEL_H)) ** 2.2) * 150).astype(np.uint8)[:, None]
        _SHADE.append(Image.fromarray(a))
    strip = Image.new("RGBA", (REEL_W, REEL_H), (38, 26, 8, 255) if boss else CREAM + (255,))
    lay = Image.new("RGBA", (REEL_W, REEL_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f = R.F(R.ANTON, 200)

    def put(n, cy, alpha, main):
        ch = str(n % 10)
        col = (GOLD if main else (120, 96, 40)) if boss else SEVEN if ch == "7" else R.INK
        bb = d.textbbox((0, 0), ch, font=f)
        d.text(((REEL_W - (bb[2] - bb[0])) / 2 - bb[0], cy - (bb[1] + bb[3]) / 2), ch, font=f, fill=col + (alpha,))

    cy = PAY_Y - REEL_Y
    if moving:                                        # turning: ghosts trail above it
        put(digit, cy - 68, 50, True)
        put(digit, cy - 34, 100, True)
    put(digit + 1, cy - 196, 255, False)
    put(digit - 1, cy + 196, 255, False)
    put(digit, cy, 255, True)
    return Image.alpha_composite(Image.alpha_composite(strip, lay), _SHADE[0]).convert("RGB")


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
    a, b = "777 JACKPOT  ", "·  REACTION TEST"
    wa, wb = d.textlength(a, font=f), d.textlength(b, font=f)
    w = wa + wb + 60
    d.rounded_rectangle([(R.W - w) / 2, y, (R.W + w) / 2, y + 62], 31, fill=R.TRACK)
    bb = d.textbbox((0, 0), a.strip(), font=f)
    ty = y + 31 - (bb[1] + bb[3]) / 2
    d.text(((R.W - wa - wb) / 2, ty), a, font=f, fill=R.WHITE)
    d.text(((R.W - wa - wb) / 2 + wa, ty), b, font=f, fill=GOLD)


def verdict(k):
    """What a pause is worth, k frames after the 777 frame (negative: before it)."""
    if k == 0:
        return "RANK: GOD TIER", GOLD
    if abs(k) <= NEAR:                                # a near miss says exactly how near
        return "%d FRAME%s %s!" % (abs(k), "" if abs(k) == 1 else "S", "EARLY" if k < 0 else "LATE"), ORANGE
    return ("TOO EARLY", R.WHITE) if k < 0 else ("TOO LATE", GREY)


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
    k = f - TARGET                                    # frames since the 777 frame
    val = COUNT[f]
    boss, late = k == 0, k > 0
    r = R1 if late else rate(t)
    v = r / R0                                        # how many times faster than the start
    heat = min(1.0, (v - 1) / (R1 / R0 - 1))
    near = max(0.0, 1 - abs(k) / 45)
    slow = f < SLOW_F
    line = "IT SPEEDS UP"
    surf, ctx = R.frame()
    backdrop(ctx, f, t, boss, v, heat)
    if boss:
        R.rgb(ctx, GOLD, 0.16)
        ctx.paint()
        burst(ctx, 540, 802)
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
    machine(ctx, f, boss)
    if boss:
        confetti(ctx)
    pz, eff = pose(f, t, heat)
    R.place(ctx, FLOOR, SC, 0)
    L.draw_char(ctx, pz, eff, t)
    if boss:
        K.crown_on_head(ctx, pz)
    ctx.restore()
    if slow and int(t * 3) % 2 == 0:                  # blinking warning signs either side of the line
        lw = _D.textlength(line, font=R.F(R.ANTON, 68))
        for sx in (-1, 1):
            warn(ctx, 540 + sx * (lw / 2 + 50), 520, 52)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill2(d, 100)
    if boss:                                          # the one frame: it pays out
        R.box_text(d, 196, 124, "JACKPOT!", R.ANTON, 150, GOLD, 960)
        d.rectangle([110, 330, 970, 474], fill=GOLD)
        R.box_text(d, 330, 144, "YOU PAUSED ON 777", R.ANTON, 112, R.BG, 820)
    elif f < MISS:                                    # the promise is on screen from the first frame
        R.box_text(d, 196, 124, "CAN YOU HIT 777?", R.ANTON, 124, R.WHITE, 960)
        d.rectangle([110, 330, 970, 474], fill=R.ACC)
        R.box_text(d, 330, 144, "1 FRAME = JACKPOT", R.ANTON, 112, R.BG, 820)
    else:
        R.box_text(d, 196, 124, "TOO SLOW?", R.ANTON, 124, R.WHITE, 960)
        d.rectangle([110, 330, 970, 474], fill=R.WHITE)
        R.box_text(d, 330, 144, "GO AGAIN", R.ANTON, 112, R.BG, 820)
    if slow:
        R.box_text(d, 484, 72, line, R.ANTON, 68, GOLD, 900)
    else:                                             # how fast it is going right now
        sf = R.F(R.ANTON, 70 + int(round(8 * math.sin(t * 2 * PI * 3) ** 2)))
        word = "%.1fX SPEED" % v
        bb = d.textbbox((0, 0), word, font=sf)
        d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0] + (0 if boss else R.shake(t + 3.3, 1 + 3 * heat)),
                520 - (bb[1] + bb[3]) / 2), word, font=sf, fill=GOLD if boss else R.ACC)
    R.box_text(d, 592, 56, "JACKPOT", R.ANTON, 50, GOLD if boss else (150, 118, 44), 400)
    now, was = "%03d" % val, "%03d" % COUNT[f - 1]    # frame 0 follows the last frame: the loop spins it back to 000
    for i in range(3):                                # a reel smears while it is turning; the first frames all spin
        im.paste(reel(int(now[i]), not boss and (f < 6 or now[i] != was[i]), boss), (REEL_X[i], REEL_Y))
    word, vcol = verdict(k)
    R.box_text(d, 958, 80, word, R.ANTON, 64, vcol, 740)
    bx0, bx1, by = 160, 920, 1082                     # the lane: a dot running towards a gold mark
    span = GOAL / 0.78
    x = bx0 + (bx1 - bx0) * min(1.0, val / span)
    gx = bx0 + (bx1 - bx0) * 0.78
    d.rounded_rectangle([bx0, by, bx1, by + 22], 11, fill=R.TRACK)
    d.rounded_rectangle([bx0, by, max(bx0 + 22, x), by + 22], 11, fill=GOLD if boss else GREY if late else R.ACC)
    d.rounded_rectangle([gx - 8, by - 14, gx + 8, by + 36], 6, fill=GOLD)
    d.ellipse([x - 20, by - 9, x + 20, by + 31], fill=GOLD if boss else R.WHITE, outline=R.BG, width=5)
    if boss:
        R.ctext(d, 1486, "JACKPOT! YOU HIT 777", R.ANTON, 64, GOLD, maxw=820)
        R.ctext(d, 1564, "Screenshot it. You beat the game.", R.POP, 40, R.WHITE, maxw=820)
    else:
        R.ctext(d, 1486, "TAP THE SCREEN TO PAUSE", R.ANTON, 64, R.WHITE, maxw=820)
        R.ctext(d, 1564, "You vs your mate: closest to 777 wins.", R.POP, 40, GOLD, maxw=820)
    return im


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    T = TARGET / FPS
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    b, t0 = 0, 0.0
    while t0 < T - 1e-6:                               # a pulse that doubles up as 777 gets closer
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
    last = 0
    for f in range(1, TARGET):                         # ticks that climb as it counts: every 10, then every 50
        step = 10 if f < SLOW_F else 50
        if COUNT[f] // step != last // step:
            M.put(sfx, K.blip(M.hz(10 + 12 * COUNT[f] / GOAL)) * 2.2, f / FPS, 1.0)
        last = COUNT[f]
    M.put(sfx, M.whoosh(0.35), SLOW - 0.12, 0.8)       # it speeds up
    M.put(music, M.riser(T - SLOW), SLOW, 1.0)
    M.put(sfx, M.impact(), 0.0, 1.0)                   # the opening hit: this is what the loop lands on
    M.put(music, M.k808(M.hz(-33), 0.5), 0.0, 1.0)
    M.put(music, M.clap(), 0.0, 0.9)
    for q in range(2):                                 # two alarm beeps before the voice
        tb = M.tv(0.085)
        M.put(sfx, np.sign(np.sin(2 * np.pi * 1568 * tb)) * np.minimum(1, tb * 900) * np.exp(-tb * 16) * 0.3, 0.03 + q * 0.13, 1.0)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.5)
    M.put(sfx, M.impact(), T, 1.0)                     # exactly 777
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
    out = f"{OUT}/slot777.wav"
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
    print("done", FINAL, "%.2fs" % total, "777 frame", TARGET)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "info":
        print("777 frame", TARGET, "at %.2fs" % (TARGET / FPS), "| frames", FRAMES, "= %.2fs" % (FRAMES / FPS))
        print("first second:", COUNT[:31:5], "| at the speed-up:", COUNT[SLOW_F], "| around 777:", COUNT[TARGET - 6:TARGET + 7],
              "| last frames:", COUNT[-3:])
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
