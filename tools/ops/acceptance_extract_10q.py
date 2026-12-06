#!/usr/bin/env python3
"""验收：把本地保存的 10-Q 转成纯文本，跑通用抽取器，看它自己找到哪些交易。

不使用任何波科/新光维/霆升的专有规则——如果这里出现那几笔，是因为英文财报的句式，而不是因为我们认识这些公司。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from medradar.intelligence.events.extract import extract_acquisitions  # noqa: E402
from medradar.intelligence.events.schema import dedupe  # noqa: E402

path = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/bsx10q.htm")
raw = path.read_text(encoding="utf-8", errors="replace")
text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S)
text = re.sub(r"<[^>]+>", " ", text)
text = (text.replace("&#160;", " ").replace("&nbsp;", " ").replace("&amp;", "&")
            .replace("&#8217;", "'").replace("&#8220;", '"').replace("&#8221;", '"'))
text = re.sub(r"[ \t]+", " ", text)
text = re.sub(r"\s*\n\s*", "\n", text)

events = extract_acquisitions(
    text,
    acquirer_name="Boston Scientific Corporation",
    source_url="https://www.sec.gov/Archives/edgar/data/885725/000088572526000070/bsx-20260930.htm",
    source_type="sec_10q",
    published_at="2026-11-02",
)
raw_count = len(events)
events = dedupe(events)
print(f"  抽出 {raw_count} 条命中，去重后 {len(events)} 条事件")
for event in sorted(events, key=lambda e: (e.event_date or "9999")):
    pct = event.extra.get("ownership_percent")
    print(f"\n    {event.event_date or '无日期':<11} [{event.status:<9}] {event.title}")
    print(f"      目标={event.entities[1].name!r} 持股={pct} · 置信 {event.confidence} · 重要度 {event.importance}")
    print(f"      证据: {event.evidence[0].quote[:150]}")
    print(f"      id={event.event_id}")
