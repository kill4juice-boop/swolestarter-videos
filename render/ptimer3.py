"""REACTION RANK CHECK, PART 3: pause the clock at exactly 3.33, and this time the clock cheats.
It lags, freezes, creeps, rewinds and then sprints. 1080x1920, 30 fps. Only one frame (3.33) shows the crown.
usage: ptimer3.py vo | stills | render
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
import ptimer as P1

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_ptimer3"
FPS = R.FPS
PI = math.pi
BEAT = 60 / 140
GOAL = 333  # the clock reading that wins, in hundredths
FLOOR = 1462
SERIES, PART = "REACTION RANK CHECK", "PART 3"
NEXT = "FOLLOW FOR PART 4"
LADDER = P1.LADDER  # same ranks and the same frame windows as parts 1 and 2
NR = len(LADDER)
ICE = (140, 205, 255)
SNOW, BACK = "\U00002744", "\U000023EA"
LINES = ["Part three. Pause it at exactly three point three three.", "But this time, the timer cheats.",
         "Too slow? Watch again.", "Comment your time, then send this to a mate. Bet they can't."]
# what the clock does, in order: (name, how many frames, the reading it ends on in hundredths)
SCRIPT = [("run", 60, 200), ("lag", 24, 224), ("catch", 21, 310), ("freeze", 20, 310), ("creep", 36, 328),
          ("rewind", 6, 305), ("sprint", 8, 330), ("bait", 6, 332)]
# the line under the heading in each part, and its colour
SAYS = dict(run=("THE TIMER CHEATS", K.GOLD), lag=("LAGGING...", (190, 190, 200)), catch=("CATCHING UP", R.WHITE),
            freeze=("FROZEN?!", ICE), creep=("CREEPING...", K.GOLD), rewind=("REWIND!", R.ACC),
            sprint=("GO GO GO!", R.ACC), bait=("NOW?", K.GOLD), crown=("3.33", K.GOLD), away=("TOO LATE", R.DIM))
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


# ---------- the clock ----------
def build():
    """What the clock shows on every frame, and which part of its act it is in."""
    vals, acts, first = [0], ["run"], dict(run=0)
    v = 0
    for name, n, end in SCRIPT:
        first.setdefault(name, len(vals))
        for j in range(1, n + 1):
            if name == "freeze":
                cur = v
            elif name == "bait":
                cur = end
            else:
                cur = v + int(math.floor((end - v) * j / n + 0.5))
            vals.append(cur)
            acts.append(name)
        v = end
    target = len(vals)
    vals.append(GOAL)
    acts.append("crown")
    first["crown"], first["away"] = target, target + 1
    for j in range(120):  # it bolts
        vals.append(351 + 12 * j)
        acts.append("away")
    assert vals.count(GOAL) == 1 and vals[target - 1] == 332 and min(vals) >= 0
    return vals, acts, first, target


CLOCK, ACT, FIRST, TARGET = build()  # TARGET is the frame where the clock reads exactly 3.33
MISS = TARGET + 12  # "too slow?"
STOP = TARGET + 45  # the clock scene ends here


def tier(f):
    d = abs(f - TARGET)
    best = 0
    for i, (_, _, lim) in enumerate(LADDER):
        if d <= lim:
            best = i
    return best


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    lens = T.make_vo(OUT, LINES, speeds=1.25)
    Tm, Ts = MISS / FPS, STOP / FPS
    v0 = 0.05
    v1 = v0 + lens[0] + 0.15
    v2 = Tm + 0.08
    v3 = max(Ts + 0.1, v2 + lens[2] + 0.12)
    end = math.ceil((v3 - Ts + lens[3] + 0.6) * 10) / 10
    json.dump(dict(vo=lens, at=[v0, v1, v2, v3], end=end), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % (Ts + end), [round(x, 2) for x in lens], "line 2 ends %.2fs, crown %.2fs (frame %d)"
          % (v1 + lens[1], TARGET / FPS, TARGET))


# ---------- drawing ----------
def digits(d, y_bottom, txt, size, col, ox=0.0, oy=0.0):
    f = R.F(R.ANTON, size)
    cw = max(d.textlength(c, font=f) for c in "0123456789")
    dw = d.textlength(".", font=f) + size * 0.04
    widths = [dw if c == "." else cw for c in txt]
    x = (R.W - sum(widths)) / 2 + ox
    for c, w in zip(txt, widths):
        bb = d.textbbox((0, 0), c, font=f)
        d.text((x + (w - (bb[2] - bb[0])) / 2 - bb[0], y_bottom - bb[3] + oy), c, font=f, fill=col)
        x += w


def warn(ctx, cx, cy, s):
    ctx.new_path()
    ctx.move_to(cx, cy - s * 0.5)
    ctx.line_to(cx + s * 0.56, cy + s * 0.44)
    ctx.line_to(cx - s * 0.56, cy + s * 0.44)
    ctx.close_path()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    R.rgb(ctx, K.GOLD)
    ctx.set_line_width(8)
    ctx.stroke_preserve()
    ctx.fill()
    R.rgb(ctx, R.BG)
    ctx.rectangle(cx - 3.5, cy - s * 0.2, 7, s * 0.34)
    ctx.fill()
    ctx.new_path()
    ctx.arc(cx, cy + s * 0.29, 4.6, 0, 2 * PI)
    ctx.fill()


def pill2(d, y):
    f = R.F(R.POP, 38)
    a, b = SERIES + "  ", chr(183) + "  " + PART
    wa, wb = d.textlength(a, font=f), d.textlength(b, font=f)
    w = wa + wb + 60
    d.rounded_rectangle([(R.W - w) / 2, y, (R.W + w) / 2, y + 62], 31, fill=R.TRACK)
    bb = d.textbbox((0, 0), SERIES, font=f)
    ty = y + 31 - (bb[1] + bb[3]) / 2
    d.text(((R.W - wa - wb) / 2, ty), a, font=f, fill=R.WHITE)
    d.text(((R.W - wa - wb) / 2 + wa, ty), b, font=f, fill=R.ACC)


def pose(f, t, act):
    g = f - FIRST[act]
    if act == "crown":  # the one frame: flexing, crown goes on top
        pz, _ = S.flex(t)
        return pz, 0.0
    if act in ("away", "rewind"):  # hands on his head
        return S.stand([(-150, -400), (-78, -470)], [(150, -400), (78, -470)], look=(0, 0.6 if act == "away" else -0.6)), 0.95
    if act in ("run", "catch"):  # relaxed, arms down, bobbing
        b = R.rep(t, 1.0) * 5
        return S.stand([(-96, -262), (-104, -178)], [(96, -262), (104, -178)], bob=-b), 0.1 if act == "run" else 0.3
    if act == "lag":  # arms out: what is it doing?
        return S.stand([(-140, -300), (-200, -248)], [(140, -300), (200, -248)], look=(0, -0.6)), 0.35
    if act == "freeze":  # stiff, staring up at it
        j = R.shake(t, 2)
        return S.stand([(-96 + j, -262), (-104 + j, -178)], [(96 + j, -262), (104 + j, -178)], look=(0, -0.7)), 0.5
    heat = min(1.0, g / 36) if act == "creep" else 1.0  # fists up, shaking more and more
    j = R.shake(t, 2 + 7 * heat)
    return S.stand([(-140 + j, -290), (-82 + j, -360)], [(140 + j, -290), (82 + j, -360)], bob=j, look=(0, -0.5)), 0.4 + 0.6 * heat


def clock_scene(f, t):
    act = ACT[f]
    g = f - FIRST[act]
    i = tier(f)
    name, col, _ = LADDER[i]
    boss = f == TARGET
    near = max(0.0, 1 - abs(f - TARGET) / 90)
    say, saycol = SAYS[act]
    surf, ctx = R.frame()
    if boss:
        R.rgb(ctx, col, 0.22)
        ctx.paint()
        K.flames(ctx, t, base=FLOOR + 10)
    if f < 5:
        R.rgb(ctx, (255, 255, 255), 0.25 * (1 - f / 5))
        ctx.paint()
    if act == "freeze":  # everything goes cold
        if g < 6:
            R.rgb(ctx, ICE, 0.3 * (1 - g / 6))
            ctx.paint()
        K.glow(ctx, 540, 700, 760, ICE, 0.16)
    if act == "rewind":
        R.rgb(ctx, R.ACC, 0.26)
        ctx.paint()
    if act in ("sprint", "bait") and not boss:
        K.glow(ctx, 540, 700, 760, R.ACC, 0.2 * (0.8 + 0.2 * math.sin(t * 2 * PI * 3)))
    K.glow(ctx, 540, 700, 380 + 160 * near, col, 0.08 + 0.22 * near)
    K.glow(ctx, 540, 1300, 360, col, 0.06 + 0.12 * near)
    R.place(ctx, FLOOR, 0.6, 0)
    pz, eff = pose(f, t, act)
    pz["props"] = ("floor",)
    L.draw_char(ctx, pz, eff, t)
    if boss:
        K.crown_on_head(ctx, pz)
    ctx.restore()
    fnt = R.fit(_D, name, R.ANTON, 110, 600)
    tw = _D.textlength(name, font=fnt)
    br, cy = 46, 978
    x0 = (R.W - (2 * br + 28 + tw)) / 2
    K.badge(ctx, x0 + br, cy, br, col, i == NR - 1)
    if act == "run" and int(t * 3) % 2 == 0:  # blinking warning signs either side of the line
        lw = _D.textlength(say, font=R.F(R.ANTON, 68))
        for sx in (-1, 1):
            warn(ctx, 540 + sx * (lw / 2 + 50), 520, 52)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    pill2(d, 100)
    if f < MISS:
        R.ctext(d, 186, "PAUSE AT", R.ANTON, 120, R.WHITE)
        d.rectangle([110, 330, 970, 474], fill=R.ACC)
        R.box_text(d, 330, 144, "EXACTLY 3.33", R.ANTON, 125, R.BG, 820)
    else:
        R.ctext(d, 186, "TOO SLOW?", R.ANTON, 120, R.WHITE)
        d.rectangle([110, 330, 970, 474], fill=R.WHITE)
        R.box_text(d, 330, 144, "GO AGAIN", R.ANTON, 125, R.BG, 820)
    if not boss:
        sf = R.F(R.ANTON, 68 + (int(round(10 * math.sin(t * 2 * PI * 3) ** 2)) if act in ("rewind", "sprint") else 0))
        bb = d.textbbox((0, 0), say, font=sf)
        jx = R.shake(t + 3.3, 4) if act in ("rewind", "sprint") else 0
        d.text(((R.W - (bb[2] - bb[0])) / 2 - bb[0] + jx, 520 - (bb[1] + bb[3]) / 2), say, font=sf, fill=saycol)
        if act in ("freeze", "rewind"):  # a snowflake or a rewind sign either side of the line
            for sx in (-1, 1):
                T.put_emoji(im, SNOW if act == "freeze" else BACK, 540 + sx * ((bb[2] - bb[0]) / 2 + 56) + jx, 520, 58)
    txt = "%02d.%02d" % divmod(CLOCK[f], 100)
    amp = dict(catch=1.0, creep=1.5, rewind=6.0, sprint=5.0, away=4.0).get(act, 0.0)
    ox, oy = R.shake(t, amp), R.shake(t + 9.1, amp)
    if act in ("rewind", "sprint", "away"):  # the digits tear apart when it cheats
        digits(d, 846, txt, 300, (0, 220, 255), ox - 12, oy)
        digits(d, 846, txt, 300, (255, 40, 80), ox + 12, oy)
    dcol = dict(lag=(170, 170, 180), freeze=ICE, crown=K.GOLD).get(act, R.WHITE)
    digits(d, 846, txt, 300, dcol, ox, oy)
    R.ctext(d, 866, "IF YOU PAUSE NOW:", R.POP, 38, R.DIM)
    nb = d.textbbox((0, 0), name, font=fnt)
    d.text((x0 + 2 * br + 28 - nb[0], cy - (nb[1] + nb[3]) / 2), name, font=fnt, fill=col)
    w, gap = 96, 10
    lx = (R.W - (NR * w + (NR - 1) * gap)) / 2
    for j in range(NR):
        d.rounded_rectangle([lx + j * (w + gap), 1044, lx + j * (w + gap) + w, 1068], 9,
                            fill=LADDER[j][1] if j <= i else R.TRACK)
    if boss:
        R.ctext(d, 1486, "YOU FOUND THE CROWN", R.ANTON, 64, K.GOLD)
        R.ctext(d, 1564, "Screenshot it. Comment 3.33.", R.POP, 40, R.WHITE)
    else:
        R.ctext(d, 1486, "HOLD THE SCREEN TO PAUSE", R.ANTON, 64, R.WHITE)
        R.ctext(d, 1564, "Only 1 frame has the crown. Find it.", R.POP, 40, K.GOLD)
    return im


def end_scene(tl, te, t):
    v = tl["vo"][3]
    surf, ctx = R.frame()
    K.glow(ctx, 540, 1200, 480, R.ACC, 0.14)
    R.place(ctx, 1440, 1.0, 0)
    b = R.rep(t, 0.8) * 6
    pz = S.stand([(-150, -300), (-222, -350)], [(150, -300), (222, -350)], bob=-b, look=(0, 0.1))
    L.draw_char(ctx, pz, 0.35, t)
    ctx.restore()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 200 + (1 - R.ease(te / 0.2)) * 90, "COMMENT", R.ANTON, 190, R.WHITE)
    if te > 0.22:
        k = R.ease((te - 0.22) / 0.2)
        bw = int(900 * k)
        d.rectangle([(R.W - bw) // 2, 452, (R.W + bw) // 2, 652], fill=R.ACC)
        if k > 0.6:
            R.box_text(d, 452, 200, "YOUR TIME", R.ANTON, 170, R.BG, 820)
    if te > 0.1 + v * 0.4:
        R.ctext(d, 694, "then send this to a mate", R.POP, 58, R.WHITE)
    if te > 0.1 + v * 0.75:
        R.ctext(d, 772, "Bet they can't get the crown", R.POP, 54, K.GOLD)
    if te > 0.35:
        d.rounded_rectangle([130, 1470, 950, 1554], 20, fill=R.ACC)
        R.box_text(d, 1470, 84, NEXT, R.ANTON, 60, R.BG, 760)
    return im


def draw(tl, f):
    t = f / FPS
    if f <= STOP:
        return clock_scene(f, t)
    return end_scene(tl, (f - STOP) / FPS, t)


def nframes(tl):
    return STOP + 1 + round(tl["end"] * FPS)


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * M.SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    at = {k: v / FPS for k, v in FIRST.items()}
    Tc, Tm, Ts = TARGET / FPS, MISS / FPS, STOP / FPS
    melody = [12, 15, 19, 15, 12, 10, 7, 10]
    for b in range(4):  # run: a steady pulse, two a second
        M.put(music, M.k808(M.hz(-33), 0.3), b * 0.5, 0.55)
        M.put(music, M.hat(), b * 0.5, 0.8)
        M.put(music, M.pluck(M.hz(3 + melody[b % 8])), b * 0.5, 0.45)
        M.put(music, M.hat(), b * 0.5 + 0.25, 0.5)
    for j, dt in enumerate((0.0, 0.42)):  # lag: the pulse drags and sinks
        M.put(music, M.k808(M.hz(-36 - 3 * j), 0.4), at["lag"] + dt, 0.6)
        M.put(music, M.pluck(M.hz(3 + melody[4 + j] - 5 * j)), at["lag"] + dt, 0.4)
    for j in range(4):  # catch-up: it hurries
        M.put(music, M.k808(M.hz(-33), 0.2), at["catch"] + j * 0.17, 0.6)
        M.put(music, M.pluck(M.hz(3 + melody[j])), at["catch"] + j * 0.17, 0.45)
        M.put(music, M.hat(), at["catch"] + j * 0.17, 0.7)
    M.put(sfx, M.ding(M.hz(27)), at["freeze"], 0.5)  # freeze: one cold note, then nothing
    M.put(sfx, M.impact(), at["freeze"], 0.5)
    for f in range(FIRST["creep"], FIRST["rewind"]):  # creep: a tick each time it moves
        if CLOCK[f] != CLOCK[f - 1]:
            M.put(sfx, K.blip(M.hz(8 + (CLOCK[f] - 310) // 2)) * 2.2, f / FPS, 0.9)
    M.put(music, M.riser(at["rewind"] - at["creep"]), at["creep"], 0.7)
    M.put(sfx, K.chirp(M.hz(-12), M.hz(19), 0.2) * 1.6, at["rewind"], 1.0)  # rewind: a zip backwards
    M.put(sfx, M.whoosh(0.2), at["rewind"], 0.8)
    for f in range(FIRST["sprint"], FIRST["bait"]):  # sprint: a run of notes going up
        M.put(sfx, K.blip(M.hz(10 + 2 * (f - FIRST["sprint"]))) * 2.6, f / FPS, 1.0)
        M.put(music, M.k808(M.hz(-33), 0.08), f / FPS, 0.5)
    M.put(sfx, M.impact(), 0.0, 0.6)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    M.put(sfx, M.impact(), Tc, 1.0)  # exactly 3.33
    M.put(sfx, M.ding(M.hz(15)), Tc, 0.8)
    M.put(sfx, M.sparkle(M.hz(15)), Tc + 0.05, 0.6)
    M.put(sfx, M.whoosh(0.3), Tc + 1 / FPS, 0.7)  # and it bolts
    for j in range(3):  # sad notes: too slow
        M.put(sfx, K.chirp(M.hz(-2 - 3 * j), M.hz(-7 - 3 * j), 0.22) * 1.3, Tm - 0.05 + j * 0.16, 1.0)
    M.put(sfx, M.impact(), Ts, 0.7)
    T.groove(music, Ts, total + BEAT, BEAT, gain=0.85)
    for i, st in enumerate(tl["at"]):
        M.put(vo, T.vo(OUT, i), st, 1.0)
    return T.mix_write(music, sfx, vo, f"{OUT}/ptimer3.wav")


def render():
    tl = timeline()
    nf = nframes(tl)
    T.encode(lambda f: draw(tl, f), nf, f"{OUT}/silent.mp4")
    wav = build_audio(tl, nf / FPS)
    T.mux(f"{OUT}/silent.mp4", wav, f"{OUT}/pause-333.mp4")
    print("done %.1fs" % (nf / FPS), "crown frame", TARGET, "at %.2fs" % (TARGET / FPS))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        fr = [0, 30, 70, 95, 110, 140, FIRST["rewind"] + 2, FIRST["sprint"] + 4, TARGET - 3, TARGET - 1, TARGET,
              TARGET + 1, TARGET + 6, MISS + 3, STOP + 15, STOP + 60]
        tiles = [draw(tl, f) for f in fr]
        T.sheet(tiles, f"{OUT}/sheet.png", cols=8)
        for x in (0, 110, FIRST["rewind"] + 2, TARGET):
            draw(tl, x).save(f"{OUT}/f{x}.png")
        print("frames", fr, "target", TARGET, "clock around it", CLOCK[TARGET - 8:TARGET + 4])
    elif mode == "render":
        render()
