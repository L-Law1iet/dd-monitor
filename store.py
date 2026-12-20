"""Accounts, sessions, invites and follow lists (SQLite)."""
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from settings import C

DATA = Path(__file__).parent / "data"
DB = DATA / "dd.sqlite3"
SESSION_AGE = 400 * 86400  # the most browsers allow; restarts on every visit
INVITE_AGE = 7 * 86400
GUEST_AGE = C["accounts"]["guest_days"] * 86400  # guests unseen this long are deleted
_scrypt_slots = threading.Semaphore(2)  # about 16 MB each; stops a login burst from using up memory

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
  pw TEXT, admin INTEGER NOT NULL DEFAULT 0, en_user TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS follows(
  user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  actor_id INTEGER NOT NULL, name TEXT NOT NULL,
  -- manual: followed here; en: from Eventernote favorites; hidden: a favorite unfollowed here
  state TEXT NOT NULL DEFAULT 'manual', PRIMARY KEY(user_id, actor_id));
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS invites(
  token TEXT PRIMARY KEY, user_id INTEGER REFERENCES users ON DELETE CASCADE, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS tickets(
  user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE, event_id INTEGER NOT NULL,
  title TEXT NOT NULL, date TEXT NOT NULL, seat_type TEXT NOT NULL DEFAULT '', seat TEXT NOT NULL, price REAL, currency TEXT NOT NULL,
  memo TEXT NOT NULL, updated REAL NOT NULL, PRIMARY KEY(user_id, event_id));
-- Venue details from Eventernote place pages, shared by every account; ok=0 means the fetch failed
CREATE TABLE IF NOT EXISTS venues(
  place_id INTEGER PRIMARY KEY, name TEXT NOT NULL, pref INTEGER, address TEXT NOT NULL DEFAULT '',
  maps_url TEXT NOT NULL DEFAULT '', region TEXT NOT NULL DEFAULT '', fetched_at REAL NOT NULL, ok INTEGER NOT NULL);
"""


@contextmanager
def db():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        with con:  # commit on success, roll back on exception
            yield con
    finally:
        con.close()


def _digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _hash_pw(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    with _scrypt_slots:
        key = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{key.hex()}"


_DUMMY = _hash_pw(secrets.token_hex())


def _migrate(c):
    """Add missing columns to older databases. Accounts from before guest mode are all admins or invited users."""
    have = {r["name"] for r in c.execute("PRAGMA table_info(users)")}
    if "guest" not in have:
        c.execute("ALTER TABLE users ADD COLUMN guest INTEGER NOT NULL DEFAULT 0")
        c.execute("ALTER TABLE users ADD COLUMN invited INTEGER NOT NULL DEFAULT 0")
        c.execute("ALTER TABLE users ADD COLUMN seen REAL NOT NULL DEFAULT 0")
        c.execute("UPDATE users SET invited=1")
    # Lists from before sync were almost all imported from favorites; mark them en so later removals apply
    if "state" not in {r["name"] for r in c.execute("PRAGMA table_info(follows)")}:
        c.execute("ALTER TABLE follows ADD COLUMN state TEXT NOT NULL DEFAULT 'manual'")
        c.execute("UPDATE follows SET state='en'")
    if "google_sub" not in have:
        c.execute("ALTER TABLE users ADD COLUMN google_sub TEXT")
        c.execute("ALTER TABLE users ADD COLUMN google_email TEXT NOT NULL DEFAULT ''")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_google ON users(google_sub)")
    if "seat_type" not in {r["name"] for r in c.execute("PRAGMA table_info(tickets)")}:
        c.execute("ALTER TABLE tickets ADD COLUMN seat_type TEXT NOT NULL DEFAULT ''")


def init():
    """Create tables; on first start, import the single-user config.json into an admin account."""
    DATA.mkdir(parents=True, exist_ok=True)
    with db() as c:
        c.executescript(SCHEMA)
        _migrate(c)
        if c.execute("SELECT 1 FROM users").fetchone():
            return
        old = DATA / "config.json"
        cfg = json.loads(old.read_text("utf-8")) if old.exists() else {"user": "", "actors": []}
        uid = c.execute("INSERT INTO users(name,admin,invited,en_user) VALUES('admin',1,1,?)", (cfg["user"],)).lastrowid
        c.executemany("INSERT INTO follows(user_id,actor_id,name,state) VALUES(?,?,?,'en')",
                      [(uid, a["id"], a["name"]) for a in cfg["actors"]])
    DB.chmod(0o600)


def clean():
    now = time.time()
    with db() as c:
        c.execute("DELETE FROM sessions WHERE expires<?", (now,))
        c.execute("DELETE FROM invites WHERE expires<?", (now,))
        c.execute("DELETE FROM users WHERE guest=1 AND seen<?", (now - GUEST_AGE,))


def new_guest(en_user):
    """A guest is a user row without a password; registering upgrades it in place, so the list stays put."""
    with db() as c:
        return c.execute("INSERT INTO users(name,guest,seen,en_user) VALUES(?,1,?,?)",
                         ("guest-" + secrets.token_hex(8), time.time(), en_user)).lastrowid


def register(uid, name, password):
    """Upgrade a guest to an account; raises IntegrityError if the name is taken."""
    pw = _hash_pw(password)
    with db() as c:
        return c.execute("UPDATE users SET name=?,pw=?,guest=0 WHERE id=? AND guest=1", (name, pw, uid)).rowcount == 1


def set_password(uid, password, current, keep_token):
    """Set or change an account's password. With a password already set, current must match it.
    Other sessions are logged out. Returns False if current is wrong."""
    with db() as c:
        stored = c.execute("SELECT pw FROM users WHERE id=?", (uid,)).fetchone()["pw"]
    if stored and not hmac.compare_digest(_hash_pw(current, bytes.fromhex(stored.split(":")[0])), stored):
        return False
    pw = _hash_pw(password)
    with db() as c:
        c.execute("UPDATE users SET pw=? WHERE id=?", (pw, uid))
        c.execute("DELETE FROM sessions WHERE user_id=? AND token!=?", (uid, _digest(keep_token)))
    return True


def login(name, password):
    with db() as c:
        row = c.execute("SELECT id,pw FROM users WHERE name=?", (name,)).fetchone()
    stored = (row and row["pw"]) or _DUMMY  # take the same time even if the account does not exist
    ok = hmac.compare_digest(_hash_pw(password, bytes.fromhex(stored.split(":")[0])), stored)
    return row["id"] if ok and row and row["pw"] else None


def new_session(uid):
    token = secrets.token_urlsafe(32)
    with db() as c:
        c.execute("INSERT INTO sessions VALUES(?,?,?)", (_digest(token), uid, time.time() + SESSION_AGE))
    return token


def session_user(token):
    with db() as c:
        row = c.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires>?",
                        (_digest(token), time.time())).fetchone()
    return dict(row) if row else None


def extend_session(token):
    with db() as c:
        now = time.time()
        c.execute("UPDATE sessions SET expires=? WHERE token=?", (now + SESSION_AGE, _digest(token)))
        c.execute("UPDATE users SET seen=? WHERE id=(SELECT user_id FROM sessions WHERE token=?)", (now, _digest(token)))


def end_session(token):
    with db() as c:
        c.execute("DELETE FROM sessions WHERE token=?", (_digest(token),))


def new_invite(user_id=None):
    """user_id None invites a new friend; otherwise it resets that account's password."""
    token = secrets.token_urlsafe(24)
    with db() as c:
        c.execute("INSERT INTO invites VALUES(?,?,?)", (_digest(token), user_id, time.time() + INVITE_AGE))
    return token


def invite_info(token):
    """Return None (invalid) or {'name': the account being reset, or None for a new account}."""
    with db() as c:
        row = c.execute("SELECT u.name FROM invites i LEFT JOIN users u ON u.id=i.user_id WHERE i.token=? AND i.expires>?",
                        (_digest(token), time.time())).fetchone()
    return {"name": row["name"]} if row else None


def use_invite(token, name, password, guest_id=None):
    """guest_id is this browser's guest identity; the new account keeps its list.

    Returns the user id, or None if the invite is invalid. Raises IntegrityError if the name is taken, without using up the invite."""
    if not invite_info(token):
        return None
    pw = _hash_pw(password)
    with db() as c:
        row = c.execute("SELECT user_id FROM invites WHERE token=?", (_digest(token),)).fetchone()
        if not c.execute("DELETE FROM invites WHERE token=? AND expires>?", (_digest(token), time.time())).rowcount:
            return None
        uid = row["user_id"]
        if uid is None and guest_id and c.execute(
                "UPDATE users SET name=?,pw=?,guest=0,invited=1 WHERE id=? AND guest=1", (name, pw, guest_id)).rowcount:
            return guest_id
        if uid is None:
            return c.execute("INSERT INTO users(name,pw,invited) VALUES(?,?,1)", (name, pw)).lastrowid
        c.execute("UPDATE users SET pw=? WHERE id=?", (pw, uid))
        c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
        return uid


def find_user(name):
    with db() as c:
        row = c.execute("SELECT id FROM users WHERE name=?", (name,)).fetchone()
    return row["id"] if row else None


def list_users():
    with db() as c:
        return [dict(r) for r in c.execute(
            "SELECT id,name,admin,invited,(SELECT count(*) FROM follows WHERE user_id=users.id AND state!='hidden') AS follows FROM users WHERE guest=0 ORDER BY id")]


def counts():
    with db() as c:
        row = c.execute("SELECT total(guest) g, total(invited) i, count(*) n FROM users").fetchone()
    guests, invited = int(row["g"]), int(row["i"])
    return {"guests": guests, "invited": invited, "registered": row["n"] - guests - invited}


def delete_user(uid):
    with db() as c:
        c.execute("DELETE FROM users WHERE id=? AND admin=0", (uid,))


def follows(uid):
    with db() as c:
        return [{"id": r["actor_id"], "name": r["name"], "source": r["state"]} for r in c.execute(
            "SELECT actor_id,name,state FROM follows WHERE user_id=? AND state!='hidden' ORDER BY rowid", (uid,))]


def follow(uid, actor, limit):
    """Follow manually; a previously unfollowed favorite goes back to en. Returns False if over the limit."""
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("UPDATE follows SET state='en' WHERE user_id=? AND actor_id=? AND state='hidden'",
                     (uid, actor["id"])).rowcount:
            return True
        n = c.execute("SELECT count(*) FROM follows WHERE user_id=? AND state!='hidden'", (uid,)).fetchone()[0]
        if n >= limit:
            return c.execute("SELECT 1 FROM follows WHERE user_id=? AND actor_id=?", (uid, actor["id"])).fetchone() is not None
        c.execute("INSERT OR IGNORE INTO follows(user_id,actor_id,name) VALUES(?,?,?)", (uid, actor["id"], actor["name"]))
        return True


def remove_follow(uid, actor_id):
    """Hide a favorite so the next sync does not add it back."""
    with db() as c:
        c.execute("UPDATE follows SET state='hidden' WHERE user_id=? AND actor_id=? AND state='en'", (uid, actor_id))
        c.execute("DELETE FROM follows WHERE user_id=? AND actor_id=? AND state='manual'", (uid, actor_id))


def sync_favorites(uid, favorites, limit):
    """Bring the follow list in line with Eventernote favorites, leaving manual follows alone. Returns how many were skipped because of the limit."""
    fav = {a["id"]: a for a in favorites}
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        rows = {r["actor_id"]: r["state"] for r in c.execute("SELECT actor_id,state FROM follows WHERE user_id=?", (uid,))}
        gone = [a for a, s in rows.items() if s != "manual" and a not in fav]
        c.executemany("DELETE FROM follows WHERE user_id=? AND actor_id=?", [(uid, a) for a in gone])
        # Names may have changed on Eventernote; update them too
        c.executemany("UPDATE follows SET name=?, state=CASE state WHEN 'hidden' THEN 'hidden' ELSE 'en' END "
                      "WHERE user_id=? AND actor_id=?", [(fav[a]["name"], uid, a) for a in rows if a in fav])
        new = [a for a in favorites if a["id"] not in rows]
        room = max(0, limit - sum(1 for a, s in rows.items() if s != "hidden" and a not in gone))
        c.executemany("INSERT INTO follows(user_id,actor_id,name,state) VALUES(?,?,?,'en')",
                      [(uid, a["id"], a["name"]) for a in new[:room]])
        return len(new[room:])


def set_en_user(uid, en_user):
    with db() as c:
        c.execute("UPDATE users SET en_user=? WHERE id=?", (en_user, uid))


# ---- Google accounts ----

def google_user(sub):
    with db() as c:
        row = c.execute("SELECT id FROM users WHERE google_sub=?", (sub,)).fetchone()
    return row["id"] if row else None


def link_google(uid, sub, email):
    """Raises IntegrityError if another account already uses this Google account."""
    with db() as c:
        c.execute("UPDATE users SET google_sub=?,google_email=? WHERE id=?", (sub, email, uid))


def set_google_email(uid, email):
    with db() as c:
        c.execute("UPDATE users SET google_email=? WHERE id=?", (email, uid))


def unlink_google(uid):
    """Only accounts with a password may unlink, or they could never log in again."""
    with db() as c:
        return c.execute("UPDATE users SET google_sub=NULL,google_email='' WHERE id=? AND pw IS NOT NULL",
                         (uid,)).rowcount == 1


def google_signup(sub, email, guest_id=None):
    """Create an account for a new Google user, upgrading this browser's guest in place if there is one.

    The username comes from the email address and gets a number if it is taken. Returns the user id."""
    base = re.sub(r"[^\w-]", "", email.split("@")[0])[:20]
    base = base if len(base) >= 2 and not base.lower().startswith("guest-") else "user"
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        taken = {r[0].lower() for r in c.execute("SELECT name FROM users WHERE name LIKE ?", (base + "%",))}
        name = next(n for n in [base] + [f"{base}-{i}" for i in range(2, 1000)] + [f"{base}-{secrets.token_hex(3)}"]
                    if n.lower() not in taken)
        if guest_id and c.execute("UPDATE users SET name=?,guest=0,google_sub=?,google_email=? WHERE id=? AND guest=1",
                                  (name, sub, email, guest_id)).rowcount:
            return guest_id
        return c.execute("INSERT INTO users(name,google_sub,google_email,seen) VALUES(?,?,?,?)",
                         (name, sub, email, time.time())).lastrowid


# ---- Tickets ----

TICKET_FIELDS = ("event_id", "title", "date", "seat_type", "seat", "price", "currency", "memo")


def tickets(uid):
    with db() as c:
        return [{"id": r["event_id"], **{k: r[k] for k in TICKET_FIELDS[1:]}} for r in c.execute(
            "SELECT * FROM tickets WHERE user_id=? ORDER BY date DESC, event_id DESC", (uid,))]


def save_ticket(uid, t, limit):
    """Insert or update one event's ticket. Returns False if a new record would go over the limit."""
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        exists = c.execute("SELECT 1 FROM tickets WHERE user_id=? AND event_id=?", (uid, t["id"])).fetchone()
        if not exists and c.execute("SELECT count(*) FROM tickets WHERE user_id=?", (uid,)).fetchone()[0] >= limit:
            return False
        c.execute("INSERT OR REPLACE INTO tickets(user_id,event_id,title,date,seat_type,seat,price,currency,memo,updated) "
                  "VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (uid, t["id"], t["title"], t["date"], t["seat_type"], t["seat"], t["price"], t["currency"], t["memo"],
                   time.time()))
        return True


def delete_ticket(uid, event_id):
    with db() as c:
        c.execute("DELETE FROM tickets WHERE user_id=? AND event_id=?", (uid, event_id))


def venues(ids):
    """Cached venue rows by place ID, for the IDs that have one."""
    ids = [i for i in set(ids) if isinstance(i, int)]
    out = {}
    with db() as c:
        for start in range(0, len(ids), 500):  # stay under SQLite's limit on query parameters
            chunk = ids[start:start + 500]
            for r in c.execute(f"SELECT * FROM venues WHERE place_id IN ({','.join('?' * len(chunk))})", chunk):
                out[r["place_id"]] = dict(r)
    return out


def save_venue(place_id, name, info, region, ok):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO venues(place_id,name,pref,address,maps_url,region,fetched_at,ok) "
                  "VALUES(?,?,?,?,?,?,?,?)",
                  (place_id, name, info.get("pref"), info.get("address", ""), info.get("maps_url", ""), region,
                   time.time(), int(ok)))
