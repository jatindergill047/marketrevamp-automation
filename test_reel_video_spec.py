"""Offline media probe tests; no publication or network."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from reel_video_spec import validate_instagram_video


class MediaSpecTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.video = Path(folder.name) / "sample.mp4"
        self.video.write_bytes(b"offline-probe-fixture" * 150)
        self.requests = []

    def probe(self, *, fps="30/1", width=1080, height=1920,
              duration=68.3, audio="aac"):
        def run(args, **kwargs):
            self.requests.append(args)
            return SimpleNamespace(stdout=json.dumps({
                "streams": [
                    {"codec_name": "h264", "width": width,
                     "height": height, "pix_fmt": "yuv420p",
                     "avg_frame_rate": fps},
                    {"codec_name": audio},
                ],
                "format": {"duration": str(duration)},
            }))
        return run

    def test_30_fps_vertical_h264_aac_video_passes(self):
        result = validate_instagram_video(self.video, run=self.probe())
        self.assertEqual(result["fps"], 30)
        self.assertEqual(result["width"], 1080)
        self.assertEqual(result["height"], 1920)
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(self.requests[0][0], "ffprobe")

    def test_legacy_12_fps_is_blocked_before_api(self):
        with self.assertRaisesRegex(ValueError, "30 FPS"):
            validate_instagram_video(self.video, run=self.probe(fps="12/1"))

    def test_wrong_shape_codec_or_duration_is_blocked(self):
        for config in ({"width": 720}, {"audio": "mp3"},
                       {"duration": 120}, {"fps": "0/1"}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_instagram_video(self.video, run=self.probe(**config))

    def test_probe_failures_are_fail_closed(self):
        def broken(*args, **kwargs):
            raise subprocess.CalledProcessError(1, args)
        with self.assertRaisesRegex(ValueError, "media probe failed"):
            validate_instagram_video(self.video, run=broken)


if __name__ == "__main__":
    unittest.main()
