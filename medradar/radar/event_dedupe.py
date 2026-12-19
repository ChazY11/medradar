"""Safe event deduplication by explicit source + external identity key."""
from __future__ import annotations
import json
from typing import Any

# Only explicit identifiers that a source gives to the same submission/announcement.
ID_FIELDS = ("accession", "announcement_id", "recall_number", "res_event_number", "notice_id")


def dedupe_key(event: dict[str, Any]) -> str:
    """Return a same-source identity key, or "" when no explicit identifier exists.

    A shared title is NOT a duplicate: different filings/announcements can share one.
    Cross-source records are never collapsed here (e.g. HKEX and SEC carrying the same
    accession are different observations with different evidence URLs).
    """
    source = str(event.get("source_id") or event.get("source") or "").strip()
    if not source:
        return ""
    extra = event.get("extra_json") or event.get("extra") or {}
    if isinstance(extra, str):
        try:
            extra = json.loads(extra)
        except (TypeError, ValueError):
            extra = {}
    if not isinstance(extra, dict):
        return ""
    for field in ID_FIELDS:
        value = str(extra.get(field) or "").strip()
        if value:
            return f"{source}:{field}:{value}"
    return ""
