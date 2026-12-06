#!/usr/bin/env python3
"""商业信号扫描：按 8-K item 代码 + 申报正文，产出事件。

用法：
    python tools/ops/scan_commercial_events.py --cik 885725 --since 2026-09-01
    python tools/ops/scan_commercial_events.py --watchlist --since 2026-10-01

设计要点（对指令 §4/§5 的落实）：
* 先读 **item 代码**（申报人自己的分类），再读正文取名字与日期；
* 只对 2.01 / 1.01 / 1.02 下载文档，其余按代码分类，不浪费对方带宽；
* 事件的身份由「类型+日期+参与方」决定，同一件事多来源报道仍是一条；
* `confidence`（证据强度）与 `importance`（商业影响）分别计算。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import edgar  # noqa: E402
from medradar.intelligence.events.extract import extract_acquisitions  # noqa: E402
from medradar.intelligence.events.schema import (Entity, Event, Evidence, dedupe,  # noqa: E402
                                                 link_deal_states)

#: 首批监测对象：指令 §7 点名的企业。
#:
#: **每一个 CIK 都从 SEC 官方映射 `https://www.sec.gov/files/company_tickers.json` 查出来，不凭记忆写。**
#: round 112 我凭记忆填了两个，实测：313807 是 **BP PLC**，1929628 是某只基金——两家"零事件"不是没有商业事件，
#: 而是我们查错了公司。这类错误在页面上看不出来（返回 0 条，很像"这家公司最近没事"），所以名单必须可复核：
#: 用 `--verify-watchlist` 逐个拉 company name 打印出来对。
#:
#: Mindray（迈瑞，深交所 300760）与 Dräger（德国 MDAX）**不在 SEC 的映射里**——不是"零事件"，是"这个源覆盖不到"，
#: 它们的商业公告要靠中国交易所披露平台与德国/欧盟的披露渠道，属于下一轮的接入范围。
WATCHLIST = {
    "Boston Scientific": 885725,        # BOSTON SCIENTIFIC CORP
    "Medtronic": 1613103,               # Medtronic plc
    "Johnson & Johnson": 200406,        # JOHNSON & JOHNSON
    "Stryker": 310764,                  # STRYKER CORP
    "GE HealthCare": 1932393,           # GE HealthCare Technologies Inc.
    "Philips": 313216,                  # KONINKLIJKE PHILIPS NV（外国私人发行人，走 6-K/20-F）
    "Becton Dickinson": 10795,          # BECTON DICKINSON & CO
    "Abbott": 1800,                     # ABBOTT LABORATORIES
    "Zimmer Biomet": 1136869,           # ZIMMER BIOMET HOLDINGS, INC.
    "Edwards Lifesciences": 1099800,    # Edwards Lifesciences Corp
}


def events_for_company(name: str, cik: int, since: str, limit: int) -> list[Event]:
    out: list[Event] = []
    for filing in edgar.filings(cik, since=since, limit=limit,
                               forms=("8-K", "10-Q", "10-K", "6-K", "20-F")):
        if filing.form in ("6-K", "20-F"):
            # 外国私人发行人没有 8-K item 代码，只能读正文（实测：飞利浦 698 份 6-K 的 items 全空）。
            try:
                text = edgar.document_text(filing.url)
            except Exception as error:  # noqa: BLE001
                print(f"    ! {name} {filing.accession} 正文取不到：{type(error).__name__}")
                continue
            out.extend(extract_acquisitions(
                text, acquirer_name=name, source_url=filing.url,
                source_type="sec_6k" if filing.form == "6-K" else "sec_20f",
                published_at=filing.filed))
            continue
        if filing.form.startswith("8-K"):
            event_type, why = edgar.classify_items(filing.items)
            if event_type == "other":
                continue
            if set(filing.item_codes()) & edgar.NEEDS_DOCUMENT:
                try:
                    text = edgar.document_text(filing.url)
                except Exception as error:  # noqa: BLE001 - 一份文档取不到不该中断整轮
                    print(f"    ! {name} {filing.accession} 正文取不到：{type(error).__name__}")
                    text = ""
                if text and event_type == "acquisition":
                    found = extract_acquisitions(
                        text,
                        acquirer_name=name,
                        source_url=filing.url,
                        source_type="sec_8k",
                        published_at=filing.filed,
                    )
                    if found:
                        out.extend(found)
                        continue
            # 没有可用正文时，仍按代码留下事件，但把"没有名字"写清楚
            out.append(
                Event(
                    event_type=event_type,
                    title=f"{name} · 8-K item {filing.items or '?'}（{why}）",
                    summary=f"{filing.form} 申报于 {filing.filed}；条款 {filing.items or '未列'}；正文未取或未解析出交易对象。",
                    entities=[Entity(name=name, role="subject", raw=name)],
                    evidence=[Evidence(url=filing.url, source_type="sec_8k", published_at=filing.filed,
                                       quote=f"8-K items: {filing.items}", location="filing metadata")],
                    event_date=filing.filed,
                    event_date_precision="day",
                    source_published_at=filing.filed,
                    status="announced",
                    confidence=0.55,
                    importance=0.35,
                    extra={"items": filing.items, "classified_by": why, "accession": filing.accession},
                )
            )
        elif filing.form in ("10-Q", "10-K", "6-K", "20-F"):
            try:
                text = edgar.document_text(filing.url)
            except Exception as error:  # noqa: BLE001
                print(f"    ! {name} {filing.accession} 正文取不到：{type(error).__name__}")
                continue
            out.extend(
                extract_acquisitions(
                    text,
                    acquirer_name=name,
                    source_url=filing.url,
                    source_type={"10-Q": "sec_10q", "10-K": "sec_10k"}.get(filing.form, "sec_other"),
                    published_at=filing.filed,
                )
            )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_commercial_events")
    parser.add_argument("--cik", action="append", default=[], help="单独指定 CIK（可重复）")
    parser.add_argument("--watchlist", action="store_true", help="扫描内置监测名单")
    parser.add_argument("--since", default="2026-09-01", help="只取该日期之后的申报")
    parser.add_argument("--limit", type=int, default=40, help="每家公司最多看多少份申报")
    parser.add_argument("--out", default="", help="事件写入 JSONL 的路径")
    args = parser.parse_args(argv)

    targets: list[tuple[str, int]] = []
    if args.watchlist:
        targets.extend(WATCHLIST.items())
    for cik in args.cik:
        targets.append((edgar.company_name(cik), int(cik)))
    if not targets:
        parser.error("给 --watchlist 或 --cik")

    all_events: list[Event] = []
    for name, cik in targets:
        try:
            found = events_for_company(name, cik, args.since, args.limit)
        except Exception as error:  # noqa: BLE001 - 一家公司失败不该中断整轮
            print(f"  ! {name}（CIK {cik}）扫描失败：{type(error).__name__}: {error}")
            continue
        uniq = dedupe(found)
        all_events.extend(uniq)
        print(f"  {name:<22} CIK {cik:<8} 命中 {len(found):>3} · 去重 {len(uniq):>3}")

    merged = link_deal_states(dedupe(all_events))
    print(f"\n  合计 {len(all_events)} 命中 → {len(merged)} 条事件（跨公司去重 + 同笔交易状态合并后）")
    for event in sorted(merged, key=lambda e: (e.event_date or "9999", -e.importance))[:20]:
        who = "、".join(f"{e.name}({e.role})" for e in event.entities)
        print(f"    {event.event_date or '无日期':<11} [{event.status:<9}] {event.event_type:<16} {event.title[:70]}")
        print(f"        {who} · 置信 {event.confidence} · 重要度 {event.importance}")
        for stage in event.extra.get("status_history") or []:
            if len(event.extra["status_history"]) > 1:
                print(f"        状态史: {stage['event_date']} {stage['status']}")

    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as handle:
            for event in merged:
                handle.write(event.to_json() + "\n")
        print(f"  已写入 {path}（{len(merged)} 行）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
