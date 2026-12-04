"""Focus Rank Check #3: count the push-ups, 8 ranks from 1.0x to 4.0x, a crown flies past at Diamond.
Answer: 26 reps. Draws focus3.html frame by frame in headless Chromium, adds a synthesized soundtrack,
and writes out_focus3/focus-rank-check-3.mp4 (1080x1920, 30 fps, 13 s)."""
import os, subprocess, wave
import numpy as np
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out_focus3'); os.makedirs(OUT, exist_ok=True)
FPS = 30

def render_video():
    parts = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--allow-file-access-from-files'])
        pg = b.new_page(viewport={'width': 1080, 'height': 1920}, device_scale_factor=1)
        pg.goto('file://' + os.path.join(HERE, 'focus3.html')); pg.evaluate('window.ready')
        T = pg.evaluate('window.TIMES'); N = round(T['TEND'] * FPS)
        scenes = {0: [], 1: [], 2: []}
        for k in range(N):
            t = k / FPS; scenes[0 if t < T['TC'] else (1 if t < T['TE1'] else 2)].append(k)
        for si, frames in scenes.items():
            tmp, final = os.path.join(OUT, f'scene{si}.tmp.mp4'), os.path.join(OUT, f'scene{si}.mp4')
            ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-',
                                   '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS), tmp], stdin=subprocess.PIPE)
            for k in frames:
                pg.evaluate(f'draw({k / FPS})'); ff.stdin.write(pg.screenshot(type='jpeg', quality=92))
            ff.stdin.close()
            if ff.wait() != 0: raise SystemExit(f'scene {si} failed')
            os.replace(tmp, final); parts.append(final)
        b.close()
    lst = os.path.join(OUT, 'list.txt')
    with open(lst, 'w') as f: f.writelines(f"file '{x}'\n" for x in parts)
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', os.path.join(OUT, 'video.mp4')])

def render_audio():
    SR = 44100; DUR = 13.0; n = int(SR * DUR); L = np.zeros(n)
    ranks = [(0, 1.6, 110), (1.6, 2.88, 118), (2.88, 3.9467, 126), (3.9467, 5.1467, 140), (5.1467, 6.2667, 152), (6.2667, 7.2, 164), (7.2, 8.1143, 176), (8.1143, 9.3143, 192)]
    TC = 9.3143; TE1 = 11.0143
    rng = np.random.default_rng(3)
    def add(sig, t0, gain=1.0):
        i = int(t0 * SR); j = min(n, i + len(sig))
        if 0 <= i < n: L[i:j] += sig[:j - i] * gain
    def env(d, a=0.002, dec=0.1):
        t = np.arange(int(d * SR)) / SR; return t, np.minimum(1, t / a) * np.exp(-t / dec)
    def kick():
        t, e = env(0.35, 0.001, 0.12); f = 50 + 90 * np.exp(-t / 0.03); return np.sin(2 * np.pi * np.cumsum(f) / SR) * e
    def hat():
        t, e = env(0.05, 0.0005, 0.012); x = rng.standard_normal(len(t)); x = np.diff(np.concatenate([[0], x])); return x * e * 0.5
    def ding(freqs, dec=0.28):
        t, e = env(0.6, 0.002, dec); return sum(np.sin(2 * np.pi * f * t) * (0.6 ** i) for i, f in enumerate(freqs)) * e
    def whoosh(d=0.25, f0=400, f1=4000):
        m = int(d * SR); x = rng.standard_normal(m); out = np.zeros(m); y = 0
        fc = np.geomspace(f0, f1, m); a = np.exp(-2 * np.pi * fc / SR)
        for k in range(m): y = a[k] * y + (1 - a[k]) * x[k]; out[k] = y
        return out * np.sin(np.linspace(0, np.pi, m)) ** 2 * 3
    def bass(f, d):
        t, e = env(d, 0.004, d * 0.5); return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * e
    K = kick(); Hh = hat(); t = 0.0; beat = 0; notes = [55, 55, 65.4, 49]
    for (a, b, bpm) in ranks:                     # beat speeds up rank by rank
        spb = 60 / bpm
        if t < a: t = a
        while t < b - 1e-6:
            add(K, t, 0.9); add(bass(notes[beat % 4], spb * 0.9), t, 0.35); add(Hh, t + spb / 2, 0.5)
            if bpm >= 150: add(Hh, t + spb / 4, 0.3); add(Hh, t + 3 * spb / 4, 0.3)
            t += spb; beat += 1
    tt = np.arange(int(TC * SR)) / SR             # tension riser
    ph = 2 * np.pi * np.cumsum(np.geomspace(180, 720, len(tt))) / SR
    L[:len(tt)] += (2 * ((ph / (2 * np.pi)) % 1) - 1) * 0.05 * (0.3 + 0.7 * tt / TC)
    for i, (a, b, bpm) in enumerate(ranks):       # rank-up cues
        if i == 0: continue
        g = 1.0 if i == 5 else 0.6
        add(ding([1568, 2093, 3136]), a, 0.35 * g + 0.1); add(whoosh(0.22), a - 0.06, 0.5 * g)
    t2, e2 = env(0.45, 0.002, 0.18)               # end of count: bonk + slide
    add(np.sin(2 * np.pi * np.cumsum(np.geomspace(700, 110, len(t2))) / SR) * e2, TC, 0.6); add(K, TC, 1.0); add(whoosh(0.3, 3000, 300), TC, 0.6)
    for k in range(4): add(ding([2400], 0.03), TC + 0.35 + k * 0.35, 0.25)
    for k, fq in enumerate([1318.5, 1568, 2093, 2637]): add(ding([fq, fq * 2], 0.18), TE1 + k * 0.07, 0.3)
    add(whoosh(0.3, 500, 6000), TE1 - 0.08, 0.5)
    tp = np.arange(int((DUR - TE1) * SR)) / SR
    add(sum(np.sin(2 * np.pi * fq * tp) for fq in [261.6, 329.6, 392.0, 523.3]) * 0.04 * np.minimum(1, tp / 0.3) * np.minimum(1, (DUR - TE1 - tp) / 0.25), TE1, 1.0)
    L = np.tanh(L * 1.4); L = L / np.max(np.abs(L)) * 0.89
    with wave.open(os.path.join(OUT, 'audio.wav'), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.stack([L, L], 1) * 32767).astype('<i2').tobytes())

if __name__ == '__main__':
    render_video(); render_audio()
    tmp, final = os.path.join(OUT, 'focus-rank-check-3.tmp.mp4'), os.path.join(OUT, 'focus-rank-check-3.mp4')
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-i', os.path.join(OUT, 'video.mp4'), '-i', os.path.join(OUT, 'audio.wav'),
                           '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', tmp])
    os.replace(tmp, final); print('wrote', final)
