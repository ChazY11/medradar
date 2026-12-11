#!/usr/bin/env python3
"""产出速率：哪个源还在供货，哪个已经不出声了。（CLI 薄壳）

**为什么不是看事件数。** 事件表只有七天历史（全部事件都是 12-06 之后首次发现的），按事件算「每天多少」
对每个源都等于「它的全部」。真正的信号在 `observation` 表：那是**每次抓取看到新记录**留下的痕迹，
82,839 行，跨源跨月。

实测 2026-12-11：

    openfda_maude      33,643 条 · 48h 内 6,722 · 最后 0.6 天前   -> 在供货
    openfda_recall      6,795 条 · 48h 内     0 · 最后 6.2 天前   -> SLOW（它的节奏是 8 天一次批量刷新）
    draeger_official       31 条 · 48h 内     0 · 最后 24.1 天前  -> SILENT（已声明豁免，原因见 KNOWN_SILENT）

判据只有一份，在 `medradar/radar/throughput.py`——健康检查（R36）用的是同一个函数。**一个工具自己带一套
规则，另一个地方再写一套，两边迟早会给出不同的答案。**

只读。用法：

    python tools/ops/source_throughput.py
    python tools/ops/source_throughput.py --json
    python tools/ops/source_throughput.py --window 30
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.radar.throughput import KNOWN_SILENT, measure  # noqa: E402

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--window", type=int, default=30)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = measure(args.db, window_days=args.window)
    if not report.get("available"):
        print(f"产出速率 · 台账读不到：{report.get('reason')}")
        return 1
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"产出速率 · {report['sources']} 个源 · 检查于 {report['checked_at']}")
    print(f"  {'source':<26}{'observations':>13}{'48h':>7}{'silent(d)':>11}{'cadence(d)':>12}{'limit(d)':>10}  verdict")
    for row in report["rows"]:
        cadence = f"{row['expected_gap_days']}{'*' if row['gap_is_default'] else ''}"
        print(f"  {row['source'][:25]:<26}{row['observations']:>13,}{row['last_48h']:>7}"
              f"{row['days_since_new']:>11}{cadence:>12}"
              f"{row['silent_after_days']:>10}  {row['verdict']}")
    if any(row["gap_is_default"] for row in report["rows"]):
        print("  * 节奏是默认的一周（该源新增天数太少，量不出自己的节奏），限值因此更保守。")
    quiet = report.get("upstream_quiet") or []
    if quiet:
        print(f"\n  上游本来就安静（抓取正常、站点没有新内容）：{quiet}")
        print("  这不是故障：抓取最近成功过、没有连续失败，只是发布方这段时间没有发东西。")
    if report["silent"]:
        print(f"\n  静默（超过自身节奏 3 倍）：{report['silent']}")
        for source in report["exempt_silent"]:
            item = KNOWN_SILENT[source]
            print(f"    · {source} 已声明豁免：{item['reason']}（自 {item['since']}，复核 {item['review']}）")
        if report["unexpected_silent"]:
            print(f"    **未声明的静默**：{report['unexpected_silent']} —— 这才是要查的")
    else:
        print("\n  没有超出自身节奏的静默源。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
