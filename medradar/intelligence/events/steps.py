"""Which chain step produces which event source.

**Why this exists as one table.** On 2026-12-11 the same mapping was about to be written for the second time: R44 taught
`cadence_audit` that `openfda_recall` rides the `openfda` step (one chain run writes a row per sub-source, so per-row
gaps measure seconds), and two rounds later `verification_coverage` needed the identical fact for the news feeds and
did not have it. A fact copied into a second tool is a fact the second tool will get wrong.

The labels below come from `deploy/intel/scan_events.sh`, where each `step <label>` line is the name that lands in
`events_scan.jsonl`:

    step openfda      -> openfda_510k / openfda_recall / openfda_maude / openfda_pma
    step news         -> news_mdo and the other lead feeds scanned by scan_news_leads.py
    step rss_media    -> the RSS media feeds scanned by scan_rss_media.py
    step patents      -> uspto_patents
    step cninfo       -> cninfo_announcements
    step mhra         -> mhra_alerts
    step sec_edgar    -> sec_edgar (its own step, same name)

A source absent from this table either has its own step of the same name or is not produced by the chain at all - both
cases must be reported as unknown rather than guessed.
"""
from __future__ import annotations

#: event `source_id` -> the chain step label it rides.
STEP_OF_SOURCE: dict[str, str] = {
    "openfda_510k": "openfda",
    "openfda_recall": "openfda",
    "openfda_maude": "openfda",
    "openfda_pma": "openfda",
    "news_mdo": "news",
    "news_prnews_health": "news",
    "news_medtechdive": "news",
    "news_medcity": "news",
    # 企业新闻中心（`company_ir.py`）与行业媒体走**同一个扫描器**（`scan_news_leads.py`），
    # 因此也骑 `news` 这一步：账本里没有单独的 `company_ir` 行，别去找。
    "ir_bostonscientific": "news",
    "ir_medtronic": "news",
    "ir_abbott": "news",
    "ir_jnj": "news",
    "news_devicetalks": "rss_media",
    "news_mpo": "rss_media",
    "news_odt": "rss_media",
    "uspto_patents": "patents",
    "cninfo_announcements": "cninfo",
    "mhra_alerts": "mhra",
    "sec_edgar": "sec_edgar",
}


def step_for(source_id: str) -> str:
    """The step label for a source; its own name when it runs as its own step."""
    return STEP_OF_SOURCE.get(source_id, source_id)
