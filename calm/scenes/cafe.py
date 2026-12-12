"""Original 4K cozy café-at-night scene, drawn from code: rain running down a big window, soft city bokeh lights
outside, a warm wooden table, a flickering candle and steam rising from a coffee cup.
All motion repeats exactly every L seconds, so the clip loops seamlessly.
Usage: python visual_cafe.py <seed> <out.mp4|out.png> [frame]"""
import os, sys, subprocess, numpy as np
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFilter

W, H = 3840, 2160   # this scene is laid out in 4K pixels; it always renders at 4K
L, FPS = int(os.environ.get("CALM_L", 30)), int(os.environ.get("CALM_FPS", 30))
G = {}
PALS = [  # outside sky, bokeh colours, wood, wall
    ((10, 16, 34), [(255, 170, 80), (255, 120, 90), (120, 170, 255), (255, 220, 140)], (92, 54, 30), (26, 16, 12)),
    ((14, 12, 30), [(255, 150, 200), (255, 190, 110), (150, 120, 255), (255, 230, 170)], (80, 46, 28), (22, 14, 14)),
    ((8, 20, 30), [(120, 220, 210), (255, 200, 120), (255, 140, 100), (200, 220, 255)], (96, 62, 36), (18, 16, 14)),
    ((18, 14, 24), [(255, 200, 120), (255, 160, 90), (255, 230, 180), (255, 120, 80)], (70, 40, 26), (30, 18, 14)),
    ((6, 12, 26), [(140, 180, 255), (255, 210, 150), (180, 140, 255), (120, 230, 255)], (60, 40, 30), (16, 14, 20)),
]


def name():
    return "Rainy Cafe" + (" Lights" if G["lights"] else "")


def setup(seed):
    rng = np.random.default_rng(seed)
    sky, bok, wood, wall = PALS[rng.integers(len(PALS))]
    G["rng"] = rng
    tab = int(H * 0.70)                                   # table edge
    win = (int(W * 0.06), int(H * 0.06), int(W * 0.94), int(H * 0.66))
    yy = np.linspace(0, 1, H)[:, None, None]
    base = np.array(sky) * (1 - yy * 0.4) + np.array(sky) * 0.3 * yy
    base = np.repeat(base, W, 1).astype(np.float32)
    # interior wall around the window
    mask = np.zeros((H, W), np.float32)
    mask[win[1]:win[3], win[0]:win[2]] = 1
    mask = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)), np.float32) / 255
    G["winmask"] = mask[..., None]
    G["wall"] = np.array(wall, np.float32)
    G["base"] = base
    # window bars (static, dark)
    bars = Image.new("L", (W, H), 0); d = ImageDraw.Draw(bars)
    for x in np.linspace(win[0], win[2], 4):
        d.rectangle([x - 18, win[1], x + 18, win[3]], fill=255)
    d.rectangle([win[0], int((win[1] + win[3]) * 0.42) - 14, win[2], int((win[1] + win[3]) * 0.42) + 14], fill=255)
    d.rectangle([win[0] - 30, win[3] - 10, win[2] + 30, win[3] + 40], fill=255)   # sill
    G["bars"] = np.asarray(bars.filter(ImageFilter.GaussianBlur(3)), np.float32)[..., None] / 255
    # bokeh lights outside: soft discs drifting on loop-periodic paths
    G["bokeh"] = []
    for i in range(70):
        r = int(rng.uniform(30, 150))
        yy_, xx_ = np.mgrid[-r:r, -r:r]
        dd = np.sqrt(xx_ ** 2 + yy_ ** 2) / r
        spr = (np.clip((1 - dd) * 6, 0, 1) * (0.55 + 0.45 * dd)).astype(np.float32)   # flat disc with a brighter rim
        G["bokeh"].append((rng.uniform(win[0], win[2]), rng.uniform(win[1], win[3] * 0.95), spr,
                           np.array(bok[rng.integers(len(bok))], np.float32) * rng.uniform(0.25, 0.6),
                           rng.uniform(10, 40), int(rng.integers(1, 3)), rng.uniform(0, 6.28)))
    # static droplets on glass
    drops = Image.new("L", (W, H), 0); d = ImageDraw.Draw(drops)
    for i in range(1300):
        x, y = rng.uniform(win[0], win[2]), rng.uniform(win[1], win[3]); s = rng.uniform(2, 7)
        d.ellipse([x - s, y - s * 1.2, x + s, y + s * 1.2], fill=int(rng.uniform(35, 100)))
    G["drops"] = np.asarray(drops.filter(ImageFilter.GaussianBlur(1.4)), np.float32)[..., None] / 255
    # running drops: each falls a whole number of window heights per loop -> seamless
    G["runs"] = [(rng.uniform(win[0], win[2]), rng.uniform(0, 1), int(rng.integers(1, 3)), rng.uniform(3, 7),
                  rng.uniform(0, 6.28)) for _ in range(46)]
    G["win"] = win
    G["lights"] = rng.random() < 0.5      # warm string lights along the top of the window
    G["bulbs"] = [(x, win[1] + 40 + 50 * np.sin(np.pi * ((x - win[0]) / (win[2] - win[0])) * 3) ** 2, rng.uniform(0, 6.28))
                  for x in np.linspace(win[0] + 40, win[2] - 40, 34)]
    # wooden table with grain and a warm light pool from the candle
    th = H - tab
    grain = np.asarray(Image.fromarray((rng.random((40, 900)) * 255).astype(np.uint8)).resize((W, th), Image.BICUBIC)
                       .filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    ty = np.linspace(0, 1, th)[:, None, None]
    G["table"] = (np.array(wood, np.float32) * (0.45 + 0.35 * ty) * (0.85 + 0.3 * grain[..., None])).astype(np.float32)
    G["tab"] = tab
    G["cx"], G["cy"] = W * rng.uniform(0.32, 0.42), tab + th * 0.30          # candle position
    G["mx"] = W * rng.uniform(0.58, 0.68)                                     # cup position
    Y, X = np.mgrid[0:H, 0:W]
    G["pool"] = np.exp(-(((X - G["cx"]) / (W * 0.28)) ** 2 + ((Y - G["cy"]) / (H * 0.32)) ** 2)).astype(np.float32)[..., None]
    G["vig"] = (1 - 0.5 * (((X / W - 0.5) * 1.25) ** 2 + ((Y / H - 0.5) * 1.5) ** 2)).clip(0.4, 1)[..., None].astype(np.float32)


def frame(i):
    t = i / FPS; ph = 2 * np.pi * t / L
    win = G["win"]; img = G["base"].copy()
    # bokeh
    for (x, y, spr, col, amp, k, p) in G["bokeh"]:
        cx = x + amp * np.sin(ph * k + p); cy = y + amp * 0.5 * np.cos(ph * k + p)
        b = 0.75 + 0.25 * np.sin(ph * (k + 1) + p * 2)
        r = spr.shape[0] // 2; x0, y0 = int(cx) - r, int(cy) - r
        if 0 <= x0 and x0 + 2 * r < W and 0 <= y0 and y0 + 2 * r < H:
            img[y0:y0 + 2 * r, x0:x0 + 2 * r] += spr[..., None] * col * b
    # rain on the glass: static droplets + running drops with a short wet trail
    run = Image.new("L", (W, H), 0); d = ImageDraw.Draw(run)
    wh = win[3] - win[1]
    for (x, y0, k, s, p) in G["runs"]:
        y = win[1] + ((y0 + k * t / L) % 1) * wh
        xx = x + 6 * np.sin(y * 0.01 + p)
        d.line([(xx, y - s * 14), (xx, y)], fill=70, width=int(s * 0.8))
        d.ellipse([xx - s, y - s * 1.3, xx + s, y + s * 1.3], fill=200)
    runs = np.asarray(run.filter(ImageFilter.GaussianBlur(1.6)), np.float32)[..., None] / 255
    wet = np.clip(G["drops"] + runs, 0, 1)
    img = img * (1 - wet * 0.3) + wet * (img * 0.9 + np.array([70, 70, 85]) * 0.5)
    # wall + window bars
    img = img * G["winmask"] + G["wall"] * (1 - G["winmask"])
    img = img * (1 - G["bars"]) + G["bars"] * np.array([12, 9, 8])
    if G["lights"]:
        for (bx, by, p) in G["bulbs"]:
            b = 0.8 + 0.2 * np.sin(ph * 2 + p)
            r = 44; x0, y0 = int(bx) - r, int(by) - r
            gy, gx = np.mgrid[-r:r, -r:r]
            img[y0:y0 + 2 * r, x0:x0 + 2 * r] += (np.exp(-(gx ** 2 + gy ** 2) / (2 * 9 ** 2)) * b)[..., None] * np.array([255, 196, 110]) * 1.1
    # table and candle light (flicker = sum of loop-periodic sines)
    fl = 1 + 0.06 * np.sin(ph * 7) + 0.04 * np.sin(ph * 13 + 1) + 0.03 * np.sin(ph * 23 + 2)
    img[G["tab"]:] = G["table"]
    img += G["pool"] * np.array([255, 150, 70]) * 0.32 * fl
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    cx, cy = G["cx"], G["cy"]
    # candle jar + wax
    d.rounded_rectangle([cx - 120, cy - 250, cx + 120, cy + 30], 40, fill=(70, 44, 30, 235))
    d.rounded_rectangle([cx - 104, cy - 200, cx + 104, cy + 14], 34, fill=(255, 206, 150, 255))
    # coffee cup + saucer
    mx, my = G["mx"], cy + 10
    d.ellipse([mx - 320, my - 30, mx + 320, my + 80], fill=(46, 34, 30, 255))
    d.ellipse([mx - 260, my - 20, mx + 260, my + 50], fill=(150, 120, 100, 255))
    d.rounded_rectangle([mx - 200, my - 350, mx + 200, my + 10], 70, fill=(214, 190, 166, 255))
    d.ellipse([mx + 165, my - 290, mx + 315, my - 110], outline=(214, 190, 166, 255), width=36)
    d.ellipse([mx - 200, my - 395, mx + 200, my - 305], fill=(196, 172, 150, 255))
    d.ellipse([mx - 180, my - 385, mx + 180, my - 315], fill=(84, 48, 26, 255))
    objs = np.asarray(lay, np.float32)
    a = objs[..., 3:] / 255
    shade = (0.55 + 0.45 * G["pool"]) * fl
    img = img * (1 - a) + objs[..., :3] * a * shade
    # flame: a soft teardrop that sways and stretches a little
    fh = 150 * (1 + 0.08 * np.sin(ph * 9) + 0.05 * np.sin(ph * 17 + 1)); sway = 6 * np.sin(ph * 5) + 3 * np.sin(ph * 11 + 2)
    fx, fy = cx + sway, cy - 215
    flame = Image.new("L", (W, H), 0); d = ImageDraw.Draw(flame)
    d.ellipse([fx - 34, fy - fh, fx + 34, fy], fill=255)
    fm = np.asarray(flame.filter(ImageFilter.GaussianBlur(10)), np.float32)[..., None] / 255
    img = img * (1 - fm) + fm * np.array([255, 214, 140]) * 1.15
    Y0, Y1, X0, X1 = int(fy - 420), int(fy + 260), int(fx - 420), int(fx + 420)
    yy, xx = np.mgrid[Y0:Y1, X0:X1]
    halo = np.exp(-(((xx - fx) ** 2 + (yy - (fy - fh * 0.4)) ** 2) / (2 * 150 ** 2))) * fl
    img[Y0:Y1, X0:X1] += halo[..., None] * np.array([255, 170, 80]) * 0.35
    # steam: three wisps rising from the cup, drifting sideways, fading out
    st = Image.new("L", (W, H), 0); d = ImageDraw.Draw(st)
    for k in range(3):
        pts = []
        for s in np.linspace(0, 1, 40):
            y = my - 360 - s * 760
            x = mx - 80 + k * 80 + 70 * s * np.sin(s * 5 + ph * (k + 1) + k * 2) + 20 * np.sin(ph * 2 + s * 9 + k)
            pts.append((x, y))
        for j in range(len(pts) - 1):
            d.line([pts[j], pts[j + 1]], fill=int(170 * (1 - j / len(pts)) * (0.6 + 0.4 * np.sin(ph * 3 + k * 2))), width=22)
    sm = np.asarray(st.filter(ImageFilter.GaussianBlur(18)), np.float32)[..., None] / 255
    img = img + sm * np.array([220, 205, 190]) * 0.9
    img *= G["vig"]
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


def init(seed):
    setup(seed)


