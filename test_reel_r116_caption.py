"""R117 no-publish Reel caption tests (including R116 source safeguards)."""
import unittest
from reel_r116_caption import (
    DISCLAIMER, MAX_INSTAGRAM_CAPTION, format_reel_caption,
)
from test_reel_daily_release_policy import fixtures


DATE = "2026-12-08"


class ReelCaptionTests(unittest.TestCase):
    def setUp(self):
        self.qa, self.review, self.sources = fixtures()
        self.stories = self.review["stories"]
        self.urls = [story["source_url"] for story in self.stories]

    def render(self):
        return format_reel_caption(
            self.stories, self.urls, toronto_date=DATE
        )

    def test_named_entity_hook_and_top_three_exact_screened_headlines(self):
        caption = self.render()
        self.assertTrue(caption.startswith(
            "⚡ OpenAI & Meta — 7 stories in 90 seconds"
        ))
        self.assertIn("Dec 8 · AI, tech, crypto & markets", caption)
        for i, story in enumerate(self.stories[:3], 1):
            self.assertIn(f"{i}. {story['headline']}", caption)
        self.assertIn("+ 4 more stories in the Reel.", caption)
        self.assertIn("Which story should we explain next?", caption)
        self.assertIn("Follow @marketrevampdaily", caption)
        self.assertNotIn("guaranteed", caption.lower())
        self.assertNotIn("shocking", caption.lower())

    def test_every_source_and_disclaimer_retained(self):
        caption = self.render()
        self.assertIn(DISCLAIMER, caption)
        self.assertLessEqual(len(caption), MAX_INSTAGRAM_CAPTION)
        self.assertEqual(caption.count("https://"), 7)
        for i, url in enumerate(self.urls, 1):
            self.assertIn(f"{i}. {url}", caption)

    def test_specific_hashtags_are_headline_grounded_and_no_more_than_five(self):
        caption = self.render()
        tags = caption.splitlines()[-1].split()
        self.assertEqual(
            tags,
            ["#MarketRevamp", "#Bitcoin", "#OpenAI", "#AINews", "#TechNews"],
        )
        self.assertLessEqual(len(tags), 5)
        self.assertEqual(len(tags), len(set(tags)))
        self.stories[2]["headline"] = "Wallet developers outline security roadmap"
        self.stories[6]["headline"] = "Chip maker reports stronger revenue"
        caption = self.render()
        self.assertNotIn("#Bitcoin", caption)
        self.assertNotIn("#Nvidia", caption)

    def test_subject_hook_never_invents_named_entities(self):
        for i, story in enumerate(self.stories):
            story["headline"] = (
                f"Publishers report original software sector development {i+1}"
            )
        caption = self.render()
        self.assertTrue(caption.startswith("⚡ AI & technology —"))
        self.assertNotIn("OpenAI", caption)
        self.assertNotIn("Bitcoin", caption)
        self.assertIn("1. Publishers report original software", caption)

    def test_hashtags_reflect_actual_categories_only(self):
        for story in self.stories:
            if story["category"] == "Markets":
                story["category"] = "Technology"
        caption = self.render()
        self.assertNotIn("#MarketNews", caption)
        self.assertNotIn("markets: source-linked", caption)

    def test_long_urls_fallback_without_dropping_reporting(self):
        urls = [
            f"https://techcrunch.com/{i}/" + "a" * 240
            for i in range(7)
        ]
        caption = format_reel_caption(
            self.stories, urls, toronto_date=DATE
        )
        self.assertLessEqual(len(caption), MAX_INSTAGRAM_CAPTION)
        self.assertIn(self.stories[0]["headline"], caption)
        self.assertIn(DISCLAIMER, caption)
        for url in urls:
            self.assertIn(url, caption)
        self.assertEqual(caption.count("https://"), 7)

    def test_unfittable_sources_are_blocked_not_abridged(self):
        urls = [
            f"https://techcrunch.com/{i}/" + "x" * 400
            for i in range(7)
        ]
        with self.assertRaisesRegex(ValueError, "exceed Instagram"):
            format_reel_caption(self.stories, urls, toronto_date=DATE)

    def test_malformed_links_or_repeated_sources_are_blocked(self):
        with self.assertRaisesRegex(ValueError, "distinct"):
            format_reel_caption(
                self.stories, [self.urls[0]] * 7, toronto_date=DATE
            )
        unsafe = list(self.urls)
        unsafe[0] = "http://techcrunch.com/story"
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            format_reel_caption(self.stories, unsafe, toronto_date=DATE)
        unsafe[0] = "https://user:secret@techcrunch.com/story"
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            format_reel_caption(self.stories, unsafe, toronto_date=DATE)
        with self.assertRaisesRegex(ValueError, "Seven screened"):
            format_reel_caption(
                self.stories[:6], self.urls[:6], toronto_date=DATE
            )

    def test_invalid_dates_and_unapproved_topics_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "Invalid Toronto"):
            format_reel_caption(
                self.stories, self.urls, toronto_date="2026-02-31"
            )
        with self.assertRaisesRegex(ValueError, "Invalid Toronto"):
            format_reel_caption(
                self.stories, self.urls, toronto_date="Dec 8"
            )
        self.stories[0]["category"] = "Unverified"
        with self.assertRaisesRegex(ValueError, "Missing or invalid"):
            self.render()

    def test_long_publisher_headlines_remain_exact_or_rejected(self):
        self.stories[0]["headline"] = "New report " + "developments " * 12
        caption = self.render()
        self.assertIn(self.stories[0]["headline"].strip(), caption)
        self.stories[0]["headline"] = "A" * 181
        with self.assertRaisesRegex(ValueError, "Missing or invalid"):
            self.render()


if __name__ == "__main__":
    unittest.main()
