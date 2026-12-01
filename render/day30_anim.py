"""Day 1 vs Day 30 pull-up challenge: drawing (character, rig, particles, UI) and the frame function."""
import math

import numpy as np
import skia

from day30_state import *


# ---------------------------------------------------------------- character drawing
def body_matrix(st):
    m = skia.Matrix()
    sx, sy, pv = st['sq']
    m.setTranslate(st['S'][0], st['S'][1])
    m.preRotate(st['rot'])
    m.preTranslate(0, pv)
    m.preScale(sx, sy)
    m.preTranslate(0, -pv)
    return m


def char_geo(st):
    m = body_matrix(st)
    geo = dict(m=m, arms=[])
    for i, side in enumerate((-1, 1)):
        p = m.mapXY(side * SHX, SHY)
        sx, sy = p.x(), p.y()
        spec = st['arms'][i]
        if spec[0] == 'ik':
            (ex, ey), (hx, hy) = ik(sx, sy, spec[1], spec[2], spec[3])
            if st['on_bar'][i]:
                hx, hy = spec[1], spec[2]
        else:
            a1, a2 = math.radians(spec[1] - side * st['rot']), math.radians(spec[2] - side * st['rot'])
            ex, ey = sx + UP * side * math.sin(a1), sy + UP * math.cos(a1)
            hx, hy = ex + FO * side * math.sin(a2), ey + FO * math.cos(a2)
        geo['arms'].append(((sx, sy), (ex, ey), (hx, hy)))
    hp = m.mapXY(0, -0.875 * R)
    geo['head'] = (hp.x(), hp.y())
    lowest = m.mapXY(0, 4.25 * R)
    geo['feet_y'] = lowest.y()
    return geo


def draw_crown(c, dy=0.0, rot=0.0, scale=1.0):
    c.save()
    c.translate(0, -0.84 * R + dy)
    c.rotate(rot)
    c.scale(scale, scale)
    w, h = 1.06 * R, 0.66 * R
    p = skia.Path()
    p.moveTo(-w / 2, 0)
    p.lineTo(-w / 2 - 0.05 * R, -h * 0.80)
    p.lineTo(-w / 4, -h * 0.36)
    p.lineTo(0, -h)
    p.lineTo(w / 4, -h * 0.36)
    p.lineTo(w / 2 + 0.05 * R, -h * 0.80)
    p.lineTo(w / 2, 0)
    p.close()
    sticker(c, [('p', p)], 'F8C932', '9E6B12', halo='FFF3C4', hw=4)
    c.drawRect(skia.Rect.MakeLTRB(-w / 2 + 2, -0.16 * R, w / 2 - 2, -0.02 * R), fillp(C('EFA21B')))
    for x, y, col in ((-w / 2 - 0.05 * R, -h * 0.80, 'FFFFFF'), (0, -h, 'FFFFFF'), (w / 2 + 0.05 * R, -h * 0.80, 'FFFFFF')):
        c.drawCircle(x, y, 0.07 * R, fillp(C('9E6B12')))
        c.drawCircle(x, y, 0.045 * R, fillp(C(col)))
    c.drawCircle(0, -0.09 * R, 0.06 * R, fillp(C('E5452F')))
    c.drawCircle(-0.3 * R, -0.09 * R, 0.045 * R, fillp(C('3FA7E0')))
    c.drawCircle(0.3 * R, -0.09 * R, 0.045 * R, fillp(C('3FA7E0')))
    c.restore()


def draw_face(c, f, t):
    brown = C(BROWN)
    if f['red'] > 0.01:
        c.drawCircle(0, 0, R - 1, fillp(C('E23A22', 135 * f['red'])))
    # headband
    c.save()
    c.clipPath(circle_path(0, 0, R - 0.5), skia.ClipOp.kIntersect, True)
    c.rotate(f.get('band_rot', 0.0))
    c.drawRect(skia.Rect.MakeLTRB(-1.2 * R, -0.80 * R, 1.2 * R, -0.58 * R), fillp(C('ECAAA0')))
    c.drawRect(skia.Rect.MakeLTRB(-1.2 * R, -0.60 * R, 1.2 * R, -0.40 * R), fillp(C('F8F4EC')))
    c.drawLine(-1.2 * R, -0.40 * R, 1.2 * R, -0.40 * R, strokep(C('B9A58C'), 2.6))
    c.drawLine(-1.2 * R, -0.80 * R, 1.2 * R, -0.80 * R, strokep(C('C4877D'), 2.2))
    c.restore()
    # blush
    if f['blush'] > 0:
        for side in (-1, 1):
            c.drawOval(skia.Rect.MakeLTRB(side * 0.60 * R - 0.19 * R, 0.30 * R - 0.11 * R, side * 0.60 * R + 0.19 * R, 0.30 * R + 0.11 * R),
                       fillp(C('F0766C', 170 * f['blush'])))
    # eyes
    ex, ey, er = 0.31 * R, -0.02 * R, 0.27 * R * f['wide']
    for i, side in enumerate((-1, 1)):
        mode = f['eyes'][i]
        cx = side * ex
        if mode in ('open', 'dizzy'):
            c.drawCircle(cx, ey, er + 3.0, fillp(brown))
            c.drawCircle(cx, ey, er, fillp(C('FFFFFF')))
        if mode == 'open':
            px = cx - side * 0.035 * R + f['pupil'][0] * 0.115 * R
            py = ey + f['pupil'][1] * 0.115 * R
            pr = f['pr'] * R
            c.drawCircle(px, py, pr, fillp(C('1C2747')))
            c.drawCircle(px - pr * 0.35, py - pr * 0.4, pr * 0.34, fillp(C('FFFFFF')))
            lid = f['lid']
            if lid > 0.01:
                c.save()
                c.clipPath(circle_path(cx, ey, er + 0.5), skia.ClipOp.kIntersect, True)
                xo, xi = cx + side * er * 1.3, cx - side * er * 1.3
                yo, yi = ey - er * (1.0 - 0.10 * lid), ey - er * (1.0 - 0.85 * lid)
                p = line_path([(xo, ey - 2 * er), (xi, ey - 2 * er), (xi, yi), (xo, yo)])
                p.close()
                c.drawPath(p, fillp(C(SKIN)))
                c.drawLine(xi, yi, xo, yo, strokep(brown, 0.055 * R))
                c.restore()
        elif mode == 'dizzy':
            p = skia.Path()
            ph = side * t * 9
            n = 40
            for k in range(n + 1):
                th = 3.4 * math.pi * k / n
                rr = er * 0.82 * k / n
                q = (cx + rr * math.cos(th + ph), ey + rr * math.sin(th + ph))
                if k == 0:
                    p.moveTo(*q)
                else:
                    p.lineTo(*q)
            c.drawPath(p, strokep(C('1C2747'), 0.045 * R))
        elif mode == 'squeeze':
            p = line_path([(cx + side * er * 0.80, ey - er * 0.62), (cx - side * er * 0.55, ey + er * 0.02), (cx + side * er * 0.80, ey + er * 0.66)])
            c.drawPath(p, strokep(brown, 0.085 * R))
        elif mode == 'closed_happy':
            p = skia.Path()
            p.moveTo(cx - er * 0.85, ey + er * 0.25)
            p.quadTo(cx, ey - er * 0.95, cx + er * 0.85, ey + er * 0.25)
            c.drawPath(p, strokep(brown, 0.085 * R))
    # brows
    bi, bo = f['brow']
    for side in (-1, 1):
        c.drawLine(side * 0.13 * R, bi * R, side * 0.52 * R, bo * R, strokep(brown, 0.09 * R))
    # mouth
    m = f['mouth']
    if m[0] == 'o':
        s = m[1]
        rx, ry = 0.105 * R * (0.8 + 0.2 * s), 0.135 * R * s
        my = 0.47 * R + 0.03 * R * s
        c.drawOval(skia.Rect.MakeLTRB(-rx - 3, my - ry - 3, rx + 3, my + ry + 3), fillp(brown))
        c.drawOval(skia.Rect.MakeLTRB(-rx, my - ry, rx, my + ry), fillp(C('7A1F22')))
        c.save()
        c.clipPath(oval_path(0, my, rx, ry), skia.ClipOp.kIntersect, True)
        c.drawOval(skia.Rect.MakeLTRB(-rx * 0.8, my + ry * 0.25, rx * 0.8, my + ry * 1.5), fillp(C('F0837E')))
        c.restore()
    elif m[0] == 'grit':
        l, tp, r_, b = -0.30 * R, 0.36 * R, 0.30 * R, 0.60 * R
        p = rrect_path(l, tp, r_, b, 0.08 * R)
        c.drawPath(p, skia.Paint(AntiAlias=True, Color=brown, Style=skia.Paint.kStrokeAndFill_Style, StrokeWidth=6.4))
        c.drawPath(p, fillp(C('FFFFFF')))
        for x in (-0.15 * R, 0, 0.15 * R):
            c.drawLine(x, tp + 1, x, b - 1, strokep(brown, 2.6))
        c.drawLine(l + 2, (tp + b) / 2, r_ - 2, (tp + b) / 2, strokep(brown, 2.6))
    elif m[0] == 'smirk':
        p = skia.Path()
        p.moveTo(-0.17 * R, 0.43 * R)
        p.quadTo(0.03 * R, 0.57 * R, 0.22 * R, 0.37 * R)
        c.drawPath(p, strokep(brown, 0.07 * R))
    elif m[0] == 'grin':
        s = m[1]
        w, h, y0 = 0.27 * R * (0.75 + 0.25 * s), 0.36 * R * s, 0.33 * R
        p = skia.Path()
        p.moveTo(-w, y0)
        p.lineTo(w, y0)
        p.cubicTo(w, y0 + h * 1.25, -w, y0 + h * 1.25, -w, y0)
        p.close()
        c.drawPath(p, skia.Paint(AntiAlias=True, Color=brown, Style=skia.Paint.kStrokeAndFill_Style, StrokeWidth=6.4, StrokeJoin=skia.Paint.kRound_Join))
        c.drawPath(p, fillp(C('7A1F22')))
        c.save()
        c.clipPath(p, skia.ClipOp.kIntersect, True)
        c.drawRect(skia.Rect.MakeLTRB(-w, y0, w, y0 + 0.085 * R), fillp(C('FFFFFF')))
        c.drawOval(skia.Rect.MakeLTRB(-w * 0.6, y0 + h * 0.55, w * 0.6, y0 + h * 1.4), fillp(C('F0837E')))
        c.restore()
    elif m[0] == 'wavy':
        p = skia.Path()
        for k in range(21):
            x = lerp(-0.22 * R, 0.22 * R, k / 20)
            y = 0.48 * R + 0.045 * R * math.sin(k / 20 * 4 * math.pi + t * 10)
            if k == 0:
                p.moveTo(x, y)
            else:
                p.lineTo(x, y)
        c.drawPath(p, strokep(brown, 0.065 * R))


def draw_char_back(c, st, geo, t):
    m = geo['m']
    c.save()
    c.concat(m)
    # legs + shoes
    for i, side in enumerate((-1, 1)):
        ang, ln = st['legs'][i]
        a = math.radians(ang)
        hx, hy = side * 0.36 * R, 2.3 * R
        ax, ay = hx + 1.5 * R * ln * side * math.sin(a), hy + 1.5 * R * ln * math.cos(a)
        sticker(c, [('s', line_path([(hx, hy), (ax, ay)]), 0.56 * R)], SKIN, BROWN)
        c.save()
        c.translate(ax, ay)
        c.rotate(-side * ang)
        sticker(c, [('p', oval_path(side * 0.04 * R, 0.20 * R, 0.42 * R, 0.25 * R))], 'F8F6F0', 'B5AC9C')
        c.restore()
    # shorts
    sticker(c, [('p', rrect_path(-0.80 * R, 1.30 * R, 0.80 * R, 2.45 * R, 0.10 * R))], '2C3541', '181E26')
    c.drawLine(0, 1.98 * R, 0, 2.45 * R, strokep(C('181E26'), 3))
    # vest
    sticker(c, [('p', rrect_path(-0.67 * R, -0.05 * R, 0.67 * R, 1.40 * R, 0.16 * R))], 'F6F4ED', 'B5AC9C')
    c.restore()
    # arms (world space)
    aw = st['arm_w'] * R
    for i, side in enumerate((-1, 1)):
        (sx, sy), (ex, ey), (hx, hy) = geo['arms'][i]
        parts = [('s', line_path([(sx, sy), (ex, ey), (hx, hy)]), aw)]
        if st['bump'] > 0.05 and st['arm_w'] > 0.5:
            # bicep bump on the upper arm
            mx, my = (sx + ex) / 2, (sy + ey) / 2
            dx, dy = ex - sx, ey - sy
            d = math.hypot(dx, dy) or 1
            nx, ny = -dy / d, dx / d
            if ny > 0:
                nx, ny = -nx, -ny
            if abs(nx) > 0.92:      # arm vertical: bump outwards
                nx, ny = side * 0.0, -1.0
            br = aw * 0.42 * min(st['bump'], 1.3)
            parts.append(('p', circle_path(mx + nx * aw * 0.22, my + ny * aw * 0.22, aw * 0.5 + br * 0.45)))
        if not st['on_bar'][i]:
            parts.append(('p', circle_path(hx, hy, (0.31 if st['arm_w'] < 0.5 else 0.34) * R)))
        sticker(c, parts, SKIN, BROWN)
    # head
    c.save()
    c.concat(m)
    c.translate(0, -0.875 * R)
    c.rotate(st['head_rot'])
    sticker(c, [('p', circle_path(0, 0, R))], SKIN, BROWN)
    draw_face(c, st['face'], t)
    if st['crown'] is not None:
        draw_crown(c, st['crown']['dy'], st['crown']['rot'])
    c.restore()


def draw_char_hands(c, st, geo):
    for i in range(2):
        if st['on_bar'][i]:
            hx, hy = geo['arms'][i][2]
            sticker(c, [('p', circle_path(hx, hy - 2, (0.31 if st['arm_w'] < 0.5 else 0.34) * R))], SKIN, BROWN)


# ---------------------------------------------------------------- environment
def glow_amount(t):
    if t < T_D30:
        return 0.0
    if t < 9.45:
        return 1.0
    return 1 - seg(t, 9.45, 9.80)


def rep_count(t):
    if t >= 9.45:
        return int(round(10 * (1 - seg(t, 9.45, 9.82))))
    return sum(1 for x in REP_T if x <= t)


def rep_pulse(t):
    return sum(math.exp(-(t - x) * 9) for x in REP_T if x <= t < x + 0.8)


RANKS = [('UNRANKED', '6B665F'), ('BRONZE', 'CD8F4D'), ('SILVER', 'CDD2DA'), ('GOLD', 'F5C431'), ('CHAMPION', 'FF8A3D')]


def rank_of(n):
    if n <= 0:
        return 0
    if n <= 3:
        return 1
    if n <= 6:
        return 2
    if n <= 9:
        return 3
    return 4


def draw_bg(c, t):
    c.clear(C('0E0C0B'))
    g = glow_amount(t)
    n = rep_count(t)
    pulse = rep_pulse(t) if T_D30 <= t < 9.4 else 0.0
    hot = clamp(n / 10.0) * g
    col = mixhex(mixhex('4A2612', '8E4514', g), 'B8641A', hot)
    rad = 700 + 130 * g + 60 * pulse
    sh = skia.GradientShader.MakeRadial(skia.Point(CX, 990), rad, [C(col, 235 + 20 * g), C(col, 90), C(col, 0)], [0.0, 0.55, 1.0])
    c.drawRect(skia.Rect.MakeLTRB(0, -300, W, H + 300), skia.Paint(Shader=sh))
    if g > 0.01:
        # rotating rays
        c.save()
        c.translate(CX, 930)
        c.rotate(t * 14)
        p = skia.Path()
        nr = 14
        for i in range(nr):
            a0 = 2 * math.pi * i / nr
            a1 = a0 + math.pi / nr * 0.8
            p.moveTo(0, 0)
            p.lineTo(1500 * math.cos(a0), 1500 * math.sin(a0))
            p.lineTo(1500 * math.cos(a1), 1500 * math.sin(a1))
            p.close()
        al = (0.055 + 0.07 * hot + 0.05 * min(pulse, 1.0)) * g
        rsh = skia.GradientShader.MakeRadial(skia.Point(0, 0), 1000, [C('FFB04A', 255 * al), C('FFB04A', 255 * al * 0.6), C('FFB04A', 0)], [0.0, 0.5, 1.0])
        c.drawPath(p, skia.Paint(AntiAlias=True, Shader=rsh))
        c.restore()


def draw_rig_back(c, t, feet_y, sx_char):
    # floor shadow
    close = 1 - clamp((FLOOR_Y - feet_y) / 420.0)
    c.drawOval(skia.Rect.MakeLTRB(sx_char - 150 * (0.55 + 0.45 * close), FLOOR_Y - 6, sx_char + 150 * (0.55 + 0.45 * close), FLOOR_Y + 22),
               fillp(C('000000', 120 * (0.35 + 0.65 * close))))
    c.drawLine(150, FLOOR_Y, 930, FLOOR_Y, strokep(C('6A625A'), 4))
    for x in (232, 848):
        c.drawRoundRect(skia.Rect.MakeLTRB(x - 46, FLOOR_Y - 14, x + 46, FLOOR_Y + 2), 6, 6, fillp(C('3A393F')))
        c.drawRect(skia.Rect.MakeLTRB(x - 12, BAR_Y - 40, x + 12, FLOOR_Y - 10), fillp(C('35343A')))
        c.drawRect(skia.Rect.MakeLTRB(x - 12, BAR_Y - 40, x - 5, FLOOR_Y - 10), fillp(C('4C4B53')))
        c.drawRoundRect(skia.Rect.MakeLTRB(x - 17, BAR_Y - 48, x + 17, BAR_Y - 34), 5, 5, fillp(C('55545C')))


def draw_bar(c, t):
    dy, bend = bar_state(t)
    y = BAR_Y + dy
    p = skia.Path()
    p.moveTo(196, y)
    p.quadTo(CX, y + 2 * bend, 884, y)
    c.drawPath(p, strokep(C('121214'), 27))
    c.drawPath(p, strokep(C('A9AFB8'), 20))
    p2 = skia.Path()
    p2.moveTo(198, y - 4.5)
    p2.quadTo(CX, y + 2 * bend - 4.5, 882, y - 4.5)
    c.drawPath(p2, strokep(C('EEF1F4'), 6))


# ---------------------------------------------------------------- particles & slams
_rng = np.random.default_rng(42)
CONF = [dict(side=(-1 if i % 2 == 0 else 1), vx=float(_rng.uniform(120, 620)), vy=float(_rng.uniform(900, 1750)),
             w=float(_rng.uniform(14, 28)), h=float(_rng.uniform(8, 15)), rs=float(_rng.uniform(-900, 900)),
             ph=float(_rng.uniform(0, 6.28)), col=['F5C431', 'E5673F', 'F8F4EC', '4FB3F0', 'FF8A3D', '7BD46B'][i % 6],
             dl=float(_rng.uniform(0, 0.12))) for i in range(84)]
_r2 = np.random.default_rng(7)
SWEAT = [dict(b=-0.30 + i * 0.085, side=(-1 if i % 2 == 0 else 1), vx=float(_r2.uniform(130, 230)), vy=float(_r2.uniform(150, 260)),
              r=float(_r2.uniform(0.10, 0.15)) * R, oy=float(_r2.uniform(-0.6, -0.2)) * R) for i in range(18)]


def drop_path(r):
    p = skia.Path()
    p.moveTo(0, -1.9 * r)
    p.cubicTo(1.35 * r, -0.2 * r, 1.0 * r, 1.0 * r, 0, 1.0 * r)
    p.cubicTo(-1.0 * r, 1.0 * r, -1.35 * r, -0.2 * r, 0, -1.9 * r)
    p.close()
    return p


def draw_sweat(c, t, head):
    tau = t if t < 5 else t - 10.0
    if not (-0.3 <= tau < 1.5):
        return
    for d in SWEAT:
        a = tau - d['b']
        if a < 0 or a > 0.55 or d['b'] > 1.12:
            continue
        x = head[0] + d['side'] * (0.80 * R + d['vx'] * a)
        y = head[1] + d['oy'] - d['vy'] * a + 0.5 * 950 * a * a
        vx, vy = d['side'] * d['vx'], -d['vy'] + 950 * a
        c.save()
        c.translate(x, y)
        c.rotate(math.degrees(math.atan2(vy, vx)) - 90)
        al = 255 * (1 - seg(a, 0.40, 0.55))
        p = drop_path(d['r'])
        c.drawPath(p, skia.Paint(AntiAlias=True, Color=C('5E8FCB', al), Style=skia.Paint.kStrokeAndFill_Style, StrokeWidth=5))
        c.drawPath(p, fillp(C('C6E0F8', al)))
        c.restore()


def draw_dust(c, t, t0, x0, spread=1.0):
    a = t - t0
    if a < 0 or a > 0.5:
        return
    u = a / 0.5
    for k in range(5):
        for side in (-1, 1):
            x = x0 + side * (70 + (90 + 50 * k) * eo3(u)) * spread
            y = FLOOR_Y - 8 - (14 + 9 * k) * math.sin(math.pi * u * 0.9) - 4 * k
            r = (16 + 5 * k) * (0.6 + 0.8 * u)
            c.drawCircle(x, y, r, fillp(C('D9CBB8', 170 * (1 - u) ** 1.3)))


def draw_impact_lines(c, t, t0, x0, y0):
    a = t - t0
    if a < 0 or a > 0.16:
        return
    u = a / 0.16
    for k in range(9):
        ang = math.radians(200 + k * 17.5)
        r0, r1 = 150 + 90 * u, 190 + 170 * u
        c.drawLine(x0 + r0 * math.cos(ang), y0 + r0 * math.sin(ang) * 0.75, x0 + r1 * math.cos(ang), y0 + r1 * math.sin(ang) * 0.75,
                   strokep(C('FFFFFF', 230 * (1 - u)), 7))


def draw_stars(c, t, head):
    if not (T_IMPACT + 0.08 <= t < T_D30):
        return
    k_in = eo3(seg(t, T_IMPACT + 0.08, T_IMPACT + 0.25))
    for k in range(3):
        a = 2 * math.pi * (1.0 * t + k / 3.0)
        x = head[0] + 1.12 * R * math.cos(a)
        y = head[1] - 0.86 * R + 0.24 * R * math.sin(a)
        sc = (0.75 + 0.25 * math.sin(a)) * k_in
        p = star_path(x, y, 25 * sc, 11 * sc, rot=-90 + t * 220)
        sticker(c, [('p', p)], 'FFD23F', '9E6B12', halo=None, lw=2.6, hw=0)


def slam(c, parts, x, y, size, rot=0.0, scale=1.0, alpha=1.0, shadow='E5673F'):
    """parts: list of (text, kind, colorhex) with kind 'a' (Anton) or 'e' (emoji); drawn centred at x, baseline y."""
    if alpha <= 0.01 or scale <= 0.01:
        return
    ws = []
    for s, kind, col in parts:
        if kind == 'e':
            ws.append(tw(EMOJI, size * 0.80, s))
        else:
            ws.append(tw(ANTON, size, s))
    gap = size * 0.14
    total = sum(ws) + gap * (len(parts) - 1)
    c.save()
    c.translate(x, y - size * 0.43)
    c.rotate(rot)
    c.scale(scale, scale)
    if alpha < 0.995:
        layer_alpha(c, alpha)
    cx = -total / 2
    by = size * 0.43
    for (s, kind, col), w in zip(parts, ws):
        if kind == 'e':
            c.drawString(s, cx, by - size * 0.06, mkfont(EMOJI, size * 0.80), fillp(C('FFFFFF')))
        else:
            f = mkfont(ANTON, size)
            op = skia.Paint(AntiAlias=True, Color=C('0E0C0B'), Style=skia.Paint.kStrokeAndFill_Style, StrokeWidth=size * 0.12, StrokeJoin=skia.Paint.kRound_Join)
            if shadow:
                c.drawString(s, cx + size * 0.045, by + size * 0.06, f, skia.Paint(AntiAlias=True, Color=C(shadow), Style=skia.Paint.kStrokeAndFill_Style, StrokeWidth=size * 0.12, StrokeJoin=skia.Paint.kRound_Join))
            c.drawString(s, cx, by, f, op)
            c.drawString(s, cx, by, f, fillp(C(col)))
        cx += w + gap
    if alpha < 0.995:
        c.restore()
    c.restore()


def draw_plus_ones(c, t):
    for i, T in enumerate(REP_T):
        a = t - T
        if a < 0 or a > 0.42:
            continue
        col = RANKS[rank_of(i + 1)][1]
        sc = back(a / 0.12) * (1.0 if i < 9 else 1.25)
        al = 1 - seg(a, 0.28, 0.42)
        x = CX + 268 + (12 if i % 2 else -6)
        slam(c, [('+1', 'a', col)], x, BAR_Y - 30 - 85 * eo3(a / 0.42), 92, rot=8, scale=sc, alpha=al, shadow=None)


def draw_confetti(c, t):
    a0 = t - 7.08
    if a0 < 0 or a0 > 2.0:
        return
    for d in CONF:
        a = a0 - d['dl']
        if a < 0:
            continue
        drag = (1 - math.exp(-1.6 * a)) / 1.6
        x = (CX - d['side'] * 470) + d['side'] * d['vx'] * drag * 1.5
        y = 1362 - d['vy'] * drag + 0.5 * 1500 * a * a * 0.62
        al = 255 * (1 - seg(a0, 1.0, 1.35))
        if al <= 2 or y > H + 40:
            continue
        c.save()
        c.translate(x, y)
        c.rotate(d['rs'] * a + math.degrees(d['ph']))
        c.scale(1.0, math.cos(a * 9 + d['ph']))
        c.drawRect(skia.Rect.MakeLTRB(-d['w'] / 2, -d['h'] / 2, d['w'] / 2, d['h'] / 2), fillp(C(d['col'], al)))
        c.restore()


def draw_sparkle(c, x, y, r, alpha=1.0, col='FFFFFF'):
    p = skia.Path()
    for i in range(8):
        rr = r if i % 2 == 0 else r * 0.26
        a = math.radians(i * 45 - 90)
        q = (x + rr * math.cos(a), y + rr * math.sin(a))
        if i == 0:
            p.moveTo(*q)
        else:
            p.lineTo(*q)
    p.close()
    c.drawPath(p, skia.Paint(AntiAlias=True, Color=C('9E6B12', 255 * alpha), Style=skia.Paint.kStrokeAndFill_Style, StrokeWidth=5, StrokeJoin=skia.Paint.kRound_Join))
    c.drawPath(p, fillp(C(col, 255 * alpha)))


def draw_flying_crown(c, t):
    a = t - T_JUMP
    if a < 0 or a > 0.36:
        return
    x = CX + 330 * a
    y = (STAND_SY - 0.875 * R) - 1150 * a + 0.5 * 2600 * a * a
    c.save()
    c.translate(x, y)
    layer_alpha(c, 1 - seg(a, 0.2, 0.36))
    draw_crown(c, 0, 620 * a, 1 - 0.3 * seg(a, 0, 0.36))
    c.restore()
    c.restore()


# ---------------------------------------------------------------- UI
ORANGE, YELLOW, WHITE, INK = 'E5673F', 'EBA83C', 'F5F1E8', '0E0C0B'
HEAD_BASE, HEAD_SIZE = 484.0, 112.0


def header_mode(t):
    """returns (mode, flip scaleY) ; mode 'vs' or 'cta'"""
    if t < T_CTA_IN - 0.08:
        return 'vs', 1.0
    if t < T_CTA_IN:
        return 'vs', 1 - eo3(seg(t, T_CTA_IN - 0.08, T_CTA_IN))
    if t < T_CTA_OUT:
        return 'cta', back(seg(t, T_CTA_IN, T_CTA_IN + 0.14))
    if t < T_CTA_OUT + 0.07:
        return 'cta', 1 - eo3(seg(t, T_CTA_OUT, T_CTA_OUT + 0.07))
    return 'vs', back(seg(t, T_CTA_OUT + 0.07, T_CTA_OUT + 0.21))


def draw_header(c, t):
    mode, fy = header_mode(t)
    cap = 0.86 * HEAD_SIZE
    top, bot = HEAD_BASE - cap - 15, HEAD_BASE + 15
    midy = (top + bot) / 2
    punch = 1.0
    if T_D30 <= t < T_D30 + 0.6:
        punch += 0.16 * math.exp(-(t - T_D30) * 9)
    if mode == 'cta':
        punch += 0.025 * math.sin(2 * math.pi * 2.6 * (t - T_CTA_IN))
    c.save()
    c.translate(CX, midy)
    c.scale(punch, max(fy, 0.0) * punch)
    c.translate(-CX, -midy)
    pad, gap = 22.0, 16.0
    if mode == 'vs':
        w1, w2, wv = tw(ANTON, HEAD_SIZE, 'DAY 1'), tw(ANTON, HEAD_SIZE, 'DAY 30'), tw(ANTON, 58, 'VS')
        total = (w1 + 2 * pad) + gap + wv + gap + (w2 + 2 * pad)
        x0 = CX - total / 2
        xa = x0 + pad
        xv = x0 + w1 + 2 * pad + gap
        xb = xv + wv + gap + pad
        text(c, 'DAY 1', xa, HEAD_BASE, ANTON, HEAD_SIZE, C(WHITE))
        text(c, 'VS', xv, HEAD_BASE - 22, ANTON, 58, C(YELLOW))
        text(c, 'DAY 30', xb, HEAD_BASE, ANTON, HEAD_SIZE, C(WHITE))
        if t < 5:
            u = eio(seg(t, 3.10, 3.32))
        else:
            u = 1 - (1.0 if t >= T_CTA_OUT else 0.0)
        l = lerp(xa - pad, xb - pad, u)
        r_ = lerp(xa + w1 + pad, xb + w2 + pad, u)
        rect = skia.Rect.MakeLTRB(l, top, r_, bot)
        c.drawRect(rect, fillp(C(ORANGE)))
        c.save()
        c.clipRect(rect, skia.ClipOp.kIntersect, True)
        text(c, 'DAY 1', xa, HEAD_BASE, ANTON, HEAD_SIZE, C(INK))
        text(c, 'DAY 30', xb, HEAD_BASE, ANTON, HEAD_SIZE, C(INK))
        c.restore()
    else:
        w1, w2 = tw(ANTON, HEAD_SIZE, 'DAY 2'), tw(ANTON, HEAD_SIZE, 'TOMORROW')
        total = (w1 + 2 * pad) + 20 + w2
        x0 = CX - total / 2
        c.drawRect(skia.Rect.MakeLTRB(x0, top, x0 + w1 + 2 * pad, bot), fillp(C(ORANGE)))
        text(c, 'DAY 2', x0 + pad, HEAD_BASE, ANTON, HEAD_SIZE, C(INK))
        text(c, 'TOMORROW', x0 + w1 + 2 * pad + 20, HEAD_BASE, ANTON, HEAD_SIZE, C(WHITE))
    c.restore()


def draw_sub(c, t):
    base = 548.0
    items = []
    if t < 3.38:
        items.append(("He can't even do ONE pull-up", None, 1 - seg(t, 3.30, 3.38), 0.0))
    if t >= 9.70:
        u = seg(t, 9.70, 9.80)
        items.append(("He can't even do ONE pull-up", None, u, 14 * (1 - eo3(u))))
    if T_D30 <= t < T_SLAM10 + 0.14:
        u = seg(t, T_D30, T_D30 + 0.10)
        items.append(("Same guy. 30 days later.", None, u * (1 - seg(t, T_SLAM10 + 0.04, T_SLAM10 + 0.14)), 14 * (1 - eo3(u))))
    if T_CTA_IN + 0.06 <= t < T_CTA_OUT + 0.06:
        u = seg(t, T_CTA_IN + 0.06, T_CTA_IN + 0.18)
        items.append(("Following his 30 days?", '\U0001F447', u * (1 - seg(t, T_CTA_OUT - 0.02, T_CTA_OUT + 0.06)), 14 * (1 - eo3(u))))
    for s, emo, al, dy in items:
        if al <= 0.01:
            continue
        size = 41 if emo is None else 46
        w = tw(POPB, size, s)
        we = tw(EMOJI, size * 1.05, emo) + 14 if emo else 0
        x = CX - (w + we) / 2
        layer_alpha(c, al)
        text(c, s, x, base + dy, POPB, size, C(YELLOW if emo is None else 'FFD35A'))
        if emo:
            bob = 7 * math.sin(2 * math.pi * 3.0 * t)
            c.drawString(emo, x + w + 14, base + dy + 6 + bob, mkfont(EMOJI, size * 1.05), fillp(C('FFFFFF')))
        c.restore()


def draw_pill(c, t):
    s = '30-DAY PULL-UP CHALLENGE'
    size = 27
    w = tw(POPB, size, s)
    tot = w + 34 + 60
    l = CX - tot / 2
    c.drawRoundRect(skia.Rect.MakeLTRB(l, 296, l + tot, 352), 28, 28, fillp(C('27272C')))
    blink = 0.55 + 0.45 * math.sin(2 * math.pi * 2.0 * t)
    c.drawCircle(l + 38, 324, 8.5, fillp(C(ORANGE, 255 * (0.45 + 0.55 * blink))))
    text(c, s, l + 60, 334, POPB, size, C('F2EEE6'))


def hex_path(x, y, r):
    p = skia.Path()
    for i in range(6):
        a = math.radians(-90 + 60 * i)
        q = (x + r * math.cos(a), y + r * math.sin(a))
        if i == 0:
            p.moveTo(*q)
        else:
            p.lineTo(*q)
    p.close()
    return p


def draw_hud(c, t):
    n = rep_count(t)
    x0, x1 = 140.0, 940.0
    # 10-segment bar
    gapw = 12.0
    sw = (x1 - x0 - 9 * gapw) / 10
    for i in range(10):
        l = x0 + i * (sw + gapw)
        lit = i < n
        col = RANKS[rank_of(i + 1)][1] if lit else '2A2B30'
        sc = 1.0
        if lit and t < 9.4:
            a = t - REP_T[i]
            sc = 1 + 0.9 * math.exp(-a * 12)
        cy = 1434.0
        c.drawRoundRect(skia.Rect.MakeLTRB(l, cy - 10 * sc, l + sw, cy + 10 * sc), 10, 10, fillp(C(col)))
    base = 1544.0
    # reps counter
    fail = T_ZERO <= t < T_CAL0
    last = max([x for x in REP_T if x <= t], default=None)
    sc = 1.0
    ncol = WHITE
    if last is not None and t < 9.4:
        a = t - last
        sc = 1 + 0.42 * math.exp(-a * 11)
        ncol = mixhex(RANKS[rank_of(n)][1], WHITE, seg(a, 0.0, 0.3))
    jx = 0.0
    if fail:
        a = t - T_ZERO
        jx = 9 * math.sin(2 * math.pi * 14 * a) * math.exp(-a * 5)
        sc = 1 + 0.35 * math.exp(-a * 8)
        ncol = 'F0452F'
    wl = text(c, 'REPS', x0, base, ANTON, 46, C(YELLOW))
    c.save()
    c.translate(x0 + wl + 20 + jx, base)
    c.scale(sc, sc)
    text(c, str(n), 0, 0, ANTON, 98, C(ncol))
    c.restore()
    # rank
    rk = rank_of(n)
    name, col = RANKS[rk]
    change_t = {1: REP_T[0], 2: REP_T[3], 3: REP_T[6], 4: REP_T[9]}.get(rk)
    rs = 1.0
    if change_t is not None and t < 9.4:
        rs = 1 + 0.32 * math.exp(-(t - change_t) * 9)
    wn = tw(ANTON, 62, name)
    c.save()
    c.translate(x1, base - 26)
    c.scale(rs, rs)
    text(c, name, -wn, 22, ANTON, 62, C(col))
    hx, hy, hr = -wn - 52, -2, 36
    c.drawPath(hex_path(hx, hy, hr + 5), fillp(C('F5F1E8' if rk else '4A4640')))
    c.drawPath(hex_path(hx, hy, hr), fillp(C('1A1A1E')))
    c.drawPath(hex_path(hx, hy, hr - 5), fillp(C(col if rk else '34312D')))
    if rk == 4:
        c.drawString('\U0001F451', hx - 21, hy + 13, mkfont(EMOJI, 34), fillp(C('FFFFFF')))
    elif rk:
        c.drawPath(star_path(hx, hy + 1, 15, 6.5), fillp(C('121214')))
    else:
        text(c, '?', hx, hy + 13, ANTON, 34, C('6B665F'), 'c')
    c.restore()


CAL_SEQ = [1, 1, 1, 2, 3, 4, 6, 8, 10, 13, 16, 19, 22, 25, 27, 29, 30, 30, 30, 30, 30]


def draw_calendar(c, t):
    if not (T_CAL0 <= t < T_D30):
        return
    f = int(round((t - T_CAL0) * FPS))
    a = t - T_CAL0
    dim = eo3(seg(a, 0, 0.1))
    c.drawRect(skia.Rect.MakeLTRB(0, -300, W, H + 300), fillp(C('0A0808', 150 * dim)))
    # speed streaks
    for k in range(22):
        ang = math.radians(k * 360 / 22 + 7)
        r0 = 330 + 60 * math.sin(k * 1.7 + a * 40)
        r1 = r0 + 170 + 90 * math.sin(k * 2.3)
        c.drawLine(CX + r0 * math.cos(ang), 980 + r0 * math.sin(ang), CX + r1 * math.cos(ang), 980 + r1 * math.sin(ang),
                   strokep(C('FFD9A0', 120 * dim * (0.4 + 0.6 * abs(math.sin(k * 3.1 + a * 30)))), 6))
    num = CAL_SEQ[min(f, len(CAL_SEQ) - 1)]
    sc = back(seg(a, 0, 0.12))
    zoom = seg(a, 0.60, 0.70)
    sc *= 1 + 0.10 * seg(a, 0.52, 0.60) + 1.3 * zoom * zoom
    c.save()
    c.translate(CX, 980)
    c.rotate(3.5 * math.sin(a * 40))
    c.scale(sc, sc)
    layer_alpha(c, 1 - 0.75 * zoom)
    cw, ch = 440, 500
    c.drawRoundRect(skia.Rect.MakeLTRB(-cw / 2 + 12, -ch / 2 + 18, cw / 2 + 12, ch / 2 + 18), 40, 40, fillp(C('000000', 120)))
    card = rrect_path(-cw / 2, -ch / 2, cw / 2, ch / 2, 40)
    c.drawPath(card, fillp(C('F8F4EC')))
    c.save()
    c.clipPath(card, skia.ClipOp.kIntersect, True)
    c.drawRect(skia.Rect.MakeLTRB(-cw / 2, -ch / 2, cw / 2, -ch / 2 + 128), fillp(C(ORANGE)))
    # motion ghost of previous number
    if 3 <= f <= 16:
        text(c, str(CAL_SEQ[f - 1]), 0, 205 + 70, ANTON, 300, C('0E0C0B', 60), 'c')
    text(c, str(num), 0, 205, ANTON, 300, C('0E0C0B'), 'c')
    c.restore()
    text(c, 'DAY', 0, -ch / 2 + 98, ANTON, 84, C('FFF6EA'), 'c')
    for x in (-110, 110):
        c.drawRoundRect(skia.Rect.MakeLTRB(x - 11, -ch / 2 - 30, x + 11, -ch / 2 + 34), 11, 11, fillp(C('3A393F')))
    c.restore()
    c.restore()


def shake(t):
    dx = dy = 0.0
    for t0, amp, dec in ((T_IMPACT, 18, 10), (T_ZERO, 9, 12), (T_D30, 16, 9), (T_SLAM10, 10, 11), (T_LAND, 7, 12), (T_GRAB, 4, 14)):
        a = t - t0
        if 0 <= a < 0.6:
            e = amp * math.exp(-a * dec)
            dx += e * math.sin(2 * math.pi * 31 * a + t0)
            dy += e * math.cos(2 * math.pi * 27 * a + 2 * t0)
    for T in REP_T:
        a = t - T
        if 0 <= a < 0.3:
            dy += 4.5 * math.exp(-a * 16) * math.cos(2 * math.pi * 20 * a)
    return dx, dy


def zoom(t):
    z = 1.0
    if T_D30 <= t < T_D30 + 0.7:
        z += 0.07 * math.exp(-(t - T_D30) * 7)
    for T in REP_T:
        a = t - T
        if 0 <= a < 0.4:
            z += 0.016 * math.exp(-a * 12)
    if T_SLAM10 <= t < T_SLAM10 + 0.6:
        z += 0.04 * math.exp(-(t - T_SLAM10) * 8)
    return z


# ---------------------------------------------------------------- frame
def draw_frame(c, t):
    st = char_state(t)
    geo = char_geo(st)
    c.save()
    c.translate(0, YOFF)
    draw_bg(c, t)
    dx, dy = shake(t)
    z = zoom(t)
    c.save()
    c.translate(CX + dx, 960 + dy)
    c.scale(z, z)
    c.translate(-CX, -960)
    draw_rig_back(c, t, geo['feet_y'], st['S'][0])
    draw_dust(c, t, T_IMPACT, CX + 64, 1.0)
    draw_char_back(c, st, geo, t)
    draw_bar(c, t)
    draw_char_hands(c, st, geo)
    head = geo['head']
    draw_sweat(c, t, head)
    draw_impact_lines(c, t, T_IMPACT, CX + 64, FLOOR_Y - 40)
    draw_dust(c, t, T_LAND, CX, 0.7)
    draw_stars(c, t, head)
    draw_flying_crown(c, t)
    # "!" alert when the fingers start slipping
    if 1.17 <= t < T_SLIP1:
        slam(c, [('!', 'a', 'FFD23F')], head[0] + 1.25 * R, head[1] - 0.55 * R, 120, rot=14, scale=back(seg(t, 1.17, 1.27)), shadow=None)
    # wink sparkle
    a = t - (T_PAY + 0.56)
    if 0 <= a < 0.42:
        k = math.sin(math.pi * a / 0.42)
        draw_sparkle(c, head[0] + 0.86 * R, head[1] - 0.20 * R, 34 * k + 6, alpha=min(1, k * 1.6))
        draw_sparkle(c, head[0] + 1.22 * R, head[1] - 0.62 * R, 18 * k + 3, alpha=min(1, k * 1.6), col='FFE9A0')
    draw_plus_ones(c, t)
    draw_confetti(c, t)
    # slams
    if T_ZERO <= t < T_CAL0 + 0.1:
        a = t - T_ZERO
        sc = lerp(2.6, 1.0, back(a / 0.16, 1.2)) * (1 + 0.5 * seg(t, T_CAL0, T_CAL0 + 0.1))
        slam(c, [('0 REPS', 'a', WHITE), ('\U0001F480', 'e', '')], CX, 916, 150, rot=-5, scale=sc,
             alpha=seg(a, 0, 0.05) * (1 - seg(t, T_CAL0, T_CAL0 + 0.1)))
    if T_SLAM10 <= t < T_DROP + 0.16:
        a = t - T_SLAM10
        sc = lerp(2.4, 1.0, back(a / 0.16, 1.2)) * (1 + 0.03 * math.sin(2 * math.pi * 3 * a)) * (1 - 0.5 * seg(t, T_DROP + 0.04, T_DROP + 0.16))
        slam(c, [('10 CLEAN REPS', 'a', WHITE), ('✅', 'e', '')], CX, 1300, 124, rot=-3, scale=sc,
             alpha=seg(a, 0, 0.05) * (1 - seg(t, T_DROP + 0.04, T_DROP + 0.16)), shadow='2E9E4F')
    c.restore()
    draw_calendar(c, t)
    draw_pill(c, t)
    draw_header(c, t)
    draw_sub(c, t)
    draw_hud(c, t)
    c.restore()
    # vignette
    vs = skia.GradientShader.MakeRadial(skia.Point(CX, 900), 1150, [C('000000', 0), C('000000', 0), C('000000', 150)], [0.0, 0.62, 1.0])
    c.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Shader=vs))
    # flashes
    if T_D30 <= t < T_D30 + 0.2:
        c.drawRect(skia.Rect.MakeWH(W, H), fillp(C('FFE7C2', 235 * (1 - seg(t, T_D30, T_D30 + 0.2)) ** 1.5)))
    if T_IMPACT <= t < T_IMPACT + 0.08:
        c.drawRect(skia.Rect.MakeWH(W, H), fillp(C('FFFFFF', 70 * (1 - seg(t, T_IMPACT, T_IMPACT + 0.08)))))
    if T_D30 - 0.07 <= t < T_D30:
        c.drawRect(skia.Rect.MakeWH(W, H), fillp(C('FFE7C2', 200 * seg(t, T_D30 - 0.07, T_D30))))


_surface = skia.Surface(W, H)


def frame_bytes(f):
    c = _surface.getCanvas()
    c.save()
    draw_frame(c, f / FPS)
    c.restore()
    return _surface.toarray().tobytes()        # BGRA


def save_png(f, path):
    c = _surface.getCanvas()
    c.save()
    draw_frame(c, f / FPS)
    c.restore()
    _surface.makeImageSnapshot().save(path, skia.kPNG)
