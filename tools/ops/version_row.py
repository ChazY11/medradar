"""The two rows a direct observation write owes its ledger.

Round 581/582. **Six `scan_*.py` writers inserted into `observation` and neither of the tables that describe it.**

Round 581 added the `observation_version` row. This round found two defects in that fix and one it missed:

1. **The version id was wrong.** I copied the writer's `digest` (64 chars) as `version_id`. The ledger's own rule
   (`medradar/radar/records.py`) is `sha256(f"{observation_id}|{digest}")[:32]`. Measured after round 581: 68,316
   version rows of length 32 and **1,200 of length 64** — mine. An id in the wrong shape still joins, which is why
   `ledger_integrity` passed; it just does not match anything the ledger would ever generate.
2. **No `observation_change` row.** `_insert_change` writes one per version, and 68,316 change rows exist for 68,171
   observations — but **none of the 1,200** reconstructable ones had any. `ledger_integrity`'s `orphan_changes` check
   asks the opposite question (a change row with no observation), so a missing change row is invisible to it.
3. The change row needs eighteen columns, most of which the caller already has in the observation it just inserted.

So this module reads the observation row back and derives both rows from it. The caller supplies identity only;
nothing is duplicated at six call sites, and the hash formulas are the ledger's, spelled out here because
`_change_id` is private.

**The payload is reconstructed, and says so.** These writers keep the fields they mined and not the upstream
document, so `payload` carries `"reconstructed": true` with the reason. An audit can therefore tell a synthesised
payload from one captured at the source.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

_MISSING = object()


def canonical_observation_id(source: str, source_record_id: str) -> str:
    """The ledger's observation identity — `records.observation_id`, spelled out for direct writers.

    **Round 721. Six writers derived their own id from `sha256(source|record_id|payload)[:32]`.** The ledger
    derives it from `sha256(source|record_id)[:32]` — the payload is the *content hash*, not part of identity.
    Two derivations mean the ledger can never find those rows: `record_observation()` computes the canonical id,
    finds nothing, and its `INSERT OR IGNORE` is silently discarded by `UNIQUE(source, source_record_id)`.

    Measured on production `radar.db` 2026-12-11: 1,357 of 82,426 observations carried a non-canonical id
    (uspto_patents 830 · usaspending_procurement 304 · epo_publication_server 121 · cninfo_announcements 63 ·
    mhra_alerts 12 · news_mpo 10 · news_odt 10 · health_canada 3 · news_devicetalks 3 · news_medcity 1).
    The first `reclassify:radar-rules-2026.11.3` pass then wrote a version, a change row and a status row under
    each canonical id it could not see, and wrote them again on every pass because the observation stayed stale:
    **542,605 orphan change rows, 623,674 orphan status rows, 500 orphan versions**, and `ledger_integrity=FAIL`
    that could never clear. The count grew with every batch, not with every event.

    One definition, imported by every direct writer, is the fix. `tools/ops/repair_observation_ids.py` migrated
    the rows that were written the other way; the ledger now refuses to write history for a row it cannot see
    (`ledger.LedgerIdentityConflict`).
    """
    return hashlib.sha256(f"{source}|{source_record_id}".encode("utf-8")).hexdigest()[:32]


def version_id_for(observation_id: str, digest: str) -> str:
    """The ledger's version identity — `records.version_id`, which is 32 hex characters."""
    return hashlib.sha256(f"{observation_id}|{digest}".encode("utf-8")).hexdigest()[:32]


def change_id_for(observation_id: str, state: str, observed_at: str) -> str:
    """The ledger's change identity — `ledger._change_id`, which is private there."""
    return hashlib.sha256(f"{observation_id}|{state}|{observed_at}".encode()).hexdigest()[:32]


def insert_version_row(connection: Any, *, observation_id: str, digest: str, captured_at: str,
                       run_id: str, extra: dict[str, Any] | None = None) -> str:
    """Write the version row and the NEW change row for one freshly inserted observation.

    Reads the observation back rather than trusting the caller, so the change row carries what was actually stored.
    Returns the version id, which the caller has already written into `observation.latest_version_id`.
    """
    row = connection.execute(
        "SELECT source, source_record_id, record_type, title, source_url, event_at, event_at_precision,"
        " published_at, published_at_precision, source_updated_at, first_observed_at, discovery_phase,"
        " content_hash FROM observation WHERE observation_id = ?", (observation_id,)).fetchone()
    if row is None:
        # The observation was rolled back or never committed. Writing a version for it would be the same lie in a
        # new place; say nothing and let the caller's counter stay honest.
        return ""
    (source, source_record_id, record_type, title, url, event_at, event_at_prec,
     published, published_prec, source_updated, first_observed, phase, content_hash) = row

    version = version_id_for(observation_id, digest)

    payload = {
        "source": source,
        "source_record_id": source_record_id,
        "record_type": record_type,
        "title": title or "",
        "url": url or "",
        "event_date": event_at,
        "published_at": published,
        "first_observed_at": first_observed,
        "discovery_phase": phase or "",
        "content_hash": content_hash,
        "reconstructed": True,
        "note": ("payload rebuilt from the observation row: this writer stores the mined fields, "
                 "not the upstream document"),
    }
    if extra:
        payload.update(extra)
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)

    # Round 614. **A unique-constraint error that names its columns and not its values cannot be investigated.**
    #
    # Measured 2026-12-10: `scan_patents_epo.py --store` died with
    #
    #     sqlite3.IntegrityError: UNIQUE constraint failed:
    #       observation_version.observation_id, observation_version.content_hash
    #
    # and nothing else. `record_observations` uses `INSERT OR IGNORE` for `observation` but this writer used a
    # plain `INSERT`, so when the observation already existed the first insert was silently skipped while this one
    # raised — and the raised message did not say *which* row, so three attempts could not tell a duplicate from a
    # collision. `OR IGNORE` makes the two writers agree: a version row that already exists is not an error, it is
    # the same version. The exception now carries both values so the next reader starts with facts.
    try:
        connection.execute(
            """INSERT OR IGNORE INTO observation_version (
                   version_id, observation_id, version_seq, captured_at, change_state, content_hash,
                   payload, payload_bytes, changed_fields, source_updated_at, run_id, adapter_version)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (version, observation_id, 1, captured_at, "NEW", content_hash,
             text, len(text.encode("utf-8")), None, source_updated, run_id, f"scan-{source}-1"),
        )
    except sqlite3.IntegrityError as error:
        raise sqlite3.IntegrityError(
            f"observation_version rejected observation_id={observation_id} "
            f"content_hash={str(content_hash)[:16]}… version_id={version} run_id={run_id}: {error}"
        ) from error
    connection.execute(
        """INSERT INTO observation_change (
               change_id, observation_id, source, change_state, observed_at, version_id,
               previous_version_id, changed_fields, first_observed_at, event_at, event_at_precision,
               published_at, published_at_precision, record_type, title, url, run_id, discovery_phase)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (change_id_for(observation_id, "NEW", captured_at), observation_id, source, "NEW", captured_at,
         version, None, None, first_observed, event_at, event_at_prec or "unknown",
         published, published_prec or "unknown", record_type, title, url, run_id, phase),
    )
    # Round 582b. **The pointer, not just the row.**
    #
    # Measured in an empty store after round 582: the version row was written with the ledger's 32-character id
    # (`8816133f…`) and `observation.latest_version_id` still held the writer's 64-character digest
    # (`3a58a924…ef6ba2fd…`), because the INSERT that set it runs before this function and nothing updated it after.
    # `ledger_integrity` then reported one orphan version: a version row whose id no observation points at.
    #
    # So the update belongs here: this function is the only place that knows the correct id.
    connection.execute("UPDATE observation SET latest_version_id = ? WHERE observation_id = ?",
                       (version, observation_id))
    return version


__all__ = ["insert_version_row", "version_id_for", "change_id_for", "canonical_observation_id"]
