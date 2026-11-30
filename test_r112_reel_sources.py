"""R112 fail-closed Reel source recovery and diagnostics tests — offline only."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from editorial_config import FEEDS
from news_collector import collect_news
from news_quality import select_usable
from r112_reel_sources import REEL_EXTRA_FEEDS
from reel_news_fetch import fetch_reel_article
from test_news_quality import GOOD_SUMMARY, article


class ReelSourceRecoveryTests(unittest.TestCase):
    def test_vetted_supplemental_feeds_do_not_change_carousels(self):
        expected = {
            "TechCrunch Latest", "CNBC Technology", "BBC Economy"
        }
        self.assertEqual(set(REEL_EXTRA_FEEDS), expected)
        self.assertTrue(expected.isdisjoint(FEEDS))
        for name, (feed, category) in REEL_EXTRA_FEEDS.items():
            self.assertTrue(feed.startswith("https://"))
            self.assertIn(category, ("AI", "Technology", "Crypto", "Markets"))
        self.assertEqual(len(FEEDS), 6)

    def test_failed_extraction_is_skipped_and_source_diagnostics_recorded(self):
        titles = (
            "Apple launches upgraded smartphone platform",
            "Bitcoin exchange publishes custody review",
            "Nvidia announces new computing architecture",
            "Microsoft introduces enterprise security tools",
            "Federal Reserve releases updated interest outlook",
            "Ethereum foundation discusses validator upgrade",
            "Amazon unveils new robotics system",
            "Tesla releases charging network update",
        )
        items = [article(title, ["Technology", "Crypto", "AI", "Technology",
                                 "Markets", "Crypto", "AI", "Technology"][i], i+1)
                 for i, title in enumerate(titles)]
        def extract(url):
            return "" if url.endswith("story-1") else GOOD_SUMMARY
        diagnostics = {}
        result = select_usable(
            items, lambda x: x["category"], extract,
            lambda text, headline: text, story_guard=lambda s, chosen: True,
            publication_kind="reel", diagnostics=diagnostics,
        )
        self.assertEqual(len(result), 7)
        self.assertNotIn("story-1", [x["url"].split("/")[-1] for x in result])
        self.assertEqual(diagnostics["selected_count"], 7)
        self.assertGreaterEqual(
            diagnostics["rejected_by_reason"].get("publisher_article_unavailable", 0), 1)

    def test_four_articles_still_refuse_publication_with_explanation(self):
        items = [article(title, "Technology", i) for i, title in enumerate((
            "Apple launches smartphone update",
            "Google introduces search feature",
            "Microsoft expands enterprise tools",
            "Amazon announces delivery robots",
        ), 1)]
        diagnostics = {}
        with self.assertRaisesRegex(RuntimeError, "incomplete reel"):
            select_usable(items, lambda x: x["category"],
                          lambda url: GOOD_SUMMARY,
                          lambda text, headline: GOOD_SUMMARY,
                          publication_kind="reel", diagnostics=diagnostics)
        self.assertEqual(diagnostics["selected_count"], 4)
        self.assertEqual(diagnostics["candidate_count"], 4)

    def test_diagnostics_are_saved_even_when_selection_fails(self):
        date = format_datetime(datetime.now(timezone.utc)-timedelta(hours=42))
        xml = (
            "<rss><channel><item><title>Bitcoin protocol testing update</title>"
            "<link>https://techcrunch.com/2026/11/29/testing/</link>"
            f"<pubDate>{date}</pubDate></item></channel></rss>"
        ).encode()
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *exc):
                return False
            def read(self):
                return xml

        with tempfile.TemporaryDirectory() as folder, \
             patch("news_collector.FEEDS", {"AI": "https://techcrunch.com/feed/"}), \
             patch("news_collector.urllib.request.urlopen", return_value=Response()), \
             patch("news_collector.published_article_urls", return_value=set()), \
             patch("news_collector.score_article", return_value=15), \
             patch("news_collector.select_usable",
                   side_effect=RuntimeError("Only 4 fresh articles; incomplete reel")):
            dest = Path(folder) / "review" / "selection.json"
            with self.assertRaisesRegex(RuntimeError, "incomplete reel"):
                collect_news(history_path=Path("does-not-exist.json"),
                             story_guard=lambda s, chosen: True,
                             max_age_hours=48, diagnostics_path=dest)
            data = json.loads(dest.read_text())
            self.assertEqual(data["status"], "blocked")
            self.assertEqual(data["source_age_hours"], 48)
            self.assertEqual(data["raw_articles"], 1)
            self.assertEqual(data["eligible_count"], 1)
            self.assertEqual(data["publication_kind"], "reel")
            self.assertEqual(data["failure_type"], "RuntimeError")

    def test_reject_untrusted_or_expired_source_policy(self):
        for age in (0, 49):
            with self.assertRaises(ValueError):
                collect_news(max_age_hours=age)
        with self.assertRaisesRegex(ValueError, "approved publisher"):
            collect_news(extra_feeds={
                "Untrusted": ("https://random-mirror.example/rss", "AI")
            })
        with self.assertRaisesRegex(ValueError, "Invalid supplemental publisher feed"):
            collect_news(extra_feeds={
                "AI": ("https://techcrunch.com/feed/", "AI")
            })

    def test_http_403_does_not_fetch_mirrors_or_fake_article_text(self):
        def blocked(request, timeout):
            raise HTTPError(request.full_url, 403, "Forbidden", {}, None)
        self.assertEqual(fetch_reel_article(
            "https://www.cnbc.com/news/blocked.html", opener=blocked), "")


if __name__ == "__main__":
    unittest.main()
