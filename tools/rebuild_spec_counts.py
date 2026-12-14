"""Recompute `spec_counts` from the corpus — it is five days stale and the extractor changed under it.

Measured 2026-12-10:

    spec_counts.computed_at = 2026-12-05 for all 40,731 rows   (rounds 648 and 661 changed the rules after)
    sample of 500 rows where specs = 0:  re-running `extract_parameters` on the same section text yields
                                         specs for 189 of them (38 %)

So the table is not describing the extractor's current behaviour; it is describing the extractor as it was on
05 December. Quoting 「34 % of summaries have a parameter」 from it understates the product.

This rebuilds only the counts (`sections`, `specs`, `rejected`, `computed_at`, `file_mtime`). It does not touch
any other table and it does not re-fetch anything: the section text is the sidecar corpus already on disk.

    python tools/rebuild_spec_counts.py --db /srv/medradar/data/radar/radar.db \
        --corpus /srv/medradar/intel/corpus510k --limit 500
    python tools/rebuild_spec_counts.py --db ... --report
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

from medradar.radar import specs as spec_rules  # noqa: E402


def _count(connection: sqlite3.Connection) -> tuple[int, int]:
    total = int(connection.execute("SELECT COUNT(*) FROM spec_counts").fetchone()[0])
    with_specs = int(connection.execute(
        "SELECT COUNT(*) FROM spec_counts WHERE specs > 0").fetchone()[0])
    return total, with_specs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--db", required=True)
    parser.add_argument("--corpus", default="/srv/medradar/intel/corpus510k")
    parser.add_argument("--limit", type=int, default=0, help="0 = every sidecar on disk")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args(argv)

    connection = sqlite3.connect(args.db, timeout=120)
    # 线上有别的连接在写（第 271 轮实测 database is locked）
    connection.execute("PRAGMA busy_timeout = 30000")
    connection.execute("CREATE TABLE IF NOT EXISTS spec_counts_meta ("
                       "key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    # 新库上空表不存在时 _count() 会直接 OperationalError——补上同名 schema（与 spec_counts.py 一致）。
    connection.execute("CREATE TABLE IF NOT EXISTS spec_counts ("
                       "identifier TEXT PRIMARY KEY, sections INTEGER NOT NULL, specs INTEGER NOT NULL,"
                       " rejected INTEGER NOT NULL, computed_at TEXT NOT NULL,"
                       " file_mtime REAL NOT NULL DEFAULT 0)")
    try:
        total, with_specs = _count(connection)
        if args.report:
            print(f"  spec_counts {total:,} 行 · 有规格 {with_specs:,}（{with_specs / total:.0%}）")
            for row in connection.execute(
                    "SELECT substr(computed_at,1,10) d, COUNT(*) n FROM spec_counts"
                    " GROUP BY 1 ORDER BY 2 DESC LIMIT 4"):
                print(f"     computed_at {row[0]}: {row[1]:,}")
            return 0

        files = sorted(glob.glob(os.path.join(args.corpus, "*.json")))
        if args.limit:
            files = files[:args.limit]
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        updated = gained = lost = 0
        for index, path in enumerate(files, 1):
            stem = os.path.basename(path).replace("510k_summary_", "").rsplit(".", 1)[0].upper()
            # 第 365 轮：**必须走页面同一条路**。`summarise_document` 在 stored sections 过期时按当前
            # parser 重切正文；直接读 sidecar 的 sections 会给出与页面不一致的数。实测 200 份样本：
            # raw 合计 721 vs page 622，25 份不同（K221714 raw 18 / page 0；K103385 raw 0 / page 1）——
            # 上一轮用 raw sections 覆盖全表，等于把页面那 763 份「有参数」的文档写成了 0。
            from medradar.radar.device_view import summarise_document
            try:
                summary = summarise_document(args.corpus, stem)
            except Exception:  # noqa: BLE001 - one unreadable sidecar is not the run
                continue
            sections = dict(getattr(summary, "sections", None) or {})
            # Round 723. **The first rebuild concatenated every section and over-counted by 31 %.**
            #
            # Measured on 400 documents this tool had just credited with specs: only 276 (69 %) still had
            # them under `specs_from_sections`, the function the page actually calls. The rest came from
            # `indications` (107 of the 400), `submission_identity`, `applicant_identity`, `conclusion` and
            # `intended_use` — sections where a number with a unit is a clinical statistic, not a parameter.
            #
            # Using the page's own function makes the table and the page one number. A count that disagrees
            # with the page is worse than no count: it gets quoted in a report and contradicted on screen.
            result = spec_rules.specs_from_sections(stem, sections).to_dict()
            found = int(result.get("count") or 0)
            rejected = int(result.get("rejected_implausible") or 0)
            previous = connection.execute(
                "SELECT specs FROM spec_counts WHERE identifier = ?", (stem,)).fetchone()
            before = int(previous[0]) if previous else 0
            connection.execute(
                "INSERT INTO spec_counts(identifier, sections, specs, rejected, computed_at, file_mtime)"
                " VALUES(?,?,?,?,?,?) ON CONFLICT(identifier) DO UPDATE SET"
                " sections=excluded.sections, specs=excluded.specs, rejected=excluded.rejected,"
                " computed_at=excluded.computed_at, file_mtime=excluded.file_mtime",
                (stem, len(sections), found, rejected, stamp,
                 os.path.getmtime(path) if os.path.exists(path) else None))
            updated += 1
            if found and not before:
                gained += 1
            elif before and not found:
                lost += 1
            if index % 2000 == 0:
                connection.commit()
                print(f"  {index}/{len(files)} · 新增 {gained:,} · 丢失 {lost:,}", flush=True)
        connection.commit()
        # 第 363 轮：**重建了计数却不写指纹**，basis_check 仍会说「旧规则构建」，逼着人再跑一次
        # tools/spec_counts.py。这里写同一个 code_fingerprint（同一个模块函数），两条路径一致。
        from tools.spec_counts import code_fingerprint
        connection.execute("INSERT OR REPLACE INTO spec_counts_meta (key, value)"
                           " VALUES ('code_fingerprint', ?)", (code_fingerprint(),))
        connection.commit()
        total, with_specs = _count(connection)
        print(f"  更新 {updated:,} 行 · 新增 {gained:,} · 丢失 {lost:,}")
        print(f"  覆盖率: {with_specs:,} / {total:,}（{with_specs / total:.0%}）")
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
