"""The HTTP API's contract: paths, status codes, JSON shapes, headers and limits the browser code relies on.

Needs the packages in requirements-dev.txt. Run: python -m unittest discover tests
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from fastapi.testclient import TestClient
except ImportError:  # pragma: no cover
    raise unittest.SkipTest("install requirements-dev.txt to test the server")

import eventernote as en  # noqa: E402
import server  # noqa: E402
import store  # noqa: E402
from limits import Limiter  # noqa: E402

ARTISTS = {1: "上坂すみれ", 2: "水瀬いのり", 3: "雨宮天"}
SECURITY = {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "x-robots-tag": "noindex",
            "referrer-policy": "no-referrer", "cache-control": "no-store"}


def event(i, ids):
    return {"id": i, "title": f"Live {i}", "date": "2027-01-10", "open": None, "start": "18:00", "end": None,
            "place": "日本武道館", "placeId": None, "image": "", "count": 0,
            "actors": [{"id": a, "name": ARTISTS[a]} for a in ids]}


def favorites(user, who, force=False):
    if user == "nobody":
        raise en.FetchError("user_not_found", 404)
    return [{"id": 3, "name": ARTISTS[3]}] if user == "other" else [{"id": k, "name": v} for k, v in ARTISTS.items()]


class Api(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = store.DB, store.DATA
        store.DB, store.DATA = Path(self.tmp.name) / "t.sqlite3", Path(self.tmp.name)
        store.init()
        page = {"events": [event(1, [1, 2])], "fetchedAt": 1.0, "stale": False}
        for name, fake in {"user_events": lambda u, who, force=False: page, "user_favorites": favorites,
                           "actor_events": lambda a, who, force=False: page,
                           "fetch": lambda *a, **k: ("", 1.0, False)}.items():
            patcher = mock.patch.object(en, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)
        # Fresh limits for every test (they live in memory for the life of the process)
        for name in ("ip_limit", "user_limit", "login_ip_limit", "login_name_limit", "guest_ip_limit", "guest_all_limit"):
            patcher = mock.patch.object(server, name, Limiter(1000, 0.01))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(server.app, headers={"X-Forwarded-For": "203.0.113.9"})

    def tearDown(self):
        store.DB, store.DATA = self.saved
        self.tmp.cleanup()

    def guest(self, **headers):
        r = self.client.post("/api/guest", json={"user": "me"}, headers=headers)
        self.assertEqual(r.status_code, 200, r.text)
        return r

    def account(self):
        self.guest()
        r = self.client.post("/api/register", json={"name": "fan", "password": "longenough"})
        self.assertEqual(r.status_code, 200, r.text)

    def assert_error(self, r, status, code):
        self.assertEqual((r.status_code, r.json()["error"]), (status, code), r.text)

    def test_static_files_are_an_allow_list(self):
        for path, ctype in (("/i18n.js", "text/javascript; charset=utf-8"), ("/theme.css", "text/css; charset=utf-8"),
                            ("/sw.js", "text/javascript; charset=utf-8"), ("/manifest.webmanifest", "application/manifest+json"),
                            ("/join", "text/html; charset=utf-8"), ("/", "text/html; charset=utf-8")):
            r = self.client.get(path)
            self.assertEqual((r.status_code, r.headers["content-type"]), (200, ctype), path)
            self.assertEqual(r.headers["cache-control"], "no-store", path)
        r = self.client.get("/icons/icon-192.png")
        self.assertEqual((r.status_code, r.headers["cache-control"]), (200, "public, max-age=86400"))
        for path in ("/index.html", "/login.html", "/static/index.html", "/server.py", "/icons/nope.png", "/icons/ICON.png",
                     "/icons/..%2fserver.py", "/docs", "/openapi.json", "/redoc"):
            self.assert_error(self.client.get(path), 404, "not_found")

    def test_json_replies_keep_their_headers_and_shape(self):
        r = self.client.get("/healthz")
        self.assertEqual((r.status_code, r.json()), (200, {"ok": True}))
        r = self.client.get("/api/config")
        self.assertEqual(r.json(), {"error": "login_required", "params": {}, "retryAfter": None})
        self.assertEqual(r.headers["content-type"], "application/json; charset=utf-8")
        for k, v in SECURITY.items():
            self.assertEqual(r.headers[k], v)
        self.assertNotIn("server", r.headers)

    def test_posts_must_be_small_json_objects(self):
        self.assert_error(self.client.post("/api/login", content=b'{"name":"a"}', headers={"Content-Type": "text/plain"}), 400, "bad_request")
        self.assert_error(self.client.post("/api/login", content=b'{"name":"a"}',
                                           headers={"Content-Type": "application/json; charset=utf-8"}), 400, "bad_request")
        self.assert_error(self.client.post("/api/login", json={"pad": "x" * 20000}), 413, "too_large")
        chunks = (b'{"pad":"' + b"x" * 8000 for _ in range(3))  # no Content-Length: still capped
        self.assert_error(self.client.post("/api/login", content=chunks, headers={"Content-Type": "application/json"}), 413, "too_large")
        for raw in (b"[]", b"{nope", b"{}"):  # not an object, not JSON, missing fields: all plain bad_request
            r = self.client.post("/api/login", content=raw, headers={"Content-Type": "application/json"})
            self.assertEqual((r.status_code, r.json()), (400, {"error": "bad_request"}))

    def test_unknown_paths_and_methods(self):
        self.assert_error(self.client.get("/api/nothing"), 401, "login_required")  # signed out: asked to sign in first
        self.assert_error(self.client.post("/api/nothing", json={}), 401, "login_required")
        self.assert_error(self.client.get("/api/login"), 401, "login_required")  # a POST-only path
        self.guest()
        self.assert_error(self.client.get("/api/nothing"), 404, "not_found")
        self.assert_error(self.client.post("/api/config", json={}), 404, "not_found")  # a GET-only path
        self.assertEqual(self.client.put("/api/config", json={}).status_code, 501)

    def test_guest_session_cookie(self):
        cookie = self.guest().headers["set-cookie"]
        self.assertRegex(cookie, r"^dd_session=[\w-]+; Path=/; Max-Age=\d+; HttpOnly; SameSite=Lax$")
        config = self.client.get("/api/config").json()
        self.assertEqual(set(config), {"name", "guest", "admin", "user", "actors", "today", "google", "googleLinked",
                                       "googleEmail", "hasPassword"})
        self.assertEqual((config["guest"], config["user"], len(config["actors"])), (True, "me", 3))
        r = self.client.get("/")
        self.assertIn("dd_session=", r.headers["set-cookie"])  # the visit extends the session
        r = self.client.post("/api/logout", json={})
        self.assertIn("Max-Age=0", r.headers["set-cookie"])
        self.assert_error(self.client.get("/api/config"), 401, "login_required")
        # Behind HTTPS (the proxy says so) the cookie is also Secure
        https = TestClient(server.app, headers={"X-Forwarded-For": "203.0.113.9", "X-Forwarded-Proto": "https"})
        r = https.post("/api/guest", json={"user": "me"})
        self.assertTrue(r.headers["set-cookie"].endswith("; SameSite=Lax; Secure"))

    def test_query_parameters(self):
        self.guest()
        # Repeated parameters: the first one counts
        r = self.client.get("/api/favorites?user=other&user=me")
        self.assertEqual(r.json(), {"actors": [{"id": 3, "name": ARTISTS[3]}]})
        self.assertEqual(self.client.get("/api/actor?id=3&user=other").status_code, 200)
        self.assert_error(self.client.get("/api/actor?id=99"), 404, "not_following")
        self.assert_error(self.client.get("/api/mine?user=bad%20user"), 400, "bad_en_user")
        for path in ("/api/event", "/api/event?id=abc", "/api/venue"):  # missing or bad: bad_request, never a 422
            r = self.client.get(path)
            self.assertEqual((r.status_code, r.json()), (400, {"error": "bad_request"}), path)

    def test_accounts_only_and_admin_only(self):
        self.guest()
        self.assert_error(self.client.get("/api/tickets"), 403, "account_required")
        self.assert_error(self.client.post("/api/ticket", json={"id": 1}), 403, "account_required")
        self.assert_error(self.client.get("/api/admin"), 403, "forbidden")
        self.assert_error(self.client.post("/api/admin/invite", json={}), 403, "forbidden")

    def test_tickets_and_csv(self):
        self.account()
        r = self.client.post("/api/ticket", json={"id": 1, "title": "=Live", "date": "2027-01-10", "seat": "A1", "price": "8800"})
        self.assertEqual(r.json()["ticket"]["price"], 8800.0)
        self.assert_error(self.client.post("/api/ticket", json={"id": 1, "date": "nope"}), 400, "bad_ticket")
        r = self.client.get("/api/tickets.csv")
        self.assertEqual(r.headers["content-type"], "text/csv; charset=utf-8")
        self.assertEqual(r.headers["content-disposition"], 'attachment; filename="dd-monitor-tickets.csv"')
        self.assertTrue(r.content.startswith("\ufeffdate,".encode()))
        self.assertIn(",'=Live,", r.text)  # formulas are defused
        self.assertEqual(self.client.post("/api/ticket", json={"id": 1, "date": "2027-01-10"}).json(), {"deleted": 1})

    def test_login_limit_uses_the_proxy_entry(self):
        server.login_ip_limit = Limiter(2, 60.0)
        for _ in range(2):
            self.assert_error(self.client.post("/api/login", json={"name": "x", "password": "wrongpass"}), 403, "bad_login")
        r = self.client.post("/api/login", json={"name": "x", "password": "wrongpass"})
        self.assertEqual(r.json(), {"error": "too_many_tries", "params": {}, "retryAfter": 60})
        self.assertEqual((r.status_code, r.headers["retry-after"]), (429, "60"))
        # A made-up first entry does not help: the last one, added by the proxy, is the client
        r = self.client.post("/api/login", json={"name": "x", "password": "wrongpass"},
                             headers={"X-Forwarded-For": "1.2.3.4, 203.0.113.9"})
        self.assert_error(r, 429, "too_many_tries")
        r = self.client.post("/api/login", json={"name": "x", "password": "wrongpass"}, headers={"X-Forwarded-For": "203.0.113.10"})
        self.assert_error(r, 403, "bad_login")

    def test_every_request_counts_against_the_ip_limit(self):
        server.ip_limit = Limiter(2, 60.0)
        self.client.get("/i18n.js")
        self.client.get("/nothing")
        r = self.client.get("/api/public")
        self.assertEqual((r.status_code, r.json()["error"]), (429, "rate_limited"))
        self.assertEqual(self.client.get("/healthz").status_code, 200)  # never limited

    def test_google_disabled_redirects_back(self):
        r = self.client.get("/auth/google", follow_redirects=False)
        self.assertEqual((r.status_code, r.headers["location"]), (302, "/?google_error=google_disabled"))
        self.assertEqual(r.headers["set-cookie"], "dd_oauth=; Path=/auth/; Max-Age=0; HttpOnly; SameSite=Lax")


if __name__ == "__main__":
    unittest.main()
