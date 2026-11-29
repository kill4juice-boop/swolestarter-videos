"""RANK CHECK #4: squat ranks Reel with the swolestarter character. 1080x1920, 30 fps.
usage: squatranks.py vo | stills | render
"""
import json, math, os, subprocess, sys, wave
import numpy as np
import cairo
from PIL import Image, ImageDraw
import reels2 as R
import make3 as M
import levels as L

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_squatranks"
SR = M.SR
PI = math.pi
GOLD = (255, 204, 51)

# name, spoken, lowest count, highest count, colour, reps per second, effort shown on the face
RANKS = [
    ("NPC", "N P C.", 0, 9, (150, 152, 165), 1.3, 1.0),
    ("BRONZE", "Bronze.", 10, 24, (214, 134, 62), 1.3, 0.8),
    ("SILVER", "Silver.", 25, 49, (205, 212, 224), 1.6, 0.62),
    ("GOLD", "Gold.", 50, 74, GOLD, 1.9, 0.45),
    ("PLATINUM", "Platinum.", 75, 99, (70, 224, 200), 2.2, 0.3),
    ("DIAMOND", "Diamond.", 100, 149, (96, 180, 255), 2.6, 0.2),
    ("MASTER", "Master.", 150, 199, (190, 112, 255), 3.0, 0.12),
    ("FINAL BOSS", "Final boss!", 200, 200, (255, 64, 40), 2.4, 0.0),
]
NR = len(RANKS)
HOOK_VO = "What's your squat rank?"
END_VO = "Comment your rank, then send this to a mate."
SERIES = "WINTER ARC RANK CHECK #4"
NEXT = "FOLLOW FOR RANK CHECK #5"
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))
SC = 0.86


def squat(ph, lift=0.0, wob=0.0):
    """Bodyweight squat from the side. ph: 0 standing .. 1 at the bottom. lift: height off the floor. wob: wobble."""
    legs = []
    for dx in (0, -12):
        a = (dx, -30)
        p = (R.lerp(-14, -118, ph) + dx * 0.5 + wob, R.lerp(-212, -118, ph))
        legs.append([p, R.ik(a, p, 95, 100, R.right), a])
    p = legs[0][0]
    ang = math.radians(R.lerp(4, 38, ph))
    v = (math.sin(ang), -math.cos(ang))
    n = R.add(p, v, 150)
    s = R.add(n, v, -14)
    pz = dict(view="side", head=(R.add(R.add(n, v, 74), (8, 0)), ang * 0.3), N=n, P=p,
              armF=[s, R.add(s, (84, 6)), R.add(s, (164, 10))],
              armB=[R.add(s, (-8, -6)), R.add(s, (76, 0)), R.add(s, (156, 4))],
              legF=legs[0], legB=legs[1], shoeF=R.side_shoe(legs[0][2]), shoeB=R.side_shoe(legs[1][2]),
              look=(1, 0.1), prop="floor")
    if lift:
        for key in ("N", "P"):
            pz[key] = (pz[key][0], pz[key][1] - lift)
        for key in ("armF", "armB", "legF", "legB", "shoeF", "shoeB"):
            pz[key] = [(q[0], q[1] - lift) for q in pz[key]]
        (hx, hy), tilt = pz["head"]
        pz["head"] = ((hx, hy - lift), tilt)
    return pz


XO = L.fit_for(lambda lt, D: squat(R.rep(lt, D)), 1.0)[1]


# ---------- timeline (one rank = two beats, so every rank-up lands on the kick) ----------
def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    lines = [HOOK_VO] + [r[1] for r in RANKS] + [END_VO]
    lens = []
    for i, line in enumerate(lines):
        s, sr = k.create(line, voice=M.VOICE, speed=1.5 if i == 1 else 1.25, lang="en-gb")
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(f"{OUT}/vo_{i}.npy", s)
        lens.append(len(s) / SR)
    seg = round(max(0.84, max(lens[1:NR]) + 0.08), 2)
    beat = seg / 2
    hook = beat * math.ceil((lens[0] + 0.12) / beat)
    boss = beat * max(4, math.ceil((lens[NR] + 0.7) / beat))
    end = beat * math.ceil((lens[NR + 1] + 0.45) / beat)
    json.dump(dict(hook=hook, segs=[seg] * (NR - 1) + [boss], end=end, beat=beat, vo=lens),
              open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs  beat %.3fs" % (hook + seg * (NR - 1) + boss + end, beat), [round(x, 2) for x in lens])


def rank_at(tl, t):
    segs = tl["segs"]
    starts = np.cumsum([0] + segs[:-1])
    i = int(min(NR - 1, np.searchsorted(starts, t, side="right") - 1))
    return i, t - starts[i], segs[i]


# ---------- drawing ----------
def glow(ctx, cx, cy, r, col, a):
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, r)
    g.add_color_stop_rgba(0, col[0] / 255, col[1] / 255, col[2] / 255, a)
    g.add_color_stop_rgba(1, col[0] / 255, col[1] / 255, col[2] / 255, 0)
    ctx.set_source(g)
    ctx.new_path()
    ctx.arc(cx, cy, r, 0, 2 * PI)
    ctx.fill()


def flames(ctx, t, base=1404):
    for col, sc in (((255, 70, 30), 1.0), ((255, 150, 40), 0.72), ((255, 226, 120), 0.42)):
        R.rgb(ctx, col, 0.95)
        for k in range(9):
            x = 210 + k * 82 + 14 * math.sin(k * 2.1)
            w = (150 + 30 * math.sin(k * 1.3)) * sc
            h = (330 + 110 * math.sin(k * 0.9 + 1)) * (0.72 + 0.28 * math.sin(t * 15 + k * 1.9)) * sc
            sway = 34 * math.sin(t * 10 + k * 1.3) * sc
            ctx.new_path()
            ctx.move_to(x - w / 2, base)
            ctx.curve_to(x - w / 2, base - h * 0.45, x - w * 0.12 + sway * 0.4, base - h * 0.7, x + sway, base - h)
            ctx.curve_to(x + w * 0.12 + sway * 0.4, base - h * 0.7, x + w / 2, base - h * 0.45, x + w / 2, base)
            ctx.close_path()
            ctx.fill()


def speed_lines(ctx, t, i):
    if i < 3:
        return
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(7)
    R.rgb(ctx, (255, 255, 255), 0.10 + 0.05 * (i - 3))
    for k in range(3 + 2 * (i - 3)):
        h1 = (math.sin(k * 12.9898) * 43758.5453) % 1
        h2 = (math.sin(k * 78.233) * 12543.137) % 1
        y = 930 + h1 * 440
        x = (h2 * 1500 - t * (1500 + 500 * h1)) % 1500 - 200
        ctx.move_to(x, y)
        ctx.line_to(x + 140 + h2 * 220, y)
        ctx.stroke()


def ngon(ctx, cx, cy, pts):
    ctx.new_path()
    for k, (x, y) in enumerate(pts):
        (ctx.move_to if k == 0 else ctx.line_to)(cx + x, cy + y)
    ctx.close_path()


def hexagon(r):
    return [(r * math.cos(-PI / 2 + k * PI / 3), r * math.sin(-PI / 2 + k * PI / 3)) for k in range(6)]


def star(r):
    return [((r if k % 2 == 0 else r * 0.45) * math.cos(-PI / 2 + k * PI / 5),
             (r if k % 2 == 0 else r * 0.45) * math.sin(-PI / 2 + k * PI / 5)) for k in range(10)]


def crown(s):
    return [(x * s, y * s) for x, y in
            ((-1, 0.55), (-1.15, -0.6), (-0.5, 0.0), (0, -0.85), (0.5, 0.0), (1.15, -0.6), (1, 0.55))]


def badge(ctx, cx, cy, r, col, boss):
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ngon(ctx, cx, cy, hexagon(r))
    R.rgb(ctx, R.STK); ctx.set_line_width(26); ctx.stroke_preserve()
    R.rgb(ctx, R.INK); ctx.set_line_width(12); ctx.stroke_preserve()
    R.rgb(ctx, col); ctx.fill()
    ngon(ctx, cx, cy, hexagon(r * 0.7))
    R.rgb(ctx, tuple(int(c + (255 - c) * 0.4) for c in col)); ctx.fill()
    ngon(ctx, cx, cy + (r * 0.08 if boss else 0), crown(r * 0.36) if boss else star(r * 0.46))
    R.rgb(ctx, R.INK); ctx.fill()


def crown_on_head(ctx, pz):
    (hx, hy), tilt = pz["head"]
    ctx.save()
    ctx.translate(hx, hy)
    ctx.rotate(tilt)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ngon(ctx, 0, -118, crown(56))
    R.rgb(ctx, R.INK); ctx.set_line_width(2 * R.O); ctx.stroke_preserve()
    R.rgb(ctx, GOLD); ctx.fill()
    for x, y in ((-64, -152), (0, -166), (64, -152)):
        ctx.new_path(); ctx.arc(x, y, 11, 0, 2 * PI); R.rgb(ctx, R.INK); ctx.fill()
        ctx.new_path(); ctx.arc(x, y, 6, 0, 2 * PI); R.rgb(ctx, R.ACC); ctx.fill()
    ctx.restore()


def pill(d, y, txt):
    f = R.F(R.POP, 38)
    bb = d.textbbox((0, 0), txt, font=f)
    w = bb[2] - bb[0] + 60
    d.rounded_rectangle([(R.W - w) / 2, y, (R.W + w) / 2, y + 62], 31, fill=R.TRACK)
    d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0], y + 31 - (bb[1] + bb[3]) / 2), txt, font=f, fill=R.WHITE)


def pose_for(i, phase, t):
    lt = phase % 1.0
    ph = R.rep(lt, 1.0)
    if i == 0:                                    # wobbly quarter reps
        return squat(0.24 * ph, wob=R.shake(t, 4))
    if i == NR - 1:                               # jump squats
        return squat(ph, lift=62 * max(0.0, math.cos(2 * PI * lt)))
    return squat(ph)


# ---------- scenes ----------
def scene_hook(tl, t):
    surf, ctx = R.frame()
    glow(ctx, 540, 1400, 420, R.ACC, 0.16)
    R.place(ctx, 1570, 0.6, XO)
    L.draw_char(ctx, squat(R.rep((t * 1.6) % 1, 1.0)), 0.45, t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill(d, 118, SERIES)
    R.ctext(d, 208, "WHAT'S YOUR", R.ANTON, 130, R.WHITE)
    d.rectangle([110, 372, 970, 548], fill=R.ACC)
    R.box_text(d, 372, 176, "SQUAT RANK?", R.ANTON, 150, R.BG, 800)
    f = R.F(R.ANTON, 44)
    for j in range(NR):                           # the ladder builds from the bottom, top rank hidden
        at = 0.06 * j
        if t < at:
            continue
        k = R.ease((t - at) / 0.14)
        name, col = RANKS[j][0], RANKS[j][4]
        top = j == NR - 1
        y = 600 + (NR - 1 - j) * 74
        if top:
            col = tuple(int(v * (0.75 + 0.25 * math.sin(t * 14))) for v in col)
        d.rounded_rectangle([152, y, 152 + max(60, (300 + 66 * j) * k), y + 64], 14, fill=col)
        if k > 0.7:
            txt = "? ? ?" if top else name
            bb = d.textbbox((0, 0), txt, font=f)
            d.text((176 - bb[0], y + 32 - (bb[1] + bb[3]) / 2), txt, font=f, fill=R.INK)
    return im


def scene_ranks(tl, t):
    i, lt, D = rank_at(tl, t)
    name, _, lo, hi, col, rps, effort = RANKS[i]
    boss = i == NR - 1
    phase = sum(RANKS[j][5] * tl["segs"][j] for j in range(i)) + rps * lt
    surf, ctx = R.frame()
    if lt < 0.16:                                 # rank-up flash
        R.rgb(ctx, col, 0.22 * (1 - lt / 0.16))
        ctx.paint()
    glow(ctx, 540, 1230, 430 + 28 * i, col, 0.10 + 0.045 * i)
    if boss:
        flames(ctx, t)
    speed_lines(ctx, t, i)
    jx = jy = 0.0
    if lt < 0.12:
        jx, jy = R.shake(t * 3, 7), R.shake(t * 3 + 2, 7)
    R.place(ctx, 1410 + jy, SC, XO + jx / SC)
    pz = pose_for(i, phase, t)
    L.draw_char(ctx, pz, effort, t)
    if boss:
        crown_on_head(ctx, pz)
    ctx.restore()
    f = R.fit(_D, name, R.ANTON, 150, 620)        # badge + rank name, centred as one row
    tw = _D.textlength(name, font=f)
    br, cy = 58, 702
    x0 = (R.W - (2 * br + 34 + tw)) / 2
    if lt < 0.35:
        k = lt / 0.35
        ctx.new_path()
        ctx.arc(x0 + br, cy, br * (1 + 2.2 * k), 0, 2 * PI)
        R.rgb(ctx, col, 0.8 * (1 - k))
        ctx.set_line_width(12 * (1 - k) + 2)
        ctx.stroke()
    badge(ctx, x0 + br, cy, br * (1 + 0.25 * math.sin(PI * min(1.0, lt / 0.25))), col, boss)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill(d, 118, SERIES)
    R.ctext(d, 204, "SQUATS IN ONE GO", R.ANTON, 66, R.DIM)
    count = "200+" if boss else str(min(hi, lo + int((hi - lo + 1) * lt / D)))
    fn = R.F(R.ANTON, 330)
    bb = d.textbbox((0, 0), count, font=fn)
    d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0], 592 - bb[3]), count, font=fn, fill=R.WHITE)
    nb = d.textbbox((0, 0), name, font=f)
    d.text((x0 + 2 * br + 34 - nb[0], cy - (nb[1] + nb[3]) / 2), name, font=f, fill=col)
    w, gap = 96, 10
    lx = (R.W - (NR * w + (NR - 1) * gap)) / 2
    for j in range(NR):
        on = j < i or (j == i and lt > 0.06)
        d.rounded_rectangle([lx + j * (w + gap), 812, lx + j * (w + gap) + w, 842], 9,
                            fill=RANKS[j][4] if on else R.TRACK)
    R.ctext(d, 1452, "Send this to a mate.", R.POP, 56, R.WHITE)
    R.ctext(d, 1526, "Lowest rank does 50 squats.", R.POP, 48, col)
    return im


def scene_end(tl, t):
    v = tl["vo"][NR + 1]
    surf, ctx = R.frame()
    glow(ctx, 540, 1200, 480, GOLD, 0.16)
    R.place(ctx, 1400, 0.85, 0)
    pz = R.pose_flex(t)
    pz["props"] = ("floor",)
    L.draw_char(ctx, pz, 0.0, t)
    crown_on_head(ctx, pz)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 200 + (1 - R.ease(t / 0.2)) * 90, "COMMENT", R.ANTON, 190, R.WHITE)
    if t > 0.22:
        b = R.ease((t - 0.22) / 0.2)
        bw = int(900 * b)
        d.rectangle([(R.W - bw) // 2, 452, (R.W + bw) // 2, 652], fill=R.ACC)
        if b > 0.6:
            R.box_text(d, 452, 200, "YOUR RANK", R.ANTON, 170, R.BG, 820)
    if t > 0.08 + v * 0.3:
        R.ctext(d, 694, "then send this to a mate", R.POP, 58, R.WHITE)
    if t > 0.08 + v * 0.75:
        R.ctext(d, 772, "Loser does 50 squats", R.POP, 54, GOLD)
    if t > 0.35:
        d.rounded_rectangle([130, 1446, 950, 1530], 20, fill=R.ACC)
        R.box_text(d, 1446, 84, NEXT, R.ANTON, 60, R.BG, 760)
    return im


# ---------- audio ----------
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


def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    hook, segs, beat = tl["hook"], tl["segs"], tl["beat"]
    starts = hook + np.cumsum([0] + segs[:-1])
    boss0, end0 = starts[-1], hook + sum(segs)
    roots = [-33, -29, -36, -31]
    melody = [12, 15, 17, 19, 15, 12, 10, 14]
    b = 0
    while b * beat < total:
        at = b * beat
        full = at >= hook - 1e-6
        rel = int(round((at - hook) / beat)) if full else b
        bar, pos = divmod(rel, 4)
        root = roots[bar % 4]
        hot = boss0 - 1e-6 <= at < end0 - 1e-6
        for e in range(2):
            M.put(music, M.pluck(M.hz(root + 36 + melody[(b * 2 + e) % 8])), at + e * beat / 2, 0.6 if full else 0.9)
        if full:
            if pos in (0, 2) or hot:              # kick on every rank-up
                M.put(music, M.k808(M.hz(root), beat * (1.6 if pos in (0, 2) else 0.9)), at, 1.0)
            if pos in (1, 3):
                M.put(music, M.snare(), at, 1.0)
                M.put(music, M.clap(), at, 1.0)
            steps = 6 if (pos == 3 and bar % 2 == 1) else (4 if hot else 2)
            for s in range(steps):
                M.put(music, M.hat(), at + s * beat / steps, 1.0 if s % 2 == 0 else 0.7)
        else:
            M.put(music, M.hat(), at + beat / 2, 0.6)
        b += 1
    M.put(music, M.riser(hook - 0.1), 0.1, 0.6)
    M.put(music, M.riser(segs[NR - 2]), starts[NR - 2], 0.7)

    vo_at = [0.05] + [s + 0.03 for s in starts] + [end0 + 0.08]
    for i, st in enumerate(vo_at):
        M.put(vo, np.load(f"{OUT}/vo_{i}.npy"), st, 1.0)

    M.put(sfx, M.impact(), 0.0, 0.5)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    for j in range(NR):
        M.put(sfx, blip(M.hz(2 * j)) * 2.5, 0.06 * j, 1.0)
    for i, st in enumerate(starts):
        M.put(sfx, M.whoosh(0.16), max(0, st - 0.1), 0.5)
        M.put(sfx, chirp(M.hz(-12 + 2 * i), M.hz(2 * i)), st, 1.0)
        M.put(sfx, M.ding(M.hz(-3 + 2 * i)), st + 0.02, 0.55)
        if i < NR - 1:                            # the counter ticking up
            cnt = RANKS[i][3] - RANKS[i][2] + 1
            step = max(1, math.ceil(0.05 / (segs[i] / cnt)))
            for c in range(0, cnt, step):
                M.put(sfx, blip(M.hz(12 + 1.5 * i)), st + segs[i] * c / cnt, 1.0)
    M.put(sfx, M.impact(), hook, 0.8)
    M.put(sfx, M.impact(), boss0, 1.0)
    M.put(sfx, stab([M.hz(-21), M.hz(-14), M.hz(-9), M.hz(3)]), boss0, 1.0)
    M.put(sfx, M.sparkle(M.hz(15)), boss0 + 0.25, 0.7)
    M.put(sfx, M.impact(), end0, 0.6)
    M.put(sfx, M.pop(), end0 + 0.08 + tl["vo"][NR + 1] * 0.3, 0.8)

    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.55 * np.clip(env * 3, 0, 1)
    mix = music * 0.5 * duck + sfx * 0.6 * (1 - 0.3 * np.clip(env * 3, 0, 1)) + vo
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.2)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{OUT}/ranks.wav"
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


def render():
    tl = timeline()
    scenes = [("hook", scene_hook, tl["hook"]), ("ranks", scene_ranks, sum(tl["segs"])), ("end", scene_end, tl["end"])]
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
    final = f"{OUT}/squat-ranks.mp4"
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
        tiles = [scene_hook(tl, 0.0), scene_hook(tl, tl["hook"] - 0.1)]
        tiles += [scene_ranks(tl, st[i] + (0.05 if i == 3 else 0.55 * tl["segs"][i])) for i in range(NR)]
        tiles += [scene_end(tl, 0.5), scene_end(tl, tl["end"] - 0.2)]
        tw, th = 216, 384
        s = Image.new("RGB", (tw * 6, th * 2), (60, 60, 60))
        for k, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k % 6) * tw + 2, (k // 6) * th + 2))
        s.save(f"{OUT}/sheet.png")
    elif mode == "render":
        render()
