import json, os, re, time, requests
from config import GEMINI_API_KEY, BRAND, HANDLE, REEL_LANGUAGE


# Model names get retired over time, so try several. Set GEMINI_MODEL to force a specific one.
_MODELS = [m for m in dict.fromkeys([
    os.getenv("GEMINI_MODEL") or "", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.7-flash",
    "gemini-flash-latest", "gemini-3.5-flash", "gemini-2.5-flash-lite"]) if m]
_working = None
_dead = set()      # models that do not exist for this key (skipped for the rest of the run)
MAX_WAIT = 200     # most seconds one call may spend waiting before giving up


def _thinking(model):
    """Newer Gemini models 'think' for a long time by default, which made each call take minutes.
    These writing tasks do not need that, so ask for as little thinking as the model allows."""
    if "2.5" in model:
        return {"thinkingBudget": 0}
    return {"thinkingLevel": "low"}      # Gemini 3.x and the 'latest' alias


def _call(prompt, retries=2):
    global _working
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set")
    order = ([_working] + [m for m in _MODELS if m != _working]) if _working else list(_MODELS)
    order = [m for m in order if m not in _dead] or list(_MODELS)
    started, last = time.time(), ""
    for model in order:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        use_thinking = True
        for attempt in range(retries + 1):
            if time.time() - started > MAX_WAIT:
                raise RuntimeError(f"Gemini is too slow or busy right now (gave up after {MAX_WAIT}s). Last: {last}")
            cfg = {"temperature": 0.6, "responseMimeType": "application/json"}
            if use_thinking:
                cfg["thinkingConfig"] = _thinking(model)
            body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": cfg}
            t0 = time.time()
            try:
                r = requests.post(url, headers={"x-goog-api-key": GEMINI_API_KEY}, json=body, timeout=70)
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
                last = f"{model}: no answer in 70s"
                print(f"[gemini] {last}")
                break                                      # slow or unreachable: try the next model
            if r.status_code == 404:                      # this model name is not available: never retry it
                _dead.add(model)
                last = f"{model}: not available"
                print(f"[gemini] {last}")
                break
            if r.status_code == 429:                      # rate or quota limit
                body429 = " ".join(r.text.split())
                print(f"[gemini] {model}: 429 {body429[:160]}")
                if "perday" in body429.lower().replace(" ", "").replace("_", ""):
                    _dead.add(model)                      # today's allowance is used up: waiting will not help
                    last = f"{model}: daily limit used up"
                    break
                m = re.search(r'retryDelay\W+(\d+(?:\.\d+)?)s', body429)
                wait = min(float(m.group(1)) + 1 if m else 20, 40)
                last = f"{model}: per-minute limit"
                if attempt < retries and time.time() - started + wait < MAX_WAIT:
                    print(f"[gemini] waiting {wait:.0f}s for the per-minute limit to clear")
                    time.sleep(wait)
                    continue
                break
            if r.status_code in (500, 503):               # briefly busy: short wait, one more try
                last = f"{model}: {r.status_code} busy"
                print(f"[gemini] {last}, trying again shortly")
                time.sleep(4 * (attempt + 1))
                continue
            if r.status_code == 400 and use_thinking and "thinking" in r.text.lower():
                use_thinking = False                       # this model does not accept that setting: retry without it
                print(f"[gemini] {model}: retrying without the thinking setting")
                continue
            if r.status_code >= 400:                      # bad key, no permission, etc.
                raise RuntimeError(f"Gemini error {r.status_code}: {r.text[:400]}")
            try:
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
                data = json.loads(text)
            except Exception:
                last = f"{model}: unreadable answer"
                print(f"[gemini] {last}")
                time.sleep(2)
                continue
            print(f"[gemini] {model} answered in {time.time() - t0:.0f}s")
            _working = model
            return data
    raise RuntimeError(f"Gemini call failed on all models. Last: {last}")


ICON_NAMES = ["search", "up", "down", "warning", "check", "clock", "money", "target", "bolt", "people",
              "bell", "globe", "lock", "star"]
_DEFAULT_ICONS = ["bolt", "search", "target", "check"]


def _clean_lines(lines, story, slides):
    """Always return exactly 4 short spoken lines, each with a valid icon name."""
    out = []
    for i, item in enumerate(lines or []):
        text = (item.get("text") if isinstance(item, dict) else str(item) or "").strip()
        text = " ".join(text.split()[:10])
        if len(text.split()) < 2:
            continue
        icon = (item.get("icon") if isinstance(item, dict) else "") or ""
        out.append({"text": text, "icon": icon if icon in ICON_NAMES else _DEFAULT_ICONS[min(i, 3)]})
    fallback = [story["title"], slides[0]["title"], slides[1]["title"], slides[2]["title"]]
    while len(out) < 4:
        out.append({"text": " ".join(fallback[len(out)].split()[:8]), "icon": _DEFAULT_ICONS[len(out)]})
    return out[:4]


_SOURCE_WEIGHT = {"Google Search Central": 3, "Google Ads & Commerce": 3, "Bing Webmaster Blog": 3,
                  "Meta for Business": 3, "Search Engine Land": 2, "Search Engine Journal": 2,
                  "Search Engine Roundtable": 2, "Social Media Today": 1, "PPC Land": 1}
_HOT_WORDS = ("update", "announce", "launch", "rolls out", "rolling out", "new ", "policy", "algorithm",
              "core", "ads", "meta", "bing", "google", "ai mode", "gemini", "performance max", "change")


def _pick_by_rules(cands):
    """Free and instant: prefer official sources and update-style titles; the list is newest first."""
    def score(i):
        t = cands[i]["title"].lower()
        return _SOURCE_WEIGHT.get(cands[i]["source"], 0) * 2 + sum(1 for w in _HOT_WORDS if w in t) - i * 0.15
    return max(range(len(cands)), key=score)


def pick_story(cands):
    # Set PICK_WITH_AI=1 to let Gemini choose instead (costs one extra request per run).
    if os.getenv("PICK_WITH_AI") != "1":
        return _pick_by_rules(cands)
    listing = "\n".join(f"[{i}] {c['title']} ({c['source']}, {c['published']:%Y-%m-%d})"
                        for i, c in enumerate(cands))
    prompt = f"""You are the editor of {BRAND}, an Instagram page that teaches digital marketing to students and working professionals.
Pick the ONE story below that is most useful and newsworthy for them (Google Ads, Meta Ads, SEO, Google/Bing search, analytics, social media marketing).
Prefer official product, algorithm or policy updates over opinion pieces.
Stories:
{listing}
Return JSON only: {{"index": <number>}}"""
    data = _call(prompt)
    try:
        idx = int(data["index"])
    except (KeyError, ValueError, TypeError):
        idx = 0
    return idx if 0 <= idx < len(cands) else 0


def write_content(story, text):
    material = text or story["summary"]
    icons = ", ".join(ICON_NAMES)
    lang_rule = ("Write in Hinglish: Hindi and English mixed in Roman letters, simple and conversational, the way "
                 "a young Indian marketer talks. Keep product names in English."
                 if REEL_LANGUAGE == "hinglish" else "Write in simple, natural spoken English.")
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
 "voice_lines": [4 objects {{"text": "...", "icon": "..."}} spoken aloud one after another in a 10-second reel. {lang_rule} Line 1 is a hook that makes people stop scrolling, line 2 says what changed, line 3 says why it matters, line 4 says one thing to do. Each "text" is a short spoken sentence of 4 to 8 words, no emojis, no hashtags, no links, easy to say aloud. Each "icon" must be exactly one of: {icons} and should match the line's meaning (search, up, down, warning, check, clock, money, target, bolt, people, bell, globe, lock, star),
 "caption": "Instagram caption: strong first line hook, 2-3 short lines of value, 'Source: {story['source']}', then a call to follow {HANDLE} and save the post. Emojis allowed here. Max 900 characters.",
 "hashtags": [8 relevant hashtags without spaces, each starting with #]
}}"""
    data = _call(prompt)
    slides = (data.get("slides") or [])[:4]
    while len(slides) < 4:
        slides.append({"title": "Key takeaway", "body": story["title"]})
    data["slides"] = slides
    data["voice_lines"] = _clean_lines(data.get("voice_lines"), story, slides)
    data["tag"] = data.get("tag") or "DIGITAL MARKETING"
    data["headline"] = data.get("headline") or story["title"][:60]
    data["source"] = story["source"]
    tags = [t if t.startswith("#") else "#" + t for t in (data.get("hashtags") or [])][:10]
    data["hashtags"] = tags
    return data
