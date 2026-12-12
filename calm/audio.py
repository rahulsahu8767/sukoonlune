"""Long, never-repeating soundtrack: a fresh composition (new seed = new key, chords, melody) every ~6 minutes,
cross-faded into the next and streamed straight into one AAC file, so even 11 hours never needs a 7 GB WAV."""
import os, subprocess, numpy as np
from multiprocessing import Pool

SR, OV = 44100, 12          # sample rate, seconds of overlap between compositions


def _chunk(task):
    kind, kw, secs, seed = task
    if kind == "ambient":
        from .music import ambient as m
    else:
        from .music import jazz as m
    x, info = m.make(secs, seed, **kw)
    return x, info


def make(kind, kw, total, base_seed, out, procs=None):
    n = max(1, round(total / 360))
    step = total / n
    tasks = [(kind, kw, step + (OV if i < n - 1 else 0), base_seed * 1000 + i) for i in range(n)]
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-",
                           "-c:a", "aac", "-b:a", "192k", out], stdin=subprocess.PIPE)
    tail, infos, written = None, [], 0
    want = int(round(total * SR))
    with Pool(procs or os.cpu_count()) as pool:
        for i, (x, info) in enumerate(pool.imap(_chunk, tasks)):
            infos.append(info)
            if tail is not None:
                x[: len(tail)] += tail
            keep = len(x) - (int(OV * SR) if i < n - 1 else 0)
            body, tail = x[:keep], x[keep:]
            body = body[: want - written]
            ff.stdin.write((np.clip(body, -1, 1) * 32767).astype("<i2").tobytes())
            written += len(body)
            print(f"audio {i + 1}/{n} {info}", flush=True)
    if written < want:  # pad the last few samples with silence so audio == video length
        ff.stdin.write(np.zeros((want - written, 2), "<i2").tobytes())
    ff.stdin.close()
    if ff.wait():
        raise RuntimeError("ffmpeg audio encode failed")
    return infos
