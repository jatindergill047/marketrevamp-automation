"""Fail-closed Instagram video stream specification gate for actual MP4 bytes.

Run in R84 before media upload or any Instagram API call. The source renderer
must also record its measured frame rate in R72 QA. No network calls here.
"""
import json
import subprocess
from fractions import Fraction
from pathlib import Path


def validate_instagram_video(path, *, run=subprocess.run):
    mp4 = Path(path)
    if not mp4.is_file() or mp4.stat().st_size <= 1024:
        raise ValueError("Missing or incomplete Reel MP4")
    try:
        result = run(
            ["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_name,width,height,pix_fmt,avg_frame_rate:format=duration",
             "-of", "json", str(mp4)],
            capture_output=True, text=True, check=True, timeout=25,
        )
        info = json.loads(result.stdout)
        streams = info["streams"]
        videos = [s for s in streams if s.get("codec_name") == "h264"]
        audios = [s for s in streams if s.get("codec_name") == "aac"]
        if len(videos) != 1 or len(audios) != 1:
            raise ValueError("Reel must have one H264 video stream and AAC audio")
        video = videos[0]
        if (video.get("width"), video.get("height")) != (1080, 1920):
            raise ValueError("Reel resolution is not 1080x1920")
        if video.get("pix_fmt") != "yuv420p":
            raise ValueError("Reel pixel format must be yuv420p")
        fps = float(Fraction(video.get("avg_frame_rate", "0/1")))
        if not 29.5 <= fps <= 30.5:
            raise ValueError("Reel export must be 30 FPS")
        duration = float(info["format"]["duration"])
        if not 45 <= duration <= 90:
            raise ValueError("Reel duration outside source-reviewed limits")
        return {"fps": round(fps, 3), "duration": round(duration, 3),
                "width": 1080, "height": 1920}
    except (subprocess.SubprocessError, OSError, KeyError, TypeError,
            ZeroDivisionError, json.JSONDecodeError) as exc:
        raise ValueError("Reel media probe failed; no upload allowed") from exc
