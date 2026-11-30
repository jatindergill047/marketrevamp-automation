"""Approved, extra RSS entry points for the Reel-only seven-story collector.

Each entry keeps the original publisher's article URL. No syndicated mirrors,
social posts, AI-generated reporting, or change to carousel source selection.
R67 still requires seven unique, <=48-hour, source-matched stories.
"""

REEL_EXTRA_FEEDS = {
    "TechCrunch Latest": ("https://techcrunch.com/feed/", "Technology"),
    "CNBC Technology": ("https://www.cnbc.com/id/19854910/device/rss/rss.html", "Technology"),
    "BBC Economy": ("https://feeds.bbci.co.uk/news/business/economy/rss.xml", "Markets"),
}
