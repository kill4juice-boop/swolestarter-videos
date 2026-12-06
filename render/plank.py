"""PLANK WITH HIM: don't quit before he does. swolestarter challenge-along Reel, 1080x1920, 30 fps.
Real-time 20 s plank countdown, a rank every 4 s, voice coaching cues, FAKE ENDING at FINAL BOSS,
then "WAIT... BONUS ROUND" (10 more seconds) to unlock SWOLE GOD. Viewers have to watch to the end to finish.
Reuses the swolestarter sprites from facts3.py. Pillow + kokoro voiceover (bm_george) + series sound kit (make3).
usage (from render/): python plank.py -> OUT_DIR/plank-with-him.mp4  |  PREVIEW=1,10 python plank.py
"""
import json, math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw
import make3 as M
import facts3 as X

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("OUT_DIR", "out_plank"))
os.makedirs(OUT, exist_ok=True)
FINAL = os.path.join(OUT, "plank-with-him.mp4")
SR, W, H, FPS, PI = M.SR, X.W, X.H, X.FPS, math.pi
ANTON, POP_B = X.ANTON, X.POP_B
F, fit, ctext, box_text, ease, shake, bg = X.F, X.fit, X.ctext, X.box_text, X.ease, X.shake, X.bg
ACC, INK, WHITE, DIM, TRACK, GOLD, RED = X.ACC, X.INK, X.WHITE, X.DIM, X.TRACK, X.GOLD, X.RED

MAIN, BONUS = 20.0, 10.0
TIERS = [  # (seconds held, name, colour)
    (0, "NPC", (150, 152, 165)),
    (4, "GYM RAT", (214, 134, 62)),
    (8, "BEAST", (205, 212, 224)),
    (12, "MACHINE", GOLD),
    (16, "LEGEND", (70, 224, 200)),
    (20, "FINAL BOSS", (255, 64, 40)),
    (30, "SWOLE GOD", (190, 112, 255)),
]
VO_LINES = [
    "Get in a plank with him. Don't quit before he does. Go!",   # 0 hook
    "Hips up. Core tight.",                                       # 1
    "Breathe.",                                                   # 2
    "Halfway!",                                                   # 3
    "Don't quit now.",                                            # 4
    "Three!",                                                     # 5
    "Final boss!",                                                # 6
    "Wait. Bonus round. Ten more seconds.",                       # 7
    "Still here? Respect.",                                       # 8
    "Last few seconds!",                                          # 9
    "Three!",                                                     # 10 (unused, kept for indexes)
    "Swole god!",                                                 # 11
    "Comment how far you got. Then send this to the mate who quits first.",  # 12
    "Two!",                                                       # 13
    "One!",                                                       # 14
]
VO_SPEED = [1.3, 1.2, 1.1, 1.2, 1.2, 1.1, 1.2, 1.25, 1.2, 1.25, 1.1, 1.1, 1.3, 1.1, 1.1]
# coaching cues: (phase, seconds into phase, vo index, on-screen text)
CUES = [
    ("main", 2.0, 1, "HIPS UP. CORE TIGHT."),
    ("main", 6.0, 2, "BREATHE."),
    ("main", 10.0, 3, "HALFWAY!"),
    ("main", 14.0, 4, "DON'T QUIT NOW."),
    ("bonus", 2.5, 8, "STILL HERE? RESPECT."),
    ("bonus", 5.5, 9, "LAST FEW SECONDS!"),
]

def make_vo():
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly
    k = Kokoro(os.path.join(HERE, "tts", "kokoro.onnx"), os.path.join(HERE, "tts", "voices.bin"))
    lens = []
    for i, line in enumerate(VO_LINES):
        try:
            s, sr = k.create(line, voice=M.VOICE, speed=VO_SPEED[i], lang="en-gb", sentence_pause=0.12, clause_pause=0.05)
        except TypeError:
            s, sr = k.create(line, voice=M.VOICE, speed=VO_SPEED[i], lang="en-gb")
        s = np.asarray(s, dtype=np.float64)
        idx = np.where(np.abs(s) > 0.02)[0]
        s = s[max(0, idx[0] - 300): idx[-1] + 900]
        s = resample_poly(s, SR, sr)
        s = s / (np.max(np.abs(s)) + 1e-9) * 0.9
        np.save(os.path.join(OUT, f"vo_{i}.npy"), s)
        lens.append(len(s) / SR)
    ph = dict(hook=max(2.6, lens[0] + 0.15), main=MAIN, boss=max(1.3, lens[6] + 0.5),
              intro=max(1.7, lens[7] + 0.2), bonus=BONUS, end=max(3.0, lens[12] + 0.4))
    tl = dict(phases=ph, vo=lens)
    json.dump(tl, open(os.path.join(OUT, "timeline.json"), "w"))
    print("total %.2fs" % sum(ph.values()), {a: round(b, 2) for a, b in ph.items()}, [round(x, 2) for x in lens], flush=True)
    return tl

ORDER = ("hook", "main", "boss", "intro", "bonus", "end")

def phase_at(tl, T):
    t0 = 0.0
    for name in ORDER:
        d = tl["phases"][name]
        if T < t0 + d or name == ORDER[-1]:
            return name, T - t0, d
        t0 += d

def phase_start(tl, name):
    return sum(tl["phases"][n] for n in ORDER[:ORDER.index(name)])

def held(name, lt):
    """seconds of plank held so far (for ranks)."""
    if name == "hook":
        return 0.0
    if name == "main":
        return lt
    if name in ("boss", "intro"):
        return MAIN
    if name == "bonus":
        return MAIN + lt
    return MAIN + BONUS

def tier_of(h, name):
    if name == "end":
        return len(TIERS) - 1
    ti = 0
    for i, (lo, _, _) in enumerate(TIERS):
        if h >= lo - 1e-6:
            ti = i
    if name == "bonus" and ti == len(TIERS) - 1:
        ti = len(TIERS) - 2
    return ti

def tier_times(tl):
    out, last = {}, -1
    for f in range(int(sum(tl["phases"].values()) * FPS)):
        T = f / FPS
        nm, lt, _ = phase_at(tl, T)
        ti = tier_of(held(nm, lt), nm)
        if ti != last:
            out[ti] = T
            last = ti
    return out

def cue_times(tl):
    return [(phase_start(tl, ph) + at, vi, txt) for (ph, at, vi, txt) in CUES]

PLANK = X.PLANK
HAPPY = X.SPR["end"]
SHOCK = X.SPR["shock"]

def draw_plank(img, t, effort, crown=False, flop=0.0):
    spr = PLANK[1 if (effort > 0.5 and (t * 3) % 2 > 1) else 0]
    sc = 1.2
    s = spr.resize((int(spr.width * sc), int(spr.height * sc)), Image.LANCZOS)
    if flop > 0:
        s = s.rotate(-7 * flop, resample=Image.BICUBIC, expand=True)
    amp = 1 + 7 * effort
    jx, jy = shake(t, amp), shake(t + 3.1, amp * 0.6)
    ground = 1420 + 26 * flop
    img.alpha_composite(s, (int(540 - s.width / 2 + jx), int(ground - s.height + jy)))
    d = ImageDraw.Draw(img)
    hx, hy = 540 - s.width / 2 + 522 * sc + jx, ground - s.height + (280 - 166) * sc + jy
    for i in range(1 + int(effort * 4)):
        u = ((t * 1.4 + i * 0.27) % 1.0)
        x, y = hx + 70 + i * 20, hy - 30 + u * 70
        d.ellipse((x - 7, y - 6, x + 7, y + 8), fill=(127, 182, 240))
    if crown:
        X.draw_crown(d, hx, hy - 62 * sc, 74, 46, ow=4)

def scene(tl, T, tt, cues):
    name, lt, D = phase_at(tl, T)
    h = held(name, lt)
    ti = tier_of(h, name)
    tcol = TIERS[ti][2]
    bonus_mode = name in ("intro", "bonus")
    glow_col = (190, 112, 255) if (bonus_mode or name == "end") else (GOLD if name == "boss" else tcol)
    img = bg(glow_col, 1250, 700, 0.14 + 0.03 * ti if name != "boss" else 0.4)
    since = T - tt.get(ti, -9)
    if 0 <= since < 0.16 and name != "hook":
        img.alpha_composite(Image.new("RGBA", (W, H), tcol + (int(60 * (1 - since / 0.16)),)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((140, 1408, 940, 1432), 10, fill=(60, 64, 120), outline=(20, 20, 22), width=3)
    # the character
    if name == "hook":
        if lt < 1.2:
            X.put(img, SHOCK, 540, 1430, 1.05)
        else:
            draw_plank(img, T, 0.0)
    elif name == "main":
        draw_plank(img, T, min(1, lt / MAIN) * 0.8)
    elif name == "boss":
        draw_plank(img, T, 0.3, crown=True)
    elif name == "intro":
        draw_plank(img, T, 0.9)
    elif name == "bonus":
        draw_plank(img, T, 0.85 + 0.15 * lt / BONUS)
    else:
        if lt < 0.5:
            draw_plank(img, T, 0.2, flop=ease(lt / 0.4))
        else:
            X.put(img, HAPPY, 540, 1430, 1.05)
            d = ImageDraw.Draw(img)
            X.draw_crown(d, 540, 1430 - 540 * 1.05 + (190 - 62) * 1.05 - 0, 100, 62, ow=4)
    d = ImageDraw.Draw(img)
    # header
    X.pill(d, 108, "PLANK CHALLENGE")
    if name == "hook":
        k1, k2 = ease(lt / 0.2), ease((lt - 0.12) / 0.2)
        ctext(d, 214 + (1 - k1) * 30, "PLANK WITH HIM", ANTON, 140, WHITE)
        if k2 > 0:
            bw = int(900 * k2)
            d.rectangle(((W - bw) // 2, 400, (W + bw) // 2, 540), fill=ACC)
            if k2 > 0.6:
                box_text(d, 400, 140, "DON'T QUIT BEFORE HE DOES", 104, INK, 840)
        if lt > 0.8:
            ctext(d, 600, "BET YOU CAN'T FINISH THIS", ANTON, 72, GOLD)
        go = phase_start(tl, "main") - 0.6
        if T > go:
            k = ease((T - go) / 0.2)
            f = F(ANTON, 260 * (0.6 + 0.4 * k))
            bb = d.textbbox((0, 0), "GO!", font=f)
            d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], 900 - (bb[1] + bb[3]) / 2), "GO!", font=f, fill=GOLD)
    else:
        if not bonus_mode:
            ctext(d, 204, "DON'T QUIT BEFORE HE DOES", ANTON, 66, DIM)
        # big countdown
        if name == "main":
            rem = MAIN - lt
        elif name == "bonus":
            rem = BONUS - lt
        elif name == "intro":
            rem = BONUS
        else:
            rem = 0.0
        secs = int(math.ceil(rem - 1e-6))
        txt = "0:%02d" % secs
        col = RED if (bonus_mode or (name == "main" and rem <= 5.0)) else (GOLD if name in ("boss", "end") else WHITE)
        pulse = 1.0
        if name in ("main", "bonus") and rem <= 3.0:
            frac = rem - math.floor(rem)
            pulse = 1 + 0.12 * frac
        fc = F(ANTON, 300 * pulse)
        bb = d.textbbox((0, 0), txt, font=fc)
        d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], 600 - bb[3] + (bb[3] - bb[1]) * (pulse - 1) / 2), txt, font=fc, fill=col)
        if bonus_mode:
            d.rounded_rectangle((300, 196, 780, 266), 18, fill=(190, 112, 255))
            box_text(d, 196, 70, "BONUS ROUND", 60, INK, 440)
        # tier row
        tname = TIERS[ti][1]
        fn = fit(tname, ANTON, 92, 640)
        tw = d.textlength(tname, font=fn)
        br, cy = 40, 676
        x0 = (W - (2 * br + 26 + tw)) / 2
        d.polygon(X_hex(x0 + br, cy, br + 5), fill=(245, 245, 245))
        d.polygon(X_hex(x0 + br, cy, br * (1 + 0.25 * math.sin(PI * min(1.0, max(0, since) / 0.25)))), fill=tcol)
        nb = d.textbbox((0, 0), tname, font=fn)
        d.text((x0 + 2 * br + 26 - nb[0], cy - (nb[1] + nb[3]) / 2), tname, font=fn, fill=tcol)
        w_, gap = 112, 10
        lx = (W - (len(TIERS) * w_ + (len(TIERS) - 1) * gap)) / 2
        for j in range(len(TIERS)):
            d.rounded_rectangle((lx + j * (w_ + gap), 740, lx + j * (w_ + gap) + w_, 764), 9,
                                fill=TIERS[j][2] if j <= ti else TRACK)
    # coaching cue / banners in the middle
    mid = None
    for (at, vi, txt) in cues:
        if txt and at <= T < at + 2.4:
            mid = (txt, T - at)
    if name == "boss":
        mid = ("FINAL BOSS!", lt)
    if name == "intro":
        mid = ("WAIT...", lt) if lt < 0.6 else ("10 MORE SECONDS", lt - 0.6)
    if name in ("main", "bonus"):
        rem = (MAIN if name == "main" else BONUS) - lt
        if rem <= 3.0:
            mid = (str(int(math.ceil(rem))), rem - math.floor(rem))
    if mid:
        txt, age = mid
        k = ease(age / 0.15) if age >= 0 else 0
        big = txt.isdigit()
        f = fit(txt, ANTON, 240 if big else 120, 960)
        sc = 1.0 + 0.35 * (1 - k)
        lay = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        bb = ld.textbbox((0, 0), txt, font=f)
        tx, ty = (W - (bb[2] - bb[0])) / 2 - bb[0], 150 - (bb[1] + bb[3]) / 2
        for ox, oy in ((-5, 0), (5, 0), (0, -5), (0, 5), (4, 4), (-4, 4), (4, -4), (-4, -4)):
            ld.text((tx + ox, ty + oy), txt, font=f, fill=(12, 12, 14, 255))
        mcol = GOLD if name in ("boss", "end") else ((190, 112, 255) if bonus_mode else WHITE)
        if big:
            mcol = RED
        ld.text((tx, ty), txt, font=f, fill=mcol)
        lay = lay.resize((int(W * sc), int(300 * sc)), Image.LANCZOS)
        img.alpha_composite(lay, (int(540 - lay.width / 2), int(930 - lay.height / 2)))
        d = ImageDraw.Draw(img)
    if name == "boss" or name == "end":
        X_confetti(img, T - phase_start(tl, name))
        d = ImageDraw.Draw(img)
    # bottom text
    if name == "hook":
        ctext(d, 1500, "Get in position. Timer starts on GO.", POP_B, 46, WHITE)
    elif name == "main":
        ctext(d, 1500, "Comment the rank you reached.", POP_B, 48, WHITE)
    elif name == "boss":
        ctext(d, 1500, "You made it... or did you?", POP_B, 50, WHITE)
    elif name in ("intro", "bonus"):
        ctext(d, 1500, "Only for the ones still holding.", POP_B, 48, (200, 160, 255))
    else:
        if lt > 0.6:
            ctext(d, 1500, "Comment how far you got", POP_B, 56, WHITE)
            ctext(d, 1576, "Send this to the mate who quits first", POP_B, 44, GOLD)
    return img

def X_hex(cx, cy, r):
    return [(cx + r * math.cos(math.radians(90 + 60 * i)), cy + r * math.sin(math.radians(90 + 60 * i))) for i in range(6)]

def X_confetti(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    cols = [GOLD, (255, 64, 40), (96, 180, 255), (70, 224, 200), WHITE, (190, 112, 255)]
    for k in range(60):
        rnd = random.Random(k * 17)
        x0, vy = rnd.uniform(0, W), rnd.uniform(500, 900)
        y = -40 + vy * t + rnd.uniform(-300, 0)
        if y < -40 or y > H:
            continue
        x = x0 + math.sin(t * rnd.uniform(2, 5) + k) * 40
        a = t * rnd.uniform(4, 9) + k
        pts = [(x + w_ * math.cos(a) - h_ * math.sin(a), y + w_ * math.sin(a) + h_ * math.cos(a)) for (w_, h_) in
               ((8, 4), (-8, 4), (-8, -4), (8, -4))]
        ld.polygon(pts, fill=rnd.choice(cols))
    img.alpha_composite(lay)

# ---------- audio ----------
def beep(freq, dur=0.12):
    t = M.tv(dur)
    return np.sin(2 * np.pi * freq * t) * np.minimum(1, t * 400) * np.exp(-t * 18) * 0.5

def build_audio(tl, total, tt, cues):
    n = int(total * SR) + 1
    music, sfx, vo = np.zeros(n), np.zeros(n), np.zeros(n)
    st = {nm: phase_start(tl, nm) for nm in ORDER}
    beat = 0.4
    roots = [-31, -34, -29, -27]
    melody = [12, 19, 15, 19, 12, 17, 15, 10]
    b = 0
    while b * beat < total:
        at = b * beat
        if st["intro"] - 0.02 <= at < st["intro"] + 0.6:   # music stops dead on "WAIT"
            b += 1
            continue
        bar, pos = divmod(b, 4)
        root = roots[bar % 4] + (3 if st["intro"] <= at < st["end"] else 0)
        for e in range(2):
            M.put(music, M.pluck(M.hz(root + 36 + melody[(b * 2 + e) % 8])), at + e * beat / 2, 0.55)
        if at >= st["main"] - 1e-6:
            hot = (st["main"] + MAIN - 6 <= at < st["boss"]) or (st["bonus"] <= at < st["end"])
            if pos in (0, 2) or hot:
                M.put(music, M.k808(M.hz(root), beat * 1.4), at, 1.0)
            if pos in (1, 3):
                M.put(music, M.snare(), at, 1.0)
                M.put(music, M.clap(), at, 1.0)
            steps = 4 if hot else 2
            for s in range(steps):
                M.put(music, M.hat(), at + s * beat / steps, 1.0 if s % 2 == 0 else 0.7)
        else:
            M.put(music, M.hat(), at + beat / 2, 0.6)
        b += 1
    M.put(music, M.riser(4.0), st["main"] + MAIN - 4.0, 0.6)
    M.put(music, M.riser(3.0), st["bonus"] + BONUS - 3.0, 0.7)
    # a tick every second of the plank, beeps on the last 3
    for ph, dur in (("main", MAIN), ("bonus", BONUS)):
        for s in range(int(dur)):
            at = st[ph] + s
            rem = dur - s
            if rem <= 3:
                M.put(sfx, beep(880), at, 1.0)
            else:
                M.put(sfx, M.tick(), at, 0.8)
        M.put(sfx, beep(1320, 0.4), st[ph] + dur, 1.0)
    for ti, T in tt.items():
        if T > st["main"] + 0.1:
            M.put(sfx, M.whoosh(0.16), max(0, T - 0.1), 0.5)
            M.put(sfx, M.ding(M.hz(-3 + 2 * ti)), T + 0.02, 0.6)
    M.put(sfx, M.impact(), 0.0, 0.5)
    M.put(sfx, M.impact(), st["main"] - 0.05, 0.9)          # GO
    M.put(sfx, M.impact(), st["boss"], 1.0)
    M.put(sfx, M.sparkle(M.hz(15)), st["boss"] + 0.15, 0.8)
    M.put(sfx, M.impact(), st["intro"], 1.0)                 # WAIT
    M.put(sfx, M.impact(), st["end"], 1.0)
    M.put(sfx, M.sparkle(M.hz(19)), st["end"] + 0.5, 0.9)
    vo_at = {0: 0.05, 6: st["boss"] + 0.08, 7: st["intro"] + 0.05, 11: st["end"] + 0.55,
             12: st["end"] + 0.55 + tl["vo"][11] + 0.15}
    for (at, vi, txt) in cues:
        vo_at[vi] = at + 0.02
    for vi, at in vo_at.items():
        M.put(vo, np.load(os.path.join(OUT, f"vo_{vi}.npy")), at, 1.0)
    for ph, dur in (("main", MAIN), ("bonus", BONUS)):   # "three", "two", "one" exactly on the last seconds
        for k_, vi in enumerate((5, 13, 14)):
            M.put(vo, np.load(os.path.join(OUT, f"vo_{vi}.npy")), st[ph] + dur - 3 + k_ + 0.02, 1.0)
    env = M.lp(np.abs(vo), 0.0015)
    env = env / (env.max() + 1e-9)
    duck = 1 - 0.55 * np.clip(env * 3, 0, 1)
    mix = music * 0.5 * duck + sfx * 0.6 * (1 - 0.3 * np.clip(env * 3, 0, 1)) + vo
    fl = int(0.25 * SR)
    mix[-fl:] *= np.linspace(1, 0, fl)
    mix = np.tanh(mix * 1.2)
    mix /= np.max(np.abs(mix)) / 0.89
    out = os.path.join(OUT, "plank.wav")
    pcm = (np.stack([mix, mix], 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out

def render(tl):
    total = tl["phases"]
    total = sum(total.values())
    nf = int(round(total * FPS))
    tt, cues = tier_times(tl), cue_times(tl)
    vtmp = os.path.join(OUT, "video.part.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", vtmp], stdin=subprocess.PIPE)
    for f in range(nf):
        p.stdin.write(scene(tl, f / FPS, tt, cues).convert("RGB").tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("video encode failed")
    wav = build_audio(tl, nf / FPS, tt, cues)
    ftmp = os.path.join(OUT, "final.part.mp4")
    rc = subprocess.call(["ffmpeg", "-y", "-loglevel", "error", "-i", vtmp, "-i", wav, "-map", "0:v", "-map", "1:a",
                          "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", ftmp])
    if rc != 0:
        sys.exit("mux failed")
    os.replace(ftmp, FINAL)
    print("ok", FINAL, "%.2fs" % (nf / FPS))

if __name__ == "__main__":
    tlp = os.path.join(OUT, "timeline.json")
    tl = json.load(open(tlp)) if (os.environ.get("REUSE_VO") and os.path.exists(tlp)) else make_vo()
    if os.environ.get("PREVIEW"):
        tt, cues = tier_times(tl), cue_times(tl)
        for s_ in os.environ["PREVIEW"].split(","):
            scene(tl, float(s_), tt, cues).convert("RGB").save(os.path.join(OUT, "still_%05.2f.png" % float(s_)))
        sys.exit(0)
    render(tl)
