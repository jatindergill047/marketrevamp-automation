"""R116: source-grounded Instagram Reel captions optimized for readability.

Pure formatting only. No scraping, fabricated headlines, publisher rewriting,
comment posting, Cloudinary or Instagram calls. The R83/R84 publisher still
authorizes each release and persists the exact Instagram caption fingerprint.
"""
from urllib.parse import urlsplit

MAX_INSTAGRAM_CAPTION = 2200
CATEGORY_TAGS = {
    "AI": ("AI", "#AINews"),
    "Technology": ("technology", "#TechNews"),
    "Crypto": ("crypto", "#CryptoNews"),
    "Markets": ("markets", "#MarketNews"),
}
DISCLAIMER = (
    "Publisher reports are not independently fact-checked by MarketRevamp. "
    "News only; not investment advice."
)


def format_reel_caption(stories, source_urls):
    """Keep all seven publisher URLs, one exact headline and 3-5 relevant tags.

    The upstream fail-closed release gate already verifies that the stories and
    URLs match R67 screening, are fresh, and are not duplicates. Never truncate
    source links or source headlines to make a caption fit.
    """
    if (not isinstance(stories, list) or len(stories) != 7
            or not isinstance(source_urls, list) or len(source_urls) != 7):
        raise ValueError("Seven screened Reel stories and URLs are required")
    if not all(isinstance(story, dict) for story in stories):
        raise ValueError("Malformed Reel story")
    first_headline = stories[0].get("headline")
    if not isinstance(first_headline, str) or not first_headline.strip():
        raise ValueError("Missing headline for Reel caption")
    headline = " ".join(first_headline.split())
    if len(headline) > 180:
        raise ValueError("Source headline is too long for a safe caption")
    topics = [name for category, (name, _) in CATEGORY_TAGS.items()
              if any(story.get("category") == category for story in stories)]
    if len(topics) < 3:
        raise ValueError("Insufficient coverage for keyword-grounded caption")
    hashtags = ["#MarketRevamp"] + [
        tag for category, (_, tag) in CATEGORY_TAGS.items()
        if category in {story.get("category") for story in stories}
    ]
    if not 4 <= len(hashtags) <= 5:
        raise ValueError("Reel caption must use only relevant hashtags")
    if any(not isinstance(url, str) or
           urlsplit(url).scheme != "https" or
           not urlsplit(url).hostname for url in source_urls):
        raise ValueError("Only complete HTTPS publisher citations are allowed")
    if len(set(source_urls)) != 7:
        raise ValueError("Reel source URLs must be distinct")
    sources_text = "\n".join(
        f"{i}. {url}" for i, url in enumerate(source_urls, 1)
    )
    category_line = ", ".join(topics)
    constant = (
        f"Sources (original reporting):\n{sources_text}\n\n"
        f"{DISCLAIMER}\n\n{' '.join(hashtags)}"
    )
    # Keep source links at the bottom and a useful hook within the first line.
    # Compact variants preserve citation integrity when URLs are lengthy.
    openings = (
        (f"⚡ {headline}\n\n"
         f"7 source-screened stories on {category_line} in under 90 seconds.\n"
         "Which story should we explain next? Comment its number (1–7) 👇\n"
         "Follow @marketrevampdaily for a concise daily briefing."),
        (f"⚡ {headline}\n\n"
         "7 stories in under 90 seconds.\n"
         "Which one deserves a deeper dive? Comment 1–7 👇\n"
         "Follow @marketrevampdaily for daily news."),
        (f"⚡ {headline}\n\n"
         "Which story should we explain next? Comment 1–7 👇"),
        f"⚡ {headline}",
    )
    for opening in openings:
        caption = f"{opening}\n\n{constant}"
        if len(caption) <= MAX_INSTAGRAM_CAPTION:
            return caption
    raise ValueError("Seven original reporting URLs exceed Instagram caption limit")
