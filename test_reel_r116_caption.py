"""Offline R116 source-grounded Reel caption tests; no publishing."""
import unittest
from reel_r116_caption import (
    DISCLAIMER, MAX_INSTAGRAM_CAPTION, format_reel_caption,
)
from test_reel_daily_release_policy import fixtures


class ReelCaptionTests(unittest.TestCase):
    def setUp(self):
        self.qa, self.review, self.sources = fixtures()
        self.stories = self.review["stories"]
        self.urls = [story["source_url"] for story in self.stories]

    def test_readable_hook_cta_five_relevant_hashtags_and_every_source(self):
        caption = format_reel_caption(self.stories, self.urls)
        self.assertTrue(
            caption.startswith("⚡ " + self.stories[0]["headline"])
        )
        self.assertIn("in under 90 seconds", caption)
        self.assertIn("Which story should we explain next?", caption)
        self.assertIn("Follow @marketrevampdaily", caption)
        self.assertIn("not independently fact-checked", caption)
        self.assertIn("not investment advice", caption)
        self.assertLessEqual(len(caption), MAX_INSTAGRAM_CAPTION)
        self.assertEqual(caption.count("https://"), 7)
        self.assertEqual(
            caption.splitlines()[-1].split(),
            ["#MarketRevamp", "#AINews", "#TechNews", "#CryptoNews", "#MarketNews"],
        )
        for i, url in enumerate(self.urls, 1):
            self.assertIn(f"{i}. {url}", caption)

    def test_hashtags_reflect_only_categories_in_screened_stories(self):
        for story in self.stories:
            if story["category"] == "Markets":
                story["category"] = "Technology"
        caption = format_reel_caption(self.stories, self.urls)
        self.assertNotIn("#MarketNews", caption)
        self.assertEqual(
            caption.splitlines()[-1].split(),
            ["#MarketRevamp", "#AINews", "#TechNews", "#CryptoNews"],
        )
        self.assertNotIn("markets", caption.split("Sources (original reporting)")[0])

    def test_very_long_sources_trigger_compact_fallback_without_omitting_links(self):
        urls = [f"https://techcrunch.com/{i}/" + "a" * 240
                for i in range(7)]
        caption = format_reel_caption(self.stories, urls)
        self.assertLessEqual(len(caption), MAX_INSTAGRAM_CAPTION)
        self.assertTrue(caption.startswith("⚡ " + self.stories[0]["headline"]))
        self.assertIn(DISCLAIMER, caption)
        for url in urls:
            self.assertIn(url, caption)
        self.assertEqual(caption.count("https://"), 7)

    def test_unfittable_sources_rejected_not_silently_truncated(self):
        urls = [f"https://techcrunch.com/{i}/" + "x" * 400
                for i in range(7)]
        with self.assertRaisesRegex(ValueError, "exceed Instagram caption"):
            format_reel_caption(self.stories, urls)

    def test_unsafe_or_duplicate_sources_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "distinct"):
            format_reel_caption(self.stories, [self.urls[0]] * 7)
        unsafe = list(self.urls)
        unsafe[0] = "http://techcrunch.com/story"
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            format_reel_caption(self.stories, unsafe)
        with self.assertRaisesRegex(ValueError, "Seven screened"):
            format_reel_caption(self.stories[:6], self.urls[:6])

    def test_no_fabricated_headline_or_source_rewrites(self):
        self.stories[0]["headline"] = "Company announces a planned test"
        caption = format_reel_caption(self.stories, self.urls)
        self.assertIn("Company announces a planned test", caption)
        self.assertNotIn("guaranteed", caption.lower())
        self.assertNotIn("breaking", caption.lower())
        self.assertNotIn("shocking", caption.lower())


if __name__ == "__main__":
    unittest.main()
