"""R83 policy tests: no network, no publishing, no silent editorial bypass."""
import copy
import hashlib
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from reel_daily_release_policy import (APPROVED_CTA, APPROVED_HOOK,
                                       AUTO_POLICY, release_decision,
                                       validate_draft)
from reel_r46_launch_gate import ReleaseBlocked
from reel_r114_attribution import spoken_text, headline_first_from_source

NOW = datetime(2026, 11, 21, 15, tzinfo=ZoneInfo("America/Toronto"))
HOSTS = ("techcrunch.com", "arstechnica.com", "coindesk.com", "cnbc.com",
         "bbc.co.uk", "coindesk.com", "cnbc.com")
NAMES = ("TechCrunch", "Ars Technica", "CoinDesk", "CNBC",
         "BBC News", "CoinDesk", "CNBC")
CATEGORIES = ("AI", "Technology", "Crypto", "Markets",
              "Technology", "AI", "Markets")
HEADLINES = (
    "OpenAI publishes agent orchestration guidance for software developers",
    "Meta launches additional cybersecurity controls for enterprises",
    "Bitcoin validators discuss wallet upgrade roadmap",
    "Federal Reserve reviews inflation forecasting methodology",
    "Apple publishes updated iPhone operating system security rules",
    "Google expands multimodal AI research partnerships in education",
    "Nvidia reports stronger revenue growth in chip sales",
)


def fixtures():
    urls = [f"https://{host}/news/2026/11/21/story-{i}"
            for i, host in enumerate(HOSTS, 1)]
    pending = {"status": "review_only", "version": "R72",
               "toronto_date": NOW.date().isoformat(),
               "editorial_approved": False, "published": False,
               "stories": []}
    sources = {"status": "review_only", "version": "R67",
               "toronto_date": NOW.date().isoformat(),
               "editorial_approved": False, "published": False,
               "cloudinary_uploaded": False,
               "instagram_published": False, "render_authorized": False,
               "story_count": 7, "stories": []}
    for i, (url, name, category) in enumerate(zip(urls, NAMES, CATEGORIES), 1):
        headline = HEADLINES[i-1]
        context = f"According to the original reporting publisher, {headline}."
        lead = spoken_text(headline)
        lead = lead if lead.endswith((".", "!", "?")) else lead + "."
        pending["stories"].append({
            "headline": headline, "category": category,
            "deck": (f"According to the original reporting publisher, {headline}. "
                     "This development was outlined in public source materials "
                     "and reports discussing the technology sector and market "
                     "conditions, with further commentary anticipated in the "
                     "following several weeks of public reporting."),
            "source_url": url, "source_name": name,
            "narration_text": lead + " " + spoken_text(context),
            "fact_check_status": "source_supported_pending_editorial_approval",
            "editorial_approved": False,
        })
        sources["stories"].append({
            "headline": headline, "category": category,
            "summary": pending["stories"][-1]["deck"],
            "source_url": url, "editorial_approved": False,
            "fact_check_status": "source_matched_not_independently_fact_checked",
            "published_at": (NOW - timedelta(hours=i)).isoformat(),
        })
    qa = {
        "status": "review_only", "version": "R72",
        "toronto_date": NOW.date().isoformat(),
        "editorial_approved": False, "published": False,
        "cloudinary_uploaded": False, "instagram_published": False,
        "synthetic_content": False, "real_source_headlines": True,
        "not_independently_fact_checked": True,
        "seven_scenes": 7, "presentation_segments": 9,
        "spoken_hook": APPROVED_HOOK, "spoken_follow_cta": APPROVED_CTA,
        "dimensions": "1080x1920", "video_codec": "h264",
        "audio_codec": "aac", "caption_font_size_px": 80,
        "subtitle_placement": "below_artwork",
        "alignment_token_ratio": 1.0, "tts_word_boundaries": 150,
        "duration_seconds": 84.0, "history_checked": True,
        "narration_style": "source_headline_and_verbatim_context",
        "spoken_source_prefixes": 0,
        "subtitle_spelling_restored": True,
        "scene_pause_seconds": 0.16,
        "frame_rate_fps": 30.0, "lead_headline_on_intro": True,
        "source_links": urls,
    }
    return qa, pending, sources


class AutomatedReleasePolicyTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.video = Path(d.name) / "test.mp4"
        self.video.write_bytes(b"synthetic-mp4-fixture" * 250)
        self.sha = hashlib.sha256(self.video.read_bytes()).hexdigest()
        self.qa, self.pending, self.sources = fixtures()
        video_info = patch("reel_r46_launch_gate.video_info", return_value={
            "duration_seconds": 84.0, "width": 1080, "height": 1920,
        })
        video_info.start()
        self.addCleanup(video_info.stop)

    def prepare(self, **kwargs):
        return validate_draft(self.qa, self.pending, self.sources,
                              self.video, kwargs.get("history", {}), now=NOW)

    def release(self, *, activation=None, history=None,
                first=False, approval="", now=NOW):
        return release_decision(self.qa, self.pending, self.sources, self.video,
                                {} if history is None else history,
                                activation=activation, first_live=first,
                                approved_video_sha256=approval, now=now)

    def test_source_data_valid_but_not_an_automatic_publish_approval(self):
        metadata, stories = self.prepare()
        self.assertEqual(len(stories), 7)
        self.assertTrue(all(s["editorial_approved"] is True for s in stories))
        self.assertEqual(metadata["editorial_review_mode"], AUTO_POLICY)
        self.assertIn("not independently fact-checked", metadata["caption"])
        with self.assertRaisesRegex(ReleaseBlocked, "owner authorization"):
            self.release(activation={})

    def test_first_live_exact_hash_and_source_qa_required(self):
        activation = {"owner_authorized": True, "policy": AUTO_POLICY,
                      "controlled_first_live": True, "first_video_sha256": self.sha}
        release = self.release(activation=activation, first=True,
                               approval=self.sha)
        self.assertTrue(release["first_live"])
        self.assertEqual(release["video_sha256"], self.sha)
        self.assertEqual(len(release["fingerprint"]), 64)
        with self.assertRaisesRegex(ReleaseBlocked, "exact reviewed video hash"):
            self.release(activation=activation, first=True, approval="0"*64)

    def test_unattended_requires_verified_first_live_instagram_readback(self):
        activation = {"owner_authorized": True, "policy": AUTO_POLICY,
                      "daily_enabled": True,
                      "verified_first_media_id": "17878336866585252"}
        with self.assertRaisesRegex(ReleaseBlocked, "readback"):
            self.release(activation=activation)
        prior = {"confirmed": {
            "media_kind": "reel", "status": "published",
            "toronto_date": "2026-11-20", "template_version": "R72",
            "instagram_media_id": "17878336866585252",
            "instagram_readback_verified": True,
            "article_urls": ["https://techcrunch.com/news/old"],
        }}
        result = self.release(activation=activation, history=prior)
        self.assertFalse(result["first_live"])
        prior["confirmed"]["instagram_readback_verified"] = False
        with self.assertRaisesRegex(ReleaseBlocked, "readback"):
            self.release(activation=activation, history=prior)

    def test_fail_closed_synthetic_or_stale_or_duplicates(self):
        self.qa["synthetic_content"] = True
        with self.assertRaisesRegex(ReleaseBlocked, "real source-screened"):
            self.prepare()
        self.qa["synthetic_content"] = False
        self.pending["toronto_date"] = "2026-11-20"
        with self.assertRaisesRegex(ReleaseBlocked, "Stale"):
            self.prepare()
        self.pending["toronto_date"] = NOW.date().isoformat()
        self.pending["stories"][1]["source_url"] = self.pending["stories"][0]["source_url"]
        with self.assertRaisesRegex(ReleaseBlocked, "differs"):
            self.prepare()

    def test_publication_history_rejects_recycled_and_unknown_outcomes(self):
        url = self.sources["stories"][0]["source_url"]
        with self.assertRaisesRegex(ReleaseBlocked, "Previously published"):
            self.prepare(history={"old": {
                "status": "published", "article_urls": [url]}})
        with self.assertRaisesRegex(ReleaseBlocked, "pending, unknown or published"):
            self.prepare(history={"pending": {
                "media_kind": "reel", "toronto_date": NOW.date().isoformat(),
                "status": "unknown"}})

    def test_on_screen_deck_must_match_screened_publisher_text(self):
        self.pending["stories"][0]["deck"] = "A newly invented claim not in the source."
        with self.assertRaisesRegex(ReleaseBlocked, "visible context differs"):
            self.prepare()

    def test_publication_rejects_irrelevant_though_source_matched_context(self):
        unrelated = ("Sake, vodka and Krug Champagne will be served. "
                     "Guests received caviar at the investor gala, while "
                     "several people took photographs at the party after "
                     "the ceremony. More food was provided throughout "
                     "the evening and attendees discussed travel.")
        self.sources["stories"][0]["summary"] = unrelated
        self.pending["stories"][0]["deck"] = unrelated
        with self.assertRaisesRegex(ReleaseBlocked, "unrelated"):
            self.prepare()

    def test_publication_rejects_two_stories_about_same_named_event(self):
        first = "Anthropic's record IPO meets volatile technology markets"
        second = "Why Anthropic blockbuster IPO fell during stock correction"
        for i, headline in ((0, first), (1, second)):
            self.pending["stories"][i]["headline"] = headline
            self.sources["stories"][i]["headline"] = headline
            context = (f"According to the publisher, {headline}. "
                       "These public offering developments followed investor "
                       "reaction to financial market movements this week, "
                       "and observers are reviewing trading results and "
                       "company disclosures for additional context.")
            self.pending["stories"][i]["deck"] = context
            self.sources["stories"][i]["summary"] = context
            lead = spoken_text(headline)
            lead = lead if lead.endswith((".", "!", "?")) else lead + "."
            self.pending["stories"][i]["narration_text"] = (
                lead + " " + spoken_text(f"According to the publisher, {headline}."))
        with self.assertRaisesRegex(ReleaseBlocked, "duplicates"):
            self.prepare()

    def test_ipo_and_share_hedging_cannot_repeat_anthropic(self):
        headlines = (
            "Why Anthropic IPO could not escape a broad stock market correction",
            "As Anthropic shares tank, investors scramble to hedge",
        )
        for index, headline in ((2, headlines[0]), (5, headlines[1])):
            self.pending["stories"][index]["headline"] = headline
            self.sources["stories"][index]["headline"] = headline
            summary = (f"According to the reporting publisher, {headline}. "
                       "This report describes changes in investor positioning, "
                       "company shares and market conditions during the trading "
                       "session, with additional commentary from financial analysts "
                       "about near-term price volatility.")
            self.pending["stories"][index]["deck"] = summary
            self.sources["stories"][index]["summary"] = summary
            lead = spoken_text(headline)
            lead = lead if lead.endswith((".", "!", "?")) else lead + "."
            self.pending["stories"][index]["narration_text"] = (
                lead + " " + spoken_text(
                    f"According to the reporting publisher, {headline}."))
        with self.assertRaisesRegex(ReleaseBlocked, "duplicates"):
            self.prepare()

    def test_source_linked_intro_and_30fps_are_mandatory(self):
        self.prepare()
        self.qa["frame_rate_fps"] = 12
        with self.assertRaisesRegex(ReleaseBlocked, "Unreviewed Reel narration"):
            self.prepare()
        self.qa["frame_rate_fps"] = 30
        self.qa["lead_headline_on_intro"] = False
        with self.assertRaisesRegex(ReleaseBlocked, "Unreviewed Reel narration"):
            self.prepare()

    def test_fed_rate_hike_duplicate_is_rejected_but_cut_is_distinct(self):
        from reel_editorial_quality import same_reel_event
        a = "Fed rate hike December 2026 outlook"
        b = "Fed December interest rate hike impact on borrowers"
        other = "Fed December interest rate cut impact on borrowers"
        self.assertTrue(same_reel_event(a, b))
        self.assertFalse(same_reel_event(a, other))
        self.assertFalse(same_reel_event(
            "Fed January interest rate hike outlook", b))

    def test_headline_first_with_visual_and_caption_publisher_credit_passes(self):
        metadata, stories = self.prepare()
        self.assertEqual(len(stories), 7)
        self.assertEqual(len({s["source_url"] for s in stories}), 7)
        self.assertTrue(all(s["source_name"] in NAMES for s in stories))
        self.assertTrue(all(s["source_url"] in metadata["caption"] for s in stories))
        self.assertTrue(all(not s["narration_text"].startswith("According to ")
                            for s in stories))

    def test_source_attribution_still_fail_closed_without_verbatim_context(self):
        baseline = self.pending["stories"][0]["narration_text"]
        self.pending["stories"][0]["narration_text"] = baseline + (
            " Investors are guaranteed a massive profit.")
        with self.assertRaisesRegex(ReleaseBlocked, "unsourced narration"):
            self.prepare()
        self.pending["stories"][0]["narration_text"] = baseline
        self.pending["stories"][0]["source_name"] = "Unknown Publisher"
        with self.assertRaisesRegex(ReleaseBlocked, "source name"):
            self.prepare()

    def test_spoken_prefix_and_incorrect_r107_qa_rejected(self):
        original = self.pending["stories"][0]["narration_text"]
        self.pending["stories"][0]["narration_text"] = (
            "According to TechCrunch, " + original)
        with self.assertRaisesRegex(ReleaseBlocked, "headline-first"):
            self.prepare()
        self.pending["stories"][0]["narration_text"] = original
        for value in (None, 1):
            self.qa["spoken_source_prefixes"] = value
            with self.assertRaisesRegex(ReleaseBlocked, "narration format"):
                self.prepare()
        self.qa["spoken_source_prefixes"] = 0

    def test_strict_source_matching_with_phonetic_headlines(self):
        self.assertTrue(headline_first_from_source(
            "Anthropic and OpenAI discuss Nasdaq and BTC",
            "an-THROP-ik and Open A I discuss Naz-dak and B T C.",
            "The artificial intelligence sector is expanding coverage."))
        self.assertFalse(headline_first_from_source(
            "OpenAI publishes an update",
            "Open A I publishes an update. Added invented report.",
            "A real publisher paragraph about the company and its systems."))
        self.assertFalse(headline_first_from_source(
            "OpenAI publishes an update",
            "Unrelated made-up speech.",
            "A real publisher paragraph about the company and its systems."))

    def test_fails_on_speech_drift_or_missing_publisher_attribution(self):
        self.qa["alignment_token_ratio"] = .95
        with self.assertRaisesRegex(ReleaseBlocked, "quality"):
            self.prepare()
        self.qa["alignment_token_ratio"] = 1.0
        self.pending["stories"][0]["narration_text"] = "A shocking story."
        with self.assertRaisesRegex(ReleaseBlocked, "attribution"):
            self.prepare()

if __name__ == "__main__":
    unittest.main()
