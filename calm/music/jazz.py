"""Original soft restaurant / lounge jazz, made entirely from code (no samples).
Electric-piano comping (FM tone), walking upright-style bass, brushed drums with a swung ride, and a vibraphone
melody that improvises from the chord tones. A new seed changes key, tempo, progression, melody and feel."""
import numpy as np
from scipy.signal import fftconvolve, butter, sosfilt

SR = 44100
QUAL = {"maj7": [0, 4, 7, 11, 14], "m7": [0, 3, 7, 10, 14], "7": [0, 4, 7, 10, 14], "m7b5": [0, 3, 6, 10], "6": [0, 4, 7, 9, 14]}
# 8-bar progressions as (scale-degree root in semitones, quality, bars). Common jazz movement, our own sequences.
PROGS = [
    [(2, "m7", 1), (7, "7", 1), (0, "maj7", 2), (9, "m7", 1), (2, "m7", 1), (7, "7", 2)],
    [(0, "maj7", 1), (9, "m7", 1), (2, "m7", 1), (7, "7", 1), (4, "m7", 1), (9, "7", 1), (2, "m7", 1), (7, "7", 1)],
    [(5, "maj7", 2), (4, "m7", 1), (9, "7", 1), (2, "m7", 2), (7, "7", 1), (0, "6", 1)],
    [(0, "maj7", 2), (5, "maj7", 2), (11, "m7b5", 1), (4, "7", 1), (9, "m7", 1), (7, "7", 1)],
    [(2, "m7", 2), (7, "7", 2), (0, "maj7", 1), (5, "maj7", 1), (4, "m7", 1), (9, "7", 1)],
]
SCALE = [0, 2, 4, 5, 7, 9, 11]


def f(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def add(buf, sig, t, pan=0.5):
    a = int(t * SR)
    if a >= len(buf): return
    n = min(len(sig), len(buf) - a)
    buf[a:a + n, 0] += sig[:n] * (1 - pan); buf[a:a + n, 1] += sig[:n] * pan


def rhodes(freq, dur, vel):
    n = int(dur * SR); t = np.arange(n) / SR
    idx = 1.8 * np.exp(-t * 6) + 0.25
    s = np.sin(2 * np.pi * freq * t + idx * np.sin(2 * np.pi * freq * t)) * np.exp(-t * 1.1)
    s += 0.15 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 3)
    s *= np.minimum(1, t / 0.004) * np.minimum(1, (dur - t) / 0.08)
    return (s * vel).astype(np.float32)


def bass(freq, dur, vel):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(4 * np.pi * freq * t) * np.exp(-t * 8) + 0.1 * np.sin(6 * np.pi * freq * t) * np.exp(-t * 12)
    s *= np.exp(-t * 2.2) * np.minimum(1, t / 0.006) * np.minimum(1, (dur - t) / 0.03)
    return (s * vel).astype(np.float32)


def vibes(freq, dur, vel):
    n = int(dur * SR); t = np.arange(n) / SR
    s = (np.sin(2 * np.pi * freq * t) + 0.08 * np.sin(2 * np.pi * freq * 4 * t) * np.exp(-t * 9)) * np.exp(-t * 1.6)
    s *= (1 + 0.25 * np.sin(2 * np.pi * 5.2 * t)) * np.minimum(1, t / 0.003) * np.minimum(1, (dur - t) / 0.05)
    return (s * vel).astype(np.float32)


class Noise:
    def __init__(self, rng):
        self.rng = rng
        self.hp = butter(2, 6000, "hp", fs=SR, output="sos")
        self.bp = butter(2, [1500, 5000], "bp", fs=SR, output="sos")

    def ride(self, vel):
        n = int(0.7 * SR); t = np.arange(n) / SR
        s = sosfilt(self.hp, self.rng.normal(0, 1, n)) * np.exp(-t * 9)
        for p in (3120, 4470, 5310):
            s += 0.12 * np.sin(2 * np.pi * p * t) * np.exp(-t * 6)
        return (s * vel).astype(np.float32)

    def brush(self, vel):
        n = int(0.32 * SR); t = np.arange(n) / SR
        s = sosfilt(self.bp, self.rng.normal(0, 1, n)) * np.minimum(1, t / 0.03) * np.exp(-t * 11)
        return (s * vel).astype(np.float32)

    def kick(self, vel):
        n = int(0.35 * SR); t = np.arange(n) / SR
        fr = 48 + 50 * np.exp(-t * 30)
        return (np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 9) * vel).astype(np.float32)


def room(x, rng, secs=1.6):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = rng.normal(0, 1, (n, 2)) * np.exp(-t * 6.9 / secs)[:, None]
    ir = sosfilt(butter(2, 6500, "lp", fs=SR, output="sos"), ir, axis=0)
    ir /= np.sqrt((ir ** 2).sum(0))
    return np.stack([fftconvolve(x[:, i], ir[:, i])[: len(x)] for i in (0, 1)], 1).astype(np.float32)


def make(seconds: float, seed: int, bpm=(80, 96)):
    rng = np.random.default_rng(seed)
    key = int(rng.integers(53, 61))            # F3..C4 as the tonic
    bpm = float(rng.uniform(*bpm)); beat = 60 / bpm
    swing = float(rng.uniform(0.6, 0.66))      # swung 8ths
    prog = PROGS[rng.integers(len(PROGS))]
    bars = []
    for r, q, b in prog: bars += [(r, q)] * b
    buf = np.zeros((int((seconds + 4) * SR), 2), np.float32)
    nz = Noise(rng)
    t, bar_i, mel_note = 0.0, 0, key + 12 + 4
    last_bass = key - 24
    while t < seconds:
        r, q = bars[bar_i % len(bars)]
        nxt = bars[(bar_i + 1) % len(bars)][0]
        root = key + r
        tones = [root + s for s in QUAL[q]]
        section = (bar_i // len(bars)) % 4           # 0..3: melody plays in sections 1 and 3
        # electric piano comping: rootless voicing, swung off-beat hits, soft velocities
        voicing = sorted({(n - key) % 12 + key for n in tones[1:]})
        for pos in sorted(rng.choice([0, 1.5, 2.5, 3, 3.5], size=int(rng.integers(1, 3)), replace=False)):
            st = t + (int(pos) + (swing if pos % 1 else 0)) * beat
            for n in voicing:
                add(buf, rhodes(f(n), beat * rng.uniform(1.2, 2.2), rng.uniform(0.07, 0.11)), st, 0.42)
        # walking bass: root, chord tones, then a step into the next bar's root
        target = key - 24 + ((nxt) % 12)
        walk = [root - 24, root - 24 + QUAL[q][1], root - 24 + QUAL[q][2], target + rng.choice([-1, 1, 2])]
        for k, n in enumerate(walk):
            n = n + 12 if n < key - 30 else n
            add(buf, bass(f(n), beat * 0.95, 0.17 if k == 0 else 0.14), t + k * beat, 0.5)
        # brushes and swung ride
        for k in range(4):
            add(buf, nz.ride(0.05), t + k * beat, 0.62)
            if k in (1, 3):
                add(buf, nz.ride(0.035), t + (k + swing) * beat, 0.62)
                add(buf, nz.brush(0.10), t + k * beat, 0.45)
        if rng.random() < 0.5:
            add(buf, nz.kick(0.09), t, 0.5)
        # vibraphone melody in some sections: phrases from chord tones + scale steps, with rests
        if section in (1, 3) and rng.random() < 0.85:
            pool = sorted({key + 12 + s for s in SCALE} | {n + 12 for n in tones})
            slots = [0, swing, 1, 1 + swing, 2, 2 + swing, 3, 3 + swing]
            for s in slots:
                if rng.random() < 0.42:
                    i = int(np.argmin([abs(p - mel_note) for p in pool]))
                    i = int(np.clip(i + rng.choice([-2, -1, -1, 1, 1, 2]), 0, len(pool) - 1))
                    mel_note = pool[i]
                    add(buf, vibes(f(mel_note), beat * rng.uniform(0.8, 1.6), rng.uniform(0.06, 0.1)), t + s * beat, 0.58)
        t += 4 * beat; bar_i += 1
    buf = buf[: int(seconds * SR)]
    out = 0.8 * buf + 0.45 * room(buf, rng)
    fi, fo = int(4 * SR), int(8 * SR)
    out[:fi] *= np.linspace(0, 1, fi)[:, None]
    out[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 2
    out *= 0.14 / (np.sqrt((out ** 2).mean()) + 1e-9)   # ~ -17 dBFS RMS: background level for a restaurant
    out = np.tanh(out * 1.1) / 1.1
    out *= 0.9 / max(0.9, np.abs(out).max())
    names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    return out.astype(np.float32), {"key": names[key % 12], "bpm": round(bpm), "seed": seed}


if __name__ == "__main__":
    import sys, wave
    secs, seed, path = float(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    x, info = make(secs, seed)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    print(info)
