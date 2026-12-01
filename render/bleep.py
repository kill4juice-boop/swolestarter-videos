"""THE BLEEP TEST: the whole class runs, every beep is faster, and they drop out one by one with the level they
reached. 1080x1920, 30 fps. Made for Facebook: nostalgia, and a number everyone remembers.
usage: bleep.py vo | stills | render
"""
import json, math, os, sys
import numpy as np
import cairo
from PIL import Image, ImageDraw
import reels2 as R
import make3 as M
import levels as L
import ranks as K
import skit as S
import kit as T

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_bleep"
FPS = R.FPS
PI = math.pi
BEAT = 60 / 140
SERIES = "SCHOOL PE: THE BLEEP TEST"
CROWN_E, LIAR = "\U0001F451", "\U0001F925"
# the level he drops out on, the caption, what the voice says, the colour of his vest
CLASS = [
    (2, "\"I'VE GOT A STITCH, SIR\"", "Level two.", (150, 152, 165)),
    (5, "MOST OF THE CLASS", "Level five.", (214, 134, 62)),
    (8, "THE FOOTBALL LADS", "Level eight.", (205, 212, 224)),
    (11, "THE CROSS-COUNTRY KID", "Level eleven.", K.GOLD),
    (13, "PLAYS EVERY SPORT GOING", None, (96, 180, 255)),
    (15, "LYING.", "Level fifteen? Liar.", (255, 64, 40)),
]
NC = len(CLASS)
LAST = NC - 1
SECS = [1.0, 0.9, 0.85, 0.8, 0.75, 0.7, 0.65, 0.6, 0.56, 0.52, 0.48, 0.45, 0.42, 0.4, 0.4]  # one run per level
GO = 0.2  # the first beep
BEEPS = [round((GO + sum(SECS[:k])) * FPS) for k in range(len(SECS) + 1)]  # frame of each beep; the last ends it
STOP = BEEPS[-1]
HOLD = 36  # frames on the last one, flat out, before the question
X0, X1, FLOOR, SC = 190, 890, 1390, 0.56  # the two lines they run between, the front lane, how big they are
LANE = 30  # each one runs in his own lane, this far behind the next
BENCH_Y, BENCH_SC = 990, 0.34  # where the ones who are out stand
BENCH_X = [150, 345, 540, 735, 930]
SWITCH = 48  # the frame the heading changes from the question to the level
HOOK_VO = "Remember the bleep test? Be honest."
END_VO = "What level did you get?"
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def level_at(f):
    """(level index 0..14, how far through its run 0..1). Before the first beep: (0, 0)."""
    for k in range(len(SECS)):
        if f < BEEPS[k + 1]:
            return k, max(0.0, (f - BEEPS[k]) / (BEEPS[k + 1] - BEEPS[k]))
    return len(SECS) - 1, 1.0


def out_frame(i):
    return BEEPS[CLASS[i][0]]  # he stops on the beep that ends his last level


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    lines = [HOOK_VO] + [c[2] for c in CLASS if c[2]] + [END_VO]
    lens = T.make_vo(OUT, lines, speeds=[1.2] + [1.25] * (len(lines) - 2) + [1.15])
    ask = (STOP + HOLD) / FPS
    total = math.ceil((ask + 0.15 + lens[-1] + 1.0) / BEAT - 1e-6) * BEAT
    json.dump(dict(vo=lens, ask=ask, total=total), open(f"{OUT}/timeline.json", "w"))
    print("total %.2fs" % total, [round(x, 2) for x in lens], "beeps", BEEPS, "ask %.2f" % ask)


# ---------- poses ----------
def run_pose(ph, lean=0.2):
    """Side view, running to the right. ph is where he is in his stride."""
    bounce = 9 * abs(math.sin(ph))
    p = (0.0, -212 - bounce)
    n = (p[0] + 150 * math.sin(lean), p[1] - 150 * math.cos(lean))
    legs, shoes = [], []
    for psi in (ph, ph + PI):
        a = 0.8 * math.sin(psi)  # thigh: forwards and back
        b = a - (0.25 + 1.25 * max(0.0, math.cos(psi)))  # shin: tucked up while the leg comes through
        k = (p[0] + 92 * math.sin(a), p[1] + 92 * math.cos(a))
        an = (k[0] + 88 * math.sin(b), min(-26.0, k[1] + 88 * math.cos(b)))
        pitch = 0.5 * b
        legs.append([p, k, an])
        shoes.append([(an[0] - 12, an[1] + 6), (an[0] + 40 * math.cos(pitch), an[1] + 8 - 40 * math.sin(pitch))])
    arms = []
    for psi in (ph + PI, ph):  # each arm swings against the leg in front of it
        al = 0.95 * math.sin(psi)
        sh = (n[0], n[1] + 14)
        el = (sh[0] + 80 * math.sin(al), sh[1] + 80 * math.cos(al))
        arms.append([sh, el, (el[0] + 76 * math.sin(al + 1.45), el[1] + 76 * math.cos(al + 1.45))])
    return dict(view="side", head=((n[0] + 34, n[1] - 82), 0.08), N=n, P=p, armF=arms[0], armB=arms[1],
                legF=legs[0], legB=legs[1], shoeF=shoes[0], shoeB=shoes[1], look=(1, 0.1), props=())


def out_pose(t, i):
    """Front view, done in: arms hanging, head down, heaving."""
    b = 6 + 5 * math.sin(t * 9 + i)
    pz = S.stand([(-92, -262), (-74, -182)], [(92, -262), (74, -182)], bob=b, look=(0, 0.6))
    pz["props"] = ()
    return pz


def flat_pose(k):
    """Side view: from upright (k = 0) to face down on the floor (k = 1)."""
    a = (-190, -34)
    hand = (R.lerp(101, 262, k), R.lerp(-16, -12, k))
    return L.mk(a, L.from_height(a, R.lerp(300, 42, k)), hand, tilt=R.lerp(-0.08, 0.32, k), look=(1, 0.9), props=())


def draw_guy(ctx, x, y, sc, pz, eff, t, col, flip=False, crown=False):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(-sc if flip else sc, sc)
    white, R.TANK = R.TANK, col
    try:
        L.draw_char(ctx, pz, eff, t)
    finally:
        R.TANK = white
    if crown:
        K.crown_on_head(ctx, pz)
    ctx.restore()


# ---------- the scene ----------
def hall(ctx):
    R.rgb(ctx, R.DIM)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(6)
    ctx.move_to(40, FLOOR + 12)
    ctx.line_to(1040, FLOOR + 12)
    ctx.stroke()
    for x in (X0 - 90, X1 + 90):  # the two lines, and a cone on each
        R.rgb(ctx, R.WHITE, 0.5)
        ctx.set_line_width(8)
        ctx.move_to(x, FLOOR + 12)
        ctx.line_to(x - 26, FLOOR + 62)
        ctx.stroke()
        R.rgb(ctx, R.ACC)
        ctx.move_to(x - 22, FLOOR + 10)
        ctx.line_to(x, FLOOR - 44)
        ctx.line_to(x + 22, FLOOR + 10)
        ctx.close_path()
        ctx.fill()
    R.rgb(ctx, (70, 52, 40))  # the bench at the back
    ctx.set_line_width(16)
    ctx.move_to(60, BENCH_Y + 14)
    ctx.line_to(1020, BENCH_Y + 14)
    ctx.stroke()


def streaks(ctx, t, k, going_right):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(6)
    R.rgb(ctx, R.WHITE, 0.07 + 0.1 * k)
    for j in range(int(4 + 8 * k)):
        h1 = (math.sin(j * 12.9898) * 43758.5453) % 1
        h2 = (math.sin(j * 78.233) * 12543.137) % 1
        y = 1080 + h1 * 280
        x = (h2 * 1400 + (-1 if going_right else 1) * t * 1700) % 1400 - 160
        ctx.move_to(x, y)
        ctx.line_to(x + 120 + 160 * h2, y)
        ctx.stroke()


def label(im, d, f):
    """Two lines about whoever dropped out last. The final one stays up."""
    gone = [i for i in range(NC) if f >= out_frame(i)]
    if not gone:
        return
    i = gone[-1]
    g = f - out_frame(i)
    if g >= 40 and i != LAST:
        return
    lv, cap, _, col = CLASS[i]
    up = 18 * (1 - R.ease(g / 4))
    R.ctext(d, 584 + up, "OUT AT LEVEL %d" % lv, R.ANTON, 84, col)
    T.ctext_e(im, d, 690 + up, cap, R.ANTON, 58, R.WHITE, emo=LIAR if i == LAST else None)


def bench(ctx, d, f, t, draw_people):
    for i in range(LAST):
        g = f - out_frame(i)
        if g < 0:
            continue
        x = BENCH_X[i]
        if draw_people:
            draw_guy(ctx, x, BENCH_Y - 40 * (1 - R.ease(g / 5)), BENCH_SC, out_pose(t, i), 0.75, t, CLASS[i][3])
        else:
            txt = "L%d" % CLASS[i][0]
            fnt = R.F(R.ANTON, 38)
            bb = d.textbbox((0, 0), txt, font=fnt)
            d.rounded_rectangle([x - 44, 756, x + 44, 802], 14, fill=CLASS[i][3])
            d.text((x - (bb[2] - bb[0]) / 2 - bb[0], 779 - (bb[1] + bb[3]) / 2), txt, font=fnt, fill=R.BG)


def header(d, a, b, sub, box=R.ACC):
    K.pill(d, 100, SERIES)
    R.ctext(d, 186, a, R.ANTON, 120, R.WHITE)
    d.rectangle([110, 330, 970, 474], fill=box)
    R.box_text(d, 330, 144, b, R.ANTON, 125, R.BG, 820)
    R.box_text(d, 484, 72, sub, R.ANTON, 64, K.GOLD, 900)


def travelled(f):
    """How many runs the leader has done, as a number: 2.5 is half-way through the third."""
    k, p = level_at(f)
    return (k + (1 - math.cos(PI * p)) / 2) if f >= BEEPS[0] else 0.0  # they slow into each turn


def scene(f, t):
    k, _ = level_at(f)
    heat = k / (len(SECS) - 1)  # 0 at level 1, 1 at level 15
    s_lead = travelled(f)
    ended = f >= STOP
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1180, 620, R.ACC, 0.06 + 0.12 * heat)
    hall(ctx)
    if f >= BEEPS[0] and not ended and heat > 0.2:
        streaks(ctx, t, heat, k % 2 == 0)
    bench(ctx, None, f, t, True)
    if any(0 <= f - b < 3 for b in BEEPS):  # the hall flickers on every beep
        R.rgb(ctx, R.WHITE, 0.07)
        ctx.paint()
    if not ended:
        for i in range(NC):  # the back lane first
            g = f - out_frame(i)
            if 0 <= g < 7 and i != LAST:  # a puff of dust where he gave up
                s_o = max(0.0, travelled(out_frame(i)) - 0.075 * (LAST - i))
                fo = s_o - int(s_o)
                xo = X0 + (X1 - X0) * (fo if int(s_o) % 2 == 0 else 1 - fo)
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.set_line_width(7)
                R.rgb(ctx, R.WHITE, 0.8 * (1 - g / 7))
                for a in range(8):
                    r0, r1 = 40 + 90 * g / 7, 70 + 130 * g / 7
                    ctx.move_to(xo + r0 * math.cos(a * PI / 4), FLOOR - LANE * (LAST - i) - 150 + r0 * math.sin(a * PI / 4))
                    ctx.line_to(xo + r1 * math.cos(a * PI / 4), FLOOR - LANE * (LAST - i) - 150 + r1 * math.sin(a * PI / 4))
                    ctx.stroke()
            if f >= out_frame(i):
                continue
            s_i = max(0.0, s_lead - 0.075 * (LAST - i) * min(1.0, s_lead))  # the weaker he is, the further behind
            ki = int(s_i)
            fr = s_i - ki
            right = ki % 2 == 0
            x = X0 + (X1 - X0) * (fr if right else 1 - fr)
            y = FLOOR - LANE * (LAST - i)
            if f < BEEPS[0]:  # on the line, about to go
                pz, eff = run_pose(0.55 + 0.1 * math.sin(t * 20 + i), lean=0.34), 0.3
                x += 40 - 22 * (LAST - i)
            else:
                near = max(0.0, 1 - (CLASS[i][0] - (k + 1)) / 3)  # how close he is to dropping out
                pz = run_pose(t * (9 + 9 * heat) + 1.3 * i, lean=0.2 + 0.12 * heat)
                eff = min(1.0, 0.2 + 0.5 * heat + 0.5 * near)
            draw_guy(ctx, x, y, SC, pz, eff, t, CLASS[i][3], flip=not right)
    else:  # the last one hits the floor
        g = f - STOP
        kf = min(1.0, g / 9) ** 2
        dx = R.shake(t, 12 * (1 - (g - 9) / 8)) if 9 <= g < 17 else 0.0
        draw_guy(ctx, X1 - 150 + dx, FLOOR, SC, flat_pose(kf), 1.0, t, CLASS[LAST][3])
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    if f < SWITCH:
        header(d, "REMEMBER THE", "BLEEP TEST?", "WHAT LEVEL DID YOU GET?")
    else:
        header(d, "THE BLEEP TEST", "LEVEL %d" % (k + 1), "WHAT LEVEL DID YOU GET?")
    label(im, d, f)
    bench(None, d, f, t, False)
    R.ctext(d, 1466, "EVERY BEEP IS FASTER", R.ANTON, 64, R.WHITE)
    R.ctext(d, 1556, "In the US it was the PACER test", R.POP, 40, K.GOLD)
    return im


def end_scene(tl, f, t):
    te = (f - STOP - HOLD) / FPS
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1180, 620, R.ACC, 0.14)
    hall(ctx)
    bench(ctx, None, f, t, True)
    draw_guy(ctx, X1 - 150, FLOOR, SC, flat_pose(1.0), 1.0, t, CLASS[LAST][3])
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    header(d, "WHAT LEVEL", "DID YOU GET?", "BE HONEST", box=R.WHITE)
    R.ctext(d, 584, "OUT AT LEVEL 15", R.ANTON, 84, CLASS[LAST][3])
    T.ctext_e(im, d, 690, CLASS[LAST][1], R.ANTON, 58, R.WHITE, emo=LIAR)
    bench(None, d, f, t, False)
    if te > 0.25:
        R.ctext(d, 1466, "I STILL HEAR THAT BEEP", R.ANTON, 64, R.WHITE)
        R.ctext(d, 1556, "Follow for more school PE", R.POP, 40, K.GOLD)
    return im


def draw(tl, f):
    t = f / FPS
    return scene(f, t) if f < STOP + HOLD else end_scene(tl, f, t)


def nframes(tl):
    return round(tl["total"] * FPS)


# ---------- audio ----------
def beep(freq=1000.0, dur=0.16):
    t = M.tv(dur)
    env = np.minimum(1, t * 400) * np.minimum(1, (dur - t) * 400)
    return np.sin(2 * np.pi * freq * t) * env * 0.5


def build_audio(tl, total):
    n = int(total * M.SR) + 1
    music, sfx, voice = np.zeros(n), np.zeros(n), np.zeros(n)
    for j in range(3):  # three beeps: get ready
        M.put(sfx, beep(1000, 0.05), j * 0.065, 0.8)
    for k, fb in enumerate(BEEPS):
        at = fb / FPS
        M.put(sfx, beep(1000 if k < len(BEEPS) - 1 else 700, 0.16 if k < len(BEEPS) - 1 else 0.45), at, 1.0)
        if k < len(SECS):
            M.put(music, M.k808(M.hz(-33), 0.3), at, 0.5 + 0.03 * k)
            M.put(music, M.k808(M.hz(-33), 0.2), at + SECS[k] / 2, 0.3 + 0.03 * k)  # a heartbeat between beeps
            M.put(music, M.pluck(M.hz(3 + [12, 15, 19, 15][k % 4])), at + SECS[k] / 2, 0.3)
            for j in range(1, max(2, int(round(SECS[k] / 0.22)))):  # feet
                M.put(music, M.hat(), at + j * SECS[k] / max(2, int(round(SECS[k] / 0.22))), 0.35 + 0.02 * k)
    M.put(music, M.riser(STOP / FPS - 3.0), 3.0, 0.8)
    vi = 1
    for i, (lv, cap, say, col) in enumerate(CLASS):
        at = out_frame(i) / FPS
        M.put(sfx, M.pop(), at + 0.02, 0.7)
        M.put(sfx, K.chirp(M.hz(12), M.hz(0), 0.25) * 1.4, at, 0.7)
        if say:
            M.put(voice, T.vo(OUT, vi), at + (0.2 if i == LAST else 0.04), 1.0)
            vi += 1
    M.put(sfx, M.impact(), (STOP + 9) / FPS, 1.0)  # the last one hits the floor
    M.put(sfx, T.buzzer(0.3), (STOP + 9) / FPS, 0.4)
    T.groove(music, math.ceil(tl["ask"] / BEAT) * BEAT, total - 0.01, BEAT, gain=0.8)
    M.put(sfx, M.impact(), tl["ask"], 0.7)
    M.put(voice, T.vo(OUT, 0), 0.02, 1.0)
    M.put(voice, T.vo(OUT, vi), tl["ask"] + 0.15, 1.0)
    return T.mix_write(music, sfx, voice, f"{OUT}/bleep.wav")


def render():
    tl = timeline()
    nf = nframes(tl)
    T.encode(lambda f: draw(tl, f), nf, f"{OUT}/silent.mp4")
    wav = build_audio(tl, tl["total"])
    T.mux(f"{OUT}/silent.mp4", wav, f"{OUT}/bleep-test.mp4")
    print("done %.2fs" % (nf / FPS))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        fr = [0, 4, 14, 22, 30, BEEPS[2] + 3, BEEPS[2] + 14, BEEPS[5] + 4, BEEPS[8] + 4, BEEPS[11] + 3, BEEPS[13] + 3,
              STOP - 4, STOP + 4, STOP + 20, STOP + HOLD + 20, nframes(tl) - 1]
        T.sheet([draw(tl, x) for x in fr], f"{OUT}/sheet.png", cols=8)
        for x in (0, 14, BEEPS[5] + 4, STOP + HOLD + 20):
            draw(tl, x).save(f"{OUT}/f{x}.png")
        print("frames", fr, "total", nframes(tl))
    elif mode == "render":
        render()
