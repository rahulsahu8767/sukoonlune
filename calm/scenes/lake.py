"""Original 4K night-lake scene, drawn entirely from code: starry sky, moon, hills, drifting mist, rippling water
with the moon's glitter path, reeds swaying in a soft breeze, a few fireflies.
Every motion is periodic with the loop length L, so the clip loops with no visible seam.
Usage: python visual_lake.py <seed> <out.mp4> [width height seconds fps]"""
import os, sys, subprocess, numpy as np
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFilter

W, H = int(os.environ.get("CALM_W", 3840)), int(os.environ.get("CALM_H", 2160))
L, FPS = int(os.environ.get("CALM_L", 30)), int(os.environ.get("CALM_FPS", 30))
HZ = 0.60          # horizon height (fraction of H)
G = {}


def pal(seed):
    rng = np.random.default_rng(seed)
    sets = [  # (sky top, sky horizon, water deep, hills far, hills near, moonlight)
        ((6, 10, 30), (52, 44, 96), (6, 10, 26), (24, 26, 58), (10, 12, 30), (255, 240, 214)),
        ((4, 14, 32), (30, 64, 104), (4, 12, 26), (18, 34, 60), (8, 16, 30), (226, 240, 255)),
        ((10, 8, 28), (78, 48, 98), (8, 8, 24), (34, 24, 58), (14, 10, 30), (255, 226, 236)),
        ((8, 22, 44), (60, 110, 140), (6, 18, 34), (22, 50, 70), (8, 20, 30), (230, 248, 255)),
        ((20, 14, 40), (150, 80, 110), (14, 10, 30), (60, 34, 70), (20, 12, 30), (255, 214, 190)),
        ((16, 12, 30), (170, 96, 60), (12, 10, 24), (70, 40, 50), (22, 14, 22), (255, 220, 170)),
        ((4, 6, 18), (24, 30, 70), (3, 5, 16), (14, 18, 44), (5, 7, 20), (210, 225, 255)),
    ]
    return sets[rng.integers(len(sets))], rng


def smooth_noise(rng, w, h, cells, blur):
    img = Image.fromarray((rng.random((cells[1], cells[0])) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(img.filter(ImageFilter.GaussianBlur(blur)), np.float32) / 255


def hills(rng, y0, amp, nwaves):
    x = np.arange(W) / W
    y = np.full(W, y0, np.float64)
    for k in range(nwaves):
        f = rng.integers(1, 7) * (k + 1)
        y += amp / (k + 1) * np.sin(2 * np.pi * f * x + rng.uniform(0, 6.28))
    return y


def name():
    return ("Aurora Night" if G["aurora"] else "Snowy Night Lake" if G["snow"] else "Pine Lake" if G["pines"] else "Moonlit Lake")


def setup(seed):
    (top, hor, deep, far, near, moon), rng = pal(seed)
    hz = int(H * HZ)
    yy = np.linspace(0, 1, hz)[:, None, None]
    sky = (np.array(top) * (1 - yy ** 1.6) + np.array(hor) * yy ** 1.6) * np.ones((1, W, 1))
    # moon + glow
    mx, my, mr = W * rng.uniform(0.62, 0.78), H * rng.uniform(0.16, 0.24), H * 0.045
    Y, X = np.mgrid[0:hz, 0:W]
    d = np.sqrt((X - mx) ** 2 + (Y - my) ** 2)
    glow = np.exp(-(d / (mr * 6)) ** 2) * 0.55 + np.exp(-(d / (mr * 2.2)) ** 2) * 0.5
    disc = np.clip((mr - d) / 3, 0, 1)
    crater = smooth_noise(rng, W, hz, (60, 34), 6) * 0.12
    m = np.array(moon, np.float32)
    sky = sky + glow[..., None] * m * 0.35
    sky = sky * (1 - disc[..., None]) + disc[..., None] * m * (0.92 - crater[..., None])
    # stars: 4 layers, each twinkles with its own loop-periodic brightness
    stars = np.zeros((4, hz, W), np.float32)
    for i in range(900):
        x, y = int(rng.uniform(0, W)), int(rng.uniform(0, hz * 0.92) ** 1.0)
        if np.hypot(x - mx, y - my) < mr * 5: continue
        b = rng.uniform(0.25, 1.0) * (1 - y / hz) ** 0.6
        r = 1 if rng.random() < 0.85 else 2
        stars[i % 4, max(0, y - r):y + r, max(0, x - r):x + r] += b
    stars = np.stack([np.asarray(Image.fromarray((s * 255).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255 * 1.8 for s in stars])
    # hills (far bluish, near darker) drawn onto the sky band
    yf = hills(rng, hz - H * 0.07, H * 0.03, 3)
    yn = hills(rng, hz - H * 0.025, H * 0.018, 3)
    rows = np.arange(hz)[:, None]
    farm = np.clip(rows - yf[None, :], 0, 1)[..., None]
    nearm = np.clip(rows - yn[None, :], 0, 1)[..., None]
    land = sky * (1 - farm) + farm * (np.array(far) + glow[..., None] * m * 0.04)
    land = land * (1 - nearm) + nearm * np.array(near)
    # mist texture, horizontally periodic so it can scroll exactly one width per loop
    mist = smooth_noise(rng, W, 400, (12, 6), 40)
    mist = np.concatenate([mist[:, : W // 2], mist[:, : W // 2][:, ::-1]], 1)  # mirrored = seamless wrap
    # reflection source: the scene above the horizon, flipped
    wh = H - hz
    refl = land[::-1][:wh] if wh <= hz else np.concatenate([land[::-1], np.repeat(land[:1], wh - hz, 0)])
    wy = np.linspace(0, 1, wh)[:, None, None]
    water_base = np.array(deep) * (0.6 + 0.4 * wy)
    G.update(dict(seed=seed, hz=hz, land=land.astype(np.float32), stars=stars, mist=mist, refl=refl.astype(np.float32),
                  water=water_base.astype(np.float32), mx=mx, mr=mr, moon=m, rng_reeds=np.random.default_rng(seed + 1)))
    # reeds: bases along the bottom-left and bottom-right, with heights and sway phases
    rr = G["rng_reeds"]
    reeds = []
    for side in (0, 1):
        for i in range(70):
            x0 = rr.uniform(0, W * 0.26) if side == 0 else rr.uniform(W * 0.78, W)
            reeds.append((x0, H + 10, rr.uniform(H * 0.12, H * 0.34), rr.uniform(3, 8), rr.uniform(0, 6.28),
                          rr.uniform(0.035, 0.07), rr.integers(1, 3)))
    G["reeds"] = reeds
    G["aurora"] = rr.random() < 0.35
    G["snow"] = (not G["aurora"]) and rr.random() < 0.25 or (G["aurora"] and rr.random() < 0.4)
    G["pines"] = rr.random() < 0.45
    G["acol"] = [np.array(c, np.float32) for c in ([(60, 255, 170), (120, 140, 255)], [(80, 255, 200), (255, 120, 200)], [(70, 230, 255), (140, 255, 160)])[rr.integers(3)]]
    G["aph"] = rr.uniform(0, 6.28, 4)
    G["flakes"] = [(rr.uniform(0, W), rr.uniform(0, 1), int(rr.integers(1, 3)), rr.uniform(1.5, 4.5), rr.uniform(0, 6.28)) for _ in range(420)]
    if G["pines"]:   # pine-tree silhouettes on the far shore instead of reeds
        lay = Image.new("L", (W, H), 0); d = ImageDraw.Draw(lay)
        for i in range(int(rr.integers(26, 46))):
            x = rr.uniform(0, W); h = rr.uniform(H * 0.05, H * 0.13); y = hz + 4; w = h * 0.32
            for k in range(5):
                f = k / 5; d.polygon([(x - w * (1 - f), y - h * f * 0.9), (x + w * (1 - f), y - h * f * 0.9), (x, y - h * (f + 0.32))], fill=255)
        G["pinemask"] = np.asarray(lay.filter(ImageFilter.GaussianBlur(1.2)), np.float32)[..., None] / 255
        G["reeds"] = G["reeds"][: len(G["reeds"]) // 4]
    G["flies"] = [(rr.uniform(0.05, 0.95), rr.uniform(0.62, 0.9), rr.uniform(0.02, 0.06), rr.uniform(0.01, 0.03),
                   rr.integers(1, 3), rr.integers(1, 3), rr.uniform(0, 6.28), rr.uniform(0, 6.28)) for _ in range(14)]
    yv, xv = np.mgrid[0:H, 0:W]
    G["vig"] = (1 - 0.45 * (((xv / W - 0.5) * 1.3) ** 2 + ((yv / H - 0.5) * 1.6) ** 2)).clip(0.45, 1)[..., None].astype(np.float32)


def frame(i):
    t = i / FPS; ph = 2 * np.pi * t / L      # ph goes 0..2pi once per loop
    hz = G["hz"]; img = np.empty((H, W, 3), np.float32)
    sky = G["land"].copy()
    for k in range(4):
        tw = 0.55 + 0.45 * np.sin(ph * (k % 3 + 1) + k * 1.7)
        sky += G["stars"][k][..., None] * tw * (G["land"] < 60).all(-1, keepdims=True) * 255 * 0.5
    # mist band scrolling slowly (one full width per loop)
    shift = int(W * t / L) % W
    mist = np.roll(G["mist"], shift, 1)
    y0 = hz - 300
    sky[y0:hz] += (mist[100:400][..., None] * 38 * (np.sin(np.linspace(0, np.pi / 2, 300)) ** 2)[:, None, None])
    img[:hz] = sky
    # water: each row of the reflection is shifted sideways by small travelling waves
    wh = H - hz
    yy = np.arange(wh)
    depth = (yy / wh)
    amp = 2 + 26 * depth ** 1.3
    off = (amp * (0.6 * np.sin(yy * 0.045 * (1 + depth) - ph * 3) + 0.4 * np.sin(yy * 0.11 - ph * 5 + 1.3))).astype(int)
    cols = (np.arange(W)[None, :] + off[:, None]) % W
    refl = G["refl"][yy[:, None], cols]
    water = G["water"] * 0.55 + refl * (0.42 - 0.18 * depth[:, None, None])
    # moon glitter path: bright broken bands that drift toward the viewer
    xw = np.abs(np.arange(W)[None, :] - G["mx"] - off[:, None] * 0.6)
    width = G["mr"] * (0.7 + 2.2 * depth[:, None])
    xs = np.arange(W)[None, :]
    wob = 2.5 * np.sin(xs * 0.011 + yy[:, None] * 0.03) + 1.5 * np.sin(xs * 0.027 - yy[:, None] * 0.05)
    band = (0.5 + 0.5 * np.sin(yy[:, None] * (0.07 + 0.04 * depth[:, None]) - ph * 6 + wob)) ** 12
    band = band * (0.4 + 0.6 * (0.5 + 0.5 * np.sin(yy[:, None] * 0.017 + ph * 2 + wob * 0.5)) ** 2)
    glit = np.exp(-(xw / width) ** 2) * band * (1 - 0.55 * depth[:, None])
    water += glit[..., None] * G["moon"] * 0.75
    img[hz:] = water
    # fireflies (soft warm glows on loop-periodic paths, gently pulsing)
    for (cx, cy, ax, ay, fx, fy, p1, p2) in G["flies"]:
        x = (cx + ax * np.sin(ph * fx + p1)) * W; y = (cy + ay * np.sin(ph * fy + p2)) * H
        b = 0.5 + 0.5 * np.sin(ph * 4 + p1 * 3)
        r = 30; x0, y0 = int(x) - r, int(y) - r
        if 0 <= x0 < W - 2 * r and 0 <= y0 < H - 2 * r:
            gy, gx = np.mgrid[-r:r, -r:r]
            g = np.exp(-(gx ** 2 + gy ** 2) / (2 * 8 ** 2)) * b
            img[y0:y0 + 2 * r, x0:x0 + 2 * r] += g[..., None] * np.array([255, 214, 120]) * 0.9
    if G["aurora"]:   # soft aurora curtains drifting across the upper sky
        hz2 = int(hz * 0.75); xs = np.arange(W)[None, :]; ys = np.arange(hz2)[:, None]
        p = G["aph"]
        cy = hz2 * (0.42 + 0.12 * np.sin(xs / W * 2 * np.pi * 1.0 + p[0] + ph) + 0.06 * np.sin(xs / W * 2 * np.pi * 3 + p[1] - ph * 2))
        band = np.exp(-((ys - cy) / (hz2 * 0.10)) ** 2) + 0.6 * np.exp(-((ys - cy + hz2 * 0.12) / (hz2 * 0.16)) ** 2) * (ys < cy)
        rays = 0.55 + 0.45 * np.sin(xs * 0.012 + p[2] + ph * 3) * np.sin(xs * 0.0041 - ph + p[3])
        mix = (0.5 + 0.5 * np.sin(xs / W * 6.28 + ph))[..., None]
        col = G["acol"][0] * mix + G["acol"][1] * (1 - mix)
        glow = (band * rays)[..., None] * col * 0.33
        img[:hz2] += glow
        img[hz:hz + hz2] += glow[::-1][: min(hz2, H - hz)] * 0.25
    if G["pines"]:
        img = img * (1 - G["pinemask"]) + G["pinemask"] * np.array([6, 8, 16])
    if G["snow"]:     # slow snowfall: each flake falls a whole number of screen heights per loop
        sl = Image.new("L", (W, H), 0); d = ImageDraw.Draw(sl)
        for (x, y0, k, r, p) in G["flakes"]:
            y = ((y0 + k * t / L) % 1) * H; xx = (x + 40 * np.sin(ph * k + p + y * 0.002)) % W
            d.ellipse([xx - r, y - r, xx + r, y + r], fill=int(120 + 30 * r))
        sm = np.asarray(sl.filter(ImageFilter.GaussianBlur(1.3)), np.float32)[..., None] / 255
        img = img * (1 - sm * 0.7) + sm * 0.7 * np.array([235, 240, 255])
    # reeds swaying in the breeze (foreground silhouettes)
    lay = Image.new("L", (W, H), 0); dr = ImageDraw.Draw(lay)
    for (x0, y0, h, w, p, sway, k) in G["reeds"]:
        a = sway * np.sin(ph * k + p) + 0.02 * np.sin(ph * 3 + p * 2)
        pts = []
        for s in np.linspace(0, 1, 9):
            pts.append((x0 + np.sin(a * s * 1.6) * h * s * 1.2 + h * 0.08 * s * s, y0 - h * s))
        dr.line(pts, fill=255, width=int(w), joint="curve")
        if k == 1:  # seed head on some reeds
            ex, ey = pts[-2]
            dr.ellipse([ex - w * 0.9, ey - w * 4, ex + w * 0.9, ey + w * 2], fill=255)
    mask = np.asarray(lay.filter(ImageFilter.GaussianBlur(1.5)), np.float32)[..., None] / 255
    img = img * (1 - mask) + mask * np.array([5, 6, 14])
    img *= G["vig"]
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


def init(seed):
    setup(seed)


