"""Reaction Rank Check part 5: pause at exactly 5.00, the timer hides at 2.00.
Draws hidetimer.html frame by frame in headless Chromium, adds a synthesized soundtrack,
and writes out_hidetimer/pause-hide-500.mp4 (1080x1920, 30 fps, 8.5 s, loops)."""
import os, subprocess, wave
import numpy as np
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out_hidetimer'); os.makedirs(OUT, exist_ok=True)
FPS = 30

def render_video():
    parts = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--allow-file-access-from-files'])
        pg = b.new_page(viewport={'width': 1080, 'height': 1920}, device_scale_factor=1)
        pg.goto('file://' + os.path.join(HERE, 'hidetimer.html')); pg.evaluate('window.ready')
        I = pg.evaluate('window.INFO')
        scenes = [(0, I['HIDE_K']), (I['HIDE_K'], I['SHOW_K']), (I['SHOW_K'], I['END_K'])]
        for si, (a, z) in enumerate(scenes):
            tmp, final = os.path.join(OUT, f'scene{si}.tmp.mp4'), os.path.join(OUT, f'scene{si}.mp4')
            ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-',
                                   '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', str(FPS), tmp], stdin=subprocess.PIPE)
            for k in range(a, z):
                pg.evaluate(f'draw({k})'); ff.stdin.write(pg.screenshot(type='jpeg', quality=94))
            ff.stdin.close()
            if ff.wait() != 0: raise SystemExit(f'scene {si} failed')
            os.replace(tmp, final); parts.append(final)
        b.close()
    lst = os.path.join(OUT, 'list.txt')
    with open(lst, 'w') as f: f.writelines(f"file '{x}'\n" for x in parts)
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', os.path.join(OUT, 'video.mp4')])

def render_audio():
    SR = 44100; DUR = 8.5; n = int(SR * DUR); L = np.zeros(n)
    HIDE = 61 / 30; SHOW = 7.0
    rng = np.random.default_rng(11)
    def add(sig, t0, g=1.0):
        i = int(t0 * SR); j = min(n, i + len(sig))
        if 0 <= i < n: L[i:j] += sig[:j - i] * g
    def env(d, a=0.002, dec=0.1):
        t = np.arange(int(d * SR)) / SR; return t, np.minimum(1, t / a) * np.exp(-t / dec)
    def kick():
        t, e = env(0.35, 0.001, 0.12); f = 50 + 90 * np.exp(-t / 0.03); return np.sin(2 * np.pi * np.cumsum(f) / SR) * e
    def tick(f=2600):
        t, e = env(0.04, 0.0005, 0.008); return np.sin(2 * np.pi * f * t) * e
    def noise_lp(m, fc):
        x = rng.standard_normal(m); a = np.exp(-2 * np.pi * fc / SR); y = np.zeros(m); acc = 0
        for k in range(m): acc = a * acc + (1 - a) * x[k]; y[k] = acc
        return y
    K = kick()
    for i in range(4): add(K, i * 0.5, 0.8)                      # visible timer: steady beat
    for i in range(8): add(tick(2600 if i % 2 == 0 else 2000), i * 0.25, 0.35)
    t, e = env(0.35, 0.001, 0.09); zap = np.sin(2 * np.pi * np.cumsum(np.geomspace(2400, 90, len(t))) / SR) * e
    add(zap, HIDE, 0.6); add(K, HIDE, 1.0)                        # timer hides
    dl = int((SHOW - HIDE) * SR); td = np.arange(dl) / SR           # hidden: drone + random blips, no rhythm
    drone = (np.sin(2 * np.pi * 55 * td) + 0.5 * np.sin(2 * np.pi * 82.4 * td + 0.3) + 0.25 * np.sin(2 * np.pi * 110.7 * td)) * 0.10
    drone += noise_lp(dl, 500) * 0.25
    drone *= np.minimum(1, td / 0.25) * np.minimum(1, (SHOW - HIDE - td) / 0.05)
    add(drone, HIDE, 1.0)
    tc = HIDE + 0.2
    while tc < SHOW - 0.15:
        m = int(0.03 * SR); bl = rng.standard_normal(m) * np.exp(-np.arange(m) / SR / 0.008)
        add(bl, tc, 0.12 + 0.1 * rng.random()); tc += rng.uniform(0.17, 0.83)
    for i in range(2):                                             # timer back: buzzer + beat
        tb, eb = env(0.16, 0.003, 0.5); sq = np.sign(np.sin(2 * np.pi * 170 * tb)) * eb * np.minimum(1, (0.16 - tb) / 0.02)
        add(sq, SHOW + i * 0.2, 0.28)
    for i in range(3): add(K, SHOW + 0.5 + i * 0.5, 0.7)
    L = np.tanh(L * 1.3); L = L / np.max(np.abs(L)) * 0.89
    with wave.open(os.path.join(OUT, 'audio.wav'), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.stack([L, L], 1) * 32767).astype('<i2').tobytes())

if __name__ == '__main__':
    render_video(); render_audio()
    tmp, final = os.path.join(OUT, 'pause-hide-500.tmp.mp4'), os.path.join(OUT, 'pause-hide-500.mp4')
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-i', os.path.join(OUT, 'video.mp4'), '-i', os.path.join(OUT, 'audio.wav'),
                           '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', tmp])
    os.replace(tmp, final); print('wrote', final)
