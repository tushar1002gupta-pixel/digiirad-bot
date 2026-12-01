import os, subprocess
from PIL import Image, ImageDraw
from design import gradient, font, fit_text, draw_lines, pill, theme
import music
from config import BRAND, HANDLE

W, H, FPS, DUR = 1080, 1920, 30, 10
ENTER, EXIT = 0.5, 0.25


def _ease(x):
    return 1 - (1 - x) ** 3


def _scene(kicker, text, t, sub=None, big=True, variant=0):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0 = 90
    f, lines, size = fit_text(d, text, True, W - 2 * x0, 640, 110 if big else 92, 56)
    total_h = len(lines) * int(size * 1.2) + (130 if sub else 0)
    left = variant == 1                       # layout 1: left-aligned text
    y = (860 if variant == 2 else 760) - total_h // 2   # layout 2: text sits lower
    kw = int(d.textlength(kicker, font=font(True, 38))) + 70
    pill(d, x0 if left else (W - kw) // 2, y - 130, kicker, t, size=38)
    y = draw_lines(d, lines, x0 if left else W // 2, y, f, size, t["text"], center=not left)
    if sub:
        d.text((x0 if left else W // 2, y + 50), sub, font=font(True, 62), fill=t["accent"],
               anchor="lm" if left else "mm")
    return layer


def build(content, outdir, stamp, theme_name="midnight", variant=0, track=None):
    t = theme(theme_name)
    pts = content["reel_points"]
    scenes = [
        (0.0, 3.0, _scene(content["tag"].upper(), content["headline"], t, variant=variant)),
        (3.0, 5.5, _scene("KEY POINT 1", pts[0], t, big=False, variant=variant)),
        (5.5, 8.0, _scene("KEY POINT 2", pts[1], t, big=False, variant=variant)),
        (8.0, 10.0, _scene("FOLLOW FOR MORE", "Daily digital marketing updates", t, sub=HANDLE, big=False, variant=variant)),
    ]
    bg = gradient(W, H, t)
    bd = ImageDraw.Draw(bg)
    bd.text((W // 2, 215), BRAND.upper(), font=font(True, 40), fill=t["muted"], anchor="mm")

    audio, temp_audio = music.get_track(outdir, seed=stamp, chosen=track)
    name = f"{stamp}_reel.mp4"
    out = os.path.join(outdir, name)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-stream_loop", "-1", "-i", audio]
    cmd += ["-map", "0:v", "-map", "1:a", "-t", str(DUR),
            "-af", f"afade=t=in:st=0:d=0.6,afade=t=out:st={DUR - 1}:d=1,volume=0.9",
            "-c:v", "libx264", "-preset", "medium",
            "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-shortest",
            "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    for n in range(FPS * DUR):
        tt = n / FPS
        start, end, layer = next(s for s in scenes if s[0] <= tt < s[1]) if tt < DUR else scenes[-1]
        k = _ease(min(1.0, (tt - start) / ENTER))
        alpha = k * min(1.0, (end - tt) / EXIT) if end < DUR else k
        frame = bg.copy()
        if alpha > 0:
            lay = layer
            if alpha < 1:
                lay = layer.copy()
                lay.putalpha(layer.getchannel("A").point(lambda v, a=alpha: int(v * a)))
            frame.paste(lay, (0, int((1 - k) * 70)), lay)
        fd = ImageDraw.Draw(frame)
        fd.rectangle([90, 150, W - 90, 158], fill=t["track"])
        fd.rectangle([90, 150, 90 + int((W - 180) * tt / DUR), 158], fill=t["accent"])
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
    if temp_audio and os.path.exists(audio):
        os.remove(audio)
    if code != 0:
        raise RuntimeError(f"ffmpeg failed: {err}")
    return [name]
