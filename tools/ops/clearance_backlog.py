#!/usr/bin/env python3
"""Clearance events whose record is available upstream but absent from the observation ledger.

R124 left 314 unbacked 510(k) events and named the source: `openfda_510k` holds zero observations. This asks the question
that decides whether it is our gap or the agency's: **是上游没有，还是我们没采？**

实测 2026-12-12：

```
缺失的 510(k) 事件 314 条
抽样 10 个编号核对上游 https://api.fda.gov/device/510k.json?search=k_number:<K>
  K260712 total=1 · K261022 total=1 · … · K262916 total=1
  抽样中上游可得 10/10
openfda_device: watermark 2026-11-30 · 日跑 records_seen=13 · records_new=0 · 2026 年观测 43 条
```

**所以是采集缺口，不是发布缺口**：编号在上游一条一条都在，我们的采集车道每天只看 13 条。

抽样上限默认 12 条：**核对的目的是判断方向，不是把上游全部拉一遍**；工具把抽样数写在输出里，避免读者把 10/10 当成 314/314。

用法：
    python tools/ops/clearance_backlog.py
    python tools/ops/clearance_backlog.py --sample 12 --json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import urllib.request

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
K_NUMBER = re.compile(r"\b(K\d{6})\b")


def unbacked(radar: str = DEFAULT_RADAR) -> list[str]:
    """510(k) event numbers with no observation row under the canonical `510k:<K>` id."""
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        events = connection.execute(
            "SELECT title, evidence_json FROM intel_event"
            " WHERE event_type = 'regulatory_approval' AND source_id = 'openfda_510k'").fetchall()
        out: list[str] = []
        for event in events:
            match = K_NUMBER.search(str(event["evidence_json"] or "") + str(event["title"] or ""))
            if not match:
                continue
            key = match.group(1)
            found = connection.execute(
                "SELECT 1 FROM observation WHERE source_record_id = ? LIMIT 1", ("510k:" + key,)).fetchone()
            if not found:
                out.append(key)
    finally:
        connection.close()
    return out


def monitored_codes(radar: str = DEFAULT_RADAR) -> set[str]:
    """采集车道实际覆盖的产品代码。

    **R126 的要点**：`openfda_device` 的 window 查询带 `product_code` 白名单（`openfda.py` 的 `code_clause`），
    所以「每天 13 条」不是采集出了问题，是**监控族本来就这么宽**。R125 用「上游可得」判断成采集缺口，方向对、
    成因错：**这些编号上游都有，但它们的 product_code 不在监控族内（实测抽样 15/15 全在族外）**。
    """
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
        state = json.loads(row["cursor_json"]).get("openfda") or {}
    except ValueError:
        return set()
    return {str(code) for code in (state.get("completed_codes") or [])}


def product_code_of(number: str, *, timeout: int = 30) -> str | None:
    """Upstream `product_code` for one clearance, or None when the lookup itself fails."""
    url = f"https://api.fda.gov/device/510k.json?search=k_number:{number}&limit=1"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            data = json.load(response)
    except Exception:  # noqa: BLE001
        return None
    rows = data.get("results") or []
    return (str(rows[0].get("product_code") or "") or None) if rows else None


def upstream_has(number: str, *, timeout: int = 30) -> bool | None:
    """`True` available · `False` not published · `None` the check itself failed (never counted as either)."""
    url = f"https://api.fda.gov/device/510k.json?search=k_number:{number}&limit=1"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            data = json.load(response)
    except Exception:  # noqa: BLE001
        return None
    return int(((data.get("meta") or {}).get("results") or {}).get("total") or 0) > 0


def audit(radar: str = DEFAULT_RADAR, *, sample: int = 12) -> dict:
    numbers = unbacked(radar)
    checked = numbers[:sample]
    monitored = monitored_codes(radar)
    available = missing = unknown = in_scope = out_scope = 0
    rows = []
    for number in checked:
        verdict = upstream_has(number)
        code = product_code_of(number)
        rows.append({"number": number, "upstream": verdict, "product_code": code})
        if verdict is True:
            available += 1
        elif verdict is False:
            missing += 1
        else:
            unknown += 1
        # 只有「上游有、且产品代码在监控族内」才是我们该采而没采的缺口；
        # 「上游有、代码族外」是范围问题（R121 的开关），修法完全不同。
        if verdict and code and monitored:
            if code in monitored:
                in_scope += 1
            else:
                out_scope += 1
    return {"unbacked": len(numbers), "sampled": len(checked), "available_upstream": available,
            "not_published": missing, "check_failed": unknown,
            "in_scope_missed": in_scope, "out_of_scope": out_scope, "rows": rows}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--sample", type=int, default=12)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = audit(args.radar, sample=args.sample)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"510(k) 采集缺口 · 事件引用但库里没有的记录 {data['unbacked']} 条 · 抽样核对 {data['sampled']} 条")
    print(f"  上游可得 {data['available_upstream']} · 上游也没有 {data['not_published']} · 核对失败 {data['check_failed']}")
    print(f"  其中：代码在监控族内、我们漏采 {data['in_scope_missed']} · 代码在族外（范围问题）{data['out_of_scope']}")
    for row in data["rows"]:
        print(f"    {row['number']}  upstream={row['upstream']}  product_code={row['product_code']}")
    print(f"  注：抽样 {data['sampled']} 条只用于判断方向，不能外推成 {data['unbacked']} 条全可得。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
