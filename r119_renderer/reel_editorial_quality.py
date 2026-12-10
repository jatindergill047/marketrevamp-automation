"""Reel-only headline relevance and duplicate-event checks.

A publisher-matched summary can still discuss a tangential paragraph. Keep
only summaries that explain the story headline; never manufacture context.
These are conservative editorial heuristics, not independent fact checking.
"""
import re
from news_quality import story_terms, same_event

ENTITIES = (
    "anthropic", "openai", "google", "meta", "microsoft", "apple", "nvidia",
    "amazon", "tesla", "bitcoin", "ethereum", "coinbase", "solana",
    "spacex", "kalshi", "instinct", "claude", "chatgpt",
)
EVENT_GROUPS = {
    "ipo": (r"\bipo\b", r"\bpublic offering\b", r"\bpublic debut\b"),
    "earnings": (r"\bearnings\b", r"\bquarterly results?\b", r"\bprofits?\b"),
    "funding": (r"\bfunding\b", r"\braises?\b", r"\bfinancing\b"),
    "regulatory": (r"\bregulation\b", r"\bregulators?\b", r"\blawsuit\b"),
    "acquisition": (r"\bacquires?\b", r"\bacquisition\b", r"\bmerger\b"),
}


def event_groups(headline):
    value = str(headline or "").casefold()
    return {name for name, phrases in EVENT_GROUPS.items()
            if any(re.search(pattern, value) for pattern in phrases)}


_FED = re.compile(r"\b(?:fed|federal reserve|fomc)\b", re.I)
_RATES = re.compile(r"\b(?:interest rates?|rate hikes?|rate cuts?)\b", re.I)
_HIKE = re.compile(r"\b(?:hike|hikes|hiked|raise|raises|raised|raising|increase|increases|increased|higher borrowing costs)\b", re.I)
_CUT = re.compile(r"\b(?:cut|cuts|cutting|reduce|reduces|reduced|lower borrowing costs)\b", re.I)
_MONTH = re.compile(r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b", re.I)


def _same_fed_rate_event(first, second):
    """Catch alternate-angle Fed decision coverage without merging opposing events.

    Avoid treating all macro headlines as duplicate: direction and explicit
    calendar months must match. Different issuer or non-rate Fed coverage
    is not enough. This guards the Dec 7 duplicated rate-hike event.
    """
    a, b = str(first or ""), str(second or "")
    if not (_FED.search(a) and _FED.search(b) and
            _RATES.search(a) and _RATES.search(b)):
        return False
    a_months = {m.casefold() for m in _MONTH.findall(a)}
    b_months = {m.casefold() for m in _MONTH.findall(b)}
    if a_months and b_months and a_months.isdisjoint(b_months):
        return False
    return any(x.search(a) and x.search(b) for x in (_HIKE, _CUT))


def same_reel_event(first, second):
    if same_event(first, second) or _same_fed_rate_event(first, second):
        return True
    a = str(first or "").casefold()
    b = str(second or "").casefold()
    shared_entities = {e for e in ENTITIES if re.search(r"\b"+e+r"\b", a)
                       and re.search(r"\b"+e+r"\b", b)}
    # Do not repeat the same named company or asset across a seven-story Reel.
    return bool(shared_entities)


def summary_supports_headline(headline, summary):
    """Reject on-screen articles lacking meaningful headline connection.

    The synonym bridge for prediction markets is explicit: publisher coverage
    can describe CFTC/Kalshi without repeating 'prediction markets'.
    """
    if not isinstance(summary, str) or not isinstance(headline, str):
        return False
    if not headline.strip() or len(summary.split()) < 30:
        return False
    anchor = story_terms(headline) - {"your", "here", "are", "can", "out", "top"}
    supported = story_terms(summary)
    if anchor & supported:
        return True
    if re.search(r"\bprediction markets?\b", headline, re.I) and        re.search(r"\b(?:kalshi|cftc|event contracts?)\b", summary, re.I):
        return True
    return False


def reel_story_guard(article, already_selected):
    """Return False to try the next publisher-screened candidate."""
    headline = article.get("title", "")
    summary = article.get("summary", "")
    if not summary_supports_headline(headline, summary):
        return False
    return not any(same_reel_event(headline, old.get("title", ""))
                   for old in already_selected)
