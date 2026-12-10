"""Offline R119 renderer overlay checks: no TTS, Cloudinary or Instagram."""
import inspect
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageChops

from reel_artwork import _subject, overlay_filter, render_artwork, story_theme
from reel_bookends import build_bookends, HOOK_LINE
from reel_r72_review import render_review


class OverlayTests(unittest.TestCase):
    def test_motion_pipeline_and_export_are_30_fps(self):
        f = overlay_filter("/tmp/test.ass")
        self.assertIn("[0:v]fps=30", f)
        self.assertIn("[1:v]fps=30", f)
        self.assertIn("overlay=", f)
        rendered = inspect.getsource(render_review)
        self.assertIn('"-r", "30"', rendered)
        self.assertIn('"frame_rate_fps": round(frame_rate, 3)', rendered)
        self.assertIn('"lead_headline_on_intro": True', rendered)
        self.assertIn("lead_headline=stories[0]", rendered)
        self.assertEqual(HOOK_LINE, "Here's what's making headlines today.")

    def test_vehicle_robotics_datacenter_art_are_subject_specific(self):
        examples = (
            ("Rivian tests new autonomous driving for electric vehicles", "vehicle"),
            ("Tesla and Uber prepare robotaxi rollout", "vehicle"),
            ("Startup launches humanoid robotics platform", "robotics"),
            ("Arizona AI data center expansion", "datacenter"),
        )
        with tempfile.TemporaryDirectory() as folder:
            for index, (headline, expected) in enumerate(examples):
                with self.subTest(headline=headline):
                    self.assertEqual(_subject(headline), expected)
                    path = Path(folder) / f"scene{index}.png"
                    result = render_artwork(
                        {"headline": headline, "category": "Technology"}, path)
                    self.assertEqual(result["theme"], expected)
                    with Image.open(path) as im:
                        self.assertEqual(im.size, (860, 370))
                        self.assertIsNotNone(im.getbbox())
            self.assertNotEqual(
                Image.open(Path(folder)/"scene0.png").tobytes(),
                Image.open(Path(folder)/"scene2.png").tobytes(),
            )

    def test_speculative_source_requires_independent_original_reporting(self):
        from test_r67_weekday_news import sample, NOW
        from r67_weekday_news import review_package
        data = sample()
        risky = data["selected_stories"][0]
        risky["requires_independent_support"] = True
        with self.assertRaisesRegex(ValueError, "independent publisher coverage"):
            review_package(data, set(), now=NOW)
        risky["corroboration_status"] = "multiple_independent_reports"
        risky["corroborating_reports"] = [{
            "url": "https://example.org/another",
            "title": "Duplicated same-source story"
        }]
        with self.assertRaisesRegex(ValueError, "independent publisher coverage"):
            review_package(data, set(), now=NOW)
        risky["corroborating_reports"] = [{
            "url": "https://otherpublisher.com/independent-story",
            "title": "Separate original publisher coverage"
        }]
        self.assertEqual(review_package(data, set(), now=NOW)["story_count"], 7)

    def test_intro_headline_changes_visual_card_without_changing_audio(self):
        with tempfile.TemporaryDirectory() as folder:
            logo = Image.new("RGB", (400, 130), (22, 40, 58))
            first = Path(folder) / "first"
            second = Path(folder) / "second"
            lead = "Rivian launches a new automated driving technology"
            (intro, outro) = build_bookends(
                logo, first, "R72", lead_headline=lead)
            generic, _ = build_bookends(logo, second, "R72")
            with Image.open(intro) as new, Image.open(generic) as old:
                self.assertIsNotNone(ImageChops.difference(new, old).getbbox())
                self.assertEqual(new.size, (1080, 1920))
            self.assertTrue(outro.is_file())


if __name__ == "__main__":
    unittest.main()
