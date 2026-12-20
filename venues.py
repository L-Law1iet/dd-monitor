"""Fill the venue cache in the background and tag events with a region.

Event lists name each venue's Eventernote place ID. Venues not yet cached are queued and fetched one
at a time by a single background thread, only while no visitor is waiting on Eventernote, so serving
pages never waits for this. Failures are logged and retried after a few days; they never reach the
event lists, which simply fall back to guessing the region from names.
"""
import sqlite3
import threading
import time
import traceback

import eventernote as en
import store
from regions import detect_region, parse_place
from settings import C

DAILY_MAX = C["venues"]["daily_max"]
RETRY_AGE = C["venues"]["retry_days"] * 86400
GAP = 1.0             # seconds between venue requests, on top of the site-wide gap
QUIET = 10.0          # only fetch once no visitor has asked Eventernote for anything for this long
MAX_QUEUE = 5000
WHO = en.Who("venues", False)  # its own request budget, so visitors' budgets are untouched

_lock = threading.Condition()
_queue = {}           # place ID -> venue name, waiting to be fetched
_day = {"day": "", "count": 0}
_tries = {}           # place ID -> network failures so far; a whole outage shouldn't mark every venue failed


def _wanted(row):
    """Whether a cached row should be fetched again."""
    return row is None or (not row["ok"] and time.time() - row["fetched_at"] > RETRY_AGE)


def annotate(result):
    """Add "region" to each event of an events response, and queue venues we don't know yet."""
    events = result.get("events") or []
    try:
        rows = store.venues(e.get("placeId") for e in events)
    except sqlite3.Error:  # the cache is a nice-to-have: serve the events with name-based regions
        traceback.print_exc()
        rows = {}
    new = {e["placeId"]: e["place"] for e in events if e.get("placeId") and _wanted(rows.get(e["placeId"]))}
    if new:
        with _lock:
            for pid, name in new.items():
                if len(_queue) < MAX_QUEUE:
                    _queue.setdefault(pid, name)
            _lock.notify()
    for e in events:
        row = rows.get(e.get("placeId"))
        e["region"] = detect_region(e["title"], e["place"], row if row and row["ok"] else None)
    return result


def details(pid, name):
    """What the cache knows about a venue, for the event drawer; unknown venues are queued. Never asks Eventernote."""
    row = store.venues([pid]).get(pid)
    if _wanted(row):
        with _lock:
            if len(_queue) < MAX_QUEUE:
                _queue.setdefault(pid, name)
            _lock.notify()
    ok = bool(row and row["ok"])
    return {"id": pid, "address": row["address"] if ok else "", "mapsUrl": row["maps_url"] if ok else "", "known": ok}


def _fetch_one(pid, name):
    try:
        page, _, _ = en.fetch(f"/places/{pid}", WHO, ttl=86400, background=True)
    except en.FetchError as e:
        if e.code == "page_not_found":  # gone for good: remember it, empty, and stop asking
            store.save_venue(pid, name, {}, detect_region("", name), ok=True)
            return
        if e.code in ("upstream_paused", "daily_cap", "queued", "user_budget", "public_budget"):
            raise  # not this venue's fault: try it again later
        if e.code == "upstream_down" and _tries.get(pid, 0) < 2:
            _tries[pid] = _tries.get(pid, 0) + 1
            raise
        _tries.pop(pid, None)
        print(f"venue {pid}: fetch failed ({e.code}); retrying in {RETRY_AGE // 86400} days", flush=True)
        store.save_venue(pid, name, {}, "", ok=False)
        return
    info = parse_place(page, en._text)
    if not info["address"]:
        print(f"venue {pid}: no 所在地 on the page", flush=True)
    store.save_venue(pid, name, info, detect_region("", name, info), ok=True)


def worker():
    while True:
        with _lock:
            while not _queue:
                _lock.wait()
            pid, name = next(iter(_queue.items()))
        today = en.today_jst()
        if _day["day"] != today:
            _day.update(day=today, count=0)
        if _day["count"] >= DAILY_MAX:
            time.sleep(600)  # done for today; check again later
            continue
        idle = time.time() - en._net.get("last_visitor", 0)
        if idle < QUIET or sum(en._waiting.values()):  # visitors first: a page load sends many requests in a row
            time.sleep(max(GAP, QUIET - idle))
            continue
        try:
            _day["count"] += 1
            _fetch_one(pid, name)
            with _lock:
                _queue.pop(pid, None)
        except en.FetchError as e:
            time.sleep(max(GAP, min(e.retry_after or 60, 3600)))
        except Exception:  # never let one bad page stop the thread
            traceback.print_exc()
            with _lock:
                _queue.pop(pid, None)
            try:
                store.save_venue(pid, name, {}, "", ok=False)
            except Exception:
                traceback.print_exc()
        time.sleep(GAP)


def pending():
    with _lock:
        return len(_queue)
