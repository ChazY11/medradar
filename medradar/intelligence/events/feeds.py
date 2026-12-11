"""Which feeds we read, and which lane each one feeds.

**Why this is not inside a tool.** `feed_head_check` first held `LANE_OF_SOURCE` and `all_feeds()`. R54 then needed
both from `verification_coverage`, and `from tools.ops.feed_head_check import ...` fails when a script is run directly -
Python puts the *script's directory* on `sys.path`, not the checkout root - so the estimator silently returned `{}` and
`news_mdo` fell back to a 12-hour floor while the tool had measured an 8-day rhythm. The failure was invisible: the
run looked fine, only the ruler was wrong.

Same lesson as the shared step map (R48): knowledge that two tools need lives in the package, not in one tool.
"""
from __future__ import annotations

#: 每条 feed 属于哪条车道。**尺子必须跟着车道走**：
#: `leads` 车道（`news_rss.lead_events`）只把交易类标题写成事件，所以它的上游头部只能算「符合交易过滤的条目」；
#: `media` 车道（`rss_media`）按器械相关性收录条目，绝大多数条目都会入库，所以它的上游头部就是原始头部。
LANE_OF_SOURCE: dict[str, str] = {
    "news_prnews_health": "leads",
    "news_mdo": "leads",
    "news_medtechdive": "leads",
    "news_devicetalks": "media",
    "news_mpo": "media",
    "news_odt": "media",
    "news_medcity": "media",
}


def all_feeds() -> dict[str, str]:
    """Every configured feed from **both** registries: the call lanes and the media lane."""
    from medradar.intelligence.events.news_rss import FEEDS as LEADS
    from medradar.intelligence.events.rss_media import FEEDS as MEDIA

    feeds = dict(LEADS)
    for entry in MEDIA:
        source_id = str(entry.get("source_id") or "")
        url = str(entry.get("url") or "")
        if source_id and url:
            feeds[source_id] = url
    return feeds
