"""FOCUS RANK CHECK: follow the crown. 1080x1920, 30 fps.
Three identical guys swap places and you track the one who had the crown. Three rounds, each one faster.
usage: crown.py vo | stills | render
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
OUT = f"{HERE}/out_crown"
FPS = R.FPS
PI = math.pi
BEAT = 60 / 140
SERIES = "FOCUS RANK CHECK"
NEXT = "FOLLOW FOR PART 2"
SLOT_X = [245, 540, 835]
FLOOR, SC = 1336, 0.70
HOP, HOP_FAR = 270, 320                         # how high he jumps over one guy, or over the middle to the far side
CHIP_Y = FLOOR + 46
INTRO, GUESS, REVEAL, REVEAL_LAST, POOF = 33, 19, 21, 24, 6
LINES = ["Follow the crown. Three rounds.", "Which one?", "Round two. Faster.", "Final round.",
         "Comment your score, then send this to a mate."]
# per = frames for one move. swap a b: the guys in those places change over. cyc: all three move one place round.
# feint: looks like a swap until halfway, then both go back.
ROUNDS = [
    dict(label="ROUND 1 OF 3", tag="EASY", per=13, start=1,
         moves=[("swap", 0, 1), ("swap", 1, 2), ("swap", 0, 1), ("swap", 1, 2)]),
    dict(label="ROUND 2 OF 3", tag="FASTER", per=9, start=2,
         moves=[("swap", 1, 2), ("swap", 0, 1), ("swap", 1, 2), ("swap", 0, 2), ("swap", 1, 2), ("swap", 0, 1)]),
    dict(label="FINAL ROUND", tag="GOOD LUCK", per=7, start=0,
         moves=[("cyc", 1), ("swap", 1, 2), ("feint", 1, 2), ("swap", 0, 1), ("cyc", -1), ("swap", 0, 1),
                ("swap", 0, 2), ("cyc", 1), ("swap", 0, 1)]),
]
NRD = len(ROUNDS)
KING = 1                                        # the guy with the crown; he starts in the middle
IDLE = ([(-96, -262), (-104, -178)], [(96, -262), (104, -178)])
UP = ([(-150, -395), (-178, -470)], [(150, -395), (178, -470)])
OUTW = ([(-140, -300), (-200, -248)], [(140, -300), (200, -248)])
SLUMP = ([(-90, -258), (-72, -180)], [(90, -258), (72, -180)])


# ---------- the plan: who is where on every frame ----------
def build():
    order = [0, 1, 2]                           # order[place] = guy
    f, plan = INTRO, []
    for r, rd in enumerate(ROUNDS):
        assert order.index(KING) == rd["start"], (r, order)
        moves = []
        for k, mv in enumerate(rd["moves"]):
            before, paths = list(order), {}     # paths: guy -> (from place, to place, how)
            if mv[0] == "swap":
                a, b = mv[1], mv[2]
                hop = a if k % 2 == 0 else b    # they take turns: one jumps over, the other ducks under
                far = abs(a - b) == 2
                for s, d in ((a, b), (b, a)):
                    paths[order[s]] = (s, d, "hop" if s == hop else ("back" if far else "slide"))
                order[a], order[b] = order[b], order[a]
            elif mv[0] == "cyc":
                new = [None] * 3
                for s in range(3):
                    d = (s + mv[1]) % 3
                    paths[order[s]] = (s, d, "hop" if abs(d - s) == 2 else "slide")
                    new[d] = order[s]
                order = new
            else:
                a, b = mv[1], mv[2]
                paths[order[a]] = (a, b, "fhop")
                paths[order[b]] = (b, a, "fslide")
            moves.append(dict(before=before, paths=paths))
        start = f
        f += rd["per"] * len(moves)
        guess = f
        f += GUESS
        reveal = f
        f += REVEAL_LAST if r == NRD - 1 else REVEAL
        plan.append(dict(start=start, guess=guess, reveal=reveal, end=f, moves=moves, order=list(order),
                         answer=order.index(KING)))
    return plan, f


PLAN, STAGE_END = build()
ANSWERS = [p["answer"] + 1 for p in PLAN]


def phase(f):
    """(what is happening, round, frames into it)"""
    if f < INTRO:
        return "intro", 0, f
    for r, p in enumerate(PLAN):
        if f < p["guess"]:
            return "shuffle", r, f - p["start"]
        if f < p["reveal"]:
            return "guess", r, f - p["guess"]
        if f < p["end"]:
            return "reveal", r, f - p["reveal"]
    return "end", NRD - 1, f - STAGE_END


def where(s, d, how, p):
    """One guy part-way (p = 0..1) through a move from place s to place d."""
    xa, xb = SLOT_X[s], SLOT_X[d]
    e, arc = 0.5 - 0.5 * math.cos(PI * p), math.sin(PI * p)
    dirn = 1 if xb > xa else -1
    far = abs(d - s) == 2
    if how in ("hop", "fhop"):
        x = xa + (xb - xa) * (e if how == "hop" else 0.5 * arc)
        return dict(x=x, y=-(HOP_FAR if far else HOP) * arc, sx=1 - 0.05 * arc, sy=1 + 0.08 * arc,
                    tilt=dirn * 0.2 * math.sin(2 * PI * p), w=arc, z=3, depth=1.0, kind="hop")
    x = xa + (xb - xa) * (e if how != "fslide" else 0.5 * arc)
    back = how == "back"
    return dict(x=x, y=-14 * arc if back else 0.0, sx=1 + 0.06 * arc, sy=1 - 0.15 * arc, tilt=dirn * 0.1 * arc,
                w=arc, z=0 if back else 1, depth=1 - 0.1 * arc if back else 1.0, kind="slide")


def still(place):
    return dict(x=SLOT_X[place], y=0.0, sx=1.0, sy=1.0, tilt=0.0, w=0.0, z=2, depth=1.0, kind="still", vx=0.0)


def placements(f):
    """Every guy on frame f -> {guy: where he is}."""
    ph, r, g = phase(f)
    if ph == "intro":
        return {guy: still(place) for place, guy in enumerate([0, 1, 2])}
    pl = PLAN[r]
    if ph != "shuffle":
        return {guy: still(place) for place, guy in enumerate(pl["order"])}
    per = ROUNDS[r]["per"]
    mv = pl["moves"][g // per]
    p = (g % per + 1) / per                     # the last frame of a move is the landing
    out = {}
    for place, guy in enumerate(mv["before"]):
        if guy in mv["paths"]:
            s, d, how = mv["paths"][guy]
            out[guy] = where(s, d, how, p)
            out[guy]["vx"] = out[guy]["x"] - where(s, d, how, p - 1 / per)["x"]
        else:
            out[guy] = still(place)
    return out


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    lens = T.make_vo(OUT, LINES, speeds=1.25)
    at = [(0, 0.05)]
    for r, p in enumerate(PLAN):
        at.append((1, p["guess"] / FPS + 0.02))
        if r < NRD - 1:
            at.append((2 + r, p["reveal"] / FPS + 0.22))
    at.append((4, STAGE_END / FPS + 0.15))
    end = math.ceil((0.15 + lens[4] + 0.5) * 10) / 10
    json.dump(dict(vo=lens, at=at, end=end), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % (STAGE_END / FPS + end), [round(x, 2) for x in lens], "answers", ANSWERS)


# ---------- drawing ----------
def arms(a, b, w):
    return [[(R.lerp(p[0], q[0], w), R.lerp(p[1], q[1], w)) for p, q in zip(sa, sb)] for sa, sb in zip(a, b)]


def pose(kind, w, look, bob=0.0):
    l, r = arms(IDLE, UP if kind == "hop" else OUTW, w)
    pz = S.stand(l, r, bob=bob, look=look)
    pz["props"] = ()
    return pz


def crown(ctx, pz, k):
    (hx, hy), _ = pz["head"]
    ctx.save()
    ctx.translate(hx, hy - 118)
    ctx.scale(k, k)
    ctx.translate(-hx, -(hy - 118))
    K.crown_on_head(ctx, pz)
    ctx.restore()


def draw_guy(ctx, g, pz, eff, t, crown_k=0.0):
    ctx.save()
    ctx.translate(g["x"], FLOOR + g["y"])
    ctx.rotate(g["tilt"])
    ctx.scale(SC * g["sx"] * g["depth"], SC * g["sy"] * g["depth"])
    L.draw_char(ctx, pz, eff, t)
    if crown_k > 0.02:
        crown(ctx, pz, crown_k)
    ctx.restore()


def streaks(ctx, g, k):
    dirn = 1 if g["vx"] > 0 else -1
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(7)
    R.rgb(ctx, (255, 255, 255), 0.16 * k)
    for j, (dy, ln) in enumerate(((-250, 90), (-170, 130), (-90, 100))):
        x0 = g["x"] - dirn * (110 + 14 * j)
        ctx.move_to(x0, FLOOR + g["y"] + dy)
        ctx.line_to(x0 - dirn * ln, FLOOR + g["y"] + dy)
        ctx.stroke()


def poof(ctx, x, k):
    """The crown vanishing: a ring of little lines flying outwards. k = 0..1."""
    cy = FLOOR - (446 + 118) * SC
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(8)
    R.rgb(ctx, K.GOLD, 1 - k)
    for i in range(10):
        a = i * PI / 5 + 0.3
        r0, r1 = 34 + 70 * k, 58 + 110 * k
        ctx.move_to(x + r0 * math.cos(a), cy + r0 * math.sin(a))
        ctx.line_to(x + r1 * math.cos(a), cy + r1 * math.sin(a))
        ctx.stroke()


def floor_line(ctx):
    R.rgb(ctx, R.DIM)
    ctx.set_line_width(5)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(100, FLOOR + 10)
    ctx.line_to(980, FLOOR + 10)
    ctx.stroke()


def crown_size(ph, r, g):
    """How big the crown is drawn (0 = hidden) and how far through vanishing it is (None = not vanishing)."""
    if ph == "intro":
        if g >= INTRO - POOF:
            k = (g - (INTRO - POOF)) / POOF
            return 1 - k, k
        return 1 + 0.3 * (1 - R.ease(g / 6)), None
    if ph == "reveal":
        n = REVEAL_LAST if r == NRD - 1 else REVEAL
        if r < NRD - 1 and g >= n - POOF:
            k = (g - (n - POOF)) / POOF
            return 1 - k, k
        return (1.3 * R.ease(g / 3) if g < 3 else 1 + 0.3 * (1 - R.ease((g - 3) / 5))), None
    if ph == "end":
        return 1.0, None
    return 0.0, None


def two_tone(d, y, h, a, b, size, ca, cb, gap=28, maxw=900):
    while True:
        f = R.F(R.ANTON, size)
        wa, wb = d.textlength(a, font=f), d.textlength(b, font=f)
        if wa + gap + wb <= maxw or size <= 30:
            break
        size -= 4
    x = (R.W - (wa + gap + wb)) / 2
    bb = d.textbbox((0, 0), a + b, font=f)
    ty = y + (h - (bb[3] - bb[1])) / 2 - bb[1]
    d.text((x, ty), a, font=f, fill=ca)
    d.text((x + wa + gap, ty), b, font=f, fill=cb)


def title(d, a, b, box, ink=R.BG):
    R.ctext(d, 180, a, R.ANTON, 100, R.WHITE)
    d.rectangle([110, 304, 970, 428], fill=box)
    R.box_text(d, 304, 124, b, R.ANTON, 108, ink, 820)


def chips(d, ph, g, answer):
    f = R.F(R.ANTON, 58)
    for s, x in enumerate(SLOT_X):
        hot = ph == "guess" or (ph == "reveal" and s == answer)      # guess: all lit, pick one
        d.rounded_rectangle([x - 44, CHIP_Y, x + 44, CHIP_Y + 80], 22, fill=K.GOLD if hot else R.TRACK)
        n = str(s + 1)
        bb = d.textbbox((0, 0), n, font=f)
        d.text((x - (bb[2] - bb[0]) / 2 - bb[0], CHIP_Y + 40 - (bb[1] + bb[3]) / 2), n, font=f,
               fill=R.BG if hot else (R.DIM if ph == "reveal" else R.WHITE))


def stage(f, t):
    ph, r, g = phase(f)
    pl = PLAN[r]
    guys = placements(f)
    ck, vanish = crown_size(ph, r, g)
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1130, 640, R.ACC, 0.06 + 0.035 * r)
    if ph == "reveal" and g < 5:
        R.rgb(ctx, K.GOLD, 0.2 * (1 - g / 5))
        ctx.paint()
    if ph == "reveal" and r == NRD - 1:
        K.flames(ctx, t, base=FLOOR + 10)
    king = guys[KING]
    if ck > 0.02:
        K.glow(ctx, king["x"], FLOOR - 330, 400, K.GOLD, 0.28 * min(1.0, ck))
    floor_line(ctx)
    for guy, gg in guys.items():                       # a soft patch on the floor under each of them
        R.ellipse(ctx, gg["x"], FLOOR + 10, 84 * (1 - min(0.55, -gg["y"] / 600)) * gg["depth"], 12)
        R.rgb(ctx, R.TRACK)
        ctx.fill()
    eff = 0.2 + 0.12 * r
    for guy, gg in sorted(guys.items(), key=lambda kv: kv[1]["z"]):
        if ph == "shuffle" and r > 0 and abs(gg["vx"]) > 10:
            streaks(ctx, gg, min(1.0, abs(gg["vx"]) / 40))
        if ph == "shuffle":
            look = ((0.9 if gg["vx"] > 0 else -0.9) * gg["w"], 0.1) if gg["kind"] != "still" else (0, 0.25)
            draw_guy(ctx, gg, pose(gg["kind"], gg["w"], look), eff, t)
        elif ph == "guess":
            b = R.rep(t + guy * 0.21, 0.6) * 6
            draw_guy(ctx, gg, pose("slide", 0.0, (0, 0.1), bob=-b), 0.2, t)
        elif guy == KING:                              # intro or reveal: he has the crown
            pz, _ = S.flex(t)
            pz["props"] = ()
            draw_guy(ctx, gg, pz, 0.0, t, ck)
        else:
            side = 1 if king["x"] > gg["x"] else -1
            if ph == "intro":
                draw_guy(ctx, gg, pose("slide", 0.0, (0.9 * side, 0.15), bob=-R.rep(t, 0.8) * 5), 0.2, t)
            else:
                l, rr = SLUMP
                pz = S.stand(list(l), list(rr), bob=8, look=(0.8 * side, 0.5))
                pz["props"] = ()
                draw_guy(ctx, gg, pz, 0.5, t)
    if vanish is not None:
        poof(ctx, king["x"], vanish)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    K.pill(d, 100, SERIES)
    rd = ROUNDS[r]
    if ph == "guess":
        title(d, "WHICH ONE?", "1, 2 OR 3", R.WHITE)
    elif ph == "reveal":
        title(d, "IT WAS", "NUMBER %d" % (pl["answer"] + 1), K.GOLD)
        if r < NRD - 1 and g >= 8:
            rd, r = ROUNDS[r + 1], r + 1                # the label already shows what is next
    else:
        title(d, "FOLLOW", "THE CROWN", R.ACC)
    two_tone(d, 438, 64, rd["label"], rd["tag"], 60, R.WHITE, K.GOLD)
    w, gap = 200, 16
    x0 = (R.W - (NRD * w + (NRD - 1) * gap)) / 2
    for j in range(NRD):
        d.rounded_rectangle([x0 + j * (w + gap), 516, x0 + j * (w + gap) + w, 530], 7,
                            fill=K.GOLD if j == r else (R.WHITE if j < r else R.TRACK))
    chips(d, ph, g, pl["answer"])
    if ph == "guess":
        qf = R.F(R.ANTON, 110)
        for s, x in enumerate(SLOT_X):
            y = FLOOR - 536 * SC - 150 + 9 * math.sin(t * 9 + s * 1.3)
            bb = d.textbbox((0, 0), "?", font=qf)
            d.text((x - (bb[2] - bb[0]) / 2 - bb[0], y - bb[1]), "?", font=qf, fill=K.GOLD)
    line = dict(intro="KEEP YOUR EYES ON HIM", shuffle="DON'T LOSE HIM", guess="LOCK IT IN",
                reveal="GOT IT? +1 POINT")[ph]
    if ph == "intro" and vanish is None:               # point at him before the crown goes
        T.ctext_e(im, d, FLOOR - 625 * SC - 150 + 10 * math.sin(t * 10), "THIS ONE", R.ANTON, 84, K.GOLD,
                  emo="\U0001F447", cx=king["x"])
    R.ctext(d, 1474, line, R.ANTON, 62, K.GOLD if ph == "reveal" else R.WHITE)
    T.ctext_e(im, d, 1574, "3 out of 3 = FINAL BOSS", R.POP, 40, K.GOLD, emo="\U0001F451")
    return im


def end_scene(tl, te, t):
    v = tl["vo"][4]
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1130, 560, K.GOLD, 0.16)
    floor_line(ctx)
    order = PLAN[-1]["order"]
    kx = SLOT_X[order.index(KING)]
    K.glow(ctx, kx, FLOOR - 330, 400, K.GOLD, 0.26)
    for place, guy in enumerate(order):
        gg = still(place)
        if guy == KING:
            pz, _ = S.flex(t)
            pz["props"] = ()
            draw_guy(ctx, gg, pz, 0.0, t, 1.0)
        else:
            side = 1 if kx > gg["x"] else -1
            draw_guy(ctx, gg, pose("hop", 0.55 + 0.45 * R.rep(t + place * 0.2, 0.45), (0.8 * side, 0.0),
                                   bob=-R.rep(t + place * 0.2, 0.45) * 10), 0.15, t)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 150 + (1 - R.ease(te / 0.2)) * 90, "COMMENT", R.ANTON, 180, R.WHITE)
    if te > 0.2:
        k = R.ease((te - 0.2) / 0.2)
        bw = int(900 * k)
        d.rectangle([(R.W - bw) // 2, 392, (R.W + bw) // 2, 572], fill=R.ACC)
        if k > 0.6:
            R.box_text(d, 392, 180, "YOUR SCORE", R.ANTON, 150, R.BG, 820)
    if te > 0.45:
        T.ctext_e(im, d, 612, "3/3 = FINAL BOSS", R.POP, 62, K.GOLD, emo="\U0001F451")
    if te > 0.6:
        R.ctext(d, 698, "2/3 = DIAMOND   1/3 = BRONZE   0/3 = NPC", R.POP, 40, R.WHITE, maxw=940)
    if te > 0.1 + v * 0.55:
        T.ctext_e(im, d, 776, "Send it to a mate. Bet they lose him.", R.POP, 46, R.WHITE, emo="\U0001F608")
    if te > 0.35:
        d.rounded_rectangle([130, 1470, 950, 1554], 20, fill=R.ACC)
        R.box_text(d, 1470, 84, NEXT, R.ANTON, 60, R.BG, 760)
    return im


def draw(tl, f):
    t = f / FPS
    if f >= STAGE_END:
        return end_scene(tl, (f - STAGE_END) / FPS, t)
    return stage(f, t)


def nframes(tl):
    return STAGE_END + round(tl["end"] * FPS)


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * M.SR) + 1
    music, sfx, voice = np.zeros(n), np.zeros(n), np.zeros(n)
    M.put(sfx, M.impact(), 0.0, 0.6)
    M.put(sfx, M.ding(M.hz(15)), 0.02, 0.6)
    M.put(sfx, M.sparkle(M.hz(15)), 0.06, 0.5)
    M.put(sfx, M.pop(), (INTRO - POOF) / FPS, 0.8)
    for r, pl in enumerate(PLAN):
        t0, tg, tr, te = (pl[k] / FPS for k in ("start", "guess", "reveal", "end"))
        per = ROUNDS[r]["per"] / FPS
        g0 = 0.0 if r == 0 else PLAN[r - 1]["reveal"] / FPS
        T.groove(music, g0, tg, BEAT, hot=lambda at, r=r: r == NRD - 1, gain=0.75 + 0.12 * r)
        if r == NRD - 1:
            M.put(music, M.riser(tg - t0), t0, 0.8)
        for k in range(len(pl["moves"])):                  # a whoosh as they go, a tick as they land
            at = t0 + k * per
            M.put(sfx, M.whoosh(min(0.3, per)), at, 0.55)
            M.put(sfx, M.tick() * 2.0, at + per - 0.02, 0.9)
            M.put(sfx, T.blip(M.hz(3 + 2 * (k % 6))) * 2.2, at + per - 0.02, 1.0)
        for j in range(4):                                 # tick, tock: which one?
            M.put(sfx, T.blip(M.hz(12 if j % 2 == 0 else 7)) * 2.6, tg + 0.03 + j * (tr - tg) / 4, 1.0)
        M.put(sfx, M.impact(), tr, 1.0 if r == NRD - 1 else 0.8)
        M.put(sfx, M.ding(M.hz(15 + 2 * r)), tr, 0.8)
        M.put(sfx, M.sparkle(M.hz(15)), tr + 0.05, 0.6)
        if r < NRD - 1:
            M.put(sfx, M.pop(), te - POOF / FPS, 0.8)
        else:
            M.put(sfx, T.stab([M.hz(-9), M.hz(-5), M.hz(-2)]), tr, 0.9)
    Te = STAGE_END / FPS
    T.groove(music, Te, total + BEAT, BEAT, gain=0.8)
    M.put(sfx, M.impact(), Te, 0.6)
    for i, at in tl["at"]:
        M.put(voice, T.vo(OUT, i), at, 1.0)
    return T.mix_write(music, sfx, voice, f"{OUT}/crown.wav")


def render():
    tl = timeline()
    nf = nframes(tl)
    T.encode(lambda f: draw(tl, f), nf, f"{OUT}/silent.mp4")
    wav = build_audio(tl, nf / FPS)
    T.mux(f"{OUT}/silent.mp4", wav, f"{OUT}/follow-the-crown.mp4")
    print("done %.1fs" % (nf / FPS), "answers", ANSWERS)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        p1, p2, p3 = PLAN
        fr = [0, 14, INTRO - 3, p1["start"] + 5, p1["start"] + 19, p1["guess"] + 6, p1["reveal"] + 3,
              p1["reveal"] + 12, p2["start"] + 3, p2["start"] + 3 * 9 + 4, p2["guess"] + 9, p2["reveal"] + 4,
              p3["start"] + 3, p3["start"] + 2 * 7 + 3, p3["start"] + 6 * 7 + 3, p3["guess"] + 3,
              p3["reveal"] + 12, STAGE_END + 10, STAGE_END + 45, nframes(tl) - 1]
        tiles = [draw(tl, x) for x in fr]
        T.sheet(tiles, f"{OUT}/sheet.png", cols=7)
        for x in (0, p1["start"] + 5, p2["start"] + 3 * 9 + 4, p3["start"] + 3, p1["guess"] + 6,
                  p3["reveal"] + 12, STAGE_END + 45):
            draw(tl, x).save(f"{OUT}/f{x}.png")
        print("frames", fr, "answers", ANSWERS, "stage ends", STAGE_END)
    elif mode == "render":
        render()
