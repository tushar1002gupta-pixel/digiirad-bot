import re, html, datetime as dt
import feedparser, requests
from bs4 import BeautifulSoup
from config import FEEDS

UA = "Mozilla/5.0 (compatible; DigiIradaBot/1.0)"


def _clean(t):
    soup = BeautifulSoup(html.unescape(t or ""), "html.parser")
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


def fetch_candidates(posted, max_age_hours=72, limit=15):
    items = []
    for source, url in FEEDS:
        try:   # download with a hard time limit (feedparser alone can hang for minutes on a slow site)
            resp = requests.get(url, headers={"User-Agent": UA}, timeout=(5, 12))
            feed = feedparser.parse(resp.content)
        except Exception as e:
            print(f"[feed skipped] {source}: {e}")
            continue
        if not feed.entries:
            print(f"[feed empty] {source}")
        for e in feed.entries[:15]:
            link = e.get("link")
            ts = e.get("published_parsed") or e.get("updated_parsed")
            if not link or not ts:
                continue
            items.append({
                "source": source,
                "title": _clean(e.get("title")),
                "link": link,
                "summary": _clean(e.get("summary", ""))[:600],
                "published": dt.datetime(*ts[:6], tzinfo=dt.timezone.utc),
            })
    seen, uniq = set(), []
    for i in items:
        key = i["title"].lower()
        if i["link"] in posted or key in seen:
            continue
        seen.add(key)
        uniq.append(i)

    now = dt.datetime.now(dt.timezone.utc)
    for hours in (max_age_hours, 24 * 7, 24 * 30):
        fresh = [i for i in uniq if i["published"] >= now - dt.timedelta(hours=hours)]
        if fresh:
            fresh.sort(key=lambda i: i["published"], reverse=True)
            return fresh[:limit]
    raise RuntimeError("No fresh, unposted news found in any feed")


def article_text(url):
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        paras = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
        return " ".join(p for p in paras if len(p) > 60)[:3500]
    except Exception as e:
        print(f"[article fetch failed] {e}")
        return ""
