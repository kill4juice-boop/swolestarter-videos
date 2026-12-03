"""swolestarter: "5 body facts that sound FAKE" reel.
Usage: python factvid.py vo      -> writes voiceover clips (kokoro, bm_george)
       python factvid.py render  -> renders out_facts/body-facts.mp4
       python factvid.py preview 30,90,...  -> PNG frames
"""
import math, os, sys, json, subprocess, wave
import numpy as np, cairo, cv2
from PIL import Image

try:
    import pausegame as P
except ImportError:
    import pause as P

W, H, FPS = P.W, P.H, P.FPS
HERE = os.path.dirname(os.path.abspath(__file__))
TTS = os.environ.get("TTS_DIR", os.path.join(HERE, "tts"))
OUT = os.environ.get("OUT_DIR", "out_facts")
WHITE, YEL, BLACK = P.WHITE, P.YEL, P.BLACK
VOICE, SPEED, SR = "bm_george", 1.3, 24000

# (kind, voiceover line, headline lines, sub line)
SEGMENTS = [
    ("hook", "Five body facts that sound fake. Number five is crazy.",
     [[("5 body facts that", WHITE)], [("sound ", WHITE), ("FAKE", YEL), ("emoji", "1f92f")]],
     [[("#5 is crazy", WHITE), ("emoji", "1f440")]]),
    ("bum", "Your biggest muscle? It's your bum.",
     [[("Your ", WHITE), ("BIGGEST", YEL), (" muscle", WHITE)], [("is your BUM", WHITE), ("emoji", "1f633")]],
     None),
    ("pull", "Your muscles can't push. They only pull, even in a push-up.",
     [[("Your muscles can’t", WHITE)], [("PUSH", YEL), (". Only ", WHITE), ("PULL", YEL), ("emoji", "1f92f")]],
     [[("Even a push-up is muscles", WHITE)], [("pulling on your bones", WHITE)]]),
    ("tall", "You're about one centimetre taller in the morning. Your spine squashes down all day.",
     [[("You’re ~1 cm ", WHITE), ("TALLER", YEL)], [("in the morning", WHITE), ("emoji", "2600")]],
     [[("Your spine squashes down", WHITE)], [("through the day", WHITE)]]),
    ("ear", "Your smallest muscle is in your ear. It's about one millimetre long.",
     [[("Your ", WHITE), ("SMALLEST", YEL), (" muscle", WHITE)], [("is in your EAR", WHITE), ("emoji", "1f442")]],
     [[("It’s only about 1 mm long", WHITE)]]),
    ("space", "Astronauts can lose up to twenty percent of their muscle in just five to eleven days in space.",
     [[("Astronauts can lose up", WHITE)], [("to ", WHITE), ("20%", YEL), (" of their muscle", WHITE)]],
     [[("in just 5–11 days in space", WHITE), ("emoji", "1f680")]]),
    ("end", "Which one shocked you? Follow for more.",
     [[("Which one", WHITE)], [("shocked you?", WHITE), ("emoji", "1f447")]],
     None),
]


# ---------- voiceover ----------
def make_vo():
    from kokoro_onnx import Kokoro
    import soundfile as sf
    k = Kokoro(os.path.join(TTS, "kokoro.onnx"), os.path.join(TTS, "voices.bin"))
    os.makedirs(OUT, exist_ok=True)
    lens = []
    for i, seg in enumerate(SEGMENTS):
        s, sr = k.create(seg[1], voice=VOICE, speed=SPEED, lang="en-gb")
        sf.write(f"{OUT}/vo_{i}.wav", s, sr)
        lens.append(len(s) / sr)
    json.dump(lens, open(f"{OUT}/vo_lens.json", "w"))
    print("vo lengths", [round(x, 2) for x in lens], "total", round(sum(lens), 2))


def timeline():
    lens = json.load(open(f"{OUT}/vo_lens.json"))
    pads = [0.35, 0.45, 0.45, 0.45, 0.45, 0.6, 1.4]
    durs = [max(1.6, l + p) for l, p in zip(lens, pads)]
    frames = [int(round(d * FPS)) for d in durs]
    starts = np.cumsum([0] + frames)
    return frames, starts, lens


# ---------- drawing helpers ----------
def grad_bg(top, bottom, rays=None):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *P.hx(top)); g.add_color_stop_rgb(1, *P.hx(bottom))
    ctx.rectangle(0, 0, W, H); ctx.set_source(g); ctx.fill()
    if rays:   # soft sunburst behind the character
        ctx.save(); ctx.translate(540, 1150)
        for i in range(18):
            ctx.save(); ctx.rotate(i * math.pi / 9)
            ctx.move_to(0, 0); ctx.line_to(-90, -1500); ctx.line_to(90, -1500); ctx.close_path()
            P.setc(ctx, P.hx(rays, 0.10)); ctx.fill(); ctx.restore()
        ctx.restore()
    # floor
    ctx.rectangle(0, 1460, W, H - 1460); P.setc(ctx, P.hx("000000", 0.12)); ctx.fill()
    return P.surf_to_rgb(surf).astype(np.float32) / 255


def space_bg():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *P.hx("070B24")); g.add_color_stop_rgb(1, *P.hx("1C1450"))
    ctx.rectangle(0, 0, W, H); ctx.set_source(g); ctx.fill()
    rng = np.random.default_rng(5)
    for _ in range(220):
        ctx.arc(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1, 3.2), 0, 2 * math.pi)
        P.setc(ctx, P.hx("FFFFFF", rng.uniform(0.3, 1))); ctx.fill()
    # planet
    rg = cairo.RadialGradient(880, 1650, 40, 900, 1700, 420)
    rg.add_color_stop_rgb(0, *P.hx("4FA3FF")); rg.add_color_stop_rgb(1, *P.hx("1B3F9E"))
    ctx.arc(900, 1720, 400, 0, 2 * math.pi); ctx.set_source(rg); ctx.fill()
    ctx.arc(150, 1000, 60, 0, 2 * math.pi); P.setc(ctx, P.hx("C9B8FF")); ctx.fill()
    return P.surf_to_rgb(surf).astype(np.float32) / 255


def char_layer(x, y, s, ph, flex=False, rot=0.0, helmet=False):
    def draw(ctx):
        P.draw_swole(ctx, ph, flex=flex)
        if helmet:
            ctx.arc(0, -548, 175, 0, 2 * math.pi)
            P.setc(ctx, P.hx("BFE6FF", 0.22)); ctx.fill_preserve()
            P.setc(ctx, P.hx("FFFFFF", 0.9)); ctx.set_line_width(9); ctx.stroke()
            ctx.arc(0, -548, 150, math.pi * 1.1, math.pi * 1.45)
            P.setc(ctx, P.hx("FFFFFF", 0.8)); ctx.set_line_width(14); ctx.stroke()
    return P.render_char(draw, x, y, s, rot)


def put_char(fr, x, y, s, ph, **kw):
    rgb, a, border = char_layer(x, y, s, ph, **kw)
    fr = P.shadow_into(fr, x, y, s, 120) if not kw.get("helmet") else fr
    fr = fr * (1 - border) + border
    return fr * (1 - a) + rgb


def arrow_layer(p0, p1, color="FF3B3B", width=16, head=46):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    end = (p1[0] - math.cos(ang) * head * 0.6, p1[1] - math.sin(ang) * head * 0.6)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for w, c in ((width + 12, "000000"), (width, color)):
        ctx.move_to(*p0); ctx.line_to(*end); P.setc(ctx, P.hx(c)); ctx.set_line_width(w); ctx.stroke()
    ctx.save(); ctx.translate(*p1); ctx.rotate(ang)
    P.poly(ctx, [(0, 0), (-head, -head * 0.6), (-head, head * 0.6)])
    P.fs(ctx, P.hx(color), out=P.hx("000000"), lw=6); ctx.restore()
    a = np.ndarray((H, W, 4), np.uint8, surf.get_data()).astype(np.float32) / 255
    return a[..., [2, 1, 0, 3]]


def ease_pop(t, dur=0.22, amt=0.18):
    if t >= dur: return 1.0
    u = t / dur
    return 1 + amt * (1 - u) * math.cos(u * math.pi * 1.5)


def progress_pill(idx):
    return P.pill([(f"FACT {idx}/5", BLACK)], 46, YEL, txt_col=BLACK)


# ---------- build ----------
def build(preview=None):
    frames, starts, lens = timeline()
    total = int(starts[-1])
    bgs = {
        "hook": grad_bg("FF8A3D", "C2410C", rays="FFFFFF"),
        "bum": grad_bg("FFB347", "E8590C", rays="FFFFFF"),
        "pull": grad_bg("3BA0FF", "1849B8", rays="FFFFFF"),
        "tall": grad_bg("9B7BFF", "4B2BB3", rays="FFFFFF"),
        "ear": grad_bg("2FD6B5", "0E7C74", rays="FFFFFF"),
        "space": space_bg(),
        "end": grad_bg("2B2F3A", "0F1116", rays="FFD84A"),
    }
    heads, subs = [], []
    for kind, _, head, sub in SEGMENTS:
        heads.append(P.text_block(head, 96 if kind != "hook" else 120))
        subs.append(P.text_block(sub, 58) if sub else None)
    pills = [progress_pill(i) for i in range(1, 6)]
    label_glute = P.pill([("GLUTEUS MAXIMUS", WHITE)], 40, (255, 59, 59, 255))
    label_pull = [P.text_block([[("PULL", YEL)]], 64)]
    label_morning = P.pill([("MORNING", BLACK), ("emoji", "2600")], 38, YEL, txt_col=BLACK)
    label_night = P.pill([("NIGHT", WHITE), ("emoji", "1f319")], 38, (40, 40, 70, 255))
    label_cm = P.text_block([[("+1 cm", YEL)]], 56)
    label_mm = P.pill([("STAPEDIUS · ~1 mm", WHITE)], 38, (14, 124, 116, 255))
    follow = P.pill([("FOLLOW for more", BLACK), ("emoji", "1f92f")], 60, YEL, txt_col=BLACK)
    L_arrow_glute = arrow_layer((250, 1160), (440, 1255))
    L_arrows_pull = arrow_layer((255, 975), (350, 1045), "FFD400", 12, 36)
    L_arrows_pull2 = arrow_layer((825, 975), (730, 1045), "FFD400", 12, 36)

    def seg_at(g):
        i = int(np.searchsorted(starts, g, side="right") - 1)
        return i, g - starts[i]

    def frame(g):
        i, lf = seg_at(g)
        kind = SEGMENTS[i][0]
        t = lf / FPS
        fr = bgs[kind].copy()
        ph = 2 * math.pi * (g / FPS) * 1.2
        pop = ease_pop(t)
        cs = 0.95 * ease_pop(t, 0.3, 0.12)
        if kind in ("hook", "bum"):
            fr = put_char(fr, 540, 1450, cs, ph, flex=(kind == "hook"))
        elif kind == "ear":
            fr = put_char(fr, 430, 1450, cs, ph)
        elif kind == "pull":
            fr = put_char(fr, 540, 1450, cs, ph, flex=True)
        elif kind == "tall":
            fr = put_char(fr, 330, 1450, 0.80, ph + 1.0, flex=False)
            fr = put_char(fr, 760, 1450, 0.77, ph + 2.0, flex=False)
        elif kind == "space":
            yy = 1350 + 30 * math.sin(t * 2.2)
            fr = put_char(fr, 540, yy, 0.92, 0.0, flex=True, rot=0.12 * math.sin(t * 1.4), helmet=True)
        elif kind == "end":
            fr = put_char(fr, 540, 1450, 0.92 * ease_pop(t, 0.3, 0.12), ph, flex=True)
        # props / labels
        items = []
        if kind == "bum" and t > 0.35:
            fr = P.comp(fr, L_arrow_glute)
            items.append((label_glute, 260, 1060))
        if kind == "pull" and t > 0.3:
            fr = P.comp(fr, L_arrows_pull); fr = P.comp(fr, L_arrows_pull2)
            items += [(label_pull[0], 250, 930), (label_pull[0], 830, 930)]
        if kind == "tall":
            top_m = 1450 - 0.80 * 673; top_n = 1450 - 0.77 * 673
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
            ctx.set_dash([18, 12]); ctx.set_line_width(6)
            for yv in (top_m, top_n):
                ctx.move_to(150, yv); ctx.line_to(960, yv)
            P.setc(ctx, P.hx("FFFFFF", 0.9)); ctx.stroke()
            a = np.ndarray((H, W, 4), np.uint8, surf.get_data()).astype(np.float32) / 255
            fr = P.comp(fr, a[..., [2, 1, 0, 3]])
            items += [(label_morning, 330, 1505), (label_night, 760, 1505), (label_cm, 905, (top_m + top_n) / 2 - 42)]
        if kind == "ear" and t > 0.35:
            # magnifier: zoom on the character's right ear
            S0 = cs
            bob = -14 * abs(math.sin(ph)) + 6
            ly = -540 + bob
            ex, ey = 430 + 122 * S0, 1450 + ly * S0
            S = S0 * 2.2
            cx, cy, R = 815, 900, 160
            big = put_char(np.ones((H, W, 3), np.float32) * np.array(P.hx("8FF0DC"), np.float32),
                           cx - 122 * S, cy - ly * S, S, ph)
            mask = np.zeros((H, W), np.uint8); cv2.circle(mask, (cx, cy), R, 255, -1, cv2.LINE_AA)
            m = mask.astype(np.float32)[..., None] / 255
            fr = fr * (1 - m) + big * m
            ring = np.zeros((H, W), np.uint8)
            cv2.circle(ring, (cx, cy), R, 255, 14, cv2.LINE_AA)
            cv2.line(ring, (int(cx - R * 0.7), int(cy + R * 0.7)), (int(cx - R * 1.25), int(cy + R * 1.25)), 255, 30, cv2.LINE_AA)
            r = ring.astype(np.float32)[..., None] / 255
            fr = fr * (1 - r) + r * np.array(P.hx("1E1E1E"), np.float32)
            ring_line = np.zeros((H, W), np.uint8); cv2.line(ring_line, (int(ex) + 18, int(ey)), (cx - R + 10, cy + 40), 255, 6, cv2.LINE_AA)
            rl = ring_line.astype(np.float32)[..., None] / 255
            fr = fr * (1 - rl) + rl
            items.append((label_mm, cx, cy + R + 60))
        # text
        hy = 470 if kind != "hook" else 520
        if kind == "end":
            hy = 420
        items.append((P.scaled(heads[i], pop), 540, hy))
        if subs[i] is not None and t > 0.25:
            items.append((subs[i], 540, hy + heads[i].height / 2 + subs[i].height / 2 - 10))
        if 1 <= i <= 5:
            items.append((pills[i - 1], 540, 250))
        if kind == "end":
            k = 1.0 + 0.05 * math.sin(2 * math.pi * t * 1.5)
            if t > 0.3: items.append((P.scaled(follow, k), 540, 690))
        fr = P.comp(fr, P.overlay_layer(items))
        if i > 0 and lf < 3:
            a = (0.8, 0.45, 0.15)[lf]; fr = fr * (1 - a) + a
        return (np.clip(fr, 0, 1) * 255 + 0.5).astype(np.uint8)

    os.makedirs(OUT, exist_ok=True)
    print("segments (s):", [round(f / FPS, 2) for f in frames], "total", round(total / FPS, 2))
    if preview is not None:
        for g in preview:
            Image.fromarray(frame(g)).save(f"{OUT}/facts_g{g:03d}.png")
        return
    tmp = f"{OUT}/video.tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "18", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for g in range(total):
        p.stdin.write(frame(g).tobytes())
    p.stdin.close(); assert p.wait() == 0
    os.replace(tmp, f"{OUT}/video.mp4")
    make_audio(frames, starts, lens)
    tmp2 = f"{OUT}/body-facts.tmp.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{OUT}/video.mp4", "-i", f"{OUT}/audio.wav",
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
                    "-movflags", "+faststart", tmp2], check=True)
    os.replace(tmp2, f"{OUT}/body-facts.mp4")


def make_audio(frames, starts, lens):
    import soundfile as sf
    sr = 44100; total = starts[-1] / FPS; n = int(sr * total) + sr
    out = np.zeros(n, np.float32); rng = np.random.default_rng(2)
    # light beat, 100 bpm
    bpm = 100; beat = 60 / bpm
    for k, t0 in enumerate(np.arange(0, total, beat / 2)):
        a = int(t0 * sr)
        if k % 2 == 0:   # kick
            L = int(sr * 0.18); tt = np.arange(L) / sr
            f = 50 + 90 * np.exp(-tt / 0.03)
            kick = np.sin(2 * math.pi * np.cumsum(f) / sr) * np.exp(-tt / 0.09) * 0.30
            out[a:a + L] += kick[: n - a]
        L = int(sr * 0.03); tt = np.arange(L) / sr
        hat = rng.standard_normal(L) * np.exp(-tt / 0.006) * 0.035
        hat = np.diff(np.concatenate([[0], hat]))
        out[a:a + L] += hat[: n - a]
    # whoosh + pop at each segment change
    for s in starts[1:-1]:
        t0 = s / FPS
        L = int(sr * 0.35); tt = np.arange(L) / sr
        env = np.sin(np.pi * tt / tt[-1]) ** 2
        wh = np.convolve(rng.standard_normal(L), np.ones(30) / 30, mode="same") * env * 0.9
        a = max(0, int((t0 - 0.2) * sr)); out[a:a + L] += wh[: n - a]
    # voiceover (resampled 24k -> 44.1k), ducking the beat
    vo = np.zeros(n, np.float32)
    for i, s in enumerate(starts[:-1]):
        v, vsr = sf.read(f"{OUT}/vo_{i}.wav", dtype="float32")
        if v.ndim > 1: v = v.mean(1)
        x = np.interp(np.arange(int(len(v) * sr / vsr)) * vsr / sr, np.arange(len(v)), v)
        a = int((s / FPS + 0.12) * sr)
        vo[a:a + len(x)] += x[: n - a] * 1.1
    duck = np.convolve(np.abs(vo) > 0.02, np.ones(4000) / 4000, mode="same")
    out = out * (1 - 0.55 * np.clip(duck * 3, 0, 1)) + vo
    out = out[: int(sr * total)]
    pcm = (np.clip(np.stack([out, out], 1), -1, 1) * 32767).astype(np.int16)
    with wave.open(f"{OUT}/audio.wav", "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "preview":
        build([int(x) for x in sys.argv[2].split(",")])
    else:
        build()
