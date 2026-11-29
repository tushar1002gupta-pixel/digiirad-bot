import argparse, datetime as dt, json, os, sys, requests
import ai, carousel, news, reel
from config import MEDIA_DIR, STATE_FILE, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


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
        if f != ".gitkeep":
            os.remove(os.path.join(MEDIA_DIR, f))

    stamp = now.strftime("%Y%m%d")
    files = (carousel if ptype == "carousel" else reel).build(content, MEDIA_DIR, stamp)
    caption = (content["caption"].strip() + "\n\n" + " ".join(content["hashtags"]))[:2200]
    post = {"type": ptype, "files": files, "caption": caption,
            "link": story["link"], "title": story["title"]}
    with open(os.path.join(MEDIA_DIR, "post.json"), "w") as f:
        json.dump(post, f, indent=2, ensure_ascii=False)
    print(f"Generated {ptype}: {files}")


def publish():
    import publisher
    with open(os.path.join(MEDIA_DIR, "post.json")) as f:
        post = json.load(f)
    base = os.getenv("PUBLIC_BASE_URL") or (
        f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/"
        f"{os.getenv('GITHUB_REF_NAME', 'main')}/{MEDIA_DIR}")
    urls = [f"{base.rstrip('/')}/{name}" for name in post["files"]]
    for u in urls:
        publisher.wait_public(u)
    if post["type"] == "carousel":
        media_id, link = publisher.publish_carousel(urls, post["caption"])
    else:
        media_id, link = publisher.publish_reel(urls[0], post["caption"])

    state = load_state()
    state["posted"].append(post["link"])
    save_state(state)
    msg = f"Posted {post['type']}: {post['title']}\n{link}"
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
