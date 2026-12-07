"""Second ad for the Part 10 GBP 1000 giveaway (posted as a Trial Reel), built to beat the first one:
- the ad is a mini game itself: ONE single practice frame is hidden in it, then "Did you see it?" (rewatches)
- every spoken word pops up as a caption, in time with the voice (word times come from the voice's own pauses)
- a giant novelty cheque, icons for how to enter, faster cuts, a riser into the prize
- all text sits clear of Instagram's top bar, side buttons and caption
1080x1920, 30 fps.  usage: giveaway_ad2.py vo | stills | render
"""
import json, math, os, subprocess, sys, wave
import numpy as np
import cairo
from PIL import Image, ImageDraw
import reels2 as R
import make3 as M
import ranks as K
import anticheat as A
import giveaway_ad as G1

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_giveaway_ad2"))
FINAL = os.path.join(OUT, "giveaway-ad-2.mp4")
SR = M.SR
FPS = R.FPS
PI = math.pi
GOLD = K.GOLD
SUS = A.SUS
GREEN = (40, 196, 92)
RED = (255, 52, 72)
BLUE = (0, 149, 246)
PRIZE = "£1000"
LEAD = 0.05                      # a caption word shows this much before it is heard
CAP_Y = 1235                     # caption line, above Instagram's caption and clear of its buttons
# each line: what the voice says, then its caption rows; a caption word is (text, weight ~ sounds in it)
LINES = [
    ("There's a hidden frame in this video.",
     [[("THERE'S", 5), ("A", 1)], [("HIDDEN", 6), ("FRAME", 5)], [("IN", 2), ("THIS", 3), ("VIDEO", 5)]]),
    ("Did you see it?", [[("DID", 3), ("YOU", 2), ("SEE", 2), ("IT?", 2)]]),
    ("Part ten has five of them.", [[("PART", 4), ("10", 3), ("HAS", 3)], [("5", 4), ("OF", 2), ("THEM", 3)]]),
    ("Find all five, and you could win a thousand pounds!",
     [[("FIND", 4), ("ALL", 2), ("5,", 4)], [("AND", 2), ("YOU", 2), ("COULD", 4)], [("WIN", 3), (PRIZE + "!", 14)]]),
    ("Like, follow, and comment found five on part ten.",
     [[("LIKE,", 3), ("FOLLOW,", 4)], [("AND", 2), ("COMMENT", 6)], [("FOUND", 5), ("5", 4)],
      [("ON", 2), ("PART", 4), ("10", 3)]]),
    ("Tag a mate. It ends on Sunday!", [[("TAG", 3), ("A", 1), ("MATE.", 3)], [("IT", 2), ("ENDS", 4)],
                                       [("ON", 2), ("SUNDAY!", 6)]]),
]
SPEEDS = [1.1, 1.05, 1.1, 1.1, 1.12, 1.1]
SMALL = ["16+ (under-18s need a parent's OK). Ends 13 Dec, 11:59pm UK.",
         "Full terms in the Part 10 caption. Not affiliated with Instagram."]
PW, PH = 760, 697                # Part 10 shown on a screen, cropped to the clock, rank and mascot
PX, PY = (1080 - PW) // 2, 672
_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


# ---------- voice ----------
def word_times(s, rows):
    """Spread the caption words over the voiced parts of the line, so pauses at commas are skipped."""
    hop = SR // 100
    n = len(s) // hop
    rms = np.sqrt(np.mean(s[:n * hop].reshape(n, hop) ** 2, axis=1))
    on = rms > 0.07 * rms.max()
    k = 0
    while k < n:                                       # close short gaps inside words, keep real pauses
        if on[k]:
            k += 1
            continue
        j = k
        while j < n and not on[j]:
            j += 1
        if 0 < k and j < n and j - k < 7:
            on[k:j] = True
        k = j
    cum = np.concatenate([[0.0], np.cumsum(on)])
    wsum = sum(w for row in rows for _, w in row)
    acc, out = 0, []
    for row in rows:
        r = []
        for txt, w in row:
            idx = min(int(np.searchsorted(cum, acc / wsum * cum[-1], side="left")), n - 1)
            while idx < n - 1 and not on[idx]:
                idx += 1
            r.append([txt, round(idx / 100, 3)])
            acc += w
        out.append(r)
    return out


def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    lens, words = [], []
    for i, (line, rows) in enumerate(LINES):
        s, sr = k.create(line, voice=M.VOICE, speed=SPEEDS[i], lang="en-gb")
        s = resample_poly(G1._trim(s), SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(f"{OUT}/vo_{i}.npy", s)
        lens.append(len(s) / SR)
        words.append(word_times(s, rows))
    at, scenes, t = [], [], 0.0
    for i, ln in enumerate(lens):
        scenes.append(round(t, 3))
        at.append(round(t + (0.05 if i == 0 else 0.12), 3))
        t = at[-1] + ln + (0.32 if i == 0 else 0.16)  # a longer gap after line 0 holds the hidden frame
    for i in range(len(words)):
        for row in words[i]:
            for w in row:
                w[1] = round(w[1] + at[i], 3)          # absolute times
    total = math.ceil((at[-1] + lens[-1] + 1.0) * 10) / 10
    decoy = round((at[0] + lens[0] + 0.12) * FPS)
    json.dump(dict(vo=lens, at=at, scenes=scenes, total=total, words=words, decoy=decoy),
              open(f"{OUT}/timeline.json", "w"))
    print("total %.1fs" % total, [round(x, 2) for x in lens], "scenes", scenes, "decoy frame", decoy)
    for i, rows in enumerate(words):
        print(i, rows)


def wstart(tl, i, txt):
    for row in tl["words"][i]:
        for w, s0 in row:
            if w == txt:
                return s0
    raise KeyError(txt)


def scene_of(tl, t):
    s = tl["scenes"]
    for i in range(len(s) - 1, -1, -1):
        if t >= s[i]:
            return i, t - s[i]
    return 0, t


def pop_scale(age, big=1.14, rise=0.1, settle=0.1):
    if age < 0:
        return 0.0
    if age < rise:
        return big * (age / rise) ** 0.6
    if age < rise + settle:
        return big - (big - 1) * (age - rise) / settle
    return 1.0


# ---------- text ----------
def row_font(row, size, maxw):
    while size > 40:
        f = R.F(R.ANTON, size)
        w = sum(_D.textlength(x, font=f) for x, _ in row) + _D.textlength(" ", font=f) * (len(row) - 1)
        if w <= maxw:
            break
        size -= 4
    return R.F(R.ANTON, size), size


def text_at(d, cx, cy, txt, size, fill):
    size = max(8, int(size))
    f = R.F(R.ANTON, size)
    st = max(3, int(size * 0.075))
    ref = d.textbbox((0, 0), "H", font=f, stroke_width=st)
    bb = d.textbbox((0, 0), txt, font=f, stroke_width=st)
    x = cx - (bb[0] + bb[2]) / 2
    y = cy - (ref[1] + ref[3]) / 2
    d.text((x, y + size * 0.07), txt, font=f, fill=(0, 0, 0), stroke_width=st, stroke_fill=(0, 0, 0))
    d.text((x, y), txt, font=f, fill=fill, stroke_width=st, stroke_fill=R.INK)


def word_row(d, cy, row, size, tnow, progressive=True, maxw=860, hot=GOLD, cold=R.WHITE, cur=None):
    f, size = row_font(row, size, maxw)
    sp = _D.textlength(" ", font=f) * 1.3
    ws = [_D.textlength(x, font=f) for x, _ in row]
    x = 540 - (sum(ws) + sp * (len(row) - 1)) / 2
    if cur is None:
        cur = max([j for j, (_, s0) in enumerate(row) if s0 <= tnow], default=-1)
    for j, (txt, s0) in enumerate(row):
        cx = x + ws[j] / 2
        x += ws[j] + sp
        if progressive and s0 > tnow:
            continue
        age = tnow - s0
        sc = 1.0 + 0.14 * max(0.0, 1 - age / 0.14) if age >= 0 else 1.0
        text_at(d, cx, cy, txt, size * sc, hot if j == cur else cold)


def captions(d, tl, sc, t, cy):
    tnow = t + LEAD
    rows = tl["words"][sc]
    live = [r for r in rows if r[0][1] <= tnow]
    if live:
        word_row(d, cy, live[-1], 150, tnow)


def top_pill(d):
    f1, f2 = R.F(R.ANTON, 44), R.F(R.POP, 32)
    a, dot, b = PRIZE + " GIVEAWAY", "  ·  ", "@swolestarter"
    wa, wd, wb = d.textlength(a, font=f1), d.textlength(dot, font=f2), d.textlength(b, font=f2)
    w = wa + wd + wb + 70
    x0, y0, y1 = (R.W - w) / 2, 226, 296
    d.rounded_rectangle([x0, y0, x0 + w, y1], 35, fill=R.TRACK, outline=GOLD, width=3)
    mid = (y0 + y1) / 2
    x = x0 + 35
    for txt, f, col in ((a, f1, GOLD), (dot, f2, R.DIM), (b, f2, R.WHITE)):
        bb = d.textbbox((0, 0), txt, font=f)
        d.text((x - bb[0], mid - (bb[1] + bb[3]) / 2), txt, font=f, fill=col)
        x += d.textlength(txt, font=f)


def small_print(d):
    for k, line in enumerate(SMALL):
        R.ctext(d, 1402 + k * 40, line, R.POP, 28, R.DIM)


# ---------- pictures ----------
_P = {}


def part10(pf):
    """A frame of Part 10, never a hidden frame or the crown."""
    while pf in A.HIDDEN or A.HIT <= pf < A.HIT + A.HOLD:
        pf -= 1
    if pf not in _P:
        if len(_P) > 16:
            _P.clear()
        _P[pf] = A.clock_scene(pf, pf / FPS).crop((0, 470, 1080, 1460)).resize((PW, PH), Image.BILINEAR)
    return _P[pf]


_MASK = []


def screen(im, scr, border=SUS):
    if not _MASK:
        m = Image.new("L", (PW, PH), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, PW - 1, PH - 1], 34, fill=255)
        _MASK.append(m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([PX - 12, PY - 12, PX + PW + 12, PY + PH + 12], 44, fill=(30, 30, 36), outline=border, width=5)
    im.paste(scr, (PX, PY), _MASK[0])


def eyes(d, cx, cy, r, look):
    for sx in (-1, 1):
        ex = cx + sx * r * 1.12
        d.ellipse([ex - r, cy - r * 1.2, ex + r, cy + r * 1.2], fill=R.WHITE, outline=R.INK, width=7)
        px = ex + look * r * 0.42
        d.ellipse([px - r * 0.44, cy - r * 0.34, px + r * 0.44, cy + r * 0.54], fill=R.INK)
        d.ellipse([px - r * 0.06, cy - r * 0.18, px + r * 0.2, cy + r * 0.08], fill=R.WHITE)


def card(d, cx, cy, w, h, s, fill=SUS, q="?", qsize=130, tick=False):
    if s <= 0.01:
        return
    w2, h2 = w * s / 2, h * s / 2
    d.rounded_rectangle([cx - w2, cy - h2, cx + w2, cy + h2], max(2, int(20 * s)), fill=fill, outline=R.WHITE,
                        width=max(1, int(4 * s)))
    if tick:
        lw = max(2, int(w * 0.12 * s))
        d.line([(cx - w2 * 0.45, cy + h2 * 0.02), (cx - w2 * 0.1, cy + h2 * 0.3), (cx + w2 * 0.5, cy - h2 * 0.3)],
               fill=R.WHITE, width=lw, joint="curve")
        return
    f = R.F(R.ANTON, max(8, int(qsize * s)))
    bb = d.textbbox((0, 0), q, font=f)
    d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), q, font=f, fill=R.WHITE)


_CQ = []


def cheque():
    if _CQ:
        return _CQ[0]
    w, h = 840, 360
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 26, fill=(255, 250, 235, 255), outline=GOLD + (255,), width=10)
    d.rounded_rectangle([20, 20, w - 21, h - 21], 16, outline=(232, 208, 150, 255), width=3)
    d.text((44, 36), "PAY", font=R.F(R.POP, 30), fill=(130, 118, 96, 255))
    d.text((44, 70), "YOU?", font=R.F(R.ANTON, 76), fill=R.INK + (255,))
    big = R.F(R.ANTON, 196)
    bb = d.textbbox((0, 0), PRIZE, font=big, stroke_width=7)
    d.text((w - 46 - bb[2], 176 - (bb[1] + bb[3]) / 2), PRIZE, font=big, fill=(26, 160, 74, 255),
           stroke_width=7, stroke_fill=R.INK + (255,))
    d.text((44, 292), "FOR: FINDING ALL 5", font=R.F(R.POP, 26), fill=(130, 118, 96, 255))
    sig = R.F(R.POP, 30)
    sw = d.textlength("@swolestarter", font=sig)
    d.line([(w - 50 - sw - 10, 290), (w - 40, 290)], fill=(190, 176, 140, 255), width=3)
    d.text((w - 46 - sw, 294), "@swolestarter", font=sig, fill=R.INK + (255,))
    _CQ.append(im)
    return im


def paste_cheque(im, cx, cy, s, rot):
    cq = cheque()
    if s != 1.0:
        cq = cq.resize((int(cq.width * s), int(cq.height * s)), Image.BICUBIC)
    cq = cq.rotate(rot, resample=Image.BICUBIC, expand=True)
    im.paste(cq, (int(cx - cq.width / 2), int(cy - cq.height / 2)), cq)


def heart(ctx, cx, cy, s):
    ctx.new_path()
    ctx.move_to(cx, cy + 0.62 * s)
    ctx.curve_to(cx - 0.25 * s, cy + 0.4 * s, cx - 0.95 * s, cy - 0.05 * s, cx - 0.62 * s, cy - 0.5 * s)
    ctx.curve_to(cx - 0.4 * s, cy - 0.8 * s, cx - 0.05 * s, cy - 0.68 * s, cx, cy - 0.38 * s)
    ctx.curve_to(cx + 0.05 * s, cy - 0.68 * s, cx + 0.4 * s, cy - 0.8 * s, cx + 0.62 * s, cy - 0.5 * s)
    ctx.curve_to(cx + 0.95 * s, cy - 0.05 * s, cx + 0.25 * s, cy + 0.4 * s, cx, cy + 0.62 * s)
    ctx.close_path()


def icon(ctx, kind, cx, cy, r, age):
    s = pop_scale(age, big=1.18, rise=0.11, settle=0.12)
    if s <= 0.01:
        ctx.new_path(); ctx.arc(cx, cy, r, 0, 2 * PI)
        R.rgb(ctx, R.TRACK); ctx.fill()
        return
    if age < 0.4:                                       # tap ripple
        k = age / 0.4
        ctx.new_path(); ctx.arc(cx, cy, r * (1.05 + 0.6 * k), 0, 2 * PI)
        R.rgb(ctx, R.WHITE, 0.5 * (1 - k)); ctx.set_line_width(10); ctx.stroke()
    rr = r * s
    col = {"like": RED, "follow": BLUE, "comment": GOLD}[kind]
    ctx.new_path(); ctx.arc(cx, cy, rr, 0, 2 * PI)
    R.rgb(ctx, col); ctx.fill_preserve()
    R.rgb(ctx, R.WHITE); ctx.set_line_width(6 * s); ctx.stroke()
    if kind == "like":
        heart(ctx, cx, cy + rr * 0.04, rr * 0.62)
        R.rgb(ctx, R.WHITE); ctx.fill()
    elif kind == "follow":
        hx = cx - rr * 0.16
        ctx.new_path(); ctx.arc(hx, cy - rr * 0.22, rr * 0.22, 0, 2 * PI)
        R.rgb(ctx, R.WHITE); ctx.fill()
        ctx.new_path(); ctx.arc(hx, cy + rr * 0.42, rr * 0.4, PI, 2 * PI); ctx.close_path()
        ctx.fill()
        ctx.set_line_width(rr * 0.13); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        px, py, a = cx + rr * 0.44, cy - rr * 0.06, rr * 0.2
        ctx.move_to(px - a, py); ctx.line_to(px + a, py)
        ctx.move_to(px, py - a); ctx.line_to(px, py + a)
        ctx.stroke()
    else:
        G1.rrect(ctx, cx - rr * 0.62, cy - rr * 0.42, rr * 1.24, rr * 0.7, rr * 0.16)
        R.rgb(ctx, R.WHITE); ctx.fill()
        ctx.new_path()
        ctx.move_to(cx - rr * 0.32, cy + rr * 0.26); ctx.line_to(cx - rr * 0.42, cy + rr * 0.52)
        ctx.line_to(cx - rr * 0.08, cy + rr * 0.26); ctx.close_path(); ctx.fill()


def decoy():
    """The practice hidden frame: one single frame, nothing like Part 10's real ones."""
    surf, ctx = R.frame()
    R.rgb(ctx, GREEN); ctx.paint()
    ctx.new_path(); ctx.arc(540, 800, 150, 0, 2 * PI)
    R.rgb(ctx, R.WHITE); ctx.fill()
    ctx.set_line_width(36); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.move_to(468, 806); ctx.line_to(522, 862); ctx.line_to(622, 742)
    R.rgb(ctx, GREEN); ctx.stroke()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    R.ctext(d, 400, "YOU FOUND IT!", R.ANTON, 150, R.WHITE)
    R.ctext(d, 1000, "PRACTICE FRAME", R.ANTON, 124, R.INK)
    R.ctext(d, 1170, "This one doesn't count.", R.POP, 54, R.WHITE)
    R.ctext(d, 1246, "Now find the 5 in Part 10.", R.POP, 54, R.INK)
    return im


# ---------- frames ----------
def draw(tl, f):
    if f == tl["decoy"]:
        return decoy()
    t = f / FPS
    sc, ts = scene_of(tl, t)
    s1 = tl["scenes"][1]
    tq = wstart(tl, 3, PRIZE + "!") - 0.03
    surf, ctx = R.frame()
    if sc in (0, 1):
        K.glow(ctx, 540, 1000, 640, SUS, 0.2)
    elif sc == 2:
        K.glow(ctx, 540, 650, 560, SUS, 0.24)
    elif sc == 3:
        K.glow(ctx, 540, 650, 660, GOLD, 0.14 + (0.16 if t >= tq else 0.0))
        if 0 <= t - tq < 1.3:
            G1.coin_burst(ctx, t - tq, 540, 650, n=20)
        G1.mascot(ctx, t, "cheer", 1142, 0.6)
    elif sc == 4:
        K.glow(ctx, 540, 620, 600, BLUE, 0.12)
        for kind, cx, word in (("like", 220, "LIKE,"), ("follow", 540, "FOLLOW,"), ("comment", 860, "COMMENT")):
            icon(ctx, kind, cx, 600, 112, t + LEAD - wstart(tl, 4, word))
    else:
        K.glow(ctx, 540, 620, 640, GOLD, 0.2)
        G1.coin_rain(ctx, ts, n=14)
    if sc >= 2 and ts < 0.1:                           # a flash on each cut
        R.rgb(ctx, (255, 255, 255), 0.3 * (1 - ts / 0.1)); ctx.paint()
    im = R.to_pil(surf)
    d = ImageDraw.Draw(im)
    top_pill(d)
    if sc == 0:
        rows = tl["words"][0]
        tnow = t + LEAD
        allw = [w for r in rows for w in r]
        cur = max([k for k, w in enumerate(allw) if w[1] <= tnow], default=-1)
        n0 = 0
        for r, cy, size in zip(rows, (376, 496, 614), (100, 168, 100)):
            c = cur - n0 if n0 <= cur < n0 + len(r) else -2
            word_row(d, cy, r, size, tnow, progressive=False, cur=c)
            n0 += len(r)
        screen(im, part10(min(213, 142 + f)))
    elif sc == 1:
        last = min(213, 142 + round(s1 * FPS) - 1)
        scr = part10(max(60, last - int(ts * FPS * 3)))
        scr = Image.blend(scr, Image.new("RGB", scr.size, (34, 8, 60)), 0.62)
        sd = ImageDraw.Draw(scr)
        sd.rounded_rectangle([26, 26, 262, 98], 36, fill=(18, 18, 24))
        for k in range(2):                              # rewind sign
            x = 46 + k * 34
            sd.polygon([(x, 62), (x + 34, 40), (x + 34, 84)], fill=R.WHITE)
        sd.text((130, 46), "REWIND", font=R.F(R.POP, 30), fill=R.WHITE)
        screen(im, scr)
        eyes(d, 540, 818, 72, math.sin(ts * 9))
        captions(d, tl, 1, t, 1040)
        if ts > 0.55:
            d.rounded_rectangle([330, 1176, 750, 1258], 41, fill=R.ACC)
            R.box_text(d, 1176, 82, "WATCH IT AGAIN", R.ANTON, 54, R.BG, 380)
    elif sc == 2:
        d.rounded_rectangle([340, 352, 740, 468], 26, fill=R.ACC)
        R.box_text(d, 352, 116, "PART 10", R.ANTON, 96, R.BG, 380)
        t5 = wstart(tl, 2, "5") - 0.06
        for k in range(5):
            cx = 540 + (k - 2) * 174
            age = t - (t5 + k * 0.07)
            if age < 0:
                d.rounded_rectangle([cx - 75, 545, cx + 75, 765], 20, outline=R.TRACK, width=4)
            card(d, cx, 655, 150, 220, pop_scale(age))
        if t >= t5:
            R.ctext(d, 790, "HIDDEN FRAMES", R.ANTON, 80, SUS)
        captions(d, tl, 2, t, CAP_Y)
    elif sc == 3:
        tf = wstart(tl, 3, "FIND") - 0.04
        for k in range(5):
            on = t >= tf + k * 0.085
            card(d, 540 + (k - 2) * 96, 388, 78, 108, 1.0, fill=GREEN if on else SUS, qsize=70, tick=on)
        b = R.rep(t, 0.5) * 18
        hy = 1142 + (-520 - b) * 0.6
        if t < tq:
            pulse = 0.5 + 0.5 * math.sin(ts * 10)
            d.rounded_rectangle([120, hy - 350, 960, hy - 10], 26, outline=tuple(int(c * (0.5 + 0.3 * pulse)) for c in GOLD),
                                width=5)
            R.box_text(d, hy - 350, 340, "?", R.ANTON, 220, tuple(int(c * 0.6) for c in GOLD), 300)
        else:
            age = t - tq
            s = 1.0 + 0.55 * max(0.0, 1 - age / 0.13)
            paste_cheque(im, 540, hy - 170, s, 3.0 * math.cos(min(age, 0.6) * 9) * max(0.0, 1 - age / 0.6) - 2.0)
            for sx in (-1, 1):                         # hands over the cheque's bottom edge
                hx = 540 + sx * 150 * 0.6
                d.ellipse([hx - 25, hy - 25, hx + 25, hy + 25], fill=R.SKIN, outline=R.INK, width=5)
        captions(d, tl, 3, t, CAP_Y)
    elif sc == 4:
        for cx, lab in ((220, "LIKE"), (540, "FOLLOW"), (860, "COMMENT")):
            f = R.F(R.ANTON, 54)
            lw = d.textlength(lab, font=f)
            d.text((cx - lw / 2, 730), lab, font=f, fill=R.WHITE)
        tc = wstart(tl, 4, "COMMENT") + 0.1
        if t + LEAD >= tc:
            f = R.F(R.ANTON, 40)
            bb = d.textbbox((0, 0), "FOUND 5", font=f)
            d.text((860 - (bb[0] + bb[2]) / 2, 600 - 112 * 0.13 - (bb[1] + bb[3]) / 2), "FOUND 5", font=f, fill=R.INK)
        if t + LEAD >= wstart(tl, 4, "FOUND"):
            d.rounded_rectangle([150, 838, 930, 930], 46, fill=R.TRACK, outline=GOLD, width=3)
            R.box_text(d, 838, 92, 'Comment "FOUND 5" on Part 10', R.POP, 40, GOLD, 740)
        captions(d, tl, 4, t, CAP_Y)
    else:
        tt = wstart(tl, 5, "TAG") - 0.05
        s = pop_scale(t - tt)
        if s > 0.01:
            w2, h2 = 250 * s, 54 * s
            d.rounded_rectangle([540 - w2, 386 - h2, 540 + w2, 386 + h2], int(54 * s), fill=BLUE)
            text_at(d, 540, 386, "+ TAG A MATE", 70 * s, R.WHITE)
        te = wstart(tl, 5, "ENDS") - 0.05
        if t >= te:
            text_at(d, 540, 548, "ENDS SUN 13 DEC", 128 * pop_scale(t - te), R.WHITE)
        if t >= te + 0.15:
            d.rectangle([120, 640, 960, 760], fill=GOLD)
            R.box_text(d, 640, 120, "WINNER PICKED MON 14 DEC", R.ANTON, 84, R.BG, 800)
        tsun = wstart(tl, 5, "SUNDAY!")
        if t >= tsun:
            d.rounded_rectangle([170, 806, 910, 904], 30, fill=R.ACC)
            R.box_text(d, 806, 98, "PART 10 IS ON MY PAGE", R.ANTON, 68, R.BG, 700)
        captions(d, tl, 5, t, CAP_Y)
    small_print(d)
    return im


# ---------- audio ----------
def build_audio(tl, total):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    beat = 0.5
    melody = [12, 15, 19, 22, 19, 15, 12, 10]
    roots = [-33, -29, -31, -36]
    tq = wstart(tl, 3, PRIZE + "!") - 0.03
    bb = 0
    while bb * beat < total:
        at = bb * beat
        root = roots[(bb // 4) % 4]
        M.put(music, M.hat(), at, 0.7)
        M.put(music, M.hat(), at + beat / 2, 0.45)
        M.put(music, M.pluck(M.hz(root + 36 + melody[bb % 8])), at, 0.5)
        if bb % 2 == 0:
            M.put(music, M.k808(M.hz(root), beat * 1.6), at, 1.0)
        else:
            M.put(music, M.snare(), at, 0.9)
            M.put(music, M.clap(), at, 0.9)
        bb += 1
    sc = tl["scenes"]
    M.put(sfx, M.impact(), 0.0, 0.9)
    M.put(sfx, A.glitch(), tl["decoy"] / FPS, 0.9)
    M.put(sfx, K.chirp(1600, 260, 0.28), sc[1], 0.5)            # rewind
    for s in sc[2:]:
        M.put(sfx, M.whoosh(0.3), s - 0.1, 0.6)
    t5 = wstart(tl, 2, "5") - 0.06
    for k in range(5):
        M.put(sfx, M.pop(), t5 + k * 0.07, 0.6)
    tf = wstart(tl, 3, "FIND") - 0.04
    for k in range(5):
        M.put(sfx, M.ding(M.hz(12 + 2 * k)), tf + k * 0.085, 0.35)
    M.put(sfx, M.riser(1.1), tq - 1.1, 0.28)
    M.put(sfx, M.impact(), tq, 0.75)
    M.put(music, M.k808(M.hz(-36), 0.9), tq, 0.9)
    M.put(sfx, M.sparkle(M.hz(19)), tq + 0.02, 0.5)
    M.put(sfx, M.ding(M.hz(24)), tq + 0.04, 0.3)
    M.put(sfx, M.ding(M.hz(28)), tq + 0.12, 0.3)
    for k, word in enumerate(("LIKE,", "FOLLOW,", "COMMENT")):
        tw = wstart(tl, 4, word) - LEAD
        M.put(sfx, M.pop(), tw, 0.7)
        M.put(sfx, M.ding(M.hz(19 + 3 * k)), tw, 0.3)
    M.put(sfx, M.impact(), sc[5], 0.6)
    M.put(sfx, M.sparkle(M.hz(22)), wstart(tl, 5, "SUNDAY!"), 0.5)
    for i, st in enumerate(tl["at"]):
        M.put(vo, np.load(f"{OUT}/vo_{i}.npy"), st, 1.0)
    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    on = np.clip(env * 3, 0, 1)
    on = np.maximum(on, np.concatenate([on[int(0.12 * SR):], np.zeros(int(0.12 * SR))]))
    bed = music * 0.42 * (1 - 0.86 * on) + sfx * 0.55 * (1 - 0.6 * on)
    mix = bed + vo
    for i, st in enumerate(tl["at"]):
        a, b_ = int(st * SR), int((st + tl["vo"][i]) * SR)
        m = on[a:b_] > 0.5
        snr = 20 * np.log10(np.sqrt(np.mean(vo[a:b_][m] ** 2)) / (np.sqrt(np.mean(bed[a:b_][m] ** 2)) + 1e-9))
        print("line %d: voice %.1f dB over the background" % (i, snr))
    fl = int(0.2 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix /= np.max(np.abs(mix)) / 0.89
    out = f"{OUT}/ad2.wav"
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


def render():
    tl = timeline()
    frames = round(tl["total"] * FPS)
    silent, tmp = f"{OUT}/silent.mp4", f"{OUT}/silent.tmp.mp4"
    p = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{R.W}x{R.H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for f in range(frames):
        p.stdin.write(draw(tl, f).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("ffmpeg failed")
    os.replace(tmp, silent)
    total = frames / FPS
    wav = build_audio(tl, total)
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
                           "-ar", "44100", "-shortest", "-movflags", "+faststart", FINAL[:-4] + ".tmp.mp4"])
    os.replace(FINAL[:-4] + ".tmp.mp4", FINAL)
    print("done", FINAL, "%.1fs" % total)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        sc = tl["scenes"]
        tq = wstart(tl, 3, PRIZE + "!")
        fr = [0, 30, tl["decoy"], round((sc[1] + 0.7) * FPS), round((sc[2] + 1.0) * FPS),
              round((sc[3] + 0.5) * FPS), round((tq + 0.05) * FPS), round((tq + 0.5) * FPS),
              round((sc[4] + 1.6) * FPS), round((sc[5] + 0.4) * FPS), round((sc[5] + 1.5) * FPS),
              round(tl["total"] * FPS) - 1]
        if len(sys.argv) > 2:
            fr = [int(x) for x in sys.argv[2].split(",")]
        tiles = [draw(tl, f) for f in fr]
        tw, th = 270, 480
        cols = 6
        s = Image.new("RGB", (tw * cols, th * ((len(tiles) + cols - 1) // cols)), (60, 60, 60))
        for k_, im in enumerate(tiles):
            s.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k_ % cols) * tw + 2, (k_ // cols) * th + 2))
        s.save(f"{OUT}/sheet.png")
        for k_, (f, im) in enumerate(zip(fr, tiles)):
            im.save(f"{OUT}/still_{k_:02d}.png")
        print("frames", fr)
    elif mode == "render":
        render()
