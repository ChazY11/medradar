#!/usr/bin/env python3
"""Does the page and the database agree about the same quantity?

Round 288, ported from the deployed line's round 73, where it was written after five rounds of finding the same
defect by luck:

    round 59   `/answer` said 279 trials; the table has 279 **rows** for 141 studies
    round 67   a company page said 「1 个在研试验」; the group had 1,678 (a non-zero exact match suppressed it)
    round 71   J&J patents counted 115 on the search names and 219 on the device name family
    round 72   「强生 23 个法人」 counted DUNS rows; the register has 21 names
    round 274  「批文 268 个」 was the 510(k) half only; the PMA half is another 102

Five different causes, one shape: **a number on the page computed on a different basis than the number it is
compared against.** The whole point of doing this on the **rendered text** is that a check which shares the
page's code shares its mistakes - so this reads what a reader would read and recomputes from the store itself.

    python3 tools/basis_check.py                     # against a running service
    python3 tools/basis_check.py --file 美敦力=x.html # against a saved render, for pages not deployed

Exit codes: 0 all agree · 1 at least one disagrees · 3 cannot say (no store, no page).

**Two deliberate choices inherited from the original, and one change.**

Inherited: each disagreement prints **both** numbers - 「page 23 · store 21」 is diagnosable, 「mismatch」 is not
- and the store side is computed with its own SQL rather than by calling `groups.summary`, for the reason above.

Changed: the original hardcoded three groups as literals on purpose, so that a change in `groups.py` would make
the check fail rather than silently follow. That is the right intent and the wrong maintenance cost at ten
groups, so the group **names** come from `groups.GROUPS` while the **patterns** are fingerprinted - drift is
still detected, by a mismatch against a recorded digest instead of by hand-editing ten tuples.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE = "http://127.0.0.1:8791"
DEFAULT_DB = "/srv/medradar/reference_slim.db"

#: Digest of every group's `entity_patterns`, in declaration order. When `groups.py` changes its patterns the
#: digest changes and this check says so - the original's intent, without ten tuples to hand-edit.
PATTERN_DIGEST = "7100ab6d79f56b53"  # `--record-digest` reproduces this


def _ensure_import_path() -> None:
    """Make `medradar` importable when this runs from a checkout rather than an installed release."""
    root = Path(__file__).resolve().parents[1]
    if (root / "medradar").is_dir() and str(root) not in sys.path:
        sys.path.insert(0, str(root))


def _fetch(base: str, path: str, timeout: float = 90.0) -> str | None:
    url = base.rstrip("/") + path
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "MedRadar basis_check"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


def _plain(html: str) -> str:
    """The rendered text, the way a reader sees it - tags become spaces, whitespace collapses."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def _num(text: str) -> int:
    digits = re.sub(r"[^0-9]", "", text or "")
    return int(digits) if digits else 0


def _patterns_digest(groups_mod) -> str:
    payload = "|".join("%s:%s" % (g.key, ",".join(p.upper() for p in g.entity_patterns))
                       for g in groups_mod.GROUPS)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _store_numbers(conn: sqlite3.Connection, group, *, digest: str | None) -> dict[str, object]:
    """Recompute the group's numbers from SQL, independently of `groups.summary`.

    This is the whole point: if both sides ran through `groups.py`, a defect there would agree with itself.
    """
    patterns = tuple(p.upper() for p in group.entity_patterns)
    out: dict[str, object] = {}
    condition = " OR ".join("UPPER(company_name) LIKE ?" for _ in patterns)
    params: list[str] = list(patterns)
    # Round 288. The first run of this check reported Zimmer Biomet as 24 entities / 133,864 devices against
    # the page's 19 / 133,737 - and **the page was right**. `%BIOMET%` without the exclusions also catches
    # BIOMETRICS (5 names, 127 devices): measured 2026-12-05 those five are `… LIMITED` 52, `PRECISION
    # BIOMETRICS` 50, `IMAGING BIOMETRICS` 16, `Bruin Biometrics` 6, `MEDASENSE BIOMETRICS` 3. A store-side
    # recomputation that drops a clause the page has is not independent, it is wrong - and this check exists
    # precisely because a number computed on the wrong basis is the defect it hunts.
    excludes = tuple(p.upper() for p in group.entity_excludes)
    if excludes:
        condition = ("(" + condition + ") AND NOT ("
                     + " OR ".join("UPPER(company_name) LIKE ?" for _ in excludes) + ")")
        params.extend(excludes)
    rows = conn.execute(
        f"SELECT labeler_duns, company_name, device_count FROM udi_company WHERE {condition}",
        params).fetchall()
    # 法人数 by upper-cased name - round 73: the register spells Boston Scientific two ways
    names = {str(name).upper().strip() for _d, name, _c in rows if str(name).strip()}
    out["entities"] = len(names)
    out["devices"] = sum(int(c or 0) for _d, _n, c in rows)

    keys = tuple(group.query_keys)
    if keys:
        marks = ",".join("?" for _ in keys)
        out["studies"] = int(conn.execute(
            f"SELECT COUNT(DISTINCT nct_id) FROM trial WHERE query_key IN ({marks})",
            keys).fetchone()[0] or 0)
        # Round 298. The register's own total for the same keys. This is a *second* figure for the same
        # quantity, computed from a different table, and the gap between the two is the point: 美敦力's page
        # reads 「已抓到 1,682 … 官方自报合计 1,678」, and those differ because four studies were found by more
        # than one of its four search names. If `studies` ever came out above `reported`, the join would be
        # wrong rather than the harvest being incomplete.
        try:
            out["reported"] = int(conn.execute(
                f"SELECT COALESCE(SUM(reported),0) FROM trial_query_total WHERE query_key IN ({marks})",
                keys).fetchone()[0] or 0)
        except sqlite3.Error:
            out["reported"] = None
    else:
        out["studies"] = 0
        out["reported"] = 0

    duns = [str(d) for d, _n, _c in rows if d]
    if duns:
        marks = ",".join("?" for _ in duns)
        out["clearances"] = int(conn.execute(
            f"SELECT COUNT(DISTINCT submission_number) FROM udi_premarket WHERE labeler_duns IN ({marks})",
            duns).fetchone()[0] or 0)
        upper = {str(name).upper().strip() for _d, name, _c in rows if str(name).strip()}
        nm = ",".join("?" for _ in upper)
        out["failures"] = int(conn.execute(
            f"SELECT COALESCE(SUM(events),0) FROM maude_code_scope WHERE UPPER(company_key) IN ({nm})",
            sorted(upper)).fetchone()[0] or 0)
    else:
        out["clearances"] = 0
        out["failures"] = 0

    assignee_cond = " OR ".join("UPPER(organization) LIKE ?" for _ in patterns)
    held = conn.execute(
        "SELECT COUNT(DISTINCT patent_id) FROM bulk_patent_assignee WHERE " + assignee_cond,
        patterns).fetchone()[0]
    out["patents"] = int(held or 0)

    pma_cond = " OR ".join("UPPER(applicant) LIKE ?" for _ in patterns)
    try:
        out["pma"] = int(conn.execute(
            f"SELECT COUNT(DISTINCT pma_number) FROM pma_approval WHERE {pma_cond}",
            patterns).fetchone()[0] or 0)
    except sqlite3.Error:
        out["pma"] = None
    return out


#: (quantity, marker, where the number sits relative to the marker) - "before" or "after".
#:
#: Round 288, and the direction is not a stylistic choice. Measured on the rendered group page:
#:
#:     「…是 14 个法人」          number BEFORE 「个法人」
#:     「…98,258 台器械」         number BEFORE
#:     「试验按 4 个查询名检索，已抓到 1,682 个不同的试验」   number AFTER 「已抓到」
#:     「失效记录 277,123 条」                              number AFTER 「失效记录」
#:
#: A single direction silently reads the wrong figure - the first version reported 「studies」 from the number
#: of query names, or found nothing at all. The test that every marker yields a number is what found it.
PROBES: tuple[tuple[str, str, str], ...] = (
    ("entities", "个法人", "before"),
    ("devices", "台器械", "before"),
    ("studies", "已抓到", "after"),
    ("clearances", "个批文号", "before"),
    ("failures", "失效记录", "after"),
    ("patents", "件专利", "before"),
    # Round 295. **PMA was never checked.** The list has covered six quantities since this tool was ported
    # and the one number computed on a *different basis* from all of them - by applicant name rather than by
    # DUNS - was the one left out. Measured 2026-12-05: 雅培 is 117 here and had been reported as 114 during
    # this session, and nothing would have caught that.
    ("pma", "PMA 高风险批准", "after"),
    # Round 298.
    # `reported` is the register's own total for the same query keys, so it is a second,
    # independent figure for the same quantity: 「已抓到 1,682」 and 「官方自报合计 1,678」 differ, and that
    # difference is the gap. If the two ever drift apart in the wrong direction - fetched above reported -
    # something is wrong with the join rather than with the harvest.
    ("reported", "官方自报合计", "after"),
)


def _page_numbers(text: str) -> dict[str, int]:
    """Pull the printed number for each quantity, on the side of its marker that the page puts it."""
    out: dict[str, int] = {}
    for key, marker, direction in PROBES:
        i = text.find(marker)
        if i < 0:
            continue
        if direction == "before":
            window = text[max(0, i - 40):i]
            found = re.findall(r"([\d,]{1,12})\s*$", window.strip())
            if found:
                out[key] = _num(found[-1])
        else:
            window = text[i + len(marker):i + len(marker) + 40]
            found = re.search(r"^\s*([\d,]{1,12})", window)
            if found:
                out[key] = _num(found.group(1))
    return out


def _page_years(text: str) -> dict[str, int]:
    """The per-year stat cells: the rendered form is `<b>55</b><span>2026 年</span>`, i.e. `55 2026 年`.

    Round 297. The timeline is the only quantity on the page sliced **by year**, so a drift in it cannot show
    up in any other check - and the page marks future years as 「计划」 on the strength of it. The store side
    recomputes the same per-year counts independently, which matters here more than elsewhere: the page's own
    value comes from `groups._timeline`, and `test_trial_years_de_duplicate_by_nct` already had to be written
    because `COUNT(*)` and `COUNT(DISTINCT nct_id)` disagree by one study per duplicated row.
    """
    out: dict[str, int] = {}
    # Round 297. The parenthetical is load-bearing: a planned year renders as `<b>4</b><span>2027（计划）年</span>`
    # and a `(\d{4})\s*年` pattern silently skipped every one of them - measured, the first version of this
    # function read 2026 and 2025 from a three-cell timeline and dropped 2027. A year the page marks as planned
    # is exactly the kind of cell a reader trusts, so it must not be the one that goes unchecked.
    for number, year in re.findall(r"([\d,]{1,12})\s+(\d{4})(?:（计划）)?\s*年", text):
        if year not in out:
            out[year] = _num(number)
    return out


def _store_years(conn: sqlite3.Connection, group, *, years: int) -> dict[str, int]:
    """Studies per start year, de-duplicated by NCT, over the same window the page shows."""
    keys = tuple(group.query_keys)
    if not keys:
        return {}
    marks = ",".join("?" for _ in keys)
    rows = conn.execute(
        f"SELECT substr(start_date,1,4) AS y, COUNT(DISTINCT nct_id) FROM trial "
        f"WHERE query_key IN ({marks}) AND start_date IS NOT NULL AND start_date <> '' "
        f"GROUP BY y ORDER BY y DESC LIMIT ?", keys + (years,)).fetchall()
    return {str(y): int(n or 0) for y, n in rows if y}


def _page_coverage(text: str) -> dict[str, int]:
    """The four numbers in 「只覆盖了注册表里 1,704 / 12,537 家法人（20,112 行 / 5,634 个批文号）」.

    Round 299. These are **global** figures - the same on every group's page - and they are the sentence that
    gives every 「0 个批文」 its meaning: if the harvest covers 14% of the register, a zero means "outside the
    slice" far more often than "none". None of the four had ever been checked.
    """
    out: dict[str, int] = {}
    pair = re.search(r"覆盖了[^0-9]{0,12}([\d,]{1,12})\s*/\s*([\d,]{1,12})", text)
    if pair:
        out["covered_labelers"] = _num(pair.group(1))
        out["all_labelers"] = _num(pair.group(2))
    detail = re.search(r"（([\d,]{1,12})\s*行\s*/\s*([\d,]{1,12})\s*个批文号）", text)
    if detail:
        out["premarket_rows"] = _num(detail.group(1))
        out["premarket_submissions"] = _num(detail.group(2))
    return out


def _store_coverage(conn: sqlite3.Connection) -> dict[str, int]:
    """The same four, counted from the two tables rather than trusting `groups.clearance_coverage`."""
    out: dict[str, int] = {}
    try:
        out["premarket_rows"] = int(conn.execute("SELECT COUNT(*) FROM udi_premarket").fetchone()[0] or 0)
        out["premarket_submissions"] = int(conn.execute(
            "SELECT COUNT(DISTINCT submission_number) FROM udi_premarket").fetchone()[0] or 0)
        out["covered_labelers"] = int(conn.execute(
            "SELECT COUNT(DISTINCT labeler_duns) FROM udi_premarket").fetchone()[0] or 0)
        out["all_labelers"] = int(conn.execute("SELECT COUNT(*) FROM udi_company").fetchone()[0] or 0)
    except sqlite3.Error:
        return {}
    return out


def audit(*, base: str, db: str, pages: dict[str, str] | None = None) -> dict[str, object]:
    """Compare page text against SQL. `pages` maps a group key to a saved HTML file."""
    _ensure_import_path()
    try:
        from medradar.radar import groups as groups_mod
    except Exception as error:  # noqa: BLE001
        return {"verdict": "unknown", "reason": f"读不到 groups.py（{type(error).__name__}）", "checks": []}

    digest = _patterns_digest(groups_mod)
    if PATTERN_DIGEST and digest != PATTERN_DIGEST:
        return {"verdict": "unknown",
                "reason": f"group patterns changed (digest {digest} != recorded {PATTERN_DIGEST})",
                "checks": []}

    if not Path(db).is_file():
        return {"verdict": "unknown", "reason": f"找不到库 {db}", "checks": []}
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    except sqlite3.Error as error:
        return {"verdict": "unknown", "reason": f"打不开库（{type(error).__name__}）", "checks": []}

    checks: list[dict[str, object]] = []
    coverage_done = False
    try:
        for group in groups_mod.GROUPS:
            html = ""
            if pages and group.key in pages:
                try:
                    html = Path(pages[group.key]).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    html = ""
            if not html:
                html = _fetch(base, "/company?q=" + urllib.parse.quote(group.key)) or ""
            if not html:
                checks.append({"group": group.key, "quantity": "(page)", "page": None,
                               "store": None, "note": "页面取不到"})
                continue
            text = _plain(html)
            page = _page_numbers(text)
            store = _store_numbers(conn, group, digest=digest)
            for key, _m, _d in PROBES:
                if key not in page or store.get(key) is None:
                    continue
                checks.append({"group": group.key, "quantity": key,
                               "page": page[key], "store": store[key],
                               "agrees": page[key] == store[key]})
            # Round 297: the timeline, per year, over the same window the page renders.
            try:
                from medradar.radar.groups import TIMELINE_YEARS as _YEARS
            except Exception:  # noqa: BLE001
                _YEARS = 8
            page_years = _page_years(text)
            store_years = _store_years(conn, group, years=_YEARS)
            for year in sorted(page_years, reverse=True):
                if year not in store_years:
                    continue
                checks.append({"group": group.key, "quantity": "trials " + year,
                               "page": page_years[year], "store": store_years[year],
                               "agrees": page_years[year] == store_years[year]})
            # Round 299. The coverage sentence is the same on all ten pages, so it is checked once - on the
            # first page that renders it - rather than ten times under ten names.
            if not coverage_done:
                coverage_done = True
                page_cov = _page_coverage(text)
                store_cov = _store_coverage(conn)
                for key in ("covered_labelers", "all_labelers",
                            "premarket_rows", "premarket_submissions"):
                    if key not in page_cov or key not in store_cov:
                        continue
                    checks.append({"group": "(全局)", "quantity": key,
                                   "page": page_cov[key], "store": store_cov[key],
                                   "agrees": page_cov[key] == store_cov[key]})
    finally:
        conn.close()

    disagreements = [c for c in checks if c.get("agrees") is False]
    return {"verdict": "disagree" if disagreements else "agree",
            "digest": digest, "checks": checks, "disagreements": len(disagreements)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=DEFAULT_BASE)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--file", action="append", default=[], metavar="GROUP=PATH",
                        help="a saved render for one group, for pages that are not deployed")
    parser.add_argument("--record-digest", action="store_true",
                        help="print the current patterns digest, to paste into PATTERN_DIGEST")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.record_digest:
        _ensure_import_path()
        from medradar.radar import groups as groups_mod
        print("  PATTERN_DIGEST = \"%s\"" % _patterns_digest(groups_mod))
        return 0

    pages: dict[str, str] = {}
    for spec in args.file:
        if "=" not in spec:
            print("  cannot say: --file expects GROUP=PATH, got %r" % spec)
            return 3
        key, _, path = spec.partition("=")
        pages[key] = path

    result = audit(base=args.base, db=args.db, pages=pages or None)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print("  %-12s %-10s %10s %10s" % ("group", "quantity", "page", "store"))
        for row in result["checks"]:
            mark = "" if row.get("agrees") is None else ("" if row["agrees"] else "  <-- DISAGREE")
            print("  %-12s %-10s %10s %10s%s" % (
                row["group"], row["quantity"],
                "—" if row.get("page") is None else row["page"],
                "—" if row.get("store") is None else row["store"], mark))
        print()
        if result["verdict"] == "unknown":
            print("  cannot say: %s" % result["reason"])
        else:
            print("  %d check(s), %d disagreement(s)" % (len(result["checks"]),
                                                         result["disagreements"]))

    if result["verdict"] == "unknown":
        return 3
    return 0 if result["verdict"] == "agree" else 1


if __name__ == "__main__":
    import urllib.parse  # noqa: E402 - used by audit for the URL
    raise SystemExit(main())
