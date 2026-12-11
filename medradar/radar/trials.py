"""Clinical trials as the R&D signal, from a source that needs no credential.

Why this lane exists
--------------------
The patent lane is blocked on a USPTO key that its own UI will not issue, and every legacy USPTO
API now redirects to the portal that will not issue it. Chasing that further would have been
polite stubbornness. Meanwhile the question the platform actually has to answer - *what is this
company building next* - has a free, documented, keyless answer:

    GET https://clinicaltrials.gov/api/v2/studies?query.spons=Medtronic&countTotal=true

Measured: 200 from the production host, ``totalCount`` 1,677 for Medtronic, and each record
carries the sponsor, the device names being studied, the phase, the dates and the enrolment.

A patent is a claim made after the fact. A trial is work in progress. For an engineer deciding
what to benchmark against, the trial is the more useful document.

Joining
-------
The join key is the **query itself**. We ask ClinicalTrials.gov for one company by name and store
``query_key`` beside every row, so a trial is attached to a company because that company was
searched for - not because two strings looked similar afterwards. Sponsor strings in the registry
are subsidiaries ("Medtronic - MITG"), so fuzzy matching would have produced confident nonsense.
"""

from __future__ import annotations

from datetime import datetime, timezone

from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Sequence
import re

ENDPOINT = "https://clinicaltrials.gov/api/v2/studies"
#: Sponsor search terms that are **not company names**. Measured 2026-12-02: the harvest derived a term by taking the first word of a company
#: name, so 「COLLEGE PARK INDUSTRIES」 became `COLLEGE` (the registry reports 13,919 trials for that word), 「SMITH & NEPHEW」 became `SMITH`,
#: and 「ORTHO…」/「SPINAL…」/「SURGICAL…」 became categories. 950 of 2,656 stored studies are matched **only** by such a term, so they cannot be
#: attributed to a company - the page has to say that rather than count them as somebody's pipeline.
GENERIC_QUERY_KEYS = frozenset({"COLLEGE", "ORTHO", "SURGICAL", "SPINAL", "SMITH", "MEDICAL", "GENERAL", "NATIONAL", "AMERICAN", "GROUP"})


DEFAULT_PAGE_SIZE = 100
#: Five pages is 500 studies for one company. Medtronic's newest 500 trials describe its current
#: programme; the remaining 1,177 are history that a device view will never surface.
DEFAULT_MAX_PAGES = 5

TRIAL_TABLE = """
CREATE TABLE IF NOT EXISTS trial (
    query_key       TEXT NOT NULL,
    nct_id          TEXT NOT NULL,
    lead_sponsor    TEXT,
    title           TEXT,
    status          TEXT,
    phase           TEXT,
    study_type      TEXT,
    start_date      TEXT,
    completion_date TEXT,
    enrollment      INTEGER,
    interventions   TEXT,
    countries       TEXT,
    -- Round 679. The indication. ClinicalTrials.gov publishes it as conditionsModule.conditions and the
    -- parser never read it, so 「which competitors run trials in the same indication」 was unanswerable even
    -- though the field was in every response we already fetched. Added to the CREATE and via an ALTER below so
    -- an existing database gains the column without a rebuild.
    condition       TEXT,
    PRIMARY KEY (query_key, nct_id)
);
CREATE INDEX IF NOT EXISTS idx_trial_key ON trial(query_key);
CREATE INDEX IF NOT EXISTS idx_trial_start ON trial(start_date);
"""


@dataclass
class TrialStats:
    sponsors: int = 0
    requests: int = 0
    studies_seen: int = 0
    rows_written: int = 0
    total_reported: int = 0
    per_sponsor: dict[str, int] = field(default_factory=dict)
    reported_per_sponsor: dict[str, int] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        return {"sponsors": self.sponsors, "requests": self.requests,
                "studies_seen": self.studies_seen, "rows_written": self.rows_written,
                "total_reported": self.total_reported, "per_sponsor": self.per_sponsor,
                "reported_per_sponsor": self.reported_per_sponsor,
                "errors": self.errors}


def _query_key(name: str) -> str:
    """Share the assignee resolver's notion of identity so the lanes agree on names."""
    from .patents import normalise_assignee

    return normalise_assignee(name)


def ensure_totals_table(reference) -> None:
    """The registry's own `totalCount` per query key, kept apart from the rows we managed to walk.

    Round 194. Measured: nine different sponsor keys each hold **exactly 200** rows, and `/compare` printed 「在研试验 200 / 200」 for two
    companies whose real figures differ by an order of magnitude. `import_trials` already receives `totalCount` (the registry reported 1,677 for
    Medtronic) but only kept it in the run's in-memory stats, so the page had no way to know that 200 was a cap rather than a total.
    """
    reference.conn.execute(
        "CREATE TABLE IF NOT EXISTS trial_query_total ("
        "query_key TEXT PRIMARY KEY, reported INTEGER, fetched INTEGER, at TEXT)")
    reference.conn.commit()


def reported_total(reference, name: str) -> dict[str, Any] | None:
    """What the registry said it had for this query, and how many rows we stored. None when never recorded."""
    try:
        ensure_totals_table(reference)
        row = reference.conn.execute(
            "SELECT reported, fetched, at FROM trial_query_total WHERE query_key = ?",
            (_query_key(name),)).fetchone()
    except Exception:  # noqa: BLE001 - older databases have no table
        return None
    if not row:
        return None
    return {"reported": int(row[0] or 0), "fetched": int(row[1] or 0), "at": str(row[2] or "")}


def ensure_tables(reference) -> None:
    reference.conn.executescript(TRIAL_TABLE)
    # Round 679. An existing 	rial table predates the condition column; CREATE TABLE IF NOT EXISTS does
    # nothing to it, so the column arrives here. SQLite has no ADD COLUMN IF NOT EXISTS, so the duplicate-column
    # error is the expected outcome on the second run and is swallowed by design.
    try:
        reference.conn.execute("ALTER TABLE trial ADD COLUMN condition TEXT")
    except Exception:  # noqa: BLE001 - column already present, or a store that does not allow ALTER
        pass
    reference.conn.commit()


def tables_present(reference) -> bool:
    """True only when the table exists **and holds rows**.

    An empty table left behind by a summary call must not read as "this sponsor runs no trials";
    it means the import never ran, which is a different and more useful statement.
    """
    try:
        row = reference.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='trial'").fetchone()
        if row is None:
            return False
        return reference.conn.execute("SELECT 1 FROM trial LIMIT 1").fetchone() is not None
    except Exception:  # noqa: BLE001
        return False


def _dig(record: dict[str, Any], *path: str) -> Any:
    current: Any = record
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _flatten(record: dict[str, Any], query_key: str) -> tuple[Any, ...] | None:
    protocol = record.get("protocolSection") or {}
    nct_id = _dig(protocol, "identificationModule", "nctId")
    if not nct_id:
        return None
    phases = _dig(protocol, "designModule", "phases") or []
    interventions = [
        str(item.get("name")).strip()
        for item in (_dig(protocol, "armsInterventionsModule", "interventions") or [])
        if isinstance(item, dict) and item.get("name")
    ]
    countries = []
    for location in (_dig(protocol, "contactsLocationsModule", "locations") or []):
        if isinstance(location, dict) and location.get("country"):
            name = str(location["country"])
            if name not in countries:
                countries.append(name)
    enrolment = _dig(protocol, "designModule", "enrollmentInfo", "count")
    # Round 679. The indication was in every response and never read. conditions is a list of plain strings
    # (["Bradycardia", "Heart Failure"]); keep the first eight so one broad trial cannot make a cell into a
    # paragraph, joined the same way interventions and countries are.
    conditions = [str(item).strip()
                  for item in (_dig(protocol, "conditionsModule", "conditions") or [])
                  if str(item).strip()]
    return (
        query_key,
        str(nct_id),
        _dig(protocol, "sponsorCollaboratorsModule", "leadSponsor", "name"),
        _dig(protocol, "identificationModule", "briefTitle"),
        _dig(protocol, "statusModule", "overallStatus"),
        ",".join(str(phase) for phase in phases) or None,
        _dig(protocol, "designModule", "studyType"),
        _dig(protocol, "statusModule", "startDateStruct", "date"),
        _dig(protocol, "statusModule", "completionDateStruct", "date"),
        int(enrolment) if isinstance(enrolment, (int, float)) else None,
        " | ".join(interventions[:8]) or None,
        ", ".join(countries[:8]) or None,
        "; ".join(conditions[:8]) or None,
    )


def import_trials(reference, sponsors: Iterable[str], *, fetcher=None,
                  page_size: int = DEFAULT_PAGE_SIZE,
                  max_pages: int = DEFAULT_MAX_PAGES,
                  progress: Callable[[TrialStats], None] | None = None) -> TrialStats:
    """Fetch trials for each sponsor name and store them keyed by that query."""
    from .http import HostPolicy, PoliteFetcher

    ensure_tables(reference)
    client = fetcher or PoliteFetcher(
        user_agent="MedRadar/0.1 (+https://github.com/ChazY11/medradar; research)",
        policies={"clinicaltrials.gov": HostPolicy(requests_per_second=2.0)},
        max_requests=200_000,
    )
    stats = TrialStats()
    for sponsor in sponsors:
        name = str(sponsor or "").strip()
        if not name:
            continue
        key = _query_key(name)
        if not key:
            continue
        stats.sponsors += 1
        written_before = stats.rows_written
        token: str | None = None
        for _ in range(max_pages):
            params: dict[str, Any] = {"query.spons": name, "pageSize": page_size}
            if token:
                params["pageToken"] = token
            else:
                params["countTotal"] = "true"
            try:
                data = client.get_json(ENDPOINT, params=params)
            except Exception as error:  # noqa: BLE001 - one bad sponsor must not stop the batch
                stats.errors[name] = f"{type(error).__name__}: {error}"
                break
            stats.requests += 1
            if not data:
                break
            if not token and data.get("totalCount"):
                # Counted once per sponsor, on its first page: the registry's own total, which is
                # larger than what we store when max_pages caps the walk.
                reported = int(data["totalCount"])
                stats.total_reported += reported
                stats.reported_per_sponsor[name] = reported
            studies = data.get("studies") or []
            if not studies:
                break
            stats.studies_seen += len(studies)
            rows = [row for row in (_flatten(study, key) for study in studies) if row]
            if rows:
                reference.conn.executemany(
                    "INSERT OR REPLACE INTO trial (query_key, nct_id, lead_sponsor, title, "
                    "status, phase, study_type, start_date, completion_date, enrollment, "
                    "interventions, countries, condition) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
                reference.conn.commit()
                stats.rows_written += len(rows)
            token = data.get("nextPageToken")
            if not token:
                break
        stats.per_sponsor[name] = stats.rows_written - written_before
        # Round 194: keep the registry's own total beside the rows we walked, so a page can say 「200 条，登记库报 1,677」 instead of
        # presenting the cap as a count.
        try:
            ensure_totals_table(reference)
            reported = int(stats.reported_per_sponsor.get(name) or 0)
            stored = int(reference.conn.execute(
                "SELECT COUNT(*) FROM trial WHERE query_key = ?", (key,)).fetchone()[0] or 0)
            reference.conn.execute(
                "INSERT OR REPLACE INTO trial_query_total (query_key, reported, fetched, at) VALUES (?,?,?,?)",
                (key, reported, stored, datetime.now(timezone.utc).isoformat(timespec="seconds")))
            reference.conn.commit()
        except Exception as error:  # noqa: BLE001 - a missing total must not lose the rows
            stats.errors[name] = f"total: {type(error).__name__}: {error}"
        if progress:
            progress(stats)
    reference.conn.commit()
    return stats


# ------------------------------------------------------------------------ queries
def trials_for_sponsor(reference, name: str, *, limit: int = 5, core: str = "") -> dict[str, Any]:
    """Trials attached to this sponsor query, newest start date first."""
    ensure_tables(reference)
    key = _query_key(name)
    if not key:
        return {"sponsor": name, "trials": 0, "recent": [], "method": "none"}
    total = reference.conn.execute(
        "SELECT COUNT(*) FROM trial WHERE query_key = ?", (key,)).fetchone()[0]
    # Round 680. condition is selected too. The parser gained the column in round 679 and the reader did not,
    # so the page could not show an indication even where the data existed — 7,879 of 12,294 rows carry one.
    recent = [
        {"nct_id": row[0], "title": row[1], "status": row[2], "phase": row[3],
         "start_date": row[4], "enrollment": row[5], "interventions": row[6],
         "condition": row[7]}
        for row in reference.conn.execute(
            "SELECT nct_id, title, status, phase, start_date, enrollment, interventions, condition "
            "FROM trial WHERE query_key = ? "
            "ORDER BY COALESCE(start_date, '') DESC LIMIT ?", (key, limit))
    ]
    # Round 680. How many rows under this key have an indication at all, and how many do not. Measured
    # 2026-12-10: the 35 % without one are **complete records by every other measure** (90 % carry interventions,
    # 99 % an enrolment count, 88 % countries — the same profile as rows that do have one). So the blank is the
    # trial's own omission, not a truncated fetch, and the page must not say 「we did not get it」.
    _cond_have = reference.conn.execute(
        "SELECT COUNT(*) FROM trial WHERE query_key = ? AND condition IS NOT NULL AND condition <> ''",
        (key,)).fetchone()[0]
    _cond_blank = int(total) - int(_cond_have)
    # Round 102: 拆分只在调用方给了法人核心名时算（页面知道；单纯按 sponsor 查的场景不知道）。
    split = sponsor_split(reference, key, core) if core else {}
    # 第 289 轮实测（`PITON™ TRI-ADAPTOR`）：卡片写「1,678 在研试验 集团级」，而这是 **一个查询名**
    # 的数；同一集团四个查询名的并集是 **1,682**。术语「集团级」把两件事说成一件。
    _prefix = key.split()[0] if key else ""
    _family: list[str] = []
    if _prefix:
        try:
            _family = [str(r[0]) for r in reference.conn.execute(
                "SELECT DISTINCT query_key FROM trial WHERE query_key LIKE ?", (_prefix + "%",))]
        except Exception:  # noqa: BLE001 - 表不在就没有家族，不拦整个页面
            _family = []
    _union = int(total)
    if len(_family) > 1:
        _marks = ",".join("?" for _ in _family)
        _union = int(reference.conn.execute(
            f"SELECT COUNT(DISTINCT nct_id) FROM trial WHERE query_key IN ({_marks})",
            _family).fetchone()[0] or 0)
    total_info = reported_total(reference, name) or {}
    capped = bool(total_info) and int(total_info.get("reported") or 0) > int(total_info.get("fetched") or 0)
    return {"sponsor": name, "reported": total_info.get("reported"),
            "capped": capped, "total_recorded": bool(total_info), "trials": int(total),
            "condition_have": int(_cond_have), "condition_blank": int(_cond_blank), "recent": recent,
            "method": "sponsor_query", "split": split,
            # 第 289 轮：单键数 vs 名称族并集，两个都带出去。
            "group_keys": len(_family) if _family else 1, "group_union": _union,
            # 第 289 轮：页面要说「这是查询名 X 一个口径」——X 必须是**键本身**（MEDTRONIC），
            # 不是候选全名（MEDTRONIC, INC.）。两个串看起来都对，但只有一个是表里的键。
            "key": key}


#: 公司名后缀——归一化时去掉，好让「MEDTRONIC, INC.」与「Medtronic」相等。
_CORP_SUFFIX = frozenset({"INC", "LLC", "LTD", "CO", "CORP", "CORPORATION", "INCORPORATED",
                          "COMPANY", "GMBH", "SA", "S", "A", "BV", "NV", "AG"})


#: 医院/大学/学会这类申报人。第 286 轮实测：`BOSTON SCIENTIFIC` 的 317 条「集团其它」里 200 条是它们。
_ACADEMIC_SPONSOR = re.compile(
    r"UNIVERSIT|HOSPITAL|COLLEGE|MEDICAL CENT|CLINIC|INSTITUT|FOUNDATION|ACADEM|SCHOOL"
    r"|HEALTH SYSTEM|OSPEDAL|CENTRO|KRANKENHAUS|HOPITAL|HÔPITAL|CENTRE|TRUST|NHS",
    re.I,
)


def normalise_sponsor(value: str) -> str:
    """「MEDTRONIC, INC.」→「MEDTRONIC」：去标点、去公司后缀，剩下的是法人的核心名。"""
    text = re.sub(r"[^A-Z0-9 ]+", " ", str(value or "").upper())
    parts = [part for part in text.split() if part]
    while parts and parts[-1] in _CORP_SUFFIX:
        parts.pop()
    return " ".join(parts)


def sponsor_split(reference, key: str, core: str) -> dict[str, int]:
    """一个 sponsor 查询键下，按**申报人字段**拆成：本法人 / 集团其它法人 / 申报人为空。

    Round 102, measured on `PITON™ TRI-ADAPTOR`（DI 70681490225747）：页面写「1,678 在研试验（集团级）」，
    但按申报人拆开是 **本法人 63 · 集团其它法人 1,615**。一个看器械页的人很容易把那 1,678 读成
    「Medtronic, Inc. 做了 1,678 个试验」，而实际只有 3.8% 由这一法人申报。

    判定规则是可辩护的、不做模糊匹配：申报人归一化后与本法人核心名**完全相等**才算本法人；
    带任何额外限定词（「Medtronic - MITG」「Medtronic Vascular」）都算集团其它法人。
    一个 NCT 若同时出现两种写法，按「本法人优先」计一次，不重复计数。
    """
    ensure_tables(reference)
    own: set[str] = set()
    other: set[str] = set()
    blank: set[str] = set()
    for nct, sponsor in reference.conn.execute(
            "SELECT nct_id, lead_sponsor FROM trial WHERE query_key = ?", (key,)):
        if not str(sponsor or "").strip():
            blank.add(str(nct))
        elif normalise_sponsor(sponsor) == core:
            own.add(str(nct))
        else:
            other.add(str(nct))
    # 第 286 轮实测（BOSTON SCIENTIFIC，855 条）：页面把它拆成「本法人 538 · 集团其它法人 317」，
    # 数字对得上，**但标签不成立**——那 317 条里 200 条的申报人是医院/大学
    # （Aarhus University Hospital、Albany Medical College …），还有个人研究者
    # （Alfonso Fasano、Ashwin Viswanathan）与学会。它们不是「集团的其它法人」，是检索命中的别的申报人。
    # 第 286 轮：例子必须取自**学术那一支**。第一版把 `samples` 填成非学术的申报人，
    # 于是页面写出「205 条来自医院/大学，例如 Symetis SA、Derek W. Cool」——两个都不是医院。
    # 而且同一申报人会重复出现（多个 NCT 同一个申办方），这里按名字去重。
    academic_names: list[str] = []
    other_names: list[str] = []
    # 页面说的是「N **条**来自医院/大学」——条 = 试验数。所以按行计数，
    # 例子才去重；把两者混成一个数会让「205 条」变成「91 个名字」。
    academic_rows = 0
    for nct, sponsor in reference.conn.execute(
            "SELECT nct_id, lead_sponsor FROM trial WHERE query_key = ?", (key,)):
        text_sponsor = str(sponsor or "").strip()
        if not text_sponsor or normalise_sponsor(text_sponsor) == core:
            continue
        if _ACADEMIC_SPONSOR.search(text_sponsor):
            academic_rows += 1
            if text_sponsor[:48] not in academic_names:
                academic_names.append(text_sponsor[:48])
        elif len(other_names) < 3 and text_sponsor[:48] not in other_names:
            other_names.append(text_sponsor[:48])
    return {"own": len(own - other - blank), "group_other": len(other - own),
            "unknown": len(blank - own - other),
            "other_academic": academic_rows,
            "academic_samples": academic_names[:3], "other_samples": other_names}


def searched_keys(reference) -> set[str]:
    """The company names this table was actually filled by.

    Needed to tell "we searched this company and it runs nothing" from "we never searched it": the second is our backlog
    and must not read as a fact about the company. The patent lane made this distinction in round 178; the trial lane
    did not until round 22.
    """
    ensure_tables(reference)
    try:
        return {str(row[0]) for row in reference.conn.execute(
            "SELECT DISTINCT query_key FROM trial WHERE query_key IS NOT NULL AND query_key <> ''")}
    except Exception:  # noqa: BLE001 - an unreadable table is unknown, not empty
        return set()


def trials_summary(reference) -> dict[str, Any]:
    ensure_tables(reference)

    def scalar(sql: str) -> int:
        row = reference.conn.execute(sql).fetchone()
        return int(row[0]) if row and row[0] is not None else 0

    def text_scalar(sql: str) -> str:
        row = reference.conn.execute(sql).fetchone()
        return str(row[0]) if row and row[0] is not None else ""

    return {
        "trials": scalar("SELECT COUNT(*) FROM trial"),
        "sponsors": scalar("SELECT COUNT(DISTINCT query_key) FROM trial"),
        "with_device_interventions": scalar(
            "SELECT COUNT(*) FROM trial WHERE interventions IS NOT NULL"),
        "date_range": [
            text_scalar("SELECT COALESCE(MIN(start_date), '') FROM trial"),
            text_scalar("SELECT COALESCE(MAX(start_date), '') FROM trial"),
        ],
    }


__all__ = [
    "DEFAULT_MAX_PAGES",
    "DEFAULT_PAGE_SIZE",
    "ENDPOINT",
    "TRIAL_TABLE",
    "TrialStats",
    "ensure_tables",
    "import_trials",
    "tables_present",
    "trials_for_sponsor",
    "trials_summary",
]
