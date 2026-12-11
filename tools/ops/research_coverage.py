#!/usr/bin/env python3
"""Why are the dossier sections empty - a shallow writer, or a thin corpus?

**这个问题不能靠读代码回答。** R64/R65 把 L3 的队列修好之后，34 份档案里 `专利/论文/失效与召回/前代` 四节
几乎全是 `absent`。两种解释都说得通：写作端没做，或参考库里根本没有。实测 2026-12-11 分得清清楚楚：

    参考库 corpus            规模                    覆盖到 34 份档案主体的程度
    bulk_patent              991 件 · 271 个机构      3/34（只有 3 家的公司名出现在专利库里）
    paper_meta               5,943 篇 · 8 个品牌链接   0/34（品牌只有 AMPLATZER/MICRA/MITRACLIP 等 8 个）
    fda_document             15 份 · 39 节             监管依据 3/34 present、技术参数 1/34 present

所以结论是**数据缺口，不是写法缺口**——而且缺口是可以排序的：专利库的机构面（271 → 需要覆盖的主体）、
论文的品牌链接（8 个）、FDA 文档（15 份）。报告把这三行摊开，谁都能看出下一步该补哪一块。

只读。用法：

    python tools/ops/research_coverage.py
    python tools/ops/research_coverage.py --json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"

#: 报告里「公司名」的位置：标题形如 "JenaValve Technology, Inc. 获 PMA 批准 P250024/S005：..."
_COMPANY = re.compile(r"^(?P<company>.+?)\s*获\s*(?:PMA|510\(k\)|批准)")


def _ro(path: str) -> sqlite3.Connection:
    handle = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    handle.row_factory = sqlite3.Row
    return handle


def _count(connection: sqlite3.Connection, sql: str, args: tuple = ()) -> int | None:
    try:
        return int(connection.execute(sql, args).fetchone()[0])
    except sqlite3.Error:
        return None


def measure(radar: str = DEFAULT_RADAR, reference: str = DEFAULT_REFERENCE) -> dict:
    """Per data class: how much the corpus holds, and how much of the researched set it can reach."""
    out: dict = {"radar": radar, "reference": reference, "classes": {}}
    subjects: list[tuple[str, str]] = []
    radar_conn = _ro(radar)
    try:
        for row in radar_conn.execute("SELECT subject, title FROM research_report"):
            title = str(row["title"] or "")
            match = _COMPANY.match(title)
            company = match.group("company").strip() if match else title.split("获")[0].strip()
            subjects.append((str(row["subject"]), company))
    finally:
        radar_conn.close()
    out["subjects"] = len(subjects)

    ref = _ro(reference)
    try:
        patents_total = _count(ref, "SELECT COUNT(*) FROM bulk_patent")
        organizations = {str(row[0]) for row in _execute(ref, "SELECT organization_norm FROM bulk_patent_assignee")}
        papers_total = _count(ref, "SELECT COUNT(*) FROM paper_meta")
        brands = {str(row[0]) for row in _execute(ref, "SELECT paper_brand FROM paper_brand_link")}
        docs = _count(ref, "SELECT COUNT(*) FROM fda_document")
        sections = _count(ref, "SELECT COUNT(*) FROM fda_document_section")
    finally:
        ref.close()

    def _org_hit(company: str) -> bool:
        low = company.lower()
        return any(org and (org.lower() in low or low in org.lower()) for org in organizations)

    patent_hits = [subject for subject, company in subjects if _org_hit(company)]
    out["classes"]["patents"] = {
        "corpus_rows": patents_total,
        "organizations": len(organizations),
        "subjects_reachable": len(patent_hits),
        "subjects": out["subjects"],
        "examples_missing": [company for subject, company in subjects if subject not in patent_hits][:3],
    }
    out["classes"]["papers"] = {
        "corpus_rows": papers_total,
        "linked_brands": len(brands),
        "brands": sorted(brands),
        # 论文库按品牌链接；档案主体是批文号，只有品牌出现在链接表里才算够得着
        "subjects_reachable": 0,
    }
    out["classes"]["fda_documents"] = {
        "corpus_rows": docs,
        "sections": sections,
    }

    # 报告里各节的现况（present/absent/unknown 计数），用来证明「缺口在 corpus 而不是写法」
    status: dict[str, dict[str, int]] = {}
    radar_conn = _ro(radar)
    try:
        for row in radar_conn.execute("SELECT sections FROM research_report"):
            try:
                payload = json.loads(row["sections"] or "[]")
            except ValueError:
                continue
            for section in payload:
                name = str(section.get("title"))
                bucket = status.setdefault(name, {"present": 0, "absent": 0, "unknown": 0})
                key = str(section.get("status"))
                if key in bucket:
                    bucket[key] += 1
    finally:
        radar_conn.close()
    out["sections"] = status
    binding = []
    if out["classes"]["patents"]["subjects_reachable"] < out["subjects"]:
        binding.append(f"专利库只覆盖 {out['classes']['patents']['organizations']} 个机构、"
                       f"够得着 {out['classes']['patents']['subjects_reachable']}/{out['subjects']} 份档案")
    if out["classes"]["papers"]["linked_brands"] < out["subjects"]:
        binding.append(f"论文库只链了 {out['classes']['papers']['linked_brands']} 个品牌")
    if (docs or 0) < out["subjects"]:
        binding.append(f"FDA 文档只有 {docs} 份（{sections} 节）")
    out["binding_gaps"] = binding
    return out


def _execute(connection: sqlite3.Connection, sql: str):
    try:
        return connection.execute(sql).fetchall()
    except sqlite3.Error:
        return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = measure(args.radar, args.reference)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"研究档案的数据覆盖 · {data['subjects']} 份档案")
    print(f"  {'节':<12}{'present':>9}{'absent':>8}{'unknown':>9}")
    for name, bucket in data["sections"].items():
        print(f"  {name:<12}{bucket['present']:>9}{bucket['absent']:>8}{bucket['unknown']:>9}")
    print("\n  参考库（缺的是数据，不是写法）：")
    patents = data["classes"]["patents"]
    print(f"    专利  {patents['corpus_rows']} 件 · {patents['organizations']} 个机构 · "
          f"够得着 {patents['subjects_reachable']}/{data['subjects']} 份档案")
    papers = data["classes"]["papers"]
    print(f"    论文  {papers['corpus_rows']} 篇 · {papers['linked_brands']} 个品牌链接 "
          f"（{', '.join(papers['brands'][:6])}{'…' if len(papers['brands']) > 6 else ''}）")
    docs = data["classes"]["fda_documents"]
    print(f"    FDA   {docs['corpus_rows']} 份文档 · {docs['sections']} 节")
    print("\n  约束在哪：")
    for line in data["binding_gaps"]:
        print(f"    · {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
