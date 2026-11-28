"""Reels v3: character + British voiceover + trap beat + synced SFX.
usage: make3.py vo | render [name ...]
"""
import json, math, os, re, subprocess, sys, wave
import numpy as np
from scipy.signal import resample_poly
from PIL import ImageDraw
import reels2 as R

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
VOICE, SPEED = "bm_george", 1.28

SAY_HOOK = {
    "pushups": "Fifty push-ups every day, for thirty days, does this to your body.",
    "squats": "A hundred squats every day, for thirty days, does this to your body.",
    "plank": "A two-minute plank every day, for thirty days, does this to your body.",
    "deadhang": "A one-minute dead hang every day, for thirty days, does this to your body.",
    "pullups": "Ten pull-ups every day, for thirty days, does this to your body.",
    "wallsit": "A ninety-second wall sit every day, for thirty days, does this to your body.",
}
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen " \
       "sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def words(n):
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else "-" + ONES[n % 10])
    return "a hundred" if n == 100 else str(n)


def spoken(text):
    return re.sub(r"\d+", lambda m: words(int(m.group())), text)


def lines_for(name):
    v = R.VIDEOS[name]
    days = [spoken(line) for d, line in v["miles"]]
    cta = f"Send this to {v['cta'].lower()}."
    return [SAY_HOOK[name]] + days + [cta]


# ---------------- voiceover ----------------
def make_vo(names):
    from kokoro_onnx import Kokoro
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    os.makedirs(f"{HERE}/vo", exist_ok=True)
    for name in names:
        clips = []
        for i, line in enumerate(lines_for(name)):
            s, sr = k.create(line, voice=VOICE, speed=SPEED, lang="en-gb")
            s = np.asarray(s, dtype=np.float64)
            idx = np.where(np.abs(s) > 0.02)[0]
            s = s[max(0, idx[0] - 400): idx[-1] + 1200]
            s = resample_poly(s, SR, sr)
            s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
            np.save(f"{HERE}/vo/{name}_{i}.npy", s)
            clips.append(len(s) / SR)
        hook = max(2.6, clips[0] + 0.3)
        segs = [max(1.6, c + 0.55) for c in clips[1:6]]
        cta = max(2.4, clips[6] + 1.0)
        tl = dict(hook=hook, segs=segs, cta=cta, vo=clips)
        json.dump(tl, open(f"{HERE}/vo/{name}.json", "w"))
        print(name, "total %.1fs" % (hook + sum(segs) + cta), [round(c, 2) for c in clips])


def timeline(name):
    return json.load(open(f"{HERE}/vo/{name}.json"))


# ---------------- visuals ----------------
def scene_hook(v, tl, t):
    surf, ctx = R.frame()
    R.place(ctx, 1580 if v["pose"] in (R.pose_deadhang, R.pose_pullup, R.pose_wallsit) else 1500, v["sc"] * 0.85, v["x"])
    R.draw_character(ctx, v["pose"](t), 1.0, t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    vo = tl["vo"][0]
    t1, t2, t3 = 0.12 + vo * 0.30, 0.12 + vo * 0.50, 0.12 + vo * 0.72      # roughly with the words
    R.ctext(d, 190 + (1 - R.ease(t / 0.25)) * 100, v["l1"], R.ANTON, 210, R.WHITE)
    if t > t1:
        R.ctext(d, 430 + (1 - R.ease((t - t1) / 0.25)) * 100, "EVERY DAY", R.ANTON, 210, R.WHITE)
    if t > t2:
        c = R.ease((t - t2) / 0.25)
        bw = int(780 * c)
        d.rectangle([(R.W - bw) // 2, 690, (R.W + bw) // 2, 870], fill=R.ACC)
        if c > 0.6:
            R.box_text(d, 690, 180, "FOR 30 DAYS", R.ANTON, 140, R.BG, 720)
    if t > t3:
        R.ctext(d, 900, "does this to your body", R.POP, 60, R.WHITE)
    return im


def scene_days(v, tl, t):
    miles, segs = v["miles"], tl["segs"]
    starts = np.cumsum([0] + segs[:-1])
    i = int(np.searchsorted(starts, t, side="right") - 1)
    lt = t - starts[i]
    day, line = miles[i]
    prev = miles[i - 1][0] if i else 0
    k = R.ease(lt / 0.45)
    cur = R.lerp(prev, day, k)
    surf, ctx = R.frame()
    R.place(ctx, 1390, v["sc"], v["x"])
    R.draw_character(ctx, v["pose"](t), R.effort_for(max(1, cur)), t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 140, "DAY", R.ANTON, 110, R.DIM)
    txt = str(round(cur))
    f = R.F(R.ANTON, 380)
    bx0, by0, bx1, by1 = d.textbbox((0, 0), txt, font=f)
    d.text(((R.W - (bx1 - bx0)) / 2 - bx0, 640 - by1), txt, font=f, fill=R.ACC if k >= 1 else R.WHITE)
    x0, x1, y = 120, 960, 690
    d.rounded_rectangle([x0, y, x1, y + 36], 18, fill=R.TRACK)
    d.rounded_rectangle([x0, y, x0 + max(36, (x1 - x0) * cur / 30), y + 36], 18, fill=R.ACC)
    if lt > 0.05:
        a = R.ease((lt - 0.05) / 0.2)
        f = R.F(R.POP, 68)
        for j, ln in enumerate(R.wrap(d, line, f, 920)):
            R.ctext(d, 1460 + j * 92 + (1 - a) * 40, ln, R.POP, 68, R.WHITE)
    return im


def scene_cta(v, tl, t):
    return R.scene_cta(v, t)


def render_video(name):
    v, tl = R.VIDEOS[name], timeline(name)
    scenes = [("hook", scene_hook, tl["hook"]), ("days", scene_days, sum(tl["segs"])), ("cta", scene_cta, tl["cta"])]
    os.makedirs(f"{HERE}/parts3", exist_ok=True)
    parts = []
    for sname, fn, dur in scenes:
        out = f"{HERE}/parts3/{name}_{sname}.mp4"
        tmp = out[:-4] + ".tmp.mp4"
        p = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{R.W}x{R.H}",
             "-r", str(R.FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
             "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
        for f in range(round(dur * R.FPS)):
            p.stdin.write(fn(v, tl, f / R.FPS).tobytes())
        p.stdin.close()
        if p.wait() != 0:
            sys.exit(f"ffmpeg failed: {name} {sname}")
        os.replace(tmp, out)
        parts.append(out)
    lst = f"{HERE}/parts3/{name}.txt"
    with open(lst, "w") as fh:
        fh.writelines(f"file '{p}'\n" for p in parts)
    silent = f"{HERE}/parts3/{name}_silent.mp4"
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                           "-c", "copy", silent])
    return silent, sum(round(d * R.FPS) for _, _, d in scenes) / R.FPS


# ---------------- audio ----------------
rng = np.random.default_rng(11)


def tv(sec):
    return np.arange(int(sec * SR)) / SR


def put(buf, sig, at, g=1.0):
    i = int(at * SR)
    j = min(len(buf), i + len(sig))
    if 0 <= i < len(buf):
        buf[i:j] += sig[: j - i] * g


def lp(x, a):
    from scipy.signal import lfilter
    return lfilter([a], [1, a - 1], x)


def hp(x):
    return np.diff(x, prepend=0.0)


def hz(semi):
    return 440.0 * 2 ** (semi / 12)


def k808(freq, dur):
    t = tv(dur)
    f = freq + 160 * np.exp(-t * 40)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR)
    env = np.exp(-t * 2.2) * np.minimum(1, t * 400)
    return np.tanh(body * env * 1.8) * 0.8


def snare():
    t = tv(0.3)
    return hp(rng.standard_normal(len(t))) * np.exp(-t * 16) * 0.32 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30) * 0.45


def clap():
    t = tv(0.25)
    n = hp(rng.standard_normal(len(t)))
    env = sum(np.exp(-np.clip(t - d, 0, None) * 40) * (t >= d) for d in (0, 0.012, 0.024))
    return n * env * 0.25


def hat(dur=0.05):
    t = tv(dur)
    return hp(hp(rng.standard_normal(len(t)))) * np.exp(-t * 80) * 0.11


def pluck(freq, dur=0.3):
    t = tv(dur)
    saw = 2 * ((t * freq) % 1) - 1
    return lp(saw, 0.12) * np.exp(-t * 9) * np.minimum(1, t * 500) * 0.16


def ding(freq):
    t = tv(0.9)
    s = sum(a * np.sin(2 * np.pi * freq * m * t) * np.exp(-t * dd) for m, a, dd in
            [(1, 1.0, 4), (2.76, 0.45, 7), (5.4, 0.25, 11), (2.0, 0.3, 6)])
    return s * np.minimum(1, t * 800) * 0.2


def tick():
    t = tv(0.035)
    return np.sin(2 * np.pi * 2300 * t) * np.exp(-t * 140) * 0.16


def pop():
    t = tv(0.12)
    return np.sin(2 * np.pi * np.cumsum(380 + 900 * t / 0.12) / SR) * np.exp(-t * 35) * 0.3


def whoosh(dur=0.3):
    t = tv(dur)
    x = t / dur
    out = np.zeros(len(t))
    noise = rng.standard_normal(len(t))
    for a, w in ((0.03, 1 - x), (0.15, x)):
        out += lp(noise, a) * w
    return out * np.sin(np.pi * x) ** 1.5 * 0.55


def impact():
    t = tv(0.8)
    boom = np.sin(2 * np.pi * np.cumsum(36 + 130 * np.exp(-t * 22)) / SR) * np.exp(-t * 4.5)
    return boom * 0.9 + lp(rng.standard_normal(len(t)), 0.25) * np.exp(-t * 16) * 0.35


def riser(dur):
    t = tv(dur)
    x = t / dur
    noise = lp(rng.standard_normal(len(t)), 0.05) * (1 - x) + lp(rng.standard_normal(len(t)), 0.4) * x
    return noise * x ** 2 * 0.4


def sparkle(base):
    out = np.zeros(int(1.0 * SR))
    for i, semi in enumerate((0, 4, 7, 12, 16)):
        put(out, ding(base * 2 ** (semi / 12)) * 0.5, i * 0.06)
    return out


def build_audio(name, total, shift):
    tl = timeline(name)
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    hook, segs, cta = tl["hook"], tl["segs"], tl["cta"]
    drop = hook                                   # beat drops when the countdown starts
    cta0 = hook + sum(segs)
    beat = 60 / 140
    roots = [-33, -36, -31, -29]                  # A, F#, C, D (one bar each)
    melody = [12, 15, 19, 15, 12, 10, 7, 10]     # A minor pentatonic-ish
    b = 0
    while b * beat < total:
        at = b * beat
        bar, pos = divmod(b, 4)
        root = roots[bar % 4] + shift
        full = at >= drop
        # plucked melody throughout (filtered feel in the hook)
        for e in range(2):
            put(music, pluck(hz(root + 36 + melody[(b * 2 + e) % 8])), at + e * beat / 2, 0.6 if full else 0.9)
        if full:
            if pos in (0,) or (pos == 2 and bar % 2):
                put(music, k808(hz(root), beat * (2 if pos == 0 else 1)), at, 1.0)
            if pos == 1 and bar % 2 == 0:
                put(music, k808(hz(root), beat * 0.9), at + beat / 2, 0.9)
            if pos == 2:
                put(music, snare(), at, 1.0)
                put(music, clap(), at, 1.0)
            roll = pos == 3 and bar % 2 == 1
            steps = 6 if roll else 2
            for s in range(steps):
                put(music, hat(), at + s * beat / steps, 1.0 if s % 2 == 0 else 0.7)
        else:
            put(music, hat(), at + beat / 2, 0.6)
        b += 1
    put(music, riser(hook - 0.2), 0.2, 0.6)
    put(music, riser(1.2), cta0 - 1.2, 0.8)

    # voiceover
    starts = [0.12] + list(hook + 0.1 + np.cumsum([0] + segs[:-1])) + [cta0 + 0.1]
    for i, st in enumerate(starts):
        put(vo, np.load(f"{HERE}/vo/{name}_{i}.npy"), st, 1.0)

    # sfx
    vlen = tl["vo"][0]
    for at in (0.0, 0.12 + vlen * 0.30, 0.12 + vlen * 0.50):
        put(sfx, whoosh(0.2), max(0, at - 0.12), 0.7)
        put(sfx, impact(), at, 0.45)
    put(sfx, impact(), drop, 0.9)
    days = [0] + [d for d, _ in R.VIDEOS[name]["miles"]]
    for i, st in enumerate(starts[1:6]):
        nt = min(8, days[i + 1] - days[i])
        for j in range(nt):
            put(sfx, tick(), st + 0.45 * (j / max(1, nt)) ** 0.6, 1.0)
        put(sfx, ding(hz(3 + 2 * i + shift)), st + 0.45, 0.7)
    put(sfx, sparkle(hz(15 + shift)), starts[5] + 0.5, 0.8)
    put(sfx, impact(), cta0, 0.7)
    put(sfx, whoosh(0.22), cta0 + 0.32, 0.7)
    put(sfx, pop(), cta0 + 0.9, 0.8)

    # duck music + sfx under the voice
    env = lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.55 * np.clip(env * 3, 0, 1)
    mix = music * 0.5 * duck + sfx * 0.6 * (1 - 0.3 * np.clip(env * 3, 0, 1)) + vo * 1.0
    fl = int(0.3 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.2)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{HERE}/audio/{name}_v3.wav"
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


SHIFT = dict(pushups=0, squats=2, plank=-2, deadhang=3, pullups=-3, wallsit=5)

if __name__ == "__main__":
    mode, names = sys.argv[1], sys.argv[2:] or list(R.VIDEOS)
    os.makedirs(f"{HERE}/audio", exist_ok=True)
    os.makedirs(f"{HERE}/final3", exist_ok=True)
    if mode == "vo":
        make_vo(names)
    elif mode == "render":
        for name in names:
            silent, total = render_video(name)
            wav = build_audio(name, total, SHIFT[name])
            final = f"{HERE}/final3/{name}-30-days.mp4"
            subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a",
                                   "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
                                   "-ar", "44100", "-shortest", "-movflags", "+faststart", final[:-4] + ".tmp.mp4"])
            os.replace(final[:-4] + ".tmp.mp4", final)
            print("done", final, "%.1fs" % total, flush=True)
