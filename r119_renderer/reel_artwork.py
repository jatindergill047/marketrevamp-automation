"""R68: reusable carousel-style 2D artwork for review-only 9:16 Reels.

Original Pillow illustration motifs come from the seven-slide carousel design.
Render transparent per-scene PNGs; FFmpeg floats them gently above lower
karaoke subtitles. No generative API, news claims, uploading, or publication.
"""
from pathlib import Path
import re

from PIL import Image, ImageDraw

from newspaper_design import draw_editorial_illustration, illustration_topic

ARTWORK_SIZE = (860, 370)
ARTWORK_X = 110
ARTWORK_Y = 822
ARTWORK_ZONE = (ARTWORK_X, 814, ARTWORK_X + ARTWORK_SIZE[0], 1200)
ANIMATION_PX = 8
ANIMATION_SECONDS = 3.6
CAPTION_CENTER_Y = 1365
SUBTITLE_ZONE = (65, 1225, 1015, 1505)


def _visual_headline(headline):
    """Map common security synonyms to the existing carousel shield motif."""
    value = str(headline or "")
    if re.search(r"\b(?:cybersecurity|ransomware|phishing)\b", value, re.I):
        return "security " + value
    return value


def _subject(headline):
    """Explicit non-claiming visual subjects from source-verified headlines."""
    t = str(headline or "")
    if re.search(r"\\b(?:rivian|tesla|uber|zoox|robotaxi|robotaxis|self.driving|autonomous driving|driverless|electric vehicles?|cars?|automotive|vehicles?|fsd)\\b", t, re.I):
        return "vehicle"
    if re.search(r"\\b(?:robot|robots|robotics|humanoid)\\b", t, re.I):
        return "robotics"
    if re.search(r"\\b(?:data.cent(?:er|re)|cloud infrastructure|server farms?)\\b", t, re.I):
        return "datacenter"
    return None


def story_theme(story):
    """Prefer recognizably relevant transport, robotics, and infrastructure."""
    return _subject(story.get("headline", "")) or illustration_topic(
        _visual_headline(story.get("headline", "")),
        str(story.get("category", "")),
    )


def render_artwork(story, output_path):
    """Make centered, transparent 2D artwork with the carousel's actual motif.

    The crop excludes the carousel's separator line and publication elements.
    Decorative backdrop is intentionally abstract and reports no quantities.
    """
    if not isinstance(story, dict) or not str(story.get("headline", "")).strip():
        raise ValueError("Artwork requires a story headline")
    category = str(story.get("category", "Technology"))
    headline = _visual_headline(story["headline"])
    canvas = Image.new("RGBA", (1080, 1350), (0, 0, 0, 0))
    if not draw_editorial_illustration(
        canvas, 745, category=category, headline=headline
    ):
        raise ValueError("Carousel illustration could not fit")
    # Extract only the transparent illustration—never the carousel's labels.
    motif = canvas.crop((190, 805, 890, 1165)).resize(
        (840, 360), Image.Resampling.LANCZOS
    )
    image = Image.new("RGBA", ARTWORK_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    # Thin, editorial graphic shapes match MarketRevamp's off-white paper.
    draw.ellipse((248, 12, 610, 358),
                 fill=(218, 232, 237, 68),
                 outline=(153, 183, 196, 118), width=2)
    draw.arc((128, 28, 730, 343), 20, 145,
             fill=(172, 32, 44, 133), width=3)
    draw.arc((128, 28, 730, 343), 196, 315,
             fill=(0, 158, 215, 133), width=3)
    draw.ellipse((95, 172, 106, 183), fill=(245, 127, 19, 210))
    draw.ellipse((750, 73, 761, 84), fill=(0, 158, 215, 210))
    subject = _subject(story["headline"])
    if subject == "vehicle":
        # Generic car silhouette: neither brand logo nor unsupported visual.
        draw.rounded_rectangle((160, 148, 705, 273), radius=31,
                               fill=(227, 236, 240, 225), outline=(37, 70, 95, 255), width=6)
        draw.polygon([(277, 148), (355, 72), (565, 72), (653, 148)],
                     fill=(218, 232, 238, 225))
        draw.line([(277, 148), (355, 72), (565, 72), (653, 148)],
                  fill=(37, 70, 95, 255), width=7, joint="curve")
        for x in (289, 596):
            draw.ellipse((x-43, 234, x+43, 320),
                         fill=(28, 46, 63, 255), outline=(0, 158, 215, 255), width=5)
            draw.ellipse((x-17, 260, x+17, 294), fill=(220, 231, 235, 255))
        draw.line([(188, 191), (220, 191)], fill=(172, 32, 44, 255), width=10)
    elif subject == "robotics":
        draw.rounded_rectangle((300, 70, 565, 250), radius=35,
                               fill=(218, 232, 238, 230), outline=(37, 70, 95, 255), width=7)
        for x in (378, 493):
            draw.ellipse((x-22, 128, x+22, 172), fill=(0, 158, 215, 245))
        draw.arc((366, 155, 515, 229), start=0, end=180, fill=(172, 32, 44, 240), width=6)
        draw.line([(430, 70), (430, 30)], fill=(37, 70, 95, 255), width=6)
        draw.ellipse((418, 17, 442, 41), fill=(245, 127, 19, 255))
        draw.rounded_rectangle((335, 250, 532, 329), radius=18,
                               outline=(37, 70, 95, 240), width=6)
    elif subject == "datacenter":
        for x in (157, 334, 511):
            draw.rounded_rectangle((x, 58, x+153, 322), radius=16,
                                   fill=(223, 235, 241, 245), outline=(37, 70, 95, 255), width=6)
            for y in (100, 151, 202, 253):
                draw.rounded_rectangle((x+18, y, x+136, y+26), radius=7,
                                       outline=(142, 177, 191, 255), width=3)
                draw.ellipse((x+27, y+8, x+39, y+20),
                             fill=(0, 158, 215, 255))
    else:
        image.alpha_composite(motif, (10, 0))
    if not image.getbbox():
        raise ValueError("Blank artwork")
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, optimize=True)
    return {"theme": story_theme(story), "path": str(destination),
            "width": ARTWORK_SIZE[0], "height": ARTWORK_SIZE[1],
            "animated": True}


def write_artwork_concat(folder, prefix, cuts, *, include_bookends=False):
    """Produce a time-aligned transparent PNG track for the seven news scenes."""
    directory = Path(folder)
    expected = 10 if include_bookends else 8
    if len(cuts) != expected or any(b <= a for a, b in zip(cuts, cuts[1:])):
        raise ValueError("Seven positive story durations required, plus optional hook and CTA")
    files = [directory / f"{prefix}_artwork_{index:02d}.png"
             for index in range(1, 8)]
    if include_bookends:
        files = ([directory / f"{prefix}_artwork_intro.png"] + files
                 + [directory / f"{prefix}_artwork_outro.png"])
    if any(not path.is_file() for path in files):
        raise FileNotFoundError("Missing Reel artwork frame")
    lines = ["ffconcat version 1.0"]
    for index, path in enumerate(files):
        lines.extend((f"file '{path.resolve()}'",
                      f"duration {cuts[index+1]-cuts[index]:.6f}"))
    lines.append(f"file '{files[-1].resolve()}'")
    target = directory / f"{prefix}_artwork.ffconcat"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def overlay_filter(ass_path):
    """Motion affects artwork only, not logo, headlines or karaoke captions."""
    subtitles = Path(ass_path).resolve().as_posix()
    # Both image concat sources are sampled at Instagram-compliant 30 FPS.
    # Audio uses its separate unmodified, mastered source stream.
    y = (f"{ARTWORK_Y}+{ANIMATION_PX}*"
         f"sin(2*PI*t/{ANIMATION_SECONDS})")
    return (
        "[0:v]fps=30,format=yuv420p[base];"
        "[1:v]fps=30,format=rgba[art];"
        f"[base][art]overlay=x={ARTWORK_X}:y='{y}':"
        "eval=frame:shortest=1:format=auto,"
        f"ass={subtitles},format=yuv420p[v]"
    )


def composite_artwork_preview(background, artwork):
    """Static centered proof image, distinct from the animated MP4."""
    base = Image.open(background).convert("RGBA")
    overlay = Image.open(artwork).convert("RGBA")
    if base.size != (1080, 1920) or overlay.size != ARTWORK_SIZE:
        raise ValueError("Preview image dimensions invalid")
    base.alpha_composite(overlay, (ARTWORK_X, ARTWORK_Y))
    return base.convert("RGB")
