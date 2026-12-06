"""Validate approved R107 headline-first narration against its publisher source.

The reviewed R72 renderer credits the source on each video story card; the
verified Instagram caption contains all seven publisher URLs. Do not force
the obsolete spoken "According to ..." prefix back into the video.

This module is intentionally pure and does not approve uploads or publication.
Its normalization mirrors reel_script.clean_text at pinned R112 commit
7d92f88b9999a46fccb9b4d4aa2364294904598f. The cross-revision CI test
compares this with the actual pinned generator before release.
"""
import re
import unicodedata

_PRONUNCIATIONS = {
    "S&P 500": "S and P five hundred",
    "BTC": "B T C",
    "Nasdaq": "Naz-dak",
    "Anthropic": "an-THROP-ik",
    "OpenAI": "Open A I",
}


def spoken_text(value):
    """Use the exact approved headline/sentence-to-speech normalization."""
    text = str(value or "")
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(\*\*|__|~~|[\x60*_#>])", "", text)
    text = "".join(
        char for char in text
        if unicodedata.category(char) not in {"So", "Sk", "Cc", "Cs"}
        and char not in "\ufe0f\u200d"
    )
    for original, spoken in _PRONUNCIATIONS.items():
        text = re.sub(
            r"(?<!\w)" + re.escape(original) + r"(?!\w)",
            lambda match: spoken, text, flags=re.IGNORECASE
        )
    return " ".join(text.split())


def headline_first_from_source(headline, narration, summary):
    """Require exact headline first; any following words must be source text.

    The R67 source screening separately checks original publisher text and
    headline/summary relevance. We verify the R72 spoken string has not added
    any unsourced claims. No external network calls or policy bypasses.
    """
    if not isinstance(headline, str) or not isinstance(narration, str):
        return False
    if not isinstance(summary, str):
        return False
    lead = spoken_text(headline).strip()
    if not lead:
        return False
    lead = lead if lead.endswith((".", "!", "?")) else lead + "."
    if not narration.startswith(lead):
        return False
    remainder = narration[len(lead):]
    if not remainder:
        return True
    if not remainder.startswith(" "):
        return False
    context = remainder.strip()
    if not context or not (8 <= len(context.split()) <= 30):
        return False
    return context in spoken_text(summary)
