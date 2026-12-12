"""Video: each scene is rendered once as a seamless loop, encoded once, then repeated with stream copy
(no re-encode), so a 3-hour or 11-hour video costs the same CPU. Scenes change every 10% with a soft dip.
Run a single loop:  python -m calm.video <scene> <seed> <out.mp4> <still.jpg>   (size from CALM_W/H env)"""
import os, subprocess, sys

L, FPS, FADE = (20, 24, 3) if not os.environ.get("CALM_TEST") else (4, 12, 1)         # loop seconds, frames per second, seconds of fade at each scene change
NATIVE = {"lake": (2560, 1440), "cafe": (3840, 2160)}   # render size; everything is upscaled to 4K


def x264(maxrate):
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "21", "-maxrate", maxrate, "-bufsize", "12M",
            "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", str(FPS * 2), "-keyint_min", str(FPS * 2),
            "-sc_threshold", "0", "-an"]


def run(cmd):
    r = subprocess.run(cmd)
    if r.returncode:
        raise RuntimeError(f"command failed: {' '.join(cmd[:6])}")


def loop(scene, seed, out, still, maxrate):
    w, h = NATIVE[scene] if not os.environ.get("CALM_TEST") else (1280, 720) if scene == "lake" else (3840, 2160)
    env = {**os.environ, "CALM_W": str(w), "CALM_H": str(h), "CALM_L": str(L), "CALM_FPS": str(FPS), "CALM_MAXRATE": maxrate}
    subprocess.run([sys.executable, "-m", "calm.video", scene, str(seed), out, still], env=env, check=True)
    with open(out + ".name", encoding="utf8") as f:
        return f.read().strip()


def fades(src, fin, fout, maxrate):
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vf", f"fade=t=in:st=0:d={FADE}", *x264(maxrate), fin])
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vf", f"fade=t=out:st={L - FADE}:d={FADE}", *x264(maxrate), fout])


def assemble(parts, audio, out, listfile):
    """parts: list of (fade_in, loop, fade_out, reps). Writes the concat list and muxes the soundtrack."""
    with open(listfile, "w") as f:
        for fin, lp, fout, reps in parts:
            fin, lp, fout = (os.path.abspath(x).replace("\\", "/") for x in (fin, lp, fout))
            f.write(f"file '{fin}'\n" + f"file '{lp}'\n" * (reps - 2) + f"file '{fout}'\n")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listfile, "-i", audio,
         "-map", "0:v", "-map", "1:a", "-c", "copy", "-shortest", out])


def _main():
    import importlib
    from multiprocessing import Pool
    from PIL import Image
    scene, seed, out, still = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    mod = importlib.import_module(f"calm.scenes.{scene}")
    W, H, n = mod.W, mod.H, mod.L * mod.FPS
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(mod.FPS), "-i", "-", "-vf", "scale=3840:2160:flags=lanczos",
                           *x264(os.environ.get("CALM_MAXRATE", "6M")), out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count(), initializer=mod.init, initargs=(seed,)) as pool:
        for i, buf in enumerate(pool.imap(mod.frame, range(n), chunksize=2)):
            ff.stdin.write(buf)
            if i == n // 3:
                Image.frombytes("RGB", (W, H), buf).resize((1920, 1080), Image.LANCZOS).save(still, quality=92)
            if i % 120 == 0:
                print(f"  {scene} frame {i}/{n}", flush=True)
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg loop encode failed")
    mod.setup(seed)
    with open(out + ".name", "w", encoding="utf8") as f:
        f.write(mod.name())


if __name__ == "__main__":
    _main()
