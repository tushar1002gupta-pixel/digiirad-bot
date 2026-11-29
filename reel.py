import os, subprocess
from PIL import Image, ImageDraw
from design import *
from config import BRAND, HANDLE

W, H, FPS, DUR = 1080, 1920, 30, 10
ENTER, EXIT = 0.5, 0.25
MUSIC = "assets/music.mp3"   # optional royalty-free track


def _ease(x):
    return 1 - (1 - x) ** 3


def _scene(kicker, text, sub=None, big=True):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0 = 90
    f, lines, size = fit_text(d, text, True, W - 2 * x0, 640, 110 if big else 92, 56)
    total_h = len(lines) * int(size * 1.2) + (130 if sub else 0)
    y = 760 - total_h // 2
    kw = int(d.textlength(kicker, font=font(True, 38))) + 70
    pill(d, (W - kw) // 2 + 0, y - 130, kicker, size=38)
    y = draw_lines(d, lines, W // 2, y, f, size, WHITE, center=True)
    if sub:
        d.text((W // 2, y + 50), sub, font=font(True, 62), fill=ACCENT, anchor="mm")
    return layer


def build(content, outdir, stamp):
    pts = content["reel_points"]
    scenes = [
        (0.0, 3.0, _scene(content["tag"].upper(), content["headline"])),
        (3.0, 5.5, _scene("KEY POINT 1", pts[0], big=False)),
        (5.5, 8.0, _scene("KEY POINT 2", pts[1], big=False)),
        (8.0, 10.0, _scene("FOLLOW FOR MORE", "Daily digital marketing updates", sub=HANDLE, big=False)),
    ]
    bg = gradient(W, H)
    bd = ImageDraw.Draw(bg)
    bd.text((W // 2, 215), BRAND.upper(), font=font(True, 40), fill=MUTED, anchor="mm")

    name = f"{stamp}_reel.mp4"
    out = os.path.join(outdir, name)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if os.path.exists(MUSIC):
        cmd += ["-stream_loop", "-1", "-i", MUSIC]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    cmd += ["-map", "0:v", "-map", "1:a", "-t", str(DUR), "-c:v", "libx264", "-preset", "medium",
            "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest",
            "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    for n in range(FPS * DUR):
        t = n / FPS
        start, end, layer = next(s for s in scenes if s[0] <= t < s[1]) if t < DUR else scenes[-1]
        k = _ease(min(1.0, (t - start) / ENTER))
        alpha = k * min(1.0, (end - t) / EXIT) if end < DUR else k
        frame = bg.copy()
        if alpha > 0:
            lay = layer
            if alpha < 1:
                lay = layer.copy()
                lay.putalpha(layer.getchannel("A").point(lambda v, a=alpha: int(v * a)))
            frame.paste(lay, (0, int((1 - k) * 70)), lay)
        fd = ImageDraw.Draw(frame)
        fd.rectangle([90, 150, W - 90, 158], fill=(60, 66, 100))
        fd.rectangle([90, 150, 90 + int((W - 180) * t / DUR), 158], fill=ACCENT)
        try:
            proc.stdin.write(frame.tobytes())
        except BrokenPipeError:
            break
    try:
        proc.stdin.close()
    except Exception:
        pass
    err = proc.stderr.read().decode(errors="ignore")
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed: {err}")
    return [name]
