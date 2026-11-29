"""YOUR BIRTH MONTH = YOUR WORKOUT. 1080x1920, 30 fps, gym-phonk beat, December reveal.
usage: birthmonth.py vo | stills | render
"""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.signal import butter, lfilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/out_birthmonth"
W, H, FPS, SR = 1080, 1920, 30, 44100
BPM = 140
BEAT = 60 / BPM

FONT_DIR = os.environ.get("FONT_DIR", f"{HERE}/fonts")


def font_path(name, *fallbacks):
    for p in [f"{FONT_DIR}/{name}", *fallbacks]:
        if os.path.exists(p):
            return p
    sys.exit(f"missing font {name}")


ARCH = font_path("ArchivoBlack-Regular.ttf", "/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf")
EMOJI = font_path("NotoColorEmoji.ttf", "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf")
VOICE, LANG = "am_michael", "en-us"

INK = (10, 10, 12)
CARD = (24, 24, 28)
EDGE = (52, 52, 60)
WHITE = (255, 255, 255)
GREY = (150, 150, 160)
LIME = (198, 255, 0)
RED = (255, 46, 64)
SEASON = {"w": ((126, 216, 255), "❄"), "s": ((140, 255, 138), "\U0001F338"),
          "u": ((255, 216, 74), "☀"), "a": ((255, 143, 63), "\U0001F342")}
MONTHS = [("JAN", "50 PUSH-UPS", "w"), ("FEB", "100 SQUATS", "w"), ("MAR", "2 MIN PLANK", "s"),
          ("APR", "30 BURPEES", "s"), ("MAY", "REST DAY", "s"), ("JUN", "20 PULL-UPS", "u"),
          ("JUL", "5K RUN", "u"), ("AUG", "200 JUMPING JACKS", "u"), ("SEP", "100 LUNGES", "a"),
          ("OCT", "3 MIN WALL SIT", "a"), ("NOV", "100 SIT-UPS", "a"), ("DEC", "???", "w")]
LINES = ["Your birth month is your workout today.", "No skipping.", "And December gets...",
         "Everything. Good luck.", "Comment your month, and send this to someone born in December."]

# grid
CW, CH, GX, GY = 286, 215, 21, 18
X0, Y0 = (W - (3 * CW + 2 * GX)) // 2, 466
SS = 2                                            # cards are drawn at 2x and scaled down


def cell(i):
    r, c = divmod(i, 3)
    return X0 + c * (CW + GX), Y0 + r * (CH + GY)


# ---------- small helpers ----------
_FC = {}


def F(size):
    size = int(size)
    if size not in _FC:
        _FC[size] = ImageFont.truetype(ARCH, size)
    return _FC[size]


_EC = {}


def emoji(ch, size):
    key = (ch, int(size))
    if key not in _EC:
        f = ImageFont.truetype(EMOJI, 109)
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=f, embedded_color=True)
        im = im.crop(im.getbbox())
        k = size / max(im.size)
        _EC[key] = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    return _EC[key]


def ease_out(k):
    k = min(1.0, max(0.0, k))
    return 1 - (1 - k) ** 3


def ease_io(k):
    k = min(1.0, max(0.0, k))
    return k * k * (3 - 2 * k)


def back(k):
    k = min(1.0, max(0.0, k))
    c = 1.9
    return 1 + (c + 1) * (k - 1) ** 3 + c * (k - 1) ** 2


def hsh(i, s=1.0):
    return (math.sin(i * 12.9898 + s * 78.233) * 43758.5453) % 1


def shake(t, amp):
    return amp * (math.sin(t * 91) + 0.6 * math.sin(t * 57 + 1)) / 1.6, amp * (math.sin(t * 77 + 2) + 0.6 * math.sin(t * 43)) / 1.6


def wrap_fit(d, txt, maxw, maxh, top, lines_max=2):
    words = txt.split()
    for size in range(top, 20, -2):
        f = F(size)
        lines, cur = [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if d.textlength(trial, font=f) <= maxw:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        lh = size * 1.02
        if len(lines) <= lines_max and all(d.textlength(l, font=f) <= maxw for l in lines) and lh * len(lines) <= maxh:
            return f, lines, lh
    return F(20), [txt], 21


def ctext(d, cx, y, txt, f, fill):
    bb = d.textbbox((0, 0), txt, font=f)
    d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], y - bb[1]), txt, font=f, fill=fill)


# ---------- cards ----------
_CARDS = {}


def card(i, state="normal", z=1.0):
    """state: normal | mystery | reveal. z: extra resolution for the zoom."""
    key = (i, state, z)
    if key in _CARDS:
        return _CARDS[key]
    s = SS * z
    w, h = int(CW * s), int(CH * s)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    mon, txt, sea = MONTHS[i]
    col, emo = SEASON[sea]
    bg, edge = CARD, EDGE
    if state == "mystery":
        bg, edge = (36, 10, 14), RED
    if state == "reveal":
        bg, edge = RED, (255, 160, 170)
    if i == 4:
        edge = LIME
    d.rounded_rectangle([0, 0, w - 1, h - 1], int(30 * s), fill=bg, outline=edge, width=max(2, int(4 * s)))
    pad = int(20 * s)
    lab_col = WHITE if state == "reveal" else col
    d.text((pad, pad - int(4 * s)), mon, font=F(44 * s), fill=lab_col)
    e = emoji("\U0001F480" if state == "reveal" else emo, 46 * s)
    im.alpha_composite(e, (w - pad - e.width, pad - int(2 * s)))
    body = "ALL OF THE ABOVE" if state == "reveal" else txt
    fill = WHITE
    if state == "mystery":
        fill = RED
    area_top = int(84 * s)
    if i == 4:
        area_bot = h - int(58 * s)
    else:
        area_bot = h - pad
    f, lines, lh = wrap_fit(d, body, w - 2 * pad, area_bot - area_top, int((92 if state == "mystery" else 64) * s), 3)
    y = area_top + (area_bot - area_top - lh * len(lines)) / 2
    for ln in lines:
        ctext(d, w / 2, y, ln, f, fill)
        y += lh
    if i == 4:
        ctext(d, w / 2, h - int(52 * s), "LUCKY YOU", F(26 * s), LIME)
    _CARDS[key] = im
    return im


def card_at(i, state, scale, z=1.0):
    im = card(i, state, z)
    k = scale / (SS * z)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)


# ---------- background ----------
def make_bg():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((x - W / 2) / W) ** 2 + ((y - H * 0.45) / H) ** 2)
    v = np.clip(1 - r * 1.25, 0, 1) ** 1.5
    base = np.stack([12 + 14 * v, 12 + 16 * v, 16 + 14 * v], -1)
    rng = np.random.default_rng(3)
    grains = [np.clip(base + rng.normal(0, 5, (H, W, 1)), 0, 255).astype(np.uint8) for _ in range(6)]
    return [Image.fromarray(g, "RGB") for g in grains]


BGS = None


def stripes(t):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    off = (t * 60) % 160
    for k in range(-14, 22):
        x = k * 160 + off
        d.polygon([(x, 0), (x + 50, 0), (x + 50 - 700, H), (x - 700, H)], fill=LIME + (7,))
    return im


# ---------- timeline ----------
def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(f"{HERE}/tts/kokoro.onnx", f"{HERE}/tts/voices.bin")
    lens = []
    for i, line in enumerate(LINES):
        s, sr = k.create(line, voice=VOICE, speed=1.18 if i != 4 else 1.25, lang=LANG)
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(f"{OUT}/vo_{i}.npy", s)
        lens.append(len(s) / SR)
    b = lambda n: n * BEAT
    card0 = b(1)
    stamp = b(max(8, math.ceil((0.05 + lens[0] + 0.1) / BEAT)))
    zoom = stamp + b(2)
    boom = zoom + b(max(3, math.ceil((lens[2] + 0.35) / BEAT)))
    back_ = boom + b(max(3, math.ceil((lens[3] + 0.25) / BEAT)))
    end = back_ + b(math.ceil((0.05 + lens[4] + 0.6) / BEAT))
    tl = dict(card0=card0, stamp=stamp, zoom=zoom, boom=boom, back=back_, end=end, vo=lens)
    json.dump(tl, open(f"{OUT}/timeline.json", "w"))
    print({k2: round(v, 2) for k2, v in tl.items() if k2 != "vo"}, [round(x, 2) for x in lens])


def timeline():
    return json.load(open(f"{OUT}/timeline.json"))


def card_time(tl, i):
    return tl["card0"] + i * BEAT / 2


# ---------- drawing ----------
_GLOW = {}


def title(im, t):
    """YOUR BIRTH MONTH / = YOUR WORKOUT with a slam-in."""
    k = ease_out(t / 0.16)
    sc = 1.35 - 0.35 * k
    if "t" not in _GLOW:
        lay = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        ctext(d, W / 2, 6, "YOUR BIRTH MONTH", F(84), WHITE)
        f = F(84)
        txt = "= YOUR WORKOUT"
        bb = d.textbbox((0, 0), txt, font=f)
        bw = bb[2] - bb[0] + 60
        box = [(W - bw) / 2, 122, (W + bw) / 2, 230]
        _GLOW["box"] = box
        g = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle(box, 18, fill=LIME + (200,))
        _GLOW["glow"] = g.filter(ImageFilter.GaussianBlur(26))
        d.rounded_rectangle(box, 18, fill=LIME)
        ctext(d, W / 2, 136, txt, f, INK)
        _GLOW["t"] = lay
    lay = _GLOW["t"]
    if t < 0.16:
        lay = lay.resize((int(W * sc), int(300 * sc)), Image.LANCZOS)
        a = lay.getchannel("A").point(lambda v: int(v * k))
        lay.putalpha(a)
    x, y = int((W - lay.width) / 2), int(120 + (300 - lay.height) / 2)
    gl = _GLOW["glow"]
    im.alpha_composite(gl, (0, 120))
    im.alpha_composite(lay, (x, y))


def stamp(im, lt):
    if lt < 0:
        return
    k = ease_out(lt / 0.14)
    sc = 2.2 - 1.2 * k
    if "s" not in _GLOW:
        f = F(44)
        txt = "NO SKIPPING"
        d0 = ImageDraw.Draw(Image.new("RGB", (4, 4)))
        bb = d0.textbbox((0, 0), txt, font=f)
        e = emoji("\U0001F480", 54)
        w, h = bb[2] - bb[0] + e.width + 70, 80
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        d.rounded_rectangle([0, 0, w - 1, h - 1], 14, fill=RED, outline=WHITE, width=5)
        d.text((24 - bb[0], (h - (bb[3] - bb[1])) / 2 - bb[1]), txt, font=f, fill=WHITE)
        lay.alpha_composite(e, (w - 24 - e.width, (h - e.height) // 2))
        _GLOW["s"] = lay.rotate(-4, expand=True, resample=Image.BICUBIC)
    lay = _GLOW["s"]
    if sc != 1:
        lay = lay.resize((int(lay.width * sc), int(lay.height * sc)), Image.LANCZOS)
    im.alpha_composite(lay, (int(540 - lay.width / 2), int(408 - lay.height / 2)))


def grid(im, tl, t, skip_dec=False, dec_state="mystery"):
    for i in range(12):
        if skip_dec and i == 11:
            continue
        lt = t - card_time(tl, i)
        if lt < 0:
            continue
        sc = 0.4 + 0.6 * back(lt / 0.24) if lt < 0.24 else 1.0
        st = (dec_state if i == 11 else "normal")
        if i == 11 and st == "mystery":
            pulse = 0.5 + 0.5 * math.sin(t * 10)
            g = Image.new("RGBA", (CW + 80, CH + 80), (0, 0, 0, 0))
            ImageDraw.Draw(g).rounded_rectangle([40, 40, CW + 40, CH + 40], 30, fill=RED + (int(120 + 100 * pulse),))
            g = g.filter(ImageFilter.GaussianBlur(18))
            x, y = cell(i)
            im.alpha_composite(g, (x - 40, y - 40))
        c = card_at(i, st, sc)
        x, y = cell(i)
        jx, jy = shake(t, 3) if (i == 11 and st == "mystery") else (0, 0)
        im.alpha_composite(c, (int(x + CW / 2 - c.width / 2 + jx), int(y + CH / 2 - c.height / 2 + jy)))
        if lt < 0.3:
            fl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
            ImageDraw.Draw(fl).rounded_rectangle([0, 0, CW - 1, CH - 1], 30, outline=WHITE + (int(255 * (1 - lt / 0.3)),), width=8)
            im.alpha_composite(fl, (x, y))


def cta(im, lt):
    if lt < 0:
        return
    k = back(lt / 0.28)
    if "c" not in _GLOW:
        f = F(56)
        txt = "COMMENT YOUR MONTH"
        d0 = ImageDraw.Draw(Image.new("RGB", (4, 4)))
        bb = d0.textbbox((0, 0), txt, font=f)
        e = emoji("\U0001F447", 72)
        w, h = bb[2] - bb[0] + e.width + 84, 100
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        d.rounded_rectangle([0, 0, w - 1, h - 1], 50, fill=LIME)
        d.text((34 - bb[0], (h - (bb[3] - bb[1])) / 2 - bb[1]), txt, font=f, fill=INK)
        lay.alpha_composite(e, (w - 30 - e.width, (h - e.height) // 2))
        _GLOW["c"] = lay
        sub = Image.new("RGBA", (W, 70), (0, 0, 0, 0))
        d = ImageDraw.Draw(sub)
        f2 = F(40)
        t2 = "send this to a mate born in december"
        e2 = emoji("\U0001F480", 46)
        tw = d.textlength(t2, font=f2) + 14 + e2.width
        x = (W - tw) / 2
        d.text((x, 14), t2, font=f2, fill=WHITE)
        sub.alpha_composite(e2, (int(x + tw - e2.width), 12))
        _GLOW["c2"] = sub
    lay = _GLOW["c"]
    sc = 0.5 + 0.5 * k
    l2 = lay.resize((max(1, int(lay.width * sc)), max(1, int(lay.height * sc))), Image.LANCZOS)
    im.alpha_composite(l2, (int((W - l2.width) / 2), int(1400 + (100 - l2.height) / 2)))
    if lt > 0.5:
        a = ease_out((lt - 0.5) / 0.25)
        s2 = _GLOW["c2"].copy()
        s2.putalpha(s2.getchannel("A").point(lambda v: int(v * a)))
        im.alpha_composite(s2, (0, 1512))


def draw(tl, t):
    global BGS
    if BGS is None:
        BGS = make_bg()
    im = BGS[int(t * FPS) % len(BGS)].convert("RGBA")
    im.alpha_composite(stripes(t))
    zoom, boom, back_ = tl["zoom"], tl["boom"], tl["back"]
    zooming = zoom <= t < back_ + 0.36
    title(im, t)
    stamp(im, t - tl["stamp"])
    dec_state = "reveal" if t >= boom else "mystery"
    if not zooming:
        grid(im, tl, t, dec_state=dec_state)
    else:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        grid(layer, tl, t, skip_dec=True)
        if zoom <= t < boom:
            dim = ease_io((t - zoom) / 0.35)
        elif t < back_:
            dim = 1.0
        else:
            dim = 1 - ease_io((t - back_) / 0.36)
        if dim > 0:
            layer = layer.filter(ImageFilter.GaussianBlur(10 * dim))
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * (1 - 0.7 * dim))))
        im.alpha_composite(layer)
        if dim > 0:
            shade = Image.new("RGBA", (W, H), (0, 0, 0, int(150 * dim)))
            im.alpha_composite(shade)
        # December card flies to the centre and back
        if t < back_:
            p = ease_io((t - zoom) / 0.4)
        else:
            p = 1 - ease_io((t - back_) / 0.36)
        gx, gy = cell(11)
        sx, sy = gx + CW / 2, gy + CH / 2
        cx, cy = sx + (540 - sx) * p, sy + (1000 - sy) * p
        sc = 1 + 2.4 * p
        if zoom <= t < boom:                       # it shakes harder as the reveal gets closer
            amp = 4 + 22 * ((t - zoom) / (boom - zoom)) ** 2
            jx, jy = shake(t, amp)
        elif boom <= t < boom + 0.3:
            jx, jy = shake(t * 1.7, 30 * (1 - (t - boom) / 0.3))
        else:
            jx = jy = 0
        if boom <= t < boom + 0.25:
            sc *= 1 + 0.12 * (1 - (t - boom) / 0.25)
        g = Image.new("RGBA", (int(CW * sc) + 160, int(CH * sc) + 160), (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle([80, 80, 80 + int(CW * sc), 80 + int(CH * sc)], int(30 * sc),
                                            fill=RED + (200,))
        g = g.filter(ImageFilter.GaussianBlur(30))
        im.alpha_composite(g, (int(cx - g.width / 2 + jx), int(cy - g.height / 2 + jy)))
        c = card_at(11, dec_state, sc, z=3.4)
        im.alpha_composite(c, (int(cx - c.width / 2 + jx), int(cy - c.height / 2 + jy)))
    if t >= back_:
        cta(im, t - back_)
    if boom <= t < boom + 0.18:                     # white flash on the reveal
        im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(200 * (1 - (t - boom) / 0.18)))))
    out = im.convert("RGB")
    sh = 0
    if t < 0.22:
        sh = 16 * (1 - t / 0.22)
    elif 0 <= t - tl["stamp"] < 0.2:
        sh = 10 * (1 - (t - tl["stamp"]) / 0.2)
    elif 0 <= t - boom < 0.35:
        sh = 22 * (1 - (t - boom) / 0.35)
    if sh:
        dx, dy = shake(t, sh)
        frame = Image.new("RGB", (W, H), INK)
        frame.paste(out, (int(dx), int(dy)))
        out = frame
    return out


# ---------- audio ----------
def tv(d):
    return np.arange(int(d * SR)) / SR


def put(buf, s, at, g=1.0):
    i = int(at * SR)
    if i >= len(buf) or i + len(s) <= 0:
        return
    s = s[max(0, -i):]
    i = max(0, i)
    n = min(len(s), len(buf) - i)
    buf[i:i + n] += s[:n] * g


def bp(x, lo, hi):
    b, a = butter(2, [lo / (SR / 2), hi / (SR / 2)], btype="band")
    return lfilter(b, a, x)


def hpf(x, f):
    b, a = butter(2, f / (SR / 2), btype="high")
    return lfilter(b, a, x)


def lpf(x, f):
    b, a = butter(2, f / (SR / 2), btype="low")
    return lfilter(b, a, x)


RNG = np.random.default_rng(11)


def kick():
    t = tv(0.32)
    f = 48 + 110 * np.exp(-t * 40)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)
    click = hpf(RNG.normal(0, 1, len(t)), 3000) * np.exp(-t * 300) * 0.3
    return np.tanh((s + click) * 2.2) * 0.9


def bass808(freq, dur, slide_to=None):
    t = tv(dur)
    f = np.full_like(t, freq)
    if slide_to:
        k = np.clip((t - dur * 0.6) / (dur * 0.3), 0, 1)
        f = freq * (slide_to / freq) ** k
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, t * 200) * np.exp(-t * 1.4)
    return np.tanh(s * 3.2) * 0.55


def cowbell(freq, dur=0.22):
    t = tv(dur)
    sq = np.sign(np.sin(2 * np.pi * freq * t)) + np.sign(np.sin(2 * np.pi * freq * 1.48 * t))
    s = bp(sq, freq * 0.8, freq * 3.2) * np.exp(-t * 16) * np.minimum(1, t * 800)
    return s * 0.22


def clap():
    t = tv(0.25)
    env = sum(np.exp(-np.clip(t - o, 0, None) * 140) * (t >= o) for o in (0, 0.009, 0.018)) * 0.6 + np.exp(-t * 22) * 0.5
    return bp(RNG.normal(0, 1, len(t)), 900, 5000) * env * 0.5


def snare_hit(g=1.0):
    t = tv(0.16)
    n = bp(RNG.normal(0, 1, len(t)), 1500, 8000) * np.exp(-t * 30)
    body = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 40) * 0.5
    return (n * 0.5 + body) * g * 0.6


def hat(open_=False):
    t = tv(0.2 if open_ else 0.05)
    return hpf(RNG.normal(0, 1, len(t)), 7000) * np.exp(-t * (18 if open_ else 90)) * 0.18


def pop(freq):
    t = tv(0.12)
    f = freq * (1 + 1.2 * np.exp(-t * 60))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 30) * 0.35


def whoosh(d=0.35, up=True):
    t = tv(d)
    n = RNG.normal(0, 1, len(t))
    out = np.zeros_like(n)
    seg = 512
    for i in range(0, len(n), seg):
        k = i / len(n)
        fc = 300 + 5000 * (k if up else 1 - k)
        out[i:i + seg] = bp(n[i:i + seg + 0], fc * 0.6, min(fc * 1.6, 20000))[: len(out[i:i + seg])]
    return out * np.sin(np.pi * t / d) * 0.3


def riser(d):
    t = tv(d)
    f = 200 * 2 ** (3 * t / d)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.15 + hpf(RNG.normal(0, 1, len(t)), 2000) * 0.08 * (t / d)
    return s * (t / d) ** 1.5


def boom():
    t = tv(1.6)
    f = 42 + 70 * np.exp(-t * 18)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR)
    s = np.tanh(s * 4) * np.exp(-t * 2.2) * np.minimum(1, t * 300)
    hit = lpf(RNG.normal(0, 1, len(t)), 1200) * np.exp(-t * 25) * 0.6
    return (s + hit) * 0.85


def thud():
    t = tv(0.3)
    s = np.sin(2 * np.pi * np.cumsum(70 + 80 * np.exp(-t * 30)) / SR) * np.exp(-t * 14)
    return np.tanh(s * 2.5) * 0.7 + hpf(RNG.normal(0, 1, len(t)), 1500) * np.exp(-t * 60) * 0.3


NOTE = lambda n: 523.25 * 2 ** (n / 12)
RIFF = [{0: 0, 3: 0, 6: 3, 8: 5, 10: 3, 12: 7, 14: 5},
        {0: 0, 3: 0, 6: 3, 8: 5, 10: 8, 11: 7, 12: 5, 14: 3}]
ROOTS = [65.41, 65.41, 51.91, 49.0]


def build_audio(tl, total):
    n = int(total * SR) + 1
    drums, bass, bell, sfx, vo = (np.zeros(n) for _ in range(5))
    step = BEAT / 4
    zoom, boom_t, back_ = tl["zoom"], tl["boom"], tl["back"]
    s = 0
    while s * step < total:
        at = s * step
        bar, pos = divmod(s, 16)
        drop_out = zoom - 1e-6 <= at < boom_t - 1e-6
        riff = RIFF[bar % 2]
        if pos in riff:
            put(bell, cowbell(NOTE(riff[pos])), at, 0.55 if drop_out else 1.0)
        if not drop_out:
            if pos in (0, 6, 10):
                put(drums, kick(), at)
                root = ROOTS[bar % 4]
                put(bass, bass808(root, step * (6 if pos == 0 else 4),
                                  slide_to=root * 0.75 if (pos == 10 and bar % 2) else None), at)
            if pos in (4, 12):
                put(drums, clap(), at)
            put(drums, hat(), at, 1.0 if pos % 2 == 0 else 0.55)
            if bar % 2 == 1 and pos >= 13:
                put(drums, hat(), at + step / 2, 0.6)
        s += 1
    # drumroll into the reveal
    d = boom_t - zoom
    t0 = zoom + 0.15
    while t0 < boom_t - 0.02:
        k = (t0 - zoom) / d
        put(drums, snare_hit(0.35 + 0.65 * k), t0)
        t0 += 0.16 - 0.11 * k
    put(sfx, riser(d), zoom, 1.0)
    put(sfx, whoosh(0.4, True), zoom - 0.05, 1.0)
    put(sfx, boom(), boom_t, 1.0)
    put(sfx, whoosh(0.4, False), back_ - 0.05, 0.8)
    put(sfx, thud(), 0, 1.0)
    put(sfx, thud(), tl["stamp"], 0.9)
    for i in range(12):
        put(sfx, pop(NOTE(-12 + i * 1.5)), card_time(tl, i), 1.0)
    put(sfx, pop(NOTE(12)), back_ + 0.05, 1.0)
    vo_at = [0.05, tl["stamp"] + 0.02, zoom + 0.08, boom_t + 0.12, back_ + 0.08]
    for i, st in enumerate(vo_at):
        put(vo, np.load(f"{OUT}/vo_{i}.npy"), st, 1.0)
    env = lpf(np.abs(vo), 8)
    env = np.clip(env / (env.max() + 1e-9) * 3, 0, 1)
    music = drums * 0.9 + bass * 0.9 + bell * 0.7
    mix = music * (1 - 0.5 * env) + sfx * 0.8 + vo * 1.05
    fl = int(0.2 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.1)
    mix /= np.max(np.abs(mix)) / 0.9
    out = f"{OUT}/mix.wav"
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


def render():
    tl = timeline()
    frames = round(tl["end"] * FPS)
    silent, tmp = f"{OUT}/silent.mp4", f"{OUT}/silent.tmp.mp4"
    p = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "19", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for f in range(frames):
        p.stdin.write(draw(tl, f / FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("ffmpeg failed")
    os.replace(tmp, silent)
    wav = build_audio(tl, frames / FPS)
    final = f"{OUT}/birth-month.mp4"
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
                           "-ar", "44100", "-shortest", "-movflags", "+faststart", final[:-4] + ".tmp.mp4"])
    os.replace(final[:-4] + ".tmp.mp4", final)
    print("done", final, "%.1fs" % (frames / FPS))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1]
    if mode == "vo":
        make_vo()
    elif mode == "stills":
        tl = timeline()
        times = [0.05, 0.3, card_time(tl, 5) + 0.1, tl["stamp"] + 0.3, tl["zoom"] + 0.6, tl["boom"] - 0.1,
                 tl["boom"] + 0.5, tl["back"] + 0.2, tl["back"] + 1.2, tl["end"] - 0.1]
        tiles = [draw(tl, t) for t in times]
        tw, th = 270, 480
        sheet = Image.new("RGB", (tw * 5, th * 2), (60, 60, 60))
        for k, im in enumerate(tiles):
            sheet.paste(im.resize((tw - 4, th - 4), Image.LANCZOS), ((k % 5) * tw + 2, (k // 5) * th + 2))
        sheet.save(f"{OUT}/sheet.png")
        draw(tl, tl["back"] + 1.5).save(f"{OUT}/full.png")
    elif mode == "render":
        render()
