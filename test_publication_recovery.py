import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from publication_recovery import decision

class RecoveryTests(unittest.TestCase):
    def test_recovery(self):
        for month in (1, 7):
            now = datetime(2026, month, 14, 20, tzinfo=ZoneInfo("America/Toronto"))
            date = now.date().isoformat()
            for kind in ("reel", "carousel"):
                self.assertEqual(decision({}, kind, now), "recover")
                e = dict(toronto_date=date, media_kind=kind, status="published",
                         instagram_media_id="123", instagram_readback_verified=True)
                self.assertEqual(decision({"a": e}, kind, now), "skip")
                self.assertEqual(decision({"a": e, "b": e}, kind, now), "blocked")
                self.assertEqual(decision({"a": dict(e, status="pending")}, kind, now), "blocked")
                self.assertEqual(decision({"a": dict(e, status="failed", publish_attempted_at=1)}, kind, now), "blocked")
                self.assertEqual(decision({"a": dict(e, status="failed")}, kind, now), "recover")
                self.assertEqual(decision({"a": dict(e, toronto_date="2025-01-01")}, kind, now), "recover")
                self.assertEqual(decision(None, kind, now), "blocked")
                self.assertEqual(decision({}, kind, now.replace(hour=23)), "skip")
        weekend = datetime(2026, 11, 22, 20, tzinfo=ZoneInfo("America/Toronto"))
        self.assertEqual(decision({}, "carousel", weekend), "skip")
        self.assertEqual(decision({}, "reel", weekend), "recover")

    def test_exact_persistence_marker(self):
        now = datetime(2026, 11, 27, 20, tzinfo=ZoneInfo("America/Toronto"))
        marker = {"status": "test", "note": "GitHub history persistence verified"}
        for kind in ("reel", "carousel"):
            self.assertEqual(decision({"persistence-test": marker}, kind, now), "recover")
            self.assertEqual(decision({"unknown": marker}, kind, now), "blocked")
            self.assertEqual(decision({"persistence-test": dict(marker, instagram_media_id="123")}, kind, now), "blocked")
            pending = dict(status="pending", toronto_date="2026-11-27", media_kind=kind)
            self.assertEqual(decision({"persistence-test": marker, "p": pending}, kind, now), "blocked")
            published = dict(pending, status="published", instagram_media_id="123", instagram_readback_verified=True)
            self.assertEqual(decision({"persistence-test": marker, "p": published}, kind, now), "skip")

    def test_daytime_recovery_window(self):
        now = datetime(2026, 12, 3, 12, tzinfo=ZoneInfo("America/Toronto"))
        for kind in ("reel", "carousel"):
            self.assertEqual(decision({}, kind, now), "recover")
            self.assertEqual(decision({}, kind, now.replace(hour=11)), "skip")
            self.assertEqual(decision({}, kind, now.replace(hour=23)), "skip")
            pending = dict(status="pending", toronto_date="2026-12-03", media_kind=kind)
            self.assertEqual(decision({"p": pending}, kind, now), "blocked")
