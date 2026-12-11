"""Sources we deliberately stopped producing - with the measurement that justified it.

**Why a registry instead of silently deleting them.** Their historical events stay in the ledger (history is not
rewritten), so a coverage or head-check tool will keep finding the source and has to say *something* about it. If that
something is "orphan / no adapter", the next reader reasonably concludes a producer is missing and goes looking for
the bug. It is not missing; it was retired on evidence, and the evidence belongs next to the decision.

Measured 2026-12-11, `news_medcity`:

    https://medcitynews.com/feed/   31 items   0 pass `is_device_headline`

Its headlines that day were payer/health-IT/pharma business (Aetna autism care, Medscape AI, prior authorization,
Zocdoc + OpenAI, Sanofi R&D cuts). Not a device feed. Keeping it would have diluted the B-network, which is the same
reason recorded when a non-device media feed was previously removed from `rss_media.FEEDS`.
"""
from __future__ import annotations

#: event `source_id` -> why we stopped producing it, when, and on what evidence.
RETIRED_SOURCES: dict[str, dict[str, str]] = {
    "news_medcity": {
        "retired_on": "2026-12-11",
        "reason": "健康 IT / 支付方 / 药企商业媒体，不是器械源",
        "evidence": "https://medcitynews.com/feed/ 当日 31 条，is_device_headline 命中 0 条；"
                    "标题为 Aetna 自闭症护理、Medscape AI、预授权、Zocdoc×OpenAI、Sanofi 研发收缩",
        "kept": "历史 1 条事件保留（不改写历史）；不再生产新事件，也不再计入陈旧与孤儿",
    },
}


def is_retired(source_id: str) -> bool:
    return source_id in RETIRED_SOURCES


def retired_reason(source_id: str) -> str:
    entry = RETIRED_SOURCES.get(source_id) or {}
    return f"{entry.get('reason', '')}（{entry.get('retired_on', '')}）" if entry else ""
