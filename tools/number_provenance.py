"""Round 137: where each number on the pages comes from, recomputed rather than asserted.

For AUDIT_31 the question is not 「are the numbers right」 but 「does every number have a source I can name」. So each case below carries:
the sentence fragment as it appears, the claim, the SQL or the call that produces it, and the unit. The tool recomputes the value and
compares it with the number printed in the fragment.

    python tools/number_provenance.py            # exit 0 all traceable and equal, 1 a mismatch, 3 cannot check

This is deliberately narrower than 「all numbers」: it covers the ones a reader makes a decision on - the patent gap, the assignee count,
the search-hit split, the device and failure populations. Numbers already recomputed by `patent_audit` / `preprints_audit` /
`remeasure` are not repeated here.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DB = "/srv/medradar/reference_slim.db"
DEFAULT_RADAR = "/srv/medradar/data/radar"


@dataclass(frozen=True)
class Trace:
    label: str
    fragment: str      # the sentence fragment, with the number written as {value}
    claim: str         # what the sentence says the number is
    source: str        # the SQL that produces it
    unit: str


TRACES: tuple[Trace, ...] = (
    Trace("applicant-rows",
          "另有 {value} 条是 检索命中",
          "检索命中（query_matched）的行数——不是申请人记录",
          "SELECT count(*) FROM bulk_patent_assignee WHERE assignee_type = 'query_matched'",
          "行"),
    Trace("assignee-gap",
          "专利还差 2,467 条申请人记录、 {value} 个受让人",
          "受让人还差多少（目标 500）",
          "SELECT max(0, 500 - count(DISTINCT organization_norm)) FROM bulk_patent_assignee "
          "WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'",
          "个受让人"),
    Trace("device-population",
          "UDI 设备注册 {value}",
          "UDI 器械总数",
          "SELECT sum(device_count) FROM udi_company",
          "台器械"),
    Trace("attempt-count",
          "{value} 次记录的尝试",
          "抓取尝试的记账条数",
          "SELECT count(*) FROM patent_fetch_attempt",
          "次"),
    # Round 154: the clause panel (round 145) and the health table (round 153) added two more summary surfaces. Three summaries that
    # cannot be compared are three chances to disagree, so the panel's numbers join this table. These two come from the corpus files,
    # through the **same** counting function the page uses.
    Trace("papers-downgraded",
          "{value} 条已经",
          "已降级为摘要的论文数（含声明）",
          "corpus:downgraded",
          "条"),
    Trace("papers-notices",
          "其中 {value} 条其实是撤稿或撤版声明",
          "降级里其实是撤稿/撤版声明的那几条",
          "corpus:notices",
          "条"),
)


def _corpus_value(name: str, radar: str) -> int | None:
    """Read the corpus counts through the page's own function, so a summary and its evidence cannot diverge."""
    try:
        import sys
        from pathlib import Path as _P

        root = _P(__file__).resolve().parents[1]
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from medradar.radar.pages import _bodyless_summary_counts

        counts = _bodyless_summary_counts()
        if not counts:
            # The page's helper resolves the default radar directory itself; fall back to the explicit one for a non-default root.
            import json

            bodyless = json.loads((_P(radar) / "bodyless.json").read_text(encoding="utf-8"))
            abstracts = json.loads((_P(radar) / "paper_abstracts.json").read_text(encoding="utf-8"))
            from medradar.radar.pages import _bodyless_totals

            counts = _bodyless_totals(bodyless, abstracts)
        return int(counts.get(name) or 0)
    except Exception:  # noqa: BLE001
        return None


def _query(db: str, sql: str, *, radar: str = "") -> int | None:
    if sql.startswith("corpus:"):
        return _corpus_value(sql.split(":", 1)[1], radar)
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    except sqlite3.Error:
        return None
    try:
        row = conn.execute(sql).fetchone()
        return int(row[0]) if row and row[0] is not None else 0
    except sqlite3.Error:
        return None
    finally:
        conn.close()


def audit(db: str = DEFAULT_DB, *, html: str | None = None, radar: str = "") -> dict[str, object]:
    radar = radar or DEFAULT_RADAR
    if not Path(db).is_file():
        return {"verdict": "unknown", "reason": f"读不到 {db}", "findings": [], "rows": []}
    findings: list[dict[str, str]] = []
    rows: list[dict[str, object]] = []
    for trace in TRACES:
        value = _query(db, trace.source, radar=radar)
        if value is None:
            findings.append({"label": trace.label, "why": f"算不出来：{trace.source}"})
            continue
        row = {"label": trace.label, "value": value, "unit": trace.unit,
               "claim": trace.claim, "on_page": None}
        if html:
            # Tags break the fragment: the page writes `<b>775</b>` and a raw-HTML match finds nothing, which the first run
            # reported as three untested cases rather than three agreements. Strip first, then match the sentence a reader sees.
            plain = " ".join(re.sub(r"<[^>]+>", " ", html).split())
            pattern = re.escape(" ".join(trace.fragment.split())).replace(re.escape("{value}"), r"([\d,]+)")
            match = re.search(pattern, plain)
            if match:
                page_value = int(match.group(1).replace(",", ""))
                row["on_page"] = page_value
                if page_value != value:
                    findings.append({"label": trace.label,
                                     "why": f"页面写 {page_value}，重算得 {value}"})
        rows.append(row)
    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings, "rows": rows}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--radar", default=DEFAULT_RADAR, help="radar data directory, for the corpus-sourced traces")
    parser.add_argument("--html", nargs="+",
                        help="saved pages to compare against; fragments are looked for across all of them, because the numbers "
                             "live on different pages (/sources, /preprints)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    html = None
    if args.html:
        html = "\n".join(Path(item).read_text(encoding="utf-8", errors="replace") for item in args.html)
    report = audit(args.db, html=html, radar=args.radar)

    if args.json:
        import json

        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
    else:
        for row in report["rows"]:
            state = "" if row["on_page"] is None else (" 页面一致" if row["on_page"] == row["value"] else " 页面不一致")
            print(f"  {row['label']:<18}{str(row['value']):>10} {row['unit']:<8}{row['claim'][:34]}{state}")
        for item in report["findings"]:
            print(f"    [{item['label']}] {item['why']}")
        if report["verdict"] == "ok":
            print("  每个数都能追到一个来源，且与页面一致（未提供 --html 时只验来源）")
    if report["verdict"] == "unknown":
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
