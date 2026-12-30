"""Does /answer show what the code computed, and does the code agree with the database?

What this exists for
--------------------
Round 66 found /answer reporting 274 trials while /company reported 200 for the same word, and neither page said why. That was
fixed by printing both rules - but "print the rule" is not a check. This is the machine.

Three layers, deliberately:

    page    what a reader sees in the four cards
    code    `medradar.radar.answer.search()` - the function the page calls
    sql     an independent count for the two lanes where SQL is unambiguous

Comparing page to code catches rendering and dispatch drift. Comparing code to SQL catches the case where the shared function
itself drifted from the data. Neither replaces the other, and for trials/papers the SQL side is skipped on purpose: the bucket
rule is a vocabulary, not a predicate, and re-implementing it here would create the second copy this project keeps removing.

    python tools/answer_audit.py --query Biomet --auth-file /etc/medradar/export-audit.cred
Exit 0 = all layers agree, 1 = they do not, 3 = cannot say (service or database unreachable).
"""

from __future__ import annotations

import argparse
import base64
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEFAULT_DB = "/srv/medradar/reference_slim.db"
#: Lane cards used to be titled with their machine keys (`devices`, `trials`, `papers`, `patents`).
#: The reader-facing page now localises those titles (器械与公司、临床试验、论文、专利), and
#: the old ASCII-only capture parsed zero cards from the live page. Match any short text title
#: and map both the localised names and the legacy keys to the canonical lane keys below.
LANE = re.compile(r"<h3>([^<·]+?)\s*·\s*(?:<b>)?([\d,]+)(?:</b>)?\s*条", re.S)
LANE_NAME_KEYS = {"器械与公司": "devices", "临床试验": "trials", "论文": "papers", "专利": "patents"}


def lane_key(label: str) -> str:
    """Canonical lane key for a displayed card title; legacy English fixtures keep working."""
    text = str(label or "").strip()
    if text in LANE_NAME_KEYS:
        return LANE_NAME_KEYS[text]
    ascii_word = re.match(r"[a-z]+", text, re.I)
    return ascii_word.group(0).lower() if ascii_word else text


class CannotSay(RuntimeError):
    pass


def page_counts(base: str, auth: str | None, query: str, *, timeout: float = 120.0,
                html: str | None = None) -> dict[str, int]:
    if html is not None:
        out = parse_lanes(html)
        if len(out) < 4:
            raise CannotSay(f"页面上只解析出 {len(out)} 条线的数字：{sorted(out)}")
        return out
    url = f"{base}/answer?" + urllib.parse.urlencode({"q": query})
    request = urllib.request.Request(url, headers={"X-Medradar-Selfcheck": "1"})
    if auth:
        request.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        raise CannotSay(f"页面回 {error.code}") from error
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        raise CannotSay(f"服务不可达：{type(error).__name__}") from error
    out = parse_lanes(body)
    if len(out) < 4:
        raise CannotSay(f"页面上只解析出 {len(out)} 条线的数字：{sorted(out)}")
    return out


def parse_lanes(body: str) -> dict[str, int]:
    """The four numbers as a reader sees them. Split out so it can be tested without a server."""
    return {lane_key(label): int(value.replace(",", "")) for label, value in LANE.findall(body)}


def compare(page: dict[str, int], code: dict[str, int], sql: dict[str, int]) -> list[dict[str, Any]]:
    """Which layers disagree. Pure, so a test can prove the check can actually fail."""
    findings: list[dict[str, Any]] = []
    for key in sorted(page):
        if page[key] != code.get(key):
            findings.append({"layer": "page-vs-code", "lane": key, "page": page[key], "code": code.get(key)})
    for key, value in sorted(sql.items()):
        if code.get(key) != value:
            findings.append({"layer": "code-vs-sql", "lane": key, "code": code.get(key), "sql": value})
    return findings


def code_counts(db_path: str, query: str) -> dict[str, int]:
    from medradar.radar.answer import search, totals
    from medradar.radar.reference import UdiReference

    store = UdiReference(db_path)
    try:
        result = search(store, query)
    finally:
        store.close()
    if not totals(result)["answered"] == 4:
        raise CannotSay("有线路没给出数字，无法比较")
    return {lane["key"]: int(lane["total"] or 0) for lane in result["lanes"]}


def sql_counts(db_path: str, query: str) -> dict[str, int]:
    """Independent database counts for the two lanes with explicit SQL predicates.

    Devices: company-name hits (matches answer.search's company total; fuzzy model rows are examples only).
    Patents: distinct non-query_matched patents under the same documented Scholar expansion groups
    used by the page. Round 227 measured Biomet: expansion corporate group Zimmer/Zimmer Biomet/Biomet
    gives 4 distinct patents, while the old bare-Biomet SQL counted only 1 and falsely accused the code.
    """
    connection = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=60)
    try:
        like = f"%{query}%"
        devices = connection.execute(
            "SELECT COUNT(*) FROM udi_company WHERE company_name LIKE ?", (like,)).fetchone()[0]
        from medradar.radar.scholar_terms import expand_query

        expanded = expand_query(query) or {}
        groups = expanded.get("groups") or [] if expanded.get("concepts") else []
        if groups:
            clauses: list[str] = []
            params: list[Any] = []
            for group in groups:
                terms = [str(term) for term in group if str(term or "").strip()]
                if not terms:
                    continue
                alternatives = []
                for term in terms:
                    pattern = f"%{term.upper()}%"
                    alternatives.append("(a.organization_norm LIKE ? OR UPPER(p.title) LIKE ?)")
                    params.extend([pattern, pattern])
                clauses.append("(" + " OR ".join(alternatives) + ")")
            where = " AND ".join(clauses) + " AND COALESCE(a.assignee_type,'applicant') <> 'query_matched'"
            patents = connection.execute(
                "SELECT COUNT(DISTINCT a.patent_id) FROM bulk_patent_assignee a"
                " JOIN bulk_patent p ON p.patent_id = a.patent_id WHERE " + where,
                tuple(params)).fetchone()[0]
        else:
            pattern = like.upper()
            patents = connection.execute(
                "SELECT COUNT(DISTINCT a.patent_id) FROM bulk_patent_assignee a"
                " JOIN bulk_patent p ON p.patent_id = a.patent_id"
                " WHERE (a.organization_norm LIKE ? OR UPPER(p.title) LIKE ?)"
                " AND COALESCE(a.assignee_type,'applicant') <> 'query_matched'",
                (pattern, pattern)).fetchone()[0]
    except sqlite3.OperationalError as error:
        raise CannotSay(f"数据库读不出来：{error}") from error
    finally:
        connection.close()
    return {"devices": int(devices), "patents": int(patents)}


def audit(base: str, auth: str | None, query: str, db_path: str, *, html: str | None = None) -> dict[str, Any]:
    """`html` lets a saved page stand in for the service. Round 101: this check needs a live deployment to exercise, which meant
    it had no fault-injection test and could only ever be observed passing - so it can be fed a page instead."""
    page = page_counts(base, auth, query, html=html) if html is not None else page_counts(base, auth, query)
    code = code_counts(db_path, query)
    sql = sql_counts(db_path, query)
    return {"query": query, "page": page, "code": code, "sql": sql,
            "findings": compare(page, code, sql)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--auth-file", default="")
    parser.add_argument("--query", action="append", default=[],
                        help="word to check; repeatable. Defaults to one company and one clinical direction.")
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--html", default="", help="audit a saved page instead of calling the service")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not args.query:
        parser.error("至少给一个 --query")

    auth = ""
    if args.auth_file:
        try:
            auth = Path(args.auth_file).read_text(encoding="utf-8").strip()
        except OSError as error:
            raise CannotSay(f"读不到凭据文件：{error}") from error

    results, failed = [], []
    try:
        for query in args.query:
            saved = Path(args.html).read_text(encoding="utf-8", errors="replace") if args.html else None
            result = audit(args.base, auth, query, args.db, html=saved)
            results.append(result)
            if result["findings"]:
                failed.append(query)
    except CannotSay as problem:
        print(f"  说不了：{problem}")
        return 3

    if args.json:
        import json

        print(json.dumps({"results": results, "failed": failed}, ensure_ascii=False, indent=2))
    else:
        for result in results:
            mark = "FAIL" if result["findings"] else "ok  "
            print(f"  [{mark}] {result['query']}: "
                  + " · ".join(f"{k} {result['page'][k]}" for k in sorted(result["page"])))
            for finding in result["findings"]:
                print(f"         {finding}")
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except CannotSay as problem:
        print(f"  说不了：{problem}")
        raise SystemExit(3)
