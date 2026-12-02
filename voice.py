"""Spoken voiceover for reels, made with Google's Gemini text-to-speech (same GEMINI_API_KEY as the writing).
If the voice cannot be made for any reason, the reel is still produced with music only."""
import base64, os, re, subprocess, time, wave, requests
from config import GEMINI_API_KEY, REEL_LANGUAGE

# newest first; the bot tries each until one works. Set VOICE_MODEL to force a specific one.
_MODELS = [m for m in dict.fromkeys([os.getenv("VOICE_MODEL") or "", "gemini-3.8-flash-tts",
                                     "gemini-3.8-flash-lite-tts", "gemini-3.1-flash-tts-preview"]) if m]
VOICE = os.getenv("REEL_VOICE", "Kore")          # set to "off" to make reels without a voice
_STYLES = {
    "english": "clear, confident and friendly, like a digital marketing expert from India, natural pace, slightly energetic",
    "hinglish": "natural, warm and energetic Hinglish (Hindi and English mixed) the way a young Indian digital marketer "
                "talks, clear pronunciation, natural pace",
}
STYLE = os.getenv("REEL_VOICE_STYLE") or _STYLES.get(REEL_LANGUAGE, _STYLES["english"])
_working = None                                   # the model that worked last time, tried first next time


def _request(model, script):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    part = {"text": script, "speech_metadata": {"style": STYLE}} if model.startswith("gemini-3.8") \
        else {"text": f"Say in a {STYLE} voice: {script}"}
    body = {"contents": [{"role": "user", "parts": [part]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}}
    return requests.post(url, headers={"x-goog-api-key": GEMINI_API_KEY}, json=body, timeout=120)


def _to_wav(raw, mime, out_wav):
    """The API returns WAV or raw 16-bit PCM (usually 24 kHz mono). Convert either to a 44.1 kHz stereo wav."""
    tmp = out_wav + ".src"
    with open(tmp, "wb") as f:
        f.write(raw)
    if raw[:4] == b"RIFF":
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", tmp]
    else:
        m = re.search(r"rate=(\d+)", mime or "")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", m.group(1) if m else "24000",
               "-ac", "1", "-i", tmp]
    subprocess.run(cmd + ["-ar", "44100", "-ac", "2", out_wav], check=True)
    os.remove(tmp)


def _duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def _speak(script, out_wav):
    """One text-to-speech request (tries the models in turn). Returns the wav path or None."""
    global _working
    order = ([_working] + [m for m in _MODELS if m != _working]) if _working else list(_MODELS)
    for model in order:
        for attempt in range(3):
            try:
                r = _request(model, script)
                if r.status_code == 404:
                    print(f"[voice] {model}: not available")
                    break
                if r.status_code in (429, 500, 503):
                    print(f"[voice] {model}: busy ({r.status_code}), waiting")
                    time.sleep(12 * (attempt + 1))
                    continue
                if r.status_code >= 400:
                    print(f"[voice] {model}: error {r.status_code} {r.text[:200]}")
                    break
                for p in r.json()["candidates"][0]["content"]["parts"]:
                    blob = p.get("inlineData") or p.get("inline_data")
                    if blob:
                        _to_wav(base64.b64decode(blob["data"]), blob.get("mimeType") or blob.get("mime_type"), out_wav)
                        _working = model
                        return out_wav
                print(f"[voice] {model}: no audio in answer")
                break
            except Exception as e:
                print(f"[voice] {model}: {e}")
                time.sleep(3)
    return None


def _trim(src, dst):
    """Cut silence from the start and end of one spoken phrase so the timing is tight."""
    cut = "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", f"{cut},areverse,{cut},areverse", dst],
                   check=True)


def _read(path):
    with wave.open(path, "rb") as w:
        return w.readframes(w.getnframes()), w.getframerate(), w.getnchannels()


def make_phrase_voice(phrases, outdir, stamp, lead=0.35, gap=0.18):
    """Speak each phrase on its own, so the exact start and end of every phrase is known.
    Returns (wav_path, [(start, end), ...], total_seconds) or None if no voice could be made."""
    if not phrases or VOICE.lower() == "off" or not GEMINI_API_KEY:
        return None
    parts = []
    for i, text in enumerate(phrases):
        raw = os.path.join(outdir, f"{stamp}_p{i}.wav")
        got = _speak(re.sub(r"\s+", " ", text).strip(), raw)
        if not got:
            for p, _ in parts:
                os.remove(p)
            print("[voice] a phrase failed, no voice made, the reel will have music only")
            return None
        trimmed = os.path.join(outdir, f"{stamp}_t{i}.wav")
        _trim(raw, trimmed)
        os.remove(raw)
        parts.append((trimmed, _duration(trimmed)))
        time.sleep(1)                                   # be gentle with the free-tier rate limit
    out = os.path.join(outdir, f"{stamp}_voice.wav")
    rate, ch = 44100, 2
    silence = lambda s: b"\x00" * (int(rate * s) * ch * 2)
    stamps, t, frames = [], lead, [silence(lead)]
    for path, dur in parts:
        data, _, _ = _read(path)
        frames.append(data)
        stamps.append((t, t + len(data) / (rate * ch * 2)))
        t = stamps[-1][1] + gap
        frames.append(silence(gap))
        os.remove(path)
    with wave.open(out, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(frames))
    print(f"[voice] {len(parts)} phrases, {stamps[-1][1]:.1f}s of speech")
    return out, stamps, stamps[-1][1]


def make_voice(script, outdir, stamp):
    """Return (wav_path, seconds) or None if no voice could be made."""
    if not script or VOICE.lower() == "off" or not GEMINI_API_KEY:
        return None
    script = re.sub(r"\s+", " ", script).strip()
    out = os.path.join(outdir, f"{stamp}_voice.wav")
    for model in _MODELS:
        for attempt in range(2):
            try:
                r = _request(model, script)
                if r.status_code == 404:
                    print(f"[voice] {model}: not available")
                    break
                if r.status_code in (429, 500, 503):
                    print(f"[voice] {model}: busy ({r.status_code})")
                    time.sleep(10)
                    continue
                if r.status_code >= 400:
                    print(f"[voice] {model}: error {r.status_code} {r.text[:200]}")
                    break
                for p in r.json()["candidates"][0]["content"]["parts"]:
                    blob = p.get("inlineData") or p.get("inline_data")
                    if blob:
                        _to_wav(base64.b64decode(blob["data"]), blob.get("mimeType") or blob.get("mime_type"), out)
                        secs = _duration(out)
                        print(f"[voice] {model}: {secs:.1f}s of speech")
                        return out, secs
                print(f"[voice] {model}: no audio in answer")
                break
            except Exception as e:
                print(f"[voice] {model}: {e}")
                time.sleep(3)
    print("[voice] no voice made, the reel will have music only")
    return None
