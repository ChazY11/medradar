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
#:
#: 企业新闻中心（`company_ir.FEEDS`）用的是**同一把尺**：它们的条目同样由 `news_rss.lead_events` 转成事件，
#: 所以车道值仍是 `leads`。「这条是企业自己说的」这一区别不放在车道里——车道回答「怎么量」，来源回答
#: 「谁说的」。它记在证据上（`Evidence.source_type == "company_ir"`）与 `extra["feed"]`（`ir_` 前缀），
#: 判据只有 `company_ir.is_company_ir()` 一处。
LANE_OF_SOURCE: dict[str, str] = {
    "news_prnews_health": "leads",
    "news_mdo": "leads",
    "news_medtechdive": "leads",
    "news_devicetalks": "media",
    "news_mpo": "media",
    "news_odt": "media",
    "news_medcity": "media",
    "ir_bostonscientific": "leads",
    "ir_medtronic": "leads",
    "ir_abbott": "leads",
    "ir_jnj": "leads",
}


def all_feeds() -> dict[str, str]:
    """Every configured feed from **all three** registries: media leads, company IR and the media lane."""
    from medradar.intelligence.events.company_ir import FEEDS as COMPANY_IR
    from medradar.intelligence.events.news_rss import FEEDS as LEADS
    from medradar.intelligence.events.rss_media import FEEDS as MEDIA

    feeds = dict(LEADS)
    # 企业自己的新闻中心是一条独立登记表：不并进来，`feed_head_check` / `verification_coverage` /
    # `feed_frontier` 三把尺子都不会量它——那正是「配了地址、从没跑过」的静默零条形状。
    feeds.update(COMPANY_IR)
    for entry in MEDIA:
        source_id = str(entry.get("source_id") or "")
        url = str(entry.get("url") or "")
        if source_id and url:
            feeds[source_id] = url
    return feeds
