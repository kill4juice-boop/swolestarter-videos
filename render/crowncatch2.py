"""CROWN CATCH, DAY 2 (remake): pause the clock at exactly 9.99, one frame before it hits 10.
Same engine as Reaction Rank Check part 2 (ptimer2.py): normal speed, then it speeds up.
1080x1920, 30 fps. Only one frame (9.99) shows the crown.
usage: crowncatch2.py vo | stills | render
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
OUT = f"{HERE}/out_crowncatch2"
SR = M.SR
FPS = R.FPS
PI = math.pi
GOAL = 999                   # the clock reading that wins, in hundredths
RAMP = 5.0                   # the clock runs at normal speed until here (seconds of video)
ACC, VMAX = 1.2, 3.4         # then gains 1.2x per second, up to 3.4x
FLOOR = 1462
SERIES, PART = "CROWN CATCH", "DAY 2"
NEXT = "FOLLOW FOR DAY 3"
LADDER = P1.LADDER           # same ranks and the same frame windows as part 1
NR = len(LADDER)
LINES = ["Crown catch, day two. Pause it at exactly nine point nine nine.", "One frame before ten. And it speeds up.",
         "Too slow? Watch again.", "Comment your time, then send this to a mate. Bet they can't."]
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


def _table(n=420):
    """What the clock shows on every frame. Nudged so that exactly one frame lands on GOAL."""
    cont = [_reading(f / FPS) for f in range(n)]
    hit = min(range(n), key=lambda f: abs(cont[f] - GOAL / 100))
    delta, r0 = GOAL / 100 - cont[hit], round(RAMP * FPS)
    vals = [round((c + delta * min(1.0, max(0.0, (f - r0) / (hit - r0)))) * 100) for f, c in enumerate(cont)]
    assert vals[hit] == GOAL and vals.count(GOAL) == 1
    assert all(b > a for a, b in zip(vals, vals[1:]))
    return vals, hit


CLOCK, TARGET = _table()     # TARGET is the frame where the clock reads exactly 9.99
MISS = TARGET + 12           # "too slow?"
STOP = TARGET + 45           # the clock scene ends here
RAMP_F = round(RAMP * FPS)


def tier(f):
    d = abs(f - TARGET)
    best = 0
    for i, (_, _, lim) in enumerate(LADDER):
        if d <= lim:
            best = i
    return best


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
    Tm, Ts = MISS / FPS, STOP / FPS
    v0 = 0.05
    v1 = v0 + lens[0] + 0.15
    v2 = Tm + 0.08
    v3 = max(Ts + 0.1, v2 + lens[2] + 0.12)
    end = math.ceil((v3 - Ts + lens[3] + 0.6) * 10) / 10
    json.dump(dict(vo=lens, at=[v0, v1, v2, v3], end=end), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % (Ts + end), [round(x, 2) for x in lens], "line 2 ends %.2fs, crown %.2fs" % (v1 + lens[1], TARGET / FPS))


# ---------- drawing ----------
def digits(d, y_bottom, txt, size, col, ox=0.0, oy=0.0):
    f = R.F(R.ANTON, size)
    cw = max(d.textlength(c, font=f) for c in "0123456789")
    dw = d.textlength(".", font=f) + size * 0.04
    widths = [dw if c == "." else cw for c in txt]
    x = (R.W - sum(widths)) / 2 + ox
    for c, w in zip(txt, widths):
        bb = d.textbbox((0, 0), c, font=f)
        d.text((x + (w - (bb[2] - bb[0])) / 2 - bb[0], y_bottom - bb[3] + oy), c, font=f, fill=col)
        x += w


def warn(ctx, cx, cy, s):
    ctx.new_path()
    ctx.move_to(cx, cy - s * 0.5); ctx.line_to(cx + s * 0.56, cy + s * 0.44); ctx.line_to(cx - s * 0.56, cy + s * 0.44)
    ctx.close_path()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    R.rgb(ctx, K.GOLD); ctx.set_line_width(8); ctx.stroke_preserve(); ctx.fill()
    R.rgb(ctx, R.BG)
    ctx.rectangle(cx - 3.5, cy - s * 0.2, 7, s * 0.34); ctx.fill()
    ctx.new_path(); ctx.arc(cx, cy + s * 0.29, 4.6, 0, 2 * PI); ctx.fill()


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


def pose(f, t, heat):
    if f == TARGET:                                   # the one frame: flexing, crown goes on top
        pz, _ = S.flex(t)
        return pz, 0.0
    if f > TARGET:                                    # just missed it: hands on head
        pz = S.stand([(-150, -400), (-78, -470)], [(150, -400), (78, -470)], look=(0, 0.6))
        return pz, 0.9
    if f < RAMP_F:                                    # normal speed: relaxed, arms down, bobbing
        b = R.rep(t, 1.0) * 5
        pz = S.stand([(-96, -262), (-104, -178)], [(96, -262), (104, -178)], bob=-b)
        return pz, 0.1
    j = R.shake(t, 2 + 7 * heat)                      # it's speeding up: fists up, shaking more and more
    pz = S.stand([(-140 + j, -290), (-82 + j, -360)], [(140 + j, -290), (82 + j, -360)], bob=j)
    return pz, 0.3 + 0.6 * heat


def clock_scene(f, t):
    i = tier(f)
    name, col, _ = LADDER[i]
    boss = f == TARGET
    near = max(0.0, 1 - abs(f - TARGET) / 90)
    v = speed(t)
    heat = min(1.0, (v - 1) / 1.9)
    slow = f < RAMP_F
    line = "THE TIMER SPEEDS UP"
    surf, ctx = R.frame()
    if boss:
        R.rgb(ctx, col, 0.22)
        ctx.paint()
        K.flames(ctx, t, base=FLOOR + 10)
    if f < 5:
        R.rgb(ctx, (255, 255, 255), 0.25 * (1 - f / 5))
        ctx.paint()
    if 0 <= f - RAMP_F < 6:                           # a kick of colour the moment it speeds up
        R.rgb(ctx, R.ACC, 0.3 * (1 - (f - RAMP_F) / 6))
        ctx.paint()
    if heat > 0 and not boss:
        K.glow(ctx, 540, 700, 760, R.ACC, 0.16 * heat * (0.8 + 0.2 * math.sin(t * 2 * PI * 3)))
    K.glow(ctx, 540, 700, 380 + 160 * near, col, 0.08 + 0.22 * near)
    K.glow(ctx, 540, 1300, 360, col, 0.06 + 0.12 * near)
    R.place(ctx, FLOOR, 0.6, 0)
    pz, eff = pose(f, t, heat)
    L.draw_char(ctx, pz, eff, t)
    if boss:
        K.crown_on_head(ctx, pz)
    ctx.restore()
    fnt = R.fit(_D, name, R.ANTON, 110, 600)
    tw = _D.textlength(name, font=fnt)
    br, cy = 46, 978
    x0 = (R.W - (2 * br + 28 + tw)) / 2
    K.badge(ctx, x0 + br, cy, br, col, i == NR - 1)
    if slow and int(t * 3) % 2 == 0:                  # blinking warning signs either side of the line
        lw = _D.textlength(line, font=R.F(R.ANTON, 68))
        for sx in (-1, 1):
            warn(ctx, 540 + sx * (lw / 2 + 50), 520, 52)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill2(d, 100)
    if f < MISS:
        R.ctext(d, 186, "PAUSE AT", R.ANTON, 120, R.WHITE)
        d.rectangle([110, 330, 970, 474], fill=R.ACC)
        R.box_text(d, 330, 144, "EXACTLY 9.99", R.ANTON, 125, R.BG, 820)
    else:
        R.ctext(d, 186, "TOO SLOW?", R.ANTON, 120, R.WHITE)
        d.rectangle([110, 330, 970, 474], fill=R.WHITE)
        R.box_text(d, 330, 144, "GO AGAIN", R.ANTON, 125, R.BG, 820)
    if slow:
        R.box_text(d, 484, 72, line, R.ANTON, 68, K.GOLD, 900)
    else:
        k = min(1.0, (v - 1) / (VMAX - 1))
        scol = K.GOLD if boss else tuple(int(a + (b - a) * k) for a, b in zip(K.GOLD, R.ACC))
        sf = R.F(R.ANTON, 70 + int(round(10 * math.sin(t * 2 * PI * 3) ** 2)))
        txt = "%.1fX SPEED" % v
        bb = d.textbbox((0, 0), txt, font=sf)
        jx = 0 if boss else R.shake(t + 3.3, 1 + 3 * k)
        d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0] + jx, 520 - (bb[1] + bb[3]) / 2), txt, font=sf, fill=scol)
    amp = 0.0 if boss else max(0.0, min(5.0, (v - 1.3) * 2.6))
    digits(d, 846, "%02d.%02d" % divmod(CLOCK[f], 100), 300, K.GOLD if boss else R.WHITE,
           R.shake(t, amp), R.shake(t + 9.1, amp))
    R.ctext(d, 866, "IF YOU PAUSE NOW:", R.POP, 38, R.DIM)
    nb = d.textbbox((0, 0), name, font=fnt)
    d.text((x0 + 2 * br + 28 - nb[0], cy - (nb[1] + nb[3]) / 2), name, font=fnt, fill=col)
    w, gap = 96, 10
    lx = (R.W - (NR * w + (NR - 1) * gap)) / 2
    for j in range(NR):
        d.rounded_rectangle([lx + j * (w + gap), 1044, lx + j * (w + gap) + w, 1068], 9,
                            fill=LADDER[j][1] if j <= i else R.TRACK)
    if boss:
        R.ctext(d, 1486, "YOU FOUND THE CROWN", R.ANTON, 64, K.GOLD)
        R.ctext(d, 1564, "Screenshot it. Comment 9.99.", R.POP, 40, R.WHITE)
    else:
        R.ctext(d, 1486, "HOLD THE SCREEN TO PAUSE", R.ANTON, 64, R.WHITE)
        R.ctext(d, 1564, "Only 1 frame has the crown. Find it.", R.POP, 40, K.GOLD)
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
    if te > 0.22:
        k = R.ease((te - 0.22) / 0.2)
        bw = int(900 * k)
        d.rectangle([(R.W - bw) // 2, 452, (R.W + bw) // 2, 652], fill=R.ACC)
        if k > 0.6:
            R.box_text(d, 452, 200, "YOUR TIME", R.ANTON, 170, R.BG, 820)
    if te > 0.1 + v * 0.4:
        R.ctext(d, 694, "then send this to a mate", R.POP, 58, R.WHITE)
    if te > 0.1 + v * 0.75:
        R.ctext(d, 772, "Bet they can't get the crown", R.POP, 54, K.GOLD)
    if te > 0.35:
        d.rounded_rectangle([130, 1470, 950, 1554], 20, fill=R.ACC)
        R.box_text(d, 1470, 84, NEXT, R.ANTON, 60, R.BG, 760)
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
    T, Tm, Ts = TARGET / FPS, MISS / FPS, STOP / FPS
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    b, t0 = 0, 0.0
    while t0 < T - 1e-6:                               # a pulse that doubles up as 9.99 gets closer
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
    for f in range(STOP + 1):                          # a tick each time the clock passes a whole second
        while CLOCK[f] >= s * 100:
            M.put(sfx, K.blip(M.hz(10 + min(s, 14))) * 2.5, f / FPS, 1.0)
            s += 1
    M.put(sfx, M.whoosh(0.35), RAMP - 0.12, 0.8)       # it speeds up
    M.put(music, M.riser(T - RAMP), RAMP, 0.9)
    M.put(sfx, M.impact(), 0.0, 0.6)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    M.put(sfx, M.impact(), T, 1.0)                     # exactly 9.99
    M.put(sfx, M.ding(M.hz(15)), T, 0.8)
    M.put(sfx, M.sparkle(M.hz(15)), T + 0.05, 0.6)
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
    out = f"{OUT}/crowncatch2.wav"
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
    final = f"{OUT}/crown-catch-day2.mp4"
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
                           "-ar", "44100", "-shortest", "-movflags", "+faststart", final[:-4] + ".tmp.mp4"])
    os.replace(final[:-4] + ".tmp.mp4", final)
    print("done", final, "%.1fs" % total, "crown frame", TARGET)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        fr = [0, 90, RAMP_F + 2, 170, 187, TARGET - 2, TARGET - 1, TARGET, TARGET + 1, TARGET + 5, MISS + 3,
              STOP + 15, STOP + 60, STOP + round(tl["end"] * FPS)]
        tiles = [draw(tl, f) for f in fr]
        tw, th = 216, 384
        s = Image.new("RGB", (tw * 7, th * 2), (60, 60, 60))
        for k, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k % 7) * tw + 2, (k // 7) * th + 2))
        s.save(f"{OUT}/sheet.png")
        draw(tl, TARGET).save(f"{OUT}/crown.png")
        draw(tl, 170).save(f"{OUT}/fast.png")
        draw(tl, 90).save(f"{OUT}/slow.png")
    elif mode == "render":
        render()
