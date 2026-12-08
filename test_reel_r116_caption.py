"""R118 no-publish tests for seven full headlines immediately before sources."""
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

    def render(self, urls=None):
        return format_reel_caption(
            self.stories, urls or self.urls, toronto_date=DATE
        )

    def test_all_seven_exact_headlines_are_immediately_above_source_links(self):
        caption = self.render()
        self.assertTrue(caption.startswith(
            "⚡ OpenAI & Meta — 7 stories in 90 seconds"
        ))
        self.assertIn("Dec 8 · AI · technology · crypto · markets", caption)
        headline_block = "\n".join(
            f"{i}. {story['headline']}"
            for i, story in enumerate(self.stories, 1)
        )
        source_block = "\n".join(
            f"{i}. {url}" for i, url in enumerate(self.urls, 1)
        )
        self.assertIn(
            f"📰 Today's 7 headlines:\n{headline_block}\n\n"
            f"Sources (same order):\n{source_block}",
            caption,
        )
        self.assertNotIn("+ 4 more stories", caption)
        self.assertEqual(caption.count("https://"), 7)
        self.assertIn("Which story should we explain next?", caption)
        self.assertIn("Follow @marketrevampdaily", caption)
        self.assertIn(DISCLAIMER, caption)
        self.assertLessEqual(len(caption), MAX_INSTAGRAM_CAPTION)

    def test_source_numerals_and_headlines_stay_aligned(self):
        caption = self.render()
        titles_section = caption.split(
            "📰 Today's 7 headlines:\n", 1
        )[1].split("\n\nSources (same order):", 1)[0]
        self.assertEqual(
            titles_section.splitlines(),
            [
                f"{i}. {story['headline']}"
                for i, story in enumerate(self.stories, 1)
            ],
        )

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

    def test_subject_hook_does_not_invent_entities(self):
        for i, story in enumerate(self.stories):
            story["headline"] = (
                f"Publishers report software sector development {i+1}"
            )
        caption = self.render()
        self.assertTrue(caption.startswith("⚡ AI & technology —"))
        self.assertNotIn("OpenAI", caption)
        self.assertNotIn("Bitcoin", caption)
        for i, story in enumerate(self.stories, 1):
            self.assertIn(f"{i}. {story['headline']}", caption)

    def test_category_hashtags_are_grounded(self):
        for story in self.stories:
            if story["category"] == "Markets":
                story["category"] = "Technology"
        caption = self.render()
        self.assertNotIn("#MarketNews", caption)
        self.assertNotIn("markets · source", caption)

    def test_long_urls_trim_optional_copy_but_keep_every_title_and_link(self):
        urls = [
            f"https://techcrunch.com/{i}/" + "a" * 130
            for i in range(7)
        ]
        caption = self.render(urls)
        self.assertLessEqual(len(caption), MAX_INSTAGRAM_CAPTION)
        self.assertIn(DISCLAIMER, caption)
        for i, (headline, url) in enumerate(zip(self.stories, urls), 1):
            self.assertIn(f"{i}. {headline['headline']}", caption)
            self.assertIn(f"{i}. {url}", caption)
        self.assertEqual(caption.count("https://"), 7)
        self.assertLess(
            caption.index("7. " + self.stories[6]["headline"]),
            caption.index("Sources (same order):"),
        )

    def test_cannot_omit_headlines_or_urls_when_limit_exceeded(self):
        urls = [
            f"https://techcrunch.com/{i}/" + "x" * 400
            for i in range(7)
        ]
        with self.assertRaisesRegex(
                ValueError, "Seven complete headlines"):
            self.render(urls)
        self.stories[0]["headline"] = "B" * 180
        with self.assertRaisesRegex(
                ValueError, "Seven complete headlines"):
            self.render(urls)

    def test_malformed_or_repeated_sources_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.render([self.urls[0]] * 7)
        unsafe = list(self.urls)
        unsafe[0] = "http://techcrunch.com/story"
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            self.render(unsafe)
        unsafe[0] = "https://user:secret@techcrunch.com/story"
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            self.render(unsafe)
        with self.assertRaisesRegex(ValueError, "Seven screened"):
            format_reel_caption(
                self.stories[:6], self.urls[:6], toronto_date=DATE
            )

    def test_invalid_dates_and_unreviewed_topics_fail_closed(self):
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

    def test_full_source_headlines_never_truncated(self):
        self.stories[0]["headline"] = "New report " + "developments " * 12
        caption = self.render()
        self.assertIn("1. " + self.stories[0]["headline"].strip(), caption)
        self.stories[0]["headline"] = "A" * 181
        with self.assertRaisesRegex(ValueError, "Missing or invalid"):
            self.render()


if __name__ == "__main__":
    unittest.main()
