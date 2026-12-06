#!/usr/bin/env python3
"""给已有的 1.01 类事件**原地**补对手方（不重扫、不换 event_id）。

为什么要原地改：`event_id` 由「类型+日期+参与方」决定，新增对手方会改变身份，重扫会插一条新行、留下旧的空壳。
这批共 26 条，量小且目标明确，直接按 evidence URL 取正文、抽对手方、写回 entities/title。

用法（服务器上）：
    python tools/ops/backfill_counterparty.py --db /srv/medradar/data/radar/radar.db
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import edgar  # noqa: E402
from medradar.intelligence.events.extract import extract_counterparty  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="backfill_counterparty")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--limit", type=int, default=40)
    args = parser.parse_args(argv)

    conn = sqlite3.connect(args.db, timeout=60)
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(
        "SELECT event_id, title, entities_json, evidence_json, extra_json FROM intel_event"
        " WHERE source_id='sec_edgar' AND extra_json LIKE '%1.01%' LIMIT ?", (args.limit,))]
    print(f"  待补对手方的 1.01 事件 {len(rows)} 条")

    filled = skipped = failed = 0
    for row in rows:
        entities = json.loads(row.get("entities_json") or "[]")
        if any(e.get("role") == "counterparty" for e in entities):
            skipped += 1
            continue
        try:
            evidence = json.loads(row.get("evidence_json") or "[]")
        except ValueError:
            evidence = []
        url = (evidence[0].get("url") if evidence else "") or ""
        if not url:
            failed += 1
            continue
        try:
            text = edgar.document_text(url)
        except Exception as error:  # noqa: BLE001
            print(f"    ! {row['event_id'][:14]} 正文取不到（{type(error).__name__}）")
            failed += 1
            continue
        found = extract_counterparty(text)
        if not found:
            skipped += 1
            continue
        party, kind = found
        entities.append({"name": party, "role": "counterparty", "raw": party, "identifier": None, "resolved_by": None})
        extra = json.loads(row.get("extra_json") or "{}")
        extra["counterparty"] = party
        extra["agreement_kind"] = kind
        company = row["title"].split(" · ")[0].strip()
        title = f"{company} 与 {party} 签订{kind}协议 · {row['title'].split('· ', 1)[-1]}"
        conn.execute("UPDATE intel_event SET entities_json=?, extra_json=?, title=?, updated_at=datetime('now')"
                     " WHERE event_id=?", (json.dumps(entities, ensure_ascii=False),
                                           json.dumps(extra, ensure_ascii=False), title, row["event_id"]))
        filled += 1
        print(f"    ✓ {company[:26]:<28} → {party[:44]}（{kind}）")

    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM intel_event WHERE extra_json LIKE '%1.01%'").fetchone()[0]
    with_party = 0
    for r in conn.execute("SELECT entities_json FROM intel_event WHERE extra_json LIKE '%1.01%'"):
        if any(e.get("role") == "counterparty" for e in json.loads(r[0] or "[]")):
            with_party += 1
    conn.close()
    print(f"\n  填充 {filled} · 跳过 {skipped} · 失败 {failed}")
    print(f"  1.01 类事件 {total} 条 · 有对手方 {with_party} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
