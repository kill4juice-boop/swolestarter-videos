#!/usr/bin/env python3
"""Synthesize the soundtrack for a variant: python3 reflex_audio.py A out.wav"""
import sys, wave
import numpy as np
sys.path.insert(0, ".")
from reflex import VARIANTS, LIGHT_TIMES, COUNT_FRAMES, END_FRAMES, FPS, total_frames

SR = 48000
rng = np.random.default_rng(7)

def t_(dur):
    return np.arange(int(dur * SR)) / SR

def add(buf, sig, at):
    i = int(at * SR)
    j = min(len(buf), i + len(sig))
    if j > i:
        buf[i:j] += sig[: j - i]

def beep(f=880, dur=0.16, vol=0.35):
    t = t_(dur)
    env = np.minimum(1, t / 0.004) * np.exp(-t * 9)
    return vol * env * (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t))

def thump(vol=0.55):
    t = t_(0.35)
    f = 48 + 70 * np.exp(-t * 30)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return vol * np.sin(ph) * np.exp(-t * 11)

def whoosh(dur=0.45, vol=0.4):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    out = np.zeros(n)
    y = 0.0
    for i in range(n):
        a = 0.02 + 0.5 * (i / n)
        y += a * (x[i] - y)
        out[i] = y
    t = np.arange(n) / SR
    env = np.minimum(1, t / 0.03) * np.exp(-t * 6)
    return vol * out / (np.abs(out).max() + 1e-9) * env

def glitch(dur=0.16, vol=0.25):
    t = t_(dur)
    sq = np.sign(np.sin(2 * np.pi * 140 * t))
    nz = rng.standard_normal(len(t)) * 0.5
    env = np.where((t * 40).astype(int) % 2 == 0, 1.0, 0.35) * np.exp(-t * 8)
    return vol * env * (sq * 0.6 + nz)

def tick(vol=0.12):
    t = t_(0.012)
    x = rng.standard_normal(len(t))
    x = np.diff(np.concatenate([[0], x]))
    return vol * x * np.exp(-t * 500)

def ding(vol=0.3):
    t = t_(1.4)
    s = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d)
            for f, a, d in [(1318.5, 1.0, 3.5), (1975.5, 0.55, 4.5), (2637, 0.3, 6)])
    return vol * s * np.minimum(1, t / 0.003)

def pad(dur, freqs, vol):
    t = t_(dur)
    s = sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)
    env = np.minimum(1, t / 0.4) * np.minimum(1, (dur - t) / 0.3)
    return vol * s * env

def build(v):
    cfg = VARIANTS[v]
    go = cfg["go"] / FPS
    end = (cfg["go"] + COUNT_FRAMES) / FPS
    dur = total_frames(v) / FPS
    buf = np.zeros(int(dur * SR) + 1)
    add(buf, pad(go, [55, 82.5, 110], 0.10), 0)
    for lt in LIGHT_TIMES:
        add(buf, beep(), lt)
    # heartbeat while waiting for lights out
    t = LIGHT_TIMES[-1] + 0.45
    while t < go - 0.1:
        add(buf, thump(), t)
        add(buf, thump(0.35), t + 0.16)
        t += 0.62
    if cfg["flick"]:
        add(buf, glitch(), cfg["flick"][0] / FPS)
    add(buf, whoosh(), go)
    k = 0
    while go + k * 2 / FPS < end:
        add(buf, tick(), go + k * 2 / FPS)
        k += 1
    add(buf, ding(), end)
    add(buf, pad(dur - end, [220, 277.2, 329.6], 0.07), end)
    buf /= max(1e-9, np.abs(buf).max()) / 0.89
    return buf

def main():
    v, out = sys.argv[1], sys.argv[2]
    x = build(v)
    st = np.stack([x, x], axis=1)
    data = (st * 32767).astype(np.int16).tobytes()
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data)
    print("wrote", out, len(x) / SR, "s")

if __name__ == "__main__":
    main()
