#!/usr/bin/env python3
"""Is `NO_VALUES` the corpus answering, or our rule not seeing a notation?

R92 把 139 份档案标成 `NO_VALUES`（文档在、段落里没有带单位的数值）。这个标签只有在**规则能看见所有写法**时才成立。
所以本工具对每一份 `NO_VALUES` 做两次扫描：

    严格   `medradar.radar.specs` 自己的正则（同一套规则、同一份文本）
    宽松   **重新写的一条独立正则**：数字后面跟单位词（含 `6F`、`0.035"`、`9 Gauge`、`mm`/`cm`/`Fr` 等），
           不要求词边界，不要求单位白名单之外的写法

`宽松 > 严格` 的样本就是**规则盲区候选**：文档里有数字+单位，但抽取器没认。对它逐个列出证据句子。

用法：
    python tools/ops/spec_rule_blindspot.py --limit 12
    python tools/ops/spec_rule_blindspot.py --limit 12 --json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys

from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from medradar.radar.specs import specs_from_sections  # noqa: E402

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"

#: 宽松判据：数字 + 单位写法，**故意比抽取器宽**。目的是找「规则没看见」而不是「再算一遍」。
#: `F`/`Fr`/`"`/`gauge`/`G` 都是导管规格里的真实写法（实测 76 份 PDF 里出现过 `6F`、`0.035"`、`9 Gauge`）。
LOOSE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:mm|cm|m\b|µm|um|nm|kg|g\b|mg|ml|mL|µL|L\b|fr\b|f\b|gauge\b|g\b|\"|inch(?:es)?\b|in\b|%|hz|khz|mhz|v\b|ma\b|w\b|°c|°f|sec|min|hour)",
    re.IGNORECASE)


def load(reference: str, radar: str, *, limit: int | None) -> list[dict]:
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
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT d.product_id AS product, s.section_name AS name, COALESCE(s.body, s.snippet) AS body"
            " FROM fda_document_section s JOIN fda_document d ON d.document_id = s.document_id"
            " WHERE d.text_state = 'extracted'").fetchall()
    finally:
        connection.close()
    bodies: dict[str, dict[str, str]] = {}
    for row in rows:
        bodies.setdefault(str(row["product"]), {})[str(row["name"])] = str(row["body"] or "")
    out = []
    for subject, status in sorted(latest.items()):
        if status != "absent" or subject in values or subject not in bodies:
            continue
        out.append({"subject": subject, "sections": bodies[subject]})
        if limit and len(out) >= limit:
            break
    return out


#: **表格形状**：一行里「标签 + 数值 + 单位」，两端没有句号。实测 2026-12-12 的 K260708 就是这种：
#:     Same Minimum Bend Radius 8 mm          Same Shaft Working Length 90 cm
#: 抽取器按句子处理，表格行常被当成标题或残缺句丢掉。宽松正则太脏（把「79 hours per response」也算进来），
#: 所以要一个更窄的判据单独量「表格」这一种形状。
TABLE = re.compile(r"^[^\n]{2,60}?\s+\d+(?:\.\d+)?\s*(?:mm|cm|fr|f|gauge|inch(?:es)?)\s*$",
                   re.IGNORECASE | re.MULTILINE)


def inspect_one(item: dict) -> dict:
    sections = item["sections"]
    strict = len(specs_from_sections(item["subject"], sections).parameters)
    text = " ".join(sections.values())
    loose_hits = [match.group(0) for match in LOOSE.finditer(text)]
    examples = []
    for match in LOOSE.finditer(text):
        start = max(0, match.start() - 40)
        examples.append(text[start:match.end() + 20].replace("\n", " ").strip())
        if len(examples) == 2:
            break
    table_rows = [match.group(0).strip() for match in TABLE.finditer(text)][:3]
    return {"subject": item["subject"], "sections": len(sections), "chars": len(text),
            "strict": strict, "loose": len(loose_hits),
            "table_rows": len(TABLE.findall(text)), "table_examples": table_rows,
            "blind_spot": len(loose_hits) > 0 and strict == 0,
            "table_gap": strict == 0 and len(TABLE.findall(text)) > 0,
            "examples": examples}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    items = load(args.reference, args.radar, limit=args.limit)
    results = [inspect_one(item) for item in items]
    blind = [record for record in results if record["blind_spot"]]
    table = [record for record in results if record["table_gap"]]
    if args.json:
        print(json.dumps({"sampled": len(results), "blind_spot": len(blind), "results": results},
                         ensure_ascii=False, indent=2))
        return 0
    print(f"NO_VALUES 抽查 · {len(results)} 份（文档在、档案 absent、spec_counts 无值）")
    for record in results:
        mark = "盲区" if record["blind_spot"] else "真无"
        print(f"  {mark}  {record['subject']:<10}{record['sections']} 节 · {record['chars']:>7,} 字 · "
              f"严格 {record['strict']} · 宽松 {record['loose']}")
        for example in record["examples"][:1]:
            print(f"        {example[:96]}")
    print(f"\n  宽松判据的盲区候选：{len(blind)}/{len(results)}（噪声多：含 Paperwork Act 的 79 hours、合金牌号）")
    print(f"  表格形状的盲区候选：{len(table)}/{len(results)}")
    for record in table:
        print(f"    {record['subject']}: 表格行 {record['table_rows']} 条 · 严格 {record['strict']}")
        for example in record['table_examples'][:2]:
            print(f"        {example[:90]}")
    print("  判据：宽松 = 数字+任意单位（易脏）；表格 = 一行内「标签 + 数值 + 单位」")
    return 0


if __name__ == "__main__":
    sys.exit(main())
