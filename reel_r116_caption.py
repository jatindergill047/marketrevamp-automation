"""Source-grounded, scannable MarketRevamp Reel captions (R118).

No invented claims, AI-generated bait, unverifiable urgency, network requests,
Instagram writes, or hashtag spam. Publisher URLs and the source disclaimer
must survive every length fallback. R83/R84 still handles all authorization.
"""
import re
from datetime import date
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

# Bounded name recognition only; every label must literally occur in a
# screened headline. Never infer headlines, price changes, trends or outcomes.
NEWS_SUBJECTS = (
    "OpenAI", "Anthropic", "Nvidia", "Bitcoin", "Ethereum", "Microsoft",
    "Google", "Apple", "Meta", "Amazon", "Coinbase", "Tesla", "SpaceX",
    "Solana", "Nasdaq", "Netflix", "Samsung", "Cybersecurity",
)
# Distinct, topical SEO tags. Match exact words in source-linked headlines.
SPECIFIC_TAGS = (
    ("Bitcoin", "#Bitcoin"),
    ("Ethereum", "#Ethereum"),
    ("OpenAI", "#OpenAI"),
    ("Nvidia", "#Nvidia"),
    ("Cybersecurity", "#Cybersecurity"),
    ("Solana", "#Solana"),
    ("Artificial Intelligence", "#ArtificialIntelligence"),
)


def _mentions(text, phrase):
    return re.search(
        r"(?<!\w)" + re.escape(phrase) + r"(?!\w)",
        text, flags=re.IGNORECASE,
    ) is not None


def _topics(stories):
    return [
        label for category, (label, _) in CATEGORY_TAGS.items()
        if any(story["category"] == category for story in stories)
    ]


def _subject_hook(stories, topics):
    subjects = []
    for story in stories[:3]:
        # Preserve the order of subjects as they occur in original headlines.
        mentions = [
            (re.search(r"(?<!\w)" + re.escape(subject) + r"(?!\w)",
                       story["headline"], re.IGNORECASE).start(), subject)
            for subject in NEWS_SUBJECTS
            if _mentions(story["headline"], subject)
        ]
        for _, subject in sorted(mentions):
            if subject not in subjects:
                subjects.append(subject)
            if len(subjects) >= 2:
                break
        if len(subjects) >= 2:
            break
    for topic in topics:
        if len(subjects) >= 2:
            break
        if topic.casefold() not in {s.casefold() for s in subjects}:
            subjects.append(topic)
    return " & ".join(subjects[:2])


def _hashtags(stories):
    titles = " ".join(story["headline"] for story in stories)
    tags = ["#MarketRevamp"]
    for term, tag in SPECIFIC_TAGS:
        if _mentions(titles, term) and tag not in tags:
            tags.append(tag)
            if len(tags) == 3:
                break
    categories = {story["category"] for story in stories}
    for category, (_, tag) in CATEGORY_TAGS.items():
        if category in categories and tag not in tags:
            tags.append(tag)
        if len(tags) == 5:
            break
    if not 4 <= len(tags) <= 5:
        raise ValueError("Insufficient topic-grounded Reel hashtags")
    return " ".join(tags)


def format_reel_caption(stories, source_urls, *, toronto_date=None):
    """Show ALL seven exact reviewed headlines directly above seven sources.

    The first headline is not given greater editorial priority: every story
    receives one numbered, unabridged line matching its video scene and
    corresponding reporting URL. To fit Instagram's 2,200-character limit,
    trim OPTIONAL introductory copy before ever removing a headline or URL.
    Fail closed if even the minimal caption cannot safely fit.
    """
    if (not isinstance(stories, list) or len(stories) != 7
            or not isinstance(source_urls, list) or len(source_urls) != 7):
        raise ValueError("Seven screened Reel stories and URLs are required")
    if not all(isinstance(s, dict) and s.get("category") in CATEGORY_TAGS and
               isinstance(s.get("headline"), str) and
               0 < len(" ".join(s["headline"].split())) <= 180
               for s in stories):
        raise ValueError("Missing or invalid screened Reel headline")
    if any(not isinstance(url, str) or
           urlsplit(url).scheme != "https" or
           not urlsplit(url).hostname or
           urlsplit(url).username or urlsplit(url).password
           for url in source_urls):
        raise ValueError("Only complete HTTPS publisher citations are allowed")
    if len(set(source_urls)) != 7:
        raise ValueError("Reel source URLs must be distinct")
    topics = _topics(stories)
    if len(topics) < 3:
        raise ValueError("Insufficient coverage for keyword-grounded caption")
    if toronto_date is not None:
        try:
            iso = date.fromisoformat(toronto_date)
            if iso.isoformat() != toronto_date:
                raise ValueError("Noncanonical date")
        except (ValueError, TypeError) as exc:
            raise ValueError("Invalid Toronto caption date") from exc
        date_label = iso.strftime("%b %d").replace(" 0", " ")
    else:
        date_label = None

    headlines = [" ".join(s["headline"].split()) for s in stories]
    headline_block = "\n".join(
        f"{index}. {headline}" for index, headline
        in enumerate(headlines, 1)
    )
    sources_block = "\n".join(
        f"{index}. {url}" for index, url
        in enumerate(source_urls, 1)
    )
    # Keep all seven titles immediately before their original source links.
    # Do not interleave calls to action or other text in these two blocks.
    mandatory = (
        f"📰 Today's 7 headlines:\n{headline_block}\n\n"
        f"Sources (same order):\n{sources_block}\n\n{DISCLAIMER}"
    )
    tags = _hashtags(stories)
    title = f"⚡ {_subject_hook(stories, topics)} — 7 stories in 90 seconds"
    topic_line = " · ".join(topics)
    comment = "💬 Which story should we explain next? Comment 1–7."
    follow = "Follow @marketrevampdaily for the next daily brief."

    # Progressive compact variants preserve every single source and headline.
    # CTA appears BEFORE the seven headlines, never between titles and links.
    openings = (
        f"{title}\n\n"
        f"{date_label + ' · ' if date_label else ''}{topic_line}\n"
        f"{comment}\n{follow}",
        f"{title}\n\n{comment}\n{follow}",
        f"{title}\n\n{follow}",
        title,
        "⚡ MarketRevamp | 7 stories",
    )
    for opening in openings:
        caption = f"{opening}\n\n{mandatory}\n\n{tags}"
        if len(caption) <= MAX_INSTAGRAM_CAPTION:
            return caption
    # Source integrity matters more than optional hashtags if URLs are long.
    compact = f"⚡ MarketRevamp\n\n{mandatory}\n\n#MarketRevamp"
    if len(compact) <= MAX_INSTAGRAM_CAPTION:
        return compact
    # Do not omit or truncate a story/source as an unsafe fallback.
    raise ValueError(
        "Seven complete headlines and original reporting URLs exceed "
        "Instagram caption limit; no Reel release"
    )
