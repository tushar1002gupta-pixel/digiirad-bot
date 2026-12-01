"""Generates 12 original instrumental loops into assets/music/ (mp3). Everything is synthesised from
scratch, so there is no copyright. Run once: python tools/make_tracks.py   (needs numpy + ffmpeg)"""
import os, subprocess, numpy as np

SR = 44100
OUT = os.path.join("assets", "music")
PROG = {
    "minor_a": [(0, 3, 7), (-4, 0, 3), (-2, 2, 5), (-5, -1, 2)],
    "major_a": [(0, 4, 7), (-3, 0, 4), (-5, -1, 2), (-7, -3, 0)],
    "minor_b": [(0, 3, 7), (5, 8, 12), (3, 7, 10), (7, 10, 14)],
    "major_b": [(0, 4, 7), (7, 11, 14), (9, 12, 16), (5, 9, 12)],
    "dorian":  [(0, 3, 7), (5, 9, 12), (0, 3, 7), (7, 10, 14)],
    "lofi":    [(0, 4, 7, 11), (5, 9, 12, 16), (2, 5, 9, 12), (7, 11, 14, 17)],
}
# name, root midi, progression, bpm, wave, arp pattern, kick, hats, arp octave, pad level
STYLES = [
    ("calm_focus",    57, "minor_a", 84,  "sine", [0, 1, 2, 1], True,  False, 12, 1.0),
    ("bright_start",  60, "major_a", 112, "tri",  [0, 1, 2, 1], True,  True,  12, 0.8),
    ("night_drive",   52, "minor_b", 100, "saw",  [0, 2, 1, 2], True,  True,  12, 0.7),
    ("soft_morning",  62, "major_b", 90,  "sine", [0, 2, 1, 2], False, False, 24, 1.0),
    ("lofi_study",    55, "lofi",    78,  "tri",  [0, 1, 2, 3], True,  True,  12, 0.9),
    ("tech_pulse",    57, "dorian",  120, "saw",  [0, 0, 2, 1], True,  True,  12, 0.6),
    ("sunny_walk",    64, "major_a", 108, "tri",  [0, 2, 1, 2], True,  True,  24, 0.8),
    ("deep_think",    50, "minor_a", 72,  "sine", [0, 1, 2, 1], False, False, 12, 1.1),
    ("hopeful_rise",  59, "major_b", 96,  "tri",  [0, 1, 2, 3], True,  False, 12, 0.9),
    ("city_groove",   53, "dorian",  104, "saw",  [0, 2, 1, 2], True,  True,  12, 0.7),
    ("clean_launch",  60, "lofi",    116, "tri",  [0, 1, 2, 1], True,  True,  24, 0.8),
    ("quiet_focus",   55, "minor_b", 80,  "sine", [0, 2, 1, 2], False, True,  12, 1.0),
]


def hz(m):
    return 440.0 * 2 ** ((np.asarray(m, dtype=float) - 69) / 12)


def osc(kind, f, t):
    ph = (f * t) % 1.0
    if kind == "sine":
        return np.sin(2 * np.pi * ph)
    if kind == "tri":
        return 4 * np.abs(ph - 0.5) - 1
    return (2 * ph - 1) * 0.6   # soft saw


def render(style, seed):
    name, root, prog, bpm, wave, arp, kick, hats, aoct, pad = style
    rnd = np.random.default_rng(seed)
    beat = 60.0 / bpm
    bars = 6
    dur = bars * 4 * beat
    n = int(dur * SR)
    t = np.arange(n) / SR
    L = np.zeros(n); R = np.zeros(n)
    chords = PROG[prog]
    bar = 4 * beat
    for b in range(bars):
        chord = chords[b % len(chords)]
        s, e = int(b * bar * SR), int((b + 1) * bar * SR)
        tt = t[s:e] - t[s]
        env = np.minimum(1, tt / 0.4) * np.minimum(1, (bar - tt) / 0.5)
        for semi in chord:
            f = hz(root + semi)
            a = osc(wave, f * 0.998, tt) * env * 0.05 * pad
            c = osc(wave, f * 1.002, tt) * env * 0.05 * pad
            L[s:e] += a * 1.3 + c * 0.7
            R[s:e] += a * 0.7 + c * 1.3
        # bass note
        bf = hz(root + chord[0] - 12)
        L[s:e] += np.sin(2 * np.pi * bf * tt) * env * 0.12
        R[s:e] += np.sin(2 * np.pi * bf * tt) * env * 0.12
        # arpeggio, 8th notes
        for j in range(8):
            semi = chord[arp[j % len(arp)] % len(chord)] + aoct
            st = s + int(j * beat / 2 * SR)
            ln = int(0.5 * SR)
            en = min(n, st + ln)
            x = np.arange(en - st) / SR
            v = osc("tri" if wave != "saw" else "sine", hz(root + semi), x) * np.exp(-x * 6.5) * 0.08
            pan = 0.35 + 0.3 * (j % 2)
            L[st:en] += v * (1 - pan) * 2
            R[st:en] += v * pan * 2
        if kick:
            for k in range(4):
                st = s + int(k * beat * SR)
                en = min(n, st + int(0.28 * SR))
                x = np.arange(en - st) / SR
                v = np.sin(2 * np.pi * (50 + 55 * np.exp(-x * 28)) * x) * np.exp(-x * 12) * 0.3
                L[st:en] += v; R[st:en] += v
        if hats:
            for k in range(8):
                st = s + int((k + 0.5) * beat / 2 * SR) if k % 2 else s + int(k * beat / 2 * SR)
                en = min(n, st + int(0.05 * SR))
                x = np.arange(en - st) / SR
                v = rnd.uniform(-1, 1, en - st) * np.exp(-x * 90) * (0.05 if k % 2 else 0.028)
                L[st:en] += v; R[st:en] += v
    # gentle echo for space
    d = int(0.28 * SR)
    L[d:] += L[:-d] * 0.22; R[d:] += R[:-d] * 0.22
    peak = max(np.abs(L).max(), np.abs(R).max())
    st = np.stack([L, R], 1) / peak * 0.85
    return (st * 32767).astype("<i2")


def main():
    os.makedirs(OUT, exist_ok=True)
    for i, style in enumerate(STYLES, 1):
        wav = os.path.join(OUT, "_tmp.wav")
        data = render(style, seed=i * 17)
        import wave
        with wave.open(wav, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())
        mp3 = os.path.join(OUT, f"track{i:02d}_{style[0]}.mp3")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-codec:a", "libmp3lame", "-q:a", "4", mp3], check=True)
        os.remove(wav)
        print("made", mp3)


if __name__ == "__main__":
    main()
