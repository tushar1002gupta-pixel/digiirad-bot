import os

def env(name, default=""):
    # GitHub passes unset secrets as empty strings, so treat "" as "not set"
    return os.getenv(name) or default

BRAND = env("BRAND_NAME", "Digi Irada")
HANDLE = env("IG_HANDLE", "@digiirada")          # change to your real Instagram handle

GEMINI_API_KEY = env("GEMINI_API_KEY")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-2.5-flash")

IG_USER_ID = env("IG_USER_ID")
IG_ACCESS_TOKEN = env("IG_ACCESS_TOKEN")
GRAPH_VERSION = env("GRAPH_VERSION", "v26.0")

# How the finished post is delivered: "graph" (Meta API), "make" (Make.com webhook), "manual" (you post it yourself)
PUBLISH_MODE = env("PUBLISH_MODE", "manual").lower()
MAKE_WEBHOOK_URL = env("MAKE_WEBHOOK_URL")

# Reels: "approve" = send the reel to your Telegram; it is posted after you reply OK (default);
#        "draft"   = only send it to Telegram, you post it yourself with a song from Instagram;
#        "auto"    = post it automatically (with the bot's built-in music).
REEL_DELIVERY = env("REEL_DELIVERY", "approve").lower()

# Language of the reel voice and captions: "english" (default) or "hinglish" (Hindi + English in Roman letters).
# Switch by adding a GitHub repository variable REEL_LANGUAGE = hinglish
REEL_LANGUAGE = env("REEL_LANGUAGE", "english").lower()

TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = env("TELEGRAM_CHAT_ID")

MEDIA_DIR = "media"
STATE_FILE = "state.json"

# (source name, RSS url). Feeds can move; bad ones are skipped automatically.
FEEDS = [
    ("Google Search Central", "https://developers.google.com/search/blog/feed.xml"),
    ("Google Ads & Commerce", "https://blog.google/products/ads-commerce/rss/"),
    ("Bing Webmaster Blog", "https://blogs.bing.com/webmaster/feed"),
    ("Search Engine Land", "https://searchengineland.com/feed"),
    ("Search Engine Journal", "https://www.searchenginejournal.com/feed/"),
    ("Search Engine Roundtable", "https://www.seroundtable.com/index.xml"),
    ("Social Media Today", "https://www.socialmediatoday.com/feeds/news/"),
    ("PPC Land", "https://ppc.land/rss/"),
    ("Meta for Business", "https://www.facebook.com/business/news/rss"),
]
