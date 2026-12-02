"""Small vector-style icons drawn with Pillow, shown on a round badge in the middle of each reel scene."""
import math
from PIL import Image, ImageDraw, ImageFilter
from design import font

NAMES = ["search", "up", "down", "warning", "check", "clock", "money", "target", "bolt", "people",
         "bell", "globe", "lock", "star"]
S = 4          # draw at 4x and shrink for smooth edges
C = 400        # design grid


def _line(d, pts, w, col):
    d.line(pts, fill=col, width=w, joint="curve")
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=col)


def _glyph(name, d, a, b):
    """a = main colour, b = second colour; coordinates on a 400x400 grid (already scaled by S)."""
    k = S
    P = lambda *pts: [(x * k, y * k) for x, y in pts]
    w = 22 * k
    if name == "search":
        d.ellipse([105 * k, 95 * k, 245 * k, 235 * k], outline=a, width=w)
        _line(d, P((232, 225), (300, 293)), 26 * k, b)
    elif name in ("up", "down"):
        pts = [(85, 275), (150, 205), (205, 245), (300, 125)]
        if name == "down":
            pts = [(x, 400 - y) for x, y in pts]
        _line(d, P(*pts), w, a)
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        ang = math.atan2(y2 - y1, x2 - x1)
        tip = (x2 + 14 * math.cos(ang), y2 + 14 * math.sin(ang))
        L = 52
        d.polygon(P(tip, (tip[0] - L * math.cos(ang - .5), tip[1] - L * math.sin(ang - .5)),
                    (tip[0] - L * math.cos(ang + .5), tip[1] - L * math.sin(ang + .5))), fill=b)
    elif name == "warning":
        d.polygon(P((200, 80), (320, 292), (80, 292)), outline=a, width=w)
        _line(d, P((200, 150), (200, 232)), 24 * k, b)
        d.ellipse([186 * k, 252 * k, 214 * k, 280 * k], fill=b)
    elif name == "check":
        d.ellipse([85 * k, 85 * k, 315 * k, 315 * k], outline=a, width=w)
        _line(d, P((140, 205), (185, 250), (262, 160)), 26 * k, b)
    elif name == "clock":
        d.ellipse([85 * k, 85 * k, 315 * k, 315 * k], outline=a, width=w)
        _line(d, P((200, 200), (200, 135)), 20 * k, b)
        _line(d, P((200, 200), (250, 228)), 20 * k, b)
    elif name == "money":
        d.ellipse([85 * k, 85 * k, 315 * k, 315 * k], outline=a, width=w)
        f = font(True, 170 * k)
        d.text((200 * k, 205 * k), "\u20b9", font=f, fill=b, anchor="mm")
    elif name == "target":
        for r, col in ((125, a), (80, b), (36, a)):
            d.ellipse([(200 - r) * k, (200 - r) * k, (200 + r) * k, (200 + r) * k], outline=col, width=18 * k)
        d.ellipse([186 * k, 186 * k, 214 * k, 214 * k], fill=b)
    elif name == "bolt":
        d.polygon(P((225, 70), (115, 225), (190, 225), (165, 335), (290, 170), (212, 170)), fill=b, outline=a, width=10 * k)
    elif name == "people":
        for cx, col, sc in ((150, a, 0.9), (255, b, 1.0)):
            r = 38 * sc
            d.ellipse([(cx - r) * k, (125 - r) * k, (cx + r) * k, (125 + r) * k], fill=col)
            d.pieslice([(cx - 70 * sc) * k, 185 * k, (cx + 70 * sc) * k, 325 * k], 180, 360, fill=col)
    elif name == "bell":
        d.pieslice([120 * k, 90 * k, 280 * k, 250 * k], 180, 360, fill=a)
        d.polygon(P((120, 170), (280, 170), (315, 270), (85, 270)), fill=a)
        d.ellipse([175 * k, 268 * k, 225 * k, 318 * k], fill=b)
    elif name == "globe":
        d.ellipse([85 * k, 85 * k, 315 * k, 315 * k], outline=a, width=w)
        d.ellipse([145 * k, 85 * k, 255 * k, 315 * k], outline=b, width=16 * k)
        _line(d, P((85, 200), (315, 200)), 16 * k, b)
    elif name == "lock":
        d.rounded_rectangle([105 * k, 175 * k, 295 * k, 320 * k], radius=26 * k, fill=a)
        d.arc([135 * k, 90 * k, 265 * k, 240 * k], 180, 360, fill=a, width=w)
        d.ellipse([184 * k, 218 * k, 216 * k, 250 * k], fill=b)
        d.rectangle([194 * k, 240 * k, 206 * k, 278 * k], fill=b)
    elif name == "star":
        pts = []
        for i in range(10):
            r = 135 if i % 2 == 0 else 58
            ang = -math.pi / 2 + i * math.pi / 5
            pts.append((200 + r * math.cos(ang), 205 + r * math.sin(ang)))
        d.polygon(P(*pts), fill=b, outline=a, width=10 * k)


def badge(name, size, t):
    """Round badge with the icon inside. Light themes get a white badge with a soft shadow."""
    name = name if name in NAMES else "bolt"
    light = t.get("light", False)
    pad = int(size * 0.12)
    out = Image.new("RGBA", (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
    if light:
        sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([pad, pad + 12, pad + size, pad + size + 12], fill=(40, 50, 110, 70))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
        ImageDraw.Draw(out).ellipse([pad, pad, pad + size, pad + size], fill=(255, 255, 255, 255))
    else:
        d = ImageDraw.Draw(out)
        d.ellipse([pad, pad, pad + size, pad + size], fill=(255, 255, 255, 26))
        d.ellipse([pad, pad, pad + size, pad + size], outline=(*t["accent"], 150), width=4)
    big = Image.new("RGBA", (C * S, C * S), (0, 0, 0, 0))
    _glyph(name, ImageDraw.Draw(big), t["accent"], t["accent2"])
    g = big.resize((int(size * 0.8), int(size * 0.8)), Image.LANCZOS)
    out.alpha_composite(g, (pad + (size - g.width) // 2, pad + (size - g.height) // 2))
    return out
