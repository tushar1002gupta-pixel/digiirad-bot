import os
from PIL import ImageDraw
from design import gradient, font, fit_text, draw_lines, draw_rich, highlight_words, pill, theme, logo_chip
from config import BRAND, HANDLE

W, H, M = 1080, 1350, 80


def _footer(img, d, page, total, t):
    chip = logo_chip(56)
    tx = M
    if chip:                                   # small logo badge in the footer
        img.paste(chip, (M, H - 90 - chip.height // 2), chip)
        tx = M + chip.width + 18
    d.text((tx, H - 90), BRAND.upper(), font=font(True, 34), fill=t["text"], anchor="lm")
    d.text((W - M, H - 90), f"{page}/{total}", font=font(False, 34), fill=t["muted"], anchor="rm")


def _top_bar(d, t, variant):
    # the accent bar sits on top, on the left edge or at the bottom, depending on the theme variant
    if variant == 0:
        d.rectangle([0, 0, W, 16], fill=t["accent"])
    elif variant == 1:
        d.rectangle([0, 0, 18, H], fill=t["accent"])
    else:
        d.rectangle([0, H - 16, W, H], fill=t["accent"])


def _cover(c, total, t, v):
    img = gradient(W, H, t)
    d = ImageDraw.Draw(img)
    _top_bar(d, t, v)
    pill(d, M, 110, c["tag"].upper(), t)
    chip = logo_chip(96)
    if chip:                                   # logo badge, top right of the cover
        img.paste(chip, (W - M - chip.width, 96), chip)
    f, lines, size = fit_text(d, c["headline"], True, W - 2 * M, 620, 100, 56)
    y = draw_rich(d, lines, M, 330, f, size, t["text"], t["accent"], highlight_words(c["headline"]))
    d.rectangle([M, y + 30, M + 160, y + 40], fill=t["accent2"])
    d.text((M, y + 90), "Today's digital marketing update", font=font(False, 40), fill=t["muted"])
    d.text((W - M, H - 190), "Swipe  \u2192", font=font(True, 46), fill=t["accent"], anchor="rm")
    _footer(img, d, 1, total, t)
    return img


def _content(i, s, page, total, t, v):
    img = gradient(W, H, t)
    d = ImageDraw.Draw(img)
    _top_bar(d, t, v)
    d.text((M, 120), f"{i:02d}", font=font(True, 160), fill=t["accent"])
    f, lines, size = fit_text(d, s["title"], True, W - 2 * M, 300, 72, 46)
    y = draw_lines(d, lines, M, 360, f, size, t["text"])
    d.rectangle([M, y + 20, M + 120, y + 28], fill=t["accent2"])
    f2, l2, s2 = fit_text(d, s["body"], False, W - 2 * M, H - (y + 70) - 200, 52, 34, spacing=1.35)
    draw_lines(d, l2, M, y + 70, f2, s2, t["soft"], spacing=1.35)
    _footer(img, d, page, total, t)
    return img


def _outro(c, total, t, v):
    img = gradient(W, H, t)
    d = ImageDraw.Draw(img)
    _top_bar(d, t, v)
    chip = logo_chip(230)
    top = 330
    if chip:                                   # big logo on the last slide
        img.paste(chip, ((W - chip.width) // 2, 150), chip)
        top = 150 + chip.height + 60
    f, lines, size = fit_text(d, "Want daily digital marketing updates?", True, W - 2 * M, 360, 80, 50)
    y = draw_lines(d, lines, W // 2, top, f, size, t["text"], center=True)
    w = int(d.textlength(HANDLE, font=font(True, 56))) + 100
    d.rounded_rectangle([(W - w) // 2, y + 60, (W + w) // 2, y + 170], radius=55, fill=t["accent"])
    d.text((W // 2, y + 115), HANDLE, font=font(True, 56), fill=t["on_accent"], anchor="mm")
    d.text((W // 2, y + 260), "Follow  \u2022  Save  \u2022  Share", font=font(False, 42), fill=t["soft"], anchor="mm")
    d.text((W // 2, y + 340), f"Source: {c.get('source', '')}", font=font(False, 32), fill=t["muted"], anchor="mm")
    _footer(img, d, total, total, t)
    return img


def build(content, outdir, stamp, theme_name="midnight", variant=0):
    t = theme(theme_name)
    slides = content["slides"]
    total = len(slides) + 2
    images = [_cover(content, total, t, variant)]
    for i, s in enumerate(slides, 1):
        images.append(_content(i, s, i + 1, total, t, variant))
    images.append(_outro(content, total, t, variant))
    files = []
    for n, img in enumerate(images, 1):
        name = f"{stamp}_slide{n}.jpg"
        img.convert("RGB").save(os.path.join(outdir, name), "JPEG", quality=92)
        files.append(name)
    return files
