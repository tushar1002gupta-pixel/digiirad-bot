import os
from PIL import Image, ImageDraw, ImageFont, ImageOps

BG_TOP = (11, 16, 32)
BG_BOTTOM = (30, 20, 70)
ACCENT = (255, 122, 61)
ACCENT2 = (0, 209, 178)
WHITE = (255, 255, 255)
MUTED = (170, 178, 200)
SOFT = (220, 226, 240)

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


def gradient(w, h, top=BG_TOP, bottom=BG_BOTTOM):
    g = Image.linear_gradient("L").resize((w, h))
    return ImageOps.colorize(g, black=top, white=bottom).convert("RGB")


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


def pill(draw, x, y, text, fill=ACCENT, color=BG_TOP, size=34):
    f = font(True, size)
    w = int(draw.textlength(text, font=f)) + 64
    draw.rounded_rectangle([x, y, x + w, y + 66], radius=33, fill=fill)
    draw.text((x + 32, y + 33), text, font=f, fill=color, anchor="lm")
    return w
