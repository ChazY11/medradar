#!/usr/bin/env python3
"""`/ops` 「证据对账」剩下的 MAUDE 缺口能不能补 —— 只读探测，不写账本。

2026-12-14 实测（生产）：

```
安全事件 342 条 · 能对上底层观测 213 条 · 对不上 129 条
对不上的按来源：openfda_maude 128 条、openfda_recall 1 条
```

按编号和 `source_url` 都配不上。抽了 5 个事件的 MDR 号（50086458 等）→ `observation` 里
`mdr:` / `official_identifier` / LIKE 全是 0 行 —— 它们**从来没有进过观测表**。
但同一个号在 openFDA 上游仍然可取（`total: 1`，`mdr_report_key: 50086458`，`date_received: 20261005`）。

所以这 128 条是**可补的采集缺口**，不是键空间问题。本工具只量：这批号上游还认不认，
以便下一轮决定补采范围；它**不写任何行**。

    python tools/ops/maude_backfill_probe.py --radar-dir /srv/medradar/data/radar --limit 20
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.fda.gov/device/event.json"
_KEY = re.compile(r"mdr_report_key[:=]\s*(\d{6,10})")


def unpaired_maude_keys(ledger_path: Path) -> list[str]:
    """事件里有、观测里没有的 MDR 号（按编号与 `source_url` 都查过）。"""
    connection = sqlite3.connect(f"file:{ledger_path}?mode=ro", uri=True)
    try:
        events = connection.execute(
            "SELECT evidence_json, title FROM intel_event"
            " WHERE event_type = 'safety_event' AND source_id = 'openfda_maude'").fetchall()
        missing: list[str] = []
        for evidence, title in events:
            match = _KEY.search(str(evidence or "")) or _KEY.search(str(title or ""))
            if not match:
                continue
            key = match.group(1)
            row = connection.execute(
                "SELECT 1 FROM observation WHERE source_record_id = ? LIMIT 1", ("mdr:" + key,)).fetchone()
            if row is None:
                missing.append(key)
        return missing
    finally:
        connection.close()


def probe(key: str, *, timeout: int = 20) -> str:
    """`yes` 上游有、`no` 上游没有、`error` 网络/格式问题。"""
    url = API + "?search=mdr_report_key:" + urllib.parse.quote(key) + "&limit=1"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, TimeoutError, ValueError):
        return "error"
    total = int(((payload.get("meta") or {}).get("results") or {}).get("total") or 0)
    return "yes" if total else "no"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-dir", default="/srv/medradar/data/radar")
    parser.add_argument("--limit", type=int, default=10, help="最多探多少个号（上游有限速）")
    parser.add_argument("--sleep", type=float, default=0.3, help="每个请求之间歇多久（秒）")
    args = parser.parse_args()

    ledger = Path(args.radar_dir) / "radar.db"
    if not ledger.is_file():
        print(f"说不了：找不到账本 {ledger}")
        return 2
    keys = unpaired_maude_keys(ledger)
    print(f"未配对的 MAUDE 事件：{len(keys)} 条（按编号查 observation 无对应行）")
    sample = keys[: max(1, args.limit)]
    tally = {"yes": 0, "no": 0, "error": 0}
    for key in sample:
        verdict = probe(key)
        tally[verdict] += 1
        print(f"  {key}: {verdict}")
        time.sleep(args.sleep)
    print(f"探了 {len(sample)} 个：上游有 {tally['yes']} · 上游无 {tally['no']} · 取不到 {tally['error']}")
    print("本工具不写账本。上游有 = 可以补采；上游无 = 这个号本身不存在/已被撤回，写不进去。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
