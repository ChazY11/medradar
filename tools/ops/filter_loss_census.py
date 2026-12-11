#!/usr/bin/env python3
"""How much does the section filter still discard on the dossiers marked `NO_VALUES`?

R95 found the mechanism by comparing two functions on one document. This runs that comparison over **the whole
`NO_VALUES` population** - no sampling, no new hypothesis:

    解析器（extract_parameters，整篇文本）  vs  段落过滤后（specs_from_sections）

`parsed > 0 而 kept == 0` 的每一份，都是**过滤器丢掉了解析器看见的值**——要么段名不在白名单，要么该节被判成无关。
`parsed == 0` 的则是语料真的没有数字+单位。两个数分开报，因为它们是两种不同的活。

用法：
    python tools/ops/spec_rule_blindspot.py --loss-all
    python tools/ops/spec_rule_blindspot.py --loss-all --json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from medradar.radar.specs import extract_parameters, specs_from_sections  # noqa: E402

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"


def no_values_subjects(radar: str, reference: str) -> list[str]:
    latest: dict[str, str | None] = {}
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        for row in connection.execute("SELECT subject, sections FROM research_report ORDER BY generated_at"):
            status = None
            for section in json.loads(row["sections"] or "[]"):
                if section.get("title") == "技术参数":
                    status = section.get("status")
            latest[str(row["subject"])] = status
        values = {str(identifier) for identifier, specs in
                  connection.execute("SELECT identifier, specs FROM spec_counts") if int(specs or 0) > 0}
    finally:
        connection.close()
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    try:
        documents = {str(row[0]) for row in connection.execute(
            "SELECT DISTINCT product_id FROM fda_document WHERE text_state = 'extracted'")}
    finally:
        connection.close()
    return sorted(subject for subject, status in latest.items()
                  if status == "absent" and subject not in values and subject in documents)


def bodies(reference: str, wanted: set[str]) -> dict[str, dict[str, str]]:
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT d.product_id AS product, s.section_name AS name, COALESCE(s.body, s.snippet) AS body"
            " FROM fda_document_section s JOIN fda_document d ON d.document_id = s.document_id"
            " WHERE d.text_state = 'extracted'").fetchall()
    finally:
        connection.close()
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        product = str(row["product"])
        if product in wanted:
            out.setdefault(product, {})[str(row["name"])] = str(row["body"] or "")
    return out


def loss_census(radar: str = DEFAULT_RADAR, reference: str = DEFAULT_REFERENCE) -> dict:
    subjects = no_values_subjects(radar, reference)
    bodies_by_subject = bodies(reference, set(subjects))
    results = []
    for subject in subjects:
        sections = bodies_by_subject.get(subject) or {}
        if not sections:
            results.append({"subject": subject, "sections": 0, "chars": 0,
                            "parsed": 0, "kept": 0, "lost_to_filter": 0})
            continue
        text = " ".join(sections.values())
        parsed = len(extract_parameters(text, document=subject))
        kept = len(specs_from_sections(subject, sections).parameters)
        results.append({"subject": subject, "sections": len(sections), "chars": len(text),
                        "parsed": parsed, "kept": kept, "lost_to_filter": max(0, parsed - kept)})
    filter_loss = [record for record in results if record["parsed"] > 0 and record["kept"] == 0]
    empty = [record for record in results if record["parsed"] == 0]
    return {"subjects": len(results), "filter_loss": len(filter_loss), "no_numbers": len(empty),
            "recovered_values": sum(record["parsed"] for record in filter_loss),
            "rows": results, "losses": filter_loss[:10]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = loss_census(args.radar, args.reference)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"NO_VALUES 的构成 · {data['subjects']} 份（全量，不抽样）")
    print(f"  语料真的没有数字+单位：{data['no_numbers']}")
    print(f"  解析器看见、过滤器丢掉了：{data['filter_loss']}（可救回 {data['recovered_values']} 条数值）")
    for record in data["losses"]:
        print(f"    {record['subject']:<10}{record['sections']} 节 · {record['chars']:>7,} 字 · "
              f"解析 {record['parsed']} → 过滤后 {record['kept']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
