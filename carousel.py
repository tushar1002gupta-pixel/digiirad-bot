import os
from PIL import ImageDraw
from design import *
from config import BRAND, HANDLE

W, H, M = 1080, 1350, 80


def _footer(d, page, total):
    d.text((M, H - 90), BRAND.upper(), font=font(True, 34), fill=WHITE, anchor="lm")
    d.text((W - M, H - 90), f"{page}/{total}", font=font(False, 34), fill=MUTED, anchor="rm")


def _cover(c, total):
    img = gradient(W, H)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 16], fill=ACCENT)
    pill(d, M, 110, c["tag"].upper())
    f, lines, size = fit_text(d, c["headline"], True, W - 2 * M, 620, 100, 56)
    y = draw_lines(d, lines, M, 330, f, size, WHITE)
    d.rectangle([M, y + 30, M + 160, y + 40], fill=ACCENT2)
    d.text((M, y + 90), "Today's digital marketing update", font=font(False, 40), fill=MUTED)
    d.text((W - M, H - 190), "Swipe  \u2192", font=font(True, 46), fill=ACCENT, anchor="rm")
    _footer(d, 1, total)
    return img


def _content(i, s, page, total):
    img = gradient(W, H)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 16], fill=ACCENT)
    d.text((M, 120), f"{i:02d}", font=font(True, 160), fill=ACCENT)
    f, lines, size = fit_text(d, s["title"], True, W - 2 * M, 300, 72, 46)
    y = draw_lines(d, lines, M, 360, f, size, WHITE)
    d.rectangle([M, y + 20, M + 120, y + 28], fill=ACCENT2)
    f2, l2, s2 = fit_text(d, s["body"], False, W - 2 * M, H - (y + 70) - 200, 52, 34, spacing=1.35)
    draw_lines(d, l2, M, y + 70, f2, s2, SOFT, spacing=1.35)
    _footer(d, page, total)
    return img


def _outro(c, total):
    img = gradient(W, H)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 16], fill=ACCENT)
    f, lines, size = fit_text(d, "Want daily digital marketing updates?", True, W - 2 * M, 400, 84, 50)
    y = draw_lines(d, lines, W // 2, 330, f, size, WHITE, center=True)
    w = int(d.textlength(HANDLE, font=font(True, 56))) + 100
    d.rounded_rectangle([(W - w) // 2, y + 60, (W + w) // 2, y + 170], radius=55, fill=ACCENT)
    d.text((W // 2, y + 115), HANDLE, font=font(True, 56), fill=BG_TOP, anchor="mm")
    d.text((W // 2, y + 260), "Follow  \u2022  Save  \u2022  Share", font=font(False, 42), fill=SOFT, anchor="mm")
    d.text((W // 2, y + 340), f"Source: {c.get('source', '')}", font=font(False, 32), fill=MUTED, anchor="mm")
    _footer(d, total, total)
    return img


def build(content, outdir, stamp):
    slides = content["slides"]
    total = len(slides) + 2
    images = [_cover(content, total)]
    for i, s in enumerate(slides, 1):
        images.append(_content(i, s, i + 1, total))
    images.append(_outro(content, total))
    files = []
    for n, img in enumerate(images, 1):
        name = f"{stamp}_slide{n}.jpg"
        img.convert("RGB").save(os.path.join(outdir, name), "JPEG", quality=92)
        files.append(name)
    return files
