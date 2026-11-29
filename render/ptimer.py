"""REACTION RANK CHECK: pause the clock at exactly 10.00. 1080x1920, 30 fps.
Only one frame (10.00) shows the crown.
usage: ptimer.py vo | stills | render
"""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw
import reels2 as R
import make3 as M
import levels as L
import ranks as K
import skit as S

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_ptimer"
SR = M.SR
FPS = R.FPS
TARGET = 10 * FPS            # the frame where the clock reads exactly 10.00
MISS = TARGET + 12           # "missed it?" from 10.40
STOP = TARGET + 45           # the clock stops at 11.50
FLOOR = 1462
SERIES = "REACTION RANK CHECK"
NEXT = "FOLLOW FOR MORE RANK CHECKS"
# lowest to highest: name, colour, how many frames away from 10.00 you can be and still get it
LADDER = [("NPC", (150, 152, 165), 10 ** 9), ("BRONZE", (214, 134, 62), 60), ("SILVER", (205, 212, 224), 30),
          ("GOLD", K.GOLD, 15), ("PLATINUM", (70, 224, 200), 7), ("DIAMOND", (96, 180, 255), 3),
          ("MASTER", (190, 112, 255), 1), ("FINAL BOSS", (255, 64, 40), 0)]
NR = len(LADDER)
LINES = ["Pause it at exactly ten seconds.", "Hold the screen to stop it.", "Missed it? Watch again.",
         "Comment your time, then send this to a mate. Bet they can't."]
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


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
    print("total %.1fs" % (Ts + end), [round(x, 2) for x in lens])


# ---------- drawing ----------
def digits(d, y_bottom, txt, size, col):
    """Stopwatch digits in fixed-width cells, so the number doesn't wobble as it changes."""
    f = R.F(R.ANTON, size)
    cw = max(d.textlength(c, font=f) for c in "0123456789")
    dw = d.textlength(".", font=f) + size * 0.04
    widths = [dw if c == "." else cw for c in txt]
    x = (R.W - sum(widths)) / 2
    for c, w in zip(txt, widths):
        bb = d.textbbox((0, 0), c, font=f)
        d.text((x + (w - (bb[2] - bb[0])) / 2 - bb[0], y_bottom - bb[3]), c, font=f, fill=col)
        x += w


def pose(f, t):
    if f == TARGET:                                   # the one frame: flexing, crown goes on top
        pz, _ = S.flex(t)
        return pz, 0.0
    if f > TARGET:                                    # just missed it: hands on head
        pz = S.stand([(-150, -400), (-78, -470)], [(150, -400), (78, -470)], look=(0, 0.6))
        return pz, 0.9
    if f < TARGET - 90:                               # relaxed, arms down, bobbing
        b = R.rep(f / FPS, 1.0) * 5
        pz = S.stand([(-96, -262), (-104, -178)], [(96, -262), (104, -178)], bob=-b)
        return pz, 0.1
    k = (f - (TARGET - 90)) / 90                      # the last 3 seconds: fists up, shaking more and more
    j = R.shake(t, 6 * k)
    pz = S.stand([(-140 + j, -290), (-82 + j, -360)], [(140 + j, -290), (82 + j, -360)], bob=j)
    return pz, 0.25 + 0.6 * k


def clock_scene(f, t):
    i = tier(f)
    name, col, _ = LADDER[i]
    boss = f == TARGET
    near = max(0.0, 1 - abs(f - TARGET) / 90)
    surf, ctx = R.frame()
    if boss:
        R.rgb(ctx, col, 0.22)
        ctx.paint()
        K.flames(ctx, t, base=FLOOR + 10)
    if f < 5:
        R.rgb(ctx, (255, 255, 255), 0.25 * (1 - f / 5))
        ctx.paint()
    K.glow(ctx, 540, 700, 380 + 160 * near, col, 0.08 + 0.22 * near)
    K.glow(ctx, 540, 1300, 360, col, 0.06 + 0.12 * near)
    R.place(ctx, FLOOR, 0.6, 0)
    pz, eff = pose(f, t)
    L.draw_char(ctx, pz, eff, t)
    if boss:
        K.crown_on_head(ctx, pz)
    ctx.restore()
    fnt = R.fit(_D, name, R.ANTON, 110, 600)
    tw = _D.textlength(name, font=fnt)
    br, cy = 46, 978
    x0 = (R.W - (2 * br + 28 + tw)) / 2
    K.badge(ctx, x0 + br, cy, br, col, i == NR - 1)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    K.pill(d, 118, SERIES)
    if f < MISS:
        R.ctext(d, 205, "PAUSE AT", R.ANTON, 120, R.WHITE)
        d.rectangle([110, 350, 970, 500], fill=R.ACC)
        R.box_text(d, 350, 150, "EXACTLY 10.00", R.ANTON, 125, R.BG, 820)
    else:
        R.ctext(d, 205, "MISSED IT?", R.ANTON, 120, R.WHITE)
        d.rectangle([110, 350, 970, 500], fill=R.WHITE)
        R.box_text(d, 350, 150, "WATCH AGAIN", R.ANTON, 125, R.BG, 820)
    digits(d, 846, "%05.2f" % (f / FPS), 300, K.GOLD if boss else R.WHITE)
    R.ctext(d, 866, "IF YOU PAUSE NOW:", R.POP, 38, R.DIM)
    nb = d.textbbox((0, 0), name, font=fnt)
    d.text((x0 + 2 * br + 28 - nb[0], cy - (nb[1] + nb[3]) / 2), name, font=fnt, fill=col)
    w, gap = 96, 10
    lx = (R.W - (NR * w + (NR - 1) * gap)) / 2
    for j in range(NR):
        d.rounded_rectangle([lx + j * (w + gap), 1044, lx + j * (w + gap) + w, 1068], 9,
                            fill=LADDER[j][1] if j <= i else R.TRACK)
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
    while t0 < T - 1e-6:                               # a pulse that speeds up as 10.00 gets closer
        rem = T - t0
        k = t0 / T
        M.put(music, M.k808(M.hz(-33), 0.3), t0, 0.45 + 0.55 * k)
        M.put(music, M.hat(), t0, 0.8)
        if rem > 2.0:
            M.put(music, M.pluck(M.hz(3 + melody[b % 8])), t0, 0.45)
            M.put(music, M.pluck(M.hz(3 + melody[(b + 4) % 8])), t0 + 0.5, 0.3)
            M.put(music, M.hat(), t0 + 0.5, 0.5)
        step = 1.0 if rem > 3.01 else 0.5 if rem > 1.51 else 0.25 if rem > 0.51 else 0.125
        t0 += step
        b += 1
    for s in range(1, 10):                             # a tick every second
        M.put(sfx, K.blip(M.hz(10 + s)) * 2.5, s, 1.0)
    M.put(music, M.riser(3.0), T - 3.0, 0.8)
    M.put(sfx, M.impact(), 0.0, 0.6)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    M.put(sfx, M.impact(), T, 1.0)                     # exactly 10.00
    M.put(sfx, M.ding(M.hz(15)), T, 0.8)
    M.put(sfx, M.sparkle(M.hz(15)), T + 0.05, 0.6)
    for j in range(3):                                 # sad notes: missed it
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
    out = f"{OUT}/ptimer.wav"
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
    final = f"{OUT}/pause-10.mp4"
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
        fr = [0, 90, 240, 280, 292, 298, 299, 300, 301, 306, 320, STOP + 15, STOP + 60, STOP + round(tl["end"] * FPS)]
        tiles = [draw(tl, f) for f in fr]
        tw, th = 216, 384
        s = Image.new("RGB", (tw * 7, th * 2), (60, 60, 60))
        for k, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k % 7) * tw + 2, (k // 7) * th + 2))
        s.save(f"{OUT}/sheet.png")
        draw(tl, TARGET).save(f"{OUT}/crown.png")
    elif mode == "render":
        render()
