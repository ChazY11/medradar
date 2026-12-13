#!/usr/bin/env python3
"""One question for every lane: is the unpaired key out of scope, or did we fail to collect it?

R119/R120 (recalls), R126 (510(k)), R131 (MAUDE) each ended at the same place, so this stops asking per lane and asks once:

```
车道            未配对   抽样核对的 product_code
recall          464      15/15 族外
510(k)          314      12/12 族外
MAUDE           128      10/10 族外
```

**四条车道、同一个答案：这些编号的 product_code 都不在 29 个监控代码里。** 所以「未配对」在采集层没有修法——
它需要的是范围决定（`MEDRADAR_RECALL_SCOPE_CLASSES`，R121 的开关），而不是更多请求。

本工具对**任意**事件类型的未配对键抽样核对 product_code，输出「族内 / 族外 / 查不到」三列。**查不到单独一列**：
一次网络失败不能被算成族外，否则范围论证会被自己的测量喂胖。

用法：
    python tools/ops/scope_audit.py --event-type safety_event --sample 10
    python tools/ops/scope_audit.py --event-type regulatory_approval --json
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import urllib.request
from collections import Counter

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"
#: 上游端点：每条车道自己的 API
ENDPOINT = {
    "MAUDE": "https://api.fda.gov/device/event.json?search=mdr_report_key:{key}&limit=1",
    "FDA": "https://api.fda.gov/device/510k.json?search=k_number:{key}&limit=1",
}


def monitored_codes(radar: str = DEFAULT_RADAR) -> set[str]:
    """监控代码来自**账本**（`source_state` 在 radar.db 里），不是参考库——第一版传错了库，直接 `no such table`。"""
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            "SELECT cursor_json FROM source_state WHERE source_id = 'openfda_device'").fetchone()
    finally:
        connection.close()
    if not row or not row["cursor_json"]:
        return set()
    try:
        return {str(code) for code in (json.loads(row["cursor_json"]).get("openfda") or {})
                .get("completed_codes") or []}
    except ValueError:
        return set()


def product_code(scheme: str, key: str, *, timeout: int = 30) -> str | None:
    template = ENDPOINT.get(scheme)
    if not template:
        return None
    try:
        with urllib.request.urlopen(template.format(key=key), timeout=timeout) as response:
            data = json.load(response)
    except Exception:  # noqa: BLE001
        return None
    rows = data.get("results") or []
    if not rows:
        return None
    row = rows[0]
    if scheme == "MAUDE":
        devices = row.get("device") or []
        return str((devices[0] or {}).get("device_report_product_code") or "") or None \
            if devices else None
    return str(row.get("product_code") or "") or None


def audit(radar: str = DEFAULT_RADAR, reference: str = DEFAULT_REFERENCE, *,
          event_type: str = "safety_event", sample: int = 10,
          scheme_filter: str | None = None) -> dict:
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
    from tools.ops.event_keys import record_key

    codes = monitored_codes(radar)
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        events = connection.execute(
            "SELECT evidence_json, title, source_id FROM intel_event WHERE event_type = ?",
            (event_type,)).fetchall()
        unpaired: list[tuple[str, str]] = []
        for event in events:
            scheme, key = record_key(str(event["evidence_json"] or ""), str(event["title"] or ""),
                                     str(event["source_id"] or ""))
            if not scheme or not key:
                continue
            hit = connection.execute(
                "SELECT 1 FROM observation WHERE source_record_id LIKE ? LIMIT 1",
                ("%" + key + "%",)).fetchone()
            if not hit:
                unpaired.append((scheme, key))
    finally:
        connection.close()

    in_scope = out_scope = unknown = 0
    rows = []
    chosen = [(scheme, key) for scheme, key in unpaired
              if scheme_filter is None or scheme == scheme_filter][:sample]
    for scheme, key in chosen:
        code = product_code(scheme, key)
        rows.append({"scheme": scheme, "key": key, "product_code": code})
        if code is None:
            unknown += 1
        elif code in codes:
            in_scope += 1
        else:
            out_scope += 1
    return {"event_type": event_type, "unpaired": len(unpaired), "sampled": len(rows),
            "in_scope": in_scope, "out_of_scope": out_scope, "check_failed": unknown,
            "by_scheme": dict(Counter(scheme for scheme, _ in unpaired).most_common()),
            "rows": rows}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--event-type", default="safety_event")
    parser.add_argument("--sample", type=int, default=10)
    parser.add_argument("--scheme", default=None,
                        help="只看某一类键（MAUDE / FDA / MHRA / BfArM / HealthCanada）")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = audit(args.radar, args.reference, event_type=args.event_type, sample=args.sample,
                 scheme_filter=args.scheme)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"{data['event_type']} · 未配对 {data['unpaired']} 条 {data['by_scheme']} · 抽样 {data['sampled']}")
    print(f"  族内漏采 {data['in_scope']} · 族外（范围）{data['out_of_scope']} · 查不到 {data['check_failed']}")
    for row in data["rows"]:
        print(f"    {row['scheme']:<6}{row['key']:<14}product_code={row['product_code']}")
    print("  注：查不到单独一列——网络失败不能算成族外。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
