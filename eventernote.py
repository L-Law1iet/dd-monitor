"""Fetch and parse public Eventernote pages, with caching and throttling."""
import hashlib
import html
import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.request
from collections import Counter, namedtuple
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from limits import Limiter
from settings import C

BASE = "https://www.eventernote.com"
CACHE_DIR = Path(__file__).parent / "data" / "cache"
# See config.default.toml for what each value means
_up, _cache = C["eventernote"], C["cache"]
CACHE_TTL = _cache["events_ttl"]
FORCE_MIN_AGE = _cache["refresh_min_age"]
FAVORITES_TTL = _cache["favorites_ttl"]
FAVORITES_FORCE_AGE = _cache["favorites_refresh_min_age"]
HISTORY_TTL = _cache["history_ttl"]
CACHE_KEEP = _cache["keep_days"] * 86400
MIN_INTERVAL = _up["min_interval"]
DAILY_MAX = _up["daily_max"]
TIMEOUT = _up["timeout"]
MAX_PAGES = _up["max_pages"]
HISTORY_PAGES = _up["history_pages"]
MAX_WAITING = _up["max_waiting"]
MAX_WAITING_USER = _up["max_waiting_per_user"]
MAX_WAITING_PUBLIC = _up["max_waiting_public"]  # the remaining queue slots are kept for invited users
MAX_BYTES = 5 * 1024 * 1024

_user_budget = Limiter(**_up["user_budget"])
# Shared by guests and self-registered accounts, so strangers using it up never affects invited users
_public_budget = Limiter(**_up["public_budget"])
_net_lock = threading.Lock()                 # only the holder may make upstream requests; also guards _net below
_net = {"last": 0.0, "day": "", "count": 0, "fails": 0, "blocked_until": 0.0}
_wait_lock = threading.Lock()
_waiting = Counter()


# key: what the budget is counted against (account or IP); public: guest or self-registered
Who = namedtuple("Who", "key public")


class FetchError(Exception):
    """code maps to e_<code> in static/i18n.js, translated by the browser; params fill in the message."""

    def __init__(self, code, status=502, retry_after=None, **params):
        super().__init__(code)
        self.code = code
        self.params = params
        self.status = status
        self.retry_after = retry_after


def today_jst():
    return datetime.now(ZoneInfo("Asia/Tokyo")).date().isoformat()


def stats():
    return {"today": _net["count"] if _net["day"] == today_jst() else 0, "dailyMax": DAILY_MAX,
            "waiting": sum(_waiting.values()), "pausedFor": max(0, round(_net["blocked_until"] - time.time()))}


def clean_cache():
    for f in CACHE_DIR.glob("*.json"):
        if time.time() - f.stat().st_mtime > CACHE_KEEP:
            f.unlink(missing_ok=True)


def _trip(seconds):
    """Pause all upstream requests; doubles on repeated failures, up to 1 hour."""
    _net["blocked_until"] = time.time() + min(3600, seconds)


def _download(path):
    """Make the actual upstream request; the caller must hold _net_lock. Returns None if the page does not exist."""
    time.sleep(max(0, _net["last"] + MIN_INTERVAL - time.time()))
    _net["count"] += 1
    try:
        req = urllib.request.Request(BASE + path, headers={"User-Agent": "Mozilla/5.0 (personal event viewer)"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            body = res.read(MAX_BYTES).decode("utf-8", "replace")
        _net["fails"] = 0
        return body
    except urllib.error.HTTPError as e:
        if e.code == 404:
            _net["fails"] = 0
            return None
        _net["fails"] += 1
        if e.code in (403, 429, 503):  # the site is explicitly asking us to slow down
            after = e.headers.get("Retry-After", "")
            _trip(max(60 * 2 ** min(_net["fails"], 6), int(after) if after.isdigit() else 0))
        elif _net["fails"] >= 3:
            _trip(30 * 2 ** min(_net["fails"] - 3, 7))
        raise FetchError("upstream_error", http=e.code)
    except (OSError, http.client.HTTPException):
        _net["fails"] += 1
        if _net["fails"] >= 3:
            _trip(30 * 2 ** min(_net["fails"] - 3, 7))
        raise FetchError("upstream_down")
    finally:
        _net["last"] = time.time()


def _check_open():
    wait = _net["blocked_until"] - time.time()
    if wait > 0:
        raise FetchError("upstream_paused", 503, wait)
    if _net["day"] == today_jst() and _net["count"] >= DAILY_MAX:
        raise FetchError("daily_cap", 503)


def fetch(path, who, force=False, ttl=CACHE_TTL, force_age=FORCE_MIN_AGE, background=False):
    if not background:
        _net["last_visitor"] = time.time()  # background work waits until visitors have been quiet for a while
    """Return (html, fetched_at, stale), where stale means old data served because a refresh failed. who is a Who, used for budgets."""
    cache = CACHE_DIR / (hashlib.sha256(path.encode()).hexdigest() + ".json")

    def cached():
        try:
            return json.loads(cache.read_text("utf-8"))
        except (OSError, ValueError):
            return None

    def fresh(hit):
        # Remember "not found" for only 10 minutes, so a newly created page shows up soon
        return hit and time.time() - hit["at"] < (force_age if force else FORCE_MIN_AGE if hit["body"] is None else ttl)

    def result(hit, stale=False):
        if hit["body"] is None:
            raise FetchError("page_not_found", 404)
        return hit["body"], hit["at"], stale

    hit = cached()
    if fresh(hit):
        return result(hit)
    try:
        _check_open()
        with _wait_lock:
            public = sum(n for w, n in _waiting.items() if w.public)
            if (sum(_waiting.values()) >= MAX_WAITING or _waiting[who] >= MAX_WAITING_USER
                    or who.public and public >= MAX_WAITING_PUBLIC):
                raise FetchError("queued", 503, 5)
            _waiting[who] += 1
        try:
            with _net_lock:
                hit = cached()  # someone else may have fetched the same page while we waited
                if fresh(hit):
                    return result(hit)
                _check_open()
                wait = _user_budget.take(who.key)
                if wait:
                    raise FetchError("user_budget", 429, wait)
                wait = who.public and _public_budget.take("all")
                if wait:
                    raise FetchError("public_budget", 503, wait)
                if _net["day"] != today_jst():
                    _net.update(day=today_jst(), count=0)
                new = {"at": time.time(), "body": _download(path)}
                CACHE_DIR.mkdir(parents=True, exist_ok=True)
                tmp = cache.with_suffix(".tmp")
                tmp.write_text(json.dumps(new), "utf-8")
                tmp.replace(cache)
                return result(new)
        finally:
            with _wait_lock:
                _waiting[who] -= 1
                if not _waiting[who]:
                    del _waiting[who]
    except FetchError as e:
        if e.status != 404 and hit and hit["body"] is not None:
            return result(hit, stale=True)
        raise


def _text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def parse_actors(fragment):
    out = []
    pattern = r'<a href="/actors/[^"]*/(\d+)"[^>]*>(.*?)</a>(?:\s*<span class="kana">(.*?)</span>)?(?:\s*<span class="number">\((\d+)\)</span>)?'
    for aid, name, kana, number in re.findall(pattern, fragment, re.S):
        out.append({"id": int(aid), "name": _text(name), "kana": _text(kana), "number": int(number or 0)})
    return out


def parse_events(page):
    start = page.find('<div class="gb_event_list')
    if start < 0:
        return []
    events = []
    for block in re.split(r'<li class="clearfix[^"]*">', page[start:])[1:]:
        # The last item is followed by the page footer; cut it off after the attendee count
        block = re.split(r'<div class="(?:pagination|gb_ad)', block)[0]
        date = re.search(r'<p class="day\d*">\s*(\d{4}-\d{2}-\d{2})', block)
        title = re.search(r'<h4><a href="/events/(\d+)">(.*?)</a>', block, re.S)
        if not date or not title:
            continue
        times = dict(re.findall(r"(開場|開演|終演)\s+(\d{1,2}:\d{2})", block))
        place = re.search(r'<a href="/places/(\d+)">(.*?)</a>', block, re.S)
        img = re.search(r'<img src="(https://[^"]+)"', block)
        count = re.search(r'title="参加者数">\s*(\d+)', block)
        events.append({
            "id": int(title[1]),
            "title": _text(title[2]),
            "date": date[1],
            "open": times.get("開場"),
            "start": times.get("開演"),
            "end": times.get("終演"),
            "place": _text(place[2]) if place else "",
            "placeId": int(place[1]) if place else None,
            "image": html.unescape(img[1]) if img else "",
            "count": int(count[1]) if count else 0,
            "actors": [{"id": a["id"], "name": a["name"]} for a in parse_actors(block)],
        })
    return events


def _upcoming(path, who, force):
    """Lists run newest first, so page until past events appear."""
    today, found, oldest, stale = today_jst(), {}, time.time(), False
    for page_no in range(1, MAX_PAGES + 1):
        page, at, is_stale = fetch(f"{path}?limit=100&page={page_no}", who, force)
        oldest, stale = min(oldest, at), stale or is_stale
        events = parse_events(page)
        if page_no == 1 and not events and "gb_subtitle" not in page:
            raise FetchError("page_format")
        for e in events:
            if e["date"] >= today:
                found[e["id"]] = e
        if not events or events[-1]["date"] < today or "<li class=next>" not in page:
            break
    ordered = sorted(found.values(), key=lambda e: (e["date"], e["start"] or e["open"] or "99:99"))
    return {"events": ordered, "fetchedAt": oldest, "stale": stale}


def _history(user, who):
    """Attended events (before today) with every detail, by id, plus when the pages were fetched."""
    today, seen, oldest, stale, truncated = today_jst(), {}, time.time(), False, False
    for page_no in range(1, HISTORY_PAGES + 1):
        # Page 1 shares its cache with "My events"
        page, at, is_stale = fetch(f"/users/{user}/events?limit=100&page={page_no}", who,
                                   ttl=CACHE_TTL if page_no == 1 else HISTORY_TTL)
        oldest, stale = min(oldest, at), stale or is_stale
        events = parse_events(page)
        if page_no == 1 and not events and "gb_subtitle" not in page:
            raise FetchError("page_format")
        for e in events:
            if e["date"] < today:
                seen[e["id"]] = e  # pages cached at different times may overlap; dedupe by id
        if not events or "<li class=next>" not in page:
            break
    else:
        truncated = True
    return seen, oldest, stale, truncated


def user_history(user, who, actor_ids):
    """Attended events, newest first; performers are trimmed to the given artists to keep the response small."""
    seen, oldest, stale, truncated = _history(user, who)
    keep = set(actor_ids)
    events = [{"id": e["id"], "title": e["title"], "date": e["date"], "open": e["open"], "start": e["start"],
               "place": e["place"], "placeId": e["placeId"], "image": e["image"],
               "actors": [a for a in e["actors"] if a["id"] in keep]}
              for e in sorted(seen.values(), key=lambda e: (e["date"], e["start"] or e["open"] or "99:99"), reverse=True)]
    return {"events": events, "truncated": truncated, "fetchedAt": oldest, "stale": stale}


def history_event(user, who, event_id):
    """One attended event with its full performer list, read from the same (cached) pages."""
    event = _history(user, who)[0].get(event_id)
    if not event:
        raise FetchError("page_not_found", 404)
    return {k: event[k] for k in ("id", "title", "date", "open", "start", "end", "place", "placeId", "image", "actors")}


def user_events(user, who, force=False):
    return _upcoming(f"/users/{user}/events", who, force)


def actor_events(actor_id, who, force=False):
    # The name in the URL is cosmetic; Eventernote identifies actors by numeric ID
    return _upcoming(f"/actors/_/{actor_id}/events", who, force)


def user_favorites(user, who, force=False):
    # Favorites change often and fit on one page: cache for 1 minute, and on Refresh only merge clicks within 15 seconds
    page, _, _ = fetch(f"/users/{user}", who, force, ttl=FAVORITES_TTL, force_age=FAVORITES_FORCE_AGE)
    section = re.search(r"お気に入り声優/アーティスト</h2>(.*?)</ul>", page, re.S)
    return parse_actors(section[1]) if section else []
