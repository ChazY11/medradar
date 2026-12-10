#!/usr/bin/env python3
"""EPO 欧洲专利公布服务器 → 观察台账。只收器械类，只存派生字段。

Round 613. 这条路来自本仓库自己的历史分支（`18a75808` / HORIZON-001 / PR #29），
验收记录在 `docs/radar/OPEN_SOURCE_EPO_VERDICT.md`，解析器在 `medradar/radar/patents_epo.py`。

为什么要有这一个脚本
--------------------
`/device` 的专利一节现在只会说两件事：`patent_assignee_not_fetched`（没抓过）和
`patent_source_needs_credential`（要凭据）。而 EPO 这条路无 key、无注册、无登录，且给的是
**完整说明书 + 权利要求 + 附图引用 + IPC**，不是只有标题。

成本与纪律
----------
    一周 4,813 份 × 84 KB = 404 MB      ← 磁盘只有 9 G，全采一定撑爆
    只筛器械（实测 7.5%）≈ 361 份/周
    每份只留派生字段，XML 解析完即丢（EPO 是 `open_no_explicit_licence`，允许存派生的书目记录，
    不允许镜像语料）

所以 `--weeks` 与 `--max-per-week` 是硬预算，不是建议。

复用而不是重写
--------------
台账的 25 列 INSERT 和 `insert_version_row` 那两行已经在 `tools/ops/scan_patents.py` 里被证明过
（第 581/582 轮补上的），本脚本直接 import 它，不复制那段 SQL。

    python tools/ops/scan_patents_epo.py --dry --weeks 1
    python tools/ops/scan_patents_epo.py --store /srv/medradar/data/radar/radar.db --weeks 2
"""

from __future__ import annotations

import argparse
import gzip
import sys
from datetime import datetime, timezone
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OPS = Path(__file__).resolve().parent
if str(OPS) not in sys.path:
    sys.path.insert(0, str(OPS))

try:
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
except (AttributeError, ValueError):  # pragma: no cover
    pass

from medradar.intelligence.events.schema import Entity, Event, Evidence  # noqa: E402
from medradar.radar.patents_epo import (  # noqa: E402
    LICENCE_STATUS,
    SITEMAP_INDEX,
    document_url,
    parse_document,
    publication_refs,
    week_sitemap_urls,
)
# Reuse the proven ledger writer rather than copying 25 columns of INSERT.
from scan_patents import record_observations  # noqa: E402  same directory

SOURCE_ID = "epo_publication_server"
RECORD_TYPE = "patent_grant"
USER_AGENT = "MedRadar/0.1 (+https://github.com/ChazY11/medradar; research)"

#: An EP publication is not a product fact. It is evidence that a company was working in an area on a date.
#: Confidence stays below 1.0 because the IPC class tells us the field, not that the patent covers the product
#: the reader is looking at. Importance is deliberately low: one patent is not a change in the competitive picture.
CONFIDENCE = 0.75
IMPORTANCE = 0.25


def _fetch(url: str, timeout: int = 90) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def collect(weeks: int, max_per_week: int, emit) -> tuple[list[Event], dict[str, int]]:
    """Fetch the most recent `weeks` weekly sitemaps and turn device publications into events."""
    index = _fetch(SITEMAP_INDEX)
    all_weeks = week_sitemap_urls(index)
    if not all_weeks:
        raise SystemExit("  sitemap index 里没有可用的周条目")
    selected = all_weeks[-max(1, weeks):]
    emit(f"  sitemap index: {len(all_weeks):,} 周，取最近 {len(selected)} 周"
         f"（{selected[0][0]} .. {selected[-1][0]}）")

    events: list[Event] = []
    stats = {"publications": 0, "parsed": 0, "medtech": 0, "skipped": 0}
    for day, sitemap_url in selected:
        try:
            week = _fetch(sitemap_url, timeout=120)
        except Exception as error:  # noqa: BLE001
            emit(f"  {day} 周 sitemap 失败: {type(error).__name__}: {str(error)[:100]}")
            continue
        refs = publication_refs(week)
        stats["publications"] += len(refs)
        emit(f"  {day}: {len(refs):,} 份公布，最多取 {max_per_week}")

        taken = 0
        for ref_day, ident in refs:
            if taken >= max_per_week:
                break
            try:
                xml = _fetch(document_url(ref_day, ident))
            except Exception:  # noqa: BLE001 - one bad document must not stop the sweep
                stats["skipped"] += 1
                continue
            publication = parse_document(xml, ident=ident)
            if publication is None:
                stats["skipped"] += 1
                continue
            stats["parsed"] += 1
            if not publication.is_medtech:
                continue
            stats["medtech"] += 1
            taken += 1
            events.append(_to_event(publication, ref_day))
    return events, stats


def _to_event(publication, day: str) -> Event:
    """One EP publication as an Event.

    The applicant is **as printed on the publication** — that is what makes historical subsidiary attribution
    possible instead of reading today's corporate tree back into an old filing.
    """
    owner = (publication.applicants or [""])[0]
    title = publication.title or "（无标题）"
    ipc = " · ".join(publication.ipc[:4]) or "IPC 未给出"
    return Event(
        event_type="patent",
        title=f"{owner} 公开欧洲专利 {publication.ident} {title}"[:300],
        summary=(
            f"{owner} 于 {publication.publication_date or day} 公开欧洲专利 "
            f"{publication.country}{publication.doc_number}（kind={publication.kind}）：{title}。"
            f"IPC {ipc}；权利要求 {publication.claim_count} 项，附图 {publication.figure_count} 幅。"
            "**这是专利公开，不是产品事实**：它说明该企业在这一技术方向上投入，"
            "不说明它用在了哪一台已上市器械上。"
        )[:1200],
        entities=[
            Entity(name=publication.ident, role="patent", raw=publication.ident),
            Entity(name=owner, role="owner", raw=owner),
        ],
        evidence=[Evidence(
            url=f"https://data.epo.org/publication-server/rest/v1.2/"
                f"publication-dates/{day}/patents/{publication.ident}/document.html",
            source_type="patent_registry",
            published_at=publication.publication_date,
            quote=f"{publication.ident} · {title} · applicant={owner} · IPC {ipc}",
            location=f"document.xml · INID B540/B710-B730 · licence={LICENCE_STATUS}",
        )],
        event_date=publication.publication_date,
        event_date_precision="day" if publication.publication_date else "unknown",
        source_published_at=publication.publication_date,
        status="completed",
        confidence=CONFIDENCE,
        importance=IMPORTANCE,
        discovery_phase="backfill",
        extra={
            "patent_id": publication.ident,
            "patent_office": "EPO",
            "kind": publication.kind,
            "ipc": publication.ipc,
            "claim_count": publication.claim_count,
            "figure_count": publication.figure_count,
            "citation_count": publication.citation_count,
            "inventors": publication.inventors[:6],
            "applicant_as_printed": owner,
            "is_medtech": publication.is_medtech,
            "licence": LICENCE_STATUS,
        },
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_patents_epo")
    parser.add_argument("--store", default="", help="写入 radar.db（幂等）；不给就只打印")
    parser.add_argument("--weeks", type=int, default=1, help="取最近几周的 sitemap（默认 1）")
    parser.add_argument("--max-per-week", type=int, default=200,
                        help="每周最多保留多少份器械专利（预算，默认 200）")
    parser.add_argument("--dry", action="store_true", help="只打印，不入库")
    args = parser.parse_args(argv)

    def emit(message: str) -> None:
        print(message)

    events, stats = collect(args.weeks, args.max_per_week, emit)
    print()
    print(f"  公布 {stats['publications']:,} · 解析成功 {stats['parsed']:,} · "
          f"器械 {stats['medtech']:,} · 跳过 {stats['skipped']:,}")
    for event in events[:8]:
        owner = next((e.name for e in event.entities if e.role == "owner"), "")
        print(f"    {event.event_date or '无日期'} {owner[:34]:<34} {event.title[:60]}")

    if not args.store or args.dry:
        print(f"  --dry 或未给 --store：{len(events)} 条事件未入库")
        return 0
    if not events:
        print("  没有器械类专利可入库")
        return 0

    from medradar.radar.records import PROC_PUBLISHED  # noqa: F401  (imported for parity with scan_patents)
    run_id = f"{SOURCE_ID}:{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}"
    counts = record_observations(args.store, events, run_id=run_id,
                              source_id=SOURCE_ID, record_type=RECORD_TYPE)
    print(f"  观测层: 新增 {counts['inserted']} · 已存在 {counts['updated']}"
          f" · 主键跳过 {counts.get('skipped', 0)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
