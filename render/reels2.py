"""Character drawing and scene helpers for the 30-day challenge Reels."""
import glob, math, os, subprocess, sys
import cairo
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
BG = (12, 12, 14)
WHITE = (245, 245, 240)
ACC = (255, 77, 46)
DIM = (120, 120, 128)
TRACK = (40, 40, 46)
SKIN = (255, 150, 56)
SKIN_D = (214, 112, 38)
TANK = (247, 247, 242)
SHORTS = (58, 58, 68)
INK = (22, 22, 26)
STK = (245, 245, 240)
SWEAT = (140, 205, 255)
HERE = os.path.dirname(os.path.abspath(__file__))
G = "/usr/share/fonts/truetype/google-fonts/"
if os.environ.get("FONT_DIR"):
    ANTON = os.environ["FONT_DIR"] + "/Anton-Regular.ttf"
    POP = os.environ["FONT_DIR"] + "/Poppins-Bold.ttf"
else:
    ANTON = glob.glob(G + "ofl/anton/*.ttf")[0]
    POP = G + "Poppins-Bold.ttf"
_fc = {}

R, ARMW, LEGW, TORSOW, SHOEW = 90, 40, 48, 124, 38
O, S = 7, 9                     # ink outline, white sticker border
PI = math.pi


# ---------- text helpers (PIL) ----------
def F(path, size):
    return _fc.setdefault((path, size), ImageFont.truetype(path, size))


def fit(d, txt, path, size, maxw):
    while d.textlength(txt, font=F(path, size)) > maxw and size > 20:
        size -= 4
    return F(path, size)


def ctext(d, y, txt, path, size, fill, maxw=960):
    f = fit(d, txt, path, size, maxw)
    d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=fill)


def box_text(d, top, h, txt, path, size, fill, maxw):
    f = fit(d, txt, path, size, maxw)
    x0, y0, x1, y1 = d.textbbox((0, 0), txt, font=f)
    d.text(((W - (x1 - x0)) / 2 - x0, top + (h - (y1 - y0)) / 2 - y0), txt, font=f, fill=fill)


def wrap(d, txt, f, maxw):
    lines, cur = [], ""
    for w in txt.split():
        nxt = (cur + " " + w).strip()
        if cur and d.textlength(nxt, font=f) > maxw:
            lines.append(cur)
            cur = w
        else:
            cur = nxt
    return lines + [cur]


# ---------- maths ----------
def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def lerp(a, b, k):
    return a + (b - a) * k


def add(p, q, k=1.0):
    return (p[0] + q[0] * k, p[1] + q[1] * k)


def rep(t, period):
    return (1 - math.cos(2 * PI * t / period)) / 2


def shake(t, amp):
    return amp * (math.sin(t * 37) * 0.6 + math.sin(t * 53) * 0.4)


def ik(a, b, l1, l2, pick):
    """Middle joint of a two-bone chain a->b. pick(j1, j2) chooses the bend."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    dist = max(1e-6, min(math.hypot(dx, dy), l1 + l2 - 0.5))
    ca = (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)
    base, off = math.atan2(dy, dx), math.acos(max(-1, min(1, ca)))
    j = [(a[0] + l1 * math.cos(base + s * off), a[1] + l1 * math.sin(base + s * off)) for s in (1, -1)]
    return pick(*j)


right = lambda p, q: p if p[0] > q[0] else q
left = lambda p, q: p if p[0] < q[0] else q
up = lambda p, q: p if p[1] < q[1] else q
down = lambda p, q: p if p[1] > q[1] else q


# ---------- poses (units; floor at y=0, x centred) ----------
def side_shoe(a):
    return [(a[0] - 24, -17), (a[0] + 46, -17)]


def toe_shoe(a):
    return [(a[0] - 30, a[1] - 6), (a[0] + 10, -17)]


def body_line(a, n):
    L = math.hypot(n[0] - a[0], n[1] - a[1])
    u = ((n[0] - a[0]) / L, (n[1] - a[1]) / L)
    p = add(a, u, 195)
    return u, p, ((a[0] + p[0]) / 2, (a[1] + p[1]) / 2 - 4)


def pose_pushup(t):
    ph = rep(t, 0.9)
    a = (-190, -34)
    h = lerp(190, 95, ph)                       # neck height: top -> bottom
    sp = (h - 34) / 345
    n = (a[0] + 345 * math.sqrt(1 - sp * sp), -h)
    u, p, k = body_line(a, n)
    sh = (n[0] - u[0] * 30, n[1] - u[1] * 30 + 14)     # shoulder sits on the torso, behind the neck
    shb = add(sh, (-12, -3))
    hand, handb = (101, -16), (87, -16)          # under the shoulder at the top of the rep
    return dict(view="side", head=(add(add(n, u, 70), (0, -55)), -0.08), N=n, P=p,
                armF=[sh, ik(sh, hand, 85, 80, left), hand], armB=[shb, ik(shb, handb, 85, 80, left), handb],
                legF=[p, k, a], legB=[add(p, (-6, -3)), add(k, (-8, -2)), add(a, (-10, 0))],
                shoeF=toe_shoe(a), shoeB=toe_shoe(add(a, (-10, 0))), look=(1, 0.3), prop="floor")


def pose_plank(t):
    j = shake(t, 2.5)
    n = (130, -113 + j)
    a = (130 - math.sqrt(345 ** 2 - (113 - 34) ** 2), -34)
    u, p, k = body_line(a, n)
    el, hand = (138, -30), (218, -30)
    return dict(view="side", head=(add(add(n, u, 68), (0, -52)), -0.05), N=n, P=p,
                armF=[n, el, hand], armB=[add(n, (-10, -2)), (126, -30), (204, -30)],
                legF=[p, k, a], legB=[add(p, (-6, -3)), add(k, (-8, -2)), add(a, (-10, 0))],
                shoeF=toe_shoe(a), shoeB=toe_shoe(add(a, (-10, 0))), look=(1, 0.3), prop="floor")


def pose_squat(t):
    ph = rep(t, 1.3)
    legs = []
    for dx in (0, -12):
        a = (dx, -30)
        p = (lerp(-14, -118, ph) + dx * 0.5, lerp(-212, -118, ph))
        legs.append([p, ik(a, p, 95, 100, right), a])
    p = legs[0][0]
    ang = math.radians(lerp(4, 38, ph))
    v = (math.sin(ang), -math.cos(ang))
    n = add(p, v, 150)
    s = add(n, v, -14)
    return dict(view="side", head=(add(add(n, v, 74), (8, 0)), ang * 0.3), N=n, P=p,
                armF=[s, add(s, (84, 6)), add(s, (164, 10))],
                armB=[add(s, (-8, -6)), add(s, (76, 0)), add(s, (156, 4))],
                legF=legs[0], legB=legs[1], shoeF=side_shoe(legs[0][2]), shoeB=side_shoe(legs[1][2]),
                look=(1, 0.1), prop="floor")


def pose_wallsit(t):
    j = shake(t, 2.5)
    p, k, a = (-120, -125), (-20, -125 + j), (-20, -30)
    n = (-120, -275)
    s = add(n, (8, 14))
    hand = (k[0] - 16, k[1] - 30)
    return dict(view="side", head=((-92, -357), 0.0), N=n, P=p,
                armF=[s, ik(s, hand, 85, 80, down), hand],
                armB=[add(s, (-8, -4)), ik(add(s, (-8, -4)), add(hand, (-12, -2)), 85, 80, down), add(hand, (-12, -2))],
                legF=[p, k, a], legB=[add(p, (-6, -4)), add(k, (-10, -4)), add(a, (-12, 0))],
                shoeF=side_shoe(a), shoeB=side_shoe(add(a, (-12, 0))), look=(1, 0.1), prop="wall")


BAR_Y = -560


def pose_hang(t, dy=0.0, sway=0.0):
    sy = -403 - dy
    arms = []
    for sx in (-1, 1):
        hand, sh = (sx * 120, BAR_Y), (sx * 70, sy)
        el = ik(hand, sh, 80, 85, left if sx < 0 else right)
        arms.append([sh, el, hand])
    n, p = (0, sy + 6), (0, sy + 156)
    legs, shoes = [], []
    for sx in (-1, 1):
        a = (sx * 38, p[1] + 195)
        legs.append([(sx * 32, p[1] + 4), (sx * 36, p[1] + 100), a])
        shoes.append([(sx * 38, a[1] + 6), (sx * 46, a[1] + 26)])
    return dict(view="front", head=((0, sy - 42), 0.0), N=n, P=p, armF=arms[1], armB=arms[0],
                legF=legs[1], legB=legs[0], shoeF=shoes[1], shoeB=shoes[0], look=(0, -1),
                prop="bar", rot=(sway, (0, BAR_Y)))


def pose_deadhang(t):
    return pose_hang(t, 0, 0.035 * math.sin(t * 2.2))


def pose_pullup(t):
    return pose_hang(t, 125 * rep(t, 1.6))


def pose_flex(t):
    pump = rep(t, 0.9) * 10
    arms, legs, shoes = [], [], []
    for sx in (-1, 1):
        sh = (sx * 70, -345)
        arms.append([sh, (sx * 165, -362 - pump), (sx * 150, -450 - pump)])
        legs.append([(sx * 32, -212), (sx * 36, -121), (sx * 40, -34)])
        shoes.append([(sx * 40, -24), (sx * 50, -10)])
    return dict(view="front", head=((0, -446), 0.0), N=(0, -360), P=(0, -210), armF=arms[1], armB=arms[0],
                legF=legs[1], legB=legs[0], shoeF=shoes[1], shoeB=shoes[0], look=(0, 0.25), prop="floor")


# ---------- drawing (cairo) ----------
def rgb(ctx, c, a=1.0):
    ctx.set_source_rgba(c[0] / 255, c[1] / 255, c[2] / 255, a)


def poly(ctx, pts):
    ctx.new_path()
    ctx.move_to(*pts[0])
    for q in pts[1:]:
        ctx.line_to(*q)


def shape(ctx, part, grow):
    kind, geo, size, _ = part
    if kind == "c":
        ctx.new_path()
        ctx.arc(geo[0], geo[1], size + grow, 0, 2 * PI)
        ctx.fill()
    elif kind == "p":
        poly(ctx, geo)
        ctx.close_path()
        if grow:
            ctx.set_line_width(2 * grow)
            ctx.stroke_preserve()
        ctx.fill()
    else:
        poly(ctx, geo)
        ctx.set_line_width(size + 2 * grow)
        ctx.stroke()


def part_list(pz):
    front = pz["view"] == "front"
    back_skin = SKIN if front else SKIN_D
    parts = []

    def leg(pts, col):
        parts.append(("l", pts, LEGW, col))
        if front:
            return
        k = pts[1]
        parts.append(("l", [pts[0], (lerp(pts[0][0], k[0], .38), lerp(pts[0][1], k[1], .38))], LEGW + 12, SHORTS))

    def arm(pts, col):
        parts.append(("l", pts, ARMW, col))
        parts.append(("c", pts[-1], 24, col))

    arm(pz["armB"], back_skin)
    leg(pz["legB"], back_skin)
    parts.append(("l", pz["shoeB"], SHOEW, TANK))
    parts.append(("l", [pz["N"], pz["P"]], TORSOW, TANK))
    n, p = pz["N"], pz["P"]
    ln = math.hypot(n[0] - p[0], n[1] - p[1])
    waist = (p[0] + (n[0] - p[0]) / ln * 34, p[1] + (n[1] - p[1]) / ln * 34)
    if front:
        wy, by = p[1] - 30, p[1] + 66
        parts.append(("p", [(-63, wy), (63, wy), (70, by), (6, by), (0, by - 26), (-6, by), (-70, by)], 0, SHORTS))
    else:
        parts.append(("l", [waist, p], TORSOW + 2, SHORTS))
    leg(pz["legF"], SKIN)
    parts.append(("l", pz["shoeF"], SHOEW, TANK))
    arm(pz["armF"], SKIN)
    parts.append(("c", pz["head"][0], R, SKIN))
    return parts


def draw_parts(ctx, parts):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    rgb(ctx, STK)
    for p in parts:
        shape(ctx, p, O + S)
    rgb(ctx, INK)
    for p in parts:
        shape(ctx, p, O)
    for p in parts:
        rgb(ctx, INK)
        shape(ctx, p, O)
        rgb(ctx, p[3])
        shape(ctx, p, 0)


def ellipse(ctx, cx, cy, rx, ry):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    ctx.new_path()
    ctx.arc(0, 0, 1, 0, 2 * PI)
    ctx.restore()


def drop(ctx, x, y, alpha):
    ctx.new_path()
    ctx.arc(x, y, 11, -0.25, PI + 0.25)
    ctx.line_to(x, y - 24)
    ctx.close_path()
    rgb(ctx, SWEAT, alpha)
    ctx.fill_preserve()
    rgb(ctx, INK, alpha)
    ctx.set_line_width(3.5)
    ctx.stroke()


def sparkle(ctx, x, y, s):
    ctx.new_path()
    ctx.move_to(x, y - s)
    for i in range(1, 8):
        r = s if i % 2 == 0 else s * 0.28
        a = -PI / 2 + i * PI / 4
        ctx.line_to(x + r * math.cos(a), y + r * math.sin(a))
    ctx.close_path()
    rgb(ctx, (255, 220, 90))
    ctx.fill()


def head_details(ctx, pz, effort, t):
    (hx, hy), tilt = pz["head"]
    side = pz["view"] == "side"
    ctx.save()
    ctx.translate(hx, hy)
    ctx.rotate(tilt)
    fx = 24 if side else 0
    # headband
    if side:
        wv = math.sin(t * 9) * 7
        for y2, ln in ((-8, 64), (12, 54)):
            pts = [(-R + 6, -62), (-R - ln * 0.5, -60 + y2 * 0.5 + wv * 0.5), (-R - ln, -58 + y2 + wv)]
            poly(ctx, pts)
            rgb(ctx, INK); ctx.set_line_width(18 + 2 * O); ctx.stroke()
            poly(ctx, pts)
            rgb(ctx, TANK); ctx.set_line_width(18); ctx.stroke()
    ctx.save()
    ctx.new_path(); ctx.arc(0, 0, R, 0, 2 * PI); ctx.clip()
    rgb(ctx, TANK); ctx.rectangle(-R - 5, -80, 2 * R + 10, 32); ctx.fill()
    rgb(ctx, ACC); ctx.rectangle(-R - 5, -67, 2 * R + 10, 7); ctx.fill()
    rgb(ctx, INK); ctx.set_line_width(4)
    for yy in (-80, -48):
        ctx.move_to(-R, yy); ctx.line_to(R, yy); ctx.stroke()
    ctx.restore()
    rgb(ctx, INK); ctx.set_line_width(O)
    ctx.new_path(); ctx.arc(0, 0, R + O / 2, 0, 2 * PI); ctx.stroke()
    # cheeks
    for sx in (-1, 1):
        ellipse(ctx, fx + sx * 52, 28, 15, 9)
        rgb(ctx, ACC, 0.45); ctx.fill()
    # eyes + brows
    ey = -8
    lx, ly = pz["look"]
    for sx in (-1, 1):
        ex = fx + sx * 31
        ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        if effort > 0.72:
            poly(ctx, [(ex + sx * 14, ey - 13), (ex - sx * 11, ey), (ex + sx * 14, ey + 13)])
            rgb(ctx, INK); ctx.set_line_width(8); ctx.stroke()
        else:
            ellipse(ctx, ex, ey, 21, 26)
            rgb(ctx, (255, 255, 255)); ctx.fill_preserve()
            rgb(ctx, INK); ctx.set_line_width(5); ctx.stroke()
            ctx.new_path(); ctx.arc(ex + lx * 8, ey + ly * 9 + 2, 11, 0, 2 * PI); rgb(ctx, INK); ctx.fill()
            ctx.new_path(); ctx.arc(ex + lx * 8 + 4, ey + ly * 9 - 3, 4, 0, 2 * PI); rgb(ctx, (255, 255, 255)); ctx.fill()
        e = min(1, effort * 1.3)
        poly(ctx, [(ex - sx * 12, ey - 36 + 12 * e), (ex + sx * 16, ey - 44 - 4 * e)])
        rgb(ctx, INK); ctx.set_line_width(10); ctx.stroke()
    # mouth
    my = 42
    if effort > 0.6:
        ctx.new_path()
        x0, y0, w, h, r = fx - 30, my - 14, 60, 28, 9
        ctx.arc(x0 + w - r, y0 + r, r, -PI / 2, 0); ctx.arc(x0 + w - r, y0 + h - r, r, 0, PI / 2)
        ctx.arc(x0 + r, y0 + h - r, r, PI / 2, PI); ctx.arc(x0 + r, y0 + r, r, PI, 1.5 * PI); ctx.close_path()
        rgb(ctx, (255, 255, 255)); ctx.fill_preserve()
        rgb(ctx, INK); ctx.set_line_width(5); ctx.stroke()
        ctx.set_line_width(3.5)
        for xx in (-10, 10):
            ctx.move_to(fx + xx, my - 14); ctx.line_to(fx + xx, my + 14); ctx.stroke()
        ctx.move_to(fx - 30, my); ctx.line_to(fx + 30, my); ctx.stroke()
    elif effort > 0.33:
        ctx.new_path(); ctx.arc(fx, my - 16, 22, 0.25 * PI, 0.75 * PI)
        rgb(ctx, INK); ctx.set_line_width(8); ctx.stroke()
    else:
        ctx.new_path(); ctx.arc(fx, my - 10, 29, 0, PI); ctx.close_path()
        rgb(ctx, INK); ctx.fill_preserve()
        ctx.save(); ctx.clip()
        ctx.new_path(); ctx.arc(fx, my + 18, 15, 0, 2 * PI); rgb(ctx, ACC); ctx.fill()
        rgb(ctx, (255, 255, 255)); ctx.rectangle(fx - 29, my - 10, 58, 9); ctx.fill()
        ctx.restore()
    # sweat or sparkle
    if effort > 0.3:
        n = 1 + int(effort * 2.2)
        for i in range(n):
            f = (t * 1.3 + i * 0.37) % 1
            sx = -1 if side or i % 2 == 0 else 1
            drop(ctx, sx * (R + 22 + i * 6), -36 + i * 34 + f * 34, 1 - f * 0.9)
    elif effort < 0.1:
        k = 0.6 + 0.4 * abs(math.sin(t * 5))
        sparkle(ctx, R + 28, -R + 4, 26 * k)
        sparkle(ctx, R + 58, -R + 46, 14 * (1.4 - k))
    ctx.restore()


def draw_prop(ctx, prop):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    rgb(ctx, DIM)
    if prop == "floor":
        ctx.set_line_width(6); ctx.move_to(-420, 16); ctx.line_to(420, 16); ctx.stroke()
    elif prop == "wall":
        ctx.set_line_width(6); ctx.move_to(-420, 16); ctx.line_to(420, 16); ctx.stroke()
        ctx.set_line_width(12); ctx.move_to(-211, 16); ctx.line_to(-211, -540); ctx.stroke()
    elif prop == "bar":
        ctx.set_line_width(18); ctx.move_to(-250, BAR_Y); ctx.line_to(250, BAR_Y); ctx.stroke()


def draw_character(ctx, pz, effort, t):
    draw_prop(ctx, pz["prop"])
    ctx.save()
    if "rot" in pz:
        ang, (px, py) = pz["rot"]
        ctx.translate(px, py); ctx.rotate(ang); ctx.translate(-px, -py)
    draw_parts(ctx, part_list(pz))
    head_details(ctx, pz, effort, t)
    if pz["view"] == "front" and pz["prop"] == "bar":
        # hands grip over the bar
        for arm in (pz["armF"], pz["armB"]):
            hx, hy = arm[-1]
            rgb(ctx, INK); ctx.new_path(); ctx.arc(hx, hy, 24 + O, 0, 2 * PI); ctx.fill()
            rgb(ctx, SKIN); ctx.new_path(); ctx.arc(hx, hy, 24, 0, 2 * PI); ctx.fill()
    ctx.restore()


def frame():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    rgb(ctx, BG)
    ctx.paint()
    return surf, ctx


def place(ctx, floor_y, scale, x_off):
    ctx.save()
    ctx.translate(540 + x_off * scale, floor_y)
    ctx.scale(scale, scale)


def to_pil(surf):
    surf.flush()
    return Image.frombuffer("RGBA", (W, H), bytes(surf.get_data()), "raw", "BGRA", 0, 1).convert("RGB")


# ---------- the videos ----------
VIDEOS = {
    "pushups": dict(pose=pose_pushup, sc=1.25, x=-30, l1="50 PUSH-UPS", cta="YOUR GYM MATE", miles=[
        (1, "It's hard. Arms shake."),
        (7, "Chest and triceps feel firmer."),
        (14, "50 reps takes half the time."),
        (21, "Shoulders sit back. Posture changes."),
        (30, "Shirts fit tighter across the chest.")]),
    "squats": dict(pose=pose_squat, sc=0.95, x=0, l1="100 SQUATS", cta="SOMEONE WHO SKIPS LEGS", miles=[
        (1, "Legs burn after 40."),
        (7, "The soreness is gone."),
        (14, "Stairs feel easier."),
        (21, "Legs and glutes look firmer."),
        (30, "100 reps feels like a warm-up.")]),
    "plank": dict(pose=pose_plank, sc=1.25, x=-24, l1="A 2-MINUTE PLANK", cta="YOUR DESK BUDDY", miles=[
        (1, "Shaking by 45 seconds."),
        (7, "You hold the full 2 minutes."),
        (14, "Core feels tighter all day."),
        (21, "Standing tall feels natural."),
        (30, "Two minutes is easy. Go for 3.")]),
    "deadhang": dict(pose=pose_deadhang, sc=0.95, x=0, l1="A 1-MINUTE DEAD HANG", cta="SOMEONE WITH NO GRIP", miles=[
        (1, "Hands give up at 20 seconds."),
        (7, "Grip gets noticeably stronger."),
        (14, "Shoulders feel looser."),
        (21, "Heavy shopping bags feel lighter."),
        (30, "Your first pull-up feels possible.")]),
    "pullups": dict(pose=pose_pullup, sc=0.95, x=0, l1="10 PULL-UPS", cta="YOUR GYM MATE", miles=[
        (1, "Split into sets of 2 or 3."),
        (7, "Your back is sore in new places."),
        (14, "Every set gets bigger."),
        (21, "Your back looks wider in a T-shirt."),
        (30, "10 in one set? You're close.")]),
    "wallsit": dict(pose=pose_wallsit, sc=1.05, x=70, l1="A 90-SECOND WALL SIT", cta="SOMEONE WHO HATES LEG DAY", miles=[
        (1, "Thighs on fire at 30 seconds."),
        (7, "You make it to a full minute."),
        (14, "Legs stop shaking."),
        (21, "Walking uphill feels easier."),
        (30, "90 seconds. No problem.")]),
}
SEG = 1.5


def effort_for(day):
    return max(0.0, min(1.0, 1 - (day - 1) / 29))


def scene_cta(v, t):
    surf, ctx = frame()
    place(ctx, 1440, 0.95, 0)
    draw_character(ctx, pose_flex(t), 0.0, t)
    ctx.restore()
    im = to_pil(surf)
    d = ImageDraw.Draw(im)
    ctext(d, 230 + (1 - ease(t / 0.25)) * 100, "SEND THIS TO", ANTON, 170, WHITE)
    if t > 0.4:
        b = ease((t - 0.4) / 0.25)
        bw = int(940 * b)
        d.rectangle([(W - bw) // 2, 460, (W + bw) // 2, 680], fill=ACC)
        if b > 0.6:
            box_text(d, 460, 220, v["cta"], ANTON, 160, BG, 860)
    if t > 0.9:
        ctext(d, 720, "and start tomorrow", POP, 64, WHITE)
    if t > 1.3:
        ctext(d, 1500, "Follow for the full 30-day plan", POP, 48, DIM)
    return im
