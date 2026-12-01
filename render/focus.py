"""FOCUS TEST, part 1: count the real push-ups while a gorilla walks past behind him. 1080x1920, 30 fps.
The push-ups get faster and have half reps mixed in, so the viewer is busy counting. The ending asks for the
count (never shown), then asks whether they saw the gorilla.
usage: focus.py vo | stills | render
"""
import json, math, os, sys
import numpy as np
import cairo
from PIL import ImageDraw
import reels2 as R
import make3 as M
import levels as L
import ranks as K
import kit as T

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_focus"
FPS = R.FPS
PI = math.pi
BEAT = 60 / 140
SERIES = "FOCUS TEST: PART 1"
NEXT = "FOLLOW FOR PART 2"
APE, EYES, DOWN, SKULL, DEVIL = "\U0001F98D", "\U0001F440", "\U0001F447", "\U0001F480", "\U0001F608"
FLOOR, SC, XOFF = 1250, 1.5, -40
ANKLE, HAND = (-190, -34), (101, -16)
H_TOP, H_LOW, H_FLAT = 190, 84, 42          # neck height: arms locked out, chest down, flat on the floor
INTRO, DROP, FALL = 24, 5, 12               # frames: before the first rep, his landing at the start, his collapse
LINES = ["Count the real push-ups. You will fail.", "Faster.", "Turbo!", "How many were real?",
         "And did you see the gorilla?"]
# One move = (kind, frames). F = full rep. H = half rep from the top. T = a twitch.
# D = down, half-way up, down again, all the way up: one real rep, because he only locks out once.
PHASES = [
    dict(tag="SLOW", go="GO!", col=K.GOLD, eff=0.22, moves=[("F", 17), ("F", 17), ("H", 11), ("F", 17)]),
    dict(tag="FASTER", go="FASTER!", col=(255, 150, 40), eff=0.5,
         moves=[("F", 14), ("H", 9), ("F", 14), ("T", 6), ("F", 14), ("D", 20)]),
    dict(tag="TURBO", go="TURBO!", col=R.ACC, eff=0.85,
         moves=[("F", 11), ("F", 11), ("H", 8), ("F", 11), ("H", 8), ("F", 11)]),
]
REAL = dict(F=1, D=1, H=0, T=0)
ANSWER = sum(REAL[k] for ph in PHASES for k, _ in ph["moves"])


# ---------- the plan: what he is doing on every frame ----------
def build():
    plan, starts, f = [], [], INTRO
    for i, ph in enumerate(PHASES):
        starts.append(f)
        for kind, n in ph["moves"]:
            plan += [(i, kind, (g + 1) / n) for g in range(n)]      # the last frame of a move is back at the top
            f += n
    return plan, starts, f


PLAN, STARTS, STAGE_END = build()
WALK = (STARTS[2] - 28, STARTS[2] + 30)     # the gorilla crosses behind him just as TURBO! grabs the eye


def glide(a, b, k):
    return a + (b - a) * (1 - math.cos(PI * k)) / 2


def depth(kind, p):
    """How low he is, p = 0..1 of the way through a move. 0 = arms locked out, 1 = chest on the floor."""
    if kind == "D":
        keys = [(0.0, 0.0), (0.3, 1.0), (0.5, 0.5), (0.7, 1.0), (1.0, 0.0)]
        for (p0, d0), (p1, d1) in zip(keys, keys[1:]):
            if p <= p1:
                return glide(d0, d1, (p - p0) / (p1 - p0))
    return dict(F=1.0, H=0.46, T=0.2)[kind] * (1 - math.cos(2 * PI * p)) / 2


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    lens = T.make_vo(OUT, LINES, speeds=[1.3, 1.25, 1.25, 1.25, 1.35])
    ask = (STAGE_END + FALL) / FPS + 0.1
    twist = ask + lens[3] + 0.12
    at = [(0, 0.05), (1, max(STARTS[1] / FPS + 0.02, 0.05 + lens[0] + 0.04)), (2, STARTS[2] / FPS + 0.02),
          (3, ask), (4, twist + 0.03)]
    total = math.ceil((twist + 0.03 + lens[4] + 0.25) / BEAT - 1e-6) * BEAT     # whole beats, so the loop lands on one
    json.dump(dict(vo=lens, at=at, twist=twist, total=total), open(f"{OUT}/timeline.json", "w"))
    print("total %.2fs" % total, [round(x, 2) for x in lens], "answer", ANSWER, "starts", STARTS, STAGE_END,
          "walk", WALK)


# ---------- drawing ----------
def pose(d):
    return L.mk(ANKLE, L.from_height(ANKLE, R.lerp(H_TOP, H_LOW, d)), HAND, props=())


def pose_fall(k):
    """From arms locked out (k = 0) to face down with his arms out in front (k = 1)."""
    hand = (R.lerp(HAND[0], 262, k), R.lerp(HAND[1], -12, k))
    return L.mk(ANKLE, L.from_height(ANKLE, R.lerp(H_TOP, H_FLAT, k)), hand, tilt=R.lerp(-0.08, 0.32, k),
                look=(1, 0.9), props=())


def draw_guy(ctx, pz, eff, t, dx=0.0, dy=0.0):
    ctx.save()
    ctx.translate(540 + XOFF * SC + dx, FLOOR + dy)
    ctx.scale(SC, SC)
    L.draw_char(ctx, pz, eff, t)
    ctx.restore()


def floor(ctx, d, dx=0.0):
    R.ellipse(ctx, 560 + dx, FLOOR + 24, 300 + 60 * d, 14)          # a soft patch under him, wider as he gets low
    R.rgb(ctx, R.TRACK)
    ctx.fill()
    R.rgb(ctx, R.DIM)
    ctx.set_line_width(6)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(90, FLOOR + 24)
    ctx.line_to(990, FLOOR + 24)
    ctx.stroke()


def dust(ctx, k, dx):
    """Little lines kicked up where his hands and feet land. k = 0..1."""
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(7)
    R.rgb(ctx, R.WHITE, 0.8 * (1 - k))
    for cx in (200 + dx, 640 + dx):
        for a in (-2.7, -2.25, -0.9, -0.45):
            r0, r1 = 50 + 70 * k, 80 + 110 * k
            ctx.move_to(cx + r0 * math.cos(a), FLOOR + 14 + r0 * math.sin(a) * 0.6)
            ctx.line_to(cx + r1 * math.cos(a), FLOOR + 14 + r1 * math.sin(a) * 0.6)
            ctx.stroke()


def streaks(ctx, t, n, a):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(7)
    R.rgb(ctx, (255, 255, 255), a)
    for k in range(n):
        h1 = (math.sin(k * 12.9898) * 43758.5453) % 1
        h2 = (math.sin(k * 78.233) * 12543.137) % 1
        y = 690 + h1 * 520
        x = (h2 * 1500 - t * (1500 + 500 * h1)) % 1500 - 200
        ctx.move_to(x, y)
        ctx.line_to(x + 140 + h2 * 220, y)
        ctx.stroke()


_ES = {}


def emoji_surface(ch, size):
    """A colour emoji as a cairo picture, so it can be drawn behind him."""
    key = (ch, int(size))
    if key not in _ES:
        a = np.asarray(T.emoji(ch, size).convert("RGBA"), dtype=np.float64)
        al = a[..., 3:4] / 255
        px = np.dstack([a[..., 2:3] * al, a[..., 1:2] * al, a[..., 0:1] * al, a[..., 3:4]]).astype(np.uint8)
        buf = bytearray(px.tobytes())
        h, w = px.shape[:2]
        _ES[key] = (cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, w, h, w * 4), buf)
    return _ES[key][0]


def ape(ctx, x, t, size, base=FLOOR + 22, hop=16):
    """The gorilla, feet at (x, base), bouncing along and facing right."""
    s = emoji_surface(APE, size)
    w, h = s.get_width(), s.get_height()
    ctx.save()
    ctx.translate(x, base - h / 2 - abs(math.sin(t * 13)) * hop)
    ctx.rotate(0.06 * math.sin(t * 13))
    ctx.scale(-1, 1)
    ctx.set_source_surface(s, -w / 2, -h / 2)
    ctx.paint()
    ctx.restore()


def header(d, a, b, box, ink=R.BG):
    K.pill(d, 100, SERIES)
    R.ctext(d, 186, a, R.ANTON, 120, R.WHITE)
    d.rectangle([110, 330, 970, 474], fill=box)
    R.box_text(d, 330, 144, b, R.ANTON, 125, ink, 820)


def task(im, d, cur):
    """Everything on screen while he is doing push-ups."""
    header(d, "YOU WILL FAIL", "THIS TEST", R.ACC)
    R.box_text(d, 484, 72, "COUNT THE REAL PUSH-UPS", R.ANTON, 68, K.GOLD, 900)
    chips(d, cur)
    R.ctext(d, 1452, "HALF REPS DON'T COUNT", R.ANTON, 64, R.WHITE)
    T.ctext_e(im, d, 1556, "Don't lose count", R.POP, 40, K.GOLD, emo=EYES)


def chips(d, cur):
    w, h, gap, y = 250, 70, 20, 1316
    x0 = (R.W - (3 * w + 2 * gap)) / 2
    f = R.F(R.ANTON, 44)
    for j, ph in enumerate(PHASES):
        x = x0 + j * (w + gap)
        on = j == cur
        d.rounded_rectangle([x, y, x + w, y + h], 18, fill=ph["col"] if on else R.TRACK)
        bb = d.textbbox((0, 0), ph["tag"], font=f)
        d.text((x + w / 2 - (bb[2] - bb[0]) / 2 - bb[0], y + h / 2 - (bb[1] + bb[3]) / 2), ph["tag"], font=f,
               fill=R.BG if on else (R.WHITE if j < cur else R.DIM))


def flash(d, txt, col, g):
    """The word that slams in when the speed changes. g = frames since the change."""
    if g >= 16:
        return
    f = R.F(R.ANTON, int(170 - 60 * R.ease(g / 5)))
    bb = d.textbbox((0, 0), txt, font=f)
    d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0], 640 - (bb[1] + bb[3]) / 2), txt, font=f, fill=col,
           stroke_width=10, stroke_fill=R.BG)


def intro(f, t):
    """He drops in and lands in the push-up position."""
    hit = f - DROP
    dy = -100 * (1 - (f / DROP) ** 2) if hit < 0 else 0.0
    dp = 0.3 * math.sin(PI * hit / 6) if 0 <= hit < 6 else 0.0     # his elbows take the landing
    dx = R.shake(t, 10 * (1 - hit / 6)) if 0 <= hit < 6 else 0.0
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1000, 640, K.GOLD, 0.07)
    if 0 <= hit < 3:
        R.rgb(ctx, R.WHITE, 0.12 * (1 - hit / 3))
        ctx.paint()
    floor(ctx, dp, dx)
    if 0 <= hit < 7:
        dust(ctx, hit / 7, dx)
    draw_guy(ctx, pose(dp), 0.22, t, dx=dx, dy=dy)
    im = R.to_pil(surf)
    task(im, ImageDraw.Draw(im), -1)
    return im


def stage(f, t):
    i, kind, p = PLAN[f - INTRO]
    ph = PHASES[i]
    dp = depth(kind, p)
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1000, 640, ph["col"], 0.07 + 0.04 * i)
    if i > 0:
        streaks(ctx, t, 4 + 5 * i, 0.07 + 0.05 * i)
    dx = R.shake(t, 2.5 * i)                                       # the camera rattles more as he speeds up
    floor(ctx, dp, dx)
    if WALK[0] <= f < WALK[1]:
        ape(ctx, R.lerp(-130, 1210, (f - WALK[0]) / (WALK[1] - WALK[0])), t, 200)
    draw_guy(ctx, pose(dp), ph["eff"], t, dx=dx)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    task(im, d, i)
    flash(d, ph["go"], ph["col"], f - STARTS[i])
    return im


def end_scene(tl, f, t):
    g = f - STAGE_END
    k = min(1.0, g / FALL) ** 2                                    # his arms give out: slow, then all at once
    hit = g - FALL                                                 # frames since he hit the floor
    tw = f - round(tl["twist"] * FPS)                              # frames since the gorilla question
    sat = tw - 4                                                   # frames since the gorilla landed on his back
    dy = -12 * math.sin(PI * hit / 6) if 0 <= hit < 6 else (14 * math.exp(-sat / 4) if sat >= 0 else 0.0)
    dx = R.shake(t, 12 * (1 - hit / 8)) if 0 <= hit < 8 else (R.shake(t, 14 * (1 - sat / 7)) if 0 <= sat < 7 else 0.0)
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1000, 640, R.ACC, 0.11)
    for since, col in ((hit, R.WHITE), (sat, K.GOLD)):
        if 0 <= since < 4:
            R.rgb(ctx, col, 0.16 * (1 - since / 4))
            ctx.paint()
    floor(ctx, 1.0, dx)
    if tw >= 0:
        K.glow(ctx, 470, FLOOR - 330, 470, K.GOLD, 0.3)
    draw_guy(ctx, pose_fall(k), 1.0, t, dx=dx, dy=dy)
    if tw >= 0:                                                    # there he is: he drops out of the sky onto his back
        off = -560 * (1 - (tw / 4) ** 2) if sat < 0 else 0.0
        ape(ctx, 470 + dx, t, 350, base=FLOOR - 112 + dy + off, hop=0 if sat < 0 else 20)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    if hit < 0:
        task(im, d, len(PHASES) - 1)
        return im
    if tw < 0:
        header(d, "HOW MANY", "WERE REAL?", R.WHITE)
        T.ctext_e(im, d, 492, "YOUR NUMBER?", R.ANTON, 68, K.GOLD, emo=DOWN)
        pop = R.ease(hit / 5)
        T.put_emoji(im, SKULL, 800, 905 - 14 * math.sin(t * 5) - 40 * (1 - pop), 60 + 70 * pop)
        return im
    header(d, "DID YOU SEE", "THE GORILLA?", K.GOLD)
    T.ctext_e(im, d, 492, "BE HONEST", R.ANTON, 68, R.WHITE, emo=EYES)
    if tw >= 4:
        T.ctext_e(im, d, 1368, "Send it to a mate. Bet they miss it", R.POP, 46, R.WHITE, emo=DEVIL)
    if tw >= 2:
        d.rounded_rectangle([130, 1470, 950, 1554], 20, fill=R.ACC)
        R.box_text(d, 1470, 84, NEXT, R.ANTON, 60, R.BG, 760)
        R.ctext(d, 1572, "Something is hidden in every part", R.POP, 40, K.GOLD)
    return im


def draw(tl, f):
    t = f / FPS
    if f < INTRO:
        return intro(f, t)
    if f < STAGE_END:
        return stage(f, t)
    return end_scene(tl, f, t)


def nframes(tl):
    return round(tl["total"] * FPS)


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * M.SR) + 1
    music, sfx, voice = np.zeros(n), np.zeros(n), np.zeros(n)
    Te = STAGE_END / FPS
    turbo = STARTS[2] / FPS
    T.groove(music, 0.0, Te, BEAT, hot=lambda at: at >= turbo, gain=0.85)
    M.put(music, M.riser(Te - turbo), turbo, 0.8)
    M.put(sfx, M.whoosh(DROP / FPS), 0.0, 0.7)
    M.put(sfx, M.impact(), DROP / FPS, 0.9)                        # he lands
    f = INTRO
    for i, ph in enumerate(PHASES):
        M.put(sfx, M.impact(), STARTS[i] / FPS, 0.5 if i == 0 else 0.8)
        M.put(sfx, M.ding(M.hz(15 + 2 * i)), STARTS[i] / FPS, 0.6)
        for kind, nfr in ph["moves"]:                              # the same sounds for every move, real or not
            at, dur = f / FPS, nfr / FPS
            M.put(sfx, M.whoosh(min(0.3, dur)), at, 0.5)
            for low in ((0.3, 0.7) if kind == "D" else (0.5,)):
                M.put(sfx, M.tick() * 2.0, at + low * dur, 0.8)
            f += nfr
    land = Te + FALL / FPS
    M.put(sfx, M.whoosh(FALL / FPS), Te, 0.7)
    M.put(sfx, M.impact(), land, 1.0)
    M.put(sfx, T.buzzer(0.3), land, 0.5)
    M.put(sfx, M.pop(), land + 0.12, 0.8)
    T.groove(music, math.ceil(land / BEAT) * BEAT, total - 0.01, BEAT, gain=0.8)      # the beat picks up again, on the grid
    tw = tl["twist"]
    M.put(sfx, M.impact(), tw, 1.0)                                # the gorilla question lands
    M.put(sfx, T.stab([M.hz(-9), M.hz(-5), M.hz(-2)]), tw, 0.9)
    M.put(sfx, M.sparkle(M.hz(15)), tw + 0.05, 0.6)
    for i, at in tl["at"]:
        M.put(voice, T.vo(OUT, i), at, 1.0)
    return T.mix_write(music, sfx, voice, f"{OUT}/focus.wav")


def render():
    tl = timeline()
    nf = nframes(tl)
    T.encode(lambda f: draw(tl, f), nf, f"{OUT}/silent.mp4")
    wav = build_audio(tl, tl["total"])
    T.mux(f"{OUT}/silent.mp4", wav, f"{OUT}/focus-test-1.mp4")
    print("done %.2fs" % (nf / FPS), "answer", ANSWER)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        s1, s2, s3 = STARTS
        tw = round(tl["twist"] * FPS)
        fr = [0, 3, DROP + 1, 16, s1 + 2, s1 + 8, s1 + 39, s2 + 2, s2 + 67, WALK[0] + 8, WALK[0] + 22, WALK[0] + 33,
              WALK[0] + 44, WALK[0] + 58, STAGE_END + 6, STAGE_END + FALL + 8, tw + 1, tw + 6, tw + 20, nframes(tl) - 1]
        T.sheet([draw(tl, x) for x in fr], f"{OUT}/sheet.png", cols=7)
        for x in (0, DROP + 1, WALK[0] + 22, WALK[0] + 44, tw + 20):
            draw(tl, x).save(f"{OUT}/f{x}.png")
        print("frames", fr, "answer", ANSWER, "stage ends", STAGE_END, "total", nframes(tl))
    elif mode == "render":
        render()
