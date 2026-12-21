"""Offline tests for fail-closed Instagram media inventory."""
import unittest
from datetime import date

from r121_instagram_inventory import InventoryInconclusive, inventory


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.events = []

    def page(self, items, paging=None):
        return {"data": items, "paging": paging or {}}

    def older(self, id="18170661676526295"):
        return {"id": id, "media_type": "VIDEO",
                "timestamp": "2026-12-11T00:15:00+00:00"}

    def newer(self):
        return {"id": "999999999999991", "media_type": "VIDEO",
                "timestamp": "2026-12-12T22:04:00+00:00"}

    def call(self, pages):
        def api(method, endpoint, token, params):
            self.events.append((method, endpoint, params))
            self.assertEqual(method, "GET")
            self.assertEqual(endpoint, "me/media")
            return pages[len(self.events)-1]
        return inventory(api, "fake-never-real-token", since=date(2026, 12, 11))

    def test_verified_older_media_and_no_recent_media(self):
        found = self.call([self.page([self.older()])])
        self.assertEqual(found, [])
        self.assertEqual(len(self.events), 1)

    def test_any_recent_media_requires_manual_review(self):
        found = self.call([self.page([self.newer(), self.older()])])
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][1], "2026-12-12")

    def test_pagination_requires_cursor_and_finds_old_post(self):
        pages = [
            self.page([self.newer()], {"next": "https://graph.instagram.com/next",
                                      "cursors": {"after": "opaque"}}),
            self.page([self.older()]),
        ]
        found = self.call(pages)
        self.assertEqual(len(found), 1)
        self.assertEqual(self.events[1][2]["after"], "opaque")

    def test_unbounded_or_incomplete_history_blocks(self):
        with self.assertRaisesRegex(InventoryInconclusive, "pre-cutoff"):
            self.call([self.page([])])
        self.events.clear()
        with self.assertRaisesRegex(InventoryInconclusive, "cursor"):
            self.call([self.page([self.newer()], {"next": "url"})])

    def test_missing_timestamp_or_duplicated_media_blocks(self):
        for items in (
            [{"id": "123", "media_type": "VIDEO"}],
            [self.older(), self.older()],
            [{"id": "123", "timestamp": "not-a-date"}],
        ):
            self.events.clear()
            with self.assertRaises(InventoryInconclusive):
                self.call([self.page(items)])

    def test_never_calls_post_or_writes_history(self):
        self.call([self.page([self.older()])])
        self.assertEqual([e[0] for e in self.events], ["GET"])


if __name__ == "__main__":
    unittest.main()
