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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import edgar  # noqa: E402
from medradar.intelligence.events.extract import extract_acquisitions  # noqa: E402

try:  # 直接 `python tools/ops/build_baseline.py` 跑时 tools/ops 在 sys.path 上
    from baseline_targets import clean_target_name, names_a_company, same_deal_rows  # noqa: E402
except ModuleNotFoundError:  # 被当作 `tools.ops.build_baseline` 导入时
    from tools.ops.baseline_targets import clean_target_name, names_a_company, same_deal_rows  # noqa: E402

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

#: ---- 2026-12-18：独立企业集从 28 家扩到 **118 家**（发现率要 30 笔，28 家只挤得出 5 笔）----
#:
#: 名单**不是手写的 CIK**，是 EDGAR 自己的 SIC 分类表：
#:   https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&SIC=3841&type=10-K&owner=include&count=100&output=atom
#:   五个 SIC（3841 外科与医用器械 · 3842 骨科与假体 · 3843 牙科 · 3845 电疗设备 · 3851 眼科用品）、翻到 300 条，
#:   去重后 **805 个 CIK**。筛选规则每一步都用官方数据，可复现：
#:     1. `data.sec.gov/submissions/CIK{cik}.json` 里 2024-01-01 起真的交过 10-K 或 10-Q —— 805 → **150**
#:        （其余三分之二是早已不申报的空壳/退市公司）；
#:     2. 名称里就是空壳或基金的字样（TRUST / ACQUISITION CORP / FUND / PARTNERS / ETF / REIT …）丢掉；
#:     3. 已经在 `COMPANIES`（28 家）或 `scan_commercial_events.WATCHLIST`（40 家）里的丢掉——CIK 与 canonical 名都查；
#:     4. 2024-01-01 起 8-K 少于 10 份的丢掉（活动量低的几乎没有 2.01 事件）—— 150 → **97**。
#:   再人工剔 7 家，逐家写理由（宁可少几家，也不让基准库变脏——见这一节开头那条 "Bear Aerosystems" 的教训）：
#:     OceanTech Acquisitions I Corp.（至今仍是空白支票公司，没有经营业务）；
#:     3M CO、MSA Safety、Cadre Holdings、National Vision、Warby Parker、Lakeland Industries
#:     —— SEC 按 SIC 3842/3851 收纳，实际做的是综合工业、安防器材、眼镜零售与防护服，收购标的通常不是器械。
#:   剩下的 **90 家**全部收进 holdout。名字抄的是 submissions API 的 `name`，**原文大小写、未改写**；
#:   改过名的先前身份记在注释里（`Catheter Precision` / `STAR Equity Holdings` / `INVO Bioscience` 这些不能丢，
#:   事件库里的旧称是它们）。
COMPANIES.update({
    "ACCURAY INC": 1138723,
    "Acutus Medical, Inc.": 1522860,
    "Adagio Medical Holdings, Inc.": 2006986,
    "Akili, Inc.": 1850266,
    "ALLURION TECHNOLOGIES, INC.": 1964979,
    "ALPHA PRO TECH LTD": 884269,
    "Alphatec Holdings, Inc.": 1350653,
    "ANGIODYNAMICS INC": 1275187,
    "Anika Therapeutics, Inc.": 898437,
    "Anteris Technologies Global Corp.": 2011514,
    "Arch Therapeutics, Inc.": 1537561,
    "ASENSUS SURGICAL, INC.": 876378,
    "Assure Holdings Corp.": 1798270,
    "Autonomix Medical, Inc.": 1617867,
    "AVANOS MEDICAL, INC.": 1606498,
    "Avinger Inc": 1506928,
    "AVITA Medical, Inc.": 1762303,
    "Bausch & Lomb Corp": 1860742,
    "Beta Bionics, Inc.": 1674632,
    "Beyond Air, Inc.": 1641631,
    "BIOLASE, INC": 811240,
    "BIOLIFE SOLUTIONS INC": 834365,
    "BIOTRICITY INC.": 1630113,
    "Bioventus Inc.": 1665988,
    "Bluejay Diagnostics, Inc.": 1704287,
    "Bone Biologics Corp": 1419554,
    "CapsoVision, Inc": 1378325,
    "CARLSMED, INC.": 1794546,
    "Ceribell, Inc.": 1861107,
    "Co-Diagnostics, Inc.": 1692415,
    "COOPER COMPANIES, INC.": 711404,
    "CUTERA INC": 1162461,
    "DELCATH SYSTEMS, INC.": 872912,
    "DIH HOLDING US, INC.": 1883788,
    "Dror Ortho-Design, Inc.": 1282980,
    "DYNATRONICS CORP": 720875,
    "EBR Systems, Inc.": 1347123,
    "EDAP TMS SA": 1041934,
    "electroCore, Inc.": 1560258,
    "Electromed, Inc.": 1488917,
    "Embecta Corp.": 1872789,
    "ENDRA Life Sciences Inc.": 1681682,
    "Envoy Medical, Inc.": 1840877,
    "ENvue Medical, Inc.": 1326706,
    "enVVeno Medical Corp": 1661053,
    "FEMASYS INC": 1339005,
    "Flyte Aviation, Inc.": 1716621,
    "FONAR CORP": 355019,
    "FRACTYL HEALTH, INC.": 1572616,
    "Glucotrack, Inc.": 1506983,
    "Harvard Apparatus Regenerative Technology, Inc.": 1563665,
    "HeartBeam, Inc.": 1779372,
    "Heartflow, Inc.": 1464521,
    "Hyperfine, Inc.": 1833769,
    "ICAD INC": 749660,
    "Inari Medical, Inc.": 1531048,
    "InfuSystem Holdings, Inc": 1337013,
    "Innovative Eyewear Inc": 1808377,
    "InspireMD, Inc.": 1433607,
    "Integer Holdings Corp": 1114483,
    "INTELLIGENT BIO SOLUTIONS INC.": 1725430,
    "INTERPACE BIOSCIENCES, INC.": 1054102,
    "INTUITIVE SURGICAL INC": 1035267,
    "INVO Fertility, Inc.": 1417926,
    "IR-Med, Inc.": 1839133,
    "IRIDEX CORP": 1006045,
    "KESTRA MEDICAL TECHNOLOGIES, LTD.": 1877184,
    "Lifeward Ltd.": 1607962,
    "LogicMark, Inc.": 1566826,
    "MASIMO CORP": 937556,
    "MILESTONE SCIENTIFIC INC.": 855683,
    "MYOMO, INC.": 1369290,
    "Neuraxis, INC": 1933567,
    "Nexalin Technology, Inc.": 1527352,
    "NutriBand Inc.": 1676047,
    "Nuwellis, Inc.": 1506492,
    "PRECISION OPTICS CORPORATION, INC.": 867840,
    "QT IMAGING HOLDINGS, INC.": 1844505,
    "RxSight, Inc.": 1111485,
    "Sanara MedTech Inc.": 714256,
    "Semler Scientific, Inc.": 1554859,
    "Sonendo, Inc.": 1407973,
    "STAR OPERATING COMPANIES, INC.": 707388,
    "Stereotaxis, Inc.": 1289340,
    "STERIS plc": 1757898,
    "VASO Corp": 839087,
    "Vicarious Surgical Inc.": 1812173,
    "Vivani Medical, Inc.": 1266806,
    "ZimVie Inc.": 1876588,
    "ZYNEX INC": 846475,
})

#: 调优对象（只在 dev 里出现，便于区分"练过的"与"没练过的"）。
DEV_COMPANIES = {"Boston Scientific"}


def build(*, since: str, limit_per_company: int = 40, quarters: int = 8, annuals: int = 3) -> list[dict]:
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
            quarterly = edgar.filings(cik, forms=("10-Q",), since=since, limit=quarters)
        except Exception:  # noqa: BLE001
            quarterly = []
        if not quarterly:
            try:
                quarterly = edgar.filings(cik, forms=("10-K",), since=since, limit=annuals)
            except Exception:  # noqa: BLE001
                quarterly = []
        targets.extend(quarterly)
        print(f"    {company:<26} 8-K {len(filings):>2} 份 · 其中 2.01 {len(targets)} 份 · 季报 {len(quarterly)} 份", flush=True)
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
    """去掉误抽，把同一笔交易的两种写法并成一条，优先保留有日期与 8-K 来源的那条。

    2026-12-18 改了两处，都是**发现率的分母**上的事（实测见 `baseline_targets` 的 docstring）：

    1. **句子碎片不再写进基线**：`the product rights` / `certain real property adjacent` /
       `by a third party` / `all` 是抽取器从句子中间剪下来的，不是对手方。以前它们留在文件里，
       `baseline_audit.py` 把它们算成「我们没发现」——11 条基准里 4 条是这种。
    2. **检索器剪下来的行首限定语与尾部从句先修掉**：`privately held Cubicure GmbH`、
       `Hillrom for a purchase price of $10`、`AMF Medical under the terms` 以前整串写进基线，
       于是永远匹配不上事件库里的 `Cubicure GmbH` / `Hillrom` / `AMF Medical`；`in September 2020`、
       `on January 1` 是时间短语，不是对手方，修完是空串，直接不写。判据是 `baseline_targets.clean_target_name`。
    3. **同一笔交易的两种标的名并成一条**：去重键原来取 `low[:12]`，于是 `Vivasure` 与
       `Vivasure Medical Limited`、`View Point` 与 `View Point Medical` 各留一条，一笔交易占两格分母。
       现在按 `baseline_targets.same_deal_rows` 判（`same_target` 归一后相等或前缀 + **同一企业、事件日期相差 ≤60 天**，
       或者**归一后完全相同的标的名**——不看日期窗口）才算同一笔，免得把同一家的两笔真交易并掉；
       一方没有日期时才只按名字判。
    4. **同一笔交易两个日期时两条都留着**（2026-12-18）：同一收购方、同一标的名，在 8-K 与 10-Q 里分别写着
       公告日与交割日（实测 `data/baseline/events_baseline_118.jsonl` 里 3 对，差 61 / 92 / 169 天）。
       `baseline_audit.group_deals` 会把它们按**一笔**进分母，而 `matches` 拿组里**每一条**的日期去比 ±60 天窗口——
       写入侧若在这里并成一条，就只剩一个日期，另一条大于 60 天的日期（iRhythm → Vital Connect：08-05 / 10-05，
       正好 61 天）永远匹配不上，等于把真事件判成漏报。所以两条都写进文件，按一笔算交给读入侧。
    """
    kept: list[dict] = []
    for row in rows:
        target = clean_target_name(row.get("target"))
        low = target.lower()
        if not target or any(junk in low for junk in _JUNK):
            continue
        if not names_a_company(target):
            continue
        row = {**row, "target": target}
        better = (bool(row.get("event_date")), str(row.get("citation_url") or "").endswith(".htm"))
        twin = next((index for index, current in enumerate(kept)
                     if same_deal_rows(current.get("company"), current.get("target"), current.get("event_date"),
                                       row.get("company"), target, row.get("event_date"))), None)
        if twin is None:
            kept.append(row)
            continue
        current = kept[twin]
        if (current.get("event_date") and row.get("event_date")
                and str(current.get("event_date"))[:10] != str(row.get("event_date"))[:10]):
            # 同一笔交易的两个申报日期（公告日 / 交割日）：两条都留，`baseline_audit.group_deals` 按一笔进分母，
            # `matches` 用组里每条的日期去比 ±60 天窗口。并成一条会丢掉第二个日期，差 >60 天的那条永远匹配不上。
            kept.append(row)
            continue
        if better > (bool(current.get("event_date")), str(current.get("citation_url") or "").endswith(".htm")):
            kept[twin] = row
    return sorted(kept, key=lambda r: (r.get("event_date") or "9999"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="build_baseline")
    parser.add_argument("--since", default="2025-06-01")
    parser.add_argument("--quarters", type=int, default=8, help="每家企业读几份 10-Q 正文（2026-12-18：3 → 8）")
    parser.add_argument("--annuals", type=int, default=3, help="每家企业读几份 10-K 正文（没有 10-Q 时）（2026-12-18：2 → 3）")
    parser.add_argument("--out", default="data/baseline/events_baseline.jsonl")
    parser.add_argument("--reclean", metavar="JSONL", default=None,
                        help="不联网抓取：把一份已有的基准 jsonl 按当前判据重新清洗后写到 --out（离线，可复核）")
    args = parser.parse_args(argv)

    if args.reclean:
        source = Path(args.reclean)
        raw = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
        rows = _clean(raw)
        print(f"  离线重洗 {source}：{len(raw)} 条 → {len(rows)} 条（不入基线的：句子碎片 / 同一笔交易的另一种写法）")
    else:
        print(f"  独立企业 {len(COMPANIES)} 家 · since {args.since}")
        rows = _clean(build(since=args.since, quarters=args.quarters, annuals=args.annuals))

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
