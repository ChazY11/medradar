"""Group attribution for patent assignees - a small, hand-checked table with its size stated.

The brief's clause (6) says 集团级匹配必须标注. Two assignee names can belong to one corporate group (MEDOS and MEDOS INTERNATIONAL S RL,
TYCO HEALTHCARE and COVIDIEN under Medtronic, DEPUY SYNTHES PRODUCTS and SYNTHES under Johnson & Johnson), and adding them together
without saying so would invent a bigger holder than the documents show.

This is deliberately **not** an automatic matcher. Every entry was read off the assignee names in the reference store and grouped by
public corporate history; the table's size is part of its output, because a twelve-line map is not "we resolve corporate structure".

    python tools/group_attribution.py            # how the 181 assignees distribute, with the map's coverage stated
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = "/srv/medradar/reference_slim.db"

#: Assignee norm -> group. Keys are exactly the `organization_norm` values in the store, so a rename shows up as an unmapped row rather
#: than a silent mismatch. Each entry carries where the grouping comes from; none of them is inferred from the string alone.
GROUPS: dict[str, tuple[str, str]] = {
    "DEPUY SYNTHES PRODUCTS": ("Johnson & Johnson", "DePuy Synthes is J&J's orthopaedics business"),
    "SYNTHES": ("Johnson & Johnson", "Synthes was acquired by J&J in 2012"),
    "COVIDIEN": ("Medtronic", "Covidien was acquired by Medtronic in 2015"),
    "TYCO HEALTHCARE": ("Medtronic", "Tyco Healthcare became Covidien, now Medtronic"),
    "MEDOS": ("Medtronic", "Medos is a Medtronic perfusion brand"),
    "MEDOS INTERNATIONAL S RL": ("Medtronic", "same brand, Swiss entity"),
    "MALLINCKRODT HOSPITAL PRODUCTS IP": ("Mallinckrodt", "hospital products IP holding entity"),
    "ZIMMER BIOMET SPINE": ("Zimmer Biomet", "spine division"),
    "BIOMET ORTHOPEDICS": ("Zimmer Biomet", "Biomet merged with Zimmer in 2015"),
    "BIOMET MICROFIXATION": ("Zimmer Biomet", "same group, CMF division"),
    "HOWMEDICA OSTEONICS": ("Stryker", "Stryker acquired Howmedica in 1998"),
    "WRIGHT MEDICAL": ("Stryker", "Stryker acquired Wright Medical in 2020"),
    "SMITH & NEPHEW": ("Smith & Nephew", "single entity, listed for completeness"),
    "HILL ROM SERVICES": ("Hill-Rom", "single entity"),
    "TELEFLEX MEDICAL": ("Teleflex", "single entity"),
}


def report(db: str = DB) -> dict[str, object]:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=120)  # Round 14: the nightly holds a write lock for minutes; without a busy timeout this raised 'database is locked'
    try:
        rows = conn.execute(
            "SELECT organization_norm, count(*) FROM bulk_patent_assignee "
            "WHERE COALESCE(assignee_type,'applicant')<>'query_matched' GROUP BY 1").fetchall()
    finally:
        conn.close()
    total_orgs = len(rows)
    total_rows = sum(count for _, count in rows)
    mapped = [(name, count) for name, count in rows if name in GROUPS]
    unmapped = [(name, count) for name, count in rows if name not in GROUPS]
    by_group: dict[str, int] = {}
    members: dict[str, list[str]] = {}
    for name, count in mapped:
        group = GROUPS[name][0]
        by_group[group] = by_group.get(group, 0) + count
        members.setdefault(group, []).append(f"{name}({count})")
    return {
        "total_orgs": total_orgs, "total_rows": total_rows,
        "mapped_orgs": len(mapped), "mapped_rows": sum(count for _, count in mapped),
        "groups": len(by_group),
        "by_group": dict(sorted(by_group.items(), key=lambda kv: -kv[1])),
        "members": members,
        # A key that names an entity the store does not hold is a claim about data that is not there. Measured 2026-12-02: the table has
        # 15 keys and only 11 matched, so four were describing assignees this deployment never fetched. Reported, not hidden.
        "unused_keys": sorted(set(GROUPS) - {name for name, _ in rows}),
        "unmapped_top": [name for name, _ in sorted(unmapped, key=lambda kv: -kv[1])[:8]],
        "coverage_share": round(len(mapped) * 100 / total_orgs) if total_orgs else 0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DB)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    data = report(args.db)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"  受让人 {data['total_orgs']} 家 / {data['total_rows']} 行；人工表覆盖 {data['mapped_orgs']} 家"
          f"（{data['coverage_share']}%），合成 {data['groups']} 个集团")
    for group, count in data["by_group"].items():
        print(f"    {count:4d}  {group}  ← {', '.join(data['members'][group])}")
    print(f"  未进表的前 8 家（各自独立计，不并入任何集团）：{', '.join(data['unmapped_top'])}")
    print(f"  注意：这是 {len(GROUPS)} 条手写映射，不是自动的集团解析——表外一律按独立实体计，不做推断。")
    if data["unused_keys"]:
        print(f"  表里还有 {len(data['unused_keys'])} 个键在库中不存在（这些实体本部署从未抓到）："
              f"{', '.join(data['unused_keys'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
