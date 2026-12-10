"""Import the ODP bulk patent tables, which need no API key.

Why this exists beside the API client
-------------------------------------
``api.uspto.gov`` rejects every credential except an ``X-API-KEY``: measured, it answers
``401 {"message":"Unauthorized"}`` both to an anonymous request **and to the OAuth bearer token
that a signed-in ODP session holds** in ``okta-token-storage``. So the API lane is genuinely
key-gated, and the key is issued only after ID.me identity proofing.

The bulk lane is different. PatentsView's tables moved to ODP bulk files
(``/bulkdata/datasets/pvgpatdis``), and those are full historical dumps rather than paginated
queries:

* ``g_patent.tsv`` — one row per granted patent, with title and date;
* ``g_assignee_disambiguated.tsv`` — one row per patent/assignee pair, with the assignee
  organisation already disambiguated.

Joining the two answers "which patents belong to this company" for the whole corpus at once,
without a request limit, which is what the L4 layer actually wants.

Honesty rules
-------------
The upstream column set is not documented in one place and has changed between releases, so the
reader is **header-driven**: it resolves each column by name from a list of accepted aliases and
raises :class:`BulkSchemaError` naming the headers it actually saw when one is missing. Guessing
a column position would silently attach the wrong assignee to the wrong patent, which is worse
than failing.
"""

from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence

#: Accepted header names per logical field, in preference order. Upstream has used both
#: ``patent_id``/``id`` and ``disambig_assignee_organization``/``organization``.
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "patent_id": ("patent_id", "id"),
    "title": ("patent_title", "title"),
    "date": ("patent_date", "date"),
    "patent_type": ("patent_type", "type"),
    "assignee_id": ("assignee_id",),
    "organization": ("disambig_assignee_organization", "organization",
                     "assignee_organization"),
    "assignee_type": ("assignee_type",),
}

REQUIRED: dict[str, tuple[str, ...]] = {
    "patents": ("patent_id",),
    "assignees": ("patent_id", "assignee_id"),
}

PATENTS_TABLE = """
CREATE TABLE IF NOT EXISTS bulk_patent (
    patent_id   TEXT PRIMARY KEY,
    title       TEXT,
    patent_date TEXT,
    patent_type TEXT
);
CREATE INDEX IF NOT EXISTS idx_bulk_patent_date ON bulk_patent(patent_date);
"""

ASSIGNEES_TABLE = """
CREATE TABLE IF NOT EXISTS bulk_patent_assignee (
    patent_id        TEXT NOT NULL,
    assignee_id      TEXT NOT NULL,
    organization     TEXT,
    organization_norm TEXT,
    assignee_type    TEXT,
    PRIMARY KEY (patent_id, assignee_id)
);
CREATE INDEX IF NOT EXISTS idx_bulk_assignee_org ON bulk_patent_assignee(organization);
CREATE INDEX IF NOT EXISTS idx_bulk_assignee_norm ON bulk_patent_assignee(organization_norm);
CREATE INDEX IF NOT EXISTS idx_bulk_assignee_patent ON bulk_patent_assignee(patent_id);
"""

#: A slim store built before this column existed has the old shape; ALTER is cheaper than a
#: rebuild and keeps an already-imported archive usable.
ASSIGNEES_MIGRATIONS = (
    "ALTER TABLE bulk_patent_assignee ADD COLUMN organization_norm TEXT",
)


class BulkSchemaError(ValueError):
    """The archive did not carry a column we cannot do without."""

    def __init__(self, missing: Sequence[str], headers: Sequence[str], source: str) -> None:
        self.missing = list(missing)
        self.headers = list(headers)
        super().__init__(
            f"{source}: missing required column(s) {self.missing}; "
            f"the archive's headers are {self.headers[:25]}"
        )


@dataclass
class ImportStats:
    rows_read: int = 0
    rows_written: int = 0
    rows_skipped: int = 0
    skipped_reasons: dict[str, int] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        return {"rows_read": self.rows_read, "rows_written": self.rows_written,
                "rows_skipped": self.rows_skipped,
                "skipped_reasons": self.skipped_reasons}


def _tsv_stream(path: Path) -> tuple[io.TextIOBase, str]:
    """Open a plain .tsv or the single .tsv inside a .zip, as UTF-8 text."""
    if path.suffix.lower() == ".zip":
        archive = zipfile.ZipFile(path)
        members = [name for name in archive.namelist() if name.lower().endswith(".tsv")]
        if not members:
            archive.close()
            raise BulkSchemaError([], archive.namelist(), str(path))
        member = sorted(members)[0]
        return io.TextIOWrapper(archive.open(member), encoding="utf-8", errors="replace"), member
    return path.open("r", encoding="utf-8", errors="replace", newline=""), str(path)


def _resolve_columns(headers: Sequence[str], wanted: Mapping[str, tuple[str, ...]],
                     required: Sequence[str], source: str) -> dict[str, str]:
    lowered = {header.strip().lower(): header for header in headers}
    mapping: dict[str, str] = {}
    for field_name, aliases in wanted.items():
        for alias in aliases:
            if alias in lowered:
                mapping[field_name] = lowered[alias]
                break
    missing = [name for name in required if name not in mapping]
    if missing:
        raise BulkSchemaError(missing, headers, source)
    return mapping


def _iter_rows(path: Path) -> Iterator[tuple[dict[str, str], list[str], str]]:
    stream, member = _tsv_stream(path)
    try:
        reader = csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
        try:
            headers = next(reader)
        except StopIteration:
            return
        yield {"__headers__": headers}, headers, member  # type: ignore[misc]
        for row in reader:
            if not row or all(not cell.strip() for cell in row):
                continue
            yield dict(zip(headers, row)), headers, member  # type: ignore[misc]
    finally:
        stream.close()


def ensure_tables(reference) -> None:
    """Create both tables and apply the additive migration, tolerating an already-migrated file."""
    reference.conn.executescript(PATENTS_TABLE)
    reference.conn.executescript(ASSIGNEES_TABLE)
    for statement in ASSIGNEES_MIGRATIONS:
        try:
            reference.conn.execute(statement)
        except Exception:  # noqa: BLE001 - duplicate column means it is already there
            pass
    reference.conn.commit()


def tables_present(reference) -> bool:
    """True only when the tables exist **and hold rows**.

    Measured failure this prevents: running ``--summary`` on a fresh store created the empty
    tables, and ``device_view`` then reported ``no_patent_for_this_assignee`` - "this company
    holds no patents" - when the truth was "the bulk files were never imported". Those are
    different facts and the second one is the honest one.
    """
    try:
        names = {row[0] for row in reference.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name IN ('bulk_patent','bulk_patent_assignee')").fetchall()}
        if len(names) != 2:
            return False
        return reference.conn.execute(
            "SELECT 1 FROM bulk_patent_assignee LIMIT 1").fetchone() is not None
    except Exception:  # noqa: BLE001
        return False


def import_tables(reference, patents_path: str | Path | None = None,
                  assignees_path: str | Path | None = None, *,
                  progress: Any = None) -> dict[str, Any]:
    """Load whichever of the two tables were supplied, into ``reference``."""
    ensure_tables(reference)
    result: dict[str, Any] = {}

    if patents_path is not None:
        path = Path(patents_path)
        mapping = None
        stats = ImportStats()
        batch: list[tuple[Any, ...]] = []
        for row, headers, member in _rows_with_header(path, "patents"):
            if mapping is None:
                mapping = _resolve_columns(headers, COLUMN_ALIASES, REQUIRED["patents"], member)
            stats.rows_read += 1
            patent_id = (row.get(mapping["patent_id"]) or "").strip()
            if not patent_id:
                stats.rows_skipped += 1
                stats.skipped_reasons["no_patent_id"] = (
                    stats.skipped_reasons.get("no_patent_id", 0) + 1)
                continue
            batch.append((
                patent_id,
                (row.get(mapping.get("title", ""), "") or "").strip() or None,
                (row.get(mapping.get("date", ""), "") or "").strip() or None,
                (row.get(mapping.get("patent_type", ""), "") or "").strip() or None,
            ))
            if len(batch) >= 5000:
                _flush_patents(reference, batch, stats)
                batch.clear()
        _flush_patents(reference, batch, stats)
        reference.conn.commit()
        result["patents"] = stats.summary()
        if progress:
            progress("patents", stats)

    if assignees_path is not None:
        path = Path(assignees_path)
        mapping = None
        stats = ImportStats()
        batch = []
        for row, headers, member in _rows_with_header(path, "assignees"):
            if mapping is None:
                mapping = _resolve_columns(headers, COLUMN_ALIASES,
                                           REQUIRED["assignees"], member)
            stats.rows_read += 1
            patent_id = (row.get(mapping["patent_id"]) or "").strip()
            assignee_id = (row.get(mapping["assignee_id"]) or "").strip()
            if not patent_id or not assignee_id:
                stats.rows_skipped += 1
                stats.skipped_reasons["no_ids"] = stats.skipped_reasons.get("no_ids", 0) + 1
                continue
            batch.append((
                patent_id, assignee_id,
                (row.get(mapping.get("organization", ""), "") or "").strip() or None,
                _norm(row.get(mapping.get("organization", ""), "")),
                (row.get(mapping.get("assignee_type", ""), "") or "").strip() or None,
            ))
            if len(batch) >= 5000:
                _flush_assignees(reference, batch, stats)
                batch.clear()
        _flush_assignees(reference, batch, stats)
        reference.conn.commit()
        result["assignees"] = stats.summary()
        if progress:
            progress("assignees", stats)

    return result


def _rows_with_header(path: Path, table: str):
    """Yield data rows, raising a named error when the required columns are absent."""
    stream, member = _tsv_stream(path)
    try:
        reader = csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
        try:
            headers = next(reader)
        except StopIteration:
            return
        _resolve_columns(headers, COLUMN_ALIASES, REQUIRED[table], member)
        for row in reader:
            if not row or all(not cell.strip() for cell in row):
                continue
            yield dict(zip(headers, row)), headers, member
    finally:
        stream.close()


def _flush_patents(reference, batch: Sequence[tuple[Any, ...]], stats: ImportStats) -> None:
    reference.conn.executemany(
        "INSERT OR REPLACE INTO bulk_patent (patent_id, title, patent_date, patent_type) "
        "VALUES (?,?,?,?)", batch)
    stats.rows_written += len(batch)


def _flush_assignees(reference, batch: Sequence[tuple[Any, ...]], stats: ImportStats) -> None:
    reference.conn.executemany(
        "INSERT OR REPLACE INTO bulk_patent_assignee "
        "(patent_id, assignee_id, organization, organization_norm, assignee_type) "
        "VALUES (?,?,?,?,?)", batch)
    stats.rows_written += len(batch)


def _norm(raw: Any) -> str | None:
    """Same normalisation the assignee resolver uses, so the two lanes agree on identity."""
    from .patents import normalise_assignee

    text = normalise_assignee(str(raw or ""))
    return text or None


# ------------------------------------------------------------------------ queries
def patents_for_assignee(reference, name: str, *, limit: int = 10,
                         include_variants: bool = False) -> dict[str, Any]:
    """Patents whose recorded applicant is this organisation.

    The distinction that matters: a row written by a search for this name is not the same fact as a
    row whose applicant field says this name. Measured on the first Google Patents fill - a search
    for one manufacturer returned an exercise strap, a nail lamp and a car trunk organiser, and
    counting those as "this company's patents" put five unrelated products on its page.

    So ``applicant`` rows are the answer. Rows that only exist because this name was *searched for*
    are counted separately and returned under ``searched_for`` - visible, never mixed in.

    ``include_variants`` matters because the same applicant is written more than one way in the
    documents: the first real fill produced both ``MEDACTA`` (14 patents) and
    ``MEDACTA INTERNATIONAL S A`` (12). An exact match answers a device question correctly and a
    company question badly, so the wider lookup is opt-in and reports which spellings it merged.
    """
    ensure_tables(reference)
    key = _norm(name)
    if not key:
        return {"organization": name, "patents": 0, "recent": [], "searched_for": 0,
                "variants": [], "method": "none"}

    wanted = [key]
    variants: list[str] = []
    if include_variants:
        try:
            # Word boundary, not prefix: "MEDACTA INTERNATIONAL S A" is the same applicant written
            # out, "MEDACTAX" is a different company that merely starts the same way.
            rows = reference.conn.execute(
                "SELECT DISTINCT organization_norm FROM bulk_patent_assignee "
                "WHERE organization_norm <> ? "
                "AND (organization_norm LIKE ? OR ? LIKE organization_norm || ' %') "
                "AND COALESCE(assignee_type, 'applicant') <> 'query_matched' LIMIT 8",
                (key, f"{key} %", key)).fetchall()
        except Exception:  # noqa: BLE001 - a store without the table is handled above
            rows = []
        variants = [str(row[0]) for row in rows if row[0]]
        wanted.extend(variants)

    placeholders = ",".join("?" for _ in wanted)
    total = reference.conn.execute(
        "SELECT COUNT(DISTINCT patent_id) FROM bulk_patent_assignee "
        f"WHERE organization_norm IN ({placeholders}) "
        "AND COALESCE(assignee_type, 'applicant') <> 'query_matched'",
        wanted).fetchone()[0]
    recent = [
        {"patent_id": row[0], "title": row[1], "patent_date": row[2]}
        for row in reference.conn.execute(
            "SELECT p.patent_id, p.title, p.patent_date "
            "FROM bulk_patent_assignee a JOIN bulk_patent p ON p.patent_id = a.patent_id "
            f"WHERE a.organization_norm IN ({placeholders}) "
            "AND COALESCE(a.assignee_type, 'applicant') <> 'query_matched' "
            "ORDER BY p.patent_date DESC LIMIT ?", (*wanted, limit))
    ]
    searched = reference.conn.execute(
        "SELECT COUNT(DISTINCT patent_id) FROM bulk_patent_assignee "
        "WHERE organization_norm = ? AND assignee_type = 'query_matched'", (key,)).fetchone()[0]
    # Round 664. **The denominator was already stored and never read back to the page.**
    #
    # `patent_query_total` has held `reported` and `fetched` per search name since the harvester started writing
    # them, and only `/ops` read them. Measured 2026-12-10: `Boston Scientific reported=125,037 fetched=10`, so
    # the 「9 件」 on a device page is 10 fetched rows out of 125,037 the source reports — a reader cannot tell
    # that from the count alone, and 「this company holds few patents」 and 「we took a small sample」 are opposite
    # conclusions about a competitor.
    #
    # **`reported` is not the company's worldwide patent count.** It is how many records the source returns for
    # this **search string**, which is a name match — subsidiaries, spelling variants and unrelated companies that
    # share the name all land in it. The page must say that; printing it as 「公司有 125,037 件专利」 would be a
    # textbook 「一个数在对错的题目上」.
    reported = fetched = None
    try:
        # Round 664b. **The harvester keys the row by the name it searched, and that is not always the name the
        # page has.** Measured 2026-12-10: `patent_query_total` holds `Boston Scientific` while
        # `/device?query=K263827` resolves to `Boston Scientific Corporation`, so an exact match returned nothing
        # and the page fell back to its vaguer sentence — the numbers existed the whole time.
        #
        # Both directions of the prefix test, because the registry sometimes carries the suffix and sometimes the
        # search name does. A `LIKE` on an index-less table with nine rows costs nothing.
        row = reference.conn.execute(
            "SELECT reported, fetched FROM patent_query_total "
            "WHERE lower(assignee) = lower(?) OR ? LIKE lower(assignee) || '%' "
            "   OR lower(assignee) LIKE lower(?) || '%' "
            # Round 674. **Shortest wins, for the same reason `/company` needed it.**
            #
            # This was `DESC` — the longest stored name containing the query. Round 673 measured what that does on
            # `/company?q=Medtronic`: the bare group name picked up `MEDTRONIC SOFAMOR DANEK, INC.`'s denominator
            # (124,172 instead of `MEDTRONIC, INC.`'s 125,048), and two different search names printed one row's
            # count. It happens to be harmless for `Boston Scientific Corporation` today, because that string is
            # longer than both stored rows and neither `? LIKE lower(assignee) || '%'` branch matches the shorter
            # one — but that is luck, not a rule. The rule: a longer stored name adds words the reader did not
            # type, so the closest match is the shortest one that contains the query.
            "ORDER BY length(assignee) ASC LIMIT 1",
            (name, name.lower(), name.lower())).fetchone()
        if row:
            reported, fetched = int(row[0] or 0), int(row[1] or 0)
    except Exception:  # noqa: BLE001 - a store without the table simply has no denominator
        pass
    return {"organization": name, "patents": int(total), "recent": recent,
            "searched_for": int(searched), "variants": variants,
            "reported": reported, "fetched": fetched,
            "method": ("applicant_with_variants" if variants
                       else "disambiguated_assignee" if total else "no_applicant_row")}


def organisation_patents(reference, organization: str, *, limit: int = 10) -> dict[str, Any]:
    """Backwards-compatible alias kept for callers that used the substring form."""
    result = patents_for_assignee(reference, organization, limit=limit)
    if result["patents"]:
        return result
    ensure_tables(reference)
    like = f"%{organization.strip()}%"
    total = reference.conn.execute(
        "SELECT COUNT(DISTINCT patent_id) FROM bulk_patent_assignee "
        "WHERE organization LIKE ?", (like,)).fetchone()[0]
    return {"organization": organization, "patents": int(total), "recent": [],
            "method": "substring_fallback" if total else "none"}


def bulk_summary(reference) -> dict[str, Any]:
    ensure_tables(reference)

    def scalar(sql: str) -> int:
        row = reference.conn.execute(sql).fetchone()
        return int(row[0]) if row and row[0] is not None else 0

    def text_scalar(sql: str) -> str:
        row = reference.conn.execute(sql).fetchone()
        return str(row[0]) if row and row[0] is not None else ""

    return {
        "patents": scalar("SELECT COUNT(*) FROM bulk_patent"),
        "assignee_rows": scalar("SELECT COUNT(*) FROM bulk_patent_assignee"),
        "organisations": scalar(
            "SELECT COUNT(DISTINCT organization) FROM bulk_patent_assignee "
            "WHERE organization IS NOT NULL"),
        "date_range": [
            text_scalar("SELECT COALESCE(MIN(patent_date), '') FROM bulk_patent"),
            text_scalar("SELECT COALESCE(MAX(patent_date), '') FROM bulk_patent"),
        ],
    }


__all__ = [
    "BulkSchemaError",
    "COLUMN_ALIASES",
    "ImportStats",
    "bulk_summary",
    "ensure_tables",
    "import_tables",
    "organisation_patents",
    "patents_for_assignee",
    "tables_present",
]
