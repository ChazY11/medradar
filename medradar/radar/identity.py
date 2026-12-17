"""Which record an event is about: one module, standard library only.

`api.py` needs this to answer a request; the offline test suite needs it without fastapi installed; a future
backfill tool needs it without a web stack. So it lives here, and `api.py` imports it.

Measured 2026-12-11 on production: 1,827 of 1,956 events (93.4%) carry one of these keys. My first two counts
said 15.8% and 63.0% because they searched for the identifiers I expected rather than the ones the sources write -
`pma_number`, `recall_number`, `mdr_report_key`, `accession`, `project_num`, `announcement_id`, `news_id`.
"""
from __future__ import annotations

import json
import re
from typing import Any

#: Order matters: the first match wins, so a 510(k) record that also carries a PMA number reports as 510(k)
#: every time rather than depending on dict iteration.
IDENTITY_KEYS: tuple[tuple[str, str], ...] = (
    ("k_number", "510k"), ("pma_number", "pma"), ("recall_number", "recall"),
    ("mdr_report_key", "mdr"), ("patent_id", "patent"), ("project_num", "nih_project"),
    ("accession", "sec_accession"), ("announcement_id", "cninfo"), ("news_id", "news"),
    ("company_key", "company"), ("contract_id", "contract"), ("document_number", "document"),
    ("notice_id", "notice"),
)

#: Where a resolvable number can be looked up. Built rather than stored, so a stale URL cannot be copied into a
#: payload; each entry is the public register's own lookup, not ours.
IDENTITY_URLS: dict[str, str] = {
    "510k": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID={value}",
    "pma": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id={value}",
    "recall": "https://api.fda.gov/device/recall.json?search=product_res_number:%22{value}%22",
    "mdr": ("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm"
            "?mdrfoi__id={value}"),
    "patent": "https://patents.google.com/patent/US{value}",
    "nih_project": "https://reporter.nih.gov/project-details/{value}",
}

#: Sources whose records have no number by nature. Named so a coverage count does not charge them as a failure
#: to copy a number that does not exist - the two problems have different fixes.
MEDIA_SOURCES = ("mhra_alerts",)
MEDIA_PREFIXES = ("news_",)


def is_media_source(source_id: str) -> bool:
    return source_id in MEDIA_SOURCES or any(source_id.startswith(p) for p in MEDIA_PREFIXES)


def identity_of(extra_json: str, source_id: str) -> dict[str, Any]:
    """The first resolvable identifier this event carries, and what kind of thing it identifies."""
    try:
        extra = json.loads(extra_json or "{}")
    except (TypeError, ValueError):
        extra = {}
    if not isinstance(extra, dict):
        extra = {}
    for key, kind in IDENTITY_KEYS:
        value = extra.get(key)
        if not value:
            continue
        text = str(value).strip()
        if kind == "pma":
            parts = re.split(r"[:/]", text, maxsplit=1)
            base = parts[0].upper()
            suffix = parts[1].upper() if len(parts) > 1 else ""
            if suffix and not suffix.startswith("S"):
                suffix = "S" + suffix
            if suffix in ("S0", "S000"):
                suffix = ""
            supplement = str(extra.get("supplement_number") or "").strip().upper()
            if supplement and supplement not in ("0", "S000"):
                if not supplement.startswith("S"):
                    supplement = "S" + supplement
                suffix = "" if base.endswith(supplement) else supplement
            elif supplement:
                suffix = ""
            text = base + suffix
        template = IDENTITY_URLS.get(kind)
        return {"kind": kind, "key": key, "value": text,
                "url": template.format(value=text) if template else ""}
    return {"kind": "media" if is_media_source(source_id) else "none",
            "key": "", "value": "", "url": ""}
