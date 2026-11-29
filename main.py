import argparse, datetime as dt, json, os, shutil, requests
import ai, carousel, news, reel
from config import (MEDIA_DIR, STATE_FILE, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
                    PUBLISH_MODE, MAKE_WEBHOOK_URL)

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
    else:  # alternate by date: even day = carousel, odd day = reel
        ptype = "carousel" if now.date().toordinal() % 2 == 0 else "reel"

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
    files = (carousel if ptype == "carousel" else reel).build(content, MEDIA_DIR, stamp)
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


def publish():
    with open(os.path.join(MEDIA_DIR, "post.json"), encoding="utf-8") as f:
        post = json.load(f)
    base = os.getenv("PUBLIC_BASE_URL") or (
        f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY', '')}/"
        f"{os.getenv('GITHUB_REF_NAME', 'main')}/{MEDIA_DIR}")
    urls = [f"{base.rstrip('/')}/{name}" for name in post["files"]]

    if PUBLISH_MODE == "manual":
        msg = (f"Today's {post['type']} is ready to post by hand: {post['title']}\n"
               f"Files + caption: GitHub repo > media > archive > {post['stamp']}\n\nCAPTION:\n{post['caption']}")
    elif PUBLISH_MODE == "make":
        if not MAKE_WEBHOOK_URL:
            raise RuntimeError("PUBLISH_MODE is 'make' but MAKE_WEBHOOK_URL is not set")
        import publisher
        for u in urls:
            publisher.wait_public(u)
        r = requests.post(MAKE_WEBHOOK_URL, json=make_payload(post, urls), timeout=60)
        r.raise_for_status()
        msg = f"Sent {post['type']} to Make for posting: {post['title']}"
    elif PUBLISH_MODE == "graph":
        import publisher
        for u in urls:
            publisher.wait_public(u)
        if post["type"] == "carousel":
            _, link = publisher.publish_carousel(urls, post["caption"])
        else:
            _, link = publisher.publish_reel(urls[0], post["caption"])
        msg = f"Posted {post['type']}: {post['title']}\n{link}"
    else:
        raise RuntimeError(f"Unknown PUBLISH_MODE: {PUBLISH_MODE}")

    state = load_state()
    state["posted"].append(post["link"])
    save_state(state)
    print(msg)
    notify(msg)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["generate", "publish", "notify"])
    p.add_argument("--type", default="auto")
    p.add_argument("--text", default="")
    a = p.parse_args()
    try:
        if a.command == "generate":
            generate(a.type)
        elif a.command == "publish":
            publish()
        else:
            notify(a.text)
    except Exception as e:
        notify(f"Digi Irada bot FAILED: {e}")
        raise
