"""Region rules, venue page parsing and the background venue fetcher. Run: python -m unittest discover tests"""
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import eventernote as en  # noqa: E402
import store  # noqa: E402
import venues  # noqa: E402
from regions import REGIONS, detect_region, parse_place, pref_region  # noqa: E402

PLACE = """<ul class="breadcrumb"><li><a href="/places/prefecture/{pref}">x</a></li></ul>
<table><tr>
  <td class="span2">所在地</td>
  <td><a href="http://maps.google.com/maps?q=x&amp;y=1">{address}</a></td>
</tr><tr><td>電話番号</td><td>0</td></tr></table>"""


class Regions(unittest.TestCase):
    def test_prefecture_codes(self):
        self.assertEqual(pref_region(13), "kanto")
        self.assertEqual(pref_region(27), "kansai")
        self.assertEqual(pref_region(23), "tokai")
        self.assertEqual(pref_region(24), "tokai")    # Mie counts as Tokai
        self.assertEqual(pref_region(47), "kyushu")   # Okinawa
        self.assertEqual(pref_region(1), "japan_other")
        self.assertEqual(pref_region(34), "japan_other")
        self.assertIsNone(pref_region(90))
        self.assertIsNone(pref_region(None))

    def test_cached_venue_wins(self):
        self.assertEqual(detect_region("大阪公演", "某ホール", {"pref": 13, "address": ""}), "kanto")
        self.assertEqual(detect_region("", "x", {"pref": None, "address": "〒100 京都府京都市"}), "kansai")

    def test_taiwan_without_the_word_taiwan(self):
        venue = {"pref": 90, "address": "新北市新莊區新北大道四段3號8樓"}
        self.assertEqual(detect_region("Live", "Zepp New Taipei", venue), "taiwan")
        self.assertEqual(detect_region("", "Legacy", {"pref": 90, "address": "臺北市中正區"}), "taiwan")

    def test_overseas(self):
        self.assertEqual(detect_region("", "YES24 LIVE HALL", {"pref": 90, "address": "서울 광진구"}), "overseas")
        self.assertEqual(detect_region("香港公演", "某会場"), "overseas")

    def test_taito_ward_is_tokyo(self):
        self.assertEqual(detect_region("", "x", {"pref": None, "address": "東京都台東区浅草"}), "kanto")
        self.assertEqual(detect_region("", "台東区民会館"), "other")
        self.assertEqual(detect_region("", "x", {"pref": None, "address": "臺東縣臺東市"}), "taiwan")

    def test_tokyo_is_not_kyoto(self):
        self.assertEqual(detect_region("東京都内某所", "東京都内某所"), "kanto")

    def test_online(self):
        self.assertEqual(detect_region("Live", "オンライン"), "online")
        self.assertEqual(detect_region("YouTube Live", ""), "online")
        # A hall show that is also streamed stays at the hall
        self.assertEqual(detect_region("Live（配信あり）", "日本武道館", {"pref": 13, "address": "東京都"}), "kanto")

    def test_fallback_and_other(self):
        self.assertEqual(detect_region("", "Zepp Osaka Bayside"), "kansai")
        self.assertEqual(detect_region("", "某所"), "other")
        self.assertTrue(set(REGIONS) >= {"kanto", "other"})

    def test_parse_place(self):
        info = parse_place(PLACE.format(pref=13, address="〒102 東京都千代田区"), en._text)
        self.assertEqual(info, {"pref": 13, "address": "〒102 東京都千代田区", "maps_url": "http://maps.google.com/maps?q=x&y=1"})
        self.assertEqual(parse_place("<p>nothing</p>", en._text), {"pref": None, "address": "", "maps_url": ""})

    def test_event_list_keeps_place_id(self):
        page = ('<div class="gb_event_list"><li class="clearfix"><p class="day0">2027-01-10</p>'
                '<h4><a href="/events/5">T</a></h4><a href="/places/3">日本武道館</a></li>')
        (e,) = en.parse_events(page)
        self.assertEqual((e["placeId"], e["place"]), (3, "日本武道館"))


class Fetcher(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db, store.DB = store.DB, Path(self.tmp.name) / "t.sqlite3"
        self.data, store.DATA = store.DATA, Path(self.tmp.name)
        store.init()
        self.fetch = en.fetch
        venues._queue.clear()

    def tearDown(self):
        en.fetch, store.DB, store.DATA = self.fetch, self.db, self.data
        self.tmp.cleanup()

    def test_annotate_queues_unknown_and_tags(self):
        result = {"events": [{"title": "t", "place": "Zepp New Taipei", "placeId": 12887},
                             {"title": "t", "place": "", "placeId": None}]}
        venues.annotate(result)
        self.assertEqual(venues._queue, {12887: "Zepp New Taipei"})
        self.assertEqual([e["region"] for e in result["events"]], ["taiwan", "other"])

    def test_fetch_saves_and_failures_do_not_raise(self):
        en.fetch = lambda path, who, **kw: (PLACE.format(pref=90, address="新北市新莊區"), time.time(), False)
        venues._fetch_one(12887, "Zepp New Taipei")
        row = store.venues([12887])[12887]
        self.assertEqual((row["pref"], row["region"], row["ok"]), (90, "taiwan", 1))

        def missing(path, who, **kw):
            raise en.FetchError("page_not_found", 404)
        en.fetch = missing
        venues._fetch_one(1, "某所")
        self.assertEqual(store.venues([1])[1]["ok"], 1)

        def broken(path, who, **kw):
            raise en.FetchError("upstream_error", http=500)
        en.fetch = broken
        venues._fetch_one(2, "x")
        row = store.venues([2])[2]
        self.assertEqual(row["ok"], 0)
        self.assertFalse(venues._wanted(row))  # not again until retry_days pass

        def paused(path, who, **kw):
            raise en.FetchError("upstream_paused", 503, 30)
        en.fetch = paused
        with self.assertRaises(en.FetchError):  # the worker waits and keeps the venue queued
            venues._fetch_one(3, "y")
        self.assertNotIn(3, store.venues([3]))


    def test_venue_details_never_fetch_and_queue_unknown(self):
        en.fetch = lambda *a, **kw: self.fail("details() must not ask Eventernote")
        self.assertEqual(venues.details(5, "某ホール"), {"id": 5, "address": "", "mapsUrl": "", "known": False})
        self.assertIn(5, venues._queue)
        store.save_venue(6, "x", {"pref": 13, "address": "東京都", "maps_url": "http://maps.google.com/maps?q=x"}, "kanto", True)
        self.assertEqual(venues.details(6, "x")["address"], "東京都")


class HistoryEvent(unittest.TestCase):
    def test_full_lineup_from_history_pages(self):
        saved = en._history
        event = {"id": 9, "title": "T", "date": "2026-05-01", "open": None, "start": "18:00", "end": None, "place": "P",
                 "placeId": 1, "image": "", "count": 3, "actors": [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]}
        en._history = lambda user, who: ({9: event}, 0, False, False)
        try:
            self.assertEqual(en.history_event("u", None, 9)["actors"], event["actors"])
            self.assertEqual(en.user_history("u", None, [1])["events"][0]["actors"], [{"id": 1, "name": "A"}])
            with self.assertRaises(en.FetchError):
                en.history_event("u", None, 10)
        finally:
            en._history = saved


if __name__ == "__main__":
    unittest.main()
