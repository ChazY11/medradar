"""Three groups whose device business is filed under many legal names, and the two different ways to count them.

Programme rounds 64-66, the three-company assignment. Measured on the register:

    company         legal entities   devices    trial query keys
    美敦力 Medtronic        14        98,258    MEDTRONIC, COVIDIEN, SOFAMOR…
    强生 J&J                20        41,012    JOHNSON AND JOHNSON, DEPUY, ETHICON, BIOSENSE WEBSTER, CERENOVUS
    波士顿科学 BSC           4        12,862    BOSTON SCIENTIFIC

Two facts make a single "company total" dishonest, and this module exists to keep them apart:

1. **The register has no group.** FDA files each legal entity separately with its own DUNS, its own submissions and its own device list. Adding them
   is a **name-family** aggregation made here, not a legal fact - so the page says so, and shows the entities side by side instead of only a sum.
2. **Trials are not attributed to legal entities.** A study's sponsor is written as "Medtronic", never "MEDTRONIC SOFAMOR DANEK, INC.", and the trial
   table is keyed by the **search name** used to find it. So trial counts are grouped by query key, never by entity name - a per-entity trial number
   computed from the register name would be zero for the companies that actually file the devices, which reads as "no research" and is false.

Everything here is a query over the live store; nothing is cached beyond the page's own TTL.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


#: Patent search names per group. Round 71: the group definition lists device-name patterns and trial query keys; patents are a **third** vocabulary
#: (Google Patents assignee names), so it gets its own list rather than being derived from either of the others.
PATENT_NAMES: dict[str, tuple[str, ...]] = {
    "美敦力": ("Medtronic", "Medtronic Vascular", "Covidien", "Medtronic Sofamor Danek"),
    "强生": ("Ethicon", "Biosense Webster", "DePuy Synthes", "Johnson & Johnson"),
    "波士顿科学": ("Boston Scientific", "Boston Scientific Scimed", "Boston Scientific Neuromodulation"),
}


@dataclass(frozen=True)
class Group:
    key: str                 # what a reader types, in Chinese
    label: str               # what the page calls it
    english: str             # the name a reader will recognise
    entity_patterns: tuple[str, ...]   # SQL LIKE patterns over udi_device.company_name
    query_keys: tuple[str, ...]        # trial query keys, as stored in `trial_query_total`
    note: str = ""


GROUPS: tuple[Group, ...] = (
    Group(
        key="美敦力",
        label="美敦力",
        english="Medtronic",
        entity_patterns=("%MEDTRONIC%", "%COVIDIEN%"),
        query_keys=("MEDTRONIC", "MEDTRONIC VASCULAR", "MEDTRONIC SOFAMOR DANEK", "COVIDIEN"),
        note="Covidien 自 2015 年起属于美敦力，注册表里仍按原法人分别登记。",
    ),
    Group(
        key="强生",
        label="强生",
        english="Johnson & Johnson",
        entity_patterns=("%DEPUY%", "%ETHICON%", "%BIOSENSE%", "%CERENOVUS%", "%JOHNSON%", "%MENTOR%"),
        query_keys=("JOHNSON AND JOHNSON", "DEPUY", "DEPUY SYNTHES", "ETHICON", "BIOSENSE WEBSTER", "CERENOVUS"),
        note="Janssen 是制药板块，不在器械注册表里；这里只有器械相关法人。",
    ),
    Group(
        key="波士顿科学",
        label="波士顿科学",
        english="Boston Scientific",
        entity_patterns=("%BOSTON SCIENTIFIC%",),
        query_keys=("BOSTON SCIENTIFIC", "BOSTON SCIENTIFIC NEUROMODULATION"),
        note="Guidant 的血管业务在 2006 年并入，注册表里仍有个别旧法人名。",
    ),
)


def by_key(text: str) -> Group | None:
    wanted = str(text or "").strip().lower()
    if not wanted:
        return None
    for group in GROUPS:
        if wanted in (group.key.lower(), group.label.lower(), group.english.lower()):
            return group
    return None


def for_entity(name: str) -> Group | None:
    """Which defined group a legal entity belongs to, by the same name patterns that build the group.

    Round 70. A reader lands on `MEDTRONIC SOFAMOR DANEK, INC.` from a search and the page tells them about *that* legal entity - correctly, because
    the register files entities separately - but it gave no way to reach the group, so the page was a dead end for the question they actually had.
    """
    text = str(name or "").upper()
    if not text:
        return None
    for group in GROUPS:
        for pattern in group.entity_patterns:
            needle = pattern.strip("%").upper()
            # "JOHNSON%" style patterns are prefixes; "%DEPUY%" are substrings. Strip the wildcards and match the literal.
            if needle and needle in text:
                return group
    return None


def _entities(store, group: Group) -> list[dict[str, Any]]:
    """Every legal entity whose registered name matches, with its device count, DUNS and clearance count.

    Round 68, measured: the same query against `udi_device` (5.2M rows) took **57 s** for the three groups; against `udi_company` (12,537 rows, one per
    labeler) it takes **0.10 s** with the same numbers. A page that needs 57 s of LIKE scanning is a page that cannot exist (M1: no full builds on the
    request path), and the aggregate table was there the whole time.
    """
    condition = " OR ".join("UPPER(company_name) LIKE ?" for _ in group.entity_patterns)
    rows = store.conn.execute(
        f"SELECT labeler_duns, company_name, device_count FROM udi_company WHERE {condition}",
        group.entity_patterns).fetchall()
    # Round 72, measured: `udi_company` holds one row per **DUNS**, and a legal name can have more than one ("强生" showed 23 where the register has 21
    # names) - so listing rows as "法人" over-counted. Aggregate by name, keep every DUNS (premarket is keyed by DUNS), and report names.
    # Round 73 (self-audit): merging by exact name still counted one company twice - the register holds both `Boston Scientific Corporation` and
    # `BOSTON SCIENTIFIC CORPORATION`, so the page said **4** legal names where there are **3**. FDA case is an artefact of whoever typed the
    # submission, not a second company. Merge on the upper-cased name and keep the most frequent spelling for display.
    merged: dict[str, dict[str, Any]] = {}
    spellings: dict[str, dict[str, int]] = {}
    for duns, name, devices in rows:
        key = str(name).upper().strip()
        if not key:
            continue
        entry = merged.setdefault(key, {"name": str(name), "devices": 0, "duns": []})
        entry["devices"] += int(devices or 0)
        seen = spellings.setdefault(key, {})
        seen[str(name)] = seen.get(str(name), 0) + 1
        if duns:
            entry["duns"].append(str(duns))
    for key, entry in merged.items():
        # Display the spelling that appears most often (ties: the longer, which is usually the full legal form).
        entry["name"] = sorted(spellings.get(key, {entry["name"]: 1}).items(),
                               key=lambda item: (-item[1], -len(item[0])))[0][0]
    out = sorted(merged.values(), key=lambda item: -item["devices"])

    # Clearances and failures per entity, from the two tables that hold them by key rather than by a device JOIN.
    duns = [duns_id for item in out for duns_id in item["duns"]]
    clearances: dict[str, int] = {}
    if duns:
        marks = ",".join("?" for _ in duns)
        try:
            for duns_key, count in store.conn.execute(
                    f"SELECT labeler_duns, COUNT(DISTINCT submission_number) FROM udi_premarket"
                    f" WHERE labeler_duns IN ({marks}) GROUP BY 1", duns):
                clearances[str(duns_key)] = int(count or 0)
        except Exception:  # noqa: BLE001 - an absent table is a stated gap, not a crash
            clearances = {}
    for item in out:
        item["clearances"] = sum(clearances.get(duns_id, 0) for duns_id in item["duns"])
    return out


def clearance_coverage(store) -> dict[str, int]:
    """How much of the register the clearance table actually covers.

    Measured 2026-12-05: `udi_premarket` holds **20,112 rows / 5,634 submission numbers covering 1,704 of 12,537 labelers**. Printing a group's count
    without this would let "0" read as "no clearances", when it means "not in the slice we harvested" - so the page prints this beside the number.
    """
    try:
        rows = int(store.conn.execute("SELECT COUNT(*) FROM udi_premarket").fetchone()[0] or 0)
        submissions = int(store.conn.execute(
            "SELECT COUNT(DISTINCT submission_number) FROM udi_premarket").fetchone()[0] or 0)
        covered = int(store.conn.execute(
            "SELECT COUNT(DISTINCT labeler_duns) FROM udi_premarket").fetchone()[0] or 0)
        labelers = int(store.conn.execute("SELECT COUNT(*) FROM udi_company").fetchone()[0] or 0)
    except Exception:  # noqa: BLE001
        return {"rows": 0, "submissions": 0, "covered": 0, "labelers": 0, "available": False}
    return {"rows": rows, "submissions": submissions, "covered": covered, "labelers": labelers, "available": True}


def _failures(store, entities: list[dict[str, Any]]) -> dict[str, Any]:
    """Failure-event counts from the materialised per-company table, matched by the entity name it was computed for."""
    names = [item["name"] for item in entities]
    total = 0
    per: dict[str, int] = {}
    if not names:
        return {"total": 0, "per": per, "available": False}
    marks = ",".join("?" for _ in names)
    try:
        for key, events in store.conn.execute(
                f"SELECT company_key, events FROM maude_code_scope WHERE company_key IN ({marks})", names):
            per[str(key)] = int(events or 0)
            total += int(events or 0)
    except Exception:  # noqa: BLE001
        return {"total": 0, "per": per, "available": False}
    return {"total": total, "per": per, "available": bool(per)}


def _queries(store, group: Group) -> list[dict[str, Any]]:
    """Trial coverage per **search name**, with what the register says exists and what we hold."""
    out: list[dict[str, Any]] = []
    for key in group.query_keys:
        try:
            total_row = store.conn.execute(
                "SELECT reported, fetched FROM trial_query_total WHERE query_key = ?", (key,)).fetchone()
        except Exception:  # noqa: BLE001 - an older store without the table still renders
            total_row = None
        reported = int(total_row[0] or 0) if total_row else 0
        fetched_rows = int(total_row[1] or 0) if total_row else 0
        try:
            studies = int(store.conn.execute(
                "SELECT COUNT(DISTINCT nct_id) FROM trial WHERE query_key = ?", (key,)).fetchone()[0] or 0)
        except Exception:  # noqa: BLE001
            studies = 0
        if not reported and not studies:
            continue
        out.append({"key": key, "reported": reported, "fetched": fetched_rows, "studies": studies,
                    "complete": bool(reported and fetched_rows >= reported)})
    out.sort(key=lambda item: -item["studies"])
    return out


def _timeline(store, group: Group, *, years: int = 6) -> list[dict[str, Any]]:
    """Studies started per year, for the last few years, keyed the same way as the trial counts.

    Round 69. The hub answers "how much does this group have"; the question a reader actually asks is "what is it doing now". The trial table carries
    `start_date` (7,285 of 7,356 rows have one, range 1931-06..2028-07), so a per-year count is a fact, not a summary.

    Future years are **planned** starts, and the page says so - a 2027 bar is not a study that happened.
    """
    marks = ",".join("?" for _ in group.query_keys)
    try:
        rows = store.conn.execute(
            f"SELECT substr(start_date, 1, 4) AS year, COUNT(DISTINCT nct_id) AS n FROM trial"
            f" WHERE query_key IN ({marks}) AND start_date IS NOT NULL AND start_date <> ''"
            f" GROUP BY 1 ORDER BY 1 DESC", group.query_keys).fetchall()
    except Exception:  # noqa: BLE001 - an older store without start_date still renders the rest
        return []
    clean = [(str(year), int(count or 0)) for year, count in rows if str(year or "").isdigit()]
    return [{"year": year, "trials": count} for year, count in clean[:years]]


def _patents(store, group: Group) -> dict[str, Any]:
    """Held patents for the group, beside the denominator the source reported for each search name.

    Round 71, measured: `Boston Scientific` reports **125,037** patents on the source and we hold **52** - 0.04%. Without the denominator a reader sees a
    small number and cannot tell whether it is small or complete, so every count here travels with what the source said.
    """
    # Held patents are counted on the **same name family** as devices (DEPUY%, ETHICON%, ...), not on the patent search names: measured round 71,
    # using "DePuy Synthes" missed `DEPUY SPINE, LLC` (104 patents) and reported 115 where the family holds 219 - the denominator was right and the
    # numerator was counted on a different vocabulary, which is exactly the kind of mismatch this programme keeps finding.
    patterns = tuple(pattern.upper() for pattern in group.entity_patterns)
    held: set[str] = set()
    if patterns:
        condition = " OR ".join("UPPER(organization) LIKE ?" for _ in patterns)
        try:
            held = {str(row[0]) for row in store.conn.execute(
                f"SELECT DISTINCT patent_id FROM bulk_patent_assignee WHERE {condition}", patterns)}
        except Exception:  # noqa: BLE001 - an absent table is a stated gap
            held = set()

    rows = []
    for name in PATENT_NAMES.get(group.key, ()):
        reported = fetched = 0
        try:
            row = store.conn.execute(
                "SELECT reported, fetched FROM patent_query_total WHERE assignee = ?", (name,)).fetchone()
            if row:
                reported, fetched = int(row[0] or 0), int(row[1] or 0)
        except Exception:  # noqa: BLE001 - the table is new; an old store simply has no denominators
            pass
        if not reported and name not in PATENT_NAMES.get(group.key, ()):
            continue
        # Round 81: the source has answered 503 for four rounds running, so a denominator can be weeks old. The timestamp travels with it; a reader
        # deciding whether to trust "0.02%" needs to know when that number was true. Empty string when there is none.
        at = ""
        try:
            stamp = store.conn.execute(
                "SELECT at FROM patent_query_total WHERE assignee = ?", (name,)).fetchone()
            at = str(stamp[0] or "") if stamp else ""
        except Exception:  # noqa: BLE001
            at = ""
        rows.append({"name": name, "reported": reported, "fetched": fetched, "at": at})
    # Round 72: a count of 52 says nothing about **what** we hold. The newest three, with their dates, let a reader check that these are the group's
    # patents and see how recent the sample is - measured 2026-12-05: 美敦力 newest 2026-08-04, 强生 2026-06-23, 波科 2026-01-27.
    latest: list[dict[str, Any]] = []
    if patterns:
        try:
            for patent_id, patent_date, title in store.conn.execute(
                    "SELECT p.patent_id, p.patent_date, p.title FROM bulk_patent p"
                    " JOIN bulk_patent_assignee a ON a.patent_id = p.patent_id"
                    f" WHERE {condition.replace('organization', 'a.organization')}"
                    " GROUP BY p.patent_id ORDER BY p.patent_date DESC LIMIT 3", patterns):
                latest.append({"patent_id": str(patent_id or ""), "date": str(patent_date or ""),
                               "title": str(title or "")})
        except Exception:  # noqa: BLE001 - one block fewer, never a broken page
            latest = []
    return {"held": len(held), "queries": rows, "latest": latest}


def _union_totals(store, group: Group, entities: list[dict[str, Any]]) -> dict[str, int]:
    """Group totals counted over the **union**, not by adding up the per-item distinct counts.

    Round 74, measured: the group page printed 2,170 trials for 强生 and 90 clearances, while the union of the same rows holds **2,099** and **85**.
    Summing `COUNT(DISTINCT x)` per query key (or per entity) double-counts anything that two of them share - a study matched by two search names, a
    submission filed under two labelers. The per-item numbers in the tables are right; their total was not.
    """
    studies = clearances = 0
    keys = group.query_keys
    if keys:
        marks = ",".join("?" for _ in keys)
        try:
            studies = int(store.conn.execute(
                f"SELECT COUNT(DISTINCT nct_id) FROM trial WHERE query_key IN ({marks})", keys).fetchone()[0] or 0)
        except Exception:  # noqa: BLE001 - a stated zero beats a crash
            studies = 0
    duns = [duns_id for item in entities for duns_id in item.get("duns") or []]
    if duns:
        marks = ",".join("?" for _ in duns)
        try:
            clearances = int(store.conn.execute(
                f"SELECT COUNT(DISTINCT submission_number) FROM udi_premarket WHERE labeler_duns IN ({marks})",
                duns).fetchone()[0] or 0)
        except Exception:  # noqa: BLE001
            clearances = 0
    return {"studies": studies, "clearances": clearances}


def summary(store, group: Group) -> dict[str, Any]:
    """The numbers the group page prints, each with the base it is counted on."""
    entities = _entities(store, group)
    queries = _queries(store, group)
    failures = _failures(store, entities)
    union = _union_totals(store, group, entities)
    # Per-item numbers feed the tables; the totals come from the union (see `_union_totals`).
    clearances = union["clearances"]
    devices = sum(item["devices"] for item in entities)
    studies = union["studies"]
    reported = sum(item["reported"] for item in queries)
    return {
        "group": group,
        "entities": entities,
        "queries": queries,
        "devices": devices,
        "entities_count": len(entities),
        "studies": studies,
        "reported": reported,
        "complete_keys": sum(1 for item in queries if item["complete"]),
        "clearances": clearances,
        "clearance_coverage": clearance_coverage(store),
        "failures": failures,
        "timeline": _timeline(store, group),
        "patents": _patents(store, group),
        "available": bool(entities or queries),
    }
