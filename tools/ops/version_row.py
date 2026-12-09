"""The `observation_version` row that a direct observation write owes its ledger.

Round 581. **Six `scan_*.py` writers inserted into `observation` and never into `observation_version`.**

They set `latest_version_id` to the content digest — which is the right *intent*, since the ledger already builds
version ids as `observation_id + 32 hex characters` — but never inserted the row that id points at. Measured
2026-12-09 in production:

    observation                       68,171
    latest_version_id -> missing row   1,200   (1.76%)
    of which: uspto_patents 800, usaspending_procurement 300, cninfo 62, mhra 11, ...

`radar_health.py` reported `ledger_integrity FAIL / CRITICAL` on every run because of it, and the observation table
declares `latest_version_id NOT NULL`, so the row cannot simply be pointed at nothing. The version row has to exist.

**The payload is reconstructed, and says so.** These writers keep the fields they mined (title, url, dates) and not
the upstream document, so the JSON here is built from the observation row itself and carries `"reconstructed": true`
with the reason. A reader — or an audit — can therefore tell a synthesised payload from one captured at the source.

Why a shared function rather than twelve lines in each file: the six writers differ in which fields they pass to
`INSERT INTO observation`, but the version row is identical, and six copies of it would drift the way the archive
block and the judgement block did.
"""

from __future__ import annotations

import json
from typing import Any, Mapping


def insert_version_row(connection: Any, *, observation_id: str, version_id: str, captured_at: str,
                       run_id: str, source_id: str, record: Mapping[str, Any]) -> None:
    """Write the one version row for a freshly inserted observation.

    `record` is the field map the caller already assembled for the observation; it becomes the payload so that
    nothing is claimed that was not stored. `adapter_version` names this writer so a later audit can tell which
    code path produced the row.
    """
    payload = dict(record)
    payload["reconstructed"] = True
    payload["note"] = ("payload rebuilt from the observation row: this writer stores the mined fields, "
                       "not the upstream document")
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    connection.execute(
        """INSERT INTO observation_version (
               version_id, observation_id, version_seq, captured_at, change_state, content_hash,
               payload, payload_bytes, changed_fields, source_updated_at, run_id, adapter_version)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (version_id, observation_id, 1, captured_at, "NEW", version_id,
         text, len(text.encode("utf-8")), None, None, run_id, f"scan-{source_id}-1"),
    )


__all__ = ["insert_version_row"]
