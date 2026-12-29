#!/usr/bin/env python3
"""Every event needs an identifier in the *scheme its own source uses* - not only FDA's K/P/Z numbers.

R122 measured safety events whose record number could not be read, and R128 found the reason: **most of them come from
sources that do not use FDA identifiers at all.**

```
source_id             what the evidence actually carries
openfda_maude         mdr_report_key:50086458              ← 8 位数字，无字母：FDA 自己的 MDR 键
bfarm_fsn             .../2026/54286-26_kundeninfo_de.html ← BfArM 的 Kundeninfo 编号
mhra_fsn / mhra_alerts  gov.uk 路径末段
health_canada         recalls-rappels 路径末段
```

A K/P/Z regex sees none of them. So 「编号读不出」 was not an absence of identifiers — it was **one regex applied to six
sources**. This module derives a key per source family, and returns `(None, None)` rather than a guess when the shape does
not match.
"""
from __future__ import annotations

import json
import re

#: FDA 的器械与召回编号
FDA_RECORD = re.compile(r"\b([PKZ]-?\d{4,7}(?:-\d{4})?)\b")
#: MAUDE 的 MDR 报告键：纯数字
MDR_KEY = re.compile(r"mdr_report_key[:=]\s*(\d{6,10})")
#: BfArM Kundeninfo：URL 里 `/2026/54286-26_kundeninfo_de.html`
BFARM_ID = re.compile(r"/(\d{2,3}/\d{4})/(\d{4,6}-\d{1,3})_kundeninfo", re.I)


def _first_url(evidence: str) -> str:
    try:
        rows = json.loads(evidence or "[]")
    except ValueError:
        return ""
    if isinstance(rows, list) and rows and isinstance(rows[0], dict):
        return str(rows[0].get("url") or "")
    return ""


def _slug(url: str) -> str:
    """Last meaningful path segment - the identifier a gov.uk or Health Canada alert actually uses."""
    path = url.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    if not path:
        return ""
    return path.rsplit("/", 1)[-1]


def _fragment(url: str) -> str:
    """URL 里的 `#anchor`：MHRA 的周索引页用它指向单条公告。

    实测 2026-12-13：42 条 MHRA 事件里 **38 条**指向 `field-safety-notices-30-november-to-4-december-2026`，
    区别只在 `#arrow-inte…` 这样的片段上。只取路径末段会让 38 条事件**共用同一个键**——它们在库里看起来是
    同一条新闻，而实际是 38 条不同公告。
    """
    if "#" not in url:
        return ""
    return url.split("#", 1)[1].strip().rstrip("/")



def record_key(evidence: str, title: str, source_id: str) -> tuple[str | None, str | None]:
    """`(scheme, key)` for the record this event is about, or `(None, None)` when the shape is unknown."""
    text = f"{evidence or ''} {title or ''}"
    url = _first_url(evidence)

    if source_id == "openfda_maude" or "mdr_report_key" in text:
        match = MDR_KEY.search(text)
        if match:
            return "MAUDE", match.group(1)

    if "bfarm" in source_id or "bfarm.de" in url:
        match = BFARM_ID.search(url)
        if match:
            # **观测里存的是裸编号**：`bfarm_fsn` 的 `source_record_id` 形如 `33149-26`。
            # 第一版返回 `54286-26/09/2026`（编号+月份+年份），永远配不上——实测 24 条 BfArM 事件全部未配对。
            return "BfArM", match.group(2)

    fda = FDA_RECORD.search(text)
    if fda:
        return "FDA", fda.group(1).upper()

    if source_id.startswith("mhra") or "gov.uk" in url:
        # 片段优先：周索引页靠 `#anchor` 指到单条公告，只取路径末段会让多条事件共用一个键。
        fragment = _fragment(url)
        if fragment:
            return "MHRA", fragment
        slug = _slug(url)
        if slug:
            return "MHRA", slug
    if source_id == "health_canada" or "recalls-rappels" in url:
        slug = _slug(url)
        if slug:
            return "HealthCanada", slug
    if (source_id == "medwatch_alerts"
            or "/medical-devices/safety-communications/" in url
            or "/medical-devices/letters-health-care-providers/" in url):
        slug = _slug(url)
        if slug:
            return "MedWatch", slug
    if source_id == "ansm_alerts" or "ansm.sante.fr/actualites/" in url:
        slug = _slug(url)
        if slug:
            return "ANSM", slug
    return None, None


def coverage(events) -> dict:
    """How many events get a key, per scheme - with the remainder kept visible rather than folded in."""
    total = 0
    by_scheme: dict[str, int] = {}
    unkeyed = 0
    for event in events:
        total += 1
        scheme, key = record_key(str(event["evidence_json"] or ""), str(event["title"] or ""),
                                 str(event["source_id"] or ""))
        if scheme and key:
            by_scheme[scheme] = by_scheme.get(scheme, 0) + 1
        else:
            unkeyed += 1
    return {"events": total, "by_scheme": dict(sorted(by_scheme.items(), key=lambda kv: -kv[1])),
            "keyed": total - unkeyed, "unkeyed": unkeyed}
