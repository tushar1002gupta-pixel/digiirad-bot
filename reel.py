"""Reel builder: one scene per spoken phrase. Each scene has its own icon, and the words are highlighted
as the voice says them. The first frame is already a finished cover (kicker + full hook line)."""
import math, os, subprocess
from PIL import Image, ImageDraw
from design import gradient, font, fit_text, highlight_words, pill, theme, logo_chip
import icons, music, voice
from config import BRAND, HANDLE, REEL_LANGUAGE

W, H, FPS = 1080, 1920, 30
TAIL, MIN_DUR, MAX_DUR = 1.1, 8, 45        # seconds
NO_VOICE_PHRASE = 2.4                      # seconds per phrase when there is no voice
SWITCH = 0.12                              # a scene starts this long before its phrase is spoken
ENTER = 0.32
BADGE = 300


def _ease(x):
    return 1 - (1 - x) ** 3


def _back(x):                              # ease with a small overshoot, for the icon pop
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def _mix(a, b, k):
    return tuple(int(a[i] * (1 - k) + b[i] * k) for i in range(3))


def cta_text():
    if REEL_LANGUAGE == "hinglish":
        return f"Roz ke digital marketing updates ke liye {BRAND} ko follow karein."
    return f"Follow {BRAND} for daily digital marketing updates."


def _plan(text, kind, tag, variant, t):
    """Work out where the icon and every word go for one scene (done once per scene, not per frame)."""
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    x0 = 90
    left = variant == 2
    f, lines, size = fit_text(probe, text, True, W - 2 * x0, 520, 100, 56, spacing=1.22)
    lh = int(size * 1.22)
    block = len(lines) * lh
    if kind == "cta":
        icon_cy, text_cy = None, 1180
    elif variant == 1:
        icon_cy, text_cy = 1250, 700
    else:
        icon_cy, text_cy = 610, 1130
    y = text_cy - block // 2
    space = probe.textlength(" ", font=f)
    words, idx = [], 0
    for line in lines:
        ws = line.split()
        wd = [probe.textlength(w, font=f) for w in ws]
        total = sum(wd) + space * (len(ws) - 1)
        x = x0 if left else (W - total) / 2
        for w, wi in zip(ws, wd):
            words.append({"w": w, "x": x, "y": y, "wd": wi, "i": idx})
            x += wi + space
            idx += 1
        y += lh
    return {"text": text, "kind": kind, "tag": tag, "font": f, "size": size, "words": words, "left": left,
            "icon_cy": icon_cy, "icon_cx": (x0 + BADGE // 2 + 20) if left else W // 2,
            "top": text_cy - block // 2, "bottom": text_cy + block // 2, "hl": highlight_words(text)}


def _word_times(sc, start, end):
    """Each word gets a share of the phrase's speaking time, by its length."""
    wts = [len(w["w"]) + 1 for w in sc["words"]]
    tot = float(sum(wts))
    acc = 0.0
    out = []
    for wt in wts:
        out.append((start + (acc / tot) * (end - start) - 0.03, start + ((acc + wt) / tot) * (end - start) - 0.03))
        acc += wt
    out[-1] = (out[-1][0], end + 0.2)
    return out


def _draw(frame, sc, times, icon_img, chips, tt, k, alpha, t, first):
    # 1) highlighter stripe behind the word being spoken (drawn on the frame so the text stays crisp on top)
    fd = ImageDraw.Draw(frame, "RGBA")
    for w, (ws, we) in zip(sc["words"], times):
        if ws <= tt < we:
            rise = int((1 - k) * 0) if not first else 0
            fd.rounded_rectangle([w["x"] - 10, w["y"] + sc["size"] * 0.50 + rise, w["x"] + w["wd"] + 10,
                                  w["y"] + sc["size"] * 1.10 + rise], radius=12, fill=(*t["accent2"], 135))
    # 2) everything else on a transparent layer so the scene can fade as a whole
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if icon_img is not None and sc["icon_cy"] is not None:
        s = 1.0 if first else 0.72 + 0.28 * _back(k)
        im = icon_img if abs(s - 1) < 0.01 else icon_img.resize((int(icon_img.width * s), int(icon_img.height * s)),
                                                                 Image.LANCZOS)
        fl = 0 if first else int(7 * math.sin(tt * 3.2))
        layer.alpha_composite(im, (int(sc["icon_cx"] - im.width / 2), int(sc["icon_cy"] - im.height / 2 + fl)))
    if sc["kind"] == "cta" and chips.get("big"):
        big = chips["big"]
        layer.alpha_composite(big, ((W - big.width) // 2 if not sc["left"] else 90, 400))
    if sc["kind"] == "hook":
        kw = int(d.textlength(sc["tag"], font=font(True, 38))) + 70
        pill(d, 90 if sc["left"] else (W - kw) // 2, sc["top"] - 118, sc["tag"], t, size=38)
    for w, (ws, we) in zip(sc["words"], times):
        spoken = tt >= ws - 0.02
        if sc["kind"] != "hook" and not spoken:          # later scenes reveal word by word
            continue
        rise = 0 if (sc["kind"] == "hook" or tt - ws > 0.18) else int((1 - _ease(max(0.0, (tt - ws) / 0.18))) * 16)
        if w["w"].strip(".,:;!?\"'()").lower() in sc["hl"]:
            col = t["accent"]
        else:
            col = t["text"]
        d.text((w["x"], w["y"] + rise), w["w"], font=sc["font"], fill=col)
    if sc["kind"] == "cta":
        d.text((W // 2 if not sc["left"] else 90, sc["bottom"] + 70), HANDLE, font=font(True, 62), fill=t["accent"],
               anchor="mm" if not sc["left"] else "lm")
    if alpha < 1:
        layer.putalpha(layer.getchannel("A").point(lambda v, a=alpha: int(v * a)))
    frame.paste(layer, (0, 0), layer)


def build(content, outdir, stamp, theme_name="midnight", variant=0, track=None):
    t = theme(theme_name)
    lines = content["voice_lines"]
    phrases = [l["text"] for l in lines] + [cta_text()]
    kinds = ["hook", "body", "body", "body", "cta"]
    scenes = [_plan(p, k, content["tag"].upper(), variant, t) for p, k in zip(phrases, kinds)]
    icon_imgs = [icons.badge(l["icon"], BADGE, t) for l in lines] + [None]

    vo = voice.make_phrase_voice(phrases, outdir, stamp)
    if vo:
        voice_file, stamps, total = vo
        dur = min(MAX_DUR, max(MIN_DUR, math.ceil(total + TAIL)))
    else:
        voice_file, step = None, NO_VOICE_PHRASE + 0.18
        stamps = [(0.35 + i * step, 0.35 + i * step + NO_VOICE_PHRASE) for i in range(5)]
        dur = min(MAX_DUR, max(MIN_DUR, math.ceil(stamps[-1][1] + TAIL)))
    bounds = [0.0] + [max(0.0, stamps[i][0] - SWITCH) for i in range(1, 5)] + [float(dur)]
    word_times = [_word_times(sc, *stamps[i]) for i, sc in enumerate(scenes)]

    bg = gradient(W, H, t)
    chip = logo_chip(104)
    if chip:                                                 # small logo badge at the top of every scene
        bg.paste(chip, ((W - chip.width) // 2, 182), chip)
    else:
        ImageDraw.Draw(bg).text((W // 2, 215), BRAND.upper(), font=font(True, 40), fill=t["muted"], anchor="mm")
    chips = {"big": logo_chip(250)}

    music_file, temp_music = music.get_track(outdir, seed=stamp, chosen=track)
    name = f"{stamp}_reel.mp4"
    out = os.path.join(outdir, name)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-stream_loop", "-1", "-i", music_file]
    if voice_file:
        cmd += ["-i", voice_file, "-filter_complex",
                f"[1:a]volume=0.14,afade=t=in:st=0:d=0.8,afade=t=out:st={dur - 1.2}:d=1.2[m];"
                f"[2:a]volume=1.5,alimiter=limit=0.95[v];"
                f"[m][v]amix=inputs=2:duration=longest:normalize=0[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a",
                "-af", f"afade=t=in:st=0:d=0.6,afade=t=out:st={dur - 1}:d=1,volume=0.9"]
    cmd += ["-t", str(dur), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    for n in range(FPS * dur):
        tt = n / FPS
        i = next((j for j in range(5) if bounds[j] <= tt < bounds[j + 1]), 4)
        first = i == 0
        k = 1.0 if first else _ease(min(1.0, (tt - bounds[i]) / ENTER))
        alpha = (1.0 if first else k) * (min(1.0, (bounds[i + 1] - tt) / 0.15) if i < 4 else 1.0)
        frame = bg.copy()
        if alpha > 0:
            _draw(frame, scenes[i], word_times[i], icon_imgs[i], chips, tt, k, alpha, t, first)
        fd = ImageDraw.Draw(frame)
        fd.rectangle([90, 150, W - 90, 158], fill=t["track"])
        fd.rectangle([90, 150, 90 + int((W - 180) * tt / dur), 158], fill=t["accent"])
        try:
            proc.stdin.write(frame.tobytes())
        except BrokenPipeError:
            break
    try:
        proc.stdin.close()
    except Exception:
        pass
    err = proc.stderr.read().decode(errors="ignore")
    code = proc.wait()
    for p, tmp in ((music_file, temp_music), (voice_file, True)):
        if p and tmp and os.path.exists(p):
            os.remove(p)
    if code != 0:
        raise RuntimeError(f"ffmpeg failed: {err}")
    return [name]
