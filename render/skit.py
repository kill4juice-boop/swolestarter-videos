"""GYM MATES #1: 'Your mate after one gym session' skit with the swolestarter character.
usage: skit.py vo | stills | render
"""
import json, math, os, subprocess, sys, wave
import numpy as np
import cairo
from PIL import Image, ImageDraw
import reels2 as R
import make3 as M
import levels as L
import ranks as K

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_skit"
SR = M.SR
PI = math.pi
BEAT = 0.45
SERIES = "GYM MATES #1"
HOOK_VO = "Your mate after one gym session."
GAGS = [
    ("FLEXES IN", "EVERY MIRROR", "Flexes in every mirror."),
    ('"BRO,', 'FEEL THAT"', "Bro. Feel that."),
    ("NOW HE'S A", "NUTRITIONIST", "Now he's a nutritionist."),
    ("NEXT DAY:", "CAN'T LIFT HIS ARMS", "Next day? Can't lift his arms."),
]
NG = len(GAGS)
END_VO = "Send this to that mate. Before he quits again."
NEXT = "FOLLOW FOR MORE GYM MATES"


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    lines = [HOOK_VO] + [g[2] for g in GAGS] + [END_VO]
    lens = []
    for i, line in enumerate(lines):
        s, sr = k.create(line, voice=M.VOICE, speed=1.42 if i == 0 else 1.3, lang="en-gb")
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(f"{OUT}/vo_{i}.npy", s)
        lens.append(len(s) / SR)
    hook = BEAT * math.ceil((lens[0] + 0.02) / BEAT)
    segs = [BEAT * max(3, math.ceil((l + (0.6 if i == NG - 1 else 0.35)) / BEAT)) for i, l in enumerate(lens[1:NG + 1])]
    end = BEAT * max(5, math.ceil((lens[NG + 1] + 0.35) / BEAT))
    json.dump(dict(hook=hook, segs=segs, end=end, vo=lens), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % (hook + sum(segs) + end), [round(x, 2) for x in lens])


# ---------- poses (front view) ----------
def stand(left, right, bob=0.0, look=(0, 0.25), front="right"):
    legs, shoes = [], []
    for sx in (-1, 1):
        legs.append([(sx * 32, -212), (sx * 36, -121), (sx * 40, -34)])
        shoes.append([(sx * 40, -24), (sx * 50, -10)])
    la, ra = [(-70, -345 + bob)] + left, [(70, -345 + bob)] + right
    af, ab = (ra, la) if front == "right" else (la, ra)
    return dict(view="front", head=((0, -446 + bob), 0.0), N=(0, -360 + bob), P=(0, -210), armF=af, armB=ab,
                legF=legs[1], legB=legs[0], shoeF=shoes[1], shoeB=shoes[0], look=look, props=("floor",))


def flex(t):
    p = R.rep(t, 0.7) * 12
    return stand([(-165, -362 - p), (-150, -450 - p)], [(165, -362 - p), (150, -450 - p)], bob=-p * 0.3), 0.0


def feel(t):
    p = R.rep(t, 0.5) * 10
    return stand([(5, -285), (112, -352 - p * 0.3)], [(165, -362 - p), (150, -450 - p)],
                 look=(0.9, -0.1), front="left"), 0.05


def shaker(t):
    p = R.rep(t, 0.35) * 14
    return stand([(-150, -285), (-78, -235)], [(160, -310), (185, -395 - p)], bob=-R.rep(t, 0.7) * 4), 0.2


def sore(t):
    k = R.rep(t, 1.0)
    j = R.shake(t, 3)
    return stand([(-100, -268), (-108, -195 + j)], [(100 + 30 * k, -268 - 30 * k), (118 + 60 * k + j, -205 - 150 * k + j)],
                 look=(0.8, -0.9)), 1.0


POSES = [flex, feel, shaker, sore]


# ---------- props ----------
def mirror(ctx):
    x0, y0, x1, y1 = 230, 650, 850, 1404
    g = cairo.LinearGradient(x0, y0, x1, y1)
    g.add_color_stop_rgb(0, 0.36, 0.56, 0.72)
    g.add_color_stop_rgb(1, 0.15, 0.27, 0.43)
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.set_source(g)
    ctx.fill()
    ctx.save()
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.clip()
    R.rgb(ctx, (255, 255, 255), 0.2)
    for dx, w in ((120, 34), (210, 14)):
        ctx.set_line_width(w)
        ctx.move_to(x0 + dx + 260, y0 - 20)
        ctx.line_to(x0 + dx - 140, y1 + 20)
        ctx.stroke()
    ctx.restore()
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    R.rgb(ctx, R.STK)
    ctx.set_line_width(16)
    ctx.stroke()


def shelf(ctx):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    R.rgb(ctx, R.INK); ctx.set_line_width(22)
    ctx.new_path(); ctx.arc(866, 792, 24, -PI / 2, PI / 2); ctx.stroke()
    R.rgb(ctx, R.TANK); ctx.set_line_width(10)
    ctx.new_path(); ctx.arc(866, 792, 24, -PI / 2, PI / 2); ctx.stroke()
    ctx.rectangle(790, 750, 76, 84)
    R.rgb(ctx, R.INK); ctx.set_line_width(12); ctx.stroke_preserve()
    R.rgb(ctx, R.TANK); ctx.fill()
    R.rgb(ctx, R.DIM); ctx.set_line_width(14)
    ctx.move_to(700, 848); ctx.line_to(990, 848); ctx.stroke()


def bottle(ctx, hand):
    x, y = hand
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for box, col in (((x - 24, y - 104, 48, 118), (70, 224, 200)), ((x - 29, y - 128, 58, 28), R.SHORTS)):
        ctx.rectangle(*box)
        R.rgb(ctx, R.INK); ctx.set_line_width(12); ctx.stroke_preserve()
        R.rgb(ctx, col); ctx.fill()


def bubble(d, lines):
    x0, y0, x1, y1 = 24, 652, 404, 790
    d.polygon([(326, 780), (384, 780), (416, 832)], fill=R.WHITE)
    d.rounded_rectangle([x0, y0, x1, y1], 34, fill=R.WHITE)
    f = R.F(R.POP, 36)
    for j, ln in enumerate(lines):
        bb = d.textbbox((0, 0), ln, font=f)
        d.text(((x0 + x1) / 2 - (bb[2] - bb[0]) / 2 - bb[0], y0 + 26 + j * 50), ln, font=f, fill=R.INK)


# ---------- scenes ----------
def scene_hook(tl, t):
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1150, 520, R.ACC, 0.16)
    R.place(ctx, 1420, 1.15, 0)
    pz, eff = flex(t)
    L.draw_char(ctx, pz, eff, t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    K.pill(d, 118, SERIES)
    R.ctext(d, 208, "YOUR MATE AFTER", R.ANTON, 130, R.WHITE)
    d.rectangle([90, 372, 990, 548], fill=R.ACC)
    R.box_text(d, 372, 176, "ONE GYM SESSION", R.ANTON, 150, R.BG, 840)
    R.ctext(d, 580, "Which one is he?", R.POP, 60, R.WHITE)
    return im


def scene_gags(tl, t):
    segs = tl["segs"]
    starts = np.cumsum([0] + segs[:-1])
    i = int(min(NG - 1, np.searchsorted(starts, t, side="right") - 1))
    lt = t - starts[i]
    surf, ctx = R.frame()
    if lt < 0.16:
        R.rgb(ctx, R.ACC, 0.2 * (1 - lt / 0.16))
        ctx.paint()
    K.glow(ctx, 540, 1150, 520, R.ACC if i < NG - 1 else (96, 180, 255), 0.14)
    if i == 0:
        mirror(ctx)
    if i == 3:
        shelf(ctx)
    pz, eff = POSES[i](lt)
    R.place(ctx, 1400, 1.25, 0)
    L.draw_char(ctx, pz, eff, t)
    if i == 2:
        bottle(ctx, pz["armF"][-1])
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    K.pill(d, 118, SERIES)
    a = R.ease(lt / 0.16)
    R.ctext(d, 200 - (1 - a) * 40, GAGS[i][0], R.ANTON, 150, R.WHITE)
    R.ctext(d, 368 - (1 - a) * 40, GAGS[i][1], R.ANTON, 150, R.ACC)
    f = R.F(R.ANTON, 40)
    for j in range(NG):                             # numbered so people can comment which one he is
        cx = 540 + (j - (NG - 1) / 2) * 84
        d.ellipse([cx - 30, 574, cx + 30, 634], fill=R.ACC if j == i else R.TRACK)
        bb = d.textbbox((0, 0), str(j + 1), font=f)
        d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], 604 - (bb[1] + bb[3]) / 2), str(j + 1), font=f,
               fill=R.BG if j == i else R.DIM)
    if i == 2 and lt > 0.4:
        bubble(d, ["How much protein", "is in this?"])
    R.ctext(d, 1470, "Send this to that mate.", R.POP, 56, R.WHITE)
    return im


def scene_end(tl, t):
    v = tl["vo"][NG + 1]
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1200, 480, K.GOLD, 0.16)
    R.place(ctx, 1400, 0.85, 0)
    pz, eff = flex(t)
    L.draw_char(ctx, pz, eff, t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 200 + (1 - R.ease(t / 0.2)) * 90, "SEND THIS", R.ANTON, 190, R.WHITE)
    if t > 0.22:
        b = R.ease((t - 0.22) / 0.2)
        bw = int(900 * b)
        d.rectangle([(R.W - bw) // 2, 452, (R.W + bw) // 2, 652], fill=R.ACC)
        if b > 0.6:
            R.box_text(d, 452, 200, "TO THAT MATE", R.ANTON, 170, R.BG, 820)
    if t > 0.1 + v * 0.55:
        R.ctext(d, 694, "before he quits again", R.POP, 58, R.WHITE)
    if t > 0.35:
        d.rounded_rectangle([130, 1446, 950, 1530], 20, fill=R.ACC)
        R.box_text(d, 1446, 84, NEXT, R.ANTON, 60, R.BG, 760)
    return im


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    hook, segs = tl["hook"], tl["segs"]
    starts = hook + np.cumsum([0] + segs[:-1])
    end0 = hook + sum(segs)
    roots = [-33, -36, -31, -29]
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    b = 0
    while b * BEAT < total:
        at = b * BEAT
        full = at >= hook - 1e-6
        quiet = starts[NG - 1] - 1e-6 <= at < end0 - 1e-6     # the music drops out for the last joke
        rel = int(round((at - hook) / BEAT)) if full else b
        bar, pos = divmod(rel, 4)
        root = roots[bar % 4]
        for e in range(2):
            M.put(music, M.pluck(M.hz(root + 36 + melody[(b * 2 + e) % 8])), at + e * BEAT / 2,
                  0.25 if quiet else (0.6 if full else 0.9))
        if full and not quiet:
            if pos in (0, 2):
                M.put(music, M.k808(M.hz(root), BEAT * 1.6), at, 1.0)
            if pos in (1, 3):
                M.put(music, M.snare(), at, 1.0)
                M.put(music, M.clap(), at, 1.0)
            steps = 6 if (pos == 3 and bar % 2 == 1) else 2
            for s in range(steps):
                M.put(music, M.hat(), at + s * BEAT / steps, 1.0 if s % 2 == 0 else 0.7)
        elif not quiet:
            M.put(music, M.hat(), at + BEAT / 2, 0.6)
        b += 1
    M.put(music, M.riser(hook - 0.1), 0.1, 0.6)

    vo_at = [0.05] + [s + 0.12 for s in starts] + [end0 + 0.1]
    for i, st in enumerate(vo_at):
        M.put(vo, np.load(f"{OUT}/vo_{i}.npy"), st, 1.0)

    M.put(sfx, M.impact(), 0.0, 0.5)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    for i, st in enumerate(starts):
        M.put(sfx, M.whoosh(0.16), max(0, st - 0.1), 0.5)
        M.put(sfx, M.impact(), st, 0.5 if i < NG - 1 else 0.3)
    M.put(sfx, M.sparkle(M.hz(15)), starts[0] + 0.25, 0.7)
    M.put(sfx, M.pop(), starts[1] + 0.12 + tl["vo"][2], 0.9)
    for j in range(6):
        M.put(sfx, K.blip(M.hz(7 + (j * 5) % 7)) * 2.0, starts[2] + 0.5 + j * 0.09, 1.0)
    for j in range(3):                              # sad descending notes
        M.put(sfx, K.chirp(M.hz(-2 - 3 * j), M.hz(-7 - 3 * j), 0.22) * 1.3, starts[3] + 0.15 + tl["vo"][4] + j * 0.16, 1.0)
    M.put(sfx, M.impact(), end0, 0.7)
    M.put(sfx, M.pop(), end0 + 0.1 + tl["vo"][NG + 1], 0.8)

    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.55 * np.clip(env * 3, 0, 1)
    mix = music * 0.5 * duck + sfx * 0.6 * (1 - 0.3 * np.clip(env * 3, 0, 1)) + vo
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.2)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{OUT}/skit.wav"
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


def render():
    tl = timeline()
    scenes = [("hook", scene_hook, tl["hook"]), ("gags", scene_gags, sum(tl["segs"])), ("end", scene_end, tl["end"])]
    parts = []
    for sname, fn, dur in scenes:
        out = f"{OUT}/{sname}.mp4"
        tmp = out[:-4] + ".tmp.mp4"
        p = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{R.W}x{R.H}",
             "-r", str(R.FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
             "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
        for f in range(round(dur * R.FPS)):
            p.stdin.write(fn(tl, f / R.FPS).tobytes())
        p.stdin.close()
        if p.wait() != 0:
            sys.exit(f"ffmpeg failed: {sname}")
        os.replace(tmp, out)
        parts.append(out)
    total = sum(round(d * R.FPS) for _, _, d in scenes) / R.FPS
    lst = f"{OUT}/list.txt"
    with open(lst, "w") as fh:
        fh.writelines(f"file '{p}'\n" for p in parts)
    silent = f"{OUT}/silent.mp4"
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    wav = build_audio(tl, total)
    final = f"{OUT}/gym-mates-1.mp4"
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
        st = np.cumsum([0] + tl["segs"][:-1])
        tiles = [scene_hook(tl, 0.0)] + [scene_gags(tl, st[i] + 0.3) for i in range(NG)]
        tiles += [scene_gags(tl, st[2] + 1.2), scene_gags(tl, st[3] + 1.0), scene_end(tl, tl["end"] - 0.2)]
        tw, th = 324, 576
        s = Image.new("RGB", (tw * 4, th * 2), (60, 60, 60))
        for k, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k % 4) * tw + 2, (k // 4) * th + 2))
        s.save(f"{OUT}/sheet.png")
    elif mode == "render":
        render()
