"""SQUAD RANKS: 'Every group chat has these 5' push-up ranks. 1080x1920, 30 fps.
usage: squad.py vo | stills | render
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
import reels2 as R
import make3 as M
import levels as L
import ranks as K
import skit as S
import kit as T

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_squad"
FPS = R.FPS
BEAT = 60 / 140
PILL = "EVERY GROUP CHAT HAS THESE 5"
# name, colour, caption line 1, caption line 2, voice line, kind, speed-lines level
SQUAD = [
    ("NPC", T.RANK_COL["NPC"], "Does 3, then:", "“My wrist's gone.”", "N P C. Does three. My wrist's gone.", "npc", 0),
    ("BRONZE", T.RANK_COL["BRONZE"], "Counts his reps like:", "1, 2, 5, 9, 10", "Bronze. One, two, five, nine, ten.", "skip", 0),
    ("GOLD", T.GOLD, "Quietly does 30.", "Says nothing.", "Gold. Does thirty. Says nothing.", "quiet", 3),
    ("DIAMOND", T.RANK_COL["DIAMOND"], "Turns every rep", "into a clap push-up", "Diamond. Claps every rep.", "clap", 5),
    ("FINAL BOSS", T.RED, "Has never once", "been seen resting", "Final boss. Never seen resting.", "boss", 7),
]
NS = len(SQUAD)
HOOK_VO = "Every group chat has these five."
END_VO = "Send this to the N P C."
SKIP = [1, 2, 5, 9, 10]
SC, XO = L.fit_for(L.L_regular, 1.0)
A = (-190, -34)
LINE_X = [170, 355, 540, 725, 910]
FLOOR, LSC = 1268, 0.52


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def make_vo():
    lens = T.make_vo(OUT, [HOOK_VO] + [s[4] for s in SQUAD] + [END_VO],
                     speeds=[1.4, 1.4, 1.45, 1.4, 1.4, 1.35, 1.35])
    hook = BEAT * math.ceil((lens[0] + 0.1) / BEAT)
    segs = [BEAT * max(5 if i == 0 else 4, math.ceil((l + 0.15) / BEAT)) for i, l in enumerate(lens[1:NS + 1])]
    segs[-1] = BEAT * max(5, math.ceil((lens[NS] + 0.4) / BEAT))
    end = BEAT * max(4, math.ceil((lens[NS + 1] + 0.45) / BEAT))     # short ending, then it loops
    json.dump(dict(hook=hook, segs=segs, end=end, vo=lens), open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % (hook + sum(segs) + end), [round(x, 2) for x in lens])


def seg_at(tl, t):
    st = np.cumsum([0] + tl["segs"][:-1])
    i = int(min(NS - 1, np.searchsorted(st, t, side="right") - 1))
    return i, t - st[i], tl["segs"][i]


# ---------- poses ----------
def pu(h, look=(1, 0.3)):
    return L.mk(A, L.from_height(A, h), (101, -16), look=look)


NPC_PER, SKIP_PER = 0.32, 0.3


def npc_pose(lt, t):
    per = NPC_PER
    if lt < 3 * per:
        return pu(R.lerp(190, 112, R.rep(lt, per)) + R.shake(t, 2)), min(3, int(lt / per + 0.5)), 0.7
    k = R.ease((lt - 3 * per) / 0.22)
    return pu(R.lerp(190, 66, k), look=(0.6, 0.9)), 3, 1.0


def skip_pose(lt):
    per = SKIP_PER
    n = min(5, int(lt / per + 0.5))
    if lt > 5 * per:
        return pu(190, look=(0.2, -0.3)), 5, 0.15
    return pu(R.lerp(190, 98, R.rep(lt, per))), n, 0.45


def lineup_pose(j, t):
    b = R.rep(t + j * 0.31, 1.1) * 5
    if j == 0:      # NPC: slumped, holding his wrist
        return S.stand([(-62, -268), (8, -214)], [(96, -268), (40, -200)], bob=6, look=(0.3, 1.0)), 1.0
    if j == 1:      # bronze: waving
        w = R.rep(t, 0.5) * 30
        return S.stand([(-96, -262), (-104, -178)], [(160, -330), (176 + w * 0.3, -430 + w * 0.2)], bob=-b), 0.35
    if j == 2:      # gold: hands on hips, calm
        return S.stand([(-150, -270), (-92, -210)], [(150, -270), (92, -210)], bob=-b, look=(0, 0.2)), 0.2
    if j == 3:      # diamond: clapping
        c = R.rep(t, 0.32) * 26
        return S.stand([(-96, -300), (-14 - c, -332)], [(96, -300), (14 + c, -332)], bob=-b), 0.15
    pz, _ = S.flex(t)   # boss
    return pz, 0.0


# ---------- scenes ----------
def lineup(ctx, t, floor, sc, glow=True):
    pzs = []
    for j in range(NS):
        col = SQUAD[j][1]
        x = LINE_X[j]
        if glow:
            K.glow(ctx, x, floor - 120, 150, col, 0.28)
        ctx.save()
        ctx.translate(x, floor)
        ctx.scale(sc, sc)
        pz, eff = lineup_pose(j, t)
        pz = dict(pz, props=())
        L.draw_char(ctx, pz, eff, t + j)
        if j == NS - 1:
            K.crown_on_head(ctx, pz)
        ctx.restore()
        pzs.append(pz)
    R.rgb(ctx, R.DIM)
    ctx.set_line_width(6)
    ctx.move_to(70, floor + 7)
    ctx.line_to(1010, floor + 7)
    ctx.stroke()
    return pzs


def scene_hook(tl, t):
    surf, ctx = R.frame()
    lineup(ctx, t, FLOOR, LSC)
    for j in range(NS):                                   # a badge over each head, pulsing in turn
        k = max(0.0, math.sin(math.pi * min(1.0, max(0.0, (t - 0.1 * j) / 0.3))))
        K.badge(ctx, LINE_X[j], FLOOR - 375, 38 * (1 + 0.25 * k), SQUAD[j][1], j == NS - 1)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 170, "EVERY GROUP CHAT", R.ANTON, 128, R.WHITE)
    d.rectangle([100, 345, 980, 530], fill=R.ACC)
    R.box_text(d, 345, 185, "HAS THESE 5", R.ANTON, 160, R.BG, 760)
    T.put_emoji(im, "\U0001F447", 540, 660, 100)
    R.ctext(d, FLOOR + 50, "Which one are your mates?", R.POP, 54, R.WHITE)
    return im


def scene_rank(tl, t):
    i, lt, D = seg_at(tl, t)
    name, col, cap1, cap2, _, kind, sp = SQUAD[i]
    boss = kind == "boss"
    surf, ctx = R.frame()
    if lt < 0.16:
        R.rgb(ctx, col, 0.22 * (1 - lt / 0.16))
        ctx.paint()
    K.glow(ctx, 540, 1230, 430 + 30 * i, col, 0.10 + 0.05 * i)
    if boss:
        K.flames(ctx, t)
    K.speed_lines(ctx, t, sp)
    jx = jy = 0.0
    if lt < 0.12 or (kind == "npc" and 3 * NPC_PER < lt < 3 * NPC_PER + 0.14):
        jx, jy = R.shake(t * 3, 8), R.shake(t * 3 + 2, 8)
    R.place(ctx, 1390 + jy, SC, XO + jx / SC)
    count, eff = "", 0.5
    if kind == "npc":
        pz, n, eff = npc_pose(lt, t)
        count = str(n)
    elif kind == "skip":
        pz, n, eff = skip_pose(lt)
        count = str(SKIP[n - 1]) if n else "0"
    elif kind == "quiet":
        pz = L.L_regular((lt * 3.0) % 1.0, 1.0)
        count, eff = str(min(30, int(31 * lt / (D * 0.92)))), 0.12
    elif kind == "clap":
        pz = L.L_clap((lt * 1.8) % 1.0, 1.0)
        count, eff = str(min(50, int(51 * lt / (D * 0.92)))), 0.2
    else:
        pz = L.L_onearm((lt * 4.2) % 1.0, 1.0)
        n = int(101 * lt / (D * 0.6))
        count, eff = ("100+" if n >= 100 else str(n)), 0.0
    L.draw_char(ctx, pz, eff, t)
    if boss:
        K.crown_on_head(ctx, pz)
    ctx.restore()
    size = 132
    f = R.fit(T._D, name, R.ANTON, size, 620)
    tw = T._D.textlength(name, font=f)
    br, cy = 52, 296
    x0 = (R.W - (2 * br + 30 + tw)) / 2
    if lt < 0.35:
        k = lt / 0.35
        ctx.new_path()
        ctx.arc(x0 + br, cy, br * (1 + 2.2 * k), 0, 2 * math.pi)
        R.rgb(ctx, col, 0.8 * (1 - k))
        ctx.set_line_width(12 * (1 - k) + 2)
        ctx.stroke()
    K.badge(ctx, x0 + br, cy, br * (1 + 0.25 * math.sin(math.pi * min(1.0, lt / 0.25))), col, boss)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    K.pill(d, 118, PILL)
    nb = d.textbbox((0, 0), name, font=f)
    d.text((x0 + 2 * br + 30 - nb[0], cy - (nb[1] + nb[3]) / 2), name, font=f, fill=col)
    R.ctext(d, 382, cap1, R.POP, 60, R.WHITE)
    R.ctext(d, 462, cap2, R.POP, 60, col)
    T.counter(d, count, 838, 300, R.WHITE)
    if kind == "skip" and lt < 5 * SKIP_PER + 0.3:             # the skipped numbers
        n = min(5, int(lt / SKIP_PER + 0.5))
        if n in (3, 4):
            T.put_emoji(im, "❓", 770, 690, 130, rot=12 * math.sin(t * 30))
    if kind == "npc" and lt > 3 * NPC_PER + 0.12:
        T.bubble(im, d, 540, 1010, "MY WRIST'S GONE", size=58, tail=(0.7, 1), emo="\U0001F62D", maxw=640)
    w, gap = 150, 12
    lx = (R.W - (NS * w + (NS - 1) * gap)) / 2
    for j in range(NS):
        on = j < i or (j == i and lt > 0.06)
        d.rounded_rectangle([lx + j * (w + gap), 872, lx + j * (w + gap) + w, 898], 9,
                            fill=SQUAD[j][1] if on else R.TRACK)
    T.ctext_e(im, d, 1446, "Send this to the NPC in your chat", R.POP, 52, R.WHITE, emo="\U0001F480")
    if i >= 1:                                             # a reason to follow, before the payoff
        T.ctext_e(im, d, 1524, "Follow for Part 2", R.POP, 44, T.GOLD, emo="\U0001F440")
    return im


def scene_end(tl, t):
    v = tl["vo"][NS + 1]
    surf, ctx = R.frame()
    if t < 0.1:
        R.rgb(ctx, (255, 255, 255), 0.2 * (1 - t / 0.1))
        ctx.paint()
    floor = FLOOR
    lineup(ctx, t, floor, LSC)
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 170 + (1 - R.ease(t / 0.18)) * 80, "SEND THIS", R.ANTON, 150, R.WHITE)
    if t > 0.18:
        k = R.ease((t - 0.18) / 0.18)
        bw = int(880 * k)
        d.rectangle([(R.W - bw) // 2, 372, (R.W + bw) // 2, 552], fill=R.ACC)
        if k > 0.6:
            R.box_text(d, 372, 180, "TO THE NPC", R.ANTON, 150, R.BG, 760)
    if t > 0.25:
        R.ctext(d, 590, "in your group chat", R.POP, 60, R.WHITE)
    f = R.F(R.ANTON, 44)
    for j in range(NS):
        nm = SQUAD[j][0] if j < NS - 1 else "BOSS"
        tw = d.textlength(nm, font=f)
        d.text((LINE_X[j] - tw / 2, floor + 26), nm, font=f, fill=SQUAD[j][1])
    by = floor - 400 - 22 * abs(math.sin(t * 7))                   # bouncing pointer at the NPC
    T.put_emoji(im, "\U0001F480", LINE_X[0], by - 10, 92)
    d.polygon([(LINE_X[0] - 26, by + 48), (LINE_X[0] + 26, by + 48), (LINE_X[0], by + 84)], fill=R.ACC)
    if t > 0.3:
        T.ctext_e(im, d, floor + 110, "Follow for Part 2", R.POP, 52, T.GOLD, emo="\U0001F440")
    return im


def draw(tl, f):
    t = f / FPS
    h, rk = tl["hook"], sum(tl["segs"])
    if t < h:
        return scene_hook(tl, t)
    if t < h + rk:
        return scene_rank(tl, t - h)
    return scene_end(tl, t - h - rk)


def nframes(tl):
    return round((tl["hook"] + sum(tl["segs"]) + tl["end"]) * FPS)


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * M.SR) + 1
    music, sfx, voice = np.zeros(n), np.zeros(n), np.zeros(n)
    hook, segs = tl["hook"], tl["segs"]
    starts = hook + np.cumsum([0] + segs[:-1])
    boss0, end0 = starts[-1], hook + sum(segs)
    T.groove(music, 0, hook, BEAT, drums=False)
    T.groove(music, hook, end0, BEAT, hot=lambda at: at >= boss0 - 1e-6)
    T.groove(music, end0, total + BEAT, BEAT, gain=0.85)
    M.put(music, M.riser(hook - 0.1), 0.1, 0.6)
    M.put(music, M.riser(segs[-2]), starts[-2], 0.7)
    at = [0.05] + [s + 0.04 for s in starts] + [end0 + 0.06]
    for i, st in enumerate(at):
        M.put(voice, T.vo(OUT, i), st, 1.0)
    M.put(sfx, M.impact(), 0.0, 0.5)
    M.put(sfx, M.whoosh(0.2), 0.03, 0.6)
    for j in range(NS):
        M.put(sfx, T.blip(M.hz(3 * j)) * 2.5, 0.08 + 0.09 * j, 1.0)
    for i, st in enumerate(starts):
        kind = SQUAD[i][5]
        M.put(sfx, M.whoosh(0.16), max(0, st - 0.1), 0.5)
        M.put(sfx, T.chirp(M.hz(-12 + 3 * i), M.hz(3 * i)), st, 1.0)
        M.put(sfx, M.ding(M.hz(-3 + 3 * i)), st + 0.02, 0.55)
        if kind == "npc":
            for r in range(3):
                M.put(sfx, T.blip(M.hz(12 + r)) * 2.5, st + NPC_PER * (r + 0.5), 1.0)
            M.put(sfx, M.impact(), st + 3 * NPC_PER + 0.05, 0.7)
            for j in range(3):
                M.put(sfx, T.chirp(M.hz(-2 - 3 * j), M.hz(-7 - 3 * j), 0.22) * 1.3, st + 3 * NPC_PER + 0.12 + j * 0.15, 1.0)
        elif kind == "skip":
            for r in range(5):
                if r in (2, 3):
                    M.put(sfx, T.chirp(M.hz(14), M.hz(2), 0.12) * 1.4, st + SKIP_PER * (r + 0.5), 1.0)
                else:
                    M.put(sfx, T.blip(M.hz(12 + r)) * 2.5, st + SKIP_PER * (r + 0.5), 1.0)
        elif kind == "clap":
            for c in range(int(segs[i] * 1.8)):
                M.put(sfx, M.clap() * 1.6, st + (c + 0.5) / 1.8, 1.0)
        else:
            cnt = 30 if kind == "quiet" else 100
            span = segs[i] * (0.92 if kind == "quiet" else 0.6)
            step = max(1, math.ceil(0.05 / (span / cnt)))
            for c in range(0, cnt, step):
                M.put(sfx, T.blip(M.hz(12 + 2 * i)), st + span * c / cnt, 1.0)
    M.put(sfx, M.impact(), hook, 0.8)
    M.put(sfx, M.impact(), boss0, 1.0)
    M.put(sfx, T.stab([M.hz(-21), M.hz(-14), M.hz(-9), M.hz(3)]), boss0, 1.0)
    M.put(sfx, M.sparkle(M.hz(15)), boss0 + 0.25, 0.7)
    M.put(sfx, M.impact(), end0, 0.6)
    M.put(sfx, M.pop(), end0 + 0.2, 0.8)
    return T.mix_write(music, sfx, voice, f"{OUT}/squad.wav")


def render():
    tl = timeline()
    nf = nframes(tl)
    T.encode(lambda f: draw(tl, f), nf, f"{OUT}/silent.mp4")
    wav = build_audio(tl, nf / FPS)
    T.mux(f"{OUT}/silent.mp4", wav, f"{OUT}/squad-ranks.mp4")
    print("done %.1fs" % (nf / FPS))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        h = tl["hook"]
        st = h + np.cumsum([0] + tl["segs"][:-1])
        ts = [0.0, h - 0.1, st[0] + 0.5, st[0] + 1.7, st[1] + 0.9, st[1] + 1.5, st[2] + 0.9, st[3] + 0.6,
              st[4] + 0.4, st[4] + 1.8, h + sum(tl["segs"]) + 0.4, h + sum(tl["segs"]) + tl["end"] - 0.1]
        tiles = [draw(tl, round(x * FPS)) for x in ts]
        T.sheet(tiles, f"{OUT}/sheet.png")
        for k in (0, 3, 9, 11):
            tiles[k].save(f"{OUT}/f{k}.png")
    elif mode == "render":
        render()
