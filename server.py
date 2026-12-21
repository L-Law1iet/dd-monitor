#!/usr/bin/env python3
"""DD Monitor server (FastAPI app run by Uvicorn).

  python server.py              start the server
  python server.py link NAME    print a set-password link for that account

Environment: DD_HOST (default 127.0.0.1), DD_PORT (default 8070), DD_PUBLIC_URL (public URL used in links),
DD_GOOGLE_CLIENT_ID and DD_GOOGLE_CLIENT_SECRET (turn on Google sign-in)
"""
import csv
import io
import ipaddress
import json
import math
import os
import re
import sqlite3
import sys
import threading
import time
import traceback
from contextlib import asynccontextmanager
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, quote

import anyio.to_thread
import uvicorn
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import Response
from starlette.exceptions import HTTPException

import eventernote as en
import google_auth as ga
import store
import venues
from limits import Limiter
from settings import C, OVERRIDE

STATIC = Path(__file__).parent / "static"
HOST = os.environ.get("DD_HOST", "127.0.0.1")
PORT = int(os.environ.get("DD_PORT", "8070"))
PUBLIC_URL = os.environ.get("DD_PUBLIC_URL", f"http://127.0.0.1:{PORT}").rstrip("/")
COOKIE = "dd_session"
OAUTH_COOKIE = "dd_oauth"
GOOGLE_REDIRECT = PUBLIC_URL + "/auth/google/callback"
CURRENCIES = ("JPY", "TWD", "USD", "KRW", "HKD", "CNY", "EUR")
MAX_BODY = 16 * 1024
JSON = "application/json; charset=utf-8"
# See config.default.toml for what each value means
_req, _acc = C["requests"], C["accounts"]
MAX_CONNECTIONS = _req["max_connections"]
MAX_INVITED = _acc["max_invited"]
MAX_REGISTERED = _acc["max_registered"]
MAX_GUESTS = _acc["max_guests"]
MAX_FOLLOWS = _acc["max_follows"]
MAX_TICKETS = _acc["max_tickets"]

ip_limit = Limiter(**_req["per_ip"])
user_limit = Limiter(**_req["per_account"])
login_ip_limit = Limiter(**_req["login_per_ip"])
login_name_limit = Limiter(**_req["login_per_name"])
guest_ip_limit = Limiter(**_req["guest_create_per_ip"])
guest_all_limit = Limiter(**_req["guest_create_total"])


def parse_en_user(raw):
    """Accept an Eventernote user ID or a full profile URL."""
    raw = str(raw).strip()
    m = re.search(r"/users/([^/?#]+)", raw)
    user = m[1] if m else raw.lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", user) or user in (".", "..", "notice", "timeline"):
        raise en.FetchError("bad_en_user", 400)
    return user


def check(wait, code="rate_limited"):
    if wait:
        raise en.FetchError(code, 429, wait)


def check_new_account(name, password):
    if not re.fullmatch(r"[\w-]{2,24}", name) or name.lower().startswith("guest-"):
        raise en.FetchError("bad_name", 400)
    check_password(password)


def check_password(password):
    if not 8 <= len(password) <= 128:
        raise en.FetchError("bad_password", 400)


def parse_ticket(body):
    """Validate a ticket from the browser. All-empty details mean "delete" and return None for them."""
    bad = en.FetchError("bad_ticket", 400)
    event_id, date = int(body["id"]), str(body.get("date") or "")
    seat, memo = str(body.get("seat") or "").strip(), str(body.get("memo") or "").strip()
    seat_type = str(body.get("seat_type") or "").strip()
    currency, price = str(body.get("currency") or "JPY"), body.get("price")
    if event_id <= 0 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) or len(seat) > 60 or len(memo) > 500 or len(seat_type) > 40:
        raise bad
    if currency not in CURRENCIES:
        raise bad
    if price in (None, ""):
        price = None
    else:
        if isinstance(price, bool):
            raise bad
        try:
            price = float(price)
        except (TypeError, ValueError):
            raise bad
        if not 0 <= price <= 100_000_000:  # also rejects NaN
            raise bad
        price = round(price, 2)
    ticket = {"id": event_id, "title": str(body.get("title") or "")[:200], "date": date,
              "seat_type": seat_type, "seat": seat, "price": price, "currency": currency, "memo": memo}
    return ticket, not seat_type and not seat and not memo and price is None


def tickets_csv(uid):
    def cell(text):
        # Keep spreadsheets from running text as a formula
        return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["date", "title", "seat_type", "seat", "price", "currency", "memo", "url"])
    for t in store.tickets(uid):
        price = "" if t["price"] is None else (int(t["price"]) if t["price"] == int(t["price"]) else t["price"])
        w.writerow([t["date"], cell(t["title"]), cell(t["seat_type"]), cell(t["seat"]), price, t["currency"], cell(t["memo"]),
                    f"{en.BASE}/events/{t['id']}"])
    return ("\ufeff" + out.getvalue()).encode()  # the BOM makes Excel read it as UTF-8


# ---- responses ----
# Built by hand rather than with FastAPI's JSONResponse so the bytes and headers stay exactly what the browser
# code has always received.

def reply(data, status=200, ctype=JSON, cookie=None, retry_after=None, headers=None):
    body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
    r = Response(body, status)
    h = r.headers
    h["Content-Type"] = ctype
    if "Cache-Control" not in (headers or {}):  # only the icons may be cached
        h["Cache-Control"] = "no-store"
    h["X-Content-Type-Options"] = "nosniff"
    h["X-Frame-Options"] = "DENY"
    h["X-Robots-Tag"] = "noindex"
    h["Referrer-Policy"] = "no-referrer"
    if cookie:
        h.append("Set-Cookie", cookie)
    if retry_after:
        h["Retry-After"] = str(retry_after)
    for k, v in (headers or {}).items():
        h[k] = v
    return r


def redirect(location, cookies=()):
    r = Response(b"", 302)
    r.headers["Location"] = location
    r.headers["Cache-Control"] = "no-store"
    r.headers["Referrer-Policy"] = "no-referrer"
    for c in cookies:
        r.headers.append("Set-Cookie", c)
    return r


def page(name, cookie=None):
    return reply((STATIC / name).read_bytes(), ctype="text/html; charset=utf-8", cookie=cookie)


def error(e):
    after = math.ceil(e.retry_after) if e.retry_after else None
    return reply({"error": e.code, "params": e.params, "retryAfter": after}, e.status, retry_after=after)


# ---- the request: who is asking ----

class Ctx:
    """Per-request helpers (what the old http.server handler offered), for one Request."""

    def __init__(self, request: Request):
        self.request = request
        self.headers = request.headers
        # parse_qs keeps the first of repeated parameters, as before (Starlette's query_params keeps the last)
        self.q = {k: v[0] for k, v in parse_qs(request.url.query).items()}

    def client_ip(self):
        return client_ip(self.request)

    def _cookie(self, name):
        try:
            got = SimpleCookie(self.headers.get("Cookie", "")).get(name)
        except CookieError:
            return ""
        return got.value if got else ""

    def token(self):
        return self._cookie(COOKIE)

    def oauth_state(self):
        return self._cookie(OAUTH_COOKIE)

    def cookie(self, token, age=store.SESSION_AGE, name=COOKIE, path="/"):
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        return f"{name}={token}; Path={path}; Max-Age={age}; HttpOnly; SameSite=Lax{secure}"

    def current_user(self, admin=False):
        user = store.session_user(self.token())
        if not user:
            raise en.FetchError("login_required", 401)
        check(user_limit.take(user["id"]))
        if admin and not user["admin"]:
            raise en.FetchError("forbidden", 403)
        return user

    def account_user(self):
        """Signed-in accounts only: guests get account_required."""
        user = self.current_user()
        if user["guest"]:
            raise en.FetchError("account_required", 403)
        return user

    def who(self, user=None):
        # Guests can be recreated at will, so their budget follows the IP, not the account
        if not user or user["guest"]:
            return en.Who("ip:" + self.client_ip(), True)
        return en.Who(user["id"], not user["invited"])

    @staticmethod
    def config(user, **extra):
        return {"name": user["name"], "guest": bool(user["guest"]), "admin": bool(user["admin"]), "user": user["en_user"],
                "actors": store.follows(user["id"]), "today": en.today_jst(), "google": ga.ENABLED,
                "googleLinked": bool(user.get("google_sub")), "googleEmail": user.get("google_email") or "",
                "hasPassword": bool(user["pw"]), **extra}

    def viewed(self, user):
        """The Eventernote user to show: someone else's ID given as ?user= (read-only viewing), or the account's own."""
        return parse_en_user(self.q["user"] if self.q.get("user") else user["en_user"])

    def artists(self, user, who):
        """Followed artists: the account's own, or the favorites of the Eventernote ID being viewed (same limit)."""
        if not self.q.get("user"):
            return store.follows(user["id"])
        return [{"id": a["id"], "name": a["name"]} for a in en.user_favorites(parse_en_user(self.q["user"]), who)][:MAX_FOLLOWS]


def client_ip(request):
    # The container listens only on localhost and the proxy in front (Tailscale) appends the real client, so the
    # last X-Forwarded-For entry is trusted. Uvicorn's --proxy-headers is off: with trust-all it takes the first
    # entry, which the client can write itself and so dodge every per-IP limit.
    raw = request.headers.get("X-Forwarded-For", "").split(",")[-1].strip() or (request.client.host if request.client else "")
    try:
        ip = ipaddress.ip_address(raw)
    except ValueError:
        return "unknown"
    return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else str(ip)


async def json_body(request: Request):
    """The JSON object a POST carries. Requiring JSON stops cross-site forms from posting directly."""
    if request.headers.get("Content-Type") != "application/json":
        raise en.FetchError("bad_request", 400)
    size = int(request.headers.get("Content-Length", 0))
    if not 0 <= size <= MAX_BODY:
        raise en.FetchError("too_large", 413)
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise en.FetchError("too_large", 413)
    body = json.loads(raw or "{}")
    if not isinstance(body, dict):
        raise ValueError("not an object")
    return body


# ---- the app ----

_started = threading.Lock()
_threads = []


def janitor():
    while True:
        try:
            en.clean_cache()
            store.clean()
        except (OSError, sqlite3.Error):
            traceback.print_exc()
        time.sleep(86400)


@asynccontextmanager
async def lifespan(app):
    store.init()
    # Route handlers are plain functions run in a thread pool: give it as many threads as connections allowed
    anyio.to_thread.current_default_thread_limiter().total_tokens = MAX_CONNECTIONS
    with _started:
        if not _threads:
            for fn in (janitor, venues.worker):
                _threads.append(threading.Thread(target=fn, daemon=True))
                _threads[-1].start()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def per_ip_limit(request: Request, call_next):
    if request.url.path != "/healthz" and request.method in ("GET", "POST", "HEAD"):
        wait = ip_limit.take(client_ip(request))
        if wait:
            return error(en.FetchError("rate_limited", 429, wait))
    return await call_next(request)


@app.exception_handler(en.FetchError)
async def fetch_error(request, e):
    return error(e)


async def bad_request(request, e):
    traceback.print_exception(e)
    return reply({"error": "bad_request"}, 400)

for _exc in (ValueError, KeyError, TypeError, RequestValidationError):
    app.add_exception_handler(_exc, bad_request)


@app.exception_handler(HTTPException)
async def no_route(request: Request, e):
    """Unknown paths (and wrong methods) answer like any other unknown path: JSON not_found, after the same checks
    the old server made first, so signed-out callers still get login_required for /api/ paths."""
    if request.method not in ("GET", "POST", "HEAD"):
        return reply({"error": "not_implemented", "params": {}, "retryAfter": None}, 501)
    try:
        if request.method == "POST":
            await json_body(request)
        if request.url.path.startswith("/api/"):
            await anyio.to_thread.run_sync(Ctx(request).current_user)
    except en.FetchError as err:
        return error(err)
    except (ValueError, KeyError, TypeError):
        return reply({"error": "bad_request"}, 400)
    return error(en.FetchError("not_found", 404))


# ---- pages and static files (an allow-list: nothing else in static/ is served) ----

@app.get("/healthz")
def healthz():
    return reply({"ok": True})


@app.get("/")
def root(request: Request):
    c = Ctx(request)
    token = c.token()
    if not store.session_user(token):
        return page("login.html")
    store.extend_session(token)
    return page("index.html", cookie=c.cookie(token))


@app.get("/join")
def join_page():
    return page("login.html")


def static_file(name, ctype):
    return lambda: reply((STATIC / name).read_bytes(), ctype=ctype)

for _name in ("i18n.js", "icons.js", "theme.js", "sw.js"):  # sw.js sits at the root so it may cover the whole site
    app.get("/" + _name)(static_file(_name, "text/javascript; charset=utf-8"))
app.get("/theme.css")(static_file("theme.css", "text/css; charset=utf-8"))
app.get("/manifest.webmanifest")(static_file("manifest.webmanifest", "application/manifest+json"))


@app.get("/icons/{name}")
def icon(name: str):
    if not re.fullmatch(r"[a-z0-9-]+\.png", name) or not (STATIC / "icons" / name).is_file():
        raise en.FetchError("not_found", 404)
    return reply((STATIC / "icons" / name).read_bytes(), ctype="image/png", headers={"Cache-Control": "public, max-age=86400"})


# ---- Google sign-in (browser navigations: failures go back to the page as ?google_error=code, not JSON) ----

def google_flow(c, fn):
    try:
        return fn()
    except (en.FetchError, ga.AuthError) as e:
        return redirect("/?google_error=" + quote(e.code), [c.cookie("", 0, OAUTH_COOKIE, "/auth/")])


@app.get("/auth/google")
def google_start(request: Request):
    c = Ctx(request)

    def start():
        if not ga.ENABLED:
            raise ga.AuthError("google_disabled")
        check(login_ip_limit.take(c.client_ip()), "too_many_tries")
        uid = None
        if c.q.get("mode") == "link":
            uid = c.account_user()["id"]
        state, url = ga.start(GOOGLE_REDIRECT, link=uid)
        return redirect(url, [c.cookie(state, ga.STATE_AGE, OAUTH_COOKIE, "/auth/")])
    return google_flow(c, start)


@app.get("/auth/google/callback")
def google_callback(request: Request):
    c = Ctx(request)

    def finish():
        if not ga.ENABLED:
            raise ga.AuthError("google_disabled")
        q, state = c.q, c.oauth_state()
        # The state must match this browser's cookie, so nobody can log you in to their account
        if not state or q.get("state") != state:
            raise ga.AuthError("google_expired")
        if "code" not in q:
            ga.cancel(state)
            raise ga.AuthError("google_cancelled")
        info, account = ga.finish(state, q["code"], GOOGLE_REDIRECT)
        clear = c.cookie("", 0, OAUTH_COOKIE, "/auth/")
        current = store.session_user(c.token())
        owner = store.google_user(account["sub"])
        if info["link"]:
            if not current or current["id"] != info["link"]:
                raise ga.AuthError("google_expired")
            if owner not in (None, current["id"]):
                raise ga.AuthError("google_in_use")
            try:
                store.link_google(current["id"], account["sub"], account["email"])
            except sqlite3.IntegrityError:
                raise ga.AuthError("google_in_use")
            return redirect("/?google=linked", [clear])
        guest_id = current["id"] if current and current["guest"] else None
        if owner:
            store.set_google_email(owner, account["email"])
            if guest_id:  # this browser's guest list is replaced by the account's own list
                store.end_session(c.token())
                store.delete_user(guest_id)
            uid = owner
        else:
            if store.counts()["registered"] >= MAX_REGISTERED:
                raise en.FetchError("accounts_full", 400)
            uid = store.google_signup(account["sub"], account["email"], guest_id)
        return redirect("/", [clear, c.cookie(store.new_session(uid))])
    return google_flow(c, finish)


# ---- API: reading ----

@app.get("/api/public")
def public():
    return reply({"google": ga.ENABLED})


@app.get("/api/config")
def get_config(request: Request):
    c = Ctx(request)
    return reply(c.config(c.current_user()))


@app.get("/api/mine")
def mine(request: Request):
    c = Ctx(request)
    user = c.current_user()
    return reply(venues.annotate(en.user_events(c.viewed(user), c.who(user), c.q.get("force") == "1")))


@app.get("/api/history")
def history(request: Request):
    c = Ctx(request)
    user = c.current_user()
    who = c.who(user)
    ids = [a["id"] for a in c.artists(user, who)]
    return reply(venues.annotate(en.user_history(c.viewed(user), who, ids)))


@app.get("/api/event")
def event(request: Request):
    """An attended event with every performer, for the event drawer."""
    c = Ctx(request)
    user = c.current_user()
    return reply(en.history_event(c.viewed(user), c.who(user), int(c.q["id"])))


@app.get("/api/venue")
def venue(request: Request):
    c = Ctx(request)
    c.current_user()
    return reply(venues.details(int(c.q["id"]), str(c.q.get("name", ""))[:200]))


@app.get("/api/favorites")
def favorites(request: Request):
    """Whose artists to show while viewing someone else's ID."""
    c = Ctx(request)
    user = c.current_user()
    return reply({"actors": c.artists(user, c.who(user))})


@app.get("/api/actor")
def actor(request: Request):
    c = Ctx(request)
    user = c.current_user()
    who = c.who(user)
    actor_id = int(c.q["id"])
    if all(a["id"] != actor_id for a in c.artists(user, who)):
        raise en.FetchError("not_following", 404)
    return reply(venues.annotate(en.actor_events(actor_id, who, c.q.get("force") == "1")))


@app.get("/api/admin")
def admin(request: Request):
    Ctx(request).current_user(admin=True)
    return reply({"users": store.list_users(), "stats": {**en.stats(), **store.counts()}})


@app.get("/api/tickets")
def tickets(request: Request):
    return reply({"tickets": store.tickets(Ctx(request).account_user()["id"])})


@app.get("/api/tickets.csv")
def tickets_download(request: Request):
    return reply(tickets_csv(Ctx(request).account_user()["id"]), ctype="text/csv; charset=utf-8",
                 headers={"Content-Disposition": 'attachment; filename="dd-monitor-tickets.csv"'})


# ---- API: signing in (no session needed) ----

@app.post("/api/login")
def login(request: Request, body: dict = Depends(json_body)):
    c = Ctx(request)
    name, password = str(body["name"]).strip(), str(body["password"])
    busy = "too_many_tries"
    check(login_ip_limit.take(c.client_ip()), busy)
    check(login_name_limit.take(name.lower()[:50]), busy)
    uid = store.login(name, password) if len(password) <= 128 else None
    if not uid:
        raise en.FetchError("bad_login", 403)
    return reply({"ok": True}, cookie=c.cookie(store.new_session(uid)))


@app.post("/api/guest")
def guest(request: Request, body: dict = Depends(json_body)):
    c = Ctx(request)
    name = parse_en_user(body["user"])
    check(guest_ip_limit.take(c.client_ip()), "too_many_tries")
    check(guest_all_limit.take("all"), "guests_busy")
    if store.counts()["guests"] >= MAX_GUESTS:
        raise en.FetchError("guests_full", 503)
    favorites = en.user_favorites(name, c.who())  # reports 404 here if the user does not exist
    uid = store.new_guest(name)
    store.sync_favorites(uid, favorites, MAX_FOLLOWS)
    return reply({"ok": True}, cookie=c.cookie(store.new_session(uid)))


@app.post("/api/invite-info")
def invite_info(request: Request, body: dict = Depends(json_body)):
    check(login_ip_limit.take(client_ip(request)))
    info = store.invite_info(str(body["token"]))
    if not info:
        raise en.FetchError("bad_link", 404)
    return reply(info)


@app.post("/api/join")
def join(request: Request, body: dict = Depends(json_body)):
    c = Ctx(request)
    name, password = str(body.get("name") or "").strip(), str(body["password"])
    check(login_ip_limit.take(c.client_ip()), "too_many_tries")
    info = store.invite_info(str(body["token"]))
    if info and not info["name"]:
        check_new_account(name, password)
        if store.counts()["invited"] >= MAX_INVITED:
            raise en.FetchError("accounts_full", 400)
    check_password(password)
    current = store.session_user(c.token())
    try:
        uid = store.use_invite(str(body["token"]), name, password,
                               current["id"] if current and current["guest"] else None)
    except sqlite3.IntegrityError:
        raise en.FetchError("name_taken", 400)
    if not uid:
        raise en.FetchError("bad_link", 404)
    return reply({"ok": True}, cookie=c.cookie(store.new_session(uid)))


# ---- API: changing things ----

@app.post("/api/logout")
def logout(request: Request, body: dict = Depends(json_body)):
    c = Ctx(request)
    user = c.current_user()
    store.end_session(c.token())
    if user["guest"]:
        store.delete_user(user["id"])  # no password, so it can never be used again after logout
    return reply({"ok": True}, cookie=c.cookie("", 0))


@app.post("/api/register")
def register(request: Request, body: dict = Depends(json_body)):
    c = Ctx(request)
    user = c.current_user()
    name, password = str(body["name"]).strip(), str(body["password"])
    if not user["guest"]:
        raise en.FetchError("already_registered", 400)
    check_new_account(name, password)
    check(login_ip_limit.take(c.client_ip()), "too_many_tries")
    if store.counts()["registered"] >= MAX_REGISTERED:
        raise en.FetchError("accounts_full", 400)
    try:
        store.register(user["id"], name, password)
    except sqlite3.IntegrityError:
        raise en.FetchError("name_taken", 400)
    return reply(c.config(store.session_user(c.token())))


@app.post("/api/user")
def set_user(request: Request, body: dict = Depends(json_body)):
    c = Ctx(request)
    user = c.current_user()
    name = parse_en_user(body["user"])
    favorites = en.user_favorites(name, c.who(user), force=True)  # reports 404 here if the user does not exist
    store.set_en_user(user["id"], name)
    user["en_user"] = name
    return reply(c.config(user, skipped=store.sync_favorites(user["id"], favorites, MAX_FOLLOWS)))


@app.post("/api/sync")
def sync(request: Request, body: dict = Depends(json_body)):
    c = Ctx(request)
    user = c.current_user()
    skipped = 0
    if user["en_user"]:
        favorites = en.user_favorites(parse_en_user(user["en_user"]), c.who(user), bool(body.get("force")))
        skipped = store.sync_favorites(user["id"], favorites, MAX_FOLLOWS)
    return reply(c.config(user, skipped=skipped))


@app.post("/api/ticket")
def ticket(request: Request, body: dict = Depends(json_body)):
    uid = Ctx(request).account_user()["id"]
    ticket, empty = parse_ticket(body)
    if empty:
        store.delete_ticket(uid, ticket["id"])
        return reply({"deleted": ticket["id"]})
    if not store.save_ticket(uid, ticket, MAX_TICKETS):
        raise en.FetchError("ticket_limit", 400, n=MAX_TICKETS)
    return reply({"ticket": ticket})


@app.post("/api/password")
def password(request: Request, body: dict = Depends(json_body)):
    c = Ctx(request)
    uid = c.account_user()["id"]
    new = str(body.get("password", ""))
    check_password(new)
    check(login_ip_limit.take(c.client_ip()), "too_many_tries")
    if not store.set_password(uid, new, str(body.get("current", ""))[:128], c.token()):
        raise en.FetchError("bad_current_password", 403)
    return reply(c.config(store.session_user(c.token())))


@app.post("/api/google/unlink")
def google_unlink(request: Request, body: dict = Depends(json_body)):
    c = Ctx(request)
    if not store.unlink_google(c.account_user()["id"]):
        raise en.FetchError("need_password", 400)
    return reply(c.config(store.session_user(c.token())))


@app.post("/api/admin/invite")
def admin_invite(request: Request, body: dict = Depends(json_body)):
    Ctx(request).current_user(admin=True)
    target = int(body["id"]) if body.get("id") else None
    if target is None and store.counts()["invited"] >= MAX_INVITED:
        raise en.FetchError("invited_limit", 400, n=MAX_INVITED)
    if target is not None and all(u["id"] != target for u in store.list_users()):
        raise en.FetchError("no_account", 404)
    return reply({"token": store.new_invite(target)})


@app.post("/api/admin/delete")
def admin_delete(request: Request, body: dict = Depends(json_body)):
    Ctx(request).current_user(admin=True)
    store.delete_user(int(body["id"]))
    return reply({"ok": True})


if __name__ == "__main__":
    if sys.argv[1:2] == ["link"] and len(sys.argv) == 3:
        store.init()
        uid = store.find_user(sys.argv[2])
        if not uid:
            sys.exit("Account not found")
        print(f"Valid for 7 days, works once:\n{PUBLIC_URL}/join#{store.new_invite(uid)}")
        sys.exit()
    if OVERRIDE.exists():
        print(f"Using settings from {OVERRIDE}", flush=True)
    print(f"DD Monitor is running on port {PORT}", flush=True)
    # One process: the rate limits, sign-in states and the Eventernote queue live in memory
    uvicorn.run(app, host=HOST, port=PORT, workers=1, limit_concurrency=MAX_CONNECTIONS,
                proxy_headers=False, server_header=False, access_log=False, log_level="warning")
