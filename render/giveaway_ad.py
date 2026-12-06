"""Ad for the Part 10 giveaway (posted as a Trial Reel to reach non-followers).
Scenes: A hook (GBP 1000 GIVEAWAY, coins), B teaser (Part 10 playing on a phone, hidden frames glimpsed but blurred,
never shown), C how to enter (3 steps), D dates + where to go. Key terms stay on screen as small print.
1080x1920, 30 fps.  usage: giveaway_ad.py vo | stills | render
"""
import json, math, os, subprocess, sys, wave
import numpy as np
import cairo
from PIL import Image, ImageDraw, ImageFilter
import reels2 as R
import make3 as M
import levels as L
import ranks as K
import skit as S
import anticheat as A

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_giveaway_ad"))
FINAL = os.path.join(OUT, "giveaway-ad.mp4")
SR = M.SR
FPS = R.FPS
PI = math.pi
GOLD = K.GOLD
SUS = A.SUS
PRIZE = "£1000"
LINES = ["I'm giving away a thousand pounds!",
         "Find all five hidden frames in part ten.",
         "Like, follow, and comment found five, with a mate tagged.",
         "Winner picked on December the fourteenth. Go to my page!"]
SPEEDS = [1.08, 1.1, 1.1, 1.1]
SMALL = ["16+ (under-18s need a parent's OK). Ends 13 Dec, 11:59pm UK.",
         "Full terms in the Part 10 caption. Not affiliated with Instagram."]
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def rnd(seed):
    x = math.sin(seed * 12.9898 + 78.233) * 43758.5453
    return x - math.floor(x)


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
    at, scenes, t = [], [], 0.0
    for i, ln in enumerate(lens):                      # each scene lasts as long as its line, plus a breath
        scenes.append(round(t, 3))
        at.append(round(t + (0.1 if i == 0 else 0.15), 3))
        t = at[-1] + ln + 0.2
    total = math.ceil((at[-1] + lens[-1] + 1.1) * 10) / 10
    json.dump(dict(vo=lens, at=at, scenes=scenes, total=total), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % total, [round(x, 2) for x in lens], "scenes", scenes)


# ---------- drawing ----------
def rrect(ctx, x, y, w, h, r):
    ctx.new_path()
    ctx.arc(x + w - r, y + r, r, -PI / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, PI / 2)
    ctx.arc(x + r, y + h - r, r, PI / 2, PI)
    ctx.arc(x + r, y + r, r, PI, 1.5 * PI)
    ctx.close_path()


def coin(ctx, x, y, r, spin):
    sx = max(0.12, abs(math.cos(spin)))
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(sx, 1.0)
    ctx.new_path(); ctx.arc(0, 0, r, 0, 2 * PI)
    g = cairo.RadialGradient(-r * 0.3, -r * 0.3, r * 0.1, 0, 0, r)
    g.add_color_stop_rgb(0, 1.0, 0.93, 0.55); g.add_color_stop_rgb(1, 0.85, 0.6, 0.1)
    ctx.set_source(g); ctx.fill_preserve()
    R.rgb(ctx, (150, 95, 10)); ctx.set_line_width(r * 0.12); ctx.stroke()
    ctx.new_path(); ctx.arc(0, 0, r * 0.72, 0, 2 * PI)
    R.rgb(ctx, (190, 125, 20), 0.8); ctx.set_line_width(r * 0.06); ctx.stroke()
    if sx > 0.45:
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(r * 1.05)
        e = ctx.text_extents("£")
        ctx.move_to(-e.width / 2 - e.x_bearing, e.height / 2)
        R.rgb(ctx, (150, 95, 10)); ctx.show_text("£")
    ctx.restore()


def coin_rain(ctx, t, n=26, start=0.0, top=-80):
    for i in range(n):
        delay = rnd(i + 11) * 1.4
        tt = t - start - delay
        if tt < 0:
            continue
        cycle = 1.6 + rnd(i + 23) * 0.8
        tt = tt % cycle
        x = 60 + rnd(i + 37) * 960 + 30 * math.sin(tt * 3 + i)
        y = top + (2100 - top) * (tt / cycle) ** 1.6
        coin(ctx, x, y, 34 + 22 * rnd(i + 51), tt * (6 + 4 * rnd(i + 61)) + i)


def coin_burst(ctx, te, cx, cy, n=18):
    for i in range(n):
        a = -PI / 2 + (rnd(i + 71) - 0.5) * 2.6
        sp = 900 + 700 * rnd(i + 83)
        x = cx + math.cos(a) * sp * te
        y = cy + math.sin(a) * sp * te + 1600 * te * te
        coin(ctx, x, y, 30 + 18 * rnd(i + 97), te * 14 + i)


def handle_pill(d, y):
    f = R.F(R.POP, 40)
    txt = "@swolestarter"
    w = d.textlength(txt, font=f) + 64
    d.rounded_rectangle([(R.W - w) / 2, y, (R.W + w) / 2, y + 66], 33, fill=R.TRACK, outline=GOLD, width=3)
    bb = d.textbbox((0, 0), txt, font=f)
    d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0], y + 33 - (bb[1] + bb[3]) / 2), txt, font=f, fill=R.WHITE)


def big_text(d, y_mid, txt, size, fill, stroke=10, shadow=14, maxw=980):
    size = int(size)
    f = R.F(R.ANTON, size)
    while d.textlength(txt, font=f) + 2 * stroke > maxw and size > 40:
        size -= 6
        f = R.F(R.ANTON, size)
    bb = d.textbbox((0, 0), txt, font=f, stroke_width=stroke)
    x = (R.W - (bb[2] - bb[0])) / 2 - bb[0]
    y = y_mid - (bb[1] + bb[3]) / 2
    d.text((x + shadow * 0.4, y + shadow), txt, font=f, fill=(0, 0, 0), stroke_width=stroke, stroke_fill=(0, 0, 0))
    d.text((x, y), txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=R.INK)


def small_print(d):
    for k, line in enumerate(SMALL):
        R.ctext(d, 1738 + k * 40, line, R.POP, 29, R.DIM)


def mascot(ctx, t, kind, floor, scale, xo=0.0):
    R.place(ctx, floor, scale, xo)
    if kind == "cheer":
        b = R.rep(t, 0.5) * 18
        pz = S.stand([(-170, -380 - b), (-150, -520 - b)], [(170, -380 - b), (150, -520 - b)], bob=-b * 0.3, look=(0, 0.1))
        L.draw_char(ctx, pz, 0.2, t)
    elif kind == "point":
        b = R.rep(t, 0.8) * 6
        pz = S.stand([(-96, -262), (-104, -178)], [(205, -372 - b), (262, -520 - b)], bob=-b, look=(0.0, 0.0))
        L.draw_char(ctx, pz, 0.1, t)
    else:
        pz, eff = S.flex(t)
        L.draw_char(ctx, pz, eff, t)
        K.crown_on_head(ctx, pz)
    ctx.restore()


_PREV = {}


def preview(f):
    """One frame of Part 10, never a hidden one, at phone-screen size."""
    while f in A.HIDDEN:
        f -= 1
    if f not in _PREV:
        _PREV.clear() if len(_PREV) > 8 else None
        _PREV[f] = A.clock_scene(f, f / FPS).resize((540, 960), Image.BILINEAR)
    return _PREV[f]


def phone(im, f, glitch):
    x0, y0 = 270, 640
    scr = preview(f)
    if glitch:                                        # a hidden frame flashes by, but it's pixelated: no spoilers
        scr = scr.resize((18, 32), Image.BILINEAR).resize((540, 960), Image.NEAREST)
        tint = Image.new("RGB", scr.size, SUS)
        scr = Image.blend(scr, tint, 0.35)
        dd = ImageDraw.Draw(scr)
        f1 = R.F(R.ANTON, 190)
        b1 = dd.textbbox((0, 0), "???", font=f1)
        dd.text(((540 - (b1[2] - b1[0])) / 2 - b1[0], 480 - (b1[1] + b1[3]) / 2), "???", font=f1, fill=R.WHITE)
        f2 = R.F(R.ANTON, 50)
        bb = dd.textbbox((0, 0), "HIDDEN FRAME ?/5", font=f2)
        dd.text(((540 - (bb[2] - bb[0])) / 2 - bb[0], 620), "HIDDEN FRAME ?/5", font=f2, fill=R.WHITE)
    mask = Image.new("L", (540, 960), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 539, 959], 40, fill=255)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([x0 - 18, y0 - 18, x0 + 540 + 18, y0 + 960 + 18], 58, fill=(30, 30, 36), outline=(90, 90, 100), width=4)
    im.paste(scr, (x0, y0), mask)


def scene_of(tl, t):
    s = tl["scenes"]
    for i in range(len(s) - 1, -1, -1):
        if t >= s[i]:
            return i, t - s[i]
    return 0, t


def draw(tl, f):
    t = f / FPS
    sc, ts = scene_of(tl, t)
    surf, ctx = R.frame()
    if sc == 0:                                       # A: the hook
        K.glow(ctx, 540, 760, 640, GOLD, 0.22)
        coin_rain(ctx, t, n=22)
        if ts < 0.9:
            coin_burst(ctx, ts, 540, 760)
        mascot(ctx, t, "cheer", 1660, 0.9)
    elif sc == 1:                                     # B: the teaser
        K.glow(ctx, 540, 1100, 620, SUS, 0.18)
    elif sc == 2:                                     # C: how to enter
        K.glow(ctx, 540, 900, 560, GOLD, 0.1)
        rrect(ctx, 70, 520, 940, 470, 36)
        R.rgb(ctx, R.TRACK, 0.92); ctx.fill()
        mascot(ctx, t, "point", 1660, 0.66)
    else:                                             # D: dates + where to go
        K.glow(ctx, 540, 700, 620, GOLD, 0.2)
        coin_rain(ctx, ts, n=16)
        mascot(ctx, t, "flex", 1660, 0.66)
    if 0 < ts < 0.12 and sc > 0:                      # a flash on each cut
        R.rgb(ctx, (255, 255, 255), 0.35 * (1 - ts / 0.12)); ctx.paint()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    handle_pill(d, 100)
    if sc == 0:
        s = 1.0 + 0.1 * math.exp(-ts * 9) * abs(math.cos(ts * 14)) if ts < 0.6 else 1.0
        big_text(d, 600, PRIZE, 330 * s, GOLD, stroke=12, shadow=18)
        big_text(d, 900, "GIVEAWAY", 170, R.WHITE, stroke=9, shadow=12)
    elif sc == 1:
        R.ctext(d, 200, "FIND THE 5", R.ANTON, 120, R.WHITE)
        d.rectangle([150, 344, 930, 480], fill=SUS)
        R.box_text(d, 344, 136, "HIDDEN FRAMES", R.ANTON, 118, R.WHITE, 740)
        R.ctext(d, 506, "in Part 10 on my page", R.POP, 52, GOLD)
        pf = 15 + int(ts * FPS * 1.6)
        g = (0.95 < ts < 1.08) or (1.9 < ts < 2.03)
        phone(im, pf, g)
        small_print(d)
    elif sc == 2:
        R.ctext(d, 210, "HOW TO ENTER", R.ANTON, 140, R.WHITE)
        v = tl["vo"][2]
        rows = [(0.0, "Find all 5 hidden frames in Part 10"), (0.12, "Like + follow @swolestarter"),
                (0.42, "Comment FOUND 5 + tag a mate")]
        for k, (at, txt) in enumerate(rows):
            if ts > 0.1 + v * at:
                cy = 600 + k * 150
                d.ellipse([110, cy - 44, 198, cy + 44], fill=R.ACC)
                nf = R.F(R.ANTON, 60)
                nb = d.textbbox((0, 0), str(k + 1), font=nf)
                d.text((154 - (nb[0] + nb[2]) / 2, cy - (nb[1] + nb[3]) / 2), str(k + 1), font=nf, fill=R.BG)
                tf = R.fit(d, txt, R.POP, 48, 770)
                tb = d.textbbox((0, 0), txt, font=tf)
                d.text((226 - tb[0], cy - (tb[1] + tb[3]) / 2), txt, font=tf, fill=R.WHITE)
        if ts > 0.1 + v * 0.42:
            R.ctext(d, 950, "Enter in the comments on Part 10", R.POP, 36, R.DIM)
        R.ctext(d, 1030, "WIN " + PRIZE, R.ANTON, 96, GOLD)
        small_print(d)
    else:
        R.ctext(d, 214, "ENDS 13 DEC", R.ANTON, 150, R.WHITE)
        d.rectangle([110, 400, 970, 560], fill=GOLD)
        R.box_text(d, 400, 160, "WINNER 14 DEC", R.ANTON, 140, R.BG, 820)
        if ts > 0.5:
            d.rounded_rectangle([100, 620, 980, 740], 26, fill=R.ACC)
            R.box_text(d, 620, 120, "FIND PART 10 ON MY PAGE", R.ANTON, 76, R.BG, 820)
        small_print(d)
    return im


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    beat = 0.5
    melody = [12, 15, 19, 22, 19, 15, 12, 10]
    roots = [-33, -29, -31, -36]
    bb = 0
    while bb * beat < total:                          # a bright hype loop
        at = bb * beat
        root = roots[(bb // 4) % 4]
        M.put(music, M.hat(), at, 0.7)
        M.put(music, M.hat(), at + beat / 2, 0.45)
        M.put(music, M.pluck(M.hz(root + 36 + melody[bb % 8])), at, 0.5)
        if bb % 2 == 0:
            M.put(music, M.k808(M.hz(root), beat * 1.6), at, 1.0)
        else:
            M.put(music, M.snare(), at, 0.9)
            M.put(music, M.clap(), at, 0.9)
        bb += 1
    M.put(sfx, M.impact(), 0.0, 1.0)                  # the slam
    for j in range(6):
        M.put(sfx, M.ding(M.hz(12 + 3 * (j % 3))), 0.05 + j * 0.09, 0.45)
    M.put(sfx, M.sparkle(M.hz(19)), 0.1, 0.7)
    for s in tl["scenes"][1:]:                        # a whoosh on each cut
        M.put(sfx, M.whoosh(0.3), s - 0.1, 0.7)
    s1 = tl["scenes"][1]
    for g in (0.95, 1.9):                             # glitches on the teaser
        M.put(sfx, A.glitch(), s1 + g, 0.5)
    s3 = tl["scenes"][3]
    M.put(sfx, M.impact(), s3, 0.7)
    M.put(sfx, M.sparkle(M.hz(22)), s3 + 0.05, 0.6)
    for i, st in enumerate(tl["at"]):
        M.put(vo, np.load(f"{OUT}/vo_{i}.npy"), st, 1.0)
    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    on = np.clip(env * 3, 0, 1)
    on = np.maximum(on, np.concatenate([on[int(0.12 * SR):], np.zeros(int(0.12 * SR))]))
    bed = music * 0.42 * (1 - 0.86 * on) + sfx * 0.55 * (1 - 0.6 * on)
    mix = bed + vo
    for i, st in enumerate(tl["at"]):
        a, b_ = int(st * SR), int((st + tl["vo"][i]) * SR)
        m = on[a:b_] > 0.5
        snr = 20 * np.log10(np.sqrt(np.mean(vo[a:b_][m] ** 2)) / (np.sqrt(np.mean(bed[a:b_][m] ** 2)) + 1e-9))
        print("line %d: voice %.1f dB over the background" % (i, snr))
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{OUT}/ad.wav"
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


def render():
    tl = timeline()
    frames = round(tl["total"] * FPS)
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
    print("done", FINAL, "%.1fs" % total)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        sc = tl["scenes"]
        fr = [0, 4, 12, round((sc[1] + 0.5) * FPS), round((sc[1] + 1.0) * FPS), round((sc[1] + 2.4) * FPS),
              round((sc[2] + 0.4) * FPS), round((sc[3] - 0.3) * FPS), round((sc[3] + 0.3) * FPS),
              round((sc[3] + 1.5) * FPS), round(tl["total"] * FPS) - 1]
        tiles = [draw(tl, f) for f in fr]
        tw, th = 216, 384
        s = Image.new("RGB", (tw * 6, th * 2), (60, 60, 60))
        for k_, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k_ % 6) * tw + 2, (k_ // 6) * th + 2))
        s.save(f"{OUT}/sheet.png")
        print("frames", fr)
    elif mode == "render":
        render()
