"""Password set/change and Google unlinking rules. Run: python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import store  # noqa: E402


class Passwords(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = store.DB, store.DATA
        store.DB, store.DATA = Path(self.tmp.name) / "t.sqlite3", Path(self.tmp.name)
        store.init()

    def tearDown(self):
        store.DB, store.DATA = self.saved
        self.tmp.cleanup()

    def test_google_only_account_sets_a_password_then_unlinks(self):
        uid = store.google_signup("sub-1", "fan@example.com")
        name = store.session_user(store.new_session(uid))["name"]
        self.assertFalse(store.unlink_google(uid))  # no password yet: would lock the account out
        here = store.new_session(uid)
        self.assertTrue(store.set_password(uid, "new-password", "", here))
        self.assertEqual(store.login(name, "new-password"), uid)
        self.assertTrue(store.unlink_google(uid))

    def test_change_needs_the_current_password_and_logs_out_elsewhere(self):
        uid = store.new_guest("")
        store.register(uid, "fan", "old-password")
        here, there = store.new_session(uid), store.new_session(uid)
        self.assertFalse(store.set_password(uid, "new-password", "wrong", here))
        self.assertEqual(store.login("fan", "old-password"), uid)
        self.assertTrue(store.set_password(uid, "new-password", "old-password", here))
        self.assertIsNone(store.login("fan", "old-password"))
        self.assertEqual(store.login("fan", "new-password"), uid)
        self.assertIsNotNone(store.session_user(here))
        self.assertIsNone(store.session_user(there))

    def test_relinking_replaces_the_google_account(self):
        uid = store.google_signup("sub-1", "a@example.com")
        store.link_google(uid, "sub-2", "b@example.com")
        self.assertIsNone(store.google_user("sub-1"))
        self.assertEqual(store.google_user("sub-2"), uid)


    def test_follows_mirror_eventernote_favorites(self):
        uid = store.new_guest("fan")
        with store.db() as c:  # rows left by older versions: followed by hand, and a hidden favorite
            c.execute("INSERT INTO follows(user_id,actor_id,name,state) VALUES(?,?,?,?)", (uid, 9, "manual", "manual"))
            c.execute("INSERT INTO follows(user_id,actor_id,name,state) VALUES(?,?,?,?)", (uid, 2, "B", "hidden"))
        favs = [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}, {"id": 3, "name": "C"}]
        self.assertEqual(store.sync_favorites(uid, favs, 2), 1)  # one cut by the limit
        self.assertEqual([a["id"] for a in store.follows(uid)], [1, 2])
        store.sync_favorites(uid, [{"id": 3, "name": "C2"}], 10)
        self.assertEqual(store.follows(uid), [{"id": 3, "name": "C2", "source": "en"}])


if __name__ == "__main__":
    unittest.main()
