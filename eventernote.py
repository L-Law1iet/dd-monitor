"""Eventernote 公開頁面的抓取與解析（含快取與節流）。"""
import hashlib
import html
import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, namedtuple
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from limits import Limiter
from settings import C

BASE = "https://www.eventernote.com"
CACHE_DIR = Path(__file__).parent / "data" / "cache"
# 數值說明見 config.default.toml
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
MAX_WAITING_PUBLIC = _up["max_waiting_public"]  # 其餘排隊位置保留給受邀者
MAX_BYTES = 5 * 1024 * 1024

_user_budget = Limiter(**_up["user_budget"])
# 訪客與自行註冊者共用，陌生人用完也不影響受邀者
_public_budget = Limiter(**_up["public_budget"])
_net_lock = threading.Lock()                 # 持有者才能對外請求，並保護下列 _net
_net = {"last": 0.0, "day": "", "count": 0, "fails": 0, "blocked_until": 0.0}
_wait_lock = threading.Lock()
_waiting = Counter()


# key：計算額度的對象（帳號或 IP）；public：是否屬於訪客／自行註冊者
Who = namedtuple("Who", "key public")


class FetchError(Exception):
    """code 對應 static/i18n.js 的 e_<code>，由前端翻譯；params 是訊息中的參數。"""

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
    """暫停所有對外請求，連續失敗時加倍，最長 1 小時。"""
    _net["blocked_until"] = time.time() + min(3600, seconds)


def _download(path):
    """實際對外請求；須持有 _net_lock。頁面不存在時回傳 None。"""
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
        if e.code in (403, 429, 503):  # 對方明確要求放慢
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


def fetch(path, who, force=False, ttl=CACHE_TTL, force_age=FORCE_MIN_AGE):
    """回傳 (html, 抓取時間, 是否為無法更新而沿用的舊資料)。who 是 Who，用來計算額度。"""
    cache = CACHE_DIR / (hashlib.sha256(path.encode()).hexdigest() + ".json")

    def cached():
        try:
            return json.loads(cache.read_text("utf-8"))
        except (OSError, ValueError):
            return None

    def fresh(hit):
        # 「不存在」只記住 10 分鐘，對方新增頁面後很快就能查到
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
                hit = cached()  # 排隊期間可能已有別人抓好同一頁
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
        # 最後一筆後面還接著頁尾，截在參加人數之後
        block = re.split(r'<div class="(?:pagination|gb_ad)', block)[0]
        date = re.search(r'<p class="day\d*">\s*(\d{4}-\d{2}-\d{2})', block)
        title = re.search(r'<h4><a href="/events/(\d+)">(.*?)</a>', block, re.S)
        if not date or not title:
            continue
        times = dict(re.findall(r"(開場|開演|終演)\s+(\d{1,2}:\d{2})", block))
        place = re.search(r'<a href="/places/\d+">(.*?)</a>', block, re.S)
        img = re.search(r'<img src="(https://[^"]+)"', block)
        count = re.search(r'title="参加者数">\s*(\d+)', block)
        events.append({
            "id": int(title[1]),
            "title": _text(title[2]),
            "date": date[1],
            "open": times.get("開場"),
            "start": times.get("開演"),
            "end": times.get("終演"),
            "place": _text(place[1]) if place else "",
            "image": html.unescape(img[1]) if img else "",
            "count": int(count[1]) if count else 0,
            "actors": [{"id": a["id"], "name": a["name"]} for a in parse_actors(block)],
        })
    return events


def _upcoming(path, who, force):
    """列表由新到舊排列，所以翻到出現過去的活動為止。"""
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


def user_history(user, who, actor_ids):
    """已參加（今天以前）的活動，由新到舊；出演者只留指定的藝人，讓回應保持精簡。"""
    today, seen, oldest, stale, truncated = today_jst(), {}, time.time(), False, False
    for page_no in range(1, HISTORY_PAGES + 1):
        # 第 1 頁與「我的活動」共用快取
        page, at, is_stale = fetch(f"/users/{user}/events?limit=100&page={page_no}", who,
                                   ttl=CACHE_TTL if page_no == 1 else HISTORY_TTL)
        oldest, stale = min(oldest, at), stale or is_stale
        events = parse_events(page)
        if page_no == 1 and not events and "gb_subtitle" not in page:
            raise FetchError("page_format")
        for e in events:
            if e["date"] < today:
                seen[e["id"]] = e  # 快取時間不同的分頁可能重複，以 id 去重
        if not events or "<li class=next>" not in page:
            break
    else:
        truncated = True
    keep = set(actor_ids)
    events = [{"id": e["id"], "title": e["title"], "date": e["date"], "open": e["open"], "start": e["start"],
               "place": e["place"], "image": e["image"], "actors": [a for a in e["actors"] if a["id"] in keep]}
              for e in sorted(seen.values(), key=lambda e: (e["date"], e["start"] or e["open"] or "99:99"), reverse=True)]
    return {"events": events, "truncated": truncated, "fetchedAt": oldest, "stale": stale}


def user_events(user, who, force=False):
    return _upcoming(f"/users/{user}/events", who, force)


def actor_events(actor_id, who, force=False):
    # 網址中的名稱只是裝飾，Eventernote 以數字 ID 辨識
    return _upcoming(f"/actors/_/{actor_id}/events", who, force)


def user_favorites(user, who, force=False):
    # お気に入り常被修改而且只有一頁，快取 1 分鐘；按「重新整理」時只合併 15 秒內的連點
    page, _, _ = fetch(f"/users/{user}", who, force, ttl=FAVORITES_TTL, force_age=FAVORITES_FORCE_AGE)
    section = re.search(r"お気に入り声優/アーティスト</h2>(.*?)</ul>", page, re.S)
    return parse_actors(section[1]) if section else []


def search_actors(keyword, who):
    q = urllib.parse.urlencode({"keyword": keyword, "limit": 100})
    page, _, _ = fetch(f"/actors/search?{q}", who)
    section = re.search(r'<ul class="gb_actors_list.*?</ul>', page, re.S)
    actors = parse_actors(section[0]) if section else []
    actors.sort(key=lambda a: (a["name"] != keyword, -a["number"]))
    return actors[:30]
