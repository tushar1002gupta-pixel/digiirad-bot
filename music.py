"""Background music for reels. Only royalty-free or self-made audio is used.

1. assets/music/ holds 12 original instrumental tracks made for this bot (no copyright). The bot
   rotates through them so a track is not reused until all have been played. You can add more royalty-free files.
2. If the folder is ever empty, a short original ambient loop is generated on the spot.
"""
import glob, math, os, random, struct, wave

MUSIC_DIR = os.path.join("assets", "music")
EXTS = (".mp3", ".m4a", ".wav", ".aac", ".ogg")
SR = 44100

# chord progressions as semitone offsets from the root note (A minor / C major / D minor / G major feel)
PROGRESSIONS = [
    [(0, 3, 7), (-4, 0, 3), (-2, 2, 5), (-5, -1, 2)],      # minor, moody
    [(0, 4, 7), (-3, 0, 4), (-5, -1, 2), (-7, -3, 0)],     # major, bright
    [(0, 3, 7), (5, 8, 12), (3, 7, 10), (7, 10, 14)],      # minor, lifted
    [(0, 4, 7), (7, 11, 14), (9, 12, 16), (5, 9, 12)],     # major, hopeful
]
ROOTS = [57, 60, 62, 55, 52, 59]   # MIDI notes


def _hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def list_tracks():
    """All tracks in assets/music/ (the 12 built-in ones plus any you add)."""
    return sorted({p for e in EXTS for p in glob.glob(os.path.join(MUSIC_DIR, "*" + e))})


def synth(path, seed=None, dur=10.0):
    rnd = random.Random(seed)
    prog = rnd.choice(PROGRESSIONS)
    root = rnd.choice(ROOTS)
    n = int(SR * dur)
    seg = dur / len(prog)
    left = [0.0] * n
    right = [0.0] * n
    for ci, chord in enumerate(prog):
        t0, t1 = ci * seg, (ci + 1) * seg
        i0, i1 = int(t0 * SR), min(n, int(t1 * SR))
        for k, semi in enumerate(chord):
            f = _hz(root + semi)
            for detune, pan in ((0.998, 0.65), (1.002, 0.35)):
                w = 2 * math.pi * f * detune / SR
                for i in range(i0, i1):
                    x = (i - i0) / SR
                    env = min(1.0, x / 0.5) * min(1.0, (t1 - t0 - x) / 0.6 + 0.0001)
                    v = math.sin(w * i) * env * 0.06
                    left[i] += v * (1 - pan) * 2
                    right[i] += v * pan * 2
        # arpeggio plucks, eight per chord segment
        step = seg / 8
        for j in range(8):
            semi = chord[j % len(chord)] + (12 if j % 2 else 24)
            f = _hz(root + semi)
            s = int((t0 + j * step) * SR)
            length = int(0.45 * SR)
            w = 2 * math.pi * f / SR
            for i in range(s, min(n, s + length)):
                x = (i - s) / SR
                v = math.sin(w * i) * math.exp(-x * 7) * 0.07
                left[i] += v * (0.6 if j % 2 else 0.4)
                right[i] += v * (0.4 if j % 2 else 0.6)
        # soft low pulse on every beat (two per half chord)
        for b in range(4):
            s = int((t0 + b * seg / 4) * SR)
            for i in range(s, min(n, s + int(0.25 * SR))):
                x = (i - s) / SR
                v = math.sin(2 * math.pi * (52 + 40 * math.exp(-x * 30)) * x) * math.exp(-x * 14) * 0.22
                left[i] += v
                right[i] += v
    peak = max(max(map(abs, left)), max(map(abs, right)), 1e-6)
    scale = 0.85 * 32767 / peak
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        frames = bytearray()
        for a, b in zip(left, right):
            frames += struct.pack("<hh", int(a * scale), int(b * scale))
        wf.writeframes(bytes(frames))
    return path


def get_track(outdir, seed=None, chosen=None):
    """Return (audio_path, is_temp). Uses the chosen track, or makes a simple one if there are none."""
    if chosen and os.path.exists(chosen):
        return chosen, False
    return synth(os.path.join(outdir, "_music.wav"), seed), True
