import argparse, datetime as dt, json, os, random, shutil, time, requests
import ai, carousel, news, reel, design, music
from config import (MEDIA_DIR, STATE_FILE, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
                    PUBLISH_MODE, MAKE_WEBHOOK_URL, REEL_DELIVERY)

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
ARCHIVE_DIR = os.path.join(MEDIA_DIR, "archive")   # last 14 days of ready-to-post files
KEEP_DAYS = 14


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {"posted": []}


def save_state(state):
    state["posted"] = state["posted"][-300:]
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def notify(text):
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID):
        return
    try:
        requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                      data={"chat_id": TELEGRAM_CHAT_ID, "text": text[:3500]}, timeout=20)
    except Exception as e:
        print(f"[telegram failed] {e}")


def notify_video(path, caption_short):
    """Send the finished reel file to Telegram so it can be posted from the phone."""
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID):
        raise RuntimeError("Reel draft mode needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID secrets "
                           "(or set the REEL_DELIVERY variable to auto).")
    with open(path, "rb") as f:
        r = requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendVideo",
                          data={"chat_id": TELEGRAM_CHAT_ID, "caption": caption_short[:1000],
                                "supports_streaming": "true"},
                          files={"video": f}, timeout=180)
    r.raise_for_status()


def pick_fresh(state, key, options, avoid=None):
    """Pick an option that has not been used yet; start a new round only after every option was used
    (and never start the new round with the option used last)."""
    used = state.setdefault("rotation", {}).get(key, [])
    pool = [o for o in options if o not in used]
    if not pool:
        last = used[-1] if used else None
        used = []
        pool = [o for o in options if o != last] or list(options)
    pool = [o for o in pool if o != avoid] or pool      # also skip yesterday's look when possible
    choice = random.choice(pool)
    state["rotation"][key] = used + [choice]
    return choice


def archive_post(post):
    """Copy today's files + caption into media/archive/<date>/ and keep only the last 14 days."""
    folder = os.path.join(ARCHIVE_DIR, post["stamp"])
    os.makedirs(folder, exist_ok=True)
    for name in post["files"]:
        shutil.copy(os.path.join(MEDIA_DIR, name), folder)
    with open(os.path.join(folder, "caption.txt"), "w", encoding="utf-8") as f:
        f.write(post["caption"])
    for old in sorted(os.listdir(ARCHIVE_DIR))[:-KEEP_DAYS]:
        shutil.rmtree(os.path.join(ARCHIVE_DIR, old), ignore_errors=True)


def generate(forced):
    state = load_state()
    now = dt.datetime.now(IST)
    if forced in ("carousel", "reel"):
        ptype = forced
    else:  # the daily schedule makes carousels only; reels are started by hand (Run workflow > reel)
        ptype = "carousel"

    cands = news.fetch_candidates(set(state["posted"]))
    story = cands[ai.pick_story(cands)]
    print(f"Story: {story['title']} ({story['source']})")
    content = ai.write_content(story, news.article_text(story["link"]))

    os.makedirs(MEDIA_DIR, exist_ok=True)
    for f in os.listdir(MEDIA_DIR):
        path = os.path.join(MEDIA_DIR, f)
        if f in (".gitkeep", "archive"):
            continue
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)

    stamp = now.strftime("%Y%m%d")
    # a different look every day: never the same theme twice in a row
    # reels and carousels each go through all themes before any theme repeats
    if ptype == "reel":      # reels alternate between a clean light look and a dark look
        n = state.get("reel_count", 0)
        state["reel_count"] = n + 1
        pool, key = (design.LIGHT_THEMES, "theme_reel_light") if n % 2 == 0 else (design.DARK_THEMES, "theme_reel_dark")
    else:
        pool, key = list(design.THEMES), "theme_carousel"
    theme_name = pick_fresh(state, key, pool, avoid=state.get("last_theme"))
    state["last_theme"] = theme_name
    variant = pick_fresh(state, f"layout_{ptype}", [0, 1, 2])
    print(f"Theme: {theme_name} (layout {variant})")
    if ptype == "carousel":
        files = carousel.build(content, MEDIA_DIR, stamp, theme_name, variant)
    else:
        tracks = music.list_tracks()
        track = pick_fresh(state, "music", tracks) if tracks else None
        print(f"Music: {track or 'generated'}")
        files = reel.build(content, MEDIA_DIR, stamp, theme_name, variant, track)
    save_state(state)
    caption = (content["caption"].strip() + "\n\n" + " ".join(content["hashtags"]))[:2200]
    post = {"type": ptype, "files": files, "caption": caption, "stamp": stamp,
            "link": story["link"], "title": story["title"]}
    with open(os.path.join(MEDIA_DIR, "post.json"), "w", encoding="utf-8") as f:
        json.dump(post, f, indent=2, ensure_ascii=False)
    archive_post(post)
    print(f"Generated {ptype}: {files}")


def make_payload(post, urls):
    payload = {"type": post["type"], "caption": post["caption"], "title": post["title"],
               "video_url": urls[0] if post["type"] == "reel" else ""}
    for i in range(1, 11):  # image_1 ... image_10 (empty when unused)
        payload[f"image_{i}"] = urls[i - 1] if post["type"] == "carousel" and i <= len(urls) else ""
    return payload


PENDING_FILE = "pending.json"
APPROVE = {"ok", "okay", "yes", "y", "approve", "approved", "post", "go", "\U0001F44D"}
CANCEL = {"skip", "no", "cancel", "stop", "n", "\U0001F44E"}


def _base_url():
    return os.getenv("PUBLIC_BASE_URL") or (
        f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY', '')}/"
        f"{os.getenv('GITHUB_REF_NAME', 'main')}/{MEDIA_DIR}")


def _deliver(post, urls):
    """Send a finished post to Instagram through Make or the Graph API (or tell you to post by hand)."""
    if PUBLISH_MODE == "manual":
        return (f"Today's {post['type']} is ready to post by hand: {post['title']}\n"
                f"Files + caption: GitHub repo > media > archive > {post['stamp']}\n\nCAPTION:\n{post['caption']}")
    if PUBLISH_MODE == "make":
        if not MAKE_WEBHOOK_URL:
            raise RuntimeError("PUBLISH_MODE is 'make' but MAKE_WEBHOOK_URL is not set")
        import publisher
        for u in urls:
            publisher.wait_public(u)
        r = requests.post(MAKE_WEBHOOK_URL, json=make_payload(post, urls), timeout=60)
        r.raise_for_status()
        return f"Sent {post['type']} to Make for posting: {post['title']}"
    if PUBLISH_MODE == "graph":
        import publisher
        for u in urls:
            publisher.wait_public(u)
        if post["type"] == "carousel":
            _, link = publisher.publish_carousel(urls, post["caption"])
        else:
            _, link = publisher.publish_reel(urls[0], post["caption"])
        return f"Posted {post['type']}: {post['title']}\n{link}"
    raise RuntimeError(f"Unknown PUBLISH_MODE: {PUBLISH_MODE}")


def publish():
    with open(os.path.join(MEDIA_DIR, "post.json"), encoding="utf-8") as f:
        post = json.load(f)
    urls = [f"{_base_url().rstrip('/')}/{name}" for name in post["files"]]

    if post["type"] == "reel" and REEL_DELIVERY in ("approve", "draft"):
        notify_video(os.path.join(MEDIA_DIR, post["files"][0]), f"New reel ready: {post['title']}")
        if REEL_DELIVERY == "approve":
            pending = dict(post, sent_at=int(time.time()))
            with open(PENDING_FILE, "w", encoding="utf-8") as f:
                json.dump(pending, f, indent=2, ensure_ascii=False)
            msg = (f"CAPTION (for the reel above):\n\n{post['caption']}\n\n"
                   "WHAT NEXT?\n"
                   "- Reply OK here to post it to Instagram within about 10 minutes (it uses the built-in music).\n"
                   "- Reply SKIP to cancel it.\n"
                   "- Or save the video, open Instagram > + > Reel, add a song from Instagram's library and post it "
                   "yourself, then reply SKIP so the bot does not post it as well.\n"
                   "If you do not reply within 24 hours, it is cancelled.")
        else:
            msg = (f"CAPTION to paste (copy everything below):\n\n{post['caption']}\n\n"
                   "HOW TO POST: save the video above, open Instagram > + > Reel, pick the video, tap the music "
                   "icon to add a song, then Share (or Save draft).")
    else:
        msg = _deliver(post, urls)

    state = load_state()
    state["posted"].append(post["link"])
    save_state(state)
    print(msg)
    notify(msg)


def _telegram_updates(offset):
    r = requests.get(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates",
                     params={"offset": offset, "timeout": 0}, timeout=30)
    r.raise_for_status()
    return r.json().get("result", [])


def check_approval():
    """Runs every ~10 minutes. If you replied OK to a waiting reel, post it. SKIP or 24 hours cancels it."""
    if not os.path.exists(PENDING_FILE):
        print("No reel is waiting for approval.")
        return
    with open(PENDING_FILE, encoding="utf-8") as f:
        pending = json.load(f)
    state = load_state()
    decision = None
    last_id = None
    for u in _telegram_updates(state.get("tg_offset", 0)):
        last_id = u["update_id"]
        m = u.get("message") or {}
        if str(m.get("chat", {}).get("id")) != str(TELEGRAM_CHAT_ID) or m.get("date", 0) < pending["sent_at"] - 5:
            continue
        word = (m.get("text") or "").strip().lower().strip(".!, ")
        word = word.split()[0] if word else ""
        if word in APPROVE:
            decision = "approve"
        elif word in CANCEL:
            decision = "cancel"
    if last_id is not None:
        state["tg_offset"] = last_id + 1
        save_state(state)

    if decision is None and time.time() - pending["sent_at"] > 24 * 3600:
        decision = "expired"
    if decision is None:
        print("Still waiting for your reply.")
        return

    os.remove(PENDING_FILE)
    if decision == "approve":
        base = f"{_base_url().rstrip('/')}/archive/{pending['stamp']}"
        urls = [f"{base}/{name}" for name in pending["files"]]
        msg = _deliver(pending, urls)
        msg = "Approved. " + msg
    elif decision == "cancel":
        msg = "Reel cancelled. Nothing was posted."
    else:
        msg = "No reply in 24 hours, so the reel was cancelled."
    print(msg)
    notify(msg)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["generate", "publish", "notify", "approve"])
    p.add_argument("--type", default="auto")
    p.add_argument("--text", default="")
    a = p.parse_args()
    try:
        if a.command == "generate":
            generate(a.type)
        elif a.command == "publish":
            publish()
        elif a.command == "approve":
            check_approval()
        else:
            notify(a.text)
    except Exception as e:
        notify(f"Digi Irada bot FAILED: {e}")
        raise
