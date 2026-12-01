"""Day 1 vs Day 30 reel: render the four scenes, join them, add the soundtrack, and draw the cover."""
import os
import subprocess

import skia
from PIL import Image

import day30_anim as anim
from day30_anim import *

SCENES = {'s1': (0, 84), 's2': (84, 105), 's3': (105, 210), 's4': (210, 300)}


def render(name):
    f0, f1 = SCENES[name]
    tmp, out = f'{name}.tmp.mp4', f'{name}.mp4'
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', '30', '-i', '-',
           '-vf', 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
           '-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-profile:v', 'high', '-level', '4.2', '-pix_fmt', 'yuv420p',
           '-g', '30', '-bf', '2', '-r', '30', '-video_track_timescale', '15360',
           '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv', tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(anim.frame_bytes(f))
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f'ffmpeg failed for {name}')
    os.replace(tmp, out)


def grab(t):
    keep = (anim.draw_plus_ones, anim.slam, anim.draw_confetti, anim.draw_sub)
    anim.draw_plus_ones = anim.slam = anim.draw_confetti = anim.draw_sub = lambda *a, **k: None
    s = skia.Surface(W, H)
    draw_frame(s.getCanvas(), t)
    anim.draw_plus_ones, anim.slam, anim.draw_confetti, anim.draw_sub = keep
    return s.makeImageSnapshot()


def cover(path):
    a, b = grab(0.40), grab(T_PAY + 0.50)
    s = skia.Surface(W, H)
    c = s.getCanvas()
    c.clear(C('0E0C0B'))
    c.save()
    c.translate(0, YOFF)
    sy0, sy1, dy0, dy1 = 520 + YOFF, 1420 + YOFF, 580, 1390
    samp = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
    c.drawImageRect(a, skia.Rect.MakeLTRB(240, sy0, 840, sy1), skia.Rect.MakeLTRB(0, dy0, 540, dy1), samp, skia.Paint())
    c.drawImageRect(b, skia.Rect.MakeLTRB(215, sy0, 815, sy1), skia.Rect.MakeLTRB(540, dy0, 1080, dy1), samp, skia.Paint())
    for ya, yb, flip in ((dy0 - 1, dy0 + 40, False), (dy1 - 40, dy1 + 1, True)):
        cols = [C('0E0C0B', 255), C('0E0C0B', 0)]
        if flip:
            cols = cols[::-1]
        sh = skia.GradientShader.MakeLinear([skia.Point(0, ya), skia.Point(0, yb)], cols)
        c.drawRect(skia.Rect.MakeLTRB(0, ya, W, yb), skia.Paint(Shader=sh))
    c.drawLine(540, 600, 540, 1385, strokep(C('F5F1E8'), 8))
    c.drawCircle(540, 1000, 62, fillp(C('0E0C0B')))
    c.drawCircle(540, 1000, 54, fillp(C(ORANGE)))
    text(c, 'VS', 540, 1024, ANTON, 62, C(INK), 'c')
    text(c, '30-DAY', 540, 402, ANTON, 112, C(WHITE), 'c')
    w = tw(ANTON, 112, 'PULL-UP CHALLENGE')
    c.drawRect(skia.Rect.MakeLTRB(540 - w / 2 - 26, 422, 540 + w / 2 + 26, 550), fillp(C(ORANGE)))
    text(c, 'PULL-UP CHALLENGE', 540, 532, ANTON, 112, C(INK), 'c')
    for cx, lab, sub, col in ((270, 'DAY 1', '0 reps', WHITE), (810, 'DAY 30', '10 clean reps', 'F5C431')):
        anim.slam(c, [(lab, 'a', col)], cx, 1500, 118, rot=-3, shadow=ORANGE)
        text(c, sub, cx, 1560, POPB, 40, C(YELLOW), 'c')
    c.restore()
    vs = skia.GradientShader.MakeRadial(skia.Point(540, 900), 1150, [C('000000', 0), C('000000', 0), C('000000', 150)], [0.0, 0.62, 1.0])
    c.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Shader=vs))
    s.makeImageSnapshot().save('cover.png', skia.kPNG)
    Image.open('cover.png').convert('RGB').save(path, quality=93, subsampling=0)


if __name__ == '__main__':
    for n in SCENES:
        render(n)
    with open('list.txt', 'w') as fh:
        fh.write(''.join(f"file '{n}.mp4'\n" for n in SCENES))
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', 'list.txt', '-c', 'copy', 'video.mp4'])
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'video.mp4', '-i', 'audio.wav', '-map', '0:v', '-map', '1:a',
                           '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-shortest', '-movflags', '+faststart', 'out.tmp.mp4'])
    os.replace('out.tmp.mp4', 'day1-vs-day30.mp4')
    cover('day1-vs-day30-cover.jpg')
    print('done')
