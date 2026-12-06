"""Cross-revision R72 generator -> R84 policy compatibility tests.

Runs only when the pinned immutable Reel renderer is checked out into
reviewed/ by the credentialless CI workflow. No API calls or real posting.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reel_daily_release_policy import validate_draft
from reel_r114_attribution import spoken_text

sys.path.insert(1, str(Path(__file__).resolve().parent / "reviewed"))
from reel_r72_review import prepare_stories
from test_r72_news_review import NOW, package


class R114PinnedRendererCompatibilityTests(unittest.TestCase):
    def test_original_pinned_spoken_normalization_matches_release_policy(self):
        from reel_script import clean_text
        for title in (
            "OpenAI and Anthropic join Nasdaq and S&P 500 with BTC",
            "Nvidia’s breakthrough — what comes next?",
            "**Meta**: A new [AI](https://example.com) rule",
        ):
            self.assertEqual(spoken_text(title), clean_text(title))

    def test_seven_real_r72_story_shapes_pass_r84_policy(self):
        sources = package()
        stories = prepare_stories(sources, set(), now=NOW)
        self.assertEqual(len(stories), 7)
        self.assertTrue(all(not s["narration_text"].startswith("According to ")
                            for s in stories))
        # Use R84's existing synthetic video_info mock. Only pure
        # validation runs; no ffprobe/renderer/network/Cloudinary/Instagram.
        from test_reel_daily_release_policy import fixtures
        qa, review, _ = fixtures()
        qa["toronto_date"] = NOW.date().isoformat()
        qa["source_links"] = [s["source_url"] for s in stories]
        review["toronto_date"] = NOW.date().isoformat()
        review["stories"] = stories
        self.assertGreaterEqual(sum(len(s["narration_text"].split())
                                    for s in stories), 95)
        self.assertLessEqual(sum(len(s["narration_text"].split())
                                 for s in stories), 185)
        with tempfile.TemporaryDirectory() as root:
            video = Path(root) / "test.mp4"
            video.write_bytes(b"synthetic-r114-offline-validation" * 150)
            with patch("reel_r46_launch_gate.video_info", return_value={
                "duration_seconds": 84, "width": 1080, "height": 1920,
            }):
                metadata, eligible = validate_draft(
                    qa, review, sources, video, {}, now=NOW)
                self.assertEqual(len(eligible), 7)
                self.assertTrue(all(s["source_url"] in metadata["caption"]
                                    for s in eligible))
                review["stories"][0]["narration_text"] += " A fabricated statistic."
                from reel_r46_launch_gate import ReleaseBlocked
                with self.assertRaisesRegex(ReleaseBlocked, "unsourced"):
                    validate_draft(qa, review, sources, video, {}, now=NOW)


if __name__ == "__main__":
    unittest.main()
