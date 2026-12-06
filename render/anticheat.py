"""REACTION RANK CHECK, PART 10: ANTI-CHEAT. Pause at exactly 10.00; the timer speeds up like Part 2.
Five hidden single frames: three taunts on the way ("I SEE YOU", "NO SLOW-MO", "NICE TRY") and two flanking the
crown ("CAUGHT!", "BUSTED!", rank SUSPICIOUS). You only see them if you pause or scrub onto them.
1080x1920, 30 fps.  usage: anticheat.py info | vo | stills | render
"""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw
import reels2 as R
import make3 as M
import levels as L
import ranks as K
import skit as S
import ptimer as P1

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_anticheat"))
FINAL = os.path.join(OUT, "part10-anticheat.mp4")
SR = M.SR
FPS = R.FPS
PI = math.pi
GOAL = 1000                  # 10.00, in hundredths
RAMP = 5.0                   # normal speed until 5.00
ACC, VMAX = 1.2, 3.4         # then exactly Part 2's speed-up
HOLD = 2                     # frames that show 10.00 (the crown)
SERIES, PART = "REACTION RANK CHECK", "PART 10"
LADDER = P1.LADDER
NR = len(LADDER)
GOLD = K.GOLD
SUS = (178, 102, 255)        # the joke rank
CYAN = (90, 220, 255)
LINES = ["Find all five hidden frames, and you could win a thousand pounds.",
         "It speeds up!",
         "Too slow? Watch again.",
         "Found all five? Like, follow, and comment found five. Winner picked on the fourteenth."]
PRIZE = "£1000"           # the giveaway (Instagram only)
SPEEDS = [1.08, 1.2, 1.15, 1.08]  # slower than before so every word is clear
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


# ---------- the clock ----------
def speed(t):
    return 1.0 if t <= RAMP else min(1 + ACC * (t - RAMP), VMAX)


def _reading(t):
    if t <= RAMP:
        return t
    x, cap = t - RAMP, (VMAX - 1) / ACC
    if x <= cap:
        return RAMP + x + ACC * x * x / 2
    return RAMP + cap + ACC * cap * cap / 2 + VMAX * (x - cap)


def _table(n=460):
    cont = [_reading(f / FPS) for f in range(n)]
    hit = min(range(n), key=lambda f: abs(cont[f] - GOAL / 100))
    delta, r0 = GOAL / 100 - cont[hit], round(RAMP * FPS)
    vals = [round((c + delta * min(1.0, max(0.0, (f - r0) / (hit - r0)))) * 100) for f, c in enumerate(cont)]
    vals = (vals[:hit] + [GOAL] * HOLD + vals[hit + 1:])[:n]
    assert vals[hit:hit + HOLD] == [GOAL] * HOLD and vals.count(GOAL) == HOLD
    assert all(b > a for a, b in zip(vals[:hit], vals[1:hit + 1]))
    assert all(b > a for a, b in zip(vals[hit + HOLD - 1:], vals[hit + HOLD:]))
    return vals, hit


CLK, HIT = _table()
# the five hidden frames: frame -> (number, message, colour)
HIDDEN = {47: (1, "I SEE YOU", CYAN), 98: (2, "NO SLOW-MO", CYAN), 141: (3, "NICE TRY", CYAN),
          HIT - 1: (4, "CAUGHT!", R.ACC), HIT + HOLD: (5, "BUSTED!", R.ACC)}
MISS = HIT + HOLD + 12
STOP = HIT + 40
FLOOR = 1450
CSCALE = 0.6


def dist(f):
    if f < HIT:
        return HIT - f
    return max(0, f - (HIT + HOLD - 1))


def tier(f):
    d = dist(f)
    best = 0
    for i, (_, _, lim) in enumerate(LADDER):
        if d <= lim:
            best = i
    return best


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
    T, Tm, Ts = HIT / FPS, MISS / FPS, STOP / FPS
    v0 = 0.05
    v1 = max(v0 + lens[0] + 0.15, RAMP - 0.05)
    v2 = Tm + 0.08
    v3 = max(Ts + 0.1, v2 + lens[2] + 0.12)
    end = math.ceil((v3 - Ts + lens[3] + 1.4) * 10) / 10
    json.dump(dict(vo=lens, at=[v0, v1, v2, v3], end=end), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % (Ts + end), [round(x, 2) for x in lens],
          "line 0 ends %.2fs, line 1 %.2f-%.2fs, crown %.2fs" % (v0 + lens[0], v1, v1 + lens[1], T))
    if v1 + lens[1] > T - 0.4:
        print("NOTE: line 1 runs close to the crown")


# ---------- drawing ----------
def digits(d, y_bottom, txt, size, col, cx=540, ox=0.0, oy=0.0):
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
    f = R.F(R.POP, 40)
    a, b = PRIZE + " GIVEAWAY  ", "·  " + PART
    wa, wb = d.textlength(a, font=f), d.textlength(b, font=f)
    w = wa + wb + 64
    d.rounded_rectangle([(R.W - w) / 2, y, (R.W + w) / 2, y + 66], 33, fill=R.TRACK, outline=GOLD, width=3)
    bb = d.textbbox((0, 0), a + b, font=f)
    ty = y + 33 - (bb[1] + bb[3]) / 2
    d.text(((R.W - wa - wb) / 2, ty), a, font=f, fill=GOLD)
    d.text(((R.W - wa - wb) / 2 + wa, ty), b, font=f, fill=R.WHITE)


def eyes(ctx, cx, cy, s, look):
    """A pair of cartoon eyes (the 'I'm watching you' icon)."""
    for sx in (-1, 1):
        ex = cx + sx * s * 0.62
        ctx.save()
        ctx.translate(ex, cy)
        ctx.scale(1.0, 1.25)
        ctx.new_path(); ctx.arc(0, 0, s * 0.5, 0, 2 * PI)
        R.rgb(ctx, (255, 255, 255)); ctx.fill_preserve()
        R.rgb(ctx, R.INK); ctx.set_line_width(s * 0.09); ctx.stroke()
        ctx.restore()
        ctx.new_path(); ctx.arc(ex + look * s * 0.2, cy + s * 0.05, s * 0.21, 0, 2 * PI)
        R.rgb(ctx, R.INK); ctx.fill()
        ctx.new_path(); ctx.arc(ex + look * s * 0.2 - s * 0.07, cy - s * 0.04, s * 0.06, 0, 2 * PI)
        R.rgb(ctx, (255, 255, 255)); ctx.fill()


def pose(f, t):
    if f in HIDDEN:                                   # caught you: "shh", staring straight at the viewer
        pz = S.stand([(-96, -262), (-104, -178)], [(205, -372), (262, -520)], look=(0.0, 0.0))
        return pz, 0.05
    if HIT <= f < HIT + HOLD:                         # crown: flexing
        pz, _ = S.flex(t)
        return pz, 0.0
    if f >= HIT + HOLD:                               # missed it: hands on head
        pz = S.stand([(-150, -400), (-78, -470)], [(150, -400), (78, -470)], look=(0, 0.6))
        return pz, 0.9
    st = f / FPS
    v = speed(st)
    heat = min(1.0, (v - 1) / 2.0)
    if st <= RAMP:
        b = R.rep(t, 1.0) * 5
        pz = S.stand([(-96, -262), (-104, -178)], [(96, -262), (104, -178)], bob=-b, look=(0.15 * math.sin(t * 2), 0.2))
        return pz, 0.1
    j = R.shake(t, 2 + 7 * heat)
    pz = S.stand([(-140 + j, -290), (-82 + j, -360)], [(140 + j, -290), (82 + j, -360)], bob=j, look=(0, -0.6))
    return pz, 0.3 + 0.6 * heat


def clock_scene(f, t):
    surf, ctx = R.frame()
    if 1 <= f < 6:
        R.rgb(ctx, (255, 255, 255), 0.25 * (1 - (f - 1) / 5)); ctx.paint()
    hid = HIDDEN.get(f)
    boss = HIT <= f < HIT + HOLD
    i = tier(f)
    name, col, _ = LADDER[i]
    if hid and hid[0] >= 4:
        name, col = "SUSPICIOUS", SUS
    elif hid:
        name, col = "???", SUS
    v = speed(f / FPS)
    heat = min(1.0, (v - 1) / 2.0)
    near = max(0.0, 1 - dist(f) / 90)
    if f == round(RAMP * FPS) or 0 < f - round(RAMP * FPS) < 6:
        R.rgb(ctx, R.ACC, 0.3 * (1 - (f - round(RAMP * FPS)) / 6)); ctx.paint()
    if boss:
        R.rgb(ctx, GOLD, 0.16); ctx.paint()
    if heat > 0 and not boss:
        K.glow(ctx, 540, 760, 560, R.ACC, 0.18 * heat * (0.8 + 0.2 * math.sin(t * 2 * PI * 3)))
    K.glow(ctx, 540, 760, 300 + 160 * near, SUS if hid else col, 0.08 + 0.24 * (1.0 if hid else near))
    if boss:
        K.flames(ctx, t, base=FLOOR + 30)
    if t < RAMP and not hid:                          # "I'll know" eyes either side of the warning line
        lw = _D.textlength("5 HIDDEN FRAMES. FIND THEM ALL.", font=R.F(R.ANTON, 60))
        for sx in (-1, 1):
            eyes(ctx, 540 + sx * (lw / 2 + 62), 528, 44, 0.8 * math.sin(t * 3 + sx))
    fnt = R.fit(_D, name, R.ANTON, 72, 560)
    tw = _D.textlength(name, font=fnt)
    br, cy = 34, 990
    bx = (R.W - (2 * br + 22 + tw)) / 2
    K.badge(ctx, bx + br, cy, br, col, i == NR - 1 and not hid)
    pz, eff = pose(f, t)
    R.place(ctx, FLOOR, CSCALE, 0.0)
    L.draw_char(ctx, pz, eff, t)
    if boss:
        K.crown_on_head(ctx, pz)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill2(d, 100)
    if f < MISS:
        R.ctext(d, 186, "PAUSE AT", R.ANTON, 120, R.WHITE)
        d.rectangle([110, 330, 970, 474], fill=R.ACC)
        R.box_text(d, 330, 144, "EXACTLY 10.00", R.ANTON, 125, R.BG, 820)
    else:
        R.ctext(d, 186, "TOO SLOW?", R.ANTON, 120, R.WHITE)
        d.rectangle([110, 330, 970, 474], fill=R.WHITE)
        R.box_text(d, 330, 144, "GO AGAIN", R.ANTON, 125, R.BG, 820)
    if hid:
        R.box_text(d, 498, 60, "I'M WATCHING YOU", R.ANTON, 60, SUS, 900)
    elif t < RAMP:
        R.box_text(d, 498, 60, "5 HIDDEN FRAMES. FIND THEM ALL.", R.ANTON, 60, GOLD, 900)
    else:
        scol = GOLD if boss else tuple(int(a + (b - a) * heat) for a, b in zip(GOLD, (255, 60, 40)))
        R.box_text(d, 498, 60, "%.1fX SPEED" % v, R.ANTON, 64, scol, 900)
    if hid:
        mf = R.fit(d, hid[1], R.ANTON, 220, 940)
        bb = d.textbbox((0, 0), hid[1], font=mf)
        d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0], 880 - bb[3]), hid[1], font=mf, fill=hid[2])
    else:
        amp = 0.0 if boss else max(0.0, min(5.0, (v - 1.3) * 2.6))
        digits(d, 880, "%02d.%02d" % divmod(CLK[f], 100), 300, GOLD if boss else R.WHITE, 540,
               R.shake(t + 5.0, amp), R.shake(t + 9.1, amp))
    lab = R.F(R.POP, 26)
    lw = d.textlength("IF YOU PAUSE NOW", font=lab)
    d.text(((R.W - lw) / 2, 906), "IF YOU PAUSE NOW", font=lab, fill=R.DIM)
    nb = d.textbbox((0, 0), name, font=fnt)
    d.text((bx + 2 * br + 22 - nb[0], cy - (nb[1] + nb[3]) / 2), name, font=fnt, fill=col)
    w, gap = 78, 9
    lx = (R.W - (NR * w + (NR - 1) * gap)) / 2
    for j in range(NR):
        fillc = SUS if hid else (LADDER[j][1] if j <= i else R.TRACK)
        d.rounded_rectangle([lx + j * (w + gap), 1052, lx + j * (w + gap) + w, 1070], 9, fill=fillc)
    if hid:
        R.ctext(d, 1486, "HIDDEN FRAME %d/5" % hid[0], R.ANTON, 64, SUS)
        R.ctext(d, 1564, "Screenshot it. You need all 5.", R.POP, 40, R.WHITE)
    elif boss:
        R.ctext(d, 1486, "YOU FOUND THE CROWN", R.ANTON, 64, GOLD)
        R.ctext(d, 1564, "Screenshot it. Comment 10.00.", R.POP, 40, R.WHITE)
    else:
        R.ctext(d, 1486, "HOLD THE SCREEN TO PAUSE", R.ANTON, 64, R.WHITE)
        R.ctext(d, 1564, "Find all 5 hidden frames. You could win %s." % PRIZE, R.POP, 40, GOLD)
    return im


def end_scene(tl, te, t):
    v = tl["vo"][3]
    surf, ctx = R.frame()
    K.glow(ctx, 540, 320, 520, GOLD, 0.12)
    K.glow(ctx, 540, 1300, 460, SUS, 0.12)
    rows = [(0.0, "Find all 5 hidden frames"), (0.22, "Like + follow @swolestarter"), (0.42, "Comment FOUND 5 + tag a mate")]
    R.rgb(ctx, R.TRACK, 0.9)
    ctx.new_path()
    x0, y0, x1, y1, r = 80, 470, 1000, 860, 34
    ctx.arc(x1 - r, y0 + r, r, -PI / 2, 0); ctx.arc(x1 - r, y1 - r, r, 0, PI / 2)
    ctx.arc(x0 + r, y1 - r, r, PI / 2, PI); ctx.arc(x0 + r, y0 + r, r, PI, 1.5 * PI); ctx.close_path()
    ctx.fill()
    for k_, (at, _) in enumerate(rows):
        if te > 0.15 + v * at:
            cy = 535 + k_ * 128
            ctx.new_path(); ctx.arc(160, cy, 40, 0, 2 * PI)
            R.rgb(ctx, R.ACC); ctx.fill()
    R.place(ctx, 1450, 0.72, 0.0)
    b = R.rep(t, 0.8) * 6
    pz = S.stand([(-96, -262), (-104, -178)], [(205, -372 - b), (262, -520 - b)], bob=-b, look=(0.0, 0.0))
    L.draw_char(ctx, pz, 0.1, t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill2(d, 100)
    R.ctext(d, 196 + (1 - R.ease(min(1.0, te / 0.2))) * 90, "WIN " + PRIZE, R.ANTON, 200, GOLD)
    for k_, (at, txt) in enumerate(rows):
        if te > 0.15 + v * at:
            cy = 535 + k_ * 128
            nf = R.F(R.ANTON, 56)
            nb = d.textbbox((0, 0), str(k_ + 1), font=nf)
            d.text((160 - (nb[0] + nb[2]) / 2, cy - (nb[1] + nb[3]) / 2), str(k_ + 1), font=nf, fill=R.BG)
            tf = R.fit(d, txt, R.POP, 46, 740)
            tb = d.textbbox((0, 0), txt, font=tf)
            d.text((228 - tb[0], cy - (tb[1] + tb[3]) / 2), txt, font=tf, fill=R.WHITE)
    small = ["Ends 13 Dec, 11:59pm UK. Random winner on 14 Dec.",
             "16+ (under-18s need a parent's OK). Full terms in caption.",
             "Not sponsored by or affiliated with Instagram."]
    for k_, line in enumerate(small):
        R.ctext(d, 890 + k_ * 40, line, R.POP, 28, R.DIM)
    if te > 0.15 + v * 0.66:
        d.rounded_rectangle([150, 1478, 930, 1562], 20, fill=R.ACC)
        R.box_text(d, 1478, 84, "WINNER ANNOUNCED 14 DEC", R.ANTON, 58, R.BG, 740)
    return im


def draw(tl, f):
    t = f / FPS
    if f <= STOP:
        return clock_scene(f, t)
    return end_scene(tl, (f - STOP) / FPS, t)


# ---------- audio ----------
def glitch():
    t = M.tv(0.07)
    rng = np.random.default_rng(13)
    nz = rng.uniform(-1, 1, len(t))
    hp = nz - M.lp(nz, 0.3)
    sq = np.sign(np.sin(2 * np.pi * 1760 * t))
    return (hp * 0.6 + sq * 0.25) * np.exp(-t * 45) * np.minimum(1, t * 4000)


def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    T, Tm, Ts = HIT / FPS, MISS / FPS, STOP / FPS
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    b, t0 = 0, 0.0
    while t0 < T - 1e-6:                               # Part 2's pulse, doubling as the crown gets close
        rem = T - t0
        k = t0 / T
        M.put(music, M.k808(M.hz(-33), 0.3), t0, 0.45 + 0.55 * k)
        M.put(music, M.hat(), t0, 0.8)
        if rem > 1.6:
            M.put(music, M.pluck(M.hz(3 + melody[b % 8])), t0, 0.45)
            M.put(music, M.pluck(M.hz(3 + melody[(b + 4) % 8])), t0 + 0.5, 0.3)
            M.put(music, M.hat(), t0 + 0.5, 0.5)
        t0 += 1.0 if rem > 1.5 else 0.5 if rem > 0.95 else 0.25 if rem > 0.45 else 0.125
        b += 1
    s = 1
    for f in range(STOP + 1):                          # a tick on every whole second, rising
        while CLK[f] >= s * 100:
            M.put(sfx, K.blip(M.hz(10 + min(s, 14))) * 1.8, f / FPS, 1.0)
            s += 1
    for f in HIDDEN:                                   # a tiny glitch on each hidden frame
        M.put(sfx, glitch(), f / FPS, 0.35)
    M.put(sfx, M.whoosh(0.35), RAMP - 0.12, 0.7)
    M.put(music, M.riser(T - RAMP), RAMP, 0.9)
    M.put(sfx, M.impact(), 0.0, 0.6)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    M.put(sfx, M.impact(), T, 0.9)
    M.put(sfx, M.ding(M.hz(15)), T, 0.8)
    M.put(sfx, M.sparkle(M.hz(15)), T + 0.05, 0.6)
    for j in range(3):
        M.put(sfx, K.chirp(M.hz(-2 - 3 * j), M.hz(-7 - 3 * j), 0.22) * 1.3, Tm - 0.05 + j * 0.16, 1.0)
    M.put(sfx, M.impact(), Ts, 0.7)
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
    on = np.clip(env * 3, 0, 1)
    on = np.maximum(on, np.concatenate([on[int(0.12 * SR):], np.zeros(int(0.12 * SR))]))  # duck a touch early
    bed = music * 0.42 * (1 - 0.86 * on) + sfx * 0.55 * (1 - 0.72 * on)   # music and ticks drop right down under the voice
    mix = bed + vo
    for i, st in enumerate(tl["at"]):                 # how far each line sits above everything else
        a, b_ = int(st * SR), int((st + tl["vo"][i]) * SR)
        m = on[a:b_] > 0.5
        snr = 20 * np.log10(np.sqrt(np.mean(vo[a:b_][m] ** 2)) / (np.sqrt(np.mean(bed[a:b_][m] ** 2)) + 1e-9))
        print("line %d: voice %.1f dB over the background" % (i, snr))
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix /= np.max(np.abs(mix)) / 0.89                 # no saturation: clean peaks
    out = f"{OUT}/part10.wav"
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
    print("done", FINAL, "%.1fs" % total, "crown frames", HIT, HIT + HOLD - 1, "hidden", sorted(HIDDEN))


def info():
    print("crown frames %d-%d (%.2fs), speed %.2fx" % (HIT, HIT + HOLD - 1, HIT / FPS, speed(HIT / FPS)))
    print("readings around it:", ["%.2f" % (c / 100) for c in CLK[HIT - 4: HIT + HOLD + 4]])
    print("hidden frames:", {f: HIDDEN[f][1] for f in sorted(HIDDEN)}, "miss", MISS, "stop", STOP)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "info":
        info()
    elif mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        hs = sorted(HIDDEN)
        fr = [0, hs[0], hs[1], hs[2], 160, HIT - 2, hs[3], HIT, hs[4], MISS + 3, STOP + 10, STOP + 40,
              STOP + round(tl["end"] * FPS) - 1, 30]
        tiles = [draw(tl, f) for f in fr]
        tw, th = 216, 384
        s = Image.new("RGB", (tw * 7, th * 2), (60, 60, 60))
        for k_, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k_ % 7) * tw + 2, (k_ // 7) * th + 2))
        s.save(f"{OUT}/sheet.png")
        for nm, fi in (("first", 0), ("hidden1", hs[0]), ("caught", hs[3]), ("crown", HIT), ("end", STOP + 50)):
            draw(tl, fi).save(f"{OUT}/{nm}.png")
    elif mode == "render":
        render()
