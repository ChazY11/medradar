"""The third leg: does this device actually appear in the failure corpus?

Why the first attempt failed
----------------------------
The chain 510(k) document -> device -> DUNS was finished, and then it stopped: matching
``device.model_number`` exactly against MAUDE returned **0 events for all three samples**. That
looked like "these models never failed", which would have been a false and comfortable conclusion.

The real cause is that ``model_number`` in MAUDE is free-text and most manufacturers leave it
empty: measured on product code DQY, only **944 of 999** sampled reports carried one. Exact model
matching against a field that is usually blank is not a query, it is a coin flip.

What this module does instead
-----------------------------
Same pattern as the premarket bridge, which worked: **sweep once at a coarse key, then join
locally.**

* coarse key = product code. It is a controlled vocabulary, always present, and a product code
  with 42,296 events is cheap to walk at 999 rows a page.
* the sweep writes one row per (product code, normalised model, normalised brand), and from then
  on a device is matched locally with no further requests.
* model match is reported separately from brand match, because they mean different things: the
  same model number failing is this device; the same brand failing is this manufacturer's
  family, which is a weaker claim and must not be presented as the same one.

Storage
-------
A derived lookup index in ``reference.db``, beside ``assignee_alias``. It is explicitly **not**
the event ledger: ``radar.db`` remains the authoritative, bitemporal record. This table exists
only so that "has this device failed, and how often" is a local question.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Mapping, Sequence

EVENTS_ENDPOINT = "https://api.fda.gov/device/event.json"
#: MAUDE payloads are heavy. Measured: a 999-row page of ``device/event`` is about **9 MB**, and
#: one arrived truncated (5,209,171 of 8,852,529 bytes) which is what made the first sweep die.
#: 250 rows is ~2.2 MB, survives a flaky link, and costs only four times the request count on a
#: budget that has room for it (240 requests/minute anonymous).
PAGE_SIZE = 250
#: A product code with tens of thousands of events does not need all of them to answer "has this
#: model failed". Forty pages is 10,000 recent events, far past the point where a count stops
#: meaning anything different.
DEFAULT_MAX_PAGES_PER_CODE = 40
DEFAULT_SINCE = "2015-01-01"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS maude_failure_index (
    product_code  TEXT NOT NULL,
    model_norm    TEXT NOT NULL,
    brand_norm    TEXT,
    event_type    TEXT,
    date_received TEXT,
    PRIMARY KEY (product_code, model_norm, event_type, date_received)
);
CREATE INDEX IF NOT EXISTS idx_failure_model ON maude_failure_index(model_norm);
CREATE INDEX IF NOT EXISTS idx_failure_brand ON maude_failure_index(brand_norm);
"""


def ensure_schema(reference) -> None:
    reference.conn.executescript(_SCHEMA)
    reference.conn.commit()


def normalise_model(text: str) -> str:
    """Uppercase alphanumerics only.

    Models arrive as ``EPD6AB252``, ``GalaxyStar-WR-14-B4``, ``11504D``, ``Rev C``. A human would
    call the first and third identical whether or not the label prints a hyphen, so separators go.
    Deliberately not fuzzy: a near-miss on a model number is a wrong device.
    """
    return re.sub(r"[^A-Z0-9]+", "", str(text or "").upper())


def normalise_brand(text: str) -> str:
    return re.sub(r"[^A-Z0-9]+", " ", str(text or "").upper()).strip()


@dataclass
class FailureIndexStats:
    product_codes: int = 0
    pages: int = 0
    events_seen: int = 0
    rows_written: int = 0
    rows_skipped: int = 0
    per_code: dict[str, int] = field(default_factory=dict)
    stop_reason: str | None = None

    def summary(self) -> dict[str, Any]:
        return {
            "product_codes": self.product_codes,
            "pages": self.pages,
            "events_seen": self.events_seen,
            "rows_written": self.rows_written,
            "rows_skipped": self.rows_skipped,
            "per_code": self.per_code,
            "stop_reason": self.stop_reason,
        }


SWEEP_SCHEMA = """
CREATE TABLE IF NOT EXISTS failure_sweep (
    product_code  TEXT PRIMARY KEY,
    swept_at      TEXT NOT NULL,
    events_seen   INTEGER NOT NULL DEFAULT 0,
    rows_written  INTEGER NOT NULL DEFAULT 0
);
"""


def ensure_sweep_table(reference) -> None:
    reference.conn.executescript(SWEEP_SCHEMA)


def record_sweep(reference, code: str, *, events: int, rows: int, at: str | None = None) -> None:
    """Remember that a code was looked at, even when it had nothing in it.

    Measured on a real sweep of three codes: two events seen, zero rows written, and the code stayed
    in the pending list because `swept_codes` was derived from the index rows. A product code that
    genuinely has no failure reports is then indistinguishable from one nobody has checked, and the
    published coverage can never reach the register's total. The sweep record separates "we looked and
    found nothing" from "we have not looked".
    """
    from .records import utc_now_iso

    ensure_sweep_table(reference)
    reference.conn.execute(
        "INSERT OR REPLACE INTO failure_sweep (product_code, swept_at, events_seen, rows_written)"
        " VALUES (?,?,?,?)",
        (str(code), at or utc_now_iso(), int(events), int(rows)))
    reference.conn.commit()


def sweep_state(reference) -> dict[str, Any]:
    """How many codes have been checked, and how many of those were empty."""
    try:
        # No `ensure_sweep_table` here: a reader must not run DDL (rounds 152 and 154 removed it from eleven
        # helpers; this one was spelled `ensure_sweep_table` and the sweep missed it).
        row = reference.conn.execute(
            "SELECT COUNT(*), SUM(CASE WHEN rows_written = 0 THEN 1 ELSE 0 END), MAX(swept_at)"
            " FROM failure_sweep").fetchone()
    except Exception:  # noqa: BLE001 - no table yet
        return {"swept": 0, "empty": 0, "last_swept_at": None}
    return {"swept": int(row[0] or 0), "empty": int(row[1] or 0),
            "last_swept_at": row[2]}


def build_failure_index(fetcher, reference, product_codes: Sequence[str], *,
                        since: str = DEFAULT_SINCE,
                        max_pages_per_code: int = DEFAULT_MAX_PAGES_PER_CODE,
                        page_size: int = PAGE_SIZE,
                        progress: Callable[[FailureIndexStats], None] | None = None
                        ) -> FailureIndexStats:
    """Walk the failure corpus once per product code and record what can be joined locally."""
    from .http import OPENFDA_MAX_SKIP, with_openfda_key

    ensure_schema(reference)
    stats = FailureIndexStats()
    limit = min(int(page_size), PAGE_SIZE)
    cursor = reference.conn.cursor()

    for code in product_codes:
        stats.product_codes += 1
        search = (f'device.device_report_product_code:"{code}" '
                  f"AND date_received:[{since} TO 9999-12-31]")
        written_before = stats.rows_written
        events_before = stats.events_seen
        skip = 0
        pages_for_code = 0
        while pages_for_code < max_pages_per_code:
            if skip > OPENFDA_MAX_SKIP:
                # Deep paging is capped; the code already has more history than the index needs.
                break
            params = with_openfda_key({"search": search, "limit": limit, "skip": skip,
                                       "sort": "date_received:desc"})
            data = fetcher.get_json(EVENTS_ENDPOINT, params=params, allow_not_found=True)
            if not data:
                break
            rows = [row for row in (data.get("results") or []) if isinstance(row, dict)]
            if not rows:
                break
            stats.events_seen += len(rows)
            stats.pages += 1
            pages_for_code += 1
            for event in rows:
                event_type = str(event.get("event_type") or "").strip() or None
                received = str(event.get("date_received") or "").strip()[:10] or None
                for device in (event.get("device") or []):
                    if not isinstance(device, Mapping):
                        continue
                    model = normalise_model(device.get("model_number"))
                    if not model:
                        # No model number: nothing can be joined to it later, so it is counted
                        # rather than stored. This is the field that made exact matching useless.
                        stats.rows_skipped += 1
                        continue
                    brand = normalise_brand(device.get("brand_name")) or None
                    try:
                        cursor.execute(
                            "INSERT OR IGNORE INTO maude_failure_index "
                            "(product_code, model_norm, brand_norm, event_type, date_received) "
                            "VALUES (?,?,?,?,?)",
                            (str(code), model, brand, event_type, received),
                        )
                        stats.rows_written += 1
                    except Exception:  # noqa: BLE001
                        stats.rows_skipped += 1
            reference.conn.commit()
            skip += len(rows)
            if len(rows) < limit:
                break
        stats.per_code[str(code)] = stats.rows_written - written_before
        # Record the check itself, not only its yield: a code with no reports is a real answer and
        # must leave the pending list, or the coverage number can never reach the register's total.
        try:
            record_sweep(reference, str(code),
                         events=stats.events_seen - events_before,
                         rows=stats.rows_written - written_before)
        except Exception:  # noqa: BLE001 - a sweep that cannot record still returns its rows
            pass
        if progress:
            progress(stats)
        if pages_for_code >= max_pages_per_code:
            stats.stop_reason = f"page cap reached for at least one code ({max_pages_per_code})"
    reference.conn.commit()
    return stats


def failures_for_model(reference, model: str, *, product_codes: Sequence[str] | None = None
                       ) -> dict[str, Any]:
    """How often this exact model appears, split by event type."""
    key = normalise_model(model)
    if not key:
        return {"model": None, "events": 0, "by_type": {}, "method": "none"}
    sql = ("SELECT event_type, COUNT(*) FROM maude_failure_index WHERE model_norm = ?")
    args: list[Any] = [key]
    if product_codes:
        sql += " AND product_code IN (" + ",".join("?" * len(product_codes)) + ")"
        args.extend(str(code) for code in product_codes)
    sql += " GROUP BY event_type"
    try:
        by_type = {str(row[0] or "unknown"): int(row[1])
                   for row in reference.conn.execute(sql, args)}
    except Exception as error:  # noqa: BLE001 - a broken failure index must not take the device page down
        # Measured 2026-11-29: renaming `product_code` made /device return 500 - the core page, killed by an
        # optional dataset. The reader gets "—" and this reason instead.
        return {"model": key, "events": None, "by_type": {}, "method": "unavailable",
                "error": str(error) or type(error).__name__}
    return {"model": key, "events": sum(by_type.values()), "by_type": by_type,
            "method": "model_exact"}


def events_for_codes(reference, product_codes: Sequence[str]) -> dict[str, Any]:
    """How many events sit under these product codes, whoever filed them.

    Round 69. Measured on a real device (POWEReam, codes NKB+HWE): the dossier said 「已扫过的窗口里没有这台设备的失效记录」
    while product code NKB holds **4,106** events in the same index. The brand/model match found nothing because MAUDE's brand
    field is hand-typed; concluding "no failures" from that is the mistake this function exists to prevent.

    A product code is shared by many manufacturers, so this is a **scope**, not this device's history. Callers must say so.
    """
    codes = [str(code) for code in (product_codes or []) if str(code or "").strip()]
    if not codes:
        return {"events": None, "by_type": {}, "codes": [], "reason": "no_product_code"}
    sql = ("SELECT event_type, COUNT(*) FROM maude_failure_index WHERE product_code IN ("
           + ",".join("?" * len(codes)) + ") GROUP BY event_type")
    try:
        by_type = {str(row[0] or "unknown"): int(row[1])
                   for row in reference.conn.execute(sql, codes)}
    except Exception as error:  # noqa: BLE001 - unreadable is not zero
        return {"events": None, "by_type": {}, "codes": codes, "reason": type(error).__name__}
    return {"events": sum(by_type.values()), "by_type": by_type, "codes": codes, "reason": ""}


def failures_for_brand(reference, brand: str, *,
                       product_codes: Sequence[str] | None = None) -> dict[str, Any]:
    """A weaker claim, kept separate: the manufacturer's family, not this device."""
    key = normalise_brand(brand)
    if not key:
        return {"brand": None, "events": 0, "by_type": {}, "method": "none"}
    sql = "SELECT event_type, COUNT(*) FROM maude_failure_index WHERE brand_norm = ?"
    args: list[Any] = [key]
    if product_codes:
        sql += " AND product_code IN (" + ",".join("?" * len(product_codes)) + ")"
        args.extend(str(code) for code in product_codes)
    sql += " GROUP BY event_type"
    try:
        by_type = {str(row[0] or "unknown"): int(row[1])
                   for row in reference.conn.execute(sql, args)}
    except Exception as error:  # noqa: BLE001 - same rule as failures_for_model
        return {"brand": key, "events": None, "by_type": {}, "method": "unavailable",
                "error": str(error) or type(error).__name__}
    return {"brand": key, "events": sum(by_type.values()), "by_type": by_type,
            "method": "brand_exact", "weaker_than_model": True}


def _coverage_uncached(reference) -> dict[str, Any]:
    """What the failure index covers, against the population it can actually reach.

    Measured 2026-11-29: 838 product codes have records, 946 were checked (108 checked and empty), and the
    register holds 5,229 codes in total. The denominator is the **sweepable** set - codes that sit on a device
    with a clearance - because the sweep cannot reach the rest at all. Reporting 838/5,229 as "coverage" would
    make complete coverage of everything reachable look like an 84% gap (the mistake /sources already fixed and
    round 170 reintroduced).
    """
    try:
        with_rows = int(reference.conn.execute(
            "SELECT COUNT(DISTINCT product_code) FROM maude_failure_index").fetchone()[0] or 0)
    except Exception as error:  # noqa: BLE001 - the reason travels
        return {"with_rows": None, "checked": None, "empty": None, "sweepable": None,
                "register": None, "error": str(error) or type(error).__name__}
    census_ok = True
    try:
        from .code_census import product_code_census, swept_codes

        sweepable = len(product_code_census(reference))
        # Round 341 (audit 10/20). **This comment described the wrong thing and cost a round to disprove.**
        # `swept_codes` does not count "every code with a row in the index" - it returns the **census**, the codes
        # that sit on a device with a clearance. Measured on the production store 2026-12-05:
        #
        #     product_code_census = 946      swept_codes = 946      index distinct product_code = 838
        #
        # so `checked` is 946 and `with_rows` is 838, and their difference is the 108 codes that were looked at and
        # found empty. That is the arithmetic the page prints, and it is right; the old sentence sent a reader
        # looking for 946 rows in a table that holds 838 distinct codes.
        checked = len(swept_codes(reference))
    except Exception:  # noqa: BLE001 - without the reachable set the count still stands
        sweepable, checked, census_ok = 0, 0, False
    try:
        state = sweep_state(reference)
    except Exception:  # noqa: BLE001
        state = {}
    if census_ok:
        checked = checked or int(state.get("swept") or 0) or with_rows
    else:
        # Round 341. **The degraded path was printing a self-contradiction.** `sweep_state`'s `swept` field holds
        # 108 on this store - the number of codes checked and found *empty* - and `empty` holds 108 too, so
        # falling back to it produced `checked = 108` beside `empty = 108`: 「已检查 108 个产品码，其中 108 个查了
        # 没有」, i.e. every code checked came back empty. Measured by disabling the census on the production store
        # 2026-12-05. Without the census the honest answer is 「cannot say」, not a pair that contradicts itself.
        checked = None
    empty = int(state.get("empty") or 0)
    try:
        register = int(reference.conn.execute(
            "SELECT COUNT(DISTINCT product_code) FROM product_code_class").fetchone()[0] or 0)
    except Exception:  # noqa: BLE001
        register = 0
    return {"with_rows": with_rows, "checked": checked, "empty": empty,
            "sweepable": sweepable or None, "register": register or None, "error": ""}


def code_windows(reference) -> dict[str, Any]:
    """Do the failure index and the leader table cover the same product codes?

    Both are built from the same census - codes that sit on a device with a clearance - so the answer should be
    "the failure codes are a subset of the leader codes", and measured 2026-11-29 it is: 838 vs 946, intersection
    838, and nothing in the failure index outside the leader table. Audit 17 flagged this as two windows that
    might disagree; the check turns the suspicion into a number that fails loudly if a future run breaks it.
    """
    try:
        leader = {str(row[0]) for row in reference.conn.execute(
            "SELECT DISTINCT code FROM code_leader")}
    except Exception as error:  # noqa: BLE001 - reason travels
        return {"leader": None, "swept": None, "only_in_swept": None,
                "error": str(error) or type(error).__name__}
    try:
        swept = {str(row[0]) for row in reference.conn.execute(
            "SELECT DISTINCT product_code FROM maude_failure_index")}
    except Exception as error:  # noqa: BLE001
        return {"leader": len(leader), "swept": None, "only_in_swept": None,
                "error": str(error) or type(error).__name__}
    return {"leader": len(leader), "swept": len(swept),
            "only_in_swept": len(swept - leader), "error": ""}


def index_summary(reference) -> dict[str, Any]:
    ensure_schema(reference)

    def scalar(sql: str) -> int:
        row = reference.conn.execute(sql).fetchone()
        return int(row[0]) if row and row[0] is not None else 0

    return {
        "rows": scalar("SELECT COUNT(*) FROM maude_failure_index"),
        "product_codes": scalar("SELECT COUNT(DISTINCT product_code) FROM maude_failure_index"),
        "distinct_models": scalar("SELECT COUNT(DISTINCT model_norm) FROM maude_failure_index"),
        "distinct_brands": scalar(
            "SELECT COUNT(DISTINCT brand_norm) FROM maude_failure_index "
            "WHERE brand_norm IS NOT NULL"),
    }


__all__ = [
    "DEFAULT_MAX_PAGES_PER_CODE",
    "DEFAULT_SINCE",
    "FailureIndexStats",
    "build_failure_index",
    "failures_for_brand",
    "failures_for_model",
    "index_summary",
    "normalise_brand",
    "normalise_model",
]


# Round 3: this is a whole-database aggregate (a code counts, swept codes, register size) that was recomputed inside every company render -
# 1.46 s of the 4.24 s profile for `_company_data`. Keyed on the database file, so a rebuilt reference recomputes on its own.
from .dbmemo import aggregate as _aggregate  # noqa: E402

coverage = _aggregate("failure_coverage", _coverage_uncached, materialised=True)
