"""帳號、登入狀態、邀請與關注清單（SQLite）。"""
import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from settings import C

DATA = Path(__file__).parent / "data"
DB = DATA / "dd.sqlite3"
SESSION_AGE = 400 * 86400  # 瀏覽器允許的上限；每次開網頁都會重新起算
INVITE_AGE = 7 * 86400
GUEST_AGE = C["accounts"]["guest_days"] * 86400  # 訪客這麼久沒開網頁就刪除
_scrypt_slots = threading.Semaphore(2)  # 每次約 16 MB，避免大量登入吃光記憶體

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
  pw TEXT, admin INTEGER NOT NULL DEFAULT 0, en_user TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS follows(
  user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  actor_id INTEGER NOT NULL, name TEXT NOT NULL,
  -- manual：在本站手動關注；en：來自 Eventernote お気に入り；hidden：お気に入り但在本站取消關注
  state TEXT NOT NULL DEFAULT 'manual', PRIMARY KEY(user_id, actor_id));
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS invites(
  token TEXT PRIMARY KEY, user_id INTEGER REFERENCES users ON DELETE CASCADE, expires REAL NOT NULL);
"""


@contextmanager
def db():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        with con:  # 正常結束時 commit，例外時 rollback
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
    """替舊資料庫補上欄位。訪客功能之前的帳號都是管理員或受邀者。"""
    have = {r["name"] for r in c.execute("PRAGMA table_info(users)")}
    if "guest" not in have:
        c.execute("ALTER TABLE users ADD COLUMN guest INTEGER NOT NULL DEFAULT 0")
        c.execute("ALTER TABLE users ADD COLUMN invited INTEGER NOT NULL DEFAULT 0")
        c.execute("ALTER TABLE users ADD COLUMN seen REAL NOT NULL DEFAULT 0")
        c.execute("UPDATE users SET invited=1")
    # 同步功能之前的清單幾乎都是從お気に入り匯入，當成 en 才能反映之後的移除
    if "state" not in {r["name"] for r in c.execute("PRAGMA table_info(follows)")}:
        c.execute("ALTER TABLE follows ADD COLUMN state TEXT NOT NULL DEFAULT 'manual'")
        c.execute("UPDATE follows SET state='en'")


def init():
    """建立資料表；第一次啟動時把單人版的 config.json 匯入管理員帳號。"""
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
    """訪客也是一筆使用者資料，只是沒有密碼；註冊時就地升級，清單不用搬移。"""
    with db() as c:
        return c.execute("INSERT INTO users(name,guest,seen,en_user) VALUES(?,1,?,?)",
                         ("guest-" + secrets.token_hex(8), time.time(), en_user)).lastrowid


def register(uid, name, password):
    """把訪客升級為帳號；名稱重複時拋出 IntegrityError。"""
    pw = _hash_pw(password)
    with db() as c:
        return c.execute("UPDATE users SET name=?,pw=?,guest=0 WHERE id=? AND guest=1", (name, pw, uid)).rowcount == 1


def login(name, password):
    with db() as c:
        row = c.execute("SELECT id,pw FROM users WHERE name=?", (name,)).fetchone()
    stored = (row and row["pw"]) or _DUMMY  # 帳號不存在也花一樣的時間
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
    """user_id 為 None 是邀請新朋友，否則是替該帳號重設密碼。"""
    token = secrets.token_urlsafe(24)
    with db() as c:
        c.execute("INSERT INTO invites VALUES(?,?,?)", (_digest(token), user_id, time.time() + INVITE_AGE))
    return token


def invite_info(token):
    """回傳 None（無效）或 {'name': 重設對象，新帳號則為 None}。"""
    with db() as c:
        row = c.execute("SELECT u.name FROM invites i LEFT JOIN users u ON u.id=i.user_id WHERE i.token=? AND i.expires>?",
                        (_digest(token), time.time())).fetchone()
    return {"name": row["name"]} if row else None


def use_invite(token, name, password, guest_id=None):
    """guest_id 是目前瀏覽器的訪客身分，建立帳號時會沿用其清單。

    回傳使用者 id；邀請無效回傳 None；名稱重複拋出 IntegrityError，且邀請不會被消耗。"""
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
    """手動關注；之前取消過的お気に入り會恢復成 en。超過上限回傳 False。"""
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
    """お気に入り改為隱藏，下次同步才不會又加回來。"""
    with db() as c:
        c.execute("UPDATE follows SET state='hidden' WHERE user_id=? AND actor_id=? AND state='en'", (uid, actor_id))
        c.execute("DELETE FROM follows WHERE user_id=? AND actor_id=? AND state='manual'", (uid, actor_id))


def sync_favorites(uid, favorites, limit):
    """讓關注清單跟上 Eventernote お気に入り，手動關注的不動。回傳因上限而沒加入的人數。"""
    fav = {a["id"]: a for a in favorites}
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        rows = {r["actor_id"]: r["state"] for r in c.execute("SELECT actor_id,state FROM follows WHERE user_id=?", (uid,))}
        gone = [a for a, s in rows.items() if s != "manual" and a not in fav]
        c.executemany("DELETE FROM follows WHERE user_id=? AND actor_id=?", [(uid, a) for a in gone])
        # 名稱可能在 Eventernote 改過，一併更新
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
