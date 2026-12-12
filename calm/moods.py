"""Moods, bilingual SEO text and thumbnails. Everything a viewer reads is built here."""
import glob, os, random
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

MOODS = {
    "sleep": dict(music="ambient", kw={"rests": (1.6, 2.4, 3.2, 4.0, 4.8)}, scene="lake",
                  big="DEEP SLEEP", sub="Calm Music for Sleep", hi="गहरी नींद का संगीत", playlist="Deep Sleep Music | गहरी नींद का संगीत",
                  titles=["Deep Sleep Music {h} Hours 🌙 {scene} | गहरी नींद का संगीत",
                          "{h} Hours Calm Sleep Music • {scene} | सुकून भरी नींद",
                          "Fall Asleep Fast 🌙 {h} Hours Soft Piano & Night Lake | नींद का संगीत",
                          "Relaxing Sleep Music for {h} Hours • {scene} Ambience | गहरी नींद",
                          "Sleep Instantly • {h} Hours Gentle Piano & Water | शांत नींद का संगीत"],
                  en="Soft piano, warm pads and gentle water under a quiet night sky. Let the music slow your breathing, "
                     "relax your body and carry you into deep, peaceful sleep.",
                  hin="धीमा पियानो, हल्की लहरें और शांत रात। आँखें बंद कीजिए, गहरी साँस लीजिए और सुकून भरी नींद में खो जाइए।",
                  tags=["sleep music", "deep sleep music", "relaxing sleep music", "calm music", "fall asleep fast",
                        "sleep piano", "meditation music", "night lake", "नींद का संगीत", "गहरी नींद", "sukoon music"]),
    "peace": dict(music="ambient", kw={"rests": (1.2, 1.6, 2.4, 3.2)}, scene="lake",
                  big="INNER PEACE", sub="Relaxing Music", hi="मन की शांति का संगीत", playlist="Peaceful Music | मन की शांति",
                  titles=["Peaceful Music {h} Hours 🌿 Calm Your Mind | मन की शांति का संगीत",
                          "{h} Hours Relaxing Music for Stress Relief • {scene} | सुकून",
                          "Calm Mind Music • {scene} • {h} Hours | दिमाग शांत करने वाला संगीत",
                          "Stress Relief Music {h} Hours 🌙 Soft Piano | तनाव दूर करने वाला संगीत",
                          "Healing Peaceful Music • {h} Hours by the Lake | शांति और सुकून"],
                  en="Gentle piano and soft ambience for a quiet mind. Perfect for relaxing after a long day, "
                     "meditation, reading, yoga or simply breathing slowly.",
                  hin="लंबे दिन के बाद मन को शांत करने वाला संगीत। ध्यान, योग, पढ़ाई या बस आराम के लिए।",
                  tags=["peaceful music", "relaxing music", "stress relief music", "calm music", "meditation music",
                        "healing music", "calm piano", "मन की शांति", "शांत संगीत", "sukoon music"]),
    "cafe": dict(music="jazz", kw={"bpm": (84, 98)}, scene="cafe",
                 big="RAINY CAFÉ JAZZ", sub="Soft Background Music", hi="बारिश, कॉफ़ी और जैज़", playlist="Café Jazz | कैफ़े जैज़",
                 titles=["Rainy Café Jazz {h} Hours ☕ Soft Background Music | कैफ़े जैज़",
                         "{h} Hours Cozy Coffee Shop Jazz • Rain Outside | बारिश और जैज़",
                         "Relaxing Restaurant Jazz {h} Hours ☕ Calm Dinner Music | सुकून भरा जैज़",
                         "Smooth Café Jazz • {h} Hours Rainy Night | कॉफ़ी और जैज़",
                         "Soft Jazz for Restaurants & Cafés • {h} Hours ☕ | रेस्टोरेंट म्यूज़िक"],
                 en="Warm electric piano, walking bass and soft brushes while the rain falls outside. Calm background "
                    "jazz for cafés, restaurants, dinner, cooking or a cozy evening at home.",
                 hin="बाहर बारिश, अंदर गरम कॉफ़ी और धीमा जैज़। कैफ़े, रेस्टोरेंट, डिनर या घर की शांत शाम के लिए।",
                 tags=["cafe jazz", "coffee shop jazz", "restaurant music", "background jazz", "rainy jazz",
                       "relaxing jazz", "dinner music", "smooth jazz", "कैफ़े म्यूज़िक", "जैज़", "sukoon music"]),
    "study": dict(music="jazz", kw={"bpm": (72, 84)}, scene="cafe",
                  big="STUDY JAZZ", sub="Focus & Calm", hi="पढ़ाई के लिए सुकून भरा संगीत", playlist="Study & Focus Jazz | पढ़ाई का संगीत",
                  titles=["Calm Jazz for Study & Focus {h} Hours 📚 | पढ़ाई का संगीत",
                          "{h} Hours Study Music • Rainy Café Jazz | पढ़ाई और फोकस",
                          "Focus Jazz {h} Hours ☕ Work, Read & Study | शांत संगीत",
                          "Slow Jazz for Deep Focus • {h} Hours | पढ़ाई के लिए संगीत",
                          "Study With Me Jazz ☕ {h} Hours Rain & Piano | फोकस म्यूज़िक"],
                  en="Slow, warm jazz with rain on the window: steady and soft so you can focus on studying, reading "
                     "or deep work without distraction.",
                  hin="धीमा जैज़ और खिड़की पर बारिश। पढ़ाई, काम या किताब पढ़ते समय ध्यान लगाने के लिए।",
                  tags=["study music", "study jazz", "focus music", "jazz for work", "concentration music",
                        "reading music", "calm jazz", "पढ़ाई का संगीत", "फोकस म्यूज़िक", "sukoon music"]),
}


def hours_label(secs):
    h = secs / 3600
    return str(int(h)) if abs(h - round(h)) < 0.01 else f"{h:.1f}"


def stamp(s):
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


POETIC = ["Moonrise", "Still Water", "Silver Mist", "Quiet Stars", "Soft Breeze", "Slow Waves", "Midnight Calm",
          "Gentle Ripples", "Starlight", "Deep Blue", "Night Whisper", "Drifting Clouds", "Calm Shore", "Velvet Night",
          "Floating", "Hush", "Moonlight Path", "Breathing Slowly", "Dream Lake", "Warm Glow", "Raindrops",
          "Candlelight", "Late Night Table", "Window Seat", "Coffee & Rain", "Golden Lights", "Slow Evening",
          "Last Train Home", "Quiet Corner", "City Rain", "Empty Street", "Soft Steam", "Amber Hour", "Velvet Keys"]


def chapters(names, total, scene="lake"):
    pool, out = random.sample(POETIC[:20] if scene == "lake" else POETIC[19:], len(names)), []
    for k, n in enumerate(names):
        label = f"{pool[k]} • {n}"
        t = int(total * k / len(names))
        out.append(f"{'00:00' if k == 0 else stamp(t)} {label}")
    return out


def seo(mood, secs, names, used_titles, vol):
    m = MOODS[mood]
    h = hours_label(secs)
    opts = [t.format(h=h, scene=names[0]) for t in m["titles"]]
    random.shuffle(opts)
    title = next((t for t in opts if t not in used_titles), f"{opts[0]} • Vol. {vol}")
    desc = "\n".join([
        title, "", m["en"], "", m["hin"], "",
        "⏱ Chapters", *chapters(names, secs, m["scene"]), "",
        "🎵 100% original: every note of music and every frame of this video is made by our own code for Sukoonlune. "
        "No copyrighted music, no samples, no stock footage. Each video is new and never repeated.",
        "🌙 A new long calm video every 2 days. Subscribe to Sukoonlune for more peace.", "",
        "#" + m["tags"][0].replace(" ", "") + " #" + m["tags"][1].replace(" ", "") + " #sukoonlune",
    ])
    return title[:100], desc[:4900], m["tags"] + [f"{h} hours", "sukoonlune", "relaxing music"]


def _font(names, size, index=0):
    for n in names:
        for p in glob.glob(n, recursive=True):
            try:
                return ImageFont.truetype(p, size, index=index)
            except OSError:
                pass
    return ImageFont.load_default(size)


def thumb(src, mood, secs, out):
    m = MOODS[mood]
    im = Image.open(src).convert("RGB").resize((1280, 720), Image.LANCZOS)
    # left-side shade so the text always reads, picture stays visible on the right
    shade = Image.linear_gradient("L").rotate(90).resize((1280, 720))
    im = Image.composite(im, Image.new("RGB", im.size, (6, 8, 16)), shade.point(lambda v: 70 + v * 0.72))
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    big = _font(["/usr/share/fonts/**/NotoSerif-Bold.ttf", "/usr/share/fonts/**/DejaVuSerif-Bold.ttf",
                 "C:/Windows/Fonts/georgiab.ttf"], 112)
    sub = _font(["/usr/share/fonts/**/NotoSans-Regular.ttf", "/usr/share/fonts/**/DejaVuSans.ttf",
                 "C:/Windows/Fonts/segoeui.ttf"], 46)
    hin = _font(["/usr/share/fonts/**/NotoSansDevanagari-Bold.ttf", "C:/Windows/Fonts/Nirmala.ttc"], 64,
                index=1 if os.name == "nt" else 0)
    words = m["big"].split()
    lines = [" ".join(words[:2]), " ".join(words[2:])] if len(" ".join(words)) > 12 else [m["big"]]
    lines = [x for x in lines if x]
    y = 150 if len(lines) > 1 else 210
    rows = [(x, big, (255, 247, 232), 130) for x in lines] + [(m["sub"], sub, (220, 228, 240), 74)]
    if features.check("raqm"):  # Hindi only when shaping works, never broken letters
        rows.append((m["hi"], hin, (255, 205, 120), 100))
    for text, f, col, step in rows:
        for r in (8, 4):  # soft dark halo
            d.text((80, y), text, font=f, fill=(0, 0, 0, 120), stroke_width=r, stroke_fill=(0, 0, 0, 90))
        d.text((80, y), text, font=f, fill=col + (255,))
        y += step
    im = Image.alpha_composite(im.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(0.6)))
    d = ImageDraw.Draw(im)
    h = hours_label(secs)
    label = f"{h} HOURS"
    if features.check("raqm"):
        label += f"  •  {h} घंटे"
    bf = _font(["/usr/share/fonts/**/NotoSansDevanagari-Bold.ttf", "C:/Windows/Fonts/Nirmala.ttc"], 40,
               index=1 if os.name == "nt" else 0)
    w = d.textlength(label, font=bf)
    d.rounded_rectangle((80, 610, 80 + w + 48, 672), 31, fill=(255, 205, 120, 235))
    d.text((104, 616), label, font=bf, fill=(20, 18, 30))
    im.convert("RGB").save(out, "JPEG", quality=90)
