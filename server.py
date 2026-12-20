#!/usr/bin/env python3
"""DD Monitor server.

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
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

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


class Server(ThreadingHTTPServer):
    daemon_threads = True
    slots = threading.BoundedSemaphore(MAX_CONNECTIONS)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            return self.shutdown_request(request)  # when full, drop the connection instead of starting a thread
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop connections that stall

    def log_message(self, *args):
        pass

    # ---- helpers ----

    def client_ip(self):
        # The container listens only on localhost; Tailscale sets this header to the real client
        raw = self.headers.get("X-Forwarded-For", "").split(",")[-1].strip() or self.client_address[0]
        try:
            ip = ipaddress.ip_address(raw)
        except ValueError:
            return "unknown"
        return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else str(ip)

    def token(self):
        try:
            got = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
        except CookieError:
            return ""
        return got.value if got else ""

    def cookie(self, token, age=store.SESSION_AGE, name=COOKIE, path="/"):
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        return f"{name}={token}; Path={path}; Max-Age={age}; HttpOnly; SameSite=Lax{secure}"

    def oauth_state(self):
        try:
            got = SimpleCookie(self.headers.get("Cookie", "")).get(OAUTH_COOKIE)
        except CookieError:
            return ""
        return got.value if got else ""

    def redirect(self, location, cookies=()):
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        for c in cookies:
            self.send_header("Set-Cookie", c)
        self.end_headers()

    def reply(self, data, status=200, ctype="application/json; charset=utf-8", cookie=None, retry_after=None,
              headers=None):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if "Cache-Control" not in (headers or {}):  # only the icons may be cached
            self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Robots-Tag", "noindex")
        self.send_header("Referrer-Policy", "no-referrer")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        if retry_after:
            self.send_header("Retry-After", str(retry_after))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def page(self, name, cookie=None):
        self.reply((STATIC / name).read_bytes(), ctype="text/html; charset=utf-8", cookie=cookie)

    def read_json(self):
        # Requiring JSON stops cross-site forms from posting directly
        if self.headers.get("Content-Type") != "application/json":
            raise en.FetchError("bad_request", 400)
        size = int(self.headers.get("Content-Length", 0))
        if not 0 <= size <= MAX_BODY:
            raise en.FetchError("too_large", 413)
        body = json.loads(self.rfile.read(size) or "{}")
        if not isinstance(body, dict):
            raise ValueError("not an object")
        return body

    def guarded(self, fn):
        try:
            check(ip_limit.take(self.client_ip()))
            fn()
        except en.FetchError as e:
            after = math.ceil(e.retry_after) if e.retry_after else None
            self.reply({"error": e.code, "params": e.params, "retryAfter": after}, e.status, retry_after=after)
        except (ValueError, KeyError, TypeError):
            traceback.print_exc()
            self.reply({"error": "bad_request"}, 400)
        except (ConnectionError, TimeoutError):
            pass

    def current_user(self, admin=False):
        user = store.session_user(self.token())
        if not user:
            raise en.FetchError("login_required", 401)
        check(user_limit.take(user["id"]))
        if admin and not user["admin"]:
            raise en.FetchError("forbidden", 403)
        return user

    def who(self, user=None):
        # Guests can be recreated at will, so their budget follows the IP, not the account
        if not user or user["guest"]:
            return en.Who("ip:" + self.client_ip(), True)
        return en.Who(user["id"], not user["invited"])

    def account_user(self):
        """Signed-in accounts only: guests get account_required."""
        user = self.current_user()
        if user["guest"]:
            raise en.FetchError("account_required", 403)
        return user

    def config(self, user, **extra):
        return {"name": user["name"], "guest": bool(user["guest"]), "admin": bool(user["admin"]), "user": user["en_user"],
                "actors": store.follows(user["id"]), "today": en.today_jst(), "google": ga.ENABLED,
                "googleLinked": bool(user.get("google_sub")), "googleEmail": user.get("google_email") or "",
                "hasPassword": bool(user["pw"]), **extra}

    # ---- routes ----

    def do_GET(self):
        if self.path == "/healthz":
            return self.reply({"ok": True})
        self.guarded(self.get)

    def do_POST(self):
        self.guarded(self.post)

    def get(self):
        url = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        force = q.get("force") == "1"
        if url.path in ("/i18n.js", "/icons.js", "/theme.js"):
            return self.reply((STATIC / url.path[1:]).read_bytes(), ctype="text/javascript; charset=utf-8")
        if url.path == "/sw.js":  # served from the root so it may cover the whole site
            return self.reply((STATIC / "sw.js").read_bytes(), ctype="text/javascript; charset=utf-8")
        if url.path == "/manifest.webmanifest":
            return self.reply((STATIC / "manifest.webmanifest").read_bytes(), ctype="application/manifest+json")
        if re.fullmatch(r"/icons/[a-z0-9-]+\.png", url.path) and (STATIC / url.path[1:]).is_file():
            return self.reply((STATIC / url.path[1:]).read_bytes(), ctype="image/png", headers={"Cache-Control": "public, max-age=86400"})
        if url.path == "/theme.css":
            return self.reply((STATIC / "theme.css").read_bytes(), ctype="text/css; charset=utf-8")
        if url.path == "/join":
            return self.page("login.html")
        if url.path == "/auth/google":
            return self.google_flow(lambda: self.google_start(q))
        if url.path == "/auth/google/callback":
            return self.google_flow(lambda: self.google_callback(q))
        if url.path == "/api/public":
            return self.reply({"google": ga.ENABLED})
        if url.path == "/":
            token = self.token()
            if not store.session_user(token):
                return self.page("login.html")
            store.extend_session(token)
            return self.page("index.html", cookie=self.cookie(token))
        if not url.path.startswith("/api/"):
            raise en.FetchError("not_found", 404)

        user = self.current_user(admin=url.path == "/api/admin")
        uid, who = user["id"], self.who(user)
        if url.path == "/api/config":
            return self.reply(self.config(user))
        if url.path == "/api/mine":
            return self.reply(venues.annotate(en.user_events(self.viewed(user, q), who, force)))
        if url.path == "/api/history":
            ids = [a["id"] for a in self.artists(user, q, who)]
            return self.reply(venues.annotate(en.user_history(self.viewed(user, q), who, ids)))
        if url.path == "/api/event":  # an attended event with every performer, for the event drawer
            return self.reply(en.history_event(self.viewed(user, q), who, int(q["id"])))
        if url.path == "/api/venue":
            return self.reply(venues.details(int(q["id"]), str(q.get("name", ""))[:200]))
        if url.path == "/api/favorites":  # whose artists to show while viewing someone else's ID
            return self.reply({"actors": self.artists(user, q, who)})
        if url.path == "/api/actor":
            actor_id = int(q["id"])
            if all(a["id"] != actor_id for a in self.artists(user, q, who)):
                raise en.FetchError("not_following", 404)
            return self.reply(venues.annotate(en.actor_events(actor_id, who, force)))
        if url.path == "/api/admin":
            return self.reply({"users": store.list_users(), "stats": {**en.stats(), **store.counts()}})
        if url.path in ("/api/tickets", "/api/tickets.csv") and user["guest"]:
            raise en.FetchError("account_required", 403)
        if url.path == "/api/tickets":
            return self.reply({"tickets": store.tickets(uid)})
        if url.path == "/api/tickets.csv":
            return self.reply(tickets_csv(uid), ctype="text/csv; charset=utf-8",
                              headers={"Content-Disposition": 'attachment; filename="dd-monitor-tickets.csv"'})
        raise en.FetchError("not_found", 404)

    def post(self):
        body = self.read_json()
        if self.path == "/api/login":
            return self.login(body)
        if self.path == "/api/guest":
            return self.guest(body)
        if self.path == "/api/invite-info":
            check(login_ip_limit.take(self.client_ip()))
            info = store.invite_info(str(body["token"]))
            if not info:
                raise en.FetchError("bad_link", 404)
            return self.reply(info)
        if self.path == "/api/join":
            return self.join(body)

        user = self.current_user(admin=self.path.startswith("/api/admin/"))
        uid = user["id"]
        if self.path == "/api/logout":
            store.end_session(self.token())
            if user["guest"]:
                store.delete_user(uid)  # no password, so it can never be used again after logout
            return self.reply({"ok": True}, cookie=self.cookie("", 0))
        if self.path == "/api/register":
            return self.register(user, body)
        if self.path == "/api/user":
            name = parse_en_user(body["user"])
            favorites = en.user_favorites(name, self.who(user), force=True)  # reports 404 here if the user does not exist
            store.set_en_user(uid, name)
            user["en_user"] = name
            return self.reply(self.config(user, skipped=store.sync_favorites(uid, favorites, MAX_FOLLOWS)))
        if self.path == "/api/sync":
            skipped = 0
            if user["en_user"]:
                favorites = en.user_favorites(parse_en_user(user["en_user"]), self.who(user), bool(body.get("force")))
                skipped = store.sync_favorites(uid, favorites, MAX_FOLLOWS)
            return self.reply(self.config(user, skipped=skipped))
        if self.path == "/api/admin/invite":
            target = int(body["id"]) if body.get("id") else None
            if target is None and store.counts()["invited"] >= MAX_INVITED:
                raise en.FetchError("invited_limit", 400, n=MAX_INVITED)
            if target is not None and all(u["id"] != target for u in store.list_users()):
                raise en.FetchError("no_account", 404)
            return self.reply({"token": store.new_invite(target)})
        if self.path in ("/api/ticket", "/api/google/unlink", "/api/password") and user["guest"]:
            raise en.FetchError("account_required", 403)
        if self.path == "/api/ticket":
            ticket, empty = parse_ticket(body)
            if empty:
                store.delete_ticket(uid, ticket["id"])
                return self.reply({"deleted": ticket["id"]})
            if not store.save_ticket(uid, ticket, MAX_TICKETS):
                raise en.FetchError("ticket_limit", 400, n=MAX_TICKETS)
            return self.reply({"ticket": ticket})
        if self.path == "/api/password":
            password = str(body.get("password", ""))
            check_password(password)
            check(login_ip_limit.take(self.client_ip()), "too_many_tries")
            if not store.set_password(uid, password, str(body.get("current", ""))[:128], self.token()):
                raise en.FetchError("bad_current_password", 403)
            return self.reply(self.config(store.session_user(self.token())))
        if self.path == "/api/google/unlink":
            if not store.unlink_google(uid):
                raise en.FetchError("need_password", 400)
            return self.reply(self.config(store.session_user(self.token())))
        if self.path == "/api/admin/delete":
            store.delete_user(int(body["id"]))
            return self.reply({"ok": True})
        raise en.FetchError("not_found", 404)

    # ---- Google sign-in ----

    @staticmethod
    def viewed(user, q):
        """The Eventernote user to show: someone else's ID given as ?user= (read-only viewing), or the account's own."""
        return parse_en_user(q["user"] if q.get("user") else user["en_user"])

    def artists(self, user, q, who):
        """Followed artists: the account's own, or the favorites of the Eventernote ID being viewed (same limit)."""
        if not q.get("user"):
            return store.follows(user["id"])
        return [{"id": a["id"], "name": a["name"]} for a in en.user_favorites(parse_en_user(q["user"]), who)][:MAX_FOLLOWS]

    def google_flow(self, fn):
        """Browser navigations, so failures go back to the page as ?google_error=code instead of JSON."""
        try:
            fn()
        except (en.FetchError, ga.AuthError) as e:
            self.redirect("/?google_error=" + quote(e.code), [self.cookie("", 0, OAUTH_COOKIE, "/auth/")])

    def google_start(self, q):
        if not ga.ENABLED:
            raise ga.AuthError("google_disabled")
        check(login_ip_limit.take(self.client_ip()), "too_many_tries")
        uid = None
        if q.get("mode") == "link":
            uid = self.account_user()["id"]
        state, url = ga.start(GOOGLE_REDIRECT, link=uid)
        self.redirect(url, [self.cookie(state, ga.STATE_AGE, OAUTH_COOKIE, "/auth/")])

    def google_callback(self, q):
        if not ga.ENABLED:
            raise ga.AuthError("google_disabled")
        state = self.oauth_state()
        # The state must match this browser's cookie, so nobody can log you in to their account
        if not state or q.get("state") != state:
            raise ga.AuthError("google_expired")
        if "code" not in q:
            ga.cancel(state)
            raise ga.AuthError("google_cancelled")
        info, account = ga.finish(state, q["code"], GOOGLE_REDIRECT)
        clear = self.cookie("", 0, OAUTH_COOKIE, "/auth/")
        current = store.session_user(self.token())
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
            return self.redirect("/?google=linked", [clear])
        guest_id = current["id"] if current and current["guest"] else None
        if owner:
            store.set_google_email(owner, account["email"])
            if guest_id:  # this browser's guest list is replaced by the account's own list
                store.end_session(self.token())
                store.delete_user(guest_id)
            uid = owner
        else:
            if store.counts()["registered"] >= MAX_REGISTERED:
                raise en.FetchError("accounts_full", 400)
            uid = store.google_signup(account["sub"], account["email"], guest_id)
        self.redirect("/", [clear, self.cookie(store.new_session(uid))])

    def guest(self, body):
        name = parse_en_user(body["user"])
        check(guest_ip_limit.take(self.client_ip()), "too_many_tries")
        check(guest_all_limit.take("all"), "guests_busy")
        if store.counts()["guests"] >= MAX_GUESTS:
            raise en.FetchError("guests_full", 503)
        favorites = en.user_favorites(name, self.who())  # reports 404 here if the user does not exist
        uid = store.new_guest(name)
        store.sync_favorites(uid, favorites, MAX_FOLLOWS)
        self.reply({"ok": True}, cookie=self.cookie(store.new_session(uid)))

    def register(self, user, body):
        name, password = str(body["name"]).strip(), str(body["password"])
        if not user["guest"]:
            raise en.FetchError("already_registered", 400)
        check_new_account(name, password)
        check(login_ip_limit.take(self.client_ip()), "too_many_tries")
        if store.counts()["registered"] >= MAX_REGISTERED:
            raise en.FetchError("accounts_full", 400)
        try:
            store.register(user["id"], name, password)
        except sqlite3.IntegrityError:
            raise en.FetchError("name_taken", 400)
        self.reply(self.config(store.session_user(self.token())))

    def login(self, body):
        name, password = str(body["name"]).strip(), str(body["password"])
        busy = "too_many_tries"
        check(login_ip_limit.take(self.client_ip()), busy)
        check(login_name_limit.take(name.lower()[:50]), busy)
        uid = store.login(name, password) if len(password) <= 128 else None
        if not uid:
            raise en.FetchError("bad_login", 403)
        self.reply({"ok": True}, cookie=self.cookie(store.new_session(uid)))

    def join(self, body):
        name, password = str(body.get("name") or "").strip(), str(body["password"])
        check(login_ip_limit.take(self.client_ip()), "too_many_tries")
        info = store.invite_info(str(body["token"]))
        if info and not info["name"]:
            check_new_account(name, password)
            if store.counts()["invited"] >= MAX_INVITED:
                raise en.FetchError("accounts_full", 400)
        check_password(password)
        current = store.session_user(self.token())
        try:
            uid = store.use_invite(str(body["token"]), name, password,
                                   current["id"] if current and current["guest"] else None)
        except sqlite3.IntegrityError:
            raise en.FetchError("name_taken", 400)
        if not uid:
            raise en.FetchError("bad_link", 404)
        self.reply({"ok": True}, cookie=self.cookie(store.new_session(uid)))


def janitor():
    while True:
        try:
            en.clean_cache()
            store.clean()
        except (OSError, sqlite3.Error):
            traceback.print_exc()
        time.sleep(86400)


if __name__ == "__main__":
    store.init()
    if sys.argv[1:2] == ["link"] and len(sys.argv) == 3:
        uid = store.find_user(sys.argv[2])
        if not uid:
            sys.exit("Account not found")
        print(f"Valid for 7 days, works once:\n{PUBLIC_URL}/join#{store.new_invite(uid)}")
        sys.exit()
    threading.Thread(target=janitor, daemon=True).start()
    threading.Thread(target=venues.worker, daemon=True).start()
    if OVERRIDE.exists():
        print(f"Using settings from {OVERRIDE}", flush=True)
    print(f"DD Monitor is running on port {PORT}", flush=True)
    try:
        Server((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
