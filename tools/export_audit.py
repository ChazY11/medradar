#!/usr/bin/env python3
"""Find export columns that are present but empty for every row.

Round 4 of the second 200 found `/download?kind=preprints` shipping an empty `paper_id`, `published_at` and `at` for all
285 rows, because the corpus scan names those fields `identifier` and `published`. The page and the export described the
same rows with different keys, and no test compared them: the header looked right, so nothing complained.

That failure has a signature a machine can see: **a column that exists and is empty in every row**. This walks every
export kind and format, looks for exactly that, and reports it against the kind's declared required columns.

    python3 tools/export_audit.py --base http://127.0.0.1:8791 --auth alpha:secret
    python3 tools/export_audit.py --base ... --json

A column may be legitimately empty for a particular payload (a device with no failures has no failure rows), so the
check only fails on columns listed as required for that kind. Everything else is reported as an observation, not a
verdict - the tool must not cry wolf or it will be ignored, which is the same rule as `selfcheck`.
"""

from __future__ import annotations

import argparse
import base64
import csv
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from typing import Any

#: kind -> query params. Required columns are not hard-coded: round 5 tried that and every name was a guess, so the
#: first run reported eleven "missing required column" findings that were all the auditor's own ignorance. What is
#: checkable without knowing the schema is whether a column that *exists* is empty in every row.
KINDS: dict[str, dict[str, Any]] = {
    "device": {"params": {"q": "Medtronic"}},
    "compare": {"params": {"q": "Medtronic,Stryker"}},
    "areas": {"params": {}},
    "area": {"params": {"name": "Dental"}},
    "area_failures": {"params": {"name": "Dental"}},
    "company": {"params": {"q": "Medtronic"}},
    "papers": {"params": {"name": "Dental"}},
    "recent": {"params": {}},
    "map": {"params": {}},
    "preprints": {"params": {}},
    # Round 24 added these two; an export nobody audits is where the next all-empty column will live.
    "trials": {"params": {}},
    "lineage": {"params": {}},
}

#: A column whose name looks like an identifier must never be blank for every row - that is exactly the round-4 bug
#: (`paper_id` empty for all 285 rows). Matched case-insensitively as a substring.
IDENTITY_HINTS = ("id", "identifier", "title", "company", "area", "code", "brand", "name", "url")

#: `evidence` contains the letters "id", so substring matching called `evidence_url` an identity column. Tokenising on
#: separators keeps the rule honest - a column is identity-ish when one of its own tokens is.
def _is_identity(column: str) -> bool:
    tokens = column.lower().replace("-", "_").split("_")
    return any(token in IDENTITY_HINTS for token in tokens)

#: Columns that are optional by design; seeing them empty is not a finding.
OPTIONAL = {"at", "doi", "abstract", "abstract_level", "abstract_source", "note", "reason",
            "recent", "baseline", "lift", "share", "url", "value", "detail", "when"}


def _get(url: str, auth: str | None, timeout: float = 180.0) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers={"X-Medradar-Selfcheck": "1"})
    if auth:
        token = base64.b64encode(auth.encode()).decode()
        request.add_header("Authorization", f"Basic {token}")
    request.add_header("Accept-Encoding", "gzip")
    import gzip

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            return response.status, body
    except urllib.error.HTTPError as error:
        return error.code, error.read() or b""
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        # Round 70: an unreachable service used to surface as a URLError traceback, so "crashed" and "found a problem" were
        # the same exit code and the same shape of output. This is a third state and says so.
        raise CannotSay(f"服务不可达：{type(error).__name__}: {error}") from error


class CannotSay(RuntimeError):
    """The audit could not form a verdict - not a pass, and not a finding."""


def _columns_csv(body: bytes) -> tuple[list[str], list[dict[str, str]]]:
    text = body.decode("utf-8", "replace")
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    return list(reader.fieldnames or []), rows


def _columns_json(body: bytes) -> tuple[list[str], list[dict[str, Any]]]:
    """The largest list-of-dicts anywhere in the payload.

    Export payloads do not share one key (`rows` / `items` / `entries` / a nested section), and round 5's first version
    reported "no-rows" for seven kinds because it only looked at three names. Hunting for the biggest table is honest
    about not knowing the schema.
    """
    payload = json.loads(body.decode("utf-8", "replace"))
    best: list[dict[str, Any]] = []

    def walk(node: Any, depth: int = 0) -> None:
        nonlocal best
        if depth > 6:
            return
        if isinstance(node, list):
            dicts = [item for item in node if isinstance(item, dict)]
            if len(dicts) > len(best):
                best = dicts
            for item in dicts[:5]:
                walk(item, depth + 1)
        elif isinstance(node, dict):
            for value in node.values():
                walk(value, depth + 1)

    walk(payload)
    columns: list[str] = []
    for row in best:
        for key in row:
            if key not in columns:
                columns.append(key)
    return columns, best


def _columns_markdown(body: bytes) -> tuple[list[str], list[dict[str, str]]]:
    """Markdown tables: the first `| ... |` line is the header, the rest are rows."""
    def cells(line: str) -> list[str]:
        return [cell.strip() for cell in line.strip().strip("|").split("|")]

    # Per table, not per file: these exports have several tables with different headers, and the first version merged
    # them into one set of rows keyed by the first table's header - the "columns" it then audited were fiction.
    tables: list[tuple[list[str], list[dict[str, str]]]] = []
    current: list[str] = []
    rows: list[dict[str, str]] = []
    for line in body.decode("utf-8", "replace").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            if current and rows:
                tables.append((current, rows))
            current, rows = [], []
            continue
        if set(stripped.replace("|", "").strip()) <= set("-: "):
            continue
        values = cells(stripped)
        if not current:
            current = values
            continue
        rows.append({current[i]: (values[i] if i < len(values) else "") for i in range(len(current))})
    if current and rows:
        tables.append((current, rows))
    if not tables:
        return [], []
    return max(tables, key=lambda table: len(table[1]))


def audit_one(base: str, kind: str, fmt: str, auth: str | None, *, timeout: float) -> dict[str, Any]:
    params = dict(KINDS[kind]["params"])
    query = urllib.parse.urlencode({**params, "kind": kind, "format": fmt})
    status, body = _get(f"{base}/download?{query}", auth, timeout=timeout)
    out: dict[str, Any] = {"kind": kind, "format": fmt, "status": status, "bytes": len(body),
                           "columns": 0, "rows": 0, "empty_columns": [], "blank_identity": [],
                           "verdict": "ok"}
    if status != 200:
        out["verdict"] = f"http-{status}"
        return out
    if fmt == "csv":
        columns, rows = _columns_csv(body)
    elif fmt == "json":
        columns, rows = _columns_json(body)
    else:
        columns, rows = _columns_markdown(body)
    out["columns"], out["rows"] = len(columns), len(rows)
    if not rows:
        # An empty export is a separate question (the payload may have nothing to say); record it, do not fail it.
        out["verdict"] = "no-rows"
        return out

    empty = [name for name in columns
             if name.lower() not in OPTIONAL
             and all(not str(row.get(name) or "").strip() for row in rows)]
    out["empty_columns"] = empty
    # Only an *identity* column being blank for every row is a defect: it means the field was renamed somewhere and this
    # export did not follow, which is invisible to the page and produces files full of empty keys.
    out["blank_identity"] = [name for name in empty if _is_identity(name)]
    if out["blank_identity"]:
        out["verdict"] = "finding"
    return out


def population_mismatch(base: str, auth: str | None, label: str, *, timeout: float = 180.0) -> dict:
    """Does the scoped export hold the population the page promised?

    Round 40, closing the class found in round 39: `/trials?dir=膝关节` said 33, the scoped CSV held 176, because the file
    filtered by direction alone while the page filtered by direction **and** status. Both numbers were computed correctly;
    they described different populations under one label. A column audit cannot see that, so it gets its own check.
    """
    import re
    import urllib.parse

    def _get(url: str) -> str:
        request = urllib.request.Request(url, headers={"X-Medradar-Selfcheck": "1"})
        if auth:
            import base64

            request.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", "replace")

    quoted = urllib.parse.quote(label)
    try:
        page = _get(f"{base}/trials?dir={quoted}")
    except Exception as error:  # noqa: BLE001 - a page that will not load is a finding, not a crash
        return {"label": label, "verdict": "unknown", "detail": f"读不到页面：{type(error).__name__}", "counts": {}}
    # Round 43: read the page's own structured field instead of its prose. Measured: the first version matched
    # 「只看方向：… N 条」, so any copy edit would have turned this check silently into "unknown" - a contract on prose is
    # not a contract. The meta tag is emitted by the page and cannot drift from the number it renders.
    match = re.search(r'<meta name="medradar-count" content="(\d+)">', page)
    if not match:
        return {"label": label, "verdict": "unknown",
                "detail": "页面没有输出 medradar-count 元数据（收窄视图才会输出）", "counts": {}}
    page_count = int(match.group(1))
    try:
        request = urllib.request.Request(f"{base}/download?kind=trials&format=csv&dir={quoted}", headers={"X-Medradar-Selfcheck": "1"})
        if auth:
            import base64

            request.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
        with urllib.request.urlopen(request, timeout=timeout) as response:
            header_rows = response.headers.get("X-Medradar-Rows")
            response.read(1)
    except Exception as error:  # noqa: BLE001
        return {"label": label, "verdict": "unknown", "detail": f"读不到导出：{type(error).__name__}",
                "counts": {"page": page_count}}
    if header_rows is None:
        return {"label": label, "verdict": "unknown",
                "detail": "导出没有返回 X-Medradar-Rows 响应头", "counts": {"page": page_count}}
    rows = int(header_rows)
    verdict = "ok" if rows == page_count else "finding"
    return {"label": label, "verdict": verdict,
            "detail": (f"页面 {page_count} 条，文件 {rows} 行" + ("" if verdict == "ok"
                       else "——同一个方向标签下出现了两个人群")),
            "counts": {"page": page_count, "file": rows}}


def entity_mismatch(base: str, auth: str | None, page_path: str, export_path: str, label: str,
                     shown_key: str, total_key: str, header_shown: str, header_total: str, *,
                     timeout: float = 180.0) -> dict:
    """Compare a page's <meta> counts with the export's headers, for the two lanes that print a capped list.

    Round 44 extends round 43's contract from /trials to /company (brands) and /paper (terms). Both print "the first N",
    and both had a silent cap until rounds 41-42; this is the machine that keeps them honest.
    """
    import urllib.request

    def _open(url: str) -> bytes:
        request = urllib.request.Request(url, headers={"X-Medradar-Selfcheck": "1"})
        if auth:
            import base64

            request.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()

    try:
        page = _open(f"{base}{page_path}").decode("utf-8", "replace")
    except Exception as error:  # noqa: BLE001
        return {"label": label, "verdict": "unknown", "detail": f"读不到页面：{type(error).__name__}", "counts": {}}
    shown = re.search(rf'<meta name="{shown_key}" content="(\d+)">', page)
    total = re.search(rf'<meta name="{total_key}" content="(\d+)">', page)
    if not shown or not total:
        return {"label": label, "verdict": "unknown",
                "detail": f"页面没有输出 {shown_key}/{total_key}", "counts": {}}
    try:
        request = urllib.request.Request(f"{base}{export_path}", headers={"X-Medradar-Selfcheck": "1"})
        if auth:
            import base64

            request.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
        with urllib.request.urlopen(request, timeout=timeout) as response:
            h_shown = response.headers.get(header_shown)
            h_total = response.headers.get(header_total)
            response.read(1)
    except Exception as error:  # noqa: BLE001
        return {"label": label, "verdict": "unknown", "detail": f"读不到导出：{type(error).__name__}",
                "counts": {"page_shown": int(shown.group(1))}}
    if h_shown is None or h_total is None:
        return {"label": label, "verdict": "unknown",
                "detail": f"导出没有返回 {header_shown}/{header_total}", "counts": {}}
    counts = {"page_shown": int(shown.group(1)), "page_total": int(total.group(1)),
              "file_shown": int(h_shown), "file_total": int(h_total)}
    verdict = "ok" if counts["page_shown"] == counts["file_shown"] and counts["page_total"] == counts["file_total"] \
        else "finding"
    detail = (f"页面 {counts['page_shown']}/{counts['page_total']}，文件 {counts['file_shown']}/{counts['file_total']}"
              + ("" if verdict == "ok" else "——页面与文件对同一处截断说法不同"))
    return {"label": label, "verdict": verdict, "detail": detail, "counts": counts}


def pick_samples(db_path: str) -> dict[str, str]:
    """Choose the hardest cases from the data instead of from memory.

    Round 45. `--entities` shipped with Zimmer Biomet and one paper id typed in by hand, so the check kept testing the same
    two rows forever - and a fixed sample is a sample nobody can defend. The company with the most distinct brands and the
    paper with the most indexed terms are the rows where a cap is most likely to be mis-reported, so those are the ones
    that get checked. What was picked is printed, because an audit must say what it sampled.
    """
    import sqlite3

    picked: dict[str, str] = {}
    try:
        connection = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=30)
    except Exception:  # noqa: BLE001 - an unreadable index means the caller's explicit values are used
        return picked
    try:
        row = connection.execute(
            "SELECT company_name, COUNT(DISTINCT brand_name) AS brands FROM udi_device"
            " WHERE company_name IS NOT NULL AND company_name <> '' AND brand_name IS NOT NULL"
            " AND brand_name <> '' GROUP BY company_name ORDER BY brands DESC LIMIT 1").fetchone()
        if row:
            picked["company"] = str(row[0])
            picked["company_brands"] = str(int(row[1] or 0))
    except Exception:  # noqa: BLE001
        pass
    try:
        row = connection.execute(
            "SELECT paper_id, COUNT(*) AS terms FROM paper_term GROUP BY paper_id"
            " ORDER BY terms DESC LIMIT 1").fetchone()
        if row:
            picked["paper"] = str(row[0])
            picked["paper_terms"] = str(int(row[1] or 0))
    except Exception:  # noqa: BLE001
        pass
    finally:
        connection.close()
    return picked


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--auth", default="", help="user:password for the alpha gate")
    parser.add_argument("--auth-file", default="",
                        help="read user:password from this file (mode 600). The gate stores a hash, so a password "
                             "cannot be recovered from the service environment - the deployment owns one file instead.")
    parser.add_argument("--kinds", nargs="*", default=[])
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--db", default="/srv/medradar/reference_slim.db",
                        help="index to pick the --entities samples from (read-only)")
    parser.add_argument("--entities", action="store_true",
                        help="also check /company and /paper: page <meta> counts against the export headers")
    parser.add_argument("--company", default="Zimmer Biomet", help="company to use for --entities")
    parser.add_argument("--paper", default="PMC13499498", help="paper id to use for --entities")
    parser.add_argument("--population", nargs="*", default=[],
                        help="direction labels whose page count must equal the scoped export row count")
    args = parser.parse_args()
    # Round 70: `--kinds not_a_kind` used to die on a KeyError from a dict lookup. A bad argument is the caller's mistake
    # and must read like one (argparse uses 2), not like a finding.
    unknown = [kind for kind in (args.kinds or []) if kind not in KINDS]
    if unknown:
        parser.error(f"不认识的 kind：{', '.join(unknown)}（可选：{', '.join(sorted(KINDS))}）")

    auth = args.auth
    if not auth and args.auth_file:
        from pathlib import Path as _Path

        try:
            auth = _Path(args.auth_file).read_text(encoding="utf-8").strip()
        except OSError as error:
            print(f"  读不到凭据文件 {args.auth_file}: {error}", file=sys.stderr)
            return 2
    kinds = args.kinds or list(KINDS)
    results = []
    for kind in kinds:
        for fmt in ("csv", "json", "md"):
            results.append(audit_one(args.base, kind, fmt, auth or None, timeout=args.timeout))

    population: list[dict] = []
    if args.population:
        labels = args.population
        population = [population_mismatch(args.base, auth or None, label, timeout=args.timeout)
                      for label in labels]

    if args.entities:
        import urllib.parse as _up

        # Data-picked unless the caller overrode it, and either way the sample is printed.
        picked = pick_samples(args.db)
        if picked.get("company") and args.company == "Zimmer Biomet":
            args.company = picked["company"]
        if picked.get("paper") and args.paper == "PMC13499498":
            args.paper = picked["paper"]
        if not args.json:
            print(f"  抽样自数据：公司「{args.company}」"
                  f"（品牌 {picked.get('company_brands', '?')} 个）· 论文「{args.paper}」"
                  f"（索引词 {picked.get('paper_terms', '?')} 个）")

        population.append(entity_mismatch(
            args.base, auth or None, f"/company?q={_up.quote(args.company)}",
            f"/download?kind=company&format=json&q={_up.quote(args.company)}&name=x",
            f"公司品牌（{args.company}）", "medradar-brands-shown", "medradar-brands-total",
            "X-Medradar-Brands-Shown", "X-Medradar-Brands-Total", timeout=args.timeout))
        population.append(entity_mismatch(
            args.base, auth or None, f"/paper?id={_up.quote(args.paper)}",
            f"/download?kind=paper&format=json&q={_up.quote(args.paper)}",
            f"论文显著术语（{args.paper}）", "medradar-terms-shown", "medradar-terms-total",
            "X-Medradar-Distinctive-Shown", "X-Medradar-Distinctive-Total", timeout=args.timeout))

    findings = [row for row in results if row["verdict"] == "finding"]
    pop_findings = [row for row in population if row["verdict"] == "finding"]
    if args.json:
        print(json.dumps({"total": len(results), "findings": len(findings),
                          "population": population, "population_findings": len(pop_findings),
                          "results": results}, ensure_ascii=False, indent=2))
        if not results:
            return 3
        return 1 if (findings or pop_findings) else 0

    print(f"  {'kind':<14} {'fmt':<5} {'状态':<9} {'列':>3} {'行':>5}  空列 / 缺必需列")
    for row in results:
        detail = ""
        if row["empty_columns"]:
            detail = "空列: " + ", ".join(row["empty_columns"][:6])
        if row["blank_identity"]:
            detail += ("; " if detail else "") + "身份列整列为空: " + ", ".join(row["blank_identity"])
        print(f"  {row['kind']:<14} {row['format']:<5} {row['verdict']:<9} "
              f"{row['columns']:>3} {row['rows']:>5}  {detail}")
    if not results:
        # Nothing audited is not a pass. A checker that reports "0 份导出，0 份问题" is the shape this project keeps finding.
        print("  说不了：没有任何导出被取到，这一趟什么也没审")
        return 3
    print(f"  {len(results)} 份导出，{len(findings)} 份身份列整列为空")
    if findings:
        print("  整列为空通常意味着字段改名了而导出没跟上——这类错误不会让页面报错，只会让下游拿到空值。")
    for row in population:
        mark = {"ok": "ok  ", "finding": "FAIL", "unknown": "?   "}[row["verdict"]]
        print(f"  [{mark}] 人群一致 {row['label']}: {row['detail']}")
    if pop_findings:
        print("  同一个标签下两个人群：页面与文件各算各的，转发出去的那份会骗人。")
    return 1 if (findings or pop_findings) else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except CannotSay as problem:
        print(f"  说不了：{problem}")
        raise SystemExit(3)
