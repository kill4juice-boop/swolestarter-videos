"""swolestarter / brainwashh pause-game reel (3 levels + follow end card).
Usage: python pausegame.py swolestarter|brainwashh

Pause-game reel renderer: character approaches the camera along a path and
fits a red outline on exactly one moment. Hit frames show the reward, the
frames either side show "YOU'RE SO CLOSE"."""
import math, os, subprocess, sys, wave
import numpy as np, cairo, cv2, cairosvg, io
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
EMOJI_DIR = os.environ.get("EMOJI_DIR", os.path.join(HERE, "emoji"))
FONT = os.path.join(os.environ.get("FONT_DIR", os.path.join(HERE, "fonts")), "Montserrat-Variable.ttf")
OUTDIR = os.environ.get("OUT_DIR", "out")

# ---------- levels / timing ----------
Y_H, D = 1000, 444                      # horizon, perspective constant
ZEND = 0.42
_DT = 1 / 1200
_TS = np.arange(0, 12, _DT)


class Level:
    def __init__(self, name, tag, color, keys, hit_s, hit_frame, win, near, pose, win_lines):
        self.name, self.tag, self.color = name, tag, color
        self.win, self.near, self.pose, self.win_lines = win, near, pose, win_lines
        kt, kv = zip(*keys)
        self.v = np.interp(_TS, kt, kv)
        self.X = np.cumsum(self.v) * _DT
        self.F = np.cumsum(np.minimum(1.4 + 0.45 * self.v, 4.2)) * _DT
        self.hit = hit_frame
        self.t_hit = hit_frame / FPS
        self.z0 = 1 / hit_s + np.interp(self.t_hit, _TS, self.X)
        self.n = int(np.argmax(self.z0 - self.X <= ZEND) * _DT * FPS) + 1

    def scale(self, lf):
        return 1 / max(self.z0 - np.interp(lf / FPS, _TS, self.X), 0.05)

    def speed(self, lf):
        return float(np.interp(lf / FPS, _TS, self.v))

    def phase(self, lf):
        return 2 * math.pi * (np.interp(lf / FPS, _TS, self.F) - np.interp(self.t_hit, _TS, self.F)) + self.pose * math.pi / 2

    def lean(self, lf):
        w = math.sin(2 * math.pi * (lf / FPS - self.t_hit) / 1.6 + self.pose * math.pi / 2)
        return 0.085 * w, 14 * w


def path_x(s):
    return 540 + 120 * math.cos(1.6 * s + 0.3)


def path_y(s):
    return Y_H + D * s


# ---------- helpers ----------
def hx(c, a=None):
    c = c.lstrip("#")
    t = tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return t if a is None else t + (a,)


OUT = hx("2B1A12")
LW = 7


def setc(ctx, c):
    ctx.set_source_rgba(*c) if len(c) == 4 else ctx.set_source_rgb(*c)


def poly(ctx, pts):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()


def fs(ctx, fill, out=OUT, lw=LW):
    setc(ctx, fill); ctx.fill_preserve()
    setc(ctx, out); ctx.set_line_width(lw); ctx.stroke()


def ellipse(ctx, cx, cy, rx, ry):
    ctx.save(); ctx.translate(cx, cy); ctx.scale(rx, ry)
    ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore()


def limb(ctx, pts, widths, color, out=OUT):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for pass_ in (0, 1):
        for (p, q), w in zip(zip(pts, pts[1:]), widths):
            ctx.move_to(*p); ctx.line_to(*q)
            if pass_ == 0:
                setc(ctx, out); ctx.set_line_width(w + 2 * LW)
            else:
                setc(ctx, color); ctx.set_line_width(w)
            ctx.stroke()


def lerp(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)


def smooth_curve(ctx, pts):
    ctx.move_to(*pts[0])
    for i in range(1, len(pts) - 1, 2):
        ctx.curve_to(*pts[i], *pts[i], *pts[i + 1])


# ---------- swolestarter character ----------
SK, SK_D = hx("F4923E"), hx("D9722A")


def draw_swole(ctx, ph, flex=False):
    a = 0.0 if flex else math.sin(ph)
    bob = 4 * math.sin(ph) if flex else -14 * abs(a) + 6
    # legs
    for sgn, lift in ((-1, max(0, a)), (1, max(0, -a))):
        hip = (sgn * 46, -185 + bob)
        knee = (sgn * (54 + 12 * lift), -100 - 35 * lift + bob * 0.6)
        ank = (sgn * (50 + 6 * lift), -48 - 62 * lift)
        limb(ctx, [hip, knee, ank], [66, 54], SK)
        # sock + shoe
        limb(ctx, [ank, (ank[0], ank[1] - 14)], [56], hx("FFFFFF"))
        ellipse(ctx, ank[0], ank[1] + 22, 42 + 6 * lift, 25 + 3 * lift); fs(ctx, hx("2D2F36"))
        ellipse(ctx, ank[0], ank[1] + 34, 34, 9); setc(ctx, hx("FFFFFF")); ctx.fill()
    # shorts
    b = bob
    poly(ctx, [(-98, -258 + b), (98, -258 + b), (106, -150 + b), (10, -136 + b),
               (0, -162 + b), (-10, -136 + b), (-106, -150 + b)])
    fs(ctx, hx("3C4048"))
    for sgn in (-1, 1):
        ctx.move_to(sgn * 92, -250 + b); ctx.line_to(sgn * 99, -152 + b)
        setc(ctx, hx("FFFFFF")); ctx.set_line_width(7); ctx.stroke()
    ctx.move_to(-98, -238 + b); ctx.line_to(98, -238 + b)
    setc(ctx, hx("2A2D33")); ctx.set_line_width(5); ctx.stroke()
    # neck + traps
    poly(ctx, [(-75, -400 + b), (-30, -438 + b), (30, -438 + b), (75, -400 + b), (0, -372 + b)])
    fs(ctx, SK)
    # tank top
    ctx.move_to(-60, -408 + b)
    ctx.curve_to(-66, -360 + b, -100, -345 + b, -104, -325 + b)
    ctx.line_to(-94, -250 + b); ctx.line_to(94, -250 + b); ctx.line_to(104, -325 + b)
    ctx.curve_to(100, -345 + b, 66, -360 + b, 60, -408 + b)
    ctx.line_to(36, -408 + b)
    ctx.curve_to(36, -360 + b, -36, -360 + b, -36, -408 + b)
    ctx.close_path(); fs(ctx, hx("FFFFFF"))
    for sgn in (-1, 1):   # pec lines
        ctx.move_to(sgn * 12, -330 + b); ctx.curve_to(sgn * 40, -312 + b, sgn * 70, -316 + b, sgn * 84, -332 + b)
        setc(ctx, hx("C9CCD6")); ctx.set_line_width(5); ctx.stroke()
    # arms (opposite to legs)
    for sgn, u in ((-1, (1 - a) / 2), (1, (1 + a) / 2)):
        sh = (sgn * 112, -372 + b)
        el = lerp((sgn * 152, -282), (sgn * 160, -352), u); el = (el[0], el[1] + b)
        fi = lerp((sgn * 126, -212), (sgn * 104, -428), u); fi = (fi[0], fi[1] + b)
        if flex:
            el, fi = (sgn * 190, -392 + b), (sgn * 176, -505 + b)
        limb(ctx, [sh, el, fi], [78, 58], SK)
        ctx.arc(fi[0], fi[1], 34, 0, 2 * math.pi); fs(ctx, SK)
        # bicep crease
        mx, my = lerp(sh, el, 0.55)
        ctx.move_to(mx - sgn * 14, my - 14); ctx.line_to(mx + sgn * 6, my + 6)
        setc(ctx, SK_D); ctx.set_line_width(5); ctx.stroke()
        # knuckle line
        ctx.move_to(fi[0] - 16, fi[1] - 4); ctx.line_to(fi[0] + 16, fi[1] - 4)
        setc(ctx, SK_D); ctx.set_line_width(4); ctx.stroke()
    # head
    hy = -548 + b
    for sgn in (-1, 1):
        ctx.arc(sgn * 122, hy + 8, 26, 0, 2 * math.pi); fs(ctx, SK)
    ctx.arc(0, hy, 125, 0, 2 * math.pi); fs(ctx, SK)
    # headband (clipped to head)
    ctx.save(); ctx.arc(0, hy, 125 - LW / 2, 0, 2 * math.pi); ctx.clip()
    ctx.rectangle(-140, hy - 82, 280, 40); setc(ctx, hx("FFFFFF")); ctx.fill()
    ctx.rectangle(-140, hy - 68, 280, 12); setc(ctx, hx("E53935")); ctx.fill()
    ctx.move_to(-140, hy - 82); ctx.line_to(140, hy - 82)
    ctx.move_to(-140, hy - 42); ctx.line_to(140, hy - 42)
    setc(ctx, OUT); ctx.set_line_width(5); ctx.stroke()
    ctx.restore()
    ctx.arc(0, hy, 125, 0, 2 * math.pi); setc(ctx, OUT); ctx.set_line_width(LW); ctx.stroke()
    # headband tails
    for dy, ang in ((-70, -0.5), (-58, 0.1)):
        ctx.save(); ctx.translate(118, hy + dy); ctx.rotate(ang)
        poly(ctx, [(0, -9), (52, -15), (46, 13), (0, 9)]); fs(ctx, hx("FFFFFF"), lw=5)
        ctx.restore()
    # brows
    for sgn in (-1, 1):
        ctx.move_to(sgn * 68, hy - 24); ctx.curve_to(sgn * 55, hy - 38, sgn * 30, hy - 36, sgn * 20, hy - 26)
        setc(ctx, OUT); ctx.set_line_width(10); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    # eyes
    for sgn in (-1, 1):
        ellipse(ctx, sgn * 45, hy + 12, 27, 31); fs(ctx, hx("FFFFFF"), lw=5)
        ctx.arc(sgn * 45 + 3, hy + 16, 14, 0, 2 * math.pi); setc(ctx, hx("1A1A1A")); ctx.fill()
        ctx.arc(sgn * 45 + 8, hy + 10, 5, 0, 2 * math.pi); setc(ctx, hx("FFFFFF")); ctx.fill()
    # blush
    for sgn in (-1, 1):
        ellipse(ctx, sgn * 76, hy + 56, 19, 11); setc(ctx, hx("FF6B6B", 0.55)); ctx.fill()
    # mouth
    my = hy + 62
    ctx.move_to(-40, my); ctx.curve_to(-38, my + 56, 38, my + 56, 40, my); ctx.close_path()
    fs(ctx, hx("6B1717"), lw=5)
    ctx.save(); ctx.move_to(-40, my); ctx.curve_to(-38, my + 56, 38, my + 56, 40, my); ctx.close_path(); ctx.clip()
    ctx.rectangle(-40, my, 80, 12); setc(ctx, hx("FFFFFF")); ctx.fill()
    ellipse(ctx, 0, my + 44, 22, 14); setc(ctx, hx("FF7A85")); ctx.fill()
    ctx.restore()
    ctx.move_to(-40, my); ctx.curve_to(-38, my + 56, 38, my + 56, 40, my); ctx.close_path()
    setc(ctx, OUT); ctx.set_line_width(5); ctx.stroke()


# ---------- brainwashh mascot ----------
PU, PU_D = hx("9A66F2"), hx("6E3FCC")


def brain_path(ctx, cx, cy, rx, ry, bumps=11, amp=0.055):
    n = 240
    for i in range(n + 1):
        th = 2 * math.pi * i / n
        r = 1 + amp * abs(math.sin(bumps * th / 2)) - amp * 0.5
        x, y = cx + rx * r * math.cos(th), cy + ry * r * math.sin(th)
        ctx.move_to(x, y) if i == 0 else ctx.line_to(x, y)
    ctx.close_path()


def draw_brain(ctx, ph, wave=False):
    b = -6 * abs(math.sin(ph / 2))
    # legs + shoes (behind scooter)
    for sgn in (-1, 1):
        limb(ctx, [(sgn * 32, -205 + b), (sgn * 28, -92)], [50], hx("2A2F5A"))
        ellipse(ctx, sgn * 30, -72, 36, 19); fs(ctx, hx("4A2E1C"))
    # deck
    ctx.rectangle(-70, -62, 140, 16); fs(ctx, hx("3A3D46"), lw=5)
    # shirt
    poly(ctx, [(-96, -378 + b), (96, -378 + b), (80, -200 + b), (-80, -200 + b)])
    fs(ctx, hx("F5F6FF"))
    ctx.move_to(-80, -214 + b); ctx.line_to(80, -214 + b)
    setc(ctx, hx("3B2A1A")); ctx.set_line_width(12); ctx.stroke()   # belt
    # collar
    for sgn in (-1, 1):
        poly(ctx, [(sgn * 4, -380 + b), (sgn * 46, -384 + b), (sgn * 32, -346 + b)])
        fs(ctx, hx("FFFFFF"), lw=5)
    # tie
    poly(ctx, [(-14, -378 + b), (14, -378 + b), (9, -356 + b), (-9, -356 + b)]); fs(ctx, hx("17BFAE"), lw=5)
    poly(ctx, [(-9, -356 + b), (9, -356 + b), (22, -262 + b), (0, -238 + b), (-22, -262 + b)])
    fs(ctx, hx("17BFAE"), lw=5)
    ctx.move_to(-12, -318 + b); ctx.line_to(14, -300 + b)
    ctx.move_to(-17, -282 + b); ctx.line_to(18, -262 + b)
    setc(ctx, hx("0E8C80")); ctx.set_line_width(5); ctx.stroke()
    # stethoscope
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for w, c in ((17, OUT), (9, hx("5D6577"))):
        ctx.move_to(-46, -386 + b); ctx.curve_to(-80, -350 + b, -74, -300 + b, -58, -282 + b)
        ctx.move_to(46, -386 + b); ctx.curve_to(78, -352 + b, 72, -330 + b, 60, -318 + b)
        setc(ctx, c); ctx.set_line_width(w); ctx.stroke()
    ctx.arc(-58, -272 + b, 18, 0, 2 * math.pi); fs(ctx, hx("D7DCE6"), lw=5)
    ctx.arc(-58, -272 + b, 8, 0, 2 * math.pi); setc(ctx, hx("9AA2B2")); ctx.fill()
    for dx in (-10, 10):
        ctx.arc(60 + dx, -312 + b, 7, 0, 2 * math.pi); fs(ctx, hx("D7DCE6"), lw=4)
    # arms: sleeves then purple forearms to the grips
    for sgn in (-1, 1):
        sh, el, hd = (sgn * 92, -362 + b), (sgn * 140, -320 + b), (sgn * 122, -292)
        if wave and sgn == 1:
            continue
        limb(ctx, [sh, el], [54], hx("F5F6FF"))
        limb(ctx, [el, hd], [38], PU)
    # head
    hy = -500 + b
    brain_path(ctx, 0, hy, 162, 132); fs(ctx, PU)
    ctx.save(); brain_path(ctx, 0, hy, 162, 132); ctx.clip()
    setc(ctx, PU_D); ctx.set_line_width(7); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(0, hy - 136); ctx.curve_to(-14, hy - 112, 12, hy - 96, 0, hy - 72); ctx.stroke()
    for sx, sy, k in ((-1, 0, 1), (1, 0, 1), (-1, 30, -1), (1, 30, -1)):
        x0 = sx * 40
        ctx.move_to(x0, hy - 110 + sy)
        ctx.curve_to(x0 + sx * 30, hy - 125 + sy, x0 + sx * 50, hy - 90 + sy, x0 + sx * 80, hy - 100 + sy * k * 0.3)
        ctx.stroke()
    for sx in (-1, 1):
        ctx.move_to(sx * 120, hy - 60); ctx.curve_to(sx * 138, hy - 40, sx * 128, hy - 10, sx * 146, hy + 8)
        ctx.stroke()
    ctx.restore()
    brain_path(ctx, 0, hy, 162, 132); setc(ctx, OUT); ctx.set_line_width(LW); ctx.stroke()
    # face
    for sgn in (-1, 1):
        ellipse(ctx, sgn * 50, hy + 20, 30, 34); fs(ctx, hx("FFFFFF"), lw=5)
        ctx.arc(sgn * 50 + 2, hy + 25, 15, 0, 2 * math.pi); setc(ctx, hx("1A1033")); ctx.fill()
        ctx.arc(sgn * 50 + 8, hy + 18, 5.5, 0, 2 * math.pi); setc(ctx, hx("FFFFFF")); ctx.fill()
        ctx.move_to(sgn * 74, hy - 24); ctx.curve_to(sgn * 60, hy - 36, sgn * 38, hy - 36, sgn * 26, hy - 26)
        setc(ctx, OUT); ctx.set_line_width(8); ctx.stroke()
        ellipse(ctx, sgn * 88, hy + 66, 20, 11); setc(ctx, hx("FF7FB0", 0.55)); ctx.fill()
    my = hy + 70
    ctx.move_to(-34, my); ctx.curve_to(-30, my + 40, 30, my + 40, 34, my); ctx.close_path()
    fs(ctx, hx("5A1E3C"), lw=5)
    ctx.save(); ctx.move_to(-34, my); ctx.curve_to(-30, my + 40, 30, my + 40, 34, my); ctx.close_path(); ctx.clip()
    ellipse(ctx, 0, my + 32, 18, 10); setc(ctx, hx("FF8FA3")); ctx.fill(); ctx.restore()
    # scooter: stem, wheel, handlebar, hands
    poly(ctx, [(-11, -296), (11, -296), (11, -70), (-11, -70)]); fs(ctx, hx("C9CED8"), lw=5)
    ctx.rectangle(-26, -82, 52, 20); fs(ctx, hx("9AA1AE"), lw=5)
    ctx.new_path()
    r = 20
    x0, y0, w, h = -21, -76, 42, 76
    ctx.arc(x0 + w - r, y0 + r, r, -math.pi / 2, 0); ctx.arc(x0 + w - r, y0 + h - r, r, 0, math.pi / 2)
    ctx.arc(x0 + r, y0 + h - r, r, math.pi / 2, math.pi); ctx.arc(x0 + r, y0 + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path(); fs(ctx, hx("1F2028"))
    ctx.rectangle(-8, -48, 16, 22); setc(ctx, hx("7D8494")); ctx.fill()
    limb(ctx, [(-138, -298), (138, -298)], [16], hx("2A2C33"))
    for sgn in (-1, 1):
        limb(ctx, [(sgn * 108, -298), (sgn * 150, -298)], [26], hx("15161B"))
        if wave and sgn == 1:
            continue
        ctx.arc(sgn * 122, -296, 27, 0, 2 * math.pi); fs(ctx, PU)
    if wave:   # right arm up, waving
        sh, el = (92, -362 + b), (168, -392 + b)
        hd = (196 + 18 * math.sin(ph * 2), -478 + b)
        limb(ctx, [sh, el], [54], hx("F5F6FF"))
        limb(ctx, [el, hd], [38], PU)
        ctx.arc(hd[0], hd[1], 28, 0, 2 * math.pi); fs(ctx, PU)


# ---------- backgrounds ----------
def surf_to_rgb(surf):
    a = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    return a[..., [2, 1, 0]].copy()


def path_polygon(ctx, half_w, s0=0.1, s1=3.4):
    ss = np.linspace(s0, s1, 80)
    left = [(path_x(s) - half_w * s, path_y(s)) for s in ss]
    right = [(path_x(s) + half_w * s, path_y(s)) for s in ss[::-1]]
    poly(ctx, left + right)


def blob(ctx, cx, cy, r, color):
    for dx, dy, k in ((0, 0, 1), (-0.8, 0.25, 0.75), (0.8, 0.25, 0.75), (-0.4, -0.3, 0.8), (0.45, -0.25, 0.7)):
        ctx.arc(cx + dx * r, cy + dy * r, r * k, 0, 2 * math.pi); setc(ctx, color); ctx.fill()


def park_bg():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, Y_H)
    g.add_color_stop_rgb(0, *hx("6EC3F5")); g.add_color_stop_rgb(1, *hx("D9F1FF"))
    ctx.rectangle(0, 0, W, Y_H + 5); ctx.set_source(g); ctx.fill()
    for cx, cy, r in ((170, 560, 46), (880, 660, 38), (430, 760, 30)):
        blob(ctx, cx, cy, r, hx("FFFFFF", 0.9))
    # hills
    ctx.move_to(0, Y_H)
    for x in range(0, W + 1, 20):
        ctx.line_to(x, Y_H - 70 - 40 * math.sin(x / 170) - 20 * math.sin(x / 61))
    ctx.line_to(W, Y_H); ctx.close_path(); setc(ctx, hx("A6DB86")); ctx.fill()
    # tree line
    rng = np.random.default_rng(3)
    for x in list(range(-20, 380, 46)) + list(range(700, 1120, 46)):
        y = Y_H - 20 - rng.uniform(0, 30); r = rng.uniform(34, 52)
        ctx.rectangle(x - 5, y, 10, 40); setc(ctx, hx("7A5A3A")); ctx.fill()
        blob(ctx, x, y - r * 0.5, r * 0.7, hx("4C9A3E")); blob(ctx, x - 6, y - r * 0.7, r * 0.45, hx("62B24F"))
    # grass
    g = cairo.LinearGradient(0, Y_H, 0, H)
    g.add_color_stop_rgb(0, *hx("8ED160")); g.add_color_stop_rgb(1, *hx("4FA233"))
    ctx.rectangle(0, Y_H, W, H - Y_H); ctx.set_source(g); ctx.fill()
    # grass tufts
    for _ in range(140):
        s = rng.uniform(0.15, 3.0); y = path_y(s); x = rng.uniform(0, W)
        if abs(x - path_x(s)) < 230 * s: continue
        ctx.move_to(x - 6 * s, y); ctx.line_to(x, y - 16 * s); ctx.line_to(x + 6 * s, y)
        setc(ctx, hx("3F8F2A", 0.6)); ctx.fill()
    # path
    path_polygon(ctx, 200); setc(ctx, hx("CDB991")); ctx.fill()
    path_polygon(ctx, 182); setc(ctx, hx("EADCBD")); ctx.fill()
    # pull-up bar station (left) and parallel bars (right)
    for s, side, kind in ((0.42, -1, "pull"), (0.3, 1, "dip")):
        bx, by = path_x(s) + side * 470 * s, path_y(s)
        if kind == "pull":
            for dx in (-150, 150):
                ctx.rectangle(bx + dx * s - 7 * s, by - 420 * s, 14 * s, 420 * s); setc(ctx, hx("3A3F4A")); ctx.fill()
            ctx.rectangle(bx - 158 * s, by - 420 * s, 316 * s, 12 * s); setc(ctx, hx("2E333D")); ctx.fill()
        else:
            for dy in (0, 28):
                ctx.rectangle(bx - 130 * s, by - 200 * s - dy * s, 260 * s, 10 * s); setc(ctx, hx("3A3F4A")); ctx.fill()
            for dx in (-120, 120):
                ctx.rectangle(bx + dx * s - 6 * s, by - 200 * s, 12 * s, 200 * s); setc(ctx, hx("3A3F4A")); ctx.fill()
    # rocks / bushes near path
    for s, side in ((0.7, 1), (1.3, -1), (2.0, 1)):
        bx, by = path_x(s) + side * 330 * s, path_y(s)
        blob(ctx, bx, by - 30 * s, 60 * s, hx("3E8A30"))
    return surf_to_rgb(surf)


def brain_bg():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, Y_H)
    g.add_color_stop_rgb(0, *hx("140A33")); g.add_color_stop_rgb(1, *hx("5B2AA8"))
    ctx.rectangle(0, 0, W, Y_H + 2); ctx.set_source(g); ctx.fill()
    rng = np.random.default_rng(7)
    for _ in range(90):
        ctx.arc(rng.uniform(0, W), rng.uniform(0, Y_H - 60), rng.uniform(1.2, 3), 0, 2 * math.pi)
        setc(ctx, hx("FFFFFF", rng.uniform(0.3, 0.9))); ctx.fill()
    # horizon glow
    rg = cairo.RadialGradient(540, Y_H, 10, 540, Y_H, 520)
    rg.add_color_stop_rgba(0, *hx("FF6AD5", 0.75)); rg.add_color_stop_rgba(1, *hx("FF6AD5", 0))
    ctx.rectangle(0, 0, W, Y_H); ctx.set_source(rg); ctx.fill()
    # floor
    g = cairo.LinearGradient(0, Y_H, 0, H)
    g.add_color_stop_rgb(0, *hx("2A1260")); g.add_color_stop_rgb(1, *hx("0E0624"))
    ctx.rectangle(0, Y_H, W, H - Y_H); ctx.set_source(g); ctx.fill()
    # perspective grid
    setc(ctx, hx("B86BFF", 0.55)); ctx.set_line_width(2)
    for k in range(-14, 15):
        ctx.move_to(540 + k * 8, Y_H); ctx.line_to(540 + k * 220, H + 400)
    ctx.stroke()
    s = 0.12
    while s < 3.5:
        y = path_y(s); ctx.move_to(0, y); ctx.line_to(W, y)
        ctx.set_line_width(max(1.2, 2.2 * s)); ctx.stroke(); s *= 1.28
    # glowing lane
    for hw, c in ((205, hx("3EF2FF", 0.25)), (190, hx("1A0B40", 1)), (178, hx("24105A", 1))):
        path_polygon(ctx, hw); setc(ctx, c); ctx.fill()
    for side in (-1, 1):
        ss = np.linspace(0.1, 3.4, 80)
        ctx.move_to(path_x(ss[0]) + side * 190 * ss[0], path_y(ss[0]))
        for s_ in ss[1:]:
            ctx.line_to(path_x(s_) + side * 190 * s_, path_y(s_))
        setc(ctx, hx("3EF2FF")); ctx.set_line_width(5); ctx.stroke()
    # floating question marks
    ctx.select_font_face("Montserrat", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    for x, y, sz, ang, c in ((95, 800, 90, -0.3, "3EF2FF"), (975, 780, 100, 0.25, "FF6AD5"),
                             (230, 925, 56, 0.2, "FFD84A"), (850, 930, 64, -0.2, "3EF2FF")):
        ctx.save(); ctx.translate(x, y); ctx.rotate(ang); ctx.set_font_size(sz)
        ctx.move_to(-sz * 0.3, sz * 0.35); ctx.text_path("?")
        setc(ctx, hx(c, 0.85)); ctx.fill(); ctx.restore()
    return surf_to_rgb(surf)


# ---------- text overlays ----------
_emoji_cache = {}


def emoji_img(code, size):
    key = (code, size)
    if key not in _emoji_cache:
        png = cairosvg.svg2png(url=os.path.join(EMOJI_DIR, code + ".svg"), output_width=size, output_height=size)
        _emoji_cache[key] = Image.open(io.BytesIO(png)).convert("RGBA")
    return _emoji_cache[key]


def font(size):
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_axes([900])
    return f


def text_block(lines, size, stroke=None, gap=1.12, rot=0.0, max_w=940):
    """lines: list of lists of segments (str, color) or ('emoji', code)."""
    while True:
        f = font(size); st = stroke or max(6, size // 9)
        widths = []
        for ln in lines:
            w = 0
            for seg in ln:
                if seg[0] == "emoji": w += int(size * 1.05) + 8
                else: w += f.getlength(seg[0])
            widths.append(w + 2 * st)
        if max(widths) <= max_w or size < 30: break
        size = int(size * 0.94)
    lh = int(size * gap)
    img = Image.new("RGBA", (int(max(widths)) + 40, lh * len(lines) + 2 * st + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        x = (img.width - widths[i]) / 2 + st; y = 20 + st + i * lh
        for seg in ln:
            if seg[0] == "emoji":
                e = emoji_img(seg[1], int(size * 1.0)); img.alpha_composite(e, (int(x + 4), int(y + size * 0.08)))
                x += int(size * 1.05) + 8
            else:
                d.text((x, y), seg[0], font=f, fill=seg[1], stroke_width=st, stroke_fill=(0, 0, 0, 255))
                x += f.getlength(seg[0])
    if rot:
        img = img.rotate(rot, resample=Image.BICUBIC, expand=True)
    return img


def overlay_layer(items):
    """items: list of (PIL RGBA image, cx, cy). Returns float premultiplied RGBA."""
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for im, cx, cy in items:
        canvas.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))
    a = np.asarray(canvas).astype(np.float32) / 255
    a[..., :3] *= a[..., 3:4]
    return a


def comp(frame, layer):
    if layer is None: return frame
    return frame * (1 - layer[..., 3:4]) + layer[..., :3]


# ---------- character rendering ----------
def render_char(draw_fn, x, y, s, lean):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    ctx.translate(x, y); ctx.scale(s, s); ctx.rotate(lean)
    draw_fn(ctx)
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data())
    alpha = arr[..., 3]
    r = max(2, int(round(10 * s)))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    border = cv2.dilate(alpha, k)
    rgb = arr[..., [2, 1, 0]].astype(np.float32) / 255
    return rgb, alpha.astype(np.float32)[..., None] / 255, border.astype(np.float32)[..., None] / 255


def outline_layer(border):
    m = (border[..., 0] > 0.5).astype(np.uint8) * 255
    m = cv2.GaussianBlur(cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))), (0, 0), 3)
    m = (m > 127).astype(np.uint8) * 255
    cs, _ = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    cs = [c for c in cs if cv2.contourArea(c) > 1500]
    glow = np.zeros((H, W), np.uint8); line = np.zeros((H, W), np.uint8)
    cv2.drawContours(glow, cs, -1, 255, 26, cv2.LINE_AA)
    glow = cv2.GaussianBlur(glow, (0, 0), 6)
    cv2.drawContours(line, cs, -1, 255, 11, cv2.LINE_AA)
    lay = np.zeros((H, W, 4), np.float32)
    ga = glow.astype(np.float32) / 255 * 0.45
    la = line.astype(np.float32) / 255
    red = np.array([1.0, 0.13, 0.13], np.float32)
    a = la + ga * (1 - la)
    lay[..., :3] = red * a[..., None]
    lay[..., 3] = a
    return lay


_rng_lines = np.random.default_rng(11)
SPEED_LINES = [(_rng_lines.uniform(0, 2 * math.pi), _rng_lines.uniform(560, 900), _rng_lines.uniform(140, 380),
                _rng_lines.uniform(3, 7)) for _ in range(46)]


def speed_lines(k, f):
    if k < 0.02: return None
    m = np.zeros((H, W), np.uint8)
    cx, cy = 540, Y_H
    for i, (ang, r0, ln, w) in enumerate(SPEED_LINES):
        off = ((f * 53 + i * 97) % 300)
        r = r0 + off
        p = (int(cx + math.cos(ang) * r), int(cy + math.sin(ang) * r * 1.3))
        q = (int(cx + math.cos(ang) * (r + ln)), int(cy + math.sin(ang) * (r + ln) * 1.3))
        cv2.line(m, p, q, 255, int(w), cv2.LINE_AA)
    a = m.astype(np.float32)[..., None] / 255 * 0.75 * k
    lay = np.concatenate([a, a, a, a], 2)
    return lay


def shadow_into(frame, x, y, s, rx):
    sh = np.zeros((H, W), np.uint8)
    cv2.ellipse(sh, (int(x), int(y)), (max(1, int(rx * s)), max(1, int(22 * s))), 0, 0, 360, 255, -1, cv2.LINE_AA)
    sh = cv2.GaussianBlur(sh, (0, 0), max(1, 6 * s)).astype(np.float32)[..., None] / 255 * 0.28
    return frame * (1 - sh)


# ---------- audio ----------
def make_audio(path, dur, tick_times, whoosh_env, pop_times):
    sr = 44100; n = int(sr * dur); out = np.zeros(n, np.float32)
    rng = np.random.default_rng(1)
    for i, t0 in enumerate(tick_times):
        L = int(sr * 0.05); tt = np.arange(L) / sr
        freq = 2300 if i % 2 == 0 else 1700
        click = np.sin(2 * math.pi * freq * tt) * np.exp(-tt / 0.012) + 0.4 * rng.standard_normal(L) * np.exp(-tt / 0.003)
        a = int(t0 * sr)
        if a < n: out[a:a + L] += click[: n - a] * 0.33
    env = np.interp(np.arange(n) / sr, np.arange(len(whoosh_env)) / FPS, whoosh_env)
    noise = rng.standard_normal(n).astype(np.float32)
    lp = np.convolve(noise, np.ones(40) / 40, mode="same")
    out += (lp * 3.0 * env).astype(np.float32)
    for t0 in pop_times:
        L = int(sr * 0.25); tt = np.arange(L) / sr
        f = 520 + 900 * np.exp(-tt / 0.03)
        pop = np.sin(2 * math.pi * np.cumsum(f) / sr) * np.exp(-tt / 0.07) * 0.5
        a = int(t0 * sr); out[a:a + L] += pop[: n - a]
    pcm = (np.clip(np.stack([out, out], 1), -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


# ---------- reel configs ----------
WHITE, YEL, BLACK = (255, 255, 255, 255), (255, 214, 0, 255), (20, 20, 20, 255)


def levels_for(final_cta):
    return [
        Level("LEVEL 1", "EASY", "2ECC71", [(0, 1.5), (20, 1.5)], 0.75, 72, 1, 4, +1,
              [[("Level 2 is harder…", WHITE), ("emoji", "1f440")]]),
        Level("LEVEL 2", "HARD", "FF9F1C", [(0, 2.2), (1.0, 2.2), (1.3, 3.6), (20, 3.6)], 0.85, 60, 0, 3, -1,
              [[("Now try Level 3", WHITE), ("emoji", "1f480")]]),
        Level("LEVEL 3", "IMPOSSIBLE", "FF3B3B",
              [(0, 2.4), (0.9, 2.4), (1.2, 0.25), (1.9, 0.25), (2.05, 6.0), (20, 6.0)], 0.95, 65, 0, 3, +1,
              final_cta),
    ]


CONFIGS = {
    "swolestarter": dict(
        draw=lambda ph, end=False: (lambda ctx: draw_swole(ctx, ph, flex=end)), bg=park_bg, shadow=120, end_emoji="1f4aa",
        cta=[[("DM us ", WHITE), ("“PULLUP”", YEL), (" for the", WHITE)],
             [("FREE 30-day pull-up plan", WHITE), ("emoji", "1f64f")]]),
    "brainwashh": dict(
        draw=lambda ph, end=False: (lambda ctx: draw_brain(ctx, ph, wave=end)), bg=brain_bg, shadow=80, end_emoji="1f9e0",
        cta=[[("DM us ", WHITE), ("“BRAIN”", YEL), (" for a", WHITE)],
             [("FREE puzzle pack", WHITE), ("emoji", "1f64f")]]),
}
END_FRAMES = 72


def pill(text_segs, size, fill, txt_col=WHITE, pad=(34, 14)):
    f = font(size)
    tw = sum(int(size * 1.05) + 8 if s[0] == "emoji" else f.getlength(s[0]) for s in text_segs)
    w, h = int(tw + 2 * pad[0]), int(size * 1.25 + 2 * pad[1])
    img = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, w + 8, h + 8), radius=h // 2, fill=fill, outline=(0, 0, 0, 255), width=7)
    x = 8 + pad[0]; y = 8 + pad[1] + int(size * 0.02)
    for s in text_segs:
        if s[0] == "emoji":
            img.alpha_composite(emoji_img(s[1], size), (int(x + 4), int(y + size * 0.08))); x += int(size * 1.05) + 8
        else:
            d.text((x, y), s[0], font=f, fill=txt_col); x += f.getlength(s[0])
    return img


def scaled(img, k, alpha=1.0):
    im = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS)
    if alpha < 1:
        a = np.asarray(im).copy(); a[..., 3] = (a[..., 3] * alpha).astype(np.uint8); im = Image.fromarray(a)
    return im


def build(name, preview=None):
    cfg = CONFIGS[name]
    levels = levels_for([[("YOU’RE THE 1%!", YEL), ("emoji", "1f3c6")]])
    bg = cfg["bg"]().astype(np.float32) / 255
    bg_dark = bg * 0.42
    hook = text_block([[("Only ", WHITE), ("1%", YEL), (" can pause", WHITE)], [("at the right time!", WHITE)]], 84)
    L_hook = overlay_layer([(hook, 540, 300)])
    close = text_block([[("YOU’RE SO CLOSE", WHITE), ("emoji", "1f629")]], 100, rot=-3)
    L_close = overlay_layer([(close, 540, 585)])
    tag_emoji = {"EASY": "2705", "HARD": "26a1", "IMPOSSIBLE": "1f480"}
    for i, lv in enumerate(levels):
        col = tuple(int(lv.color[j:j + 2], 16) for j in (0, 2, 4)) + (255,)
        lv.badge = overlay_layer([(pill([(f"{lv.name} · {lv.tag}", WHITE), ("emoji", tag_emoji[lv.tag])], 44, col), 540, 448)])
        lv.banner = text_block([[(lv.name, WHITE)], [(lv.tag, col), ("emoji", tag_emoji[lv.tag])]], 150, gap=1.0)
        if i < 2:
            win = text_block([[("YOU DID IT!", YEL), ("emoji", "1f525")]], 118, rot=4)
            sub = text_block(lv.win_lines, 62, rot=4)
            lv.L_win = overlay_layer([(win, 540, 570), (sub, 540, 690)])
        else:
            win = text_block(lv.win_lines, 112, rot=4)
            cta = text_block(cfg["cta"], 56, rot=4)
            lv.L_win = overlay_layer([(win, 540, 560), (cta, 540, 690)])
        x, y, s = path_x(lv.scale(lv.hit)), path_y(lv.scale(lv.hit)), lv.scale(lv.hit)
        lean, sway = lv.lean(lv.hit) if name == "brainwashh" else (0.0, 0.0)
        _, _, border = render_char(cfg["draw"](lv.phase(lv.hit)), x + sway * s, y, s, lean)
        lv.L_out = outline_layer(border)
    end_q = text_block([[("Did you beat", WHITE)], [("all 3 levels?", WHITE), ("emoji", "1f92f")]], 100)
    end_follow = pill([("FOLLOW for harder levels", BLACK), ("emoji", "1f440")], 54, YEL, txt_col=BLACK)
    end_send = text_block([[("Send this to a mate who can’t", WHITE), ("emoji", "1f602")]], 54)
    L_endq = overlay_layer([(end_q, 540, 330), (end_send, 540, 670)])

    # global timeline
    timeline = []
    for i, lv in enumerate(levels):
        timeline += [("lvl", i, lf) for lf in range(lv.n)]
    timeline += [("end", -1, k) for k in range(END_FRAMES)]

    def flash(fr, k):
        a = (0.85, 0.5, 0.2)[k] if k < 3 else 0
        return fr * (1 - a) + a if a else fr

    def frame(g):
        kind, i, lf = timeline[g]
        if kind == "lvl":
            lv = levels[i]
            s = lv.scale(lf)
            lean, sway = lv.lean(lf) if name == "brainwashh" else (0.0, 0.0)
            x, y = path_x(s) + sway * s, path_y(s)
            k = float(np.clip((lv.speed(lf) - 2.0) / 2.5, 0, 1))
            fr = comp(bg, speed_lines(k, g))
            fr = shadow_into(fr, x, y, s, cfg["shadow"])
            rgb, a, border = render_char(cfg["draw"](lv.phase(lf)), x, y, s, lean)
            fr = fr * (1 - border) + border
            fr = fr * (1 - a) + rgb
            fr = comp(fr, lv.L_out)
            fr = comp(fr, L_hook)
            d = lf - lv.hit
            if abs(d) <= lv.win:
                fr = comp(fr, lv.L_win)
            elif abs(d) <= lv.near:
                fr = comp(fr, L_close)
                fr = comp(fr, lv.badge)
            else:
                fr = comp(fr, lv.badge)
                if i > 0 and lf < 26:          # big level banner pop-in
                    t = lf / FPS
                    kk = 1.0 + 0.45 * max(0, 1 - t / 0.16) ** 2
                    al = 1.0 if lf < 20 else max(0, 1 - (lf - 20) / 6)
                    fr = comp(fr, overlay_layer([(scaled(lv.banner, kk, al), 540, 640)]))
            if i > 0: fr = flash(fr, lf)
        else:
            t = lf / FPS
            s = 0.85
            fr = shadow_into(bg_dark, 540, 1440, s, cfg["shadow"])
            rgb, a, border = render_char(cfg["draw"](2 * math.pi * t * 1.6, True), 540, 1440, s, 0.0)
            fr = fr * (1 - border) + border
            fr = fr * (1 - a) + rgb
            fr = comp(fr, L_endq)
            kk = 1.0 + 0.05 * math.sin(2 * math.pi * t * 1.5)
            if lf < 6: kk *= 0.6 + 0.4 * (lf / 6)
            fr = comp(fr, overlay_layer([(scaled(end_follow, kk), 540, 520)]))
            fr = flash(fr, lf)
        return (np.clip(fr, 0, 1) * 255 + 0.5).astype(np.uint8)

    os.makedirs(OUTDIR, exist_ok=True)
    starts = np.cumsum([0] + [lv.n for lv in levels])
    print("level starts", list(starts), "hits", [int(starts[i] + lv.hit) for i, lv in enumerate(levels)], "total", len(timeline))
    if preview is not None:
        for g in preview:
            Image.fromarray(frame(g)).save(f"{OUTDIR}/{name}_g{g:03d}.png")
        return levels, starts
    tmp = f"{OUTDIR}/{name}_video.tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
    for g in range(len(timeline)):
        p.stdin.write(frame(g).tobytes())
    p.stdin.close()
    assert p.wait() == 0
    os.replace(tmp, f"{OUTDIR}/{name}_video.mp4")
    # audio: ticks through the levels (faster while Level 3 holds back), whoosh with speed, pop at end card
    dur = len(timeline) / FPS
    lv3_start = starts[2] / FPS
    ticks = [t for t in np.arange(0, lv3_start + 1.2, 0.5)]
    ticks += list(lv3_start + 1.2 + np.cumsum([0.22, 0.19, 0.16, 0.14, 0.12, 0.1]))
    env = []
    for i, lv in enumerate(levels):
        env += [float(np.clip((lv.speed(lf) - 1.4) / 4.0, 0, 1)) * (0.5 + 0.5 * min(1, lv.scale(lf))) for lf in range(lv.n)]
    env += [0.0] * END_FRAMES
    wav = f"{OUTDIR}/{name}_audio.wav"
    make_audio(wav, dur, ticks, np.array(env), [starts[1] / FPS, starts[2] / FPS, starts[3] / FPS])
    tmp2 = f"{OUTDIR}/{name}.tmp.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{OUTDIR}/{name}_video.mp4", "-i", wav,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
                    "-movflags", "+faststart", tmp2], check=True)
    os.replace(tmp2, f"{OUTDIR}/{name}.mp4")
    return levels, starts


if __name__ == "__main__":
    name = sys.argv[1]
    pv = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else None
    build(name, pv)
