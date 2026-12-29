"""Made-up sound and film for the tests, so they need no real song or reel. Needs numpy and ffmpeg."""
import subprocess as sp, wave
import numpy as np

RATE = 44100


def wav(path, seconds, seed=1):
    """short decaying notes with noise: every quarter second differs, so a delay can be measured"""
    r = np.random.default_rng(seed); n = int(seconds * RATE); x = np.zeros(n); step = RATE // 4
    for i in range(0, n, step):
        m = min(step, n - i); t = np.arange(m) / RATE
        x[i:i + m] = np.exp(-t * r.uniform(6, 14)) * (.5 * np.sin(2 * np.pi * r.uniform(180, 900) * t) + .5 * r.uniform(-1, 1, m))
    x = np.clip(x * .2 / np.sqrt((x * x).mean()), -.6, .6)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((x * 32767).astype('<i2').tobytes())


def film(path, seconds, sound=None):
    """a 1080x1350 square circling on a flat ground: always moving, no cuts, no flashes"""
    a = ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=0x203048:s=1080x1350:r=30:d={seconds}',
         '-f', 'lavfi', '-i', f'color=c=0xD8A050:s=400x400:r=30:d={seconds}']
    if sound:
        a += ['-i', sound]
    a += ['-filter_complex', "[0][1]overlay=x='340+330*sin(n/90)':y='475+375*cos(n/90)':format=rgb,format=yuv420p[v]", '-map', '[v]']
    if sound:
        a += ['-map', '2:a', '-c:a', 'aac', '-b:a', '192k']
    a += ['-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '20', '-t', str(seconds), path]
    sp.run(a, check=True)


def reel(folder, seconds):
    """audio/reel.wav, out/f.mp4 with that sound and out/q.mp4 without it, in a project folder"""
    wav(folder + 'audio/reel.wav', seconds)
    film(folder + 'out/f.mp4', seconds, folder + 'audio/reel.wav')
    film(folder + 'out/q.mp4', seconds)
