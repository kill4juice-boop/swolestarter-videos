"""swolestarter: "10 habits that turn you into a NINJA", version 2.
The orange character acts out every habit, earns one piece of (original) ninja gear per habit,
then powers up and transforms at #10. Cuts, unlocks and the final slash all land on the beat.
usage: python ninja2.py vo | preview 30,200,... | render
"""
import json, math, os, re, subprocess, sys, wave
import numpy as np, cairo, cv2
from PIL import Image
import pausegame as P

W, H, FPS = P.W, P.H, P.FPS
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("OUT_DIR", os.path.join(HERE, "out_ninja2"))
TTS = os.environ.get("TTS_DIR", os.path.join(HERE, "tts"))
VOICE, SPEED = "bm_lewis", 1.25
BPM = 128.0
BEAT = 60.0 / BPM
GY = 1500                       # ground line
PILL_Y = 770                    # small counters sit here, between the text and his head
PI = math.pi
ROUND = cairo.LINE_CAP_ROUND
WHITE, YEL, BLACK = P.WHITE, P.YEL, P.BLACK
RED = (255, 40, 60, 255)
DIM = (150, 150, 165, 255)
GOLD = (255, 212, 0, 255)
hx = P.hx
fs, limb, ellipse, poly, setc = P.fs, P.limb, P.ellipse, P.poly, P.setc
SK, SK_D, OUTC, LW = P.SK, P.SK_D, P.OUT, P.LW

HOOK = "Ten habits that turn you into a ninja. Count how many you already do."
# (number word, instruction: spoken and shown, "|" = line break on screen, skill, gear key, gear label)
HABITS = [
    ("One.", "Brush your teeth|on one leg.", "BALANCE", "headband", "HEADBAND"),
    ("Two.", "Sit in a deep squat|for two minutes.", "MOBILITY", "pants", "NINJA PANTS"),
    ("Three.", "Take the stairs|without a sound.", "STEALTH", "boots", "SILENT BOOTS"),
    ("Four.", "Hang from a bar|for a full minute.", "GRIP", "gloves", "GLOVES"),
    ("Five.", "Bounce a ball off a wall.|Catch it one-handed.", "REFLEXES", "wraps", "ARM WRAPS"),
    ("Six.", "Breathe out twice as long|as you breathe in.", "CALM", "gi", "NINJA GI"),
    ("Seven.", "Memorise ten things|in every room.", "AWARENESS", "mask", "MASK"),
    ("Eight.", "Ten sprints.|Ten seconds each.", "SPEED", "sash", "RED SASH"),
    ("Nine.", "Stretch your hips|every night.", "FLEXIBILITY", "katana", "KATANA"),
    ("Ten.", "Train when|nobody is watching.", "DISCIPLINE", "final", "NINJA MODE"),
]
END = "How many do you already do? Comment your score. Follow to unlock ninja mode."
ALL = tuple(h[3] for h in HABITS)


# ---------- voiceover + timing ----------
def find_gaps(s, sr, thr=0.02, min_gap=0.14):
    """Pauses inside a clip (start, end in seconds): that is where the sentences change."""
    win = int(sr * 0.01)
    fr = np.abs(s[: len(s) // win * win]).reshape(-1, win).max(1)
    quiet, gaps, i = fr < thr, [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if (j - i) * 0.01 >= min_gap and i > 5 and j < len(quiet) - 5:
                gaps.append((round(i * 0.01, 3), round(j * 0.01, 3)))
            i = j
        else:
            i += 1
    return gaps


def make_vo():
    from kokoro_onnx import Kokoro
    import soundfile as sf
    k = Kokoro(os.path.join(TTS, "kokoro.onnx"), os.path.join(TTS, "voices.bin"))
    os.makedirs(OUT, exist_ok=True)

    def say(name, line):
        s, sr = k.create(line, voice=VOICE, speed=SPEED, lang="en-gb")
        s = np.asarray(s, np.float32)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 240): idx[-1] + 1200]
        sf.write(f"{OUT}/vo_{name}.wav", s, sr)
        d = dict(len=round(len(s) / sr, 3), gaps=find_gaps(s, sr, min_gap=0.10))
        print(name, d["len"], d["gaps"], "|", line)
        return d

    info = dict(hook=say("hook", HOOK), end=say("end", END), habits=[])
    for i in range(1, 11):
        h = HABITS[i - 1]
        info["habits"].append(dict(num=say(f"{i}n", h[0]), inst=say(f"{i}i", h[1].replace("|", " "))))
    json.dump(info, open(f"{OUT}/vo.json", "w"))


def q(x):
    return math.ceil(x / BEAT - 1e-6) * BEAT


def sentence_times(text, v, gaps):
    """When each sentence of a clip starts and ends: the longest pauses are the sentence breaks."""
    sents = [s.strip() for s in re.split(r"(?<=[.?!])\s+", text) if s.strip()]
    need = len(sents) - 1
    longest = sorted(sorted(gaps, key=lambda g: g[0] - g[1])[:need])
    if need and len(longest) == need and all(g[1] - g[0] >= 0.15 for g in longest):
        starts = [0.0] + [g[1] for g in longest]
        ends = [g[0] for g in longest] + [v - 0.05]
    else:                                   # share the clip out by length
        lens = [len(s) + 6 for s in sents]
        tot, t, starts, ends = sum(lens), 0.0, [], []
        for L in lens:
            starts.append(t); t += v * L / tot; ends.append(t - (0.12 if need else 0.05))
    return sents, starts, ends


def word_spans(words, t0, t1):
    wts = [len(re.sub(r"[^A-Za-z0-9]", "", w)) + 2.0 for w in words]
    tot, t, out = sum(wts), t0, []
    for wt in wts:
        d = (t1 - t0) * wt / tot
        out.append((t, t + d)); t += d
    return out


def timeline():
    info = json.load(open(f"{OUT}/vo.json"))
    segs, t = [], 0.0
    v = info["hook"]["len"]
    _, st, _ = sentence_times(HOOK, v, info["hook"]["gaps"])
    d = q(v + 0.15)
    segs.append(dict(kind="hook", i=0, start=t, dur=d, t2=st[1])); t += d
    for k in range(1, 11):
        hv = info["habits"][k - 1]
        ti = max(BEAT, hv["num"]["len"] + 0.02)          # the instruction starts one beat after the number
        v = hv["inst"]["len"]
        text_ = HABITS[k - 1][1].replace("|", " ")
        sents, st, en = sentence_times(text_, v, hv["inst"]["gaps"])
        words, spans = [], []
        for s_, a, b in zip(sents, st, en):
            ws = s_.split(); words += ws; spans += word_spans(ws, ti + a, ti + b)
        tu = q(ti + v + 0.08)                            # the gear lands on this beat
        d = tu + BEAT if k < 10 else tu
        segs.append(dict(kind="habit", i=k, start=t, dur=d, ti=ti, tu=tu, words=words, spans=spans)); t += d
    segs.append(dict(kind="xform", i=11, start=t, dur=6 * BEAT)); t += 6 * BEAT
    v = info["end"]["len"]
    _, st, _ = sentence_times(END, v, info["end"]["gaps"])
    d = q(v + 1.1)
    segs.append(dict(kind="end", i=12, start=t, dur=d, st=st)); t += d
    return segs, t


# ---------- small helpers ----------
def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def mix(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)


def rounded(ctx, x, y, w, h, r):
    ctx.new_path()
    ctx.arc(x + w - r, y + r, r, -PI / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, PI / 2)
    ctx.arc(x + r, y + h - r, r, PI / 2, PI); ctx.arc(x + r, y + r, r, PI, 3 * PI / 2)
    ctx.close_path()


_keep, _T = [], {}


def to_surf(im):
    a = np.asarray(im.convert("RGBA")).astype(np.float32)
    al = a[..., 3] / 255.0
    out = np.empty(a.shape, np.uint8)
    out[..., 0] = a[..., 2] * al; out[..., 1] = a[..., 1] * al; out[..., 2] = a[..., 0] * al; out[..., 3] = a[..., 3]
    out = np.ascontiguousarray(out)
    _keep.append(out)
    return cairo.ImageSurface.create_for_data(memoryview(out), cairo.FORMAT_ARGB32, im.width, im.height, im.width * 4)


def paint(ctx, surf, cx, cy, k=1.0, alpha=1.0, rot=0.0):
    w, h = surf.get_width(), surf.get_height()
    ctx.save(); ctx.translate(cx, cy)
    if rot: ctx.rotate(rot)
    if k != 1.0: ctx.scale(k, k)
    ctx.set_source_surface(surf, -w / 2.0, -h / 2.0)
    if alpha >= 0.999: ctx.paint()
    else: ctx.paint_with_alpha(max(0.0, alpha))
    ctx.restore()


def text(key, lines, size, **kw):
    kw.setdefault("max_w", 900)
    if key not in _T:
        _T[key] = to_surf(P.text_block(lines, size, **kw))
    return _T[key]


def pill(key, segs, size, fill, txt=WHITE):
    if key not in _T:
        _T[key] = to_surf(P.pill(segs, size, fill, txt_col=txt))
    return _T[key]


def emoji(code, size):
    key = ("e", code, size)
    if key not in _T:
        _T[key] = to_surf(P.emoji_img(code, size))
    return _T[key]


def kara(k, j):
    """The habit as two lines of text: words already spoken are white, the current one yellow, the rest dim."""
    key = ("k", k, j)
    if key not in _T:
        lines, idx = [], 0
        for ln in HABITS[k - 1][1].upper().split("|"):
            ws, row = ln.split(), []
            for wi, w in enumerate(ws):
                col = WHITE if idx < j else YEL if idx == j else DIM
                row.append((w + (" " if wi < len(ws) - 1 else ""), col)); idx += 1
            lines.append(row)
        _T[key] = to_surf(P.text_block(lines, 58, max_w=900))
    return _T[key]


# ---------- the character ----------
CLOTH, CLOTH_L = hx("1C1D26"), hx("3A3D4C")
WRAP, WRAP_D = hx("E9E2CF"), hx("B9B09A")
SASHC = hx("D7263D")
SHORTS = hx("3C4048")


def base_pose(**kw):
    p = dict(b=0.0, dx=0.0, kneeL=(-60, -100), ankL=(-56, -48), kneeR=(60, -100), ankR=(56, -48),
             elL=(-150, -300), fiL=(-88, -380), elR=(150, -300), fiR=(88, -380), fsL=1.0, fsR=1.0,
             head=(0.0, 0.0), tilt=0.0, eyes="open", look=(0.0, 0.0), mouth="auto", brow=None,
             front=(), sword=None)
    p.update(kw)
    return p


def run_pose(ph, **kw):
    a = math.sin(ph)
    bob = -14 * abs(a) + 6

    def leg(sgn, lift):
        return (sgn * (54 + 12 * lift), -100 - 35 * lift + bob * 0.6), (sgn * (50 + 6 * lift), -48 - 62 * lift)

    def arm(sgn, u):
        return mix((sgn * 152, -282), (sgn * 160, -352), u), mix((sgn * 126, -212), (sgn * 104, -428), u)

    kl, al = leg(-1, max(0, a)); kr, ar = leg(1, max(0, -a))
    el, fl = arm(-1, (1 - a) / 2); er, fr = arm(1, (1 + a) / 2)
    return base_pose(b=bob, kneeL=kl, ankL=al, kneeR=kr, ankR=ar, elL=el, fiL=fl, elR=er, fiR=fr, **kw)


def blob(ctx, parts, color):
    """Fill several overlapping shapes as one shape, with a single outline around the lot."""
    ctx.set_line_cap(ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for pas in (0, 1):
        for part in parts:
            if part[0] == "poly":
                poly(ctx, part[1])
                if pas == 0:
                    setc(ctx, OUTC); ctx.set_line_width(2 * LW); ctx.stroke()
                else:
                    setc(ctx, color); ctx.fill()
            else:
                pts, widths = part[1], part[2]
                for (p, p2), w in zip(zip(pts, pts[1:]), widths):
                    ctx.move_to(*p); ctx.line_to(*p2)
                    setc(ctx, OUTC if pas == 0 else color)
                    ctx.set_line_width(w + 2 * LW if pas == 0 else w); ctx.stroke()


def foot(ctx, knee, ank, boots):
    ux, uy = knee[0] - ank[0], knee[1] - ank[1]
    L = math.hypot(ux, uy) or 1.0
    top = (ank[0] + ux / L * 16, ank[1] + uy / L * 16)
    if boots:
        limb(ctx, [ank, top], [60], WRAP)
        ctx.new_path(); ellipse(ctx, ank[0], ank[1] + 22, 44, 26); fs(ctx, CLOTH)
        sg = 1 if ank[0] >= 0 else -1
        ctx.move_to(ank[0] + sg * 10, ank[1] + 8); ctx.line_to(ank[0] + sg * 14, ank[1] + 44)
        setc(ctx, CLOTH_L); ctx.set_line_width(5); ctx.stroke()
    else:
        limb(ctx, [ank, top], [56], hx("FFFFFF"))
        ctx.new_path(); ellipse(ctx, ank[0], ank[1] + 22, 42, 25); fs(ctx, hx("2D2F36"))
        ctx.new_path(); ellipse(ctx, ank[0], ank[1] + 34, 34, 9); setc(ctx, hx("FFFFFF")); ctx.fill()


def draw_sword(ctx, fi, sw):
    ang, L = sw["ang"], sw.get("L", 330)
    ca, sa = math.cos(ang), math.sin(ang)
    nx, ny = -sa, ca
    pom = (fi[0] - ca * 58, fi[1] - sa * 58)
    g = (fi[0] + ca * 34, fi[1] + sa * 34)
    tip = (g[0] + ca * L, g[1] + sa * L)
    sh = (tip[0] - ca * 46, tip[1] - sa * 46)
    limb(ctx, [pom, g], [22], hx("2B2B33"))
    poly(ctx, [(g[0] + nx * 13, g[1] + ny * 13), (sh[0] + nx * 11, sh[1] + ny * 11), tip,
               (sh[0] - nx * 5, sh[1] - ny * 5), (g[0] - nx * 13, g[1] - ny * 13)])
    fs(ctx, hx("E8ECF2"), lw=5)
    ctx.move_to(g[0] + nx * 3 + ca * 14, g[1] + ny * 3 + sa * 14); ctx.line_to(sh[0] + nx * 3, sh[1] + ny * 3)
    setc(ctx, hx("9AA3B5")); ctx.set_line_width(4); ctx.stroke()
    limb(ctx, [(g[0] - nx * 26, g[1] - ny * 26), (g[0] + nx * 26, g[1] + ny * 26)], [13], hx("C9A227"))


def draw_head(ctx, pz, gear, t):
    has = gear.__contains__
    n = len(gear)
    for sgn in (-1, 1):
        ctx.new_path(); ctx.arc(sgn * 122, 8, 26, 0, 2 * PI); fs(ctx, SK)
    ctx.new_path(); ctx.arc(0, 0, 125, 0, 2 * PI); fs(ctx, SK)
    ninja = has("headband")
    band = CLOTH if ninja else hx("FFFFFF")
    ctx.save(); ctx.new_path(); ctx.arc(0, 0, 125 - LW / 2, 0, 2 * PI); ctx.clip()
    ctx.rectangle(-140, -84, 280, 44); setc(ctx, band); ctx.fill()
    ctx.rectangle(-140, -66 if ninja else -70, 280, 8 if ninja else 12); setc(ctx, hx("E53935")); ctx.fill()
    if has("mask"):
        ctx.rectangle(-140, 40, 280, 120); setc(ctx, CLOTH); ctx.fill()
        ctx.move_to(-140, 40); ctx.curve_to(-60, 30, 60, 30, 140, 40)
        setc(ctx, CLOTH_L); ctx.set_line_width(6); ctx.stroke()
        for k in (0, 1):
            ctx.move_to(-60 + k * 40, 80); ctx.curve_to(-40 + k * 40, 95, -20 + k * 40, 95, k * 40, 82)
            setc(ctx, CLOTH_L); ctx.set_line_width(4); ctx.stroke()
    ctx.move_to(-140, -84); ctx.line_to(140, -84); ctx.move_to(-140, -40); ctx.line_to(140, -40)
    setc(ctx, OUTC); ctx.set_line_width(5); ctx.stroke()
    ctx.restore()
    ctx.new_path(); ctx.arc(0, 0, 125, 0, 2 * PI); setc(ctx, OUTC); ctx.set_line_width(LW); ctx.stroke()
    for k, (dy, ang) in enumerate(((-72, -0.45), (-56, 0.15))):       # headband tails
        ctx.save(); ctx.translate(118, dy); ctx.rotate(ang + 0.12 * math.sin(t * 7 + k))
        ln = 84 if ninja else 52
        poly(ctx, [(0, -9), (ln, -15), (ln - 6, 13), (0, 9)]); fs(ctx, band, lw=5)
        ctx.restore()
    tilt = pz["brow"] if pz["brow"] is not None else min(1.0, n / 8.0)
    for sgn in (-1, 1):
        ctx.move_to(sgn * 70, -26 - 6 * tilt)
        ctx.curve_to(sgn * 55, -38, sgn * 32, -30 + 4 * tilt, sgn * 18, -20 + 8 * tilt)
        setc(ctx, OUTC); ctx.set_line_width(11); ctx.set_line_cap(ROUND); ctx.stroke()
    ey = pz["eyes"]
    lx, ly = pz["look"]
    for sgn in (-1, 1):
        if ey == "closed":
            ctx.new_path(); ctx.arc(sgn * 45, 4, 22, 0.12 * PI, 0.88 * PI)
            setc(ctx, OUTC); ctx.set_line_width(8); ctx.stroke()
        elif ey == "squeeze":
            ctx.move_to(sgn * 68, -2); ctx.line_to(sgn * 28, 14); ctx.line_to(sgn * 68, 30)
            setc(ctx, OUTC); ctx.set_line_width(8); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()
        else:
            wide = ey == "wide"
            ctx.new_path(); ellipse(ctx, sgn * 45, 12, 27, 36 if wide else 31 - 9 * tilt); fs(ctx, hx("FFFFFF"), lw=5)
            setc(ctx, hx("D7263D") if has("final") else hx("1A1A1A"))
            ctx.new_path(); ctx.arc(sgn * 45 + 3 + lx, 14 + ly, 9 if wide else 13, 0, 2 * PI); ctx.fill()
            setc(ctx, hx("FFFFFF"))
            ctx.new_path(); ctx.arc(sgn * 45 + 8 + lx, 9 + ly, 4.5, 0, 2 * PI); ctx.fill()
    if has("mask"):
        return
    for sgn in (-1, 1):
        ctx.new_path(); ellipse(ctx, sgn * 76, 56, 19, 11); setc(ctx, hx("FF6B6B", 0.5)); ctx.fill()
    m = pz["mouth"]
    if m == "auto":
        m = "smile" if n < 4 else "serious"
    my = 66
    if m == "smile":
        ctx.move_to(-40, my - 4); ctx.curve_to(-38, my + 52, 38, my + 52, 40, my - 4); ctx.close_path()
        fs(ctx, hx("6B1717"), lw=5)
    elif m == "serious":
        ctx.move_to(-26, my + 6); ctx.curve_to(-10, my, 10, my, 26, my + 6)
        setc(ctx, OUTC); ctx.set_line_width(8); ctx.stroke()
    elif m == "strain":
        rounded(ctx, -36, my - 8, 72, 34, 10); fs(ctx, hx("FFFFFF"), lw=5)
        for x in (-18, 0, 18):
            ctx.move_to(x, my - 8); ctx.line_to(x, my + 26)
        ctx.move_to(-36, my + 9); ctx.line_to(36, my + 9)
        setc(ctx, OUTC); ctx.set_line_width(4); ctx.stroke()
    elif m == "o":
        ctx.new_path(); ctx.arc(0, my + 12, 15, 0, 2 * PI); fs(ctx, hx("6B1717"), lw=5)
    elif m == "calm":
        ctx.move_to(-22, my + 4); ctx.curve_to(-8, my + 16, 8, my + 16, 22, my + 4)
        setc(ctx, OUTC); ctx.set_line_width(7); ctx.stroke()
    elif m == "brush":
        rounded(ctx, -30, my - 4, 60, 30, 12); fs(ctx, hx("FFFFFF"), lw=5)


def draw_char(ctx, pz, gear, t):
    """gear: the ninja pieces unlocked so far. Coordinates: feet on y = 0, up is negative."""
    has = gear.__contains__
    b, dx = pz["b"], pz["dx"]

    def U(x, y):
        return (x + dx, y + b)

    if has("katana") and pz["sword"] is None:          # sheathed across the back
        ctx.save(); ctx.translate(dx, b); ctx.set_line_cap(ROUND)
        for w, c in ((34, OUTC), (22, CLOTH)):
            ctx.move_to(120, -430); ctx.line_to(-150, -150); setc(ctx, c); ctx.set_line_width(w); ctx.stroke()
        ctx.new_path(); ctx.arc(120, -430, 26, 0, 2 * PI); fs(ctx, hx("C9A227"), lw=5)
        for w, c in ((30, OUTC), (20, hx("2B2B33"))):
            ctx.move_to(130, -440); ctx.line_to(198, -540); setc(ctx, c); ctx.set_line_width(w); ctx.stroke()
        for k in range(4):
            x, y = 140 + k * 15, -455 - k * 22
            poly(ctx, [(x, y - 7), (x + 6, y), (x, y + 7), (x - 6, y)]); setc(ctx, SASHC); ctx.fill()
        ctx.restore()
    legs = [(U(-46, -185), pz["kneeL"], pz["ankL"]), (U(46, -185), pz["kneeR"], pz["ankR"])]
    pelvis = ("poly", [U(-98, -258), U(98, -258), U(106, -176), U(46, -150), U(0, -164), U(-46, -150), U(-106, -176)])
    if has("pants"):
        blob(ctx, [("limb", list(l), [70, 58]) for l in legs] + [pelvis], CLOTH)
        for _, knee, ank in legs:
            m = mix(knee, ank, 0.6)
            ctx.move_to(m[0] - 26, m[1] + 6); ctx.line_to(m[0] + 26, m[1] - 8)
            setc(ctx, CLOTH_L); ctx.set_line_width(5); ctx.stroke()
    else:
        for l in legs:
            limb(ctx, list(l), [66, 54], SK)
    for _, knee, ank in legs:
        foot(ctx, knee, ank, has("boots"))
    if not has("pants"):
        blob(ctx, [("limb", [l[0], mix(l[0], l[1], 0.3)], [74]) for l in legs] + [pelvis], SHORTS)
        for sgn in (-1, 1):
            ctx.move_to(*U(sgn * 92, -250)); ctx.line_to(*U(sgn * 99, -186))
            setc(ctx, hx("FFFFFF")); ctx.set_line_width(7); ctx.stroke()
    poly(ctx, [U(-75, -400), U(-30, -438), U(30, -438), U(75, -400), U(0, -372)]); fs(ctx, SK)
    if has("gi"):
        ctx.move_to(*U(-78, -412)); ctx.curve_to(*U(-96, -380), *U(-112, -350), *U(-110, -320))
        ctx.line_to(*U(-98, -244)); ctx.line_to(*U(98, -244)); ctx.line_to(*U(110, -320))
        ctx.curve_to(*U(112, -350), *U(96, -380), *U(78, -412))
        ctx.line_to(*U(0, -300)); ctx.close_path(); fs(ctx, CLOTH)
        for sgn in (-1, 1):
            ctx.move_to(*U(sgn * 78, -412)); ctx.line_to(*U(-sgn * 30, -258))
            setc(ctx, CLOTH_L); ctx.set_line_width(12); ctx.stroke()
    else:
        ctx.move_to(*U(-60, -408))
        ctx.curve_to(*U(-66, -360), *U(-100, -345), *U(-104, -325))
        ctx.line_to(*U(-94, -250)); ctx.line_to(*U(94, -250)); ctx.line_to(*U(104, -325))
        ctx.curve_to(*U(100, -345), *U(66, -360), *U(60, -408))
        ctx.line_to(*U(36, -408)); ctx.curve_to(*U(36, -360), *U(-36, -360), *U(-36, -408))
        ctx.close_path(); fs(ctx, hx("FFFFFF"))
    if has("sash"):
        x0, y0 = U(-100, -268)
        ctx.rectangle(x0, y0, 200, 30); fs(ctx, SASHC, lw=6)
        for ddx, ddy, ang in ((-70, -240, 0.25), (-50, -238, -0.05)):
            ctx.save(); ctx.translate(*U(ddx, ddy)); ctx.rotate(ang + 0.10 * math.sin(t * 6 + ddx))
            poly(ctx, [(-9, 0), (9, 0), (12, 62), (-6, 66)]); fs(ctx, SASHC, lw=5); ctx.restore()

    def arm(sgn):
        key = "L" if sgn < 0 else "R"
        sh, el, fi, k = U(sgn * 112, -372), U(*pz["el" + key]), U(*pz["fi" + key]), pz["fs" + key]
        if has("wraps"):
            limb(ctx, [sh, el], [78], SK); limb(ctx, [el, fi], [58], WRAP)
            for u in (0.3, 0.55, 0.8):
                mx, my = mix(el, fi, u)
                ctx.move_to(mx - 22, my - 10); ctx.line_to(mx + 22, my + 10)
                setc(ctx, WRAP_D); ctx.set_line_width(4); ctx.stroke()
        else:
            limb(ctx, [sh, el, fi], [78, 58], SK)
        if pz["sword"] and pz["sword"]["side"] == sgn:
            draw_sword(ctx, fi, pz["sword"])
        ctx.new_path(); ctx.arc(fi[0], fi[1], 34 * k, 0, 2 * PI); fs(ctx, CLOTH if has("gloves") else SK)
        ctx.move_to(fi[0] - 16 * k, fi[1] - 4); ctx.line_to(fi[0] + 16 * k, fi[1] - 4)
        setc(ctx, CLOTH_L if has("gloves") else SK_D); ctx.set_line_width(4); ctx.stroke()

    for sgn in (-1, 1):
        if ("L" if sgn < 0 else "R") not in pz["front"]:
            arm(sgn)
    ctx.save(); ctx.translate(*U(pz["head"][0], -548 + pz["head"][1])); ctx.rotate(pz["tilt"])
    draw_head(ctx, pz, gear, t)
    ctx.restore()
    for sgn in (-1, 1):
        if ("L" if sgn < 0 else "R") in pz["front"]:
            arm(sgn)


def char_stamp(ctx, pz, gear, t, cx, cy, s, lean):
    """Draw the character as a sticker (white edge) with his feet origin at (cx, cy)."""
    cw, ch = int(860 * s) + 80, int(940 * s) + 80
    ox, oy = cw / 2.0, 40 + 860 * s
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, cw, ch)
    c2 = cairo.Context(surf)
    c2.translate(ox, oy); c2.scale(s, s); c2.rotate(lean)
    draw_char(c2, pz, gear, t)
    surf.flush()
    arr = np.ndarray((ch, cw, 4), np.uint8, surf.get_data())
    r = max(2, int(round(10 * s)))
    dil = cv2.dilate(np.ascontiguousarray(arr[..., 3]), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    bord = np.ascontiguousarray(np.repeat(dil[..., None], 4, axis=2))
    bs = cairo.ImageSurface.create_for_data(memoryview(bord), cairo.FORMAT_ARGB32, cw, ch, cw * 4)
    x0, y0 = round(cx - ox), round(cy - oy)
    ctx.set_source_surface(bs, x0, y0); ctx.paint()
    ctx.set_source_surface(surf, x0, y0); ctx.paint()


# ---------- scenery ----------
def make_bg(kind):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    if kind == "red":
        base, c0, c1, bar = "0E0103", ("E0102A", 0.85), ("8A0418", 0.55), (1, 0.2, 0.3)
    elif kind == "blue":
        base, c0, c1, bar = "030A1C", ("1E6BFF", 0.75), ("0B2C8A", 0.50), (0.3, 0.6, 1)
    else:
        base, c0, c1, bar = "050507", ("5A1020", 0.30), ("1A0A10", 0.25), None
    setc(ctx, hx(base)); ctx.paint()
    rg = cairo.RadialGradient(540, 1120, 50, 540, 1120, 980)
    rg.add_color_stop_rgba(0, *hx(c0[0], c0[1])); rg.add_color_stop_rgba(0.55, *hx(c1[0], c1[1])); rg.add_color_stop_rgba(1, *hx(base, 0))
    ctx.rectangle(0, 0, W, H); ctx.set_source(rg); ctx.fill()
    if bar:
        for x in (160, 920):
            g = cairo.LinearGradient(x - 90, 0, x + 90, 0)
            g.add_color_stop_rgba(0, *bar, 0); g.add_color_stop_rgba(0.5, *bar, 0.10); g.add_color_stop_rgba(1, *bar, 0)
            ctx.rectangle(x - 90, 0, 180, H); ctx.set_source(g); ctx.fill()
    else:                                              # one spotlight from above
        g = cairo.LinearGradient(0, 0, 0, GY)
        g.add_color_stop_rgba(0, 1, 1, 1, 0.20); g.add_color_stop_rgba(1, 1, 1, 1, 0.05)
        ctx.move_to(470, -40); ctx.line_to(610, -40); ctx.line_to(900, GY + 30); ctx.line_to(180, GY + 30); ctx.close_path()
        ctx.set_source(g); ctx.fill()
        ctx.save(); ctx.translate(540, GY + 20); ctx.scale(1, 0.22)
        rg = cairo.RadialGradient(0, 0, 20, 0, 0, 380)
        rg.add_color_stop_rgba(0, 1, 1, 1, 0.30); rg.add_color_stop_rgba(1, 1, 1, 1, 0)
        ctx.arc(0, 0, 380, 0, 2 * PI); ctx.set_source(rg); ctx.fill(); ctx.restore()
    ctx.rectangle(0, GY + 12, W, H - GY); setc(ctx, hx("000000", 0.35)); ctx.fill()
    surf.flush()
    a = np.ndarray((H, W, 4), np.uint8, surf.get_data()).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    vig = 1 - 0.55 * np.clip(((xx - 540) / 760.0) ** 2 + ((yy - 1000) / 1150.0) ** 2, 0, 1)
    a[..., :3] = a[..., :3] * vig[..., None] + np.random.default_rng(4).normal(0, 1.6, (H, W, 1))
    out = np.ascontiguousarray(np.clip(a, 0, 255).astype(np.uint8))
    out[..., 3] = 255
    _keep.append(out)
    return cairo.ImageSurface.create_for_data(memoryview(out), cairo.FORMAT_ARGB32, W, H, W * 4)


def smoke(t0, t, cx, cy, s, n, seed, spread):
    if t < t0 or t > t0 + 0.9:
        return []
    u = (t - t0) / 0.9
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        ang = rng.uniform(0, 2 * PI); dist = rng.uniform(0.3, 1.0) * 260 * s * spread
        r0 = rng.uniform(50, 110) * s * spread
        out.append((cx + math.cos(ang) * dist * (0.4 + u), cy + math.sin(ang) * dist * 0.8 * (0.4 + u) - 60 * u,
                    r0 * (0.6 + 0.8 * u), (1 - u) ** 1.5 * 0.95))
    return out


def draw_puffs(ctx, puffs):
    for x, y, r, a in puffs:
        g = cairo.RadialGradient(x, y, r * 0.2, x, y, r)
        g.add_color_stop_rgba(0, 0.95, 0.93, 0.95, a); g.add_color_stop_rgba(1, 0.8, 0.78, 0.82, 0)
        ctx.new_path(); ctx.arc(x, y, r, 0, 2 * PI); ctx.set_source(g); ctx.fill()


def rays(ctx, cx, cy, t, col, alpha, n=14, R=1700):
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(t * 0.6)
    for i in range(n):
        ctx.save(); ctx.rotate(i * 2 * PI / n)
        ctx.move_to(0, 0); ctx.line_to(-R * 0.09, -R); ctx.line_to(R * 0.09, -R); ctx.close_path()
        setc(ctx, hx(col, alpha)); ctx.fill(); ctx.restore()
    ctx.restore()


def sparks(ctx, cx, cy, seed, n=6, r0=190, r1=460):
    rng = np.random.default_rng(seed)
    ctx.set_line_cap(ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for _ in range(n):
        ang, r = rng.uniform(0, 2 * PI), rng.uniform(r0, r0 + 60)
        ctx.new_path(); ctx.move_to(cx + math.cos(ang) * r, cy + math.sin(ang) * r * 1.15)
        for _ in range(4):
            r += (r1 - r0) / 4; ang += rng.uniform(-0.25, 0.25)
            ctx.line_to(cx + math.cos(ang) * r, cy + math.sin(ang) * r * 1.15)
        setc(ctx, hx("FF2A44", 0.5)); ctx.set_line_width(13); ctx.stroke_preserve()
        setc(ctx, hx("FFE9A8")); ctx.set_line_width(5); ctx.stroke()


def ring_timer(ctx, cx, cy, frac, label):
    ctx.new_path(); ctx.arc(cx, cy, 62, 0, 2 * PI); setc(ctx, hx("000000", 0.5)); ctx.fill()
    ctx.new_path(); ctx.arc(cx, cy, 62, 0, 2 * PI); setc(ctx, hx("FFFFFF", 0.25)); ctx.set_line_width(12); ctx.stroke()
    ctx.set_line_cap(ROUND)
    ctx.new_path(); ctx.arc(cx, cy, 62, -PI / 2, -PI / 2 + 2 * PI * max(0.002, min(1.0, frac)))
    setc(ctx, hx("FFD400")); ctx.set_line_width(12); ctx.stroke()
    paint(ctx, text(("rt", label), [[(label, WHITE)]], 36), cx, cy)


def sweat(ctx, m2w, pz, lt, n=3):
    for k in range(n):
        u = (lt * 1.6 + k / n) % 1.0
        sgn = -1 if k % 2 else 1
        x, y = m2w((pz["dx"] + sgn * (140 + 50 * u), pz["b"] - 610 + 170 * u * u))
        ctx.new_path(); ctx.arc(x, y, 11 * (1 - 0.4 * u), 0, 2 * PI); setc(ctx, hx("9FE3FF", 0.9 * (1 - u))); ctx.fill()


def burst(ctx, x, y, r0, r1, col, n=8, lw=7):
    setc(ctx, col); ctx.set_line_width(lw); ctx.set_line_cap(ROUND)
    for i in range(n):
        a = i * 2 * PI / n + 0.3
        ctx.move_to(x + math.cos(a) * r0, y + math.sin(a) * r0); ctx.line_to(x + math.cos(a) * r1, y + math.sin(a) * r1)
    ctx.stroke()


def icon(ctx, kind, x, y, col, lw=6):
    setc(ctx, col); ctx.set_line_width(lw); ctx.set_line_cap(ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.new_path()
    if kind == "frame":
        ctx.rectangle(x - 40, y - 32, 80, 64); ctx.stroke()
        ctx.move_to(x - 28, y + 18); ctx.line_to(x - 8, y - 6); ctx.line_to(x + 6, y + 8); ctx.line_to(x + 16, y - 2)
        ctx.line_to(x + 28, y + 18); ctx.stroke()
    elif kind == "clock":
        ctx.arc(x, y, 38, 0, 2 * PI); ctx.stroke()
        ctx.move_to(x, y); ctx.line_to(x, y - 22); ctx.move_to(x, y); ctx.line_to(x + 16, y + 6); ctx.stroke()
    elif kind == "lamp":
        ctx.move_to(x - 16, y - 36); ctx.line_to(x + 16, y - 36); ctx.line_to(x + 32, y); ctx.line_to(x - 32, y)
        ctx.close_path(); ctx.stroke()
        ctx.move_to(x, y); ctx.line_to(x, y + 30); ctx.move_to(x - 20, y + 34); ctx.line_to(x + 20, y + 34); ctx.stroke()
    elif kind == "window":
        ctx.rectangle(x - 36, y - 36, 72, 72); ctx.stroke()
        ctx.move_to(x, y - 36); ctx.line_to(x, y + 36); ctx.move_to(x - 36, y); ctx.line_to(x + 36, y); ctx.stroke()
    elif kind == "plant":
        ctx.move_to(x - 24, y + 4); ctx.line_to(x + 24, y + 4); ctx.line_to(x + 16, y + 36); ctx.line_to(x - 16, y + 36)
        ctx.close_path(); ctx.stroke()
        for a in (-0.6, 0.0, 0.6):
            ctx.move_to(x, y + 4); ctx.curve_to(x + 30 * a, y - 14, x + 50 * a, y - 30, x + 44 * a, y - 40); ctx.stroke()
    elif kind == "books":
        for k, (w, d) in enumerate(((72, 0), (60, 6), (66, -4))):
            ctx.rectangle(x - w / 2 + d, y + 14 - k * 22, w, 18); ctx.stroke()
    elif kind == "mug":
        ctx.rectangle(x - 28, y - 26, 48, 56); ctx.stroke()
        ctx.new_path(); ctx.arc(x + 22, y + 2, 16, -PI / 2, PI / 2); ctx.stroke()
    elif kind == "key":
        ctx.arc(x - 20, y, 18, 0, 2 * PI); ctx.stroke()
        ctx.move_to(x - 2, y); ctx.line_to(x + 40, y); ctx.move_to(x + 24, y); ctx.line_to(x + 24, y + 14)
        ctx.move_to(x + 38, y); ctx.line_to(x + 38, y + 14); ctx.stroke()
    elif kind == "phone":
        rounded(ctx, x - 22, y - 38, 44, 76, 9); ctx.stroke()
        ctx.move_to(x - 7, y + 26); ctx.line_to(x + 7, y + 26); ctx.stroke()
    elif kind == "chair":
        ctx.rectangle(x - 24, y - 40, 48, 40); ctx.stroke()
        ctx.move_to(x - 30, y + 4); ctx.line_to(x + 30, y + 4); ctx.move_to(x - 24, y + 4); ctx.line_to(x - 24, y + 38)
        ctx.move_to(x + 24, y + 4); ctx.line_to(x + 24, y + 38); ctx.stroke()


def brackets(ctx, x, y, r, col, lw=7, k=24):
    setc(ctx, col); ctx.set_line_width(lw); ctx.set_line_cap(ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.new_path()
    for sx in (-1, 1):
        for sy in (-1, 1):
            ctx.move_to(x + sx * r, y + sy * (r - k)); ctx.line_to(x + sx * r, y + sy * r); ctx.line_to(x + sx * (r - k), y + sy * r)
    ctx.stroke()


# ---------- the scenes: what he does for each habit ----------
def stage(pz, **kw):
    st = dict(pose=pz, s=1.0, lean=0.0, pivot=None, x=540.0, y=float(GY), bg="red", behind=None, front=None, gear=None)
    st.update(kw)
    return st


def sc_hook(lt, sg, t):
    if lt < 0.85:                                        # open on where this is going
        u = lt
        pz = base_pose(b=3 * math.sin(t * 9), kneeL=(-70, -100), ankL=(-72, -48), kneeR=(70, -100), ankR=(72, -48),
                       elL=(-190, -392), fiL=(-176, -505), elR=(190, -392), fiR=(176, -505), brow=1.0)

        def behind(ctx):
            rays(ctx, 540, GY - 340, t, "FFD84A", 0.10)

        def front(ctx, m2w):
            paint(ctx, pill("hk3", [("YOU, AFTER #10", BLACK), ("emoji", "1f440")], 40, GOLD, txt=BLACK), 285, 832, rot=-0.12)

        return stage(pz, gear=ALL, s=0.95 * (1 + 0.14 * (1 - ease(u / 0.2))), aura=1.0, behind=behind, front=front)
    u = lt - 0.85
    bob = 5 * math.sin(2 * PI * 1.5 * lt)
    if u < 0.9:                                          # back to normal: stares at his hands
        pz = base_pose(b=bob, eyes="wide", look=(0, 7), mouth="o", brow=0.0,
                       elL=(-150, -318), fiL=(-92, -400), elR=(150, -318), fiR=(92, -400))
    else:
        w = math.sin(2 * PI * 3.0 * lt)
        pz = base_pose(b=bob, mouth="smile", elL=(-168, -292), fiL=(-110, -234), elR=(170, -372), fiR=(214 + 22 * w, -474))

    def front(ctx, m2w):
        if u < 0.9:
            k = ease(u / 0.12) * (1 - ease((u - 0.7) / 0.2))
            paint(ctx, text("q", [[("?", YEL)]], 150), 735, GY - 630, k=0.5 + 0.5 * k, alpha=k, rot=0.2)

    return stage(pz, gear=(), s=0.95, front=front)


def sc_balance(lt, sg, t):
    tu = sg["tu"]
    up = ease(lt / 0.25) * (1 - ease((lt - tu + 0.05) / 0.15))
    w, w2, br = math.sin(2 * PI * 1.25 * lt), math.sin(2 * PI * 2.9 * lt + 1.0), math.sin(2 * PI * 5.5 * lt)
    pz = base_pose(kneeR=mix((60, -100), (112, -152), up), ankR=mix((56, -48), (80, -106), up),
                   elL=mix((-150, -300), (-198, -352 + 10 * w2), up), fiL=mix((-88, -380), (-288, -372 - 24 * w2), up),
                   elR=mix((150, -300), (158, -332), up), fiR=mix((88, -380), (68 + 10 * br, -458), up),
                   front=("R",) if up > 0.5 else (), mouth="brush" if up > 0.5 else "auto", brow=0.0)

    def front(ctx, m2w):
        if up < 0.5:
            return
        f = m2w((68 + 10 * br, -458)); m = m2w((6 + 8 * br, -476))
        ctx.set_line_cap(ROUND)
        for wd, c in ((20, OUTC), (11, hx("3EC1FF"))):
            ctx.move_to(f[0] + 26, f[1] + 16); ctx.line_to(*m); setc(ctx, c); ctx.set_line_width(wd); ctx.stroke()
        ctx.rectangle(m[0] - 18, m[1] - 16, 30, 16); fs(ctx, hx("FFFFFF"), lw=4)
        for k, (ox, oy, r) in enumerate(((-34, 14, 12), (-22, 30, 9), (30, 26, 10), (-44, -6, 7))):
            ctx.new_path(); ctx.arc(m[0] + ox + 3 * math.sin(lt * 9 + k), m[1] + oy, r, 0, 2 * PI); fs(ctx, hx("FFFFFF"), lw=3)
        for sgn in (-1, 1):                              # wobble marks
            x, y = m2w((sgn * 250, -470))
            for k in (0, 1):
                ctx.new_path(); ctx.arc(x - sgn * 60, y, 70 + k * 28, -0.35 if sgn > 0 else PI - 0.35, 0.35 if sgn > 0 else PI + 0.35)
                setc(ctx, hx("FFFFFF", 0.55 * abs(w))); ctx.set_line_width(7); ctx.stroke()

    return stage(pz, lean=0.07 * w * up, pivot=((-56, 0), (540 - 56, GY)), front=front)


def sc_squat(lt, sg, t):
    tu = sg["tu"]
    d = ease(lt / 0.3) * (1 - ease((lt - tu) / 0.18))
    late = lt > tu * 0.5 and d > 0.5
    b = 108 * d + 4 * math.sin(2 * PI * 2 * lt) * d + (2 * math.sin(2 * PI * 14 * lt) if late else 0)

    def leg(s_):
        return mix((s_ * 60, -100), (s_ * 134, -126), d), mix((s_ * 56, -48), (s_ * 86, -48), d)

    (kl, al), (kr, ar) = leg(-1), leg(1)
    pz = base_pose(b=b, kneeL=kl, ankL=al, kneeR=kr, ankR=ar,
                   elL=mix((-150, -300), (-122, -292), d), fiL=mix((-88, -380), (-30, -350), d),
                   elR=mix((150, -300), (122, -292), d), fiR=mix((88, -380), (30, -350), d),
                   mouth="strain" if late else "auto", brow=0.6 if late else None)

    def behind(ctx):
        ring_timer(ctx, 815, 985, min(1.0, lt / tu), "2:00")

    def front(ctx, m2w):
        if late:
            sweat(ctx, m2w, pz, lt)

    return stage(pz, behind=behind, front=front)


STEP_H = 36


def sc_stairs(lt, sg, t):
    tu = sg["tu"]
    T = tu - 0.1
    st_ = T / 5.0
    if lt < T:
        c = min(4, int(lt / st_)); f = (lt - c * st_) / st_
        hop = ease((f - 0.45) / 0.55)
    else:
        c, hop = 4, 1.0
    p = c + hop
    lift = math.sin(PI * hop)
    sgn = -1 if c % 2 == 0 else 1

    def leg(s_):
        if s_ == sgn:
            return (s_ * (54 + 18 * lift), -100 - 60 * lift), (s_ * (50 + 10 * lift), -48 - 78 * lift)
        return (s_ * 60, -100), (s_ * 56, -48)

    (kl, al), (kr, ar) = leg(-1), leg(1)
    wob = math.sin(2 * PI * lt / 0.9)
    pz = base_pose(b=-8 * lift, kneeL=kl, ankL=al, kneeR=kr, ankR=ar,
                   elL=(-150, -322), fiL=(-108, -408 + 6 * wob), elR=(150, -322), fiR=(108, -408 - 6 * wob),
                   look=(9 if wob > 0 else -9, 0), mouth="o", brow=0.2)

    def behind(ctx):
        for k in range(8, 0, -1):
            w = 880 - k * 62
            y = GY - k * STEP_H
            ctx.rectangle(540 - w / 2, y, w, STEP_H + 1); setc(ctx, hx("14060A")); ctx.fill()
            ctx.rectangle(540 - w / 2 - 8, y - 8, w + 16, 8); setc(ctx, hx("FF2A44", max(0.15, 0.7 - 0.07 * k))); ctx.fill()

    def front(ctx, m2w):
        for j in range(1, 6):                            # a "muted" badge pops on every landing
            d = lt - j * st_
            if 0 <= d < 0.4:
                k = ease(d / 0.1) * (1 - ease((d - 0.28) / 0.12))
                paint(ctx, emoji("1f92b", 96), 540 + (250 if j % 2 else -250), GY - j * STEP_H - 60, k=0.4 + 0.6 * k, alpha=k)

    return stage(pz, y=GY - p * STEP_H - 22 * lift, s=1.0 - 0.03 * p, behind=behind, front=front)


BAR_Y = 820


def sc_hang(lt, sg, t):
    tu = sg["tu"]
    pr = min(1.0, lt / tu)
    sw = math.sin(2 * PI * 0.6 * lt)
    lean = 0.05 * sw + 0.008 * math.sin(2 * PI * 17 * lt) * pr
    lag = math.sin(2 * PI * 0.6 * lt - 0.8)
    pz = base_pose(elL=(-130, -520), fiL=(-118, -690), elR=(130, -520), fiR=(118, -690),
                   kneeL=(-58 + 8 * lag, -104), ankL=(-54 + 20 * lag, -50), kneeR=(58 + 8 * lag, -104), ankR=(54 + 20 * lag, -50),
                   mouth="strain" if pr > 0.45 else "auto", eyes="squeeze" if pr > 0.78 else "open", brow=0.7 * pr)

    def behind(ctx):
        for x in (292, 788):
            ctx.rectangle(x - 12, BAR_Y - 34, 24, GY - BAR_Y + 40); setc(ctx, hx("0B0B10")); ctx.fill()
            ctx.rectangle(x - 12, BAR_Y - 34, 6, GY - BAR_Y + 40); setc(ctx, hx("FF2A44", 0.5)); ctx.fill()
        ctx.set_line_cap(ROUND)
        for w, c in ((30, OUTC), (18, hx("C9CED8"))):
            ctx.move_to(262, BAR_Y); ctx.line_to(818, BAR_Y); setc(ctx, c); ctx.set_line_width(w); ctx.stroke()
        ring_timer(ctx, 172, 1040, pr, "1:00")

    def front(ctx, m2w):
        if pr > 0.4:
            sweat(ctx, m2w, pz, lt)

    return stage(pz, s=0.84, lean=lean, pivot=((0, -690), (540, BAR_Y + 4)), behind=behind, front=front, shadow_at=(540, GY))


def sc_ball(lt, sg, t):
    tu = sg["tu"]
    Pd = tu / 3.0
    live = lt < tu
    c = min(2, int(lt / Pd))
    u = (lt - c * Pd) / Pd if live else 1.0
    sd = 1 if c % 2 == 0 else -1
    r = ease((u - 0.2) / 0.25) if u < 0.5 else 1.0 if u < 0.62 else 1 - ease((u - 0.62) / 0.2)
    if not live:
        r = 0.0
    bob = 4 * math.sin(2 * PI * 1.8 * lt)
    arms = {}
    for s_ in (-1, 1):
        key = "L" if s_ < 0 else "R"
        rr = r if s_ == sd else 0.0
        arms["el" + key] = mix((s_ * 150, -300), (s_ * 172, -402), rr)
        arms["fi" + key] = mix((s_ * 88, -380), (s_ * 212, -476), rr)
    held = live and 0.5 <= u < 0.62
    pz = base_pose(b=bob, look=(sd * 9, -5) if live else (0, 0), brow=0.7, mouth="o" if held else "auto", **arms)

    def front(ctx, m2w):
        if not live:
            return
        C = m2w((sd * 212, -476 + bob))
        S, E = (540 + sd * 690, GY - 720.0), (540 + sd * 690, GY - 470.0)

        def pos(uu):
            if uu < 0.5:
                k = uu / 0.5
                x, y = mix(S, C, k)
                return x, y - 110 * math.sin(PI * k)
            if uu < 0.62:
                return C
            k = (uu - 0.62) / 0.38
            x, y = mix(C, E, k)
            return x, y - 60 * math.sin(PI * k)

        if not held:
            for j in range(4, 0, -1):
                uu = u - j * 0.035
                if uu > 0:
                    x, y = pos(uu)
                    ctx.new_path(); ctx.arc(x, y, 34 - 4 * j, 0, 2 * PI); setc(ctx, hx("D8FF3E", 0.10 * (5 - j))); ctx.fill()
        x, y = pos(u)
        ctx.new_path(); ctx.arc(x, y, 35, 0, 2 * PI); fs(ctx, hx("D8FF3E"), lw=6)
        ctx.new_path(); ctx.arc(x - 40, y, 42, -0.55, 0.55); setc(ctx, hx("FFFFFF")); ctx.set_line_width(5); ctx.stroke()
        if 0.5 <= u < 0.6:
            k = (u - 0.5) / 0.1
            burst(ctx, C[0], C[1], 54 + 24 * k, 84 + 50 * k, hx("FFFFFF", 1 - k), n=10)

    return stage(pz, front=front)


def sc_calm(lt, sg, t):
    tu = sg["tu"]
    tin = tu / 3.0
    br = ease(lt / tin) if lt < tin else 1 - ease((lt - tin) / (tu - tin))
    pz = base_pose(b=-9 * br, eyes="closed", mouth="calm", brow=0.0,
                   elL=(-122, -296), fiL=(-26, -352), elR=(122, -296), fiR=(26, -352))
    cx, cy = 540, GY - 345
    R = 250 + 80 * br

    def behind(ctx):
        rg = cairo.RadialGradient(cx, cy, R * 0.2, cx, cy, R)
        rg.add_color_stop_rgba(0, 0.5, 0.85, 1, 0.04); rg.add_color_stop_rgba(1, 0.5, 0.85, 1, 0.22)
        ctx.new_path(); ctx.arc(cx, cy, R, 0, 2 * PI); ctx.set_source(rg); ctx.fill()
        ctx.new_path(); ctx.arc(cx, cy, R, 0, 2 * PI); setc(ctx, hx("9FE3FF", 0.9)); ctx.set_line_width(8); ctx.stroke()
        ctx.new_path(); ctx.arc(cx, cy, 250, 0, 2 * PI); setc(ctx, hx("9FE3FF", 0.25)); ctx.set_line_width(3); ctx.stroke()
        if lt < tin:
            lab = text("in", [[("BREATHE IN", WHITE)]], 42)
        else:
            lab = text("out", [[("OUT… ", WHITE), ("TWICE AS LONG", (159, 227, 255, 255))]], 42)
        if lt < tu:
            paint(ctx, lab, 540, PILL_Y - 2)

    def front(ctx, m2w):
        if lt < tin:
            return
        mth = m2w((0, -548 + pz["b"] + 80))
        for k in range(6):                               # one long breath out
            age = (lt - tin) - k * 0.22
            if 0 < age < 1.4:
                x = mth[0] + 30 + 70 * age + 12 * math.sin(age * 5 + k); y = mth[1] - 20 - 110 * age
                r = 16 + 34 * age
                rg = cairo.RadialGradient(x, y, r * 0.2, x, y, r)
                rg.add_color_stop_rgba(0, 1, 1, 1, 0.55 * (1 - age / 1.4)); rg.add_color_stop_rgba(1, 1, 1, 1, 0)
                ctx.new_path(); ctx.arc(x, y, r, 0, 2 * PI); ctx.set_source(rg); ctx.fill()

    return stage(pz, bg="blue", behind=behind, front=front)


OBJ = [(200, 880, "frame"), (840, 880, "clock"), (180, 1030, "lamp"), (815, 1030, "window"), (180, 1180, "plant"),
       (815, 1180, "books"), (185, 1330, "mug"), (815, 1330, "key"), (215, 1455, "phone"), (800, 1455, "chair")]


def sc_aware(lt, sg, t):
    tu = sg["tu"]
    lock = [0.18 + k * (tu - 0.5) / 9.0 for k in range(10)]
    n = sum(1 for x in lock if lt >= x)
    cur = OBJ[max(0, n - 1)]
    sgn = -1 if cur[0] < 540 else 1
    on = n > 0 and lt < tu
    pz = base_pose(b=4 * math.sin(2 * PI * 0.9 * t), head=(6 * sgn if on else 0, 0), eyes="wide" if on else "open",
                   look=(9 * sgn, max(-6, min(6, (cur[1] - 1080) / 55.0))) if on else (0, 0), brow=0.3)

    def behind(ctx):
        for k, (x, y, kind) in enumerate(OBJ):
            got = lt >= lock[k]
            icon(ctx, kind, x, y, hx("FFD400") if got else hx("FFFFFF", 0.30))
            if got:
                d = lt - lock[k]
                brackets(ctx, x, y, 62 * (1 + 0.6 * (1 - ease(d / 0.12))), hx("FFD400"))

    def front(ctx, m2w):
        if n:
            paint(ctx, pill(("aw", n), [(f"{n}/10", BLACK)], 46, GOLD, txt=BLACK), 540, PILL_Y)

    return stage(pz, behind=behind, front=front)


def sc_sprint(lt, sg, t):
    tu = sg["tu"]
    live = lt < tu
    pz = run_pose(2 * PI * 4.2 * lt, brow=1.0) if live else base_pose(b=4 * math.sin(2 * PI * 0.9 * t), brow=1.0)
    n = min(10, 1 + int(lt / (tu / 10.0)))

    def behind(ctx):
        if not live:
            return
        rng = np.random.default_rng(int(lt * FPS) * 7 + 3)
        setc(ctx, hx("FFFFFF", 0.5)); ctx.set_line_cap(ROUND)
        for _ in range(26):
            ang, r0, ln = rng.uniform(0, 2 * PI), rng.uniform(430, 900), rng.uniform(120, 360)
            ctx.move_to(540 + math.cos(ang) * r0, 1130 + math.sin(ang) * r0 * 1.25)
            ctx.line_to(540 + math.cos(ang) * (r0 + ln), 1130 + math.sin(ang) * (r0 + ln) * 1.25)
            ctx.set_line_width(rng.uniform(3, 8)); ctx.stroke()
        for k in range(6):                               # the floor rushing past
            u = (lt * 2.4 + k / 6.0) % 1.0
            w = 200 + 900 * u
            setc(ctx, hx("FFFFFF", 0.10 + 0.25 * u)); ctx.rectangle(540 - w / 2, GY + 14 + 380 * u * u, w, 4 + 10 * u); ctx.fill()

    def front(ctx, m2w):
        paint(ctx, pill(("sp", n), [(f"SPRINT {n}/10", BLACK)], 46, GOLD, txt=BLACK), 540, PILL_Y)
        if live:
            for k in range(3):
                u = (lt * 3.0 + k / 3.0) % 1.0
                x = 540 + (-1 if k % 2 else 1) * (90 + 120 * u)
                ctx.new_path(); ctx.arc(x, GY + 6 - 30 * u, 14 + 26 * u, 0, 2 * PI); setc(ctx, hx("FFFFFF", 0.35 * (1 - u))); ctx.fill()

    return stage(pz, behind=behind, front=front)


def sc_split(lt, sg, t):
    tu = sg["tu"]
    d = ease(lt / 1.0) * (1 - ease((lt - tu) / 0.16))
    hold = lt > 1.0 and d > 0.5
    b = 94 * d + (2.2 * math.sin(2 * PI * 13 * lt) if hold else 0)

    def leg(s_):
        return mix((s_ * 60, -100), (s_ * 156, -72), d), mix((s_ * 56, -48), (s_ * 268, -44), d)

    (kl, al), (kr, ar) = leg(-1), leg(1)
    pz = base_pose(b=b, kneeL=kl, ankL=al, kneeR=kr, ankR=ar,
                   elL=mix((-150, -300), (-158, -296), d), fiL=mix((-88, -380), (-130, -226), d),
                   elR=mix((150, -300), (158, -296), d), fiR=mix((88, -380), (130, -226), d),
                   mouth="strain" if d > 0.55 else "auto", eyes="wide" if d > 0.55 else "open", brow=0.3)

    def behind(ctx):
        paint(ctx, emoji("1f319", 110), 835, 860, rot=0.2)

    def front(ctx, m2w):
        if d > 0.5:
            sweat(ctx, m2w, pz, lt, n=4)

    return stage(pz, behind=behind, front=front)


def sc_alone(lt, sg, t):
    Pd = 0.34
    c = int(lt / Pd)
    u = (lt - c * Pd) / Pd
    sd = 1 if c % 2 == 0 else -1
    ext = math.sin(PI * min(1.0, u / 0.55)) if u < 0.55 else 0.0
    arms, fr = {}, []
    for s_ in (-1, 1):
        key = "L" if s_ < 0 else "R"
        e = ext if s_ == sd else 0.0
        arms["el" + key] = mix((s_ * 150, -300), (s_ * 84, -322), e)
        arms["fi" + key] = mix((s_ * 88, -380), (s_ * 14, -398), e)
        arms["fs" + key] = 1 + 0.85 * e
        if e > 0.25:
            fr.append(key)
    pz = base_pose(b=4 * math.sin(2 * PI * 2.2 * lt), dx=sd * 7 * ext, brow=1.0, front=tuple(fr), **arms)

    def behind(ctx):
        paint(ctx, pill("5am", [("5:00 AM", (255, 70, 90, 255))], 44, (12, 12, 16, 255), txt=(255, 70, 90, 255)), 215, 835)

    def front(ctx, m2w):
        if ext > 0.6:
            x, y = m2w((sd * 14 + pz["dx"], -398 + pz["b"]))
            burst(ctx, x, y, 78, 118, hx("FFFFFF", 0.9), n=10)
        sweat(ctx, m2w, pz, lt)

    return stage(pz, bg="dark", behind=behind, front=front)


def sc_xform(lt, sg, t):
    R0, S0 = 2 * BEAT, 4 * BEAT
    wide = dict(kneeL=(-70, -100), ankL=(-72, -48), kneeR=(70, -100), ankR=(72, -48))
    if lt < R0:                                          # powering up
        d, pr = ease(lt / 0.3), lt / R0
        pz = base_pose(b=34 * d + 2.5 * math.sin(2 * PI * 19 * lt), dx=3 * pr * math.sin(2 * PI * 23 * lt),
                       kneeL=(-74, -104), ankL=(-62, -48), kneeR=(74, -104), ankR=(62, -48),
                       elL=(-170, -302), fiL=(-178, -226), elR=(170, -302), fiR=(178, -226),
                       head=(0, 8 * d), eyes="squeeze", mouth="strain", brow=1.0)

        def behind(ctx):
            setc(ctx, hx("000000", 0.5 * d)); ctx.rectangle(-200, -200, W + 400, H + 400); ctx.fill()
            cx, cy = 540, GY - 330
            for k in range(3):                           # rings of energy closing in
                u = (pr * 1.7 + k / 3.0) % 1.0
                ctx.new_path(); ctx.arc(cx, cy, 580 - 440 * u, 0, 2 * PI)
                setc(ctx, hx("FF2A44", 0.15 + 0.6 * u)); ctx.set_line_width(4 + 10 * u); ctx.stroke()
            rng = np.random.default_rng(7)
            for k in range(18):                          # bits of the floor lifting off
                x, sp, sz = 540 + rng.uniform(-430, 430), rng.uniform(160, 420), rng.uniform(7, 17)
                ctx.rectangle(x, GY + 30 - sp * lt - 20 * math.sin(lt * 5 + k), sz, sz); setc(ctx, hx("FF5A6E", 0.85)); ctx.fill()
            if pr > 0.2:
                sparks(ctx, cx, cy, int(lt * FPS) + 100, n=3 + int(5 * pr))

        return stage(pz, bg="dark", behind=behind, gear=ALL[:9], shake=2 + 9 * pr, zoom=0.10 * pr, aura=0.3 + 0.6 * pr)
    u = lt - R0
    pop = 1 - ease(u / 0.28)
    if lt < S0 - 0.2:
        pz = base_pose(b=3 * math.sin(t * 9), elL=(-190, -392), fiL=(-176, -505), elR=(190, -392), fiR=(176, -505), brow=1.0, **wide)
    elif lt < S0:                                        # sword up
        pz = base_pose(dx=6, elR=(188, -402), fiR=(216, -512), brow=1.0, sword=dict(side=1, ang=-1.15), **wide)
    else:                                                # the cut
        pz = base_pose(dx=-8, b=10, elR=(98, -318), fiR=(-30, -262), brow=1.0, sword=dict(side=1, ang=2.45), **wide)

    def behind(ctx):
        cx, cy = 540, GY - 360
        rays(ctx, cx, cy, t, "FFD84A", 0.10 + 0.12 * pop)
        if u < 0.6:
            ctx.new_path(); ctx.arc(cx, cy, 140 + 1500 * u, 0, 2 * PI)
            setc(ctx, hx("FFFFFF", 0.7 * (1 - u / 0.6))); ctx.set_line_width(26 * (1 - u / 0.6) + 2); ctx.stroke()

    def front(ctx, m2w):
        v = lt - S0
        if 0 <= v < 0.35:                                # the arc of the blade
            cx, cy = m2w((0, -330))
            a = 1 - v / 0.35
            mid = 0.65
            for dl, c in ((52, hx("FF2A44", 0.6 * a)), (30, hx("FFFFFF", 0.95 * a))):
                ctx.new_path(); ctx.arc(cx, cy, 430, -1.25, 2.55)
                ctx.arc_negative(cx - dl * math.cos(mid), cy - dl * math.sin(mid), 430 - dl, 2.55, -1.25)
                ctx.close_path(); setc(ctx, c); ctx.fill()

    return stage(pz, behind=behind, front=front, gear=ALL, s=1.06 + 0.24 * pop, aura=1.0, zoom=0.05 * pop)


def sc_end(lt, sg, t):
    pz = base_pose(b=4 * math.sin(2 * PI * 0.9 * t), elL=(-172, -296), fiL=(-114, -236), elR=(176, -300), fiR=(214, -336),
                   brow=1.0, sword=dict(side=1, ang=-PI / 2 + 0.1, L=310))

    def behind(ctx):
        rays(ctx, 540, GY - 330, t, "FFD84A", 0.07)

    return stage(pz, gear=ALL, s=0.9, aura=0.8, behind=behind)


SC = {1: sc_balance, 2: sc_squat, 3: sc_stairs, 4: sc_hang, 5: sc_ball, 6: sc_calm, 7: sc_aware, 8: sc_sprint,
      9: sc_split, 10: sc_alone}
CUT_A, CUT_B = (1140.0, 560.0), (-60.0, 1340.0)        # the line the sword leaves across the screen


# ---------- build ----------
def build(preview=None):
    segs, total_t = timeline()
    total = int(round(total_t * FPS))
    habits = [s for s in segs if s["kind"] == "habit"]
    xf = next(s for s in segs if s["kind"] == "xform")
    TU = {s["i"]: s["start"] + s["tu"] for s in habits[:9]}
    TU[10] = xf["start"] + 2 * BEAT
    T_SLASH = xf["start"] + 4 * BEAT
    bgs = {k: make_bg(k) for k in ("red", "blue", "dark")}

    def gear_at(t):
        return tuple(ALL[k - 1] for k in range(1, 11) if t >= TU[k] - 1e-6)

    def stage_at(t):
        si = max(i for i, s in enumerate(segs) if s["start"] <= t + 1e-6)
        sg = segs[si]
        lt = t - sg["start"]
        if sg["kind"] == "hook": st = sc_hook(lt, sg, t)
        elif sg["kind"] == "habit": st = SC[sg["i"]](lt, sg, t)
        elif sg["kind"] == "xform": st = sc_xform(lt, sg, t)
        else: st = sc_end(lt, sg, t)
        if st["gear"] is None:
            st["gear"] = gear_at(t)
        s, lean = st["s"], st["lean"]
        c, sn = math.cos(lean), math.sin(lean)
        if st["pivot"]:
            (px, py), (wx, wy) = st["pivot"]
            cx, cy = wx - s * (px * c - py * sn), wy - s * (px * sn + py * c)
        else:
            cx, cy = st["x"], st["y"]
        st["cx"], st["cy"] = cx, cy
        st["m2w"] = lambda p, cx=cx, cy=cy, s=s, c=c, sn=sn: (cx + s * (p[0] * c - p[1] * sn), cy + s * (p[0] * sn + p[1] * c))
        return sg, lt, st

    bursts = []                                          # smoke: (t0, x, y, scale, n, seed, spread)
    for k in range(1, 10):
        _, _, st = stage_at(TU[k] - 0.02)
        x, y = st["m2w"]((0, -330))
        bursts.append((TU[k] - 0.04, x, y, 0.9, 10, k, 1.0))
    bursts.append((TU[10] - 0.05, 540, GY - 360, 1.0, 28, 99, 1.8))
    bursts.append((0.81, 540, GY - 320, 0.9, 12, 42, 1.1))
    flashes = [(TU[k], 0.22, 0.12) for k in range(1, 10)] + [(TU[10], 1.0, 0.22), (T_SLASH, 0.6, 0.10), (0.83, 0.4, 0.10)]
    yy, xx = np.mgrid[0:H, 0:W]
    upper = ((CUT_B[0] - CUT_A[0]) * (yy - CUT_A[1]) - (CUT_B[1] - CUT_A[1]) * (xx - CUT_A[0])) > 0
    cl = math.hypot(CUT_A[0] - CUT_B[0], CUT_A[1] - CUT_B[1])
    cdir = ((CUT_A[0] - CUT_B[0]) / cl, (CUT_A[1] - CUT_B[1]) / cl)
    chips = [("0–3  NPC", (150, 152, 165, 255), BLACK, 335, 560), ("4–6  TRAINEE", (255, 255, 255, 255), BLACK, 745, 560),
             ("7–9  SHADOW", (215, 38, 61, 255), WHITE, 335, 662), ("10  NINJA", GOLD, BLACK, 745, 662)]

    def draw_meter(ctx, n, t):
        pop = 0.0
        for tu_ in TU.values():
            d = t - tu_
            if 0 <= d < 0.25:
                pop = 1 - d / 0.25
        gold = n >= 10
        ctx.save(); ctx.translate(540, 300); ctx.scale(1 + 0.10 * pop, 1 + 0.10 * pop); ctx.translate(-540, -250)
        paint(ctx, text(("m", n), [[("NINJA MODE", WHITE), (f"  {n * 10}%", YEL if gold else RED)]], 46), 566, 208)
        paint(ctx, emoji("1f977", 62), 192, 258)
        for k in range(10):
            rounded(ctx, 240 + k * 66, 244, 58, 28, 8)
            setc(ctx, (hx("FFD400") if gold else hx("FF2A44")) if k < n else hx("FFFFFF", 0.16)); ctx.fill()
            if k == n - 1 and pop > 0:
                rounded(ctx, 240 + k * 66, 244, 58, 28, 8); setc(ctx, hx("FFFFFF", pop)); ctx.fill()
        ctx.restore()

    def frame(g):
        t = g / FPS
        sg, lt, st = stage_at(t)
        gear = st["gear"]
        n = len(gear)
        kind = sg["kind"]
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        ctx = cairo.Context(surf)
        setc(ctx, (0, 0, 0)); ctx.paint()
        # camera: a slow drift, a punch-in on every cut, a jolt on every unlock
        z = 1.02 + st.get("zoom", 0.0)
        shx, shy = 5 * math.sin(t * 0.9), 3 * math.sin(t * 1.3)
        if kind in ("habit", "end"):
            z += 0.07 * (1 - ease(lt / 0.22))
        for k, tu_ in TU.items():
            d = t - tu_
            if 0 <= d < 0.28:
                a = (18 if k == 10 else 9) * (1 - d / 0.28)
                shx += a * math.sin(d * 95); shy += a * math.cos(d * 78)
        d = t - T_SLASH
        if 0 <= d < 0.25:
            shx += 14 * (1 - d / 0.25) * math.sin(d * 99); shy += 14 * (1 - d / 0.25) * math.cos(d * 81)
        sk = st.get("shake", 0.0)
        shx += sk * math.sin(t * 97); shy += sk * math.cos(t * 83)
        ctx.save(); ctx.translate(540 + shx, 1100 + shy); ctx.scale(z, z); ctx.translate(-540, -1100)
        ctx.set_source_surface(bgs[st["bg"]], 0, 0); ctx.paint()
        if st["behind"]:
            st["behind"](ctx)
        m2w = st["m2w"]
        au = st.get("aura")
        if au is None:
            au = 0.06 * n
        if au > 0:                                       # his glow builds with every piece of gear
            ax, ay = m2w((0, -330))
            pul = 0.8 + 0.2 * math.sin(t * 9)
            R = (330 + 190 * au) * st["s"]
            rg = cairo.RadialGradient(ax, ay, 40, ax, ay, R)
            if "final" in gear:
                rg.add_color_stop_rgba(0, 1, 0.85, 0.3, 0.60 * au * pul); rg.add_color_stop_rgba(0.5, 1, 0.15, 0.2, 0.38 * au * pul)
            else:
                rg.add_color_stop_rgba(0, 1, 0.25, 0.3, 0.55 * au * pul); rg.add_color_stop_rgba(0.5, 1, 0.1, 0.2, 0.25 * au * pul)
            rg.add_color_stop_rgba(1, 1, 0.1, 0.2, 0)
            ctx.new_path(); ctx.arc(ax, ay, R, 0, 2 * PI); ctx.set_source(rg); ctx.fill()
        sx, sy = st.get("shadow_at", (st["cx"], st["cy"]))
        ctx.save(); ctx.translate(sx, sy + 4); ctx.scale(1, 0.2)
        rg = cairo.RadialGradient(0, 0, 10, 0, 0, 170 * st["s"])
        rg.add_color_stop_rgba(0, 0, 0, 0, 0.55); rg.add_color_stop_rgba(1, 0, 0, 0, 0)
        ctx.new_path(); ctx.arc(0, 0, 170 * st["s"], 0, 2 * PI); ctx.set_source(rg); ctx.fill(); ctx.restore()
        char_stamp(ctx, st["pose"], gear, t, st["cx"], st["cy"], st["s"], st["lean"])
        if st["front"]:
            st["front"](ctx, m2w)
        puffs = []
        for b_ in bursts:
            puffs += smoke(b_[0], t, *b_[1:])
        draw_puffs(ctx, puffs)
        ctx.restore()
        for t0, a0, dur in flashes:
            d = t - t0
            if 0 <= d < dur:
                setc(ctx, hx("FFFFFF", a0 * (1 - d / dur))); ctx.paint()
        # ----- text on top -----
        if kind != "hook":
            draw_meter(ctx, n, t)
        if kind == "hook":
            paint(ctx, text("hk1", [[("10 HABITS", RED), (" THAT", WHITE)], [("TURN YOU INTO", WHITE)],
                                    [("A NINJA", YEL), ("emoji", "1f977")]], 104), 540, 478)
            d = lt - sg["t2"] - 0.06
            if d >= 0:
                k = ease(d / 0.12)
                paint(ctx, pill("hk2", [("COUNT HOW MANY YOU ALREADY DO", BLACK), ("emoji", "2705")], 36, GOLD, txt=BLACK),
                      540, 760, k=0.7 + 0.3 * k, alpha=k)
        elif kind == "habit" or (kind == "xform" and lt < 2 * BEAT):
            i = sg["i"] if kind == "habit" else 10
            hs = segs[i]
            hl = t - hs["start"]
            fade = 1.0 if kind == "habit" else 1 - ease(lt / 0.3)
            k = ease(hl / 0.13)
            paint(ctx, text(("t", i), [[(f"#{i} ", RED), (HABITS[i - 1][2], YEL)]], 124), 540, 455, k=1.45 - 0.45 * k, alpha=k * fade)
            vt = hl
            j = max([w for w, (a, _) in enumerate(hs["spans"]) if a <= vt] or [-1])
            if vt > hs["spans"][-1][1] + 0.12:
                j = len(hs["spans"])
            paint(ctx, kara(i, j), 540, 630, alpha=ease(hl / 0.1) * fade)
        if kind == "xform" and lt >= 2 * BEAT:
            d = lt - 2 * BEAT
            k = ease(d / 0.16)
            paint(ctx, text("nm", [[("NINJA MODE", YEL)], [("UNLOCKED", WHITE), ("emoji", "1f977")]], 128), 540, 530, k=1.5 - 0.5 * k, alpha=k)
        if kind == "end":
            k = ease(lt / 0.14)
            paint(ctx, text("e1", [[("HOW MANY DO ", WHITE), ("YOU", YEL), (" DO?", WHITE)]], 84), 540, 432, k=1.3 - 0.3 * k)
            for ci, (lab, fill, tc, x, y) in enumerate(chips):
                d = lt - 0.25 - ci * 0.14
                if d >= 0:
                    k = ease(d / 0.12)
                    segs_ = [(lab, tc)] + ([("emoji", "1f977")] if ci == 3 else [])
                    paint(ctx, pill(("chip", ci), segs_, 40, fill, txt=tc), x, y, k=0.6 + 0.4 * k, alpha=k)
            d = lt - sg["st"][1] - 0.06
            if d >= 0:
                k = 1 + 0.05 * math.sin(2 * PI * 1.6 * d)
                paint(ctx, pill("e2", [("COMMENT YOUR SCORE", BLACK), ("emoji", "1f4ac")], 50, GOLD, txt=BLACK), 540, 778, k=k * (0.7 + 0.3 * ease(d / 0.12)))
            d = lt - sg["st"][2] - 0.06
            if d >= 0:
                paint(ctx, text("e3", [[("FOLLOW", YEL), (" TO UNLOCK", WHITE)], [("NINJA MODE", WHITE), ("emoji", "1f977")]], 60), 540, 1562,
                      k=0.8 + 0.2 * ease(d / 0.12), alpha=ease(d / 0.1))
        for k_, tu_ in TU.items():                       # "+ HEADBAND" tags
            d = t - tu_
            if k_ < 10 and 0 <= d < 1.15:
                al = ease(d / 0.08) * (1 - ease((d - 0.9) / 0.25))
                tag = pill(("u", k_), [("+ " + HABITS[k_ - 1][4], BLACK)], 50, GOLD, txt=BLACK)
                paint(ctx, tag, max(262, 84 + tag.get_width() / 2), GY - 230 - 34 * ease(d / 0.2),
                      k=0.7 + 0.3 * ease(d / 0.1), alpha=al, rot=-0.10)
        d = t - T_SLASH
        if 0 <= d < 0.45:                                # the cut hangs in the air
            a = 1 - d / 0.45
            ctx.set_line_cap(ROUND)
            for w, c in ((34 * a + 4, hx("FF2A44", 0.6 * a)), (12 * a + 2, hx("FFFFFF", a))):
                ctx.move_to(*CUT_A); ctx.line_to(*CUT_B); setc(ctx, c); ctx.set_line_width(w); ctx.stroke()
        surf.flush()
        arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
        if 0 <= d < 0.2:                                 # ...and the two halves of the screen slip apart
            m = 26 * (1 - d / 0.2)
            ox, oy = int(round(cdir[0] * m)), int(round(cdir[1] * m))
            arr = np.where(upper[..., None], np.roll(arr, (oy, ox), axis=(0, 1)), np.roll(arr, (-oy, -ox), axis=(0, 1)))
        return arr

    os.makedirs(OUT, exist_ok=True)
    print("segments", [(s["kind"][:2], round(s["start"], 2), round(s["dur"], 2)) for s in segs], "total %.1fs" % total_t)
    if preview is not None:
        for g in preview:
            Image.fromarray(frame(min(g, total - 1))[..., [2, 1, 0]]).save(f"{OUT}/n_{g:04d}.png")
        return
    tmp = f"{OUT}/video.tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for g in range(total):
        p.stdin.write(np.ascontiguousarray(frame(g)).tobytes())
    p.stdin.close()
    assert p.wait() == 0
    os.replace(tmp, f"{OUT}/video.mp4")
    build_audio(segs, total / FPS, TU, T_SLASH)
    tmp2 = f"{OUT}/ninja-habits-v2.tmp.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{OUT}/video.mp4", "-i", f"{OUT}/audio.wav",
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-shortest", "-movflags", "+faststart", tmp2], check=True)
    os.replace(tmp2, f"{OUT}/ninja-habits-v2.mp4")
    print("done", f"{OUT}/ninja-habits-v2.mp4", "%.1fs" % (total / FPS))


# ---------- sound: dark cowbell beat, a hit on every unlock, voice on top ----------
def build_audio(segs, total, TU, T_SLASH):
    import make3 as M
    import soundfile as sf
    from scipy.signal import resample_poly
    SR = M.SR
    n = int(total * SR) + SR
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    step = BEAT / 4
    xf = next(s for s in segs if s["kind"] == "xform")
    h1 = segs[1]["start"]
    q0, q1 = xf["start"], xf["start"] + 2 * BEAT        # the beat drops out while he powers up

    def cowbell(freq, dur=0.16):
        tt = np.arange(int(SR * dur)) / SR
        sq = np.sign(np.sin(2 * PI * freq * tt)) + np.sign(np.sin(2 * PI * freq * 1.48 * tt))
        return M.hp(sq * np.exp(-tt / 0.05)) * 0.18

    bell = [0, None, 0, None, 3, None, 0, None, 7, None, 5, 3, None, 0, None, -2]
    bass = [-33, -33, -29, -31]
    k, t0 = 0, 0.0
    while t0 < total - 0.3:
        bar, st = divmod(k, 16)
        if not (q0 - 1e-4 <= t0 < q1 - 1e-4):
            big = t0 >= q1 - 1e-4
            if st in (0, 10) or (big and st == 6):
                M.put(music, M.k808(M.hz(bass[bar % 4]), BEAT * 1.5), t0, 0.9)
            if st in (4, 12) and t0 >= h1 - 1e-4:
                M.put(music, M.snare(), t0, 0.7); M.put(music, M.clap(), t0, 0.6)
            if st % 2 == 0 or (bar % 2 == 1 and st >= 12):
                M.put(music, M.hat(), t0, 0.45)
            if t0 >= h1 - 1e-4 and bell[st] is not None:
                M.put(music, cowbell(M.hz(15 + bell[st] + (3 if bar % 4 == 3 else 0))), t0, 0.8)
                if big and st % 4 == 0:
                    M.put(music, cowbell(M.hz(27 + bell[st])), t0, 0.5)
        t0 += step; k += 1
    gain = np.ones(n)                                    # the beat ducks right down for "stealth" and "calm"
    for i in (3, 6):
        a, b = int(segs[i]["start"] * SR), int((segs[i]["start"] + segs[i]["tu"]) * SR)
        gain[a:b] = 0.32
    r = int(0.08 * SR)
    gain = np.convolve(gain, np.ones(r) / r, mode="same")
    music *= gain
    for s in segs[1:11]:
        M.put(sfx, M.whoosh(0.25), s["start"] - 0.2, 0.6)
        M.put(sfx, M.impact(), s["start"], 0.4)
    for k_ in range(1, 10):
        M.put(sfx, M.impact(), TU[k_], 0.7)
        M.put(sfx, M.ding(M.hz(3 + k_)), TU[k_], 0.7)
        M.put(sfx, M.sparkle(M.hz(3 + k_)), TU[k_] + 0.04, 0.5)
    s5 = segs[5]
    for c in range(3):                                   # the ball slapping into his hand
        M.put(sfx, M.pop(), s5["start"] + (c + 0.5) * s5["tu"] / 3.0, 1.0)
    s7 = segs[7]
    for k_ in range(10):
        M.put(sfx, M.pluck(M.hz(12 + k_), 0.12), s7["start"] + 0.18 + k_ * (s7["tu"] - 0.5) / 9.0, 0.5)
    s8 = segs[8]
    for k_ in range(10):
        M.put(sfx, M.tick(), s8["start"] + k_ * s8["tu"] / 10.0, 0.7)
    M.put(sfx, M.impact(), 0.0, 0.8); M.put(sfx, M.sparkle(M.hz(15)), 0.03, 0.5); M.put(sfx, M.whoosh(0.2), 0.72, 0.6)
    M.put(music, M.riser(2 * BEAT), q0, 1.0)
    M.put(sfx, M.k808(M.hz(-38), 0.9), q0, 0.7)
    M.put(sfx, M.impact(), TU[10], 1.2); M.put(sfx, M.ding(M.hz(15)), TU[10], 0.8); M.put(sfx, M.sparkle(M.hz(15)), TU[10] + 0.05, 0.7)
    M.put(sfx, M.whoosh(0.18), T_SLASH - 0.12, 0.9); M.put(sfx, M.impact(), T_SLASH, 1.0); M.put(sfx, M.ding(M.hz(22)), T_SLASH, 0.6)
    e = segs[-1]
    M.put(sfx, M.impact(), e["start"], 0.6)
    for ci in range(4):
        M.put(sfx, M.pop(), e["start"] + 0.25 + ci * 0.14, 0.5)
    def say(name, at):
        v, vsr = sf.read(f"{OUT}/vo_{name}.wav", dtype="float64")
        if v.ndim > 1:
            v = v.mean(1)
        v = resample_poly(v, SR, vsr)
        M.put(vo, v / (np.max(np.abs(v)) + 1e-9) * 0.9, at, 1.0)

    say("hook", segs[0]["start"] + 0.06)
    say("end", segs[-1]["start"] + 0.06)
    for s in segs[1:11]:
        say(f"{s['i']}n", s["start"] + 0.02)
        say(f"{s['i']}i", s["start"] + s["ti"])
    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.6 * np.clip(env * 3, 0, 1)
    mixd = (music * 0.55 * duck + sfx * 0.5 + vo)[: int(total * SR)]
    fl = int(0.3 * SR)
    mixd[-fl:] *= np.linspace(1, 0, fl)
    mixd = np.tanh(mixd * 1.1)
    mixd /= np.max(np.abs(mixd)) / 0.89
    pcm = (np.stack([mixd, mixd], 1) * 32767).astype(np.int16)
    with wave.open(f"{OUT}/audio.wav", "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "preview":
        build([int(x) for x in sys.argv[2].split(",")])
    else:
        build()
