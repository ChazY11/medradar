"""FDA premarket approvals (PMA): the high-risk half of the device record.

Why this source exists
----------------------
`openfda_device` covers 510(k), which is moderate risk. PMA is where the implants, pacemakers,
valves and joint replacements live - the devices whose failures hurt people, and the ones readers
actually ask about. Measured 2026-12-05 over the full pull: **57,478 rows, 1,733 PMA numbers, 813
applicants, 1980-01-02 .. 2026-11-20**, of which Medtronic has 12,971, Boston Scientific 6,813,
Abbott 5,731 and Edwards 1,206.

`SOURCES["openfda_pma"]` and its `official_url` already existed, and `PRODUCT_SOURCE_IDS` already
listed the source - only the adapter was missing. That is why adding it touches one module, one
registry line and one config entry, exactly as `adapters/__init__.py` says it should.

Why the window is years, not an offset
--------------------------------------
openFDA refuses `skip` above 25,000 (K-2). The full 57,478 rows cannot be walked with one offset,
so each scope is a calendar year: measured annual totals are 2,169 (2015), 2,503 (2020) and 2,230
(2024), two orders of magnitude below the ceiling. **A cursor cannot walk past a wall it never
approaches.** `MAX_SKIP` stays in as belt-and-braces so a shard that is not what we think it is
stops out loud instead of quietly truncating.

Only the last `WINDOW_YEARS` years are planned per cycle: a PMA decision is a historical fact, and
re-reading 1980 every week would spend the source's goodwill on rows that cannot have changed. A
backfill is a decision (`--backfill-reason`), not something a scheduled cycle discovers.

Supplements are not duplicates
------------------------------
Only 1,435 of the 57,478 rows are original approvals; the rest are supplements. The record id is
`pma:{number}:{supplement}`, so a supplement is its own observation - it says the device changed
after approval, which is the interesting part, and the ledger keeps that history versioned.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from ...data_pipeline.model import SOURCES
from ..adapter import CollectContext
from ..http import OPENFDA_MAX_LIMIT_WITHOUT_KEY, with_openfda_key
from ..records import MappingResult, Page, RawRecord, Scope, normalize_moment
from ..watermark import utc_today
from ._text import clean_text

PAGE_SIZE = OPENFDA_MAX_LIMIT_WITHOUT_KEY
#: openFDA's skip ceiling is 25,000 (measured: 25000 -> 200, 25001 -> 400). A year shard never
#: comes close, but the guard is what turns "cannot happen" into "cannot happen silently".
MAX_SKIP = 24_000
#: How many years back a scheduled cycle looks. The current year plus the previous one.
WINDOW_YEARS = 2

_FIELDS = (
    "pma_number", "supplement_number", "applicant", "trade_name", "generic_name", "product_code",
    "decision_date", "date_received", "decision_code", "supplement_type", "supplement_reason",
    "advisory_committee_description", "pma_type", "expedited_review_flag", "docket_number",
)


def _plain(value: Any) -> str | None:
    """CP1252 repair + HTML entity decode + real-tag strip + zero-width removal."""
    import html
    import re

    text = clean_text(value)
    if not text:
        return None
    text = html.unescape(text)
    text = re.sub(r"</?[A-Za-z][^>]*>", " ", text)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return " ".join(text.split()) or None


class PmaAdapter:
    source_id = "openfda_pma"
    label = "FDA PMA approvals and supplements (openFDA)"
    adapter_version = "radar-pma-1"
    declared_cadence_hours = 168.0          # weekly: an approval decision does not change hourly
    record_types = ("regulatory_record",)

    def __init__(
        self,
        taxonomy: Any,
        *,
        base: str = "https://api.fda.gov",
        page_size: int = PAGE_SIZE,
        max_skip: int = MAX_SKIP,
        window_years: int = WINDOW_YEARS,
    ) -> None:
        self.taxonomy = taxonomy
        self.base = base.rstrip("/")
        self.page_size = min(int(page_size), OPENFDA_MAX_LIMIT_WITHOUT_KEY)
        self.max_skip = int(max_skip)
        self.window_years = max(1, int(window_years))

    # --------------------------------------------------------------------- plan
    def plan(self, ctx: CollectContext) -> list[Scope]:
        year = utc_today().year
        return [Scope("year:%d" % value)
                for value in range(year - self.window_years + 1, year + 1)]

    # -------------------------------------------------------------------- fetch
    def fetch_page(self, ctx: CollectContext, scope: Scope, cursor: str | None) -> Page:
        if not scope.scope_id.startswith("year:"):
            raise ValueError("unknown scope %r" % scope.scope_id)
        year = int(scope.scope_id.split(":", 1)[1])
        skip = int(cursor or 0)
        if skip >= self.max_skip:
            return Page(records=[], next_cursor=None, watermark=ctx.watermark,
                        note="%d: skip cap %d reached at %d rows; the rest of this year is not "
                             "collected" % (year, self.max_skip, skip))
        search = "decision_date:[%d0101 TO %d1231]" % (year, year)
        data = ctx.fetcher.get_json(
            self.base + SOURCES["openfda_pma"].endpoint,
            params=with_openfda_key({
                "search": search, "limit": self.page_size, "skip": skip,
                "sort": "decision_date:asc",
            }),
            allow_not_found=True,
        ) or {}
        rows = [row for row in (data.get("results") or []) if isinstance(row, Mapping)]
        total = int((((data or {}).get("meta") or {}).get("results") or {}).get("total") or 0)
        records = []
        for row in rows:
            record = self._record(row)
            if record is not None:
                records.append(record)
        advance = skip + len(rows)
        next_cursor = str(advance) if len(rows) >= self.page_size and advance < total else None
        return Page(records=records, next_cursor=next_cursor, watermark=ctx.watermark,
                    note="%d: %d of %s rows (skip %d)" % (year, len(rows), total, skip))

    # ------------------------------------------------------------------ mapping
    def map_record(self, record: RawRecord, ctx: CollectContext) -> MappingResult:
        from ..classify import RuleMapper

        return RuleMapper(self.taxonomy).map(record)

    def _record(self, raw: Mapping[str, Any]) -> RawRecord | None:
        pma_number = clean_text(raw.get("pma_number")) or ""
        if not pma_number:
            return None
        supplement = clean_text(raw.get("supplement_number")) or ""
        # `official_url` reads the number from before the colon and the supplement from the raw
        # row, so the identifier has to carry both for the link to land on the exact filing.
        official = "%s:%s" % (pma_number, supplement) if supplement else pma_number
        title = _plain(raw.get("trade_name")) or "(unnamed device)"
        decision = normalize_moment(raw.get("decision_date"))
        spec = SOURCES["openfda_pma"]
        return RawRecord(
            source=self.source_id,
            source_record_id="pma:%s" % official,
            official_identifier=official,
            record_type="regulatory_record",
            title=title,
            url=spec.official_url(official, dict(raw)),
            event_at=decision[0],
            event_at_precision=decision[1],
            published_at=None,
            source_updated_at_precision="unknown",
            # payload keeps the raw field values: it is the record of what the source said, and
            # rewriting evidence is not the adapter's job. The cleaned forms go into the fields
            # that readers and the graph actually use.
            payload={field: raw.get(field) for field in _FIELDS},
            text=" ".join(filter(None, [
                title,
                _plain(raw.get("generic_name")),
                _plain(raw.get("applicant")),
                _plain(raw.get("advisory_committee_description")),
            ])),
            extra={
                "organization_hint": _plain(raw.get("applicant")),
                "organization_role": "regulatory_applicant",
                "product_codes": ([_plain(raw.get("product_code"))]
                                  if _plain(raw.get("product_code")) else []),
                "product_hint": title,
                "product_identifier": pma_number,
                "official_identifier": official,
                "published_at_status": "not_published_by_source",
                "fda": {
                    "pma_number": pma_number,
                    "supplement_number": supplement or None,
                    "decision_code": clean_text(raw.get("decision_code")),
                    "supplement_type": clean_text(raw.get("supplement_type")),
                    "supplement_reason": clean_text(raw.get("supplement_reason")),
                    "advisory_committee": _plain(raw.get("advisory_committee_description")),
                    "device_class": _first(raw.get("openfda"), "device_class"),
                    "regulation_number": _first(raw.get("openfda"), "regulation_number"),
                },
            },
        )


def _first(openfda: Any, key: str) -> str | None:
    if not isinstance(openfda, Mapping):
        return None
    values = openfda.get(key)
    if isinstance(values, Sequence) and values and not isinstance(values, str):  # type: ignore[arg-type]
        return str(values[0]) if values[0] is not None else None
    return None


__all__ = ["MAX_SKIP", "PmaAdapter", "WINDOW_YEARS"]
