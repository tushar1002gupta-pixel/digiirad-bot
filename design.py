import math, os, random
from PIL import Image, ImageDraw, ImageFont, ImageOps

# Each theme changes colours, background style and decoration, so posts do not all look the same.
THEMES = {
    "midnight": dict(top=(11, 16, 32), bottom=(30, 20, 70), accent=(255, 122, 61), accent2=(0, 209, 178),
                     on_accent=(11, 16, 32), bg="vertical", deco="none"),
    "ocean":    dict(top=(6, 40, 70), bottom=(0, 120, 140), accent=(255, 209, 102), accent2=(255, 255, 255),
                     on_accent=(6, 40, 70), bg="diagonal", deco="circles"),
    "sunset":   dict(top=(58, 12, 64), bottom=(190, 55, 80), accent=(255, 214, 102), accent2=(255, 255, 255),
                     on_accent=(58, 12, 64), bg="diagonal", deco="bands"),
    "forest":   dict(top=(8, 38, 30), bottom=(18, 92, 70), accent=(190, 242, 100), accent2=(255, 255, 255),
                     on_accent=(8, 38, 30), bg="radial", deco="dots"),
    "royal":    dict(top=(30, 14, 84), bottom=(86, 40, 180), accent=(0, 230, 190), accent2=(255, 160, 90),
                     on_accent=(30, 14, 84), bg="vertical", deco="circles"),
    "charcoal": dict(top=(18, 18, 22), bottom=(52, 52, 64), accent=(255, 80, 110), accent2=(120, 220, 255),
                     on_accent=(255, 255, 255), bg="radial", deco="bands"),
    "light":    dict(top=(246, 248, 252), bottom=(214, 226, 250), accent=(36, 76, 230), accent2=(255, 120, 60),
                     on_accent=(255, 255, 255), bg="diagonal", deco="dots", light=True),
}

WHITE = (255, 255, 255)


def pick_theme(last=None, seed=None):
    """Pick a theme name that is not the same as the last post's theme."""
    names = [n for n in THEMES if n != last] or list(THEMES)
    return random.Random(seed).choice(names) if seed else random.choice(names)


def theme(name):
    t = dict(THEMES.get(name, THEMES["midnight"]))
    light = t.get("light", False)
    t["name"] = name
    t["text"] = (20, 24, 44) if light else WHITE
    t["muted"] = (95, 105, 140) if light else (170, 178, 200)
    t["soft"] = (52, 60, 90) if light else (220, 226, 240)
    t["track"] = (190, 200, 228) if light else (60, 66, 100)
    return t


_BOLD = ["assets/fonts/Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
         "C:/Windows/Fonts/arialbd.ttf"]
_REG = ["assets/fonts/Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "C:/Windows/Fonts/arial.ttf"]


def font(bold, size):
    for p in (_BOLD if bold else _REG):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size=size)


def gradient(w, h, t):
    """Background in the theme's style: vertical, diagonal or radial, plus soft decoration."""
    if t["bg"] == "radial":
        g = ImageOps.invert(Image.radial_gradient("L")).resize((w, h))
    elif t["bg"] == "diagonal":
        s = int(math.hypot(w, h)) + 4
        g = Image.linear_gradient("L").resize((s, s)).rotate(35, resample=Image.BICUBIC)
        g = g.crop(((s - w) // 2, (s - h) // 2, (s - w) // 2 + w, (s - h) // 2 + h))
    else:
        g = Image.linear_gradient("L").resize((w, h))
    img = ImageOps.colorize(g, black=t["top"], white=t["bottom"]).convert("RGBA")
    return Image.alpha_composite(img, _deco(w, h, t)).convert("RGB")


def _deco(w, h, t):
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = t["accent2"] if t["deco"] == "circles" else t["accent"]
    a = 26 if t.get("light") else 30
    col = (*c, a)
    if t["deco"] == "circles":
        d.ellipse([w - 520, -260, w + 200, 460], fill=col)
        d.ellipse([-260, h - 520, 380, h + 120], fill=col)
    elif t["deco"] == "bands":
        for i, off in enumerate((0, 150, 300)):
            d.polygon([(w - 520 + off, 0), (w - 330 + off, 0), (w + 60 + off, h // 2), (w - 130 + off, h // 2)],
                      fill=(*c, a - i * 6))
    elif t["deco"] == "dots":
        for gx in range(0, 7):
            for gy in range(0, 5):
                d.ellipse([w - 120 - gx * 46, 60 + gy * 46, w - 104 - gx * 46, 76 + gy * 46], fill=(*c, 70))
    return layer


def wrap(draw, text, fnt, max_w):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if draw.textlength(t, font=fnt) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit_text(draw, text, bold, max_w, max_h, start, minimum, spacing=1.2):
    size = start
    while size >= minimum:
        f = font(bold, size)
        lines = wrap(draw, text, f, max_w)
        if len(lines) * size * spacing <= max_h:
            return f, lines, size
        size -= 2
    f = font(bold, minimum)
    return f, wrap(draw, text, f, max_w), minimum


def draw_lines(draw, lines, x, y, fnt, size, fill, spacing=1.2, center=False):
    for line in lines:
        if center:
            draw.text((x, y), line, font=fnt, fill=fill, anchor="ma")
        else:
            draw.text((x, y), line, font=fnt, fill=fill)
        y += int(size * spacing)
    return y


def pill(draw, x, y, text, t, size=34):
    f = font(True, size)
    w = int(draw.textlength(text, font=f)) + 64
    draw.rounded_rectangle([x, y, x + w, y + 66], radius=33, fill=t["accent"])
    draw.text((x + 32, y + 33), text, font=f, fill=t["on_accent"], anchor="lm")
    return w
