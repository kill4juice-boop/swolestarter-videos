#!/usr/bin/env python3
"""Original synthesised sound design for the Day 1 vs Day 30 reel (no samples, no copyrighted audio)."""
import math
import wave
import numpy as np
import scipy.signal as sg

from day30_anim import REP_T, T_SLIP1, T_SLIP2, T_IMPACT, T_ZERO, T_CAL0, T_D30, T_SLAM10, T_DROP, T_LAND, T_CTA_IN, T_CROUCH, T_JUMP, T_GRAB, T_PAY

SR = 44100
DUR = 10.0
N = int(DUR * SR)
BUF = np.zeros((2, N + 2 * SR))
REV = np.zeros((2, N + 2 * SR))
rng = np.random.default_rng(11)


def tt(dur):
    return np.arange(int(dur * SR)) / SR


def add(sig, t0, vol=1.0, pan=0.0, rev=0.12):
    if sig.ndim == 1:
        gl, gr = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
        st = np.stack([sig * gl, sig * gr]) * 1.4142
    else:
        st = sig
    i = int(round(t0 * SR))
    if i < 0:
        st = st[:, -i:]
        i = 0
    n = st.shape[1]
    BUF[:, i:i + n] += st * vol
    REV[:, i:i + n] += st * vol * rev


def phase(f):
    return 2 * math.pi * np.cumsum(f) / SR


def sweep(f0, f1, dur, exp=True):
    t = tt(dur)
    u = t / dur
    return f0 * (f1 / f0) ** u if exp else f0 + (f1 - f0) * u


def fade(sig, a=0.004, r=0.01):
    n = len(sig)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    e = np.ones(n)
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] *= np.linspace(1, 0, nr)
    return sig * e


def lp(sig, fc, order=2):
    b, a = sg.butter(order, fc / (SR / 2), 'low')
    return sg.lfilter(b, a, sig)


def hp(sig, fc, order=2):
    b, a = sg.butter(order, fc / (SR / 2), 'high')
    return sg.lfilter(b, a, sig)


def bp(sig, f0, f1, order=2):
    b, a = sg.butter(order, [f0 / (SR / 2), f1 / (SR / 2)], 'band')
    return sg.lfilter(b, a, sig)


def saw(ph, f_max, K=24, bright=None):
    """band-limited saw from a phase array; bright: optional array, harmonics above it roll off."""
    out = np.zeros_like(ph)
    for k in range(1, K + 1):
        if k * f_max > 9000:
            break
        g = 1.0 / k
        if bright is not None:
            g = g / (1 + np.exp((k - bright) / 1.2))
        out += np.sin(k * ph) * g
    return out * 0.6


def noise(dur):
    return rng.standard_normal(int(dur * SR))


# ------------------------------------------------------------ instruments
def kick(vol=1.0, dur=0.20):
    t = tt(dur)
    f = 48 + 120 * np.exp(-t * 38)
    s = np.sin(phase(f)) * np.exp(-t * 15)
    s += hp(noise(dur), 3000) * np.exp(-t * 400) * 0.25
    return fade(np.tanh(s * 1.6) * vol, 0.001, 0.02)


def thud(dur=0.42, f_lo=42, f_hi=95, dec=9):
    t = tt(dur)
    f = f_lo + f_hi * np.exp(-t * 20)
    s = np.sin(phase(f)) * np.exp(-t * dec)
    s += lp(noise(dur), 500) * np.exp(-t * 35) * 0.9
    return fade(np.tanh(s * 1.5), 0.001, 0.03)


def boing(dur=0.6, f0=185):
    t = tt(dur)
    f = f0 * (1 + 0.6 * np.exp(-t * 6.5) * np.sin(2 * math.pi * 8.5 * t))
    ph = phase(f)
    s = (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)) * np.exp(-t * 5.5)
    return fade(s, 0.003, 0.05)


def whistle(f0, f1, dur, vib=0.03):
    t = tt(dur)
    f = sweep(f0, f1, dur) * (1 + vib * np.sin(2 * math.pi * 11 * t))
    ph = phase(f)
    s = np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)
    s += bp(noise(dur), 1500, 6000) * 0.05
    return fade(s, 0.012, 0.035)


def pop(f0=380, f1=1350, dur=0.07):
    t = tt(dur)
    s = np.sin(phase(sweep(f0, f1, dur))) * np.exp(-t * 40)
    return fade(s, 0.0015, 0.01)


def tick(f=1300, dur=0.05):
    t = tt(dur)
    s = (np.sin(2 * math.pi * f * t) + 0.45 * np.sin(2 * math.pi * f * 1.62 * t)) * np.exp(-t * 85)
    return fade(s, 0.0008, 0.005)


def bell(f, dur=0.7, dec=1.0):
    t = tt(dur)
    s = np.zeros_like(t)
    for r, a, d in ((1, 1.0, 6), (2.0, 0.55, 9), (3.01, 0.28, 13), (4.2, 0.14, 18), (5.43, 0.07, 24)):
        if f * r < 15000:
            s += a * np.sin(2 * math.pi * f * r * t) * np.exp(-t * d * dec)
    return fade(s * 0.6, 0.0012, 0.03)


def stacc(f, dur=0.2, cutoff=1150):
    t = tt(dur)
    ph = 2 * math.pi * f * t
    s = lp(saw(ph, f, 14), cutoff) * np.exp(-t * 13)
    return fade(s, 0.006, 0.03)


def voice(f, amp, formants=((650, 1.0), (1080, 0.7), (2450, 0.22))):
    """f, amp: arrays. sawtooth 'glottal' source through fixed formants -> strained 'nnghh'."""
    ph = phase(f)
    src = saw(ph, float(np.max(f)), 28)
    out = np.zeros_like(src)
    for fc, g in formants:
        b, a = sg.iirpeak(fc / (SR / 2), 6.0)
        out += sg.lfilter(b, a, src) * g
    return out * amp * 1.6


def creak(dur=0.15):
    t = tt(dur)
    f = 520 + 190 * np.sin(2 * math.pi * 9 * t)
    s = np.sin(phase(f) + 2.6 * np.sin(2 * math.pi * 83 * t))
    s = bp(s, 400, 2600) * np.hanning(len(t))
    return s


def brass(f, dur, vib=0.0):
    t = tt(dur)
    fr = f * (1 + vib * np.sin(2 * math.pi * 5.6 * t) * np.clip((t - 0.12) / 0.2, 0, 1))
    ph = phase(fr)
    bright = 3.0 + 9.0 * np.exp(-t * 9) + 2.0
    s = saw(ph, f * 1.02, 18, bright=bright)
    return fade(s, 0.012, 0.07)


def crash(dur=1.0, dec=5.0):
    t = tt(dur)
    l = hp(noise(dur), 5000) * np.exp(-t * dec)
    r = hp(noise(dur), 5000) * np.exp(-t * dec)
    return fade(np.stack([l, r]), 0.001, 0.05) if False else np.stack([fade(l, 0.001, 0.05), fade(r, 0.001, 0.05)])


def hat(dur=0.04):
    t = tt(dur)
    return fade(hp(noise(dur), 7000) * np.exp(-t * 90), 0.0005, 0.005)


def swish(dur=0.13, lo=1200, hi=7000):
    s = bp(noise(dur), lo, hi) * np.hanning(int(dur * SR)) ** 1.5
    return s


# ------------------------------------------------------------ score
# --- Day 1: sneaky staccato line sinking chromatically, strain voice, creaks
for k, f in enumerate((196.0, 185.0, 174.6, 164.8, 155.6, 146.8)):
    add(stacc(f), 0.0 + 0.22 * k, 0.46, pan=-0.1)
    add(stacc(f / 2, 0.2, 700), 0.0 + 0.22 * k, 0.44)

# strain voice: one continuous take from tau=-0.28 .. 1.12, the head goes at the end of the file (loop pick-up)
t = tt(1.40)
tau = t - 0.28
f = np.where(tau < 0, 140 + (165 - 140) * (tau + 0.28) / 0.28,
             np.where(tau < 0.55, 165 + 75 * (1 - (1 - np.clip(tau / 0.55, 0, 1)) ** 3),
                      np.where(tau < 0.85, 240.0, 240 - 125 * np.clip((tau - 0.85) / 0.27, 0, 1))))
f = f * (1 + 0.035 * np.sin(2 * math.pi * 21 * tau))
amp = np.where(tau < 0, 0.7 * np.clip((tau + 0.28) / 0.28, 0, 1) ** 1.5,
               np.where(tau < 0.55, 0.7 + 0.3 * tau / 0.55,
                        np.where(tau < 0.85, 1.0, 1 - np.clip((tau - 0.85) / 0.27, 0, 1))))
amp = amp * (0.72 + 0.28 * np.sin(2 * math.pi * 21 * tau + 1))
v = voice(f, amp)
i0 = int(0.28 * SR)
add(fade(v[i0:], 0.003, 0.03), 0.0, 0.07)
add(fade(v[:i0], 0.02, 0.001), DUR - 0.28, 0.07)
for tc in (0.12, 0.50, 0.93):
    add(creak(), tc, 0.10, pan=0.25)
# low cinematic drone under the Day 1 prologue (D), slow swell
t = tt(3.45)
dr = np.zeros_like(t)
for fq, g in ((73.42, 1.0), (110.0, 0.6), (146.83, 0.5), (220.0, 0.18)):
    dr += g * saw(2 * math.pi * fq * t + 0.3 * np.sin(2 * math.pi * 0.31 * t), fq, 10, bright=3.0)
dr = lp(dr, 420) * (0.75 + 0.25 * np.sin(2 * math.pi * 0.9 * t))
add(fade(dr, 0.04, 0.35), 0.0, 0.17, rev=0.3)

# --- slipping
add(pop(880, 1760, 0.07), 1.17, 0.18)
for tc in (1.22, 1.32, 1.42):
    add(tick(1250 - (tc - 1.22) * 1500), tc, 0.28, pan=-0.3)
add(pop(), T_SLIP1, 0.5, pan=-0.3)
t = tt(0.27)
add(fade(voice(330 + 60 * t / 0.27 + 22 * np.sin(2 * math.pi * 13 * t), np.ones_like(t), formants=((800, 1.0), (1250, 0.8), (2700, 0.3))), 0.01, 0.03), T_SLIP1 + 0.01, 0.20)
add(pop(), T_SLIP2, 0.5, pan=0.3)
add(whistle(1550, 430, T_IMPACT - T_SLIP2 + 0.01), T_SLIP2, 0.30)

# --- impact, 0 reps
add(thud(), T_IMPACT, 1.0)
add(boing(), T_IMPACT + 0.01, 0.34)
t = tt(0.24)
tom = np.sin(phase(70 + 80 * np.exp(-t * 16))) * np.exp(-t * 12) + hp(noise(0.24), 2000) * np.exp(-t * 60) * 0.35
add(fade(tom, 0.001, 0.02), T_ZERO, 0.7)
# sad trombone "wah-waah"
for t0, dur, fa, fb, vb in ((T_ZERO + 0.07, 0.26, 233.1, 233.1, 0.0), (T_ZERO + 0.34, 0.36, 220.0, 190.0, 0.02)):
    t = tt(dur)
    fr = sweep(fa, fb, dur) * (1 + vb * np.sin(2 * math.pi * 5.5 * t))
    ph = phase(fr)
    raw = saw(ph, 240, 18)
    w = np.sin(math.pi * np.clip(t / dur, 0, 1)) ** 0.7
    s = lp(raw, 520) * (1 - w) + lp(raw, 1700) * w
    add(fade(s, 0.03, 0.07), t0, 0.42, pan=0.1)
for k, tc in enumerate((2.36, 2.50, 2.64)):
    t = tt(0.07)
    ch = np.sin(phase(2400 + 1300 * np.sin(math.pi * t / 0.07))) * np.hanning(len(t))
    add(ch, tc, 0.07, pan=(-0.6 if k % 2 == 0 else 0.6))

# --- calendar: ticks + riser into the DAY 30 slam
for k in range(15):
    tc = 2.90 + k / 30.0
    cl = bp(noise(0.02), 2500, 7000) * np.exp(-tt(0.02) * 220) * 0.8
    add(cl, tc, 0.20, pan=(-0.25 if k % 2 else 0.25))
    add(tick(700 * 1.075 ** k, 0.035), tc, 0.16)
dur = T_D30 - 2.82
t = tt(dur)
u = t / dur
ris = np.zeros_like(t)
for f0 in (150.0, 225.0, 300.0):
    ris += np.sin(phase(f0 * 10 ** u)) / 3
ris *= (0.6 + 0.4 * np.sin(2 * math.pi * (6 + 22 * u) * t)) * u ** 2
ris += hp(noise(dur), 3000) * u ** 2.5 * 0.5
add(fade(ris, 0.01, 0.004), 2.82, 0.28)

# --- DAY 30 slam
t = tt(0.9)
boom = np.tanh(np.sin(phase(40 + 115 * np.exp(-t * 14))) * np.exp(-t * 4.2) * 2.2)
add(fade(boom, 0.001, 0.08), T_D30, 0.85, rev=0.05)
add(crash(1.0, 5.0), T_D30, 0.17)
t = tt(0.65)
stab = np.zeros_like(t)
for fq in (65.4, 130.8, 196.0, 261.6, 329.6):
    stab += saw(2 * math.pi * fq * t, fq, 20)
stab = lp(stab, 2300) * np.exp(-t * 6) / 3
add(fade(stab, 0.004, 0.06), T_D30, 0.42)

# --- reps: kick + rising bell + bass on every clean rep, pad brightening underneath
SCALE = [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5, 1174.7, 1318.5, 1568.0, 2093.0]
for i, T in enumerate(REP_T):
    gap = (REP_T[i + 1] - T) if i < 9 else 0.3
    add(kick(), T, 0.80, rev=0.04)
    add(bell(SCALE[i], 0.75), T, 0.34, pan=(-0.22 if i % 2 == 0 else 0.22), rev=0.3)
    t = tt(min(gap * 0.8, 0.24))
    bs = lp(saw(2 * math.pi * 65.4 * t, 65.4, 16), 420) * np.exp(-t * 7)
    add(fade(bs, 0.004, 0.03), T, 0.55, rev=0.0)
    if i < 9:
        add(hat(), T + gap / 2, 0.11, pan=0.3)
        add(swish(min(0.14, gap * 0.4)), REP_T[i + 1] - min(0.14, gap * 0.4), 0.075, pan=-0.2)
add(swish(0.2), REP_T[0] - 0.22, 0.09)
# final rep: full chord of bells
for fq in (1046.5, 1318.5, 1568.0):
    add(bell(fq, 0.9), REP_T[9], 0.16, rev=0.35)
t0, t1 = REP_T[0], REP_T[9] + 0.05
t = tt(t1 - t0)
u = t / (t1 - t0)
pad = np.zeros_like(t)
for fq in (130.8, 196.0, 261.6, 329.6):
    pad += saw(2 * math.pi * fq * t, fq, 14, bright=1.5 + 10.5 * u ** 1.4)
duck = np.ones_like(t)
for T in REP_T:
    a = t - (T - t0)
    duck *= np.where(a >= 0, 1 - 0.6 * np.exp(-np.clip(a, 0, None) * 14), 1.0)
pad = pad / 4 * (0.25 + 0.75 * u) * duck
add(fade(pad, 0.05, 0.05), t0, 0.26, rev=0.25)

# --- victory
for k, (fq, d) in enumerate(((261.6, 0.10), (329.6, 0.10), (392.0, 0.10), (523.25, 0.80))):
    add(brass(fq, d + 0.02, vib=0.012 if k == 3 else 0), 7.02 + 0.062 * k, 0.33, pan=0.0, rev=0.25)
for fq in (261.6, 329.6, 392.0):
    add(brass(fq, 0.74, vib=0.008), 7.02 + 0.062 * 3, 0.15, rev=0.25)
add(crash(1.0, 4.5), T_SLAM10 - 0.02, 0.15)
t = tt(0.12)
add(np.stack([lp(noise(0.12), 3200) * np.exp(-t * 28), lp(noise(0.12), 3200) * np.exp(-t * 28)]), T_SLAM10 - 0.02, 0.45)
add(thud(0.3, 50, 80, 12), T_SLAM10, 0.55)
add(bell(2093.0, 0.5, 1.6), T_PAY + 0.42, 0.20, rev=0.4)
add(bell(3136.0, 0.4, 1.8), T_PAY + 0.42, 0.10, rev=0.4)
for k, fq in enumerate((2637.0, 3136.0, 3520.0, 4186.0)):
    add(bell(fq, 0.22, 3.0), T_PAY + 0.56 + 0.045 * k, 0.10, pan=0.4, rev=0.4)

# --- drop + CTA
add(whistle(900, 300, T_LAND - T_DROP, vib=0.0), T_DROP, 0.10)
add(thud(0.28, 48, 70, 13), T_LAND, 0.6)
add(pop(), T_CTA_IN, 0.38)
for k, fq in enumerate((783.99, 1046.5, 1318.5)):
    add(bell(fq, 0.7), T_CTA_IN + 0.04 + 0.12 * k, 0.26, pan=(-0.2, 0.0, 0.2)[k], rev=0.35)
t = tt(0.86)
padc = np.zeros_like(t)
for fq in (130.8, 196.0, 261.6, 329.6):
    padc += saw(2 * math.pi * fq * t, fq, 10, bright=4.0)
add(fade(padc / 4, 0.06, 0.25), T_CTA_IN, 0.12, rev=0.3)
add(kick(), T_CTA_IN + 0.04, 0.5)
add(kick(), T_CTA_IN + 0.40, 0.45)

# --- loop: crouch, jump, rewind blips, grab
t = tt(0.09)
add(fade(np.sin(phase(sweep(320, 170, 0.09))), 0.004, 0.02), T_CROUCH, 0.16)
add(whistle(480, 1500, T_GRAB - T_JUMP, vib=0.0), T_JUMP, 0.22)
for k in range(10):
    add(bell(SCALE[9 - k], 0.09, 4.0), 9.46 + 0.036 * k, 0.10, pan=(0.3 if k % 2 else -0.3))
t = tt(0.16)
clank = sum(np.sin(2 * math.pi * fq * t) * np.exp(-t * dd) for fq, dd in ((690, 26), (1130, 32), (1870, 40))) / 3
add(fade(clank, 0.0008, 0.02), T_GRAB - 0.01, 0.30, pan=0.0)
add(thud(0.2, 60, 60, 16), T_GRAB - 0.01, 0.30)

# ------------------------------------------------------------ master
ir_n = int(0.38 * SR)
ir = np.stack([rng.standard_normal(ir_n), rng.standard_normal(ir_n)]) * np.exp(-np.arange(ir_n) / SR * 13)
ir[:, :int(0.008 * SR)] = 0
# --- narration: placed on the beats, sound effects duck underneath it
VO_LINES = [('w1', 0.05), ('w2', 2.16), ('w3', 3.45), ('w4', 7.05), ('w5', 8.45)]
VOB = np.zeros(BUF.shape[1])
duck = np.zeros(BUF.shape[1])
for name, t0 in VO_LINES:
    wv = wave.open('vo2_%s.wav' % name)
    x = np.frombuffer(wv.readframes(wv.getnframes()), '<i2').astype(float) / 32768
    assert wv.getframerate() == SR                 # already processed in vo.py
    i = int(t0 * SR)
    VOB[i:i + len(x)] += x
    duck[max(0, i - int(0.04 * SR)):i + len(x) + int(0.08 * SR)] = 1.0
    print('vo', name, '%.2f-%.2f' % (t0, t0 + len(x) / SR))
k = np.hanning(int(0.09 * SR)); k /= k.sum()
duck = np.convolve(duck, k, mode='same')
gain_fx = 1.0 - 0.52 * duck
VO_GAIN = 2.3
vo_st = np.stack([VOB, VOB]) * VO_GAIN
fx_rms = np.sqrt(np.mean((BUF * gain_fx)[:, duck > 0.9] ** 2)); vo_rms = np.sqrt(np.mean(vo_st[:, duck > 0.9] ** 2))
print('during speech: voice %.1f dB, effects %.1f dB' % (20 * math.log10(vo_rms), 20 * math.log10(fx_rms)))
mix = BUF * gain_fx + vo_st
# hall reverb on the voice only: the 'movie opening' space
hall_n = int(1.5 * SR)
hall = np.stack([rng.standard_normal(hall_n), rng.standard_normal(hall_n)]) * np.exp(-np.arange(hall_n) / SR * 4.2)
hall[:, :int(0.035 * SR)] = 0
for ch in range(2):
    wet = hp(sg.fftconvolve(VOB * VO_GAIN, lp(hall[ch], 4800), mode='full')[:BUF.shape[1]], 180)
    wet *= (np.sqrt(np.mean((VOB * VO_GAIN) ** 2)) / np.sqrt(np.mean(wet ** 2))) * 10 ** (-12.5 / 20)   # hall sits 12.5 dB under the voice
    mix[ch] += wet
for ch in range(2):
    wet = sg.fftconvolve(REV[ch], lp(ir[ch], 6000), mode='full')[:BUF.shape[1]]
    mix[ch] += hp(wet, 250) * 0.045
mix = mix[:, :N]
b, a = sg.butter(2, 28 / (SR / 2), 'high')
mix = sg.lfilter(b, a, mix, axis=1)
mix = np.tanh(mix * 1.25) / np.tanh(1.25)
peak = np.max(np.abs(mix))
mix = mix / peak * 0.62
n_in, n_out = int(0.003 * SR), int(0.012 * SR)
mix[:, :n_in] *= np.linspace(0, 1, n_in)
mix[:, -n_out:] *= np.linspace(1, 0, n_out)
pcm = (np.clip(mix, -1, 1).T * 32767).astype('<i2')
with wave.open('audio.wav', 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
rms = np.sqrt(np.mean(mix ** 2))
print('peak before norm %.2f  rms %.1f dBFS  samples %d' % (peak, 20 * math.log10(rms), mix.shape[1]))
