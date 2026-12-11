#!/usr/bin/env python3
"""Which PMA summaries exist publicly but are not in our corpus?

**为什么这是一轮正经的语料工作。** R66 把「档案里 `技术参数` 一节为空」归因到语料：34 台器械只有 **15 份** FDA 文档。
但「只有 15 份」是个存量事实，不是可执行的缺口——**要补采，得先知道哪几份公开可得而我们没取**。

FDA 的 SSED（Summary of Safety and Effectiveness Data）走可推导的 URL：

    https://www.accessdata.fda.gov/cdrh_docs/pdf{YY}/{PMA}{B|C}.pdf

`YY` 是 PMA 编号的两位年份（`P230035` → `pdf23`，`P250024` → `pdf25`）。实测 2026-12-11：

    P230035B.pdf  206（本库已收）
    P250024B.pdf  206（本库**没有**）   ← 公开可得却没采，这就是缺口
    P250024C.pdf  206
    P/…（无年份目录）  404

所以本工具做三件事：从 402 份档案取 PMA 主体 → 推导 URL → 探测可得性，并与 `fda_document` 对账，
产出一张「已收 / 公开但未收 / 未公开」的清单。**默认不联网**，`--probe` 才发请求。

用法：
    python tools/ops/fda_docs_gap.py
    python tools/ops/fda_docs_gap.py --probe --limit 12
    python tools/ops/fda_docs_gap.py --json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"

#: 两种审批编号：PMA（`P` + 两位年份 + 四位序号）与 510(k)（`K` + 两位年份 + 四位序号）。
#: **只认 P 号是错的。** 实测 2026-12-12：195 个 `absent` 里有 **150 个是 K 号**，而库内 510(k) 摘要只有 **1 份**——
#: 510(k) 车道几乎是空的，而它们的摘要同样公开可得（`pdf26/K263850.pdf` 实测 206）。
_SUBJECT = re.compile(r"\b([PK]\d{6})\b")


#: 目录形态**不是**从年份推出来的，是实测出来的。2026-12-11 逐一验证：
#:   P000006 / P010014 / P010031  -> pdf/        （没有年份目录）
#:   P020036 / P030004 / P040001  -> pdf2/ pdf3/ pdf4/（单个年份尾数）
#:   P130008 / P230035 / P250024  -> pdf13/ pdf23/ pdf25/（两位年份）
#: 第一版只生成 pdf{yy}，于是 10 个较老的 PMA 全部 404，工具报「公开也没有」，**那是我自己的 URL 错了**。
_DIRECTORIES = ("pdf{yy}", "pdf{last}", "pdf")


def candidates(pma: str) -> list[str]:
    """Every plausible document URL for one approval number, most likely first.

    PMA 走 `P{n}B.pdf`（SSED），510(k) 走 `K{n}.pdf`（摘要，没有 B/C/A 后缀）。
    """
    text = str(pma or "").strip().upper()
    if not _SUBJECT.fullmatch(text):
        return []
    if text.startswith("K"):
        year = text[1:3]
        out = []
        for pattern in _DIRECTORIES:
            directory = pattern.format(yy=year, last=year[-1])
            url = f"https://www.accessdata.fda.gov/cdrh_docs/{directory}/{text}.pdf"
            if url not in out:
                out.append(url)
        return out
    year = text[1:3]
    out: list[str] = []
    for pattern in _DIRECTORIES:
        directory = pattern.format(yy=year, last=year[-1])
        for suffix in ("B.pdf", "C.pdf", "A.pdf"):
            url = f"https://www.accessdata.fda.gov/cdrh_docs/{directory}/{text}{suffix}"
            if url not in out:
                out.append(url)
    return out


def archived(reference: str) -> set[str]:
    """PMA numbers we already hold a document for."""
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    try:
        return {str(row[0]).upper() for row in
                connection.execute("SELECT DISTINCT product_id FROM fda_document WHERE product_id IS NOT NULL")}
    except sqlite3.Error:
        return set()
    finally:
        connection.close()


def subjects(radar: str) -> list[str]:
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    try:
        rows = connection.execute("SELECT DISTINCT subject FROM research_report").fetchall()
    finally:
        connection.close()
    out: list[str] = []
    for (subject,) in rows:
        for match in _SUBJECT.finditer(str(subject or "")):
            if match.group(1) not in out:
                out.append(match.group(1))
    return sorted(out)


def probe(url: str, *, timeout: int = 25) -> str:
    """HEAD-like ranged GET: `available`, `missing`, or `error`."""
    import urllib.error
    import urllib.request

    request = urllib.request.Request(url, headers={"User-Agent": "medradar/1.0", "Range": "bytes=0-1024"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return "available" if response.status in (200, 206) else f"http-{response.status}"
    except urllib.error.HTTPError as error:
        return "missing" if error.code == 404 else f"http-{error.code}"
    except Exception as error:  # noqa: BLE001 - an unreachable server is a result
        return f"error-{type(error).__name__}"


def measure(radar: str = DEFAULT_RADAR, reference: str = DEFAULT_REFERENCE,
            *, limit: int | None = None, do_probe: bool = False, pause: float = 0.5) -> dict:
    held = archived(reference)
    # **先过滤，再截断。** 实测 2026-12-11：--limit 3 取排序后前 3 个主体，而那 3 个早已归档，
    # 于是工具报「未收：0」「公开可得但未收：0」——把「这一批没活干」说成了「没有缺口」。
    # 这一系列已经第三次栽在「窗口在过滤之前」上（R63 的 LIMIT、R72 的抽样窗口、这次）。
    todo = [pma for pma in subjects(radar) if pma not in held]
    if limit:
        todo = todo[:limit]
    rows = []
    for pma in todo:
        urls = candidates(pma)
        row = {"pma": pma, "archived": pma in held, "candidates": urls}
        if do_probe and not row["archived"]:
            for url in urls:
                state = probe(url)
                row["probe"] = state
                row["probe_url"] = url
                if state == "available":
                    break
                time.sleep(pause)
        rows.append(row)
    available_missing = [row["pma"] for row in rows
                         if not row["archived"] and row.get("probe") == "available"]
    not_published = [row["pma"] for row in rows
                     if not row["archived"] and str(row.get("probe") or "").startswith(("missing", "http-4"))]
    return {"archived_total": len(held), "subjects": len(todo), "probed": do_probe,
            "available_missing": available_missing, "not_published": not_published, "rows": rows}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--probe", action="store_true", help="真的去 accessdata.fda.gov 探测（默认只推导 URL）")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = measure(args.radar, args.reference, limit=args.limit, do_probe=args.probe)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"FDA 文档缺口 · 档案主体 {data['subjects']} 个 PMA · 库内已收 {data['archived_total']} 份")
    missing = [row for row in data["rows"] if not row["archived"]]
    print(f"  未收：{len(missing)} 个 PMA")
    for row in missing[:8]:
        state = row.get("probe") or "（未探测）"
        # **印命中那条 URL，不是第一条候选。** 实测 2026-12-11：第一个候选常常是错的目录形态，
        # 印第一条会让人以为「pdf00 可用」，而真正命中的是「pdf」。
        shown = row.get("probe_url") or (row["candidates"][0] if row["candidates"] else "—")
        print(f"    {row['pma']}  {state:<12}{shown}")
    if args.probe:
        print(f"\n  公开可得但未收：{len(data['available_missing'])} {data['available_missing'][:8]}")
        print(f"  公开也没有（未发布/编号不适用）：{len(data['not_published'])}")
    else:
        print("\n  说明：未探测不代表不可得，加 --probe 才会真的问 accessdata.fda.gov。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
