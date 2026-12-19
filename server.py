#!/usr/bin/env python3
"""DD Monitor server.

  python server.py              start the server
  python server.py link NAME    print a set-password link for that account

Environment: DD_HOST (default 127.0.0.1), DD_PORT (default 8070), DD_PUBLIC_URL (public URL used in links)
"""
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
from urllib.parse import parse_qs, urlsplit

import eventernote as en
import store
from limits import Limiter
from settings import C, OVERRIDE

STATIC = Path(__file__).parent / "static"
HOST = os.environ.get("DD_HOST", "127.0.0.1")
PORT = int(os.environ.get("DD_PORT", "8070"))
PUBLIC_URL = os.environ.get("DD_PUBLIC_URL", f"http://127.0.0.1:{PORT}").rstrip("/")
COOKIE = "dd_session"
MAX_BODY = 16 * 1024
# See config.default.toml for what each value means
_req, _acc = C["requests"], C["accounts"]
MAX_CONNECTIONS = _req["max_connections"]
MAX_INVITED = _acc["max_invited"]
MAX_REGISTERED = _acc["max_registered"]
MAX_GUESTS = _acc["max_guests"]
MAX_FOLLOWS = _acc["max_follows"]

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

    def cookie(self, token, age=store.SESSION_AGE):
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        return f"{COOKIE}={token}; Path=/; Max-Age={age}; HttpOnly; SameSite=Lax{secure}"

    def reply(self, data, status=200, ctype="application/json; charset=utf-8", cookie=None, retry_after=None):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Robots-Tag", "noindex")
        self.send_header("Referrer-Policy", "no-referrer")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        if retry_after:
            self.send_header("Retry-After", str(retry_after))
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

    def config(self, user, **extra):
        return {"name": user["name"], "guest": bool(user["guest"]), "admin": bool(user["admin"]), "user": user["en_user"],
                "actors": store.follows(user["id"]), "today": en.today_jst(), **extra}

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
        if url.path == "/i18n.js":
            return self.reply((STATIC / "i18n.js").read_bytes(), ctype="text/javascript; charset=utf-8")
        if url.path == "/join":
            return self.page("login.html")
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
            return self.reply(en.user_events(parse_en_user(user["en_user"]), who, force))
        if url.path == "/api/history":
            ids = [a["id"] for a in store.follows(uid)]
            return self.reply(en.user_history(parse_en_user(user["en_user"]), who, ids))
        if url.path == "/api/actor":
            actor_id = int(q["id"])
            if all(a["id"] != actor_id for a in store.follows(uid)):
                raise en.FetchError("not_following", 404)
            return self.reply(en.actor_events(actor_id, who, force))
        if url.path == "/api/search":
            keyword = q["q"].strip()
            if not 1 <= len(keyword) <= 50:
                raise en.FetchError("bad_keyword", 400)
            return self.reply({"actors": en.search_actors(keyword, who)})
        if url.path == "/api/admin":
            return self.reply({"users": store.list_users(), "stats": {**en.stats(), **store.counts()}})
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
        if self.path == "/api/follow":
            actor = {"id": int(body["id"]), "name": str(body["name"])[:100]}
            if not store.follow(uid, actor, MAX_FOLLOWS):
                raise en.FetchError("follow_limit", 400, n=MAX_FOLLOWS)
            return self.reply(self.config(user))
        if self.path == "/api/unfollow":
            store.remove_follow(uid, int(body["id"]))
            return self.reply(self.config(user))
        if self.path == "/api/admin/invite":
            target = int(body["id"]) if body.get("id") else None
            if target is None and store.counts()["invited"] >= MAX_INVITED:
                raise en.FetchError("invited_limit", 400, n=MAX_INVITED)
            if target is not None and all(u["id"] != target for u in store.list_users()):
                raise en.FetchError("no_account", 404)
            return self.reply({"token": store.new_invite(target)})
        if self.path == "/api/admin/delete":
            store.delete_user(int(body["id"]))
            return self.reply({"ok": True})
        raise en.FetchError("not_found", 404)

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
    if OVERRIDE.exists():
        print(f"Using settings from {OVERRIDE}", flush=True)
    print(f"DD Monitor is running on port {PORT}", flush=True)
    try:
        Server((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
