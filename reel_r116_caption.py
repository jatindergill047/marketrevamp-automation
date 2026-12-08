"""Source-grounded, scannable MarketRevamp Reel captions (R117).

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
    """Preview 1-3 exact headlines; always retain seven original source URLs.

    Shorter fallback variants only remove optional promotional prose, never
    original reporting citations or publisher-disclaimer text. The upstream
    R84 release gate verifies headline/source/date/URL integrity separately.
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
    title = f"⚡ {_subject_hook(stories, topics)} — 7 stories in 90 seconds"
    topic_line = " · ".join(topics)
    sources_text = "\n".join(
        f"{i}. {url}" for i, url in enumerate(source_urls, 1)
    )
    footer = (
        f"Sources (original reporting):\n{sources_text}\n\n"
        f"{DISCLAIMER}\n\n{_hashtags(stories)}"
    )
    comment = "💬 Which story should we explain next? Comment 1–7."
    follow = "Follow @marketrevampdaily for the next daily brief."

    # Prefer useful editorial previews; never shorten headline claims.
    # Keep links last, because they are citation data rather than the hook.
    for number, with_context, with_comment, with_follow in (
        (3, True, True, True),
        (2, True, True, True),
        (2, False, True, False),
        (1, False, True, False),
        (1, False, False, False),
    ):
        body = []
        if with_context:
            body.append(
                f"{date_label + ' · ' if date_label else ''}"
                f"AI, tech, crypto & markets: source-linked news."
                if len(topics) == 4 else
                f"{date_label + ' · ' if date_label else ''}"
                f"{topic_line}: source-linked news."
            )
        body.extend(f"{i}. {headline}" for i, headline
                    in enumerate(headlines[:number], 1))
        if with_context and number < 7:
            body.append(f"+ {7-number} more stories in the Reel.")
        if with_comment:
            body.append(comment)
        if with_follow:
            body.append(follow)
        candidate = f"{title}\n\n" + "\n".join(body) + f"\n\n{footer}"
        if len(candidate) <= MAX_INSTAGRAM_CAPTION:
            return candidate
    # Last resort for unusually long publisher URLs: exact headline only.
    candidate = f"⚡ {headlines[0]}\n\n{footer}"
    if len(candidate) <= MAX_INSTAGRAM_CAPTION:
        return candidate
    raise ValueError("Seven original reporting URLs exceed Instagram caption limit")
