import json, os, re, time, requests
from config import GEMINI_API_KEY, BRAND, HANDLE


# Model names get retired over time, so try several. Set GEMINI_MODEL to force a specific one.
_MODELS = [m for m in dict.fromkeys([
    os.getenv("GEMINI_MODEL") or "", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite",
    "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.7-flash",
    "gemini-flash-latest"]) if m]
_working = None


def _call(prompt, retries=3):
    global _working
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set")
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.6, "maxOutputTokens": 2048, "responseMimeType": "application/json"}}
    order = ([_working] + [m for m in _MODELS if m != _working]) if _working else list(_MODELS)
    last = ""
    for model in order:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(retries):
            try:
                r = requests.post(url, headers={"x-goog-api-key": GEMINI_API_KEY}, json=body, timeout=60)
            except requests.exceptions.RequestException as e:   # timeout or network problem
                last = f"{model}: {type(e).__name__}"
                print(f"[gemini] {last} (attempt {attempt + 1})")
                if attempt == 0:
                    time.sleep(5)
                    continue
                break                                         # give up on this model, try the next
            if r.status_code == 404:                      # model name not available: try the next one
                last = f"{model}: not available"
                print(f"[gemini] {last}")
                break
            if r.status_code in (429, 500, 503):          # busy or quota: wait, then try the next model
                last = f"{model}: {r.status_code} {r.text[:200]}"
                time.sleep(10 * (attempt + 1))
                continue
            if r.status_code >= 400:                      # bad key, no permission, etc.
                raise RuntimeError(f"Gemini error {r.status_code}: {r.text[:400]}")
            try:
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
                data = json.loads(text)
            except Exception:
                last = f"{model}: unreadable answer"
                time.sleep(3)
                continue
            if _working != model:
                print(f"[gemini] using model {model}")
            _working = model
            return data
    raise RuntimeError(f"Gemini call failed on all models. Last: {last}")


def pick_story(cands):
    listing = "\n".join(f"[{i}] {c['title']} ({c['source']}, {c['published']:%Y-%m-%d})"
                        for i, c in enumerate(cands))
    prompt = f"""You are the editor of {BRAND}, an Instagram page that teaches digital marketing to students and working professionals.
Pick the ONE story below that is most useful and newsworthy for them (Google Ads, Meta Ads, SEO, Google/Bing search, analytics, social media marketing).
Prefer official product, algorithm or policy updates over opinion pieces.
Stories:
{listing}
Return JSON only: {{"index": <number>}}"""
    try:
        idx = int(_call(prompt)["index"])
    except Exception:
        idx = 0
    return idx if 0 <= idx < len(cands) else 0


def write_content(story, text):
    material = (text or story["summary"])[:6000]
    prompt = f"""You write content for {BRAND} ({HANDLE}), an Instagram page that teaches digital marketing to students and professionals.
Write about this news item using ONLY facts present in the material below. Never invent numbers, dates, quotes or features.
If the material is thin, stay general and say less rather than guess.

TITLE: {story['title']}
SOURCE: {story['source']}
MATERIAL: {material}

Style: simple English, short sentences, practical ("what changed" and "what you should do"). No emojis inside slides or reel text.
Return JSON only with exactly these keys:
{{
 "tag": "2-3 word topic label, e.g. GOOGLE ADS, SEO UPDATE, META ADS, BING",
 "headline": "hook headline, max 60 characters",
 "slides": [4 objects, each {{"title": "max 40 chars", "body": "max 170 chars"}}, in order: what happened, why it matters, what to do, key takeaway],
 "reel_points": [2 strings, each max 60 characters, punchy],
 "caption": "Instagram caption: strong first line hook, 2-3 short lines of value, 'Source: {story['source']}', then a call to follow {HANDLE} and save the post. Emojis allowed here. Max 900 characters.",
 "hashtags": [8 relevant hashtags without spaces, each starting with #]
}}"""
    data = _call(prompt)
    slides = (data.get("slides") or [])[:4]
    while len(slides) < 4:
        slides.append({"title": "Key takeaway", "body": story["title"]})
    pts = (data.get("reel_points") or [])[:2]
    while len(pts) < 2:
        pts.append(story["title"][:60])
    data["slides"], data["reel_points"] = slides, pts
    data["tag"] = data.get("tag") or "DIGITAL MARKETING"
    data["headline"] = data.get("headline") or story["title"][:60]
    data["source"] = story["source"]
    tags = [t if t.startswith("#") else "#" + t for t in (data.get("hashtags") or [])][:10]
    data["hashtags"] = tags
    return data
