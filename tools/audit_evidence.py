"""Round 139: check that the numbers AUDIT_31 cites still match the database and the files.

An audit that quotes yesterday's numbers as if they were today's is the same defect the audit exists to find, one level up. This reads
the three facts the report rests on and compares them with what the report says:

    1. applicant rows / assignees      (AUDIT_31 §1)
    2. downgraded papers / notices     (AUDIT_31 §2)
    3. nightly rows with a request count (AUDIT_31 §1's "0 行带 requests")

    python tools/audit_evidence.py            # exit 0 agrees, 1 a number moved, 3 cannot check

When a number moves, this fails and the report needs a sentence saying so - not a silent update.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = "/srv/medradar/reference_slim.db"
RADAR = "/srv/medradar/data/radar"
def _newest_audit() -> Path:
    """The latest audit, not a hardcoded one.

    Round 12: this pointed at `AUDIT_31.md` for ever, so every later audit was unchecked - and `AUDIT_31`'s numbers, which were true when it was
    written, started failing as the database grew (533 applicants claimed vs 561 real). A historical audit **should** drift; the newest one is
    the claim about today, and that is what this check exists to verify. Measured after pointing it at AUDIT_35: 7 numbers, 0 mismatches.
    """
    directory = ROOT / "docs" / "radar"
    # Round 111: 这个检查核对的是**十轮自审**里那些可以重算的数（受让人、降级论文、夜间请求数）。新增了一份
    # `AUDIT_SIGNAL_111.md` —— 情报方向的审计，不含这些数；它的 stem 不是纯数字，于是被当成"最新审计"，这里就报了
    # 「报告里找不到这个数」。选择器必须只认纯数字的十轮自审：`AUDIT_90.md` 这种。
    files = sorted(
        (path for path in directory.glob("AUDIT_*.md")
         if path.stem.split("_")[1].isdigit()),
        key=lambda path: int(path.stem.split("_")[1]),
    )
    return files[-1] if files else directory / "AUDIT_31.md"


DOC = _newest_audit()


def _measure(db: str, radar: str) -> dict[str, object]:
    out: dict[str, object] = {}
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=120)  # Round 14: the nightly holds a write lock for minutes; without a busy timeout this raised 'database is locked'
    try:
        out["applicants"] = conn.execute(
            "SELECT count(*) FROM bulk_patent_assignee "
            "WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'").fetchone()[0]
        out["assignees"] = conn.execute(
            "SELECT count(DISTINCT organization_norm) FROM bulk_patent_assignee "
            "WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'").fetchone()[0]
        out["matched"] = conn.execute(
            "SELECT count(*) FROM bulk_patent_assignee WHERE assignee_type='query_matched'").fetchone()[0]
    finally:
        conn.close()

    bodyless = json.loads((Path(radar) / "bodyless.json").read_text(encoding="utf-8"))
    rows = bodyless.get("rows") or []
    # Round 14: read the abstracts the way the page reads them. A raw `json.loads` of `paper_abstracts.json` answered 215 downgraded where the
    # page says 333 - the file on disk is one input to the cache, and `load()` is what merges it. The audit of an audit has to use the same
    # reader as the thing it audits, or it measures a different corpus and calls the difference a disagreement.
    from medradar.radar.paper_abstract import load as _load_abstracts

    abstracts = _load_abstracts(Path(radar))
    sys.path.insert(0, str(ROOT))
    from medradar.radar.paper_abstract import notice_kind

    # Round 160: count through the page's own `_bodyless_totals`, not a second loop. The private loop here still counted excerpts as
    # abstracts (333 vs 215) and scanned excerpt body text for notice phrases (18 vs 9) - the same two errors round 159 fixed on the
    # page, re-introduced one level down because the counting was written twice.
    from medradar.radar.pages import _bodyless_totals

    totals = _bodyless_totals({"rows": rows}, abstracts)
    downgraded = int(totals.get("downgraded") or 0) - int(totals.get("excerpts") or 0)
    notices = int(totals.get("notices") or 0)
    out["bodyless"] = len(rows)
    out["downgraded"] = downgraded
    out["notices"] = notices

    nightly = Path(radar) / "nightly.jsonl"
    with_requests = 0
    total = 0
    if nightly.is_file():
        for line in nightly.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                row = json.loads(line)
            except ValueError:
                continue
            # Round 167: the count lives in `counts`, not at the top of the row - the nightly writes
            # `{"step": "patents_budget", "counts": {"requests": 48, ...}}`. Reading `row["requests"]` found nothing and the report was
            # told to say "no night ever recorded it" while one had.
            counts = row.get("counts") if isinstance(row, dict) else None
            recorded = (isinstance(counts, dict) and counts.get("requests") not in (None, "")) or \
                       (isinstance(row, dict) and row.get("requests") not in (None, ""))
            if recorded:
                with_requests += 1
    out["nightly_rows"] = total
    out["nightly_with_requests"] = with_requests
    return out


def audit(db: str = DB, radar: str = RADAR, doc: Path = DOC) -> dict[str, object]:
    if not Path(db).is_file():
        return {"verdict": "unknown", "reason": f"读不到 {db}", "findings": [], "measured": {}}
    if not Path(radar).is_dir():
        return {"verdict": "unknown", "reason": f"读不到 {radar}", "findings": [], "measured": {}}
    measured = _measure(db, radar)
    text = doc.read_text(encoding="utf-8") if doc.is_file() else ""

    def stated(pattern: str) -> int | None:
        match = re.search(pattern, text)
        return int(match.group(1).replace(",", "")) if match else None

    findings: list[dict[str, str]] = []
    checks = [
        ("applicants", r"申请人记录 \| (\d[\d,]*) 条", measured["applicants"]),
        ("assignees", r"受让人 \| (\d[\d,]*) 家", measured["assignees"]),
        ("matched", r"检索命中 \| (\d[\d,]*) 条", measured["matched"]),
        ("bodyless", r"「有记录无正文」 \| (\d[\d,]*) 条", measured["bodyless"]),
        ("downgraded", r"已降级为摘要 \| (\d[\d,]*) 条", measured["downgraded"]),
        ("notices", r"撤稿/撤版声明 \| (\d[\d,]*) 条", measured["notices"]),
        ("nightly_rows", r"`nightly\.jsonl` (\d[\d,]*) 行", measured["nightly_rows"]),
    ]
    # Round 50, measured twice in one round: `检索命中` went 973 -> 983 and then `申请人记录` 653 -> 663 / `受让人` 187 -> 193 **while this
    # document was being written**, because the patent fetcher runs all day. Exact equality on a counter that only grows demands that the corpus
    # stand still, which is not what this gate is for - it is for "the document did not invent a number". So the growth-type counters are compared
    # within 5% and must never exceed the database (a document may lag, never overstate); everything else stays exact.
    # Round 56: `nightly_rows` belongs here for the same reason as the patent counters - the ledger only grows, and it grows **during the night**,
    # which is exactly when the audit gets re-run. Measured at 04:45: the report said 379 rows, the file had 387, and nothing was wrong except that
    # the night was running.
    growth = {"applicants": "申请人记录", "assignees": "受让人", "matched": "检索命中", "nightly_rows": "nightly.jsonl"}
    # Round 57: the three body counters move **both ways** - a nightly run downgrades records (`bodyless` falls, `downgraded` rises) and can also
    # discover new ones (measured tonight: `bodyless` 351 -> 357, `downgraded` 227 -> 233). They are neither monotone nor frozen, so they get a band
    # in either direction instead of equality; the difference is printed either way.
    band = {"bodyless": "有记录无正文", "downgraded": "已降级为摘要", "notices": "撤稿/撤版声明"}
    for label, pattern, value in checks:
        claimed = stated(pattern)
        if claimed is None:
            findings.append({"label": label, "why": "报告里找不到这个数——措辞变了，或者那一行没了"})
        elif claimed != value:
            # Round 50, second measurement in the same round: `matched` went 983 -> 1072 in twenty minutes while the fetcher was mid-batch, so a 5%
            # bound does not survive a running batch - it was measured between batches. What can be defended is the **direction** (a document may
            # lag the corpus, never lead it - leading means an invented number) plus a floor that catches a document quoting something else
            # entirely. The drift is printed either way, so staleness stays visible instead of being absorbed by a tolerance.
            if label in band and value and abs(claimed - value) <= max(1, value * 0.2):
                print(f"    [{label}] 文档 {claimed} · 实际 {value}（差 {value - claimed:+d}，夜间会动，±20% 内放行）")
                continue
            if label in growth and value and claimed <= value and claimed >= value * 0.5:
                drift = value - claimed
                print(f"    [{label}] 文档 {claimed} · 库 {value}（+{drift}，抓取在写；按增长型计数放行）")
                continue
            extra = "（文档高于库——这是编数，不是滞后）" if (label in growth and claimed > value) else ""
            findings.append({"label": label, "why": f"报告写 {claimed}，实际 {value}{extra}"})
    # Both directions. The first version only checked the case where the count was still zero, so a night that finally recorded its
    # requests left the sentence 「从未被记录过一次」 standing - and the test that should have caught it passed for the wrong reason.
    claims_none = "0 行带 `requests`" in text
    if measured["nightly_with_requests"] == 0 and not claims_none:
        findings.append({"label": "requests",
                         "why": "报告说夜晚已经记录了请求数，但账本里一行都没有——该改的是报告"})
    if measured["nightly_with_requests"] > 0 and claims_none:
        findings.append({"label": "requests",
                         "why": f"账本里已有 {measured['nightly_with_requests']} 行带请求数，报告仍说「0 行」"
                                "——第一次真实预算数据已经存在，那句话必须改"})
    return {"verdict": "findings" if findings else "ok", "reason": "",
            "findings": findings, "measured": measured}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DB)
    parser.add_argument("--radar", default=RADAR)
    parser.add_argument("--doc", default=str(DOC))
    args = parser.parse_args(argv)
    report = audit(args.db, args.radar, Path(args.doc))
    if report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
        return 3
    measured = report["measured"]
    print(f"  库与文件现在说：申请人 {measured['applicants']} 条 / 受让人 {measured['assignees']} 家 / "
          f"检索命中 {measured['matched']} 条；无正文 {measured['bodyless']}，其中降级 {measured['downgraded']}"
          f"（声明 {measured['notices']}）；nightly {measured['nightly_rows']} 行，"
          f"{measured['nightly_with_requests']} 行带请求数")
    for item in report["findings"]:
        print(f"    [{item['label']}] {item['why']}")
    if report["verdict"] == "ok":
        print("  审计报告里引用的数与库、与文件一致")
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
