"""Cross-revision R72 generator -> R84 release compatibility (offline only).

The pinned renderer and production publisher intentionally have different
Python dependencies. Generate fixture stories in a separate pinned checkout
process to avoid importing the wrong shared editorial module. No network,
Cloudinary, Instagram, production credentials or publication.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reel_daily_release_policy import validate_draft
from reel_r114_attribution import spoken_text

ROOT = Path(__file__).resolve().parent
REVIEWED = ROOT / "reviewed"
SAMPLE_HEADLINES = (
    "OpenAI and Anthropic join Nasdaq and S&P 500 with BTC",
    "Nvidia’s breakthrough — what comes next?",
    "**Meta**: A new [AI](https://example.com) rule",
)


def actual_pinned_renderer_output():
    script = """
import json
from test_r72_news_review import NOW, package
from reel_r72_review import prepare_stories
from reel_script import clean_text
sources = package()
stories = prepare_stories(sources, set(), now=NOW)
titles = [
    'OpenAI and Anthropic join Nasdaq and S&P 500 with BTC',
    'Nvidia’s breakthrough — what comes next?',
    '**Meta**: A new [AI](https://example.com) rule',
]
print(json.dumps({
    'source_package': sources,
    'stories': stories,
    'date': NOW.date().isoformat(),
    'normalized_titles': [clean_text(title) for title in titles],
}))
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=REVIEWED, capture_output=True, text=True, check=True, timeout=40,
    )
    return json.loads(result.stdout)


class R114PinnedRendererCompatibilityTests(unittest.TestCase):
    def test_original_pinned_spoken_normalization_matches_release_policy(self):
        sample = actual_pinned_renderer_output()
        self.assertEqual(
            [spoken_text(title) for title in SAMPLE_HEADLINES],
            sample["normalized_titles"],
        )

    def test_seven_real_r72_story_shapes_pass_r84_policy(self):
        sample = actual_pinned_renderer_output()
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from test_reel_daily_release_policy import fixtures

        now = datetime.fromisoformat(sample["date"]).replace(
            hour=14, minute=0, tzinfo=ZoneInfo("America/Toronto")
        )
        sources = sample["source_package"]
        stories = sample["stories"]
        self.assertEqual(len(stories), 7)
        self.assertTrue(all(
            not s["narration_text"].startswith("According to ") for s in stories
        ))
        qa, review, _ = fixtures()
        qa["toronto_date"] = sample["date"]
        qa["source_links"] = [s["source_url"] for s in stories]
        review["toronto_date"] = sample["date"]
        review["stories"] = stories
        total_words = sum(len(s["narration_text"].split()) for s in stories)
        self.assertGreaterEqual(total_words, 95)
        self.assertLessEqual(total_words, 185)
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "test.mp4"
            video.write_bytes(b"synthetic-r114-offline-validation" * 150)
            with patch("reel_r46_launch_gate.video_info", return_value={
                "duration_seconds": 84, "width": 1080, "height": 1920,
            }):
                metadata, eligible = validate_draft(
                    qa, review, sources, video, {}, now=now,
                )
                self.assertEqual(len(eligible), 7)
                self.assertTrue(all(
                    s["source_url"] in metadata["caption"] for s in eligible
                ))
                review["stories"][0]["narration_text"] += " A fabricated statistic."
                from reel_r46_launch_gate import ReleaseBlocked
                with self.assertRaisesRegex(ReleaseBlocked, "unsourced"):
                    validate_draft(
                        qa, review, sources, video, {}, now=now,
                    )


if __name__ == "__main__":
    unittest.main()
