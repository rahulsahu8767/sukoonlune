"""Original sleep music, made entirely from code (no samples, no loops from anyone else).
Every call with a new seed gives a different key, chord progression, melody and texture.
Layers: soft detuned pad chords, sparse felt-piano notes, a quiet low drone, gentle water ambience, reverb."""
import numpy as np
from scipy.signal import fftconvolve, butter, sosfilt

SR = 44100
KEYS = {"C": 261.63, "D": 293.66, "Eb": 311.13, "F": 349.23, "G": 392.00, "A": 220.00 * 2, "Bb": 233.08 * 2}
# chord = scale degrees (semitones above the key root); soft, open voicings
PROGS = [
    [[0, 4, 7, 11], [9 - 12, 0, 4, 7], [5 - 12, 0, 4, 9], [7 - 12, 2, 5, 11]],   # Imaj7 vi7 IVmaj9 V
    [[0, 4, 7, 14], [5 - 12, 4, 9, 12], [9 - 12, 4, 7, 12], [5 - 12, 0, 7, 9]],
    [[0, 7, 11, 16], [4 - 12, 7, 11, 14], [9 - 12, 4, 7, 11], [5 - 12, 4, 9, 12]],
    [[0, 4, 9, 14], [5 - 12, 0, 4, 9], [2 - 12, 5, 9, 12], [7 - 12, 2, 7, 11]],
]
PENTA = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21]


def hz(root, semi):
    return root * 2 ** (semi / 12)


def env_adsr(n, a, r):
    e = np.ones(n, np.float32)
    na, nr = int(a * SR), int(r * SR)
    e[:na] = np.linspace(0, 1, na) ** 2
    e[-nr:] *= np.linspace(1, 0, nr) ** 2
    return e


def pad(freqs, dur, rng):
    n = int(dur * SR); t = np.arange(n) / SR
    out = np.zeros((n, 2), np.float32)
    for f in freqs:
        for side in (0, 1):
            for d in (-0.6, 0.0, 0.7):   # 3 detuned voices per note = slow chorus shimmer
                ph = rng.uniform(0, 2 * np.pi)
                ff = f * 2 ** ((d + rng.uniform(-0.15, 0.15)) / 1200 * 8)
                w = np.sin(2 * np.pi * ff * t + ph) + 0.18 * np.sin(4 * np.pi * ff * t + ph)
                out[:, side] += w.astype(np.float32)
    out *= env_adsr(n, dur * 0.35, dur * 0.45)[:, None]
    return out / (len(freqs) * 6)


def piano(f, dur, vel, rng):
    """Felt-piano-like tone: a few slightly inharmonic partials, soft hammer, long decay."""
    n = int(dur * SR); t = np.arange(n) / SR
    tone = np.zeros(n, np.float32)
    for k, amp in ((1, 1.0), (2, 0.35), (3, 0.12), (4, 0.05)):
        fk = f * k * (1 + 0.0004 * k * k)
        tone += (amp * np.sin(2 * np.pi * fk * t) * np.exp(-t * (1.2 + 0.9 * k))).astype(np.float32)
    att = np.minimum(1, t / 0.012)
    tone *= att * vel
    pan = rng.uniform(0.35, 0.65)
    return np.stack([tone * (1 - pan), tone * pan], 1)


def water(n, rng):
    """Gentle lapping water: low-passed brown noise with slow, uneven swells."""
    w = np.cumsum(rng.normal(0, 1, (n, 2)), 0)
    w -= np.mean(w, 0)
    w = sosfilt(butter(2, [60, 900], "bp", fs=SR, output="sos"), w, axis=0)
    t = np.arange(n) / SR
    swell = 0.55 + 0.25 * np.sin(2 * np.pi * t / 7.3) + 0.2 * np.sin(2 * np.pi * t / 3.1 + 1)
    w *= swell[:, None]
    return (w / (np.abs(w).max() + 1e-9)).astype(np.float32)


def reverb(x, rng, secs=4.5):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = rng.normal(0, 1, (n, 2)) * np.exp(-t * 6.9 / secs)[:, None]
    ir = sosfilt(butter(2, 5000, "lp", fs=SR, output="sos"), ir, axis=0)
    ir /= np.sqrt((ir ** 2).sum(0))
    wet = np.stack([fftconvolve(x[:, i], ir[:, i])[: len(x)] for i in (0, 1)], 1)
    return wet.astype(np.float32)


def make(seconds: float, seed: int, rests=(1.6, 2.4, 3.2, 4.0, 4.8)) -> tuple[np.ndarray, dict]:
    rng = np.random.default_rng(seed)
    key = rng.choice(list(KEYS)); root = KEYS[key] / 2      # pads sit an octave lower
    prog = PROGS[rng.integers(len(PROGS))]
    chord_len = float(rng.uniform(9, 12))
    n = int(seconds * SR)
    mix = np.zeros((n + SR * 14, 2), np.float32)
    # pads: overlapping chords so there is never a gap
    pos, i = 0.0, 0
    while pos < seconds:
        ch = prog[i % len(prog)]
        seg = pad([hz(root, s) for s in ch], chord_len * 1.6, rng)
        a = int(pos * SR); mix[a:a + len(seg)] += seg[: len(mix) - a] * 0.9
        pos += chord_len; i += 1
    # drone on the key root
    t = np.arange(len(mix)) / SR
    drone = 0.05 * np.sin(2 * np.pi * root / 2 * t) * (0.8 + 0.2 * np.sin(2 * np.pi * t / 23))
    mix += drone[:, None].astype(np.float32)
    # sparse piano melody from the pentatonic scale, mostly stepwise, with long rests
    pos, note = 3.0, int(rng.integers(2, 6))
    while pos < seconds - 6:
        if rng.random() < 0.82:
            note = int(np.clip(note + rng.choice([-2, -1, -1, 0, 1, 1, 2]), 0, len(PENTA) - 1))
            f = hz(root * 2, PENTA[note])
            seg = piano(f, 6.0, rng.uniform(0.10, 0.20), rng)
            a = int(pos * SR); mix[a:a + len(seg)] += seg[: len(mix) - a]
            if rng.random() < 0.25:  # a soft lower harmony note
                seg = piano(f / 2 * 2 ** (rng.choice([0, 7]) / 12), 6.0, 0.07, rng)
                mix[a:a + len(seg)] += seg[: len(mix) - a]
        pos += float(rng.choice(rests))
    mix = mix[:n]
    wet = reverb(mix, rng)
    out = 0.55 * mix + 0.75 * wet + 0.035 * water(n, rng)
    # fades and gentle level: sleep music sits quiet (about -20 dBFS RMS), never clips
    fi, fo = int(8 * SR), int(12 * SR)
    out[:fi] *= np.linspace(0, 1, fi)[:, None] ** 2
    out[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 2
    rms = np.sqrt((out ** 2).mean())
    out *= 0.1 / (rms + 1e-9)
    out = np.tanh(out * 1.2) / 1.2
    out *= 0.89 / max(0.89, np.abs(out).max())
    return out.astype(np.float32), {"key": str(key), "chord_len": round(chord_len, 1), "seed": seed}


if __name__ == "__main__":
    import sys, wave
    secs, seed, path = float(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    x, info = make(secs, seed)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    print(info)
