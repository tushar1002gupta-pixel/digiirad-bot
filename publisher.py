import time, requests
from config import IG_USER_ID, IG_ACCESS_TOKEN, GRAPH_VERSION

GRAPH = f"https://graph.facebook.com/{GRAPH_VERSION}"


def _check(r):
    if r.status_code >= 400:
        raise RuntimeError(f"Instagram API error {r.status_code}: {r.text}")
    return r.json()


def _post(path, **data):
    data["access_token"] = IG_ACCESS_TOKEN
    return _check(requests.post(f"{GRAPH}/{path}", data=data, timeout=90))


def _get(path, **params):
    params["access_token"] = IG_ACCESS_TOKEN
    return _check(requests.get(f"{GRAPH}/{path}", params=params, timeout=60))


def wait_public(url, tries=12):
    for _ in range(tries):
        try:
            r = requests.head(url, allow_redirects=True, timeout=20)
            if r.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(10)
    raise RuntimeError(f"Media URL not publicly reachable: {url}")


def wait_ready(container_id, timeout=420):
    end = time.time() + timeout
    while time.time() < end:
        s = _get(container_id, fields="status_code,status")
        code = s.get("status_code")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Container {container_id} failed: {s}")
        time.sleep(6)
    raise RuntimeError(f"Container {container_id} not ready after {timeout}s")


def _publish(container_id):
    media_id = _post(f"{IG_USER_ID}/media_publish", creation_id=container_id)["id"]
    try:
        return media_id, _get(media_id, fields="permalink").get("permalink", "")
    except Exception:
        return media_id, ""


def publish_carousel(urls, caption):
    children = []
    for u in urls:
        cid = _post(f"{IG_USER_ID}/media", image_url=u, is_carousel_item="true")["id"]
        wait_ready(cid)
        children.append(cid)
    parent = _post(f"{IG_USER_ID}/media", media_type="CAROUSEL",
                   children=",".join(children), caption=caption)["id"]
    wait_ready(parent)
    return _publish(parent)


def publish_reel(url, caption):
    cid = _post(f"{IG_USER_ID}/media", media_type="REELS", video_url=url,
                caption=caption, share_to_feed="true")["id"]
    wait_ready(cid)
    return _publish(cid)
