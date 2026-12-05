#!/usr/bin/env python3
"""Does the page and the database agree about the same quantity?

Programme round 73, the self-audit round for the three-company assignment. In nine rounds the same class of defect appeared **four times**, each found by a
person reading a page against the database:

    round 59   `/answer` said 279 trials; the table has 279 **rows** for 141 studies
    round 67   a company page said "1 个在研试验"; the group had 1,678 (a non-zero exact match suppressed the fallback)
    round 71   J&J patents counted 115 on the search names and 219 on the device name family
    round 72   "强生 23 个法人" counted DUNS rows; the register has 21 names

Four different causes, one shape: **a number on the page computed on a different basis than the number in the store.** Fixing them one by one leaves the
fifth to be found the same way - by luck. So this compares both sides for the quantities that have already gone wrong, and it reads the page exactly as a
reader does (the rendered text), because a check that shares the page's code would share its mistake.

    python3 tools/basis_check.py            # exit 0 agree / 1 disagree / 3 cannot read

Each check prints **both** numbers on disagreement: "page 23 · store 21" is diagnosable; "mismatch" is not.
"""
from __future__ import annotations

import argparse
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.request

DEFAULT_BASE = "http://127.0.0.1:8791"
DEFAULT_DB = "/srv/medradar/reference_slim.db"

#: The three groups, with the same name patterns the pages use. Kept here as literals on purpose: if the page's definition changes and this does not,
#: the check fails - which is the signal wanted, not a coupling to avoid.
GROUPS: dict[str, tuple[str, ...]] = {
    "强生": ("%DEPUY%", "%ETHICON%", "%BIOSENSE%", "%CERENOVUS%", "%JOHNSON%", "%MENTOR%"),
    "美敦力": ("%MEDTRONIC%", "%COVIDIEN%"),
    "波士顿科学": ("%BOSTON SCIENTIFIC%",),
}


def _fetch(base: str, path: str, timeout: float = 90.0) -> str | None:
    try:
        with urllib.request.urlopen(base.rstrip("/") + path, timeout=timeout) as response:
            return response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, TimeoutError):
        return None


def _plain(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    for entity, char in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"')):
        text = text.replace(entity, char)
    return re.sub(r"\s+", " ", text)


def _num(text: str) -> int:
    return int(str(text).replace(",", ""))


#: Trial query keys per group - the same literals the group definition uses. A page that changes them without changing this makes the check fail,
#: which is the signal wanted.
TRIAL_KEYS: dict[str, tuple[str, ...]] = {
    "美敦力": ("MEDTRONIC", "MEDTRONIC VASCULAR", "MEDTRONIC SOFAMOR DANEK", "COVIDIEN"),
    "强生": ("JOHNSON AND JOHNSON", "DEPUY", "DEPUY SYNTHES", "ETHICON", "BIOSENSE WEBSTER", "CERENOVUS"),
    "波士顿科学": ("BOSTON SCIENTIFIC", "BOSTON SCIENTIFIC NEUROMODULATION"),
}


def _store_numbers(conn: sqlite3.Connection, group: str, patterns: tuple[str, ...]) -> dict[str, int]:
    condition = " OR ".join("UPPER(company_name) LIKE ?" for _ in patterns)
    # Case-insensitive merge: the register holds `Boston Scientific Corporation` and `BOSTON SCIENTIFIC CORPORATION` as separate rows.
    names = {str(row[0]).upper() for row in conn.execute(
        f"SELECT DISTINCT company_name FROM udi_company WHERE {condition}", patterns)}
    device_rows = conn.execute(
        f"SELECT COALESCE(SUM(device_count), 0) FROM udi_company WHERE {condition}", patterns).fetchone()[0]
    patent_condition = " OR ".join("UPPER(organization) LIKE ?" for _ in patterns)
    patents = conn.execute(
        f"SELECT COUNT(DISTINCT patent_id) FROM bulk_patent_assignee WHERE {patent_condition}", patterns).fetchone()[0]

    # Round 74: trials, clearances and failures join the comparison. Each is counted here on the basis the page claims, so a page that changes its
    # basis (rows instead of studies, entity names instead of query keys) fails instead of drifting quietly.
    keys = TRIAL_KEYS.get(group, ())
    studies = reported = 0
    if keys:
        marks = ",".join("?" for _ in keys)
        studies = int(conn.execute(
            f"SELECT COUNT(DISTINCT nct_id) FROM trial WHERE query_key IN ({marks})", keys).fetchone()[0] or 0)
        try:
            reported = int(conn.execute(
                f"SELECT COALESCE(SUM(reported), 0) FROM trial_query_total WHERE query_key IN ({marks})",
                keys).fetchone()[0] or 0)
        except sqlite3.Error:
            reported = 0

    clearances = 0
    try:
        duns = [str(row[0]) for row in conn.execute(
            f"SELECT labeler_duns FROM udi_company WHERE {condition} AND labeler_duns IS NOT NULL", patterns)]
        if duns:
            marks = ",".join("?" for _ in duns)
            clearances = int(conn.execute(
                f"SELECT COUNT(DISTINCT submission_number) FROM udi_premarket WHERE labeler_duns IN ({marks})",
                duns).fetchone()[0] or 0)
    except sqlite3.Error:
        clearances = 0

    failures = 0
    try:
        entity_names = sorted({str(row[0]) for row in conn.execute(
            f"SELECT company_name FROM udi_company WHERE {condition}", patterns)})
        if entity_names:
            marks = ",".join("?" for _ in entity_names)
            failures = int(conn.execute(
                f"SELECT COALESCE(SUM(events), 0) FROM maude_code_scope WHERE company_key IN ({marks})",
                entity_names).fetchone()[0] or 0)
    except sqlite3.Error:
        failures = 0

    return {"entities": len(names), "devices": int(device_rows or 0), "patents": int(patents or 0),
            "studies": studies, "reported": reported, "clearances": clearances, "failures": failures}


def audit(base: str, db: str, *, pages: dict[str, str] | None = None) -> dict:
    """Compare page text against SQL.

    `pages` is a test seam: a mapping of request path -> **already-plain** text. Round 75 needed it because the first attempt at proving the check
    catches a regression replaced a string in the raw HTML that the renderer never emits, so the "injection" did nothing and the check passed - a
    false reassurance that would have been worse than no check at all.
    """
    def fetch_plain(path: str) -> str | None:
        if pages is not None:
            return pages.get(path, "")
        html = _fetch(base, path)
        return None if html is None else _plain(html)

    if not os.path.isfile(db):
        return {"verdict": "unknown", "reason": f"找不到库 {db}", "checks": []}
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    except sqlite3.Error as error:
        return {"verdict": "unknown", "reason": f"打不开库（{type(error).__name__}）", "checks": []}

    checks: list[dict] = []
    with conn:
        for name, patterns in GROUPS.items():
            from urllib.parse import quote

            text = fetch_plain("/company?q=" + quote(name))
            if text is None:
                return {"verdict": "unknown", "reason": f"页面取不到（/company?q={name}）", "checks": checks}
            store = _store_numbers(conn, group=name, patterns=patterns)

            entity = re.search(r"是 (\d+) 个法人、\s*([\d,]+)\s*台器械", text)
            patent = re.search(r"专利持有\s*([\d,]+)\s*件", text)
            studies = re.search(r"已抓到\s*([\d,]+)\s*个不同的试验", text)
            # Round 74: the page now says 「各查询名自报数相加 N」 because that sum can exceed the study count (a study matched by two names). Accept
            # either wording, so a future rephrasing that keeps the number still compares.
            reported = re.search(r"(?:官方自报合计|各查询名自报数相加)\s*([\d,]+)", text)
            clearance = re.search(r"批文\s*([\d,]+)\s*个批文号", text)
            zero_clearance = "批文在这张子集里为 0" in text
            failures = re.search(r"失效记录\s*([\d,]+)\s*条", text)

            pairs = [("法人", entity, "entities", 1), ("器械", entity, "devices", 2),
                     ("专利", patent, "patents", 1), ("试验(NCT)", studies, "studies", 1),
                     ("试验(自报)", reported, "reported", 1), ("失效", failures, "failures", 1)]
            for label, match, key, index in pairs:
                if match is None:
                    checks.append({"group": name, "quantity": label, "page": None, "store": store[key],
                                   "ok": False, "why": "页面上找不到这个数"})
                    continue
                got = _num(match.group(index))
                checks.append({"group": name, "quantity": label, "page": got, "store": store[key],
                               "ok": got == store[key]})

            # Clearances: the page prints a number when there are any, and an explicit sentence when the harvested slice has none.
            if clearance is None and zero_clearance:
                checks.append({"group": name, "quantity": "批文", "page": 0, "store": store["clearances"],
                               "ok": store["clearances"] == 0})
            elif clearance is None:
                checks.append({"group": name, "quantity": "批文", "page": None, "store": store["clearances"],
                               "ok": False, "why": "页面上找不到这个数"})
            else:
                got = _num(clearance.group(1))
                checks.append({"group": name, "quantity": "批文", "page": got, "store": store["clearances"],
                               "ok": got == store["clearances"]})
    # --- /answer and /trials: the two pages that print rows **and** distinct records side by side, which is where the row/record confusion
    # started (round 59). Round 75 adds them to the comparison so the disclosure itself is checked, not just written.
    text = fetch_plain("/answer?q=Medtronic")
    if text is None:
        return {"verdict": "unknown", "reason": "页面取不到（/answer?q=Medtronic）", "checks": checks}
    pattern = "%MEDTRONIC%"
    distinct = int(conn.execute(
        "SELECT COUNT(DISTINCT nct_id) FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?",
        (pattern, pattern)).fetchone()[0] or 0)
    rows = int(conn.execute(
        "SELECT COUNT(*) FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?",
        (pattern, pattern)).fetchone()[0] or 0)
    merged = rows - distinct
    for label, regex, want in (("试验(NCT)", r"按 NCT 去重：([\d,]+) 个试验", distinct),
                               ("试验(行)", r"表里是 ([\d,]+) 行", rows),
                               ("合并行", r"合并掉的 ([\d,]+) 行", merged)):
        match = re.search(regex, text)
        checks.append({"group": "/answer?q=Medtronic", "quantity": label,
                       "page": (_num(match.group(1)) if match else None), "store": want,
                       "ok": match is not None and _num(match.group(1)) == want,
                       **({} if match else {"why": "页面上找不到这个数"})})
    # Round 75: /answer's headline ("共 N 处命中") must equal the sum of the four lane cards on the same page. Measured 2026-12-05: 20 devices +
    # 964 trials + 0 papers + 21 patents = 1,005, and the headline said 1,005. A headline that drifts from its own cards is the cheapest lie a page can
    # tell, because every individual number stays right.
    headline = re.search(r"共 ([\d,]+) 处命中", text)
    lanes = [re.search(rf"{lane} · ([\d,]+)", text) for lane in ("devices", "trials", "papers", "patents")]
    if headline is not None and all(lane is not None for lane in lanes):
        total = _num(headline.group(1))
        got = sum(_num(lane.group(1)) for lane in lanes)
        checks.append({"group": "/answer?q=Medtronic", "quantity": "合计=四卡之和",
                       "page": total, "store": got, "ok": total == got,
                       **({} if total == got else {"why": "顶部合计与四张卡之和不一致"})})

    # And the page's own arithmetic: distinct + merged must equal rows.
    d = int(conn.execute("SELECT COUNT(DISTINCT nct_id) FROM trial").fetchone()[0] or 0)
    r = int(conn.execute("SELECT COUNT(*) FROM trial").fetchone()[0] or 0)
    ttext = fetch_plain("/trials")
    if ttext is not None:
        for label, regex, want in (("试验(总行)", r"([\d,]+) 条试验（起始日期", r),
                                   ("试验(总去重)", r"([\d,]+) 个不同的试验", d)):
            match = re.search(regex, ttext)
            checks.append({"group": "/trials", "quantity": label,
                           "page": (_num(match.group(1)) if match else None), "store": want,
                           "ok": match is not None and _num(match.group(1)) == want,
                           **({} if match else {"why": "页面上找不到这个数"})})
    conn.close()

    bad = [c for c in checks if not c["ok"]]
    return {"verdict": "fail" if bad else "pass", "checks": checks, "bad": bad,
            "summary": f"{len(checks)} 项比对，{len(checks) - len(bad)} 项一致"
                       + (f" · {len(bad)} 项页面与库不符" if bad else "")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="basis_check", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=DEFAULT_BASE)
    parser.add_argument("--db", default=os.environ.get("MEDRADAR_REFERENCE_DB") or DEFAULT_DB)
    args = parser.parse_args(argv)

    result = audit(args.base, args.db)
    if result["verdict"] == "unknown":
        print(f"  说不了：{result['reason']}")
        return 3
    print(f"  {result['summary']}")
    for item in result.get("bad", []):
        page = "—" if item["page"] is None else f"{item['page']:,}"
        print(f"    {item['group']} · {item['quantity']}：页面 {page} · 库 {item['store']:,}"
              + (f" · {item['why']}" if item.get("why") else ""))
    return 0 if result["verdict"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
