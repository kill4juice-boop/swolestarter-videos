"""Shared helpers for the pick-one batch (squad, slot, arc, plankwith, gaz).
Voiceover, trap groove, ducked mix, ffmpeg encode/mux, contact sheets, colour emoji, speech bubbles.
"""
import math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import reels2 as R
import make3 as M

HERE = os.path.dirname(os.path.abspath(__file__))
SR, FPS, W, H = M.SR, R.FPS, R.W, R.H
FONT_DIR = os.environ.get("FONT_DIR", f"{HERE}/fonts")
GOLD = (255, 204, 51)
GREEN = (80, 220, 120)
RED = (255, 64, 40)
RANK_COL = dict(NPC=(150, 152, 165), BRONZE=(214, 134, 62), SILVER=(205, 212, 224), GOLD=GOLD,
                PLATINUM=(70, 224, 200), DIAMOND=(96, 180, 255), MASTER=(190, 112, 255), BOSS=RED)


def font_path(name, *fallbacks):
    for p in [f"{FONT_DIR}/{name}", *fallbacks]:
        if os.path.exists(p):
            return p
    sys.exit(f"missing font {name}")


EMOJI = font_path("NotoColorEmoji.ttf", "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf")
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


# ---------- voice ----------
def make_vo(out, lines, speeds=1.25, voices=None, lang="en-gb"):
    """lines -> out/vo_i.npy; returns the length of each line in seconds."""
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    lens = []
    for i, line in enumerate(lines):
        sp = speeds[i] if isinstance(speeds, (list, tuple)) else speeds
        vc = (voices[i] if voices else None) or M.VOICE
        s, sr = k.create(line, voice=vc, speed=sp, lang=lang)
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(f"{out}/vo_{i}.npy", s)
        lens.append(len(s) / SR)
    return lens


def vo(out, i):
    return np.load(f"{out}/vo_{i}.npy")


# ---------- music + sfx ----------
ROOTS = (-33, -36, -31, -29)
MELODY = (12, 15, 19, 15, 12, 10, 7, 10)


def groove(music, t0, t1, beat, hot=lambda at: False, gain=1.0, roots=ROOTS, melody=MELODY, drums=True):
    """The trap groove from the rank checks: plucks, 808 on 1 and 3, snare+clap on 2 and 4, hats."""
    b = 0
    while t0 + b * beat < t1 - 1e-6:
        at = t0 + b * beat
        bar, pos = divmod(b, 4)
        root = roots[bar % len(roots)]
        for e in range(2):
            M.put(music, M.pluck(M.hz(root + 36 + melody[(b * 2 + e) % len(melody)])), at + e * beat / 2, 0.6 * gain)
        if drums:
            h = hot(at)
            if pos in (0, 2) or h:
                M.put(music, M.k808(M.hz(root), beat * (1.6 if pos in (0, 2) else 0.9)), at, gain)
            if pos in (1, 3):
                M.put(music, M.snare(), at, gain)
                M.put(music, M.clap(), at, gain)
            steps = 6 if (pos == 3 and bar % 2 == 1) else (4 if h else 2)
            for s in range(steps):
                M.put(music, M.hat(), at + s * beat / steps, (1.0 if s % 2 == 0 else 0.7) * gain)
        else:
            M.put(music, M.hat(), at + beat / 2, 0.6 * gain)
        b += 1


def chirp(f0, f1, dur=0.14):
    t = M.tv(dur)
    f = f0 + (f1 - f0) * (t / dur) ** 0.7
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, t * 300) * np.exp(-t * 9) * 0.3


def blip(freq):
    t = M.tv(0.03)
    return np.sin(2 * np.pi * freq * t) * np.exp(-t * 150) * 0.14


def stab(freqs, dur=0.8):
    t = M.tv(dur)
    s = sum(2 * ((t * f) % 1) - 1 for f in freqs)
    return M.lp(s, 0.2) * np.exp(-t * 5) * np.minimum(1, t * 400) * 0.12


def buzzer(dur=0.45):
    t = M.tv(dur)
    s = sum(np.sign(np.sin(2 * np.pi * f * t)) for f in (110, 116.5))
    return M.lp(s, 0.25) * np.minimum(1, t * 300) * np.exp(-t * 3) * 0.16


def heartbeat():
    out = np.zeros(int(0.5 * SR))
    for at, g in ((0.0, 1.0), (0.16, 0.7)):
        M.put(out, M.k808(52, 0.25) * g, at)
    return out


def drumroll(dur):
    out = np.zeros(int(dur * SR) + 1)
    n = int(dur / 0.045)
    for i in range(n):
        M.put(out, M.snare() * (0.25 + 0.75 * i / max(1, n - 1)) * 0.6, i * 0.045)
    return out


def mix_write(music, sfx, voice, path, mg=0.5, sg=0.6, fade=0.25):
    env = M.lp(np.abs(voice), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.55 * np.clip(env * 3, 0, 1)
    mix = music * mg * duck + sfx * sg * (1 - 0.3 * np.clip(env * 3, 0, 1)) + voice
    fl = int(fade * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.2)
    mix /= np.max(np.abs(mix)) / 0.89
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return path


# ---------- video ----------
def encode(draw, nframes, path):
    tmp = path[:-4] + ".tmp.mp4"
    p = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for f in range(nframes):
        p.stdin.write(draw(f).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("ffmpeg failed")
    os.replace(tmp, path)


def mux(silent, wav, final):
    tmp = final[:-4] + ".tmp.mp4"
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.70:level=false", "-c:a", "aac", "-b:a", "192k",
                           "-ar", "44100", "-shortest", "-movflags", "+faststart", tmp])
    os.replace(tmp, final)


def sheet(tiles, path, cols=6):
    tw, th = 216, 384
    rows = math.ceil(len(tiles) / cols)
    s = Image.new("RGB", (tw * cols, th * rows), (60, 60, 60))
    for k, im in enumerate(tiles):
        s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k % cols) * tw + 2, (k // cols) * th + 2))
    s.save(path)


# ---------- emoji + text ----------
_EC = {}


def emoji(ch, size):
    key = (ch, int(size))
    if key not in _EC:
        f = ImageFont.truetype(EMOJI, 109)
        im = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((20, 20), ch, font=f, embedded_color=True)
        im = im.crop(im.getbbox())
        k = size / max(im.size)
        _EC[key] = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    return _EC[key]


def put_emoji(im, ch, cx, cy, size, rot=0.0):
    e = emoji(ch, size)
    if rot:
        e = e.rotate(rot, resample=Image.BICUBIC, expand=True)
    im.paste(e, (int(cx - e.width / 2), int(cy - e.height / 2)), e)


def ctext_e(im, d, y, txt, path, size, fill, emo=None, maxw=940, stroke=0, cx=None):
    """Centred text with an optional colour emoji after it. y is the top of the text box."""
    gap = size * 0.22
    es = size * 0.92
    f = R.fit(d, txt, path, size, maxw - ((es + gap) if emo else 0))
    bb = d.textbbox((0, 0), txt, font=f)
    tw = bb[2] - bb[0]
    total = tw + ((es + gap) if emo else 0)
    x = (cx if cx is not None else W / 2) - total / 2
    d.text((x - bb[0], y - bb[1]), txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=R.BG if stroke else None)
    if emo:
        put_emoji(im, emo, x + tw + gap + es / 2, y + (bb[3] - bb[1]) / 2, es)
    return bb[3] - bb[1]


def bubble(im, d, x, y, txt, size=44, tail=(0, 1), fill=(255, 255, 255), col=R.INK, emo=None, maxw=430):
    """Speech bubble centred on (x, y); tail points from the bubble towards tail=(dx, dy) direction."""
    f = R.F(R.POP, size)
    lines = R.wrap(d, txt, f, maxw)
    lh = size * 1.18
    tw = max(d.textlength(l, font=f) for l in lines) + (size * 1.35 if emo else 0)
    bw, bh = tw + size * 1.2, lh * len(lines) + size * 0.7
    x0, y0 = x - bw / 2, y - bh / 2
    tx, ty = x + tail[0] * bw * 0.3, y + bh / 2 - 4
    tip = (x + tail[0] * bw * 0.45 + tail[1] * 0, y + bh / 2 + size * 0.9)
    d.polygon([(tx - size * 0.45, ty), (tx + size * 0.45, ty), tip], fill=col)
    d.rounded_rectangle([x0 - 5, y0 - 5, x0 + bw + 5, y0 + bh + 5], int(size * 0.6) + 5, fill=col)
    d.polygon([(tx - size * 0.45 + 7, ty - 6), (tx + size * 0.45 - 7, ty - 6), (tip[0], tip[1] - 12)], fill=fill)
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], int(size * 0.6), fill=fill)
    for i, l in enumerate(lines):
        lw = d.textlength(l, font=f) + (size * 1.35 if emo and i == len(lines) - 1 else 0)
        bb = d.textbbox((0, 0), l, font=f)
        lx = x - lw / 2
        ly = y0 + size * 0.35 + i * lh
        d.text((lx - bb[0], ly + (lh - (bb[3] - bb[1])) / 2 - bb[1]), l, font=f, fill=col)
        if emo and i == len(lines) - 1:
            put_emoji(im, emo, lx + d.textlength(l, font=f) + size * 0.8, ly + lh / 2, size * 0.95)


def rank_row(ctx_fn, d, name, col, cy, size, boss=False, maxw=620):
    """Returns (x0, br, font) so the caller can draw the badge (cairo) before the name (PIL)."""
    f = R.fit(_D, name, R.ANTON, size, maxw)
    tw = _D.textlength(name, font=f)
    br = size * 0.39
    x0 = (W - (2 * br + size * 0.23 + tw)) / 2
    return x0, br, f


def counter(d, txt, y_bottom, size, col):
    f = R.F(R.ANTON, size)
    bb = d.textbbox((0, 0), txt, font=f)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], y_bottom - bb[3]), txt, font=f, fill=col)
