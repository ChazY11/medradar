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
from medradar.intelligence.events.extract import extract_acquisitions, extract_counterparty  # noqa: E402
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
    # ---- round 122 扩容：+30 家，全部从 company_tickers.json 解析并核对 ----
    # 扩容规则**与基准库无关**：名单来自"已知器械企业名"逐个解析，不用基准事件反推要盯谁（否则发现率是自己造的）。
    # 基准库里那 118 家（2026-12-18 扩容）继续留在基准侧，不进监测名单。
    "AxoGen": 805928,                   # Axogen, Inc.
    "Inogen": 1294133,                  # Inogen Inc
    "iRadimed": 1325618,                # IRADIMED CORP
    "Lantheus": 1521036,                # Lantheus Holdings, Inc.
    "LeMaitre Vascular": 1158895,       # LEMAITRE VASCULAR INC
    "Mesa Laboratories": 724004,        # MESA LABORATORIES INC /CO/
    "Orthofix Medical": 884624,         # Orthofix Medical Inc.
    "OrthoPediatrics": 1425450,         # ORTHOPEDIATRICS CORP
    "QuidelOrtho": 1906324,             # QuidelOrtho Corp
    "Retractable Technologies": 946563, # RETRACTABLE TECHNOLOGIES INC
    "Rockwell Medical": 1041024,        # ROCKWELL MEDICAL, INC.
    "Sight Sciences": 1531177,          # Sight Sciences, Inc.
    "STAAR Surgical": 718937,           # STAAR SURGICAL CO
    "Tactile Systems": 1027838,         # TACTILE SYSTEMS TECHNOLOGY INC
    "TransMedics": 1756262,             # TransMedics Group, Inc.
    "Treace Medical": 1630627,          # TREACE MEDICAL CONCEPTS, INC.
    "Utah Medical Products": 706698,    # UTAH MEDICAL PRODUCTS INC
    "Varex Imaging": 1681622,           # Varex Imaging Corp
    "Zomedica": 1684144,                # Zomedica Corp.
    "Apyx Medical": 719135,             # Apyx Medical Corp
    "Cerus": 1020214,                   # CERUS CORP
    "Cytosorbents": 1175151,            # Cytosorbents Corp
    "Establishment Labs": 1688757,      # ESTABLISHMENT LABS HOLDINGS INC.
    "Koru Medical Systems": 704440,     # KORU Medical Systems, Inc.
    "Neogen": 711377,                   # NEOGEN CORP
    "Butterfly Network": 1804176,       # Butterfly Network, Inc.
    "DarioHealth": 1533998,             # DarioHealth Corp.
    "ClearPoint Neuro": 1285550,        # ClearPoint Neuro, Inc.
    "Sensus Healthcare": 1494891,       # Sensus Healthcare, Inc.
    "Profound Medical": 1628808,        # Profound Medical Corp.
}


def _phase(published: str | None) -> str:
    """披露时间距现在多久决定这是“实时发现”还是“历史回填”。

    指令 §5/§10：**历史回填不得冒充实时**。第一次扫历史申报，事件发生在几个月前——那条记录的 discovery_phase 必须是 backfill，
    否则“发现延迟中位 940 小时”会被读成“我们慢了 39 天”，而真相是我们今天才开始看。
    """
    if not published:
        return "backfill"
    from datetime import datetime, timezone

    try:
        moment = datetime.fromisoformat(str(published).replace("Z", "+00:00"))
    except ValueError:
        return "backfill"
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    age_hours = (datetime.now(timezone.utc) - moment).total_seconds() / 3600.0
    return "live" if age_hours <= 48 else "backfill"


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
            # Round 123：把「例行财报」和「重大人事/战略」分开。此前 25 条 corporate_change 全是 8-K `2.02`（季度业绩），
            # importance 一律 0.35，用户看到的是流水账。现在按条款给价值，并标 `routine`，让下游能过滤。
            codes = set(filing.item_codes())
            if "2.02" in codes and not (codes & {"1.01", "2.01", "5.02"}):
                routine, importance, tier = True, 0.20, "例行财报"
            elif "5.02" in codes:
                routine, importance, tier = False, 0.45, "高管变动"
            elif "1.01" in codes:
                routine, importance, tier = False, 0.70, "重大协议"
            else:
                routine, importance, tier = True, 0.30, "其他条款"

            entities = [Entity(name=name, role="subject", raw=name)]
            counterparty = None
            if "1.01" in codes:
                # Round 123 实测：`item 1.01` 是"签署重大确定性协议"的总称，**不等于技术授权**。真实样本里
                # 齐默巴奥米特的 1.01 是与巴克莱/花旗的**承销协议**、波科的是**循环信贷协议**——都属融资，不是 licensing。
                # 所以按正文里的协议种类改判类型，避免把债券发行报成"技术授权"。
                try:
                    probe = edgar.document_text(filing.url)
                except Exception:  # noqa: BLE001
                    probe = ""
                low = (probe or "").lower()
                if any(k in low for k in ("underwriting agreement", "credit agreement", "credit facility",
                                          "indenture", "senior notes", "term loan", "revolving credit")):
                    event_type = "investment"
                    why = f"{why} · 融资类协议"
                elif any(k in low for k in ("license agreement", "licensing agreement", "supply agreement",
                                            "distribution agreement", "collaboration agreement",
                                            "joint venture", "development agreement")):
                    event_type = "licensing"
                    why = f"{why} · 授权/合作类协议"
                else:
                    event_type = "corporate_change"
                # 重大协议的对手方在正文里（"entered into a … agreement with X"），标题里只有申报人自己。
                try:
                    body = edgar.document_text(filing.url)
                except Exception:  # noqa: BLE001
                    body = ""
                if body:
                    found_party = extract_counterparty(body)
                    if found_party:
                        counterparty, agreement_kind = found_party
                        entities.append(Entity(name=counterparty, role="counterparty", raw=counterparty))
                        why = f"{why} · {agreement_kind} 协议"

            title = f"{name} · 8-K item {filing.items or '?'}（{why}）"
            if counterparty:
                title = f"{name} 与 {counterparty} 签订协议 · 8-K item {filing.items}（{why}）"
            out.append(
                Event(
                    event_type=event_type,
                    title=title,
                    summary=f"{filing.form} 申报于 {filing.filed}；条款 {filing.items or '未列'}；层级 {tier}。",
                    entities=entities,
                    evidence=[Evidence(url=filing.url, source_type="sec_8k", published_at=filing.filed,
                                       quote=f"8-K items: {filing.items}", location="filing metadata")],
                    event_date=filing.filed,
                    event_date_precision="day",
                    source_published_at=filing.filed,
                    status="announced",
                    confidence=0.55,
                    importance=importance,
                    extra={"items": filing.items, "classified_by": why, "accession": filing.accession,
                           "tier": tier, "routine": routine,
                           "counterparty": counterparty},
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
    for event in out:
        event.discovery_phase = _phase(event.source_published_at)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_commercial_events")
    parser.add_argument("--cik", action="append", default=[], help="单独指定 CIK（可重复）")
    parser.add_argument("--watchlist", action="store_true", help="扫描内置监测名单")
    parser.add_argument("--since", default="2026-09-01", help="只取该日期之后的申报")
    parser.add_argument("--limit", type=int, default=40, help="每家公司最多看多少份申报")
    parser.add_argument("--out", default="", help="事件写入 JSONL 的路径")
    parser.add_argument("--store", default="", help="写入事件库（radar.db 路径），跨运行幂等")
    # 第 312 轮：固定 `--since` 是滑动窗口，漏跑一次就永久丢申报。给了这个文件就按公司水位走。
    parser.add_argument("--watermarks", default="",
                        help="按公司水位的状态文件路径；给了就忽略 --since 的固定窗口")
    args = parser.parse_args(argv)

    targets: list[tuple[str, int]] = []
    if args.watchlist:
        targets.extend(WATCHLIST.items())
    for cik in args.cik:
        targets.append((edgar.company_name(cik), int(cik)))
    if not targets:
        parser.error("给 --watchlist 或 --cik")

    marks: dict[str, str] = {}
    if args.watermarks:
        from tools.ops.sec_watermark import advance, load_watermarks, save_watermarks, since_for

        marks = load_watermarks(args.watermarks)

    all_events: list[Event] = []
    for name, cik in targets:
        since = since_for(cik, marks) if args.watermarks else args.since
        try:
            found = events_for_company(name, cik, since, args.limit)
        except Exception as error:  # noqa: BLE001 - 一家公司失败不该中断整轮
            print(f"  ! {name}（CIK {cik}）扫描失败：{type(error).__name__}: {error}")
            continue
        if args.watermarks:
            # 水位只推「见过的**申报**日」，不是「事件日」——有申报但没构成事件也要推进，
            # 否则下一轮会永远重扫同一段。这里单独取一次列表（一家公司一个请求）。
            try:
                from tools.ops.sec_watermark import newest_filed_date

                newest = newest_filed_date(edgar.filings(cik, since=since, limit=args.limit))
            except Exception as error:  # noqa: BLE001 - 水位失败不该中断整轮，但**必须说出来**
                print(f"  ! {name}（CIK {cik}）水位推进失败：{type(error).__name__}: {error}")
                newest = None
            advance(marks, cik, newest)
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

    if args.watermarks:
        from tools.ops.sec_watermark import save_watermarks

        save_watermarks(args.watermarks, marks)

    if args.store:
        from medradar.intelligence.events.store import EventStore

        with EventStore(args.store) as store:
            counts = store.upsert_many(merged, source_id="sec_edgar")
            by_source = store.counts_by_source()
            by_type = store.counts_by_type()
            live_latency = store.latency_hours(phase="live")
            # round 124：这一行原先少缩进 4 格，落在 `with EventStore(...)` 之外——连接已关闭，
            # 每次 `--store` 运行都在这里抛 sqlite3.ProgrammingError: Cannot operate on a closed database。
            # 数据其实已经写进去了（upsert_many 在前），所以此前只看到"新增 N"打印缺失，看不出是崩溃。
            backfill_latency = store.latency_hours(phase="backfill")
        print(f"  事件库 {args.store}: 新增 {counts['inserted']} · 更新 {counts['updated']}")
        print(f"    库内按来源: {by_source}")
        print(f"    库内按类型: {by_type}")
        for label, values in (("实时发现（live）", live_latency), ("历史回填（backfill）", backfill_latency)):
            if not values:
                continue
            middle = values[len(values) // 2]
            print(f"    {label}: 中位 {middle:.1f} 小时 · 最短 {values[0]:.2f} · 最长 {values[-1]:.1f} · 样本 {len(values)}")
        if not live_latency:
            print("    说明：目前没有 live 样本——回填的延迟数字不代表雷达的实时能力")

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
