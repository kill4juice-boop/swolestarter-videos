"""Day 1 vs Day 30 pull-up challenge (1080x1920, 30 fps, 10 s loop): layout, timeline, helpers and the character's pose at any time."""
import math
import os
import numpy as np
import skia

W, H, FPS, NF = 1080, 1920, 30, 300
YOFF = -56.0
CX = 540.0
R = 90.0                      # head radius
BAR_Y = 776.0
FLOOR_Y = 1394.0
GRIP = 150.0                  # half grip width
SHX, SHY = 0.62 * R, 0.12 * R
UP = FO = 1.25 * R
ARM_L = UP + FO
HANG_DY = math.sqrt((ARM_L * 0.985) ** 2 - (GRIP - SHX) ** 2)
HANG_SY = BAR_Y + HANG_DY - SHY
TOP_SY = BAR_Y - R - 14 + 0.875 * R
LIFT_H = HANG_SY - TOP_SY
SIT_SY = FLOOR_Y - 2.45 * R - 2
STAND_SY = FLOOR_Y - 4.25 * R

FONT_DIR = os.environ.get('FONT_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts'))
ANTON = skia.Typeface.MakeFromFile(os.path.join(FONT_DIR, 'Anton-Regular.ttf'))
POPB = skia.Typeface.MakeFromFile(os.path.join(FONT_DIR, 'Poppins-Bold.ttf'))
EMOJI = skia.Typeface.MakeFromFile('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf')
assert ANTON and POPB and EMOJI, 'missing font'

# ---------------------------------------------------------------- timeline
REP_T = [3.80]
for _k in range(1, 10):
    REP_T.append(REP_T[-1] + 0.42 - (_k - 1) * 0.15 / 8)   # accelerating reps, last top ~6.905
T_SLIP1, T_SLIP2, T_IMPACT = 1.50, 1.78, 2.05
T_ZERO = 2.15
T_CAL0, T_D30 = 2.80, 3.50
T_PAY, T_SLAM10, T_DROP, T_LAND = 7.00, 7.10, 8.20, 8.42
T_CTA_IN, T_CTA_OUT = 8.47, 9.58
T_CROUCH, T_JUMP, T_GRAB = 9.40, 9.50, 9.70


# ---------------------------------------------------------------- helpers
def C(h, a=255):
    h = h.lstrip('#')
    return skia.Color(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(max(0, min(255, a))))


def mixhex(h1, h2, u):
    u = clamp(u)
    a = [int(h1[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(h2[i:i + 2], 16) for i in (0, 2, 4)]
    return '%02X%02X%02X' % tuple(int(round(a[i] + (b[i] - a[i]) * u)) for i in range(3))


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, u):
    return a + (b - a) * u


def seg(t, t0, t1):
    return clamp((t - t0) / (t1 - t0))


def eo3(u):
    return 1 - (1 - u) ** 3


def eio(u):
    return u * u * (3 - 2 * u)


def back(u, s=1.9):
    u = clamp(u) - 1
    return u * u * ((s + 1) * u + s) + 1


def fillp(col):
    return skia.Paint(AntiAlias=True, Color=col, Style=skia.Paint.kFill_Style)


def strokep(col, w, cap=skia.Paint.kRound_Cap):
    return skia.Paint(AntiAlias=True, Color=col, Style=skia.Paint.kStroke_Style, StrokeWidth=w,
                      StrokeCap=cap, StrokeJoin=skia.Paint.kRound_Join)


def mkfont(tf, size):
    f = skia.Font(tf, size)
    f.setSubpixel(True)
    return f


def tw(tf, size, s):
    return mkfont(tf, size).measureText(s)


def text(c, s, x, y, tf, size, col, align='l'):
    f = mkfont(tf, size)
    w = f.measureText(s)
    if align == 'c':
        x -= w / 2
    elif align == 'r':
        x -= w
    c.drawString(s, x, y, f, fillp(col))
    return w


def layer_alpha(c, a):
    p = skia.Paint()
    p.setAlphaf(clamp(a))
    c.saveLayer(None, p)


SKIN, BROWN, HALO_C = 'E99A43', '8C5A2E', 'DCCAB0'
LINE_W, HALO_W = 3.2, 5.0


def sticker(c, parts, fill, line, halo=HALO_C, lw=LINE_W, hw=HALO_W):
    """parts: ('p', path) filled shape or ('s', path, width) round capsule."""
    for extra, col in ((lw + hw, halo), (lw, line), (0.0, fill)):
        if col is None:
            continue
        cc = C(col)
        for part in parts:
            if part[0] == 'p':
                if extra > 0:
                    pt = skia.Paint(AntiAlias=True, Color=cc, Style=skia.Paint.kStrokeAndFill_Style,
                                    StrokeWidth=2 * extra, StrokeJoin=skia.Paint.kRound_Join)
                else:
                    pt = fillp(cc)
                c.drawPath(part[1], pt)
            else:
                c.drawPath(part[1], strokep(cc, part[2] + 2 * extra))


def circle_path(x, y, r):
    p = skia.Path()
    p.addCircle(x, y, r)
    return p


def oval_path(x, y, rx, ry):
    p = skia.Path()
    p.addOval(skia.Rect.MakeLTRB(x - rx, y - ry, x + rx, y + ry))
    return p


def rrect_path(l, t, r, b, rad):
    p = skia.Path()
    p.addRoundRect(skia.Rect.MakeLTRB(l, t, r, b), rad, rad)
    return p


def line_path(pts):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    return p


def star_path(x, y, r_out, r_in, n=5, rot=-90):
    p = skia.Path()
    for i in range(2 * n):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + i * 180.0 / n)
        px, py = x + r * math.cos(a), y + r * math.sin(a)
        if i == 0:
            p.moveTo(px, py)
        else:
            p.lineTo(px, py)
    p.close()
    return p


def ik(sx, sy, hx, hy, bend):
    dx, dy = hx - sx, hy - sy
    d0 = math.hypot(dx, dy) or 1e-6
    ux, uy = dx / d0, dy / d0
    d = min(d0, ARM_L * 0.999)
    a = d / 2.0
    h = math.sqrt(max(UP * UP - a * a, 0.0))
    ex, ey = sx + ux * a - uy * h * bend, sy + uy * a + ux * h * bend
    return (ex, ey), (sx + ux * d, sy + uy * d)


# ---------------------------------------------------------------- bar
def day1_strain(tau):
    if tau < 0:
        return lerp(0.2, 0.7, clamp(1 + tau / 0.3))
    if tau < 0.55:
        return lerp(0.7, 1.0, eo3(tau / 0.55))
    if tau < 0.85:
        return 1.0
    if tau < 1.15:
        return lerp(1.0, 0.25, seg(tau, 0.85, 1.15))
    return 0.2


def lift30(t):
    if t < 3.56:
        return 0.0
    if t < REP_T[0]:
        return LIFT_H * eio(seg(t, 3.56, REP_T[0]))
    if t >= REP_T[-1]:
        return LIFT_H
    for i in range(9):
        if REP_T[i] <= t < REP_T[i + 1]:
            u = (t - REP_T[i]) / (REP_T[i + 1] - REP_T[i])
            return LIFT_H * (0.5 + 0.5 * math.cos(2 * math.pi * u)) ** 0.9
    return LIFT_H


def bar_state(t):
    """returns (dy, bend) of the bar; bar sags `bend` px at the centre."""
    if t < T_SLIP1 or t >= T_GRAB:
        tau = t if t < 5 else t - 10.0
        s = day1_strain(tau)
        k = 1.0 if t < 5 else 1 - math.exp(-(t - T_GRAB) * 20)
        return 1.6 * math.sin(2 * math.pi * 6 * tau) * s * k, (7 + 2.5 * math.sin(2 * math.pi * 6 * tau + 1) * s) * k
    if t < T_SLIP2:
        return 0.0, 5.0
    if t < T_D30:
        tt = t - T_SLIP2
        return 0.0, 9 * math.exp(-tt * 5) * math.cos(2 * math.pi * 7 * tt)
    if t < T_PAY:
        p = lift30(t) / LIFT_H
        return 0.0, 6 + 8 * (1 - p) ** 2
    if t < T_DROP:
        return 0.0, 5.0
    tt = t - T_DROP
    return 0.0, 8 * math.exp(-tt * 5) * math.cos(2 * math.pi * 7 * tt)


def grip_y(t):
    dy, bend = bar_state(t)
    return BAR_Y + dy + bend * (1 - (GRIP / 340.0) ** 2)


# ---------------------------------------------------------------- character state
def base_state(t):
    gy = grip_y(t)
    return dict(S=[CX, HANG_SY], rot=0.0, sq=(1.0, 1.0, 4.25 * R),
                arms=[('ik', CX - GRIP, gy, -1), ('ik', CX + GRIP, gy, 1)], on_bar=[True, True],
                legs=[(0.0, 1.0), (0.0, 1.0)], head_rot=0.0, arm_w=0.46, bump=0.0, crown=None,
                face=dict(eyes=('open', 'open'), pupil=(0.0, 0.0), pr=0.105, lid=0.0, wide=1.0,
                          brow=(-0.43, -0.33), mouth=('o', 1.0), red=0.0, blush=0.6, band_rot=0.0))


def day1_hang(tau, t_real):
    st = base_state(t_real)
    s = day1_strain(tau)
    if tau < 0:
        lift = 12 * clamp(1 + tau / 0.25)
    elif tau < 0.55:
        lift = lerp(12, 38, eo3(tau / 0.55))
    elif tau < 0.85:
        lift = 38 - 3 * math.sin(2 * math.pi * 5 * tau)
    elif tau < 1.15:
        lift = lerp(38, -3, eio(seg(tau, 0.85, 1.15)))
    else:
        lift = -3
    A = 2.6 * s if tau < 1.15 else 1.2
    dy, _ = bar_state(t_real)
    st['S'] = [CX + A * math.sin(2 * math.pi * 23 * tau) + 5 * math.sin(2 * math.pi * 1.6 * tau),
               HANG_SY - lift + 0.6 * A * math.sin(2 * math.pi * 29 * tau + 1) + dy]
    st['rot'] = 3.2 * math.sin(2 * math.pi * 1.6 * tau + 0.6)
    if tau < 1.15:
        k = 2 * math.pi * 3.4 * tau
        st['legs'] = [(10 + 16 * math.sin(k), 0.92 + 0.08 * math.cos(k)),
                      (10 + 16 * math.sin(k + math.pi), 0.92 + 0.08 * math.cos(k + math.pi))]
    else:
        k = 2 * math.pi * 5.5 * tau
        st['legs'] = [(14 + 22 * math.sin(k), 0.9 + 0.1 * math.cos(k)),
                      (14 + 22 * math.sin(k + math.pi), 0.9 + 0.1 * math.cos(k + math.pi))]
    f = st['face']
    if tau < 0.85:
        f.update(eyes=('squeeze', 'squeeze'), mouth=('grit',), brow=(-0.30, -0.45), red=0.25 + 0.6 * s, blush=0.95)
    elif tau < 1.15:
        f.update(pupil=(0.0, -0.75), mouth=('o', 0.85), red=0.5 * s, blush=0.8)
    else:
        f.update(pupil=(-0.8, -0.65), pr=0.065, wide=1.12, mouth=('o', 1.5), brow=(-0.50, -0.36), red=0.0)
        steps = sum(eo3(seg(tau, a, a + 0.05)) for a in (1.22, 1.32, 1.42))
        gy = grip_y(t_real)
        st['arms'][0] = ('ik', CX - GRIP - 2 * steps + 1.5 * math.sin(2 * math.pi * 17 * tau), gy + 7 * steps, -1)
    return st


def _one_hand_geo(t):
    tt = t - T_SLIP1
    hx, hy = CX + GRIP, grip_y(t) + 9 * seg(t, 1.69, T_SLIP2)
    phi0 = math.atan2(-(GRIP - SHX), HANG_DY)
    phi = phi0 * math.cos(2 * math.pi * 1.55 * tt) * math.exp(-1.0 * tt)
    sx, sy = hx + ARM_L * 0.99 * math.sin(phi), hy + ARM_L * 0.99 * math.cos(phi)
    rot = -math.degrees(phi) * eo3(clamp(tt / 0.14)) * 0.85
    a = math.radians(rot)
    Sx = sx - (SHX * math.cos(a) - SHY * math.sin(a))
    Sy = sy - (SHX * math.sin(a) + SHY * math.cos(a))
    return hx, hy, Sx, Sy, rot


def one_hand(t):
    st = base_state(t)
    hx, hy, Sx, Sy, rot = _one_hand_geo(t)
    tt = t - T_SLIP1
    st['S'] = [Sx, Sy]
    st['rot'] = rot
    th = 92 + 38 * math.sin(2 * math.pi * 5 * tt + 0.4)
    st['arms'] = [('fk', th, th + 55 * math.sin(2 * math.pi * 5 * tt + 1.6)), ('ik', hx, hy, 1)]
    st['on_bar'] = [False, True]
    k = 2 * math.pi * 5.5 * t
    st['legs'] = [(16 + 22 * math.sin(k), 0.92), (16 + 22 * math.sin(k + math.pi), 0.92)]
    st['face'].update(pupil=(0.75, -0.7), pr=0.06, wide=1.15, mouth=('o', 1.8), brow=(-0.52, -0.38))
    return st


def falling(t):
    st = base_state(t)
    _, _, Sx0, Sy0, rot0 = _one_hand_geo(T_SLIP2)
    u = seg(t, T_SLIP2, T_IMPACT)
    st['S'] = [lerp(Sx0, CX + 64, u), lerp(Sy0, SIT_SY, u * u)]
    st['rot'] = lerp(rot0, 0, eo3(u))
    w = 8 * math.sin(2 * math.pi * 9 * t)
    st['arms'] = [('fk', 160 + w, 172 - w), ('fk', 160 - w, 172 + w)]
    st['on_bar'] = [False, False]
    st['legs'] = [(lerp(16, 86, u), lerp(1, 0.85, u))] * 2
    st['sq'] = (1 - 0.06 * u, 1 + 0.12 * u, 0.0)
    st['face'].update(pupil=(0.0, 0.85), pr=0.06, wide=1.18, mouth=('o', 2.0), brow=(-0.54, -0.40))
    return st


def sitting(t):
    st = base_state(t)
    tt = t - T_IMPACT
    b = math.exp(-9 * tt) * math.cos(2 * math.pi * 3.3 * tt)
    st['S'] = [CX + 64, SIT_SY]
    st['sq'] = (1 + 0.22 * b, 1 - 0.30 * b, 2.45 * R)
    st['legs'] = [(86 + 5 * b, 0.85)] * 2
    st['arms'] = [('fk', 26 + 60 * b, -32 + 110 * b), ('fk', 26 + 60 * b, -32 + 110 * b)]
    st['on_bar'] = [False, False]
    st['head_rot'] = 10 * math.sin(2 * math.pi * 1.2 * tt + 0.5) * (1 - math.exp(-6 * tt))
    st['face'].update(eyes=('dizzy', 'dizzy'), mouth=('wavy',), brow=(-0.40, -0.37), blush=0.9, band_rot=7.0)
    return st


def reps(t):
    st = base_state(t)
    lift = lift30(t)
    p = lift / LIFT_H
    st['S'] = [CX, HANG_SY - lift]
    st['rot'] = 1.4 * math.sin(2 * math.pi * 0.9 * t)
    st['legs'] = [(1.5, 1.0), (1.5, 1.0)]
    st['arm_w'] = 0.60
    st['bump'] = p
    st['face'].update(lid=0.8, brow=(-0.25, -0.46), pupil=(0.0, lerp(-0.75, -0.05, p)), blush=0.5,
                      mouth=('grin', 0.75) if p > 0.72 else ('smirk',))
    return st


def _arm_angles_top():
    sx, sy = CX + SHX, TOP_SY + SHY
    (ex, ey), (hx, hy) = ik(sx, sy, CX + GRIP, BAR_Y + 4, 1)
    th1 = math.degrees(math.atan2(ex - sx, ey - sy))
    th2 = math.degrees(math.atan2(hx - ex, hy - ey))
    return th1, th2


def crown_on(dy=0.0, rot=0.0):
    return dict(dy=dy, rot=rot)


def payoff(t):
    st = base_state(t)
    tt = t - T_PAY
    e = eo3(clamp(tt / 0.3))
    st['S'] = [CX - 44 * e, TOP_SY + 10 * e]
    st['rot'] = 4 * e
    a1, a2 = _arm_angles_top()
    k = back(tt / 0.3)
    st['arms'][1] = ('fk', lerp(a1, 100, k), lerp(a2, 205, k))
    st['on_bar'] = [True, False]
    st['arm_w'] = 0.60
    st['bump'] = 1.0 + 0.3 * math.sin(2 * math.pi * 3 * tt) * math.exp(-3 * tt)
    st['legs'] = [(4.0, 1.0), (4.0, 1.0)]
    f = st['face']
    f.update(lid=0.3, brow=(-0.30, -0.47), mouth=('grin', 1.05), blush=0.7)
    if 0.56 < tt < 0.98:
        f['eyes'] = ('open', 'closed_happy')
    if tt > 0.20:
        u = seg(tt, 0.20, 0.42)
        if u < 1:
            st['crown'] = crown_on(dy=lerp(-3.6 * R, 0, u * u), rot=lerp(-25, 0, u))
        else:
            z = tt - 0.42
            st['crown'] = crown_on(dy=-0.26 * R * abs(math.sin(2 * math.pi * 3 * z)) * math.exp(-7 * z),
                                   rot=7 * math.sin(2 * math.pi * 4 * z) * math.exp(-6 * z))
    return st


def dropping(t):
    st = base_state(t)
    u = seg(t, T_DROP, T_LAND)
    st['S'] = [lerp(CX - 44, CX, u), lerp(TOP_SY + 10, STAND_SY, u * u)]
    st['rot'] = lerp(4, 0, u)
    th = lerp(165, 75, u)
    st['arms'] = [('fk', th, th + 12), ('fk', th, th + 12)]
    st['on_bar'] = [False, False]
    st['arm_w'] = 0.60
    st['bump'] = 0.3
    st['legs'] = [(3.0, 1.0), (3.0, 1.0)]
    st['sq'] = (1 - 0.05 * u, 1 + 0.10 * u, 0.0)
    st['face'].update(lid=0.2, brow=(-0.34, -0.46), mouth=('grin', 0.9), pupil=(0, 0.5))
    st['crown'] = crown_on(dy=-0.4 * R * math.sin(math.pi * u * 0.5))
    return st


def cta(t):
    st = base_state(t)
    tt = t - T_LAND
    b = math.exp(-9 * tt) * math.cos(2 * math.pi * 3.6 * tt)
    bob = -6 * abs(math.sin(2 * math.pi * 1.8 * (tt - 0.25))) if tt > 0.25 else 0.0
    st['S'] = [CX, STAND_SY + bob]
    st['sq'] = (1 + 0.14 * b, 1 - 0.20 * b, 4.25 * R)
    k = back(seg(tt, 0.05, 0.27))
    wave = 20 * math.sin(2 * math.pi * 3.4 * (tt - 0.27)) if tt > 0.27 else 0
    st['arms'] = [('ik', CX - 0.80 * R, STAND_SY + bob + 1.45 * R, 1), ('fk', lerp(75, 112, k), lerp(87, 172, k) + wave)]
    if tt < 0.10:
        st['arms'][0] = ('fk', 75, 87)
    st['on_bar'] = [False, False]
    st['arm_w'] = 0.60
    st['bump'] = 0.35
    st['legs'] = [(3.0, 1.0), (3.0, 1.0)]
    st['face'].update(lid=0.0, brow=(-0.46, -0.45), mouth=('grin', 1.15), blush=0.75)
    st['crown'] = crown_on(dy=-0.4 * R * (1 - seg(tt, 0, 0.08)) - 0.2 * R * abs(b), rot=5 * b)
    return st


def crouch(t):
    st = cta(t)
    u = eo3(seg(t, T_CROUCH, T_JUMP))
    st['S'] = [CX, STAND_SY]
    st['sq'] = (1 + 0.14 * u, 1 - 0.22 * u, 4.25 * R)
    st['arms'] = [('fk', lerp(40, 22, u), lerp(10, 30, u)), ('fk', lerp(112, 22, u), lerp(172, 30, u))]
    st['face'].update(lid=0.5, brow=(-0.28, -0.45), mouth=('o', 0.8), pupil=(0, -0.7))
    st['crown'] = crown_on(dy=0.05 * R * u)
    return st


def jumping(t):
    u = seg(t, T_JUMP, T_GRAB)
    e = eo3(u)
    tgt = day1_hang(t - 10.0, t)
    st = base_state(t)
    st['S'] = [lerp(CX, tgt['S'][0], e), lerp(STAND_SY, tgt['S'][1], e)]
    st['sq'] = (1 - 0.07 * math.sin(math.pi * u), 1 + 0.15 * math.sin(math.pi * u), 0.0)
    th = lerp(22, 155, eo3(seg(u, 0, 0.7)))
    if u < 0.78:
        st['arms'] = [('fk', th, th + 4), ('fk', th, th + 4)]
        st['on_bar'] = [False, False]
    st['legs'] = [(lerp(3, 10, e), 1.0)] * 2
    st['arm_w'] = lerp(0.60, 0.46, seg(t, T_JUMP, 9.80))
    st['face'].update(pupil=(0, -0.8), mouth=('o', 1.1), brow=(-0.34, -0.44), red=0.15 * u)
    return st


def char_state(t):
    if t < T_SLIP1:
        return day1_hang(t, t)
    if t < T_SLIP2:
        return one_hand(t)
    if t < T_IMPACT:
        return falling(t)
    if t < T_D30:
        return sitting(t)
    if t < T_PAY:
        return reps(t)
    if t < T_DROP:
        return payoff(t)
    if t < T_LAND:
        return dropping(t)
    if t < T_CROUCH:
        return cta(t)
    if t < T_JUMP:
        return crouch(t)
    if t < T_GRAB:
        return jumping(t)
    st = day1_hang(t - 10.0, t)
    z = t - T_GRAB
    st['S'][1] -= 10 * math.exp(-z * 14) * math.cos(2 * math.pi * 4 * z)
    st['arm_w'] = lerp(0.60, 0.46, seg(t, T_JUMP, 9.80))
    return st
