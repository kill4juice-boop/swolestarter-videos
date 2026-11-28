"""Push-Up Levels 1-10 Reel with the swolestarter character. 1080x1920, 30 fps.
usage: levels.py stills | vo | render
"""
import json, math, os, subprocess, sys, wave
import numpy as np
import cairo
from PIL import ImageDraw
import reels2 as R
import make3 as M

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_levels"
SR = M.SR


# ---------- front-view fix: shorts sit over both thighs ----------
_orig_parts = R.part_list


def part_list(pz):
    parts = _orig_parts(pz)
    if pz["view"] == "front":
        legF = [p for p in parts if p[0] == "l" and p[1] is pz["legF"]]
        shoeF = [p for p in parts if p[0] == "l" and p[1] is pz["shoeF"]]
        rest = [p for p in parts if p not in legF + shoeF]
        i = next(k for k, p in enumerate(rest) if p[1] is pz["shoeB"]) + 1
        parts = rest[:i] + legF + shoeF + rest[i:]
    if pz.get("arm_back"):
        pts = pz["arm_back"]
        parts = parts[:-1] + [("l", pts, R.ARMW, R.SKIN), ("c", pts[-1], 24, R.SKIN)] + parts[-1:]
    return parts


R.part_list = part_list


# ---------- pose helpers (units, floor y=0, facing right) ----------
def unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    return (dx / L, dy / L)


def dorsal(u):
    return (u[1], -u[0])


def dot(p, q):
    return p[0] * q[0] + p[1] * q[1]


def pt(p, *terms):
    x, y = p
    for vec, k in terms:
        x += vec[0] * k
        y += vec[1] * k
    return (x, y)


def elbow(sh, hand, u):
    return R.ik(sh, hand, 85, 80, lambda p, q: p if dot(p, u) < dot(q, u) else q)


def toe(a, fy=0.0):
    return [(a[0] - 30, a[1] - 6), (a[0] + 10, fy - 17)]


def flat(a):
    return [(a[0] - 24, -17), (a[0] + 46, -17)]


def air_back(a):
    return [(a[0] + 4, a[1] + 4), (a[0] - 42, a[1] + 10)]


def mk(a, n, hand, handb=None, shoe=toe, legs=None, tilt=-0.08, u=None, head=None, props=("floor",),
       look=(1, 0.3), extra=None):
    u = u or unit(a, n)
    d = dorsal(u)
    if legs is None:
        p = pt(a, (u, 195))
        k = ((a[0] + p[0]) / 2, (a[1] + p[1]) / 2 - 4)
        legs = [p, k, a]
    p = legs[0]
    sh = pt(n, (u, -30), (d, -14))
    shb = (sh[0] - 12, sh[1] - 3)
    handb = handb or (hand[0] - 14, hand[1])
    head = head or pt(n, (u, 70), (d, 45))
    pz = dict(view="side", head=(head, tilt), N=n, P=p,
              armF=[sh, elbow(sh, hand, u), hand], armB=[shb, elbow(shb, handb, u), handb],
              legF=legs, legB=[(q[0] - 7 - 3 * i, q[1] - 3) for i, q in enumerate(legs)],
              shoeF=shoe(legs[2]), shoeB=shoe((legs[2][0] - 10, legs[2][1])), look=look, props=props)
    if extra:
        pz.update(extra)
    return pz


def from_height(a, h, L=345):
    s = max(-0.99, min(0.99, (h + a[1]) / L))      # a[1] is negative (above floor)
    return (a[0] + L * math.sqrt(1 - s * s), -h)


# ---------- the ten levels: each takes local time lt and the level duration D ----------
def L_wall(lt, D):
    ph = R.rep(lt, D)
    a = (-150, -30)
    th = math.radians(R.lerp(62, 52, ph))
    n = (a[0] + 345 * math.cos(th), a[1] - 345 * math.sin(th))
    return mk(a, n, (150, -320), (138, -322), shoe=flat, tilt=0.0, props=("floor", ("wall", 176, -600)), look=(1, -0.1))


def L_incline(lt, D):
    ph = R.rep(lt, D)
    a = (-200, -34)
    n = from_height(a, R.lerp(300, 210, ph))
    return mk(a, n, (45, -128), props=("floor", ("bench", -20, 150, -112)))


def L_knee(lt, D):
    ph = R.rep(lt, D)
    k0 = (-60, -28)
    h = R.lerp(190, 95, ph)
    s = (h - 28) / 250
    u = (math.sqrt(1 - s * s), -s)
    n = pt(k0, (u, 250))
    p = pt(k0, (u, 100))
    a = (k0[0] - 78, k0[1] - 54)
    return mk(a, n, (140, -14), legs=[p, k0, a], shoe=air_back, u=u)


def L_regular(lt, D):
    ph = R.rep(lt, D)
    a = (-190, -34)
    return mk(a, from_height(a, R.lerp(190, 95, ph)), (101, -16))


def L_decline(lt, D):
    ph = R.rep(lt, D)
    a = (-220, -128)
    n = from_height(a, R.lerp(180, 90, ph))
    return mk(a, n, (105, -16), shoe=lambda q: toe(q, -110), props=("floor", ("bench", -310, -140, -110)))


def L_clap(lt, D):
    s = lt / D
    if s < 0.3:
        h = R.lerp(190, 95, R.ease(s / 0.3))
    elif s < 0.48:
        h = R.lerp(95, 275, R.ease((s - 0.3) / 0.18))
    elif s < 0.66:
        k = (s - 0.48) / 0.18
        h = R.lerp(275, 190, k * k)
    else:
        h = 190
    a = (-190, -34)
    n = from_height(a, h)
    u = unit(a, n)
    d = dorsal(u)
    sh = pt(n, (u, -30), (d, -14))
    air = 0.36 < s < 0.64
    if air:
        clap = pt(sh, (u, 40), (d, -95))
        pz = mk(a, n, clap, (clap[0] - 4, clap[1] + 2))
        pz["clap"] = clap if 0.42 < s < 0.6 else None
    else:
        pz = mk(a, n, (101, -16))
    return pz


def L_pike(lt, D):
    ph = R.rep(lt, D)
    a = (-170, -34)
    p = pt(a, ((math.cos(math.radians(65)), -math.sin(math.radians(65))), 195))
    b = math.radians(R.lerp(20, 40, ph))
    u = (math.cos(b), math.sin(b))
    n = pt(p, (u, 150))
    d = dorsal(u)
    k = ((a[0] + p[0]) / 2, (a[1] + p[1]) / 2)
    return mk(a, n, (45, -16), (31, -16), legs=[p, k, a], u=u, head=pt(n, (u, 60), (d, 30)),
              tilt=b, look=(1, 0.6))


def L_pseudo(lt, D):
    ph = R.rep(lt, D)
    a = (-190, -34)
    return mk(a, from_height(a, R.lerp(190, 110, ph)), (20, -16), (6, -16))


def L_onearm(lt, D):
    ph = R.rep(lt, D)
    a = (-200, -34)
    n = from_height(a, R.lerp(190, 125, ph) + R.shake(lt, 2))
    u = unit(a, n)
    d = dorsal(u)
    p = pt(a, (u, 195))
    hand = (96, -16)
    pz = mk(a, n, hand, hand)
    pz["arm_back"] = [pt(n, (u, -22), (d, 36)), pt(((n[0] + p[0]) / 2, (n[1] + p[1]) / 2), (d, 74)),
                      pt(p, (u, 28), (d, 46))]
    return pz


def L_planche(lt, D):
    ph = R.rep(lt, D)
    j = R.shake(lt, 2.5)
    n = (150, -R.lerp(190, 112, ph) + j)
    a = (n[0] - 345, n[1] - 6)
    u = unit(a, n)
    p = pt(a, (u, 195))
    hand = (p[0] + 62, -16)
    k = ((a[0] + p[0]) / 2, (a[1] + p[1]) / 2)
    return mk(a, n, hand, legs=[p, k, a], shoe=lambda q: [(q[0] + 6, q[1]), (q[0] - 40, q[1] + 4)])


LEVELS = [
    ("WALL PUSH-UP", "Wall.", L_wall),
    ("INCLINE PUSH-UP", "Incline.", L_incline),
    ("KNEE PUSH-UP", "Knee.", L_knee),
    ("PUSH-UP", "Regular.", L_regular),
    ("DECLINE PUSH-UP", "Decline.", L_decline),
    ("CLAP PUSH-UP", "Clap.", L_clap),
    ("PIKE PUSH-UP", "Pike.", L_pike),
    ("PSEUDO PLANCHE PUSH-UP", "Pseudo planche.", L_pseudo),
    ("ONE-ARM PUSH-UP", "One arm.", L_onearm),
    ("PLANCHE PUSH-UP", "Planche.", L_planche),
]
HOOK_VO = "Push-up levels. Which one are you?"
END_VO = "Comment your level, and follow to level up."


# ---------- drawing ----------
def draw_props(ctx, props):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for pr in props:
        if pr == "floor":
            R.rgb(ctx, R.DIM); ctx.set_line_width(6)
            ctx.move_to(-430, 16); ctx.line_to(430, 16); ctx.stroke()
        elif pr[0] == "wall":
            _, x, top = pr
            R.rgb(ctx, R.DIM); ctx.set_line_width(12)
            ctx.move_to(x + 30, 16); ctx.line_to(x + 30, top); ctx.stroke()
        elif pr[0] == "bench":
            _, x0, x1, top = pr
            R.rgb(ctx, R.INK); ctx.set_line_width(14)
            for x in (x0 + 18, x1 - 18):
                ctx.move_to(x, top); ctx.line_to(x, 14); ctx.stroke()
            R.rgb(ctx, (96, 96, 110)); ctx.set_line_width(8)
            for x in (x0 + 18, x1 - 18):
                ctx.move_to(x, top); ctx.line_to(x, 12); ctx.stroke()
            ctx.new_path(); ctx.rectangle(x0, top - 6, x1 - x0, 26)
            R.rgb(ctx, R.INK); ctx.set_line_width(12); ctx.stroke_preserve()
            R.rgb(ctx, (120, 120, 136)); ctx.fill()


def draw_char(ctx, pz, effort, t):
    draw_props(ctx, pz.get("props", ("floor",)))
    R.draw_parts(ctx, R.part_list(pz))
    R.head_details(ctx, pz, effort, t)
    c = pz.get("clap")
    if c:
        R.rgb(ctx, (255, 220, 90)); ctx.set_line_width(7); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for i in range(8):
            ang = i * math.pi / 4
            ctx.move_to(c[0] + 42 * math.cos(ang), c[1] + 42 * math.sin(ang))
            ctx.line_to(c[0] + 70 * math.cos(ang), c[1] + 70 * math.sin(ang))
            ctx.stroke()


def bbox(fn, D):
    xs, ys = [], []
    for k in range(9):
        pz = fn(D * k / 8, D)
        (hx, hy), _ = pz["head"]
        pts = [pz["N"], pz["P"]] + pz["armF"] + pz["legF"] + pz["shoeF"] + [(hx - 106, hy - 106), (hx + 106, hy + 106)]
        for pr in pz.get("props", ()):
            if pr != "floor" and pr[0] == "wall":
                pts += [(pr[1] + 40, pr[2])]
            elif pr != "floor" and pr[0] == "bench":
                pts += [(pr[1], pr[3]), (pr[2], pr[3])]
        xs += [p[0] for p in pts]
        ys += [p[1] for p in pts]
    return min(xs), max(xs), min(ys)


def fit_for(fn, D, max_w=860, max_h=560, cap=1.3):
    x0, x1, y0 = bbox(fn, D)
    sc = min(cap, max_w / (x1 - x0), max_h / max(1, -y0 + 30))
    return sc, -(x0 + x1) / 2


def lvl_color(i):
    k = i / 9
    stops = [(70, 210, 120), (255, 205, 60), (255, 77, 46)]
    if k < 0.5:
        a, b, f = stops[0], stops[1], k / 0.5
    else:
        a, b, f = stops[1], stops[2], (k - 0.5) / 0.5
    return tuple(int(R.lerp(a[j], b[j], f)) for j in range(3))


def effort_for_level(i):
    return i / 9


# ---------- timeline ----------
def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    os.makedirs(OUT, exist_ok=True)
    lines = [HOOK_VO] + [say for _, say, _ in LEVELS] + [END_VO]
    lens = []
    for i, line in enumerate(lines):
        s, sr = k.create(line, voice=M.VOICE, speed=1.22, lang="en-gb")
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(f"{OUT}/vo_{i}.npy", s)
        lens.append(len(s) / SR)
    hook = max(1.9, lens[0] + 0.25)
    segs = [max(1.0, l + 0.35) for l in lens[1:11]]
    end = max(2.6, lens[11] + 0.7)
    json.dump(dict(hook=hook, segs=segs, end=end, vo=lens), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % (hook + sum(segs) + end), [round(x, 2) for x in lens])


# ---------- scenes ----------
FITS = {}


def scene_hook(tl, t):
    surf, ctx = R.frame()
    fn, D = L_planche, 1.1
    sc, xo = fit_for(fn, D)
    R.place(ctx, 1500, sc * 0.95, xo)
    draw_char(ctx, fn(t % D, D), 1.0, t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 200 + (1 - R.ease(t / 0.2)) * 90, "PUSH-UP", R.ANTON, 230, R.WHITE)
    R.ctext(d, 450 + (1 - R.ease((t - 0.15) / 0.2)) * 90, "LEVELS", R.ANTON, 230, R.WHITE)
    if t > 0.4:
        c = R.ease((t - 0.4) / 0.2)
        bw = int(640 * c)
        d.rectangle([(R.W - bw) // 2, 735, (R.W + bw) // 2, 905], fill=R.ACC)
        if c > 0.6:
            R.box_text(d, 735, 170, "1  TO  10", R.ANTON, 140, R.BG, 600)
    if t > 0.75:
        R.ctext(d, 940, "Which one are you?", R.POP, 66, R.WHITE)
    if t > 1.1:
        R.ctext(d, 1560, "wait for level 10...", R.POP, 48, R.DIM)
    return im


def scene_levels(tl, t):
    segs = tl["segs"]
    starts = np.cumsum([0] + segs[:-1])
    i = int(np.searchsorted(starts, t, side="right") - 1)
    lt, D = t - starts[i], segs[i]
    name, _, fn = LEVELS[i]
    if i not in FITS:
        FITS[i] = fit_for(fn, D)
    sc, xo = FITS[i]
    surf, ctx = R.frame()
    R.place(ctx, 1390, sc, xo)
    draw_char(ctx, fn(lt, D), effort_for_level(i), t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    col = lvl_color(i)
    a = R.ease(lt / 0.16)
    R.ctext(d, 110, "LEVEL", R.ANTON, 90, R.DIM)
    f = R.F(R.ANTON, 330)
    txt = str(i + 1)
    bx0, by0, bx1, by1 = d.textbbox((0, 0), txt, font=f)
    d.text(((R.W - (bx1 - bx0)) / 2 - bx0, 520 - by1 - (1 - a) * 70), txt, font=f, fill=col)
    R.ctext(d, 548 + (1 - a) * 30, name, R.ANTON, 104, R.WHITE, maxw=980)
    # difficulty meter
    x0, w, gap, y = 124, 76, 8, 700
    for j in range(10):
        xx = x0 + j * (w + gap)
        fill = lvl_color(j) if j < i or (j == i and a > 0.5) else R.TRACK
        d.rounded_rectangle([xx, y, xx + w, y + 30], 8, fill=fill)
    R.ctext(d, 1462, "Which level are you?", R.POP, 58, R.WHITE)
    return im


def scene_end(tl, t):
    surf, ctx = R.frame()
    R.place(ctx, 1440, 0.95, 0)
    pz = R.pose_flex(t)
    pz["props"] = ("floor",)
    draw_char(ctx, pz, 0.0, t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 220 + (1 - R.ease(t / 0.2)) * 90, "COMMENT", R.ANTON, 190, R.WHITE)
    if t > 0.3:
        b = R.ease((t - 0.3) / 0.2)
        bw = int(900 * b)
        d.rectangle([(R.W - bw) // 2, 470, (R.W + bw) // 2, 680], fill=R.ACC)
        if b > 0.6:
            R.box_text(d, 470, 210, "YOUR LEVEL", R.ANTON, 170, R.BG, 820)
    if t > 0.8:
        R.ctext(d, 720, "and follow to level up", R.POP, 62, R.WHITE)
    if t > 1.2:
        R.ctext(d, 1500, "Follow for the full plan", R.POP, 48, R.DIM)
    return im


# ---------- audio ----------
def build_audio(tl, total, shift=0):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    hook, segs = tl["hook"], tl["segs"]
    drop = hook
    end0 = hook + sum(segs)
    beat = 60 / 140
    roots = [-33, -36, -31, -29]
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    b = 0
    while b * beat < total:
        at = b * beat
        bar, pos = divmod(b, 4)
        root = roots[bar % 4] + shift
        full = at >= drop
        for e in range(2):
            M.put(music, M.pluck(M.hz(root + 36 + melody[(b * 2 + e) % 8])), at + e * beat / 2, 0.6 if full else 0.9)
        if full:
            if pos == 0 or (pos == 2 and bar % 2):
                M.put(music, M.k808(M.hz(root), beat * (2 if pos == 0 else 1)), at, 1.0)
            if pos == 1 and bar % 2 == 0:
                M.put(music, M.k808(M.hz(root), beat * 0.9), at + beat / 2, 0.9)
            if pos == 2:
                M.put(music, M.snare(), at, 1.0)
                M.put(music, M.clap(), at, 1.0)
            steps = 6 if (pos == 3 and bar % 2 == 1) else 2
            for s in range(steps):
                M.put(music, M.hat(), at + s * beat / steps, 1.0 if s % 2 == 0 else 0.7)
        else:
            M.put(music, M.hat(), at + beat / 2, 0.6)
        b += 1
    M.put(music, M.riser(hook - 0.1), 0.1, 0.6)
    M.put(music, M.riser(1.0), end0 - 1.0, 0.8)

    starts = [0.08] + list(hook + 0.05 + np.cumsum([0] + segs[:-1])) + [end0 + 0.1]
    for i, st in enumerate(starts):
        M.put(vo, np.load(f"{OUT}/vo_{i}.npy"), st, 1.0)

    M.put(sfx, M.impact(), 0.0, 0.5)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    M.put(sfx, M.impact(), drop, 0.9)
    lvl_starts = hook + np.cumsum([0] + segs[:-1])
    for i, st in enumerate(lvl_starts):
        M.put(sfx, M.whoosh(0.18), max(0, st - 0.1), 0.55)
        M.put(sfx, M.ding(M.hz(-3 + 2 * i + shift)), st + 0.02, 0.6)
        if i >= 7:
            M.put(sfx, M.impact(), st, 0.35 + 0.1 * (i - 7))
        if LEVELS[i][2] is L_clap:
            M.put(sfx, M.clap() * 2.2, st + 0.45 * segs[i], 1.0)
    M.put(sfx, M.impact(), end0, 0.7)
    M.put(sfx, M.whoosh(0.22), end0 + 0.22, 0.7)
    M.put(sfx, M.pop(), end0 + 0.8, 0.8)

    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.55 * np.clip(env * 3, 0, 1)
    mix = music * 0.5 * duck + sfx * 0.6 * (1 - 0.3 * np.clip(env * 3, 0, 1)) + vo
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.2)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{OUT}/levels.wav"
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


def render():
    tl = timeline()
    scenes = [("hook", scene_hook, tl["hook"]), ("levels", scene_levels, sum(tl["segs"])), ("end", scene_end, tl["end"])]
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
    final = f"{OUT}/pushup-levels.mp4"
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
        from PIL import Image
        tl = timeline() if os.path.exists(f"{OUT}/timeline.json") else dict(hook=1.9, segs=[1.0] * 10, end=2.6, vo=[1.6] + [0.5] * 10 + [2])
        starts = np.cumsum([0] + tl["segs"][:-1])
        tiles = [scene_hook(tl, 1.5)]
        for i in range(10):                       # top and bottom of each rep
            tiles.append(scene_levels(tl, starts[i] + 0.02 + (0.45 if LEVELS[i][2] is not L_clap else 0.5) * tl["segs"][i]))
        tiles.append(scene_end(tl, 2.0))
        R.sheet(tiles, 6, f"{OUT}/sheet.png", 216, 384) if hasattr(R, "sheet") else None
        tw, th = 216, 384
        s = Image.new("RGB", (tw * 6, th * 2), (60, 60, 60))
        for k, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k % 6) * tw + 2, (k // 6) * th + 2))
        s.save(f"{OUT}/sheet.png")
    elif mode == "render":
        render()
