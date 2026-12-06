"""REACTION RANK CHECK, PART 9: THE DUEL. You vs your mate: two timers, both must be paused at exactly 7.77.
ORANGE (you) starts first, BLUE (your mate) half a second later, same speed-up as Part 2 (normal speed to 5.00,
then faster and faster). Each timer holds 7.77 for 3 frames: those are its only crown frames.
1080x1920, 30 fps.  usage: duel.py info | vo | stills | render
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
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_duel"))
FINAL = os.path.join(OUT, "part9-duel.mp4")
SR = M.SR
FPS = R.FPS
PI = math.pi
GOAL = 777                   # the reading that wins, in hundredths
RAMP = 5.0                   # each clock runs at normal speed until it reads 5.00
ACC, VMAX = 1.2, 3.4         # then gains 1.2x per second, up to 3.4x (exactly Part 2)
OFFSET = 15                  # blue starts this many frames after orange
HOLD = 3                     # frames that show 7.77 (the crown window)
SERIES, PART = "REACTION RANK CHECK", "PART 9"
LADDER = P1.LADDER
NR = len(LADDER)
OR = (255, 150, 56)          # the mascot's own orange
BL = (56, 150, 255)          # the same colour with red and blue swapped
GOLD = K.GOLD
LINES = ["Part nine. You versus your mate. Pause at exactly seven seventy-seven.",
         "You're orange. Your mate's blue.",
         "Too slow? Watch again.",
         "Comment orange or blue, and your time. Loser does ten push-ups."]
SPEEDS = [1.3, 1.3, 1.3, 1.3]
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


# ---------- the clocks ----------
def speed(t):
    return 1.0 if t <= RAMP else min(1 + ACC * (t - RAMP), VMAX)


def _reading(t):
    if t <= RAMP:
        return t
    x, cap = t - RAMP, (VMAX - 1) / ACC
    if x <= cap:
        return RAMP + x + ACC * x * x / 2
    return RAMP + cap + ACC * cap * cap / 2 + VMAX * (x - cap)


def _table(start, n=460):
    """What one clock shows on every frame. Nudged so it lands on 7.77 exactly, then holds it for HOLD frames."""
    cont = [_reading(max(0.0, (f - start) / FPS)) for f in range(n)]
    hit = min(range(n), key=lambda f: abs(cont[f] - GOAL / 100))
    delta, r0 = GOAL / 100 - cont[hit], start + round(RAMP * FPS)
    vals = [round((c + delta * min(1.0, max(0.0, (f - r0) / (hit - r0)))) * 100) for f, c in enumerate(cont)]
    vals = (vals[:hit] + [GOAL] * HOLD + vals[hit + 1:])[:n]
    assert vals[hit:hit + HOLD] == [GOAL] * HOLD and vals.count(GOAL) == HOLD
    assert all(b >= a for a, b in zip(vals, vals[1:]))
    assert all(b > a for a, b in zip(vals[start:hit], vals[start + 1:hit + 1]))
    assert all(b > a for a, b in zip(vals[hit + HOLD - 1:], vals[hit + HOLD:]))
    return vals, hit


CLK_O, HIT_O = _table(0)
CLK_B, HIT_B = _table(OFFSET)
SIDES = [dict(key="O", name="YOU", word="ORANGE", col=OR, clk=CLK_O, hit=HIT_O, start=0, cx=285, x0=40, x1=530),
         dict(key="B", name="YOUR MATE", word="BLUE", col=BL, clk=CLK_B, hit=HIT_B, start=OFFSET, cx=795, x0=550,
              x1=1040)]
MISS = HIT_B + HOLD + 10     # "too slow?"
STOP = HIT_B + 42            # the clock scene ends here
PY0, PY1 = 584, 1450         # panel top / bottom
FLOOR = 1424                 # where the two lifters stand
CSCALE = 0.56


def dist(sd, f):
    h = sd["hit"]
    if f < h:
        return h - f
    return max(0, f - (h + HOLD - 1))


def tier(sd, f):
    d = dist(sd, f)
    best = 0
    for i, (_, _, lim) in enumerate(LADDER):
        if d <= lim:
            best = i
    return best


def side_t(sd, f):
    return max(0.0, (f - sd["start"]) / FPS)


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


# ---------- voice ----------
def _trim(s):
    s = np.asarray(s, dtype=np.float64)
    idx = np.where(np.abs(s) > 0.02)[0]
    return s[max(0, idx[0] - 300): idx[-1] + 900]


def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    lens = []
    for i, line in enumerate(LINES):
        s, sr = k.create(line, voice=M.VOICE, speed=SPEEDS[i], lang="en-gb")
        s = resample_poly(_trim(s), SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(f"{OUT}/vo_{i}.npy", s)
        lens.append(len(s) / SR)
    To, Tm, Ts = HIT_O / FPS, MISS / FPS, STOP / FPS
    v0 = 0.05
    v1 = v0 + lens[0] + 0.12
    v2 = Tm + 0.08
    v3 = max(Ts + 0.1, v2 + lens[2] + 0.12)
    end = math.ceil((v3 - Ts + lens[3] + 0.6) * 10) / 10
    json.dump(dict(vo=lens, at=[v0, v1, v2, v3], end=end), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % (Ts + end), [round(x, 2) for x in lens],
          "line 1 ends %.2fs, orange crown %.2fs, blue crown %.2fs" % (v1 + lens[1], To, HIT_B / FPS))
    if v1 + lens[1] > To - 0.3:
        print("NOTE: line 1 runs too close to the orange crown")


# ---------- drawing ----------
def rrect(ctx, x, y, w, h, r):
    ctx.new_path()
    ctx.arc(x + w - r, y + r, r, -PI / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, PI / 2)
    ctx.arc(x + r, y + h - r, r, PI / 2, PI)
    ctx.arc(x + r, y + r, r, PI, 1.5 * PI)
    ctx.close_path()


def digits(d, y_bottom, txt, size, col, cx, ox=0.0, oy=0.0):
    f = R.F(R.ANTON, size)
    cw = max(d.textlength(c, font=f) for c in "0123456789")
    dw = d.textlength(".", font=f) + size * 0.04
    widths = [dw if c == "." else cw for c in txt]
    x = cx - sum(widths) / 2 + ox
    for c, w in zip(txt, widths):
        bb = d.textbbox((0, 0), c, font=f)
        d.text((x + (w - (bb[2] - bb[0])) / 2 - bb[0], y_bottom - bb[3] + oy), c, font=f, fill=col)
        x += w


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


def multicolor(d, y_mid, parts, font):
    """Centred line made of (text, colour) parts."""
    ws = [d.textlength(t, font=font) for t, _ in parts]
    x = (R.W - sum(ws)) / 2
    bb = d.textbbox((0, 0), "".join(t for t, _ in parts), font=font)
    for (t, c), w in zip(parts, ws):
        d.text((x, y_mid - (bb[1] + bb[3]) / 2), t, font=font, fill=c)
        x += w


def pose(sd, f, t):
    """Same moods as Part 2, per player; the two face each other."""
    h, st = sd["hit"], sd["start"]
    face = 0.55 if sd["key"] == "O" else -0.55
    if h <= f < h + HOLD:                             # the crown frames: flexing
        pz, _ = S.flex(t)
        return pz, 0.0
    if f >= h + HOLD:                                 # just missed it: hands on head
        pz = S.stand([(-150, -400), (-78, -470)], [(150, -400), (78, -470)], look=(face * 0.4, 0.6))
        return pz, 0.9
    st_ = side_t(sd, f)
    v = speed(st_)
    heat = min(1.0, (v - 1) / 1.9)
    if st_ <= RAMP:                                   # normal speed: relaxed, bobbing
        b = R.rep(t + (0.37 if sd["key"] == "B" else 0), 1.0) * 5
        pz = S.stand([(-96, -262), (-104, -178)], [(96, -262), (104, -178)], bob=-b, look=(face, 0.2))
        return pz, 0.1
    j = R.shake(t + (1.7 if sd["key"] == "B" else 0), 2 + 7 * heat)
    pz = S.stand([(-140 + j, -290), (-82 + j, -360)], [(140 + j, -290), (82 + j, -360)], bob=j, look=(face, 0.1))
    return pz, 0.3 + 0.6 * heat


def lifter(ctx, sd, pz, eff, t, floor_y, scale, crown, clip=True):
    """The mascot for one side. Blue is the same drawing with red and blue swapped."""
    xo = (sd["cx"] - 540) / scale
    if sd["key"] == "O":
        ctx.save()
        if clip:
            rrect(ctx, sd["x0"], PY0, sd["x1"] - sd["x0"], PY1 - PY0, 36); ctx.clip()
        R.place(ctx, floor_y, scale, xo)
        L.draw_char(ctx, pz, eff, t)
        if crown:
            K.crown_on_head(ctx, pz)
        ctx.restore()
        ctx.restore()
        return
    tmp = cairo.ImageSurface(cairo.FORMAT_ARGB32, R.W, R.H)
    c2 = cairo.Context(tmp)
    if clip:
        rrect(c2, sd["x0"], PY0, sd["x1"] - sd["x0"], PY1 - PY0, 36); c2.clip()
    R.place(c2, floor_y, scale, xo)
    L.draw_char(c2, pz, eff, t)
    c2.restore()
    tmp.flush()
    a = np.ndarray((R.H, R.W, 4), np.uint8, buffer=tmp.get_data())
    sub = a[:, sd["x0"] - 120 if not clip else sd["x0"]: R.W]
    ch_b, ch_r = sub[..., 0], sub[..., 2]             # memory order is B, G, R (premultiplied)
    m = ch_r > ch_b                                   # only warm pixels (skin, headband stripe) flip to blue;
    keep = ch_b[m].copy()                             # his light-blue sweat and the greys stay as they are
    ch_b[m] = ch_r[m]
    ch_r[m] = keep
    tmp.mark_dirty()
    ctx.set_source_surface(tmp, 0, 0)
    ctx.paint()
    if crown:
        ctx.save()
        R.place(ctx, floor_y, scale, xo)
        K.crown_on_head(ctx, pz)
        ctx.restore()


def clock_scene(f, t):
    surf, ctx = R.frame()
    if 1 <= f < 6:                                    # a pop of light after the first frame (frame 0 stays clean)
        R.rgb(ctx, (255, 255, 255), 0.25 * (1 - (f - 1) / 5))
        ctx.paint()
    state = []
    for sd in SIDES:
        i = tier(sd, f)
        boss = sd["hit"] <= f < sd["hit"] + HOLD
        st_ = side_t(sd, f)
        v = speed(st_)
        heat = min(1.0, (v - 1) / 1.9)
        near = max(0.0, 1 - dist(sd, f) / 90)
        state.append(dict(i=i, boss=boss, v=v, heat=heat, near=near))
        x0, x1, cx = sd["x0"], sd["x1"], sd["cx"]
        name, col, _ = LADDER[i]
        rrect(ctx, x0, PY0, x1 - x0, PY1 - PY0, 36)
        R.rgb(ctx, GOLD if boss else sd["col"], 0.2 if boss else 0.07)
        ctx.fill_preserve()
        R.rgb(ctx, GOLD if boss else sd["col"], 1.0 if boss else 0.55)
        ctx.set_line_width(7 if boss else 4)
        ctx.stroke()
        ctx.save()
        rrect(ctx, x0, PY0, x1 - x0, PY1 - PY0, 36); ctx.clip()
        rf = sd["start"] + round(RAMP * FPS)
        if 0 <= f - rf < 6:                           # a kick of colour the moment this clock speeds up
            R.rgb(ctx, sd["col"], 0.32 * (1 - (f - rf) / 6)); ctx.paint()
        if heat > 0 and not boss:
            K.glow(ctx, cx, 760, 420, R.ACC, 0.16 * heat * (0.8 + 0.2 * math.sin(t * 2 * PI * 3)))
        K.glow(ctx, cx, 760, 230 + 120 * near, col, 0.08 + 0.22 * near)
        if boss:
            ctx.save()
            ctx.translate(cx - 540 * 0.5, 0)
            ctx.scale(0.5, 1.0)
            K.flames(ctx, t, base=FLOOR + 30)
            ctx.restore()
        ctx.restore()
        fnt = R.fit(_D, name, R.ANTON, 66, 300)
        tw = _D.textlength(name, font=fnt)
        br, cy = 31, 968
        bx = cx - (2 * br + 18 + tw) / 2
        K.badge(ctx, bx + br, cy, br, col, i == NR - 1)
        sd["_rank"] = (name, col, fnt, bx, br, cy)
    for sd, s_ in zip(SIDES, state):
        pz, eff = pose(sd, f, t)
        lifter(ctx, sd, pz, eff, t, FLOOR, CSCALE, s_["boss"])
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill2(d, 100)
    if f < MISS:
        R.ctext(d, 186, "PAUSE AT", R.ANTON, 120, R.WHITE)
        d.rectangle([110, 330, 970, 474], fill=R.ACC)
        R.box_text(d, 330, 144, "EXACTLY 7.77", R.ANTON, 125, R.BG, 820)
    else:
        R.ctext(d, 186, "TOO SLOW?", R.ANTON, 120, R.WHITE)
        d.rectangle([110, 330, 970, 474], fill=R.WHITE)
        R.box_text(d, 330, 144, "GO AGAIN", R.ANTON, 125, R.BG, 820)
    multicolor(d, 528, [("YOU", OR), ("  vs  ", R.WHITE), ("YOUR MATE", BL)], R.F(R.ANTON, 74))
    for sd, s_ in zip(SIDES, state):
        x0, x1, cx = sd["x0"], sd["x1"], sd["cx"]
        lf = R.F(R.ANTON, 52)
        lb = d.textbbox((0, 0), sd["name"], font=lf)
        d.text((x0 + 30 - lb[0], 640 - (lb[1] + lb[3]) / 2), sd["name"], font=lf, fill=GOLD if s_["boss"] else sd["col"])
        sf = R.F(R.ANTON, 46)
        stxt = "%.1fX" % s_["v"]
        k = min(1.0, (s_["v"] - 1) / (VMAX - 1))
        scol = GOLD if s_["boss"] else tuple(int(a + (b - a) * k) for a, b in zip(R.DIM, R.ACC))
        sb = d.textbbox((0, 0), stxt, font=sf)
        d.text((x1 - 30 - sb[2], 640 - (sb[1] + sb[3]) / 2), stxt, font=sf, fill=scol)
        amp = 0.0 if s_["boss"] else max(0.0, min(4.0, (s_["v"] - 1.3) * 2.2))
        digits(d, 872, "%02d.%02d" % divmod(sd["clk"][f], 100), 196, GOLD if s_["boss"] else R.WHITE, cx,
               R.shake(t + (5.0 if sd["key"] == "B" else 0), amp), R.shake(t + 9.1, amp))
        lab = R.F(R.POP, 24)
        lw = d.textlength("IF YOU PAUSE NOW", font=lab)
        d.text((cx - lw / 2, 892), "IF YOU PAUSE NOW", font=lab, fill=R.DIM)
        name, col, fnt, bx, br, cy = sd["_rank"]
        nb = d.textbbox((0, 0), name, font=fnt)
        d.text((bx + 2 * br + 18 - nb[0], cy - (nb[1] + nb[3]) / 2), name, font=fnt, fill=col)
        w, gap = 46, 6
        lx = cx - (NR * w + (NR - 1) * gap) / 2
        for j in range(NR):
            d.rounded_rectangle([lx + j * (w + gap), 1020, lx + j * (w + gap) + w, 1038], 8,
                                fill=LADDER[j][1] if j <= s_["i"] else R.TRACK)
    bo = [s_["boss"] for s_ in state]
    if any(bo):
        sd = SIDES[bo.index(True)]
        R.ctext(d, 1486, "%s GETS THE CROWN" % sd["word"], R.ANTON, 64, GOLD)
        R.ctext(d, 1564, "Screenshot it. Comment %s 7.77." % sd["word"], R.POP, 40, R.WHITE)
    else:
        R.ctext(d, 1486, "HOLD THE SCREEN TO PAUSE", R.ANTON, 64, R.WHITE)
        R.ctext(d, 1564, "Closest to 7.77 wins. Loser does 10 push-ups.", R.POP, 40, GOLD)
    return im


def end_scene(tl, te, t):
    v = tl["vo"][3]
    surf, ctx = R.frame()
    K.glow(ctx, 330, 1200, 420, OR, 0.12)
    K.glow(ctx, 750, 1200, 420, BL, 0.12)
    for sd, ph in zip(SIDES, (0.0, 0.35)):
        p = R.rep(t + ph, 0.8) * 10
        face = 0.6 if sd["key"] == "O" else -0.6
        pz = S.stand([(-165, -362 - p), (-150, -450 - p)], [(165, -362 - p), (150, -450 - p)], bob=-p * 0.3,
                     look=(face, 0.1))
        sd2 = dict(sd, cx=330 if sd["key"] == "O" else 750)
        lifter(ctx, sd2, pz, 0.3, t, 1440, 0.8, False, clip=False)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill2(d, 100)
    R.ctext(d, 200 + (1 - R.ease(min(1.0, te / 0.2))) * 90, "COMMENT", R.ANTON, 190, R.WHITE)
    if te > 0.2:
        k = R.ease(min(1.0, (te - 0.2) / 0.2))
        for (bx0, bx1), word, fill, txt in (((90, 500), "ORANGE", OR, R.BG), ((580, 990), "BLUE", BL, R.WHITE)):
            mid = (bx0 + bx1) / 2
            hw = (bx1 - bx0) / 2 * k
            d.rounded_rectangle([mid - hw, 460, mid + hw, 640], 26, fill=fill)
            if k > 0.6:
                f = R.F(R.ANTON, 120)
                bb = d.textbbox((0, 0), word, font=f)
                d.text((mid - (bb[0] + bb[2]) / 2, 550 - (bb[1] + bb[3]) / 2), word, font=f, fill=txt)
        if k > 0.6:
            f = R.F(R.ANTON, 64)
            bb = d.textbbox((0, 0), "or", font=f)
            d.text((540 - (bb[0] + bb[2]) / 2, 550 - (bb[1] + bb[3]) / 2), "or", font=f, fill=R.WHITE)
    if te > 0.1 + v * 0.3:
        R.ctext(d, 694, "+ your time", R.POP, 62, R.WHITE)
    if te > 0.1 + v * 0.62:
        R.ctext(d, 776, "Loser does 10 push-ups", R.POP, 56, GOLD)
    if te > 0.35:
        d.rounded_rectangle([290, 1478, 790, 1562], 20, fill=R.ACC)
        R.box_text(d, 1478, 84, "WHO WON?", R.ANTON, 62, R.BG, 460)
    return im


def draw(tl, f):
    t = f / FPS
    if f <= STOP:
        return clock_scene(f, t)
    return end_scene(tl, (f - STOP) / FPS, t)


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    To, Tb, Tm, Ts = HIT_O / FPS, HIT_B / FPS, MISS / FPS, STOP / FPS
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    b, t0 = 0, 0.0
    while t0 < Tb - 1e-6:                              # a pulse that doubles up as the crowns get closer
        rem = To - t0 if t0 < To else 0.3
        k = min(1.0, t0 / To)
        M.put(music, M.k808(M.hz(-33), 0.3), t0, 0.45 + 0.55 * k)
        M.put(music, M.hat(), t0, 0.8)
        if rem > 1.6:
            M.put(music, M.pluck(M.hz(3 + melody[b % 8])), t0, 0.45)
            M.put(music, M.pluck(M.hz(3 + melody[(b + 4) % 8])), t0 + 0.5, 0.3)
            M.put(music, M.hat(), t0 + 0.5, 0.5)
        t0 += 1.0 if rem > 1.5 else 0.5 if rem > 0.95 else 0.25 if rem > 0.45 else 0.125
        b += 1
    for sd, base in zip(SIDES, (10, 5)):               # each clock ticks on its whole seconds, blue a bit lower
        s = 1
        for f in range(STOP + 1):
            while sd["clk"][f] >= s * 100:
                M.put(sfx, K.blip(M.hz(base + min(s, 14))) * 2.5, f / FPS, 1.0)
                s += 1
    for sd in SIDES:
        rt = sd["start"] / FPS + RAMP
        M.put(sfx, M.whoosh(0.35), rt - 0.12, 0.7)
    M.put(music, M.riser(Tb - RAMP), RAMP, 0.9)
    M.put(sfx, M.impact(), 0.0, 0.6)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    for T_, note in ((To, 15), (Tb, 10)):              # exactly 7.77, once per player
        M.put(sfx, M.impact(), T_, 0.9)
        M.put(sfx, M.ding(M.hz(note)), T_, 0.8)
        M.put(sfx, M.sparkle(M.hz(note)), T_ + 0.05, 0.6)
    for j in range(3):                                 # sad notes: too slow
        M.put(sfx, K.chirp(M.hz(-2 - 3 * j), M.hz(-7 - 3 * j), 0.22) * 1.3, Tm - 0.05 + j * 0.16, 1.0)
    M.put(sfx, M.impact(), Ts, 0.7)
    roots, beat, bb = [-33, -36, -31, -29], 0.45, 0
    while Ts + bb * beat < total:                      # groove for the ending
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
    mix = music * 0.5 * duck + sfx * 0.6 * (1 - 0.3 * np.clip(env * 3, 0, 1)) + vo
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.2)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{OUT}/part9.wav"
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
    print("done", FINAL, "%.1fs" % total, "crown frames", HIT_O, HIT_B)


def info():
    for sd in SIDES:
        h = sd["hit"]
        print(sd["word"], "crown frames %d-%d (%.2fs)" % (h, h + HOLD - 1, h / FPS),
              "readings around it:", ["%.2f" % (c / 100) for c in sd["clk"][h - 4: h + HOLD + 4]],
              "speed %.2fx" % speed(side_t(sd, h)))
    print("miss", MISS, "stop", STOP)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "info":
        info()
    elif mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        fr = [0, 60, 152, 175, HIT_O - 1, HIT_O, HIT_O + 3, HIT_B - 2, HIT_B, HIT_B + 4, MISS + 3,
              STOP + 12, STOP + 45, STOP + round(tl["end"] * FPS)]
        tiles = [draw(tl, f) for f in fr]
        tw, th = 216, 384
        s = Image.new("RGB", (tw * 7, th * 2), (60, 60, 60))
        for k_, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k_ % 7) * tw + 2, (k_ // 7) * th + 2))
        s.save(f"{OUT}/sheet.png")
        for nm, fi in (("first", 0), ("fast", HIT_O - 6), ("crownO", HIT_O), ("crownB", HIT_B), ("end", STOP + 45)):
            draw(tl, fi).save(f"{OUT}/{nm}.png")
    elif mode == "render":
        render()
