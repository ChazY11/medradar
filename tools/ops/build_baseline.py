#!/usr/bin/env python3
"""建 30 条真实事件基准库：用**独立企业集合**枚举监管披露，不依赖我们的监测名单。

为什么这样做（round 121）
------------------------
指令 §10 要求"持续扩张的真实重大行业事件基准库 + 未参与开发调优的独立验证样本"。没有它，发现率无从计算——我们只有
"发现了什么"，没有"应该发现多少"。

方法：拿一批**我们没有在盯**的美国上市械企（holdout），逐家拉 SEC 8-K，只取 `item 2.01`（完成收购/资产处置），
再取正文用通用抽取器读出标的与日期。每一条都带 accession 与原文 URL，可独立复核。

- `split=dev`：波科（我们最主要的调优对象）
- `split=holdout`：其余全部——用来量"没被优化过的企业能不能被发现"

输出 `data/baseline/events_baseline.jsonl`，一行一条。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import edgar  # noqa: E402
from medradar.intelligence.events.extract import extract_acquisitions  # noqa: E402

#: 独立企业集合（不在 round 112 的 10 家监测名单里）。
#:
#: **每一个 CIK 都从 SEC 官方映射 `company_tickers.json` 解析出来并人工核对过。** 第一次凭记忆写 CIK 时，
#: `Shockwave Medical` 指到了一家以色列国防/航空电子公司，基准库里就出现了 Bird Aerosystems、Sentry CS 这类"医械收购"——
#: 基准库一旦脏，发现率就是假的，所以宁可少几家。
#:
#: 被剔除的（在 SEC 映射里查不到，多半已被收购或非活跃申报人）：Hologic、Shockwave Medical、Axonics、
#: NuVasive、Inari Medical、Masimo、Avanos Medical。
COMPANIES: dict[str, int] = {
    "Baxter International": 10456,
    "ResMed": 943819,
    "Dexcom": 1093557,
    "Insulet": 1145197,
    "Teleflex": 96943,
    "ICU Medical": 883984,
    "Merit Medical Systems": 856982,
    "Globus Medical": 1237831,
    "Penumbra": 1321732,
    "iRhythm Holdings": 1388658,
    "Tandem Diabetes Care": 1438133,
    "Inspire Medical Systems": 1609550,
    "AtriCure": 1323885,
    "Haemonetics": 313143,
    "LivaNova": 1639691,
    "CONMED": 816956,
    "Enovis": 1420800,
    "Envista Holdings": 1757073,
    "Dentsply Sirona": 818479,
    "Align Technology": 1097149,
    "NovoCure": 1645113,
    "PROCEPT BioRobotics": 1588978,
    "Outset Medical": 1484612,
    "Pulmonx": 1127537,
    "CVRx": 1235912,
    "Artivion": 784199,
    "Integra LifeSciences": 917520,
    "Glaukos": 1192448,
}

#: 调优对象（只在 dev 里出现，便于区分"练过的"与"没练过的"）。
DEV_COMPANIES = {"Boston Scientific"}


def build(*, since: str, limit_per_company: int = 40) -> list[dict]:
    rows: list[dict] = []
    for company, cik in COMPANIES.items():
        try:
            filings = edgar.filings(cik, forms=("8-K",), since=since, limit=limit_per_company)
        except Exception as error:  # noqa: BLE001
            print(f"    ! {company}: 申报列表取不到（{type(error).__name__}）")
            continue
        # 实测（round 121）：26 家独立企业 18 个月里，带 `item 2.01` 的 8-K 只有 **1 份**——靠 2.01 建基准库会把行业缩成零。
        # 收购主要写在 10-Q/10-K 正文（波科那两笔就是），所以基准改为"8-K 里带 2.01 的 + 每家公司最近一份 10-Q/10-K 正文"。
        targets = [f for f in filings if "2.01" in f.item_codes()]
        try:
            quarterly = edgar.filings(cik, forms=("10-Q",), since=since, limit=3)
        except Exception:  # noqa: BLE001
            quarterly = []
        if not quarterly:
            try:
                quarterly = edgar.filings(cik, forms=("10-K",), since=since, limit=2)
            except Exception:  # noqa: BLE001
                quarterly = []
        targets.extend(quarterly)
        print(f"    {company:<26} 8-K {len(filings):>2} 份 · 其中 2.01 {len(targets)} 份")
        for filing in targets:
            try:
                text = edgar.document_text(filing.url)
            except Exception as error:  # noqa: BLE001
                print(f"      ! {company} {filing.accession} 正文取不到（{type(error).__name__}）")
                continue
            found = extract_acquisitions(text, acquirer_name=company, source_url=filing.url,
                                        source_type="sec_8k", published_at=filing.filed)
            if not found:
                rows.append({
                    "company": company, "cik": edgar.normalise_cik(cik), "accession": filing.accession,
                    "filed": filing.filed, "event_date": None, "event_type": "acquisition",
                    "target": None, "status": "unknown", "citation_url": filing.url,
                    "split": "dev" if company in DEV_COMPANIES else "holdout",
                    "note": "8-K item 2.01，但正文里没抽出标的（需要人工补标）",
                })
                continue
            for event in found:
                target = next((e.name for e in event.entities if e.role == "target"), None)
                rows.append({
                    "company": company, "cik": edgar.normalise_cik(cik), "accession": filing.accession,
                    "filed": filing.filed, "event_date": event.event_date, "event_type": event.event_type,
                    "target": target, "status": event.status, "citation_url": filing.url,
                    "split": "dev" if company in DEV_COMPANIES else "holdout",
                    "note": "",
                })
    return rows


#: 这些"标的名"其实是会计科目或叙述碎片，不是公司。
_JUNK = ("ipr&d", "expense", "goodwill", "intangible", "amortization", "revenue", "margin",
         "decrease", "increase", "million", "percent", "shares", "stock", "cash consideration")


def _clean(rows: list[dict]) -> list[dict]:
    """去掉会计术语误抽，按（企业 + 归一化标的）去重，优先保留有日期与 8-K 来源的那条。"""
    kept: dict[tuple[str, str], dict] = {}
    for row in rows:
        target = (row.get("target") or "").strip()
        low = target.lower()
        if not target or any(junk in low for junk in _JUNK):
            if row.get("accession") and "2.01" not in row.get("note", ""):
                pass
            continue
        key = (row["company"].lower(), low[:12])
        better = (bool(row.get("event_date")), row.get("citation_url", "").endswith(".htm"))
        if key not in kept:
            kept[key] = row
            continue
        current = kept[key]
        if better > (bool(current.get("event_date")), current.get("citation_url", "").endswith(".htm")):
            kept[key] = row
    return sorted(kept.values(), key=lambda r: (r.get("event_date") or "9999"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="build_baseline")
    parser.add_argument("--since", default="2025-06-01")
    parser.add_argument("--out", default="data/baseline/events_baseline.jsonl")
    args = parser.parse_args(argv)

    print(f"  独立企业 {len(COMPANIES)} 家 · since {args.since}")
    rows = _clean(build(since=args.since))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    dated = [r for r in rows if r["event_date"]]
    holdout = [r for r in dated if r["split"] == "holdout"]
    print(f"\n  基准事件 {len(rows)} 条（有日期 {len(dated)}）→ {out}")
    print(f"    dev {len([r for r in dated if r['split'] == 'dev'])} · holdout {len(holdout)}")
    for row in dated[:10]:
        print(f"    {row['event_date']} [{row['split']:<7}] {row['company'][:22]:<24} → {(row['target'] or '?')[:34]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
