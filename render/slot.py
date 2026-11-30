"""PUNISHMENT SLOT: 'Pause it. That's your punishment.' 1080x1920, 30 fps.
A reel of workouts ticks past 6 times a second; REST DAY shows on 2 frames only; it lands on 100 push-ups.
usage: slot.py vo | stills | render
"""
import json, math, os, sys
import numpy as np
import cairo
from PIL import ImageDraw
import reels2 as R
import make3 as M
import levels as L
import ranks as K
import skit as S
import kit as T

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_slot"
FPS = R.FPS
BEAT = 60 / 140
OPTS = [  # text, emoji, kind
    ("10 PUSH-UPS", "\U0001F605", "easy"),
    ("50 SQUATS", "\U0001F9B5", "mid"),
    ("1 MIN PLANK", "\U0001F975", "mid"),
    ("100 PUSH-UPS", "\U0001F480", "hard"),
    ("20 BURPEES", "\U0001F62D", "hard"),
    ("YOUR MATE DOES 50", "\U0001F608", "mate"),
    ("2 MIN WALL SIT", "\U0001F525", "hard"),
    ("30 SIT-UPS", "\U0001F605", "easy"),
    ("REST DAY", "\U0001F451", "rest"),
]
REST, LAND = 8, 3
KCOL = dict(easy=T.GREEN, mid=(255, 190, 60), hard=T.RED, mate=(190, 112, 255), rest=T.GOLD)
FAST_END = 195                                   # frames of full-speed spinning
SLOW = [6, 7, 8, 10, 12, 15, 19]                 # then it slows down
REST_AT = 147                                    # REST DAY shows on frames 147 and 148 only
LINES = ["Pause it. That's your punishment tonight.", "There's one rest day in there. Find it.",
         "Then make your mate do it too.", "A hundred. Good luck.", "Comment what you got."]
MSGS = [("Comment what you got", "\U0001F447", R.WHITE), ("Send this to a mate", "\U0001F608", T.GOLD),
        ("Follow for Part 3", "\U0001F440", R.WHITE)]
PILL = "PAUSE CHALLENGE · PART 2"
PANEL = (90, 560, 990, 900)


def schedule():
    """[(first frame, option)] for the whole spin."""
    rng = np.random.default_rng(7)
    pool = [i for i in range(len(OPTS)) if i != REST]
    out, f, last = [(0, LAND)], 5, LAND           # frame 1 (the cover) shows the worst one
    while f < FAST_END:
        c = [i for i in pool if i != last]
        o = int(rng.choice(c))
        out.append((f, o))
        last = o
        f += 5
    for k, step in enumerate(SLOW):
        c = [i for i in pool if i not in (last, LAND)]
        o = LAND if k == len(SLOW) - 1 else int(rng.choice(c))
        out.append((f, o))
        last = o
        f += step
    land_f = out[-1][0]
    out = [x for x in out if not (REST_AT <= x[0] < REST_AT + 2)]
    nxt = next(x for x in out if x[0] > REST_AT)
    prv = [x for x in out if x[0] < REST_AT][-1]
    out += [(REST_AT, REST), (REST_AT + 2, prv[1])]
    out.sort()
    return out, land_f


SCHED, LAND_F = schedule()


def at_frame(f):
    k = max(j for j, (s, _) in enumerate(SCHED) if s <= f)
    return k, SCHED[k][1], f - SCHED[k][0]


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    lens = T.make_vo(OUT, LINES, speeds=[1.3, 1.3, 1.3, 1.25, 1.3])
    land = LAND_F / FPS
    a1 = 0.05 + lens[0] + 0.35
    a2 = max(a1 + lens[1] + 0.45, 5.2)                   # the share ask, mid-spin
    a3 = land + 0.12
    a4 = a3 + lens[3] + 0.12
    end0 = a4 - 0.05                                     # title becomes COMMENT WHAT YOU GOT
    total = a4 + lens[4] + 0.45                          # short ending, then it loops to frame 1
    assert a2 + lens[2] < land - 0.2, "share line runs into the landing"
    json.dump(dict(vo=lens, at=[0.05, a1, a2, a3, a4], land=land, end0=end0, total=total),
              open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % total, [round(x, 2) for x in lens])


# ---------- character ----------
def react(kind, t, lt):
    b = R.rep(t, 0.8) * 5
    if kind == "easy":
        pz = S.stand([(-120, -300), (-60, -380)], [(96, -262), (104, -178)], bob=-b, look=(0, 0.1))
        return pz, 0.05
    if kind == "mid":
        return S.stand([(-150, -270), (-92, -210)], [(150, -270), (92, -210)], bob=-b, look=(0, 0.3)), 0.45
    if kind == "hard":
        j = R.shake(t, 5)
        return S.stand([(-150 + j, -400), (-78, -470)], [(150 + j, -400), (78, -470)], look=(0, 0.6)), 0.95
    if kind == "mate":
        return S.stand([(-96, -262), (-104, -178)], [(170, -350), (262, -372)], bob=-b, look=(1, 0.0)), 0.15
    pz, _ = S.flex(t)
    return pz, 0.0


# ---------- drawing ----------
def panel(ctx, d, im, f, k, o, lt, landed):
    x0, y0, x1, y1 = PANEL
    text, emo, kind = OPTS[o]
    col = KCOL[kind]
    cy = (y0 + y1) / 2
    off = -34 if lt == 0 else (-10 if lt == 1 else 0)
    if landed:
        off = 0
    d.rounded_rectangle([x0 - 8, y0 - 8, x1 + 8, y1 + 8], 48, fill=col if (landed or kind == "rest") else T.GOLD)
    d.rounded_rectangle([x0, y0, x1, y1], 42, fill=(24, 24, 30))
    nxt = SCHED[k + 1][1] if k + 1 < len(SCHED) else o
    prv = SCHED[k - 1][1] if k > 0 else o
    if not landed:
        for oo, yy in ((nxt, y0 + 52), (prv, y1 - 52)):
            R.box_text(d, yy - 26, 52, OPTS[oo][0], R.ANTON, 44, (70, 70, 80), 620)
    size = 118 if len(text) < 14 else 96
    f_ = R.fit(T._D, text, R.ANTON, size, 640)
    bb = d.textbbox((0, 0), text, font=f_)
    es = size * 0.95
    tw = bb[2] - bb[0] + es + 24
    tx = (R.W - tw) / 2
    d.text((tx - bb[0], cy + off - (bb[1] + bb[3]) / 2), text, font=f_, fill=R.WHITE if not landed else col)
    T.put_emoji(im, emo, tx + bb[2] - bb[0] + 24 + es / 2, cy + off, es)
    for sx in (-1, 1):                               # pointers either side
        px = 540 + sx * 506
        d.polygon([(px, cy - 30), (px, cy + 30), (px - sx * 40, cy)], fill=R.ACC)


def draw(tl, f):
    t = f / FPS
    land, end0 = tl["land"], tl["end0"]
    surf, ctx = R.frame()
    landed = f >= LAND_F
    k, o, lt = at_frame(min(f, LAND_F))
    kind = OPTS[o][2]
    col = KCOL[kind]
    if kind == "rest":
        R.rgb(ctx, T.GOLD, 0.25)
        ctx.paint()
    if landed and f - LAND_F < 6:
        R.rgb(ctx, T.RED, 0.3 * (1 - (f - LAND_F) / 6))
        ctx.paint()
    K.glow(ctx, 540, 1240, 420, col, 0.14 if not landed else 0.2)
    floor, sc = 1440, 0.7
    if landed:                                        # he faints backwards, like a plank of wood
        fl = (f - LAND_F) / FPS
        ang = -R.ease(max(0.0, fl - 0.35) / 0.35) ** 2 * (math.pi / 2) * (1 if fl < 0.7 else 1)
        if fl > 0.7:
            ang = -math.pi / 2
        bump = R.shake(t * 2, 6) if 0.7 < fl < 0.85 else 0
        px = 540 - 106                                # pivot on his left edge, so he lands on the floor
        ctx.save()
        ctx.translate(px, floor + bump)
        ctx.rotate(ang)
        ctx.translate(-px, -floor)
        R.place(ctx, floor, sc, 0)
        j = R.shake(t, 4) if fl < 0.35 else 0
        pz = S.stand([(-150 + j, -400), (-78, -470)], [(150 + j, -400), (78, -470)], look=(0, 0.6))
        L.draw_char(ctx, dict(pz, props=()), 1.0, t)
        ctx.restore()
        ctx.restore()
        R.rgb(ctx, R.DIM); ctx.set_line_width(6)
        ctx.move_to(170, floor + 10); ctx.line_to(910, floor + 10); ctx.stroke()
    else:
        R.place(ctx, floor, sc, 0)
        pz, eff = react(kind, t, lt)
        L.draw_char(ctx, pz, eff, t)
        if kind == "rest":
            K.crown_on_head(ctx, pz)
        ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    K.pill(d, 118, PILL)
    if t >= end0:
        R.ctext(d, 150 + (1 - R.ease((t - end0) / 0.15)) * 60, "COMMENT", R.ANTON, 170, R.WHITE)
        d.rectangle([90, 365, 990, 500], fill=T.GOLD)
        R.box_text(d, 365, 135, "WHAT YOU GOT", R.ANTON, 110, R.BG, 860)
    else:
        R.ctext(d, 150, "PAUSE IT", R.ANTON, 170, R.WHITE)
        d.rectangle([90, 365, 990, 500], fill=R.ACC)
        R.box_text(d, 365, 135, "THAT'S YOUR PUNISHMENT", R.ANTON, 100, R.BG, 860)
    panel(ctx, d, im, f, k, o, lt, landed)
    if landed and f - LAND_F > 4:
        T.ctext_e(im, d, 930, "GOOD LUCK", R.ANTON, 76, T.RED, emo="\U0001F480")
    else:
        T.ctext_e(im, d, 936, "Only 2 frames say REST DAY", R.POP, 46, T.GOLD, emo="\U0001F451")
    R.ctext(d, 1482, "HOLD THE SCREEN TO PAUSE", R.ANTON, 64, R.WHITE)
    msg = MSGS[1] if landed else MSGS[int(t // 2.2) % len(MSGS)]   # comment / send / follow, in turn
    T.ctext_e(im, d, 1566, msg[0], R.POP, 46, msg[2], emo=msg[1])
    return im


def end_scene(tl, te, t):
    v = tl["vo"][3]
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1200, 480, R.ACC, 0.14)
    R.place(ctx, 1420, 0.95, 0)
    b = R.rep(t, 0.8) * 6
    pz = S.stand([(-96, -262), (-104, -178)], [(170, -350), (262, -372)], bob=-b, look=(1, 0.0))
    L.draw_char(ctx, pz, 0.15, t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    K.pill(d, 118, PILL)
    R.ctext(d, 180 + (1 - R.ease(te / 0.2)) * 90, "COMMENT", R.ANTON, 180, R.WHITE)
    if te > 0.2:
        k = R.ease((te - 0.2) / 0.2)
        bw = int(900 * k)
        d.rectangle([(R.W - bw) // 2, 420, (R.W + bw) // 2, 610], fill=R.ACC)
        if k > 0.6:
            R.box_text(d, 420, 190, "WHAT YOU GOT", R.ANTON, 150, R.BG, 820)
    if te > 0.1 + v * 0.45:
        R.ctext(d, 650, "then send it to your mate", R.POP, 58, R.WHITE)
    if te > 0.1 + v * 0.7:
        T.ctext_e(im, d, 730, "and make them do theirs", R.POP, 54, T.GOLD, emo="\U0001F608")
    if te > 0.4:
        d.rounded_rectangle([130, 1480, 950, 1564], 20, fill=R.ACC)
        R.box_text(d, 1480, 84, "WATCH AGAIN: FIND REST DAY", R.ANTON, 58, R.BG, 760)
    return im


def nframes(tl):
    return round(tl["total"] * FPS)


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * M.SR) + 1
    music, sfx, voice = np.zeros(n), np.zeros(n), np.zeros(n)
    land, end0 = tl["land"], tl["end0"]
    T.groove(music, 0, land, BEAT, hot=lambda at: at > FAST_END / FPS - 0.05)
    M.put(music, M.riser(land - FAST_END / FPS + 0.3), FAST_END / FPS - 0.3, 0.9)
    T.groove(music, land + 0.75, total + BEAT, BEAT, gain=0.8)
    for s, o in SCHED:                                   # one tick per option shown
        kind = OPTS[o][2]
        at = s / FPS
        if o == REST:
            M.put(sfx, M.sparkle(M.hz(19)), at, 0.5)
        else:
            M.put(sfx, M.tick() * 2.2, at, 1.0)
            M.put(sfx, T.blip(M.hz(10 + (o * 5) % 12)) * 2.0, at, 1.0)
    M.put(sfx, M.impact(), 0.0, 0.6)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    M.put(sfx, M.impact(), land, 1.0)
    M.put(sfx, T.buzzer(), land + 0.02, 1.0)
    M.put(sfx, T.stab([M.hz(-21), M.hz(-15), M.hz(-10)]), land, 0.9)
    for j in range(3):
        M.put(sfx, T.chirp(M.hz(-2 - 3 * j), M.hz(-7 - 3 * j), 0.22) * 1.3, land + 0.3 + j * 0.16, 1.0)
    M.put(sfx, M.impact(), land + 0.72, 0.7)          # he hits the floor
    M.put(sfx, M.pop(), end0 + 0.05, 0.8)
    for i, st in enumerate(tl["at"]):
        M.put(voice, T.vo(OUT, i), st, 1.0)
    return T.mix_write(music, sfx, voice, f"{OUT}/slot.wav")


def render():
    tl = timeline()
    nf = nframes(tl)
    T.encode(lambda f: draw(tl, f), nf, f"{OUT}/silent.mp4")
    wav = build_audio(tl, nf / FPS)
    T.mux(f"{OUT}/silent.mp4", wav, f"{OUT}/punishment-slot.mp4")
    print("done %.1fs" % (nf / FPS))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        fr = [0, 1, 40, 75, 110, REST_AT, REST_AT + 1, REST_AT + 2, 230, LAND_F, LAND_F + 15, LAND_F + 40,
              round(tl["end0"] * FPS) + 8, nframes(tl) - 1]
        tiles = [draw(tl, x) for x in fr]
        T.sheet(tiles, f"{OUT}/sheet.png", cols=7)
        for x in (0, REST_AT, LAND_F + 40):
            draw(tl, x).save(f"{OUT}/f{x}.png")
        print([(s, OPTS[o][0]) for s, o in SCHED][-12:], LAND_F)
    elif mode == "render":
        render()
