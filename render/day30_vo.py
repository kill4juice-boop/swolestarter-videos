"""Narration: deep British 'wise mentor' voice, slowed and lowered slightly for a movie-prologue feel."""
import math, os, sys
import numpy as np, soundfile as sf, scipy.signal as sg
from kokoro_onnx import Kokoro

SR = 44100
STRETCH = 1.07          # slower + ~1.2 semitones deeper (formants too -> bigger, older voice)
VOICE = 'bm_lewis'
# name: (text, start time, latest end time)
LINES = {
    'w1': ("Day one. Not a single pull-up.", 0.05, 2.08),
    'w2': ("Zero reps.", 2.16, 3.20),
    'w3': ("But thirty days later... a legend was born.", 3.45, 6.75),
    'w4': ("Ten clean reps.", 7.05, 8.33),
    'w5': ("Day two awaits.", 8.45, 9.93),
}
HERE = os.path.dirname(os.path.abspath(__file__))
k = Kokoro(HERE + '/tts/kokoro-full.onnx', HERE + '/tts/voices.bin')

def trim(x, sr, thr=0.012):
    idx = np.where(np.abs(x) > thr * np.abs(x).max())[0]
    a, b = max(0, idx[0] - int(0.01 * sr)), min(len(x), idx[-1] + int(0.06 * sr))
    return x[a:b]

def gen(txt, speed):
    x, sr = k.create(txt, voice=VOICE, speed=speed, lang='en-gb')
    return trim(np.asarray(x, dtype=np.float64), sr), sr

def process(x, sr):
    n = int(round(len(x) * SR * STRETCH / sr))
    y = sg.resample(x, n)
    y = y / np.abs(y).max()
    b, a = sg.butter(2, 60 / (SR / 2), 'high'); y = sg.lfilter(b, a, y)
    b, a = sg.butter(1, 190 / (SR / 2), 'low'); y = y + 0.45 * sg.lfilter(b, a, y)          # chest
    b, a = sg.butter(2, [2400 / (SR / 2), 5200 / (SR / 2)], 'band'); y = y + 0.22 * sg.lfilter(b, a, y)   # clarity
    b, a = sg.butter(2, 10500 / (SR / 2), 'low'); y = sg.lfilter(b, a, y)
    # gentle compressor (3:1 above threshold), no waveshaping
    b, a = sg.butter(1, 14 / (SR / 2), 'low')
    env = np.sqrt(np.maximum(sg.lfilter(b, a, y * y), 1e-9))
    thr = 0.11
    g = np.where(env > thr, (env / thr) ** (1 / 3.0 - 1), 1.0)
    y = y * g
    y = y / np.sqrt(np.mean(y ** 2)) * 0.14        # same loudness for every line
    pk = np.abs(y).max()
    if pk > 0.97:
        y = y / pk * 0.97
    e = np.ones(len(y)); na, nr = int(0.004 * SR), int(0.03 * SR)
    e[:na] = np.linspace(0, 1, na); e[-nr:] = np.linspace(1, 0, nr)
    return y * e

for name, (txt, t0, t1) in LINES.items():
    x, sr = gen(txt, 0.92)
    d = len(x) / sr * STRETCH
    slot = t1 - t0
    speed = 0.92
    for _ in range(3):                            # only speed up when the line would overrun its slot
        if d <= slot:
            break
        speed = min(1.3, speed * d / slot * 1.02)
        x, sr = gen(txt, speed)
        d = len(x) / sr * STRETCH
    y = process(x, sr)
    sf.write('vo2_%s.wav' % name, y, SR, subtype='PCM_16')
    print('%s speed %.2f  %.2f -> %.2f (limit %.2f)  rms %.1f dB' % (name, speed, t0, t0 + len(y) / SR, t1, 20 * math.log10(np.sqrt(np.mean(y ** 2)))))
