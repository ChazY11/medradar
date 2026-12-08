"""Build the cross-source company index: which companies have signals in more than one network.

Why this is a capability and not a report
----------------------------------------
The radar's product question is not "how many rows" but **"which company did more than one thing"**. Measured 2026-12-08 on the
live event store: 294 distinct entities carry events, but only **5** appear in two or more of the six networks - and Boston
Scientific appears in five (A:15 B:1 C:1 E:1 F:3). That number is the honest measure of cross-source linking today.

Two defects it exists to fix
----------------------------
1. **The same company is stored as several companies.** 404 distinct spellings collapse to 383 after normalisation; Orthopediatrics
   has five (`Orthopediatrics Corporation` / `Orthopediatrics Corp.` / `Orthopediatrics, Corp.` ...), Medos three
   (`Medos International Srl` / `Sàrl` / `Sarl`). Without folding them, one company's events are spread across variants and never
   meet.
2. **The answer lived only in a terminal.** The counts were printed once per session. This writes them into `company_index` so the
   site, the ledger and the next round all read the same numbers.

What it refuses to do
---------------------
* No fuzzy matching. Two different companies with similar names would be merged, and a merged company reports events that belong to
  someone else. Folding is limited to case, accents, punctuation and a closed list of legal suffixes.
* No silent dropping: a name that folds to nothing is skipped and counted, not invented.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

#: 六个网络与它们的来源。与 `tools/ops/source_registry.py` 的 NETWORKS 是同一套划分，
#: 这里再写一遍是因为那张表按"来源"组织，而这个工具按"公司"组织——两边都需要它，谁也别去 import 谁。
NETWORK_OF = {
    "sec_edgar": "A", "hkex_news": "A",
    "news_medtechdive": "B", "news_mdo": "B", "news_prnews_health": "B",
    "draeger_official": "B", "philips_official": "B", "gehealthcare_official": "B",
    "openfda_510k": "C", "openfda_pma": "C", "openfda_recall": "C",
    "openfda_maude": "C", "openfda_device": "C",
    "nih_reporter": "D", "crossref": "D", "pubmed": "D", "europepmc": "D", "openalex": "D", "preprints": "D",
    "uspto_patents": "E",
    "usaspending_procurement": "F",
}

#: 封闭的法人后缀表。**只折这些**——模糊匹配会把两家不同公司并成一家，那比不合并更糟。
LEGAL_SUFFIXES = re.compile(
    r"\b(inc|incorporated|corp|corporation|co|company|llc|ltd|limited|plc|gmbh|ag|sa|sarl|bv|nv|kk|oy|ab|"
    r"srl|spa|pte|pty|kg|se|ulc|group|holdings?)\b"
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS company_index (
    company_key   TEXT PRIMARY KEY,
    display_name  TEXT NOT NULL,
    networks      TEXT NOT NULL,
    event_count   INTEGER NOT NULL,
    sources       TEXT NOT NULL,
    first_event   TEXT,
    last_event    TEXT,
    updated_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_company_networks ON company_index(networks);
"""


def fold(name: str) -> str:
    """折到可比较的形式：去重音、大小写、标点，再去掉法人后缀。不做模糊匹配。"""
    text = unicodedata.normalize("NFKD", str(name or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    text = re.sub(r"[^\w\s&]", " ", text)
    return " ".join(LEGAL_SUFFIXES.sub(" ", text).split())


def build(db: str | Path) -> dict:
    connection = sqlite3.connect(f"file:{Path(db)}?mode=ro", uri=True, timeout=60)
    connection.row_factory = sqlite3.Row
    try:
        rows = [dict(row) for row in connection.execute(
            "SELECT event_id, source_id, event_date, entities_json FROM intel_event")]
    finally:
        connection.close()

    per_company: dict[str, dict] = {}
    skipped = 0
    for row in rows:
        try:
            entities = json.loads(row.get("entities_json") or "[]")
        except json.JSONDecodeError:
            entities = []
        # Round 171：**监管机构不是公司。** 原样计入会让「Health Canada」变成一家"跨 2 个网络的公司"。
        name = ""
        for entity in entities:
            if not isinstance(entity, dict):
                continue
            candidate = str(entity.get("name") or "").strip()
            if not candidate:
                continue
            if str(entity.get("role") or "").strip().lower() in ("regulator", "agency", "authority"):
                continue
            name = candidate
            break
        if not name:
            skipped += 1
            continue
        key = fold(name)
        if not key:
            skipped += 1
            continue
        entry = per_company.setdefault(key, {
            "display_name": name, "events": 0, "sources": defaultdict(int), "dates": [],
        })
        entry["events"] += 1
        entry["sources"][str(row.get("source_id") or "")] += 1
        date = str(row.get("event_date") or "")[:10]
        if date:
            entry["dates"].append(date)
        # 更长的写法通常信息更多（"Boston Scientific Corp" 比 "Boston Scientific" 更具体），保留它做展示名。
        if len(name) > len(entry["display_name"]):
            entry["display_name"] = name

    result = []
    for key, entry in per_company.items():
        networks = sorted({NETWORK_OF.get(source, "?") for source in entry["sources"]})
        dates = sorted(entry["dates"])
        result.append({
            "company_key": key,
            "display_name": entry["display_name"],
            "networks": networks,
            "event_count": entry["events"],
            "sources": dict(entry["sources"]),
            "first_event": dates[0] if dates else None,
            "last_event": dates[-1] if dates else None,
        })
    return {"companies": result, "skipped": skipped, "events": len(rows)}


def write(db: str | Path, companies: list[dict]) -> int:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    connection = sqlite3.connect(str(db), timeout=60)
    try:
        connection.executescript(SCHEMA)
        for row in companies:
            connection.execute(
                "INSERT INTO company_index(company_key, display_name, networks, event_count, sources,"
                " first_event, last_event, updated_at) VALUES(?,?,?,?,?,?,?,?)"
                " ON CONFLICT(company_key) DO UPDATE SET display_name=excluded.display_name,"
                " networks=excluded.networks, event_count=excluded.event_count, sources=excluded.sources,"
                " first_event=excluded.first_event, last_event=excluded.last_event, updated_at=excluded.updated_at",
                (row["company_key"], row["display_name"], ",".join(row["networks"]), row["event_count"],
                 json.dumps(row["sources"], ensure_ascii=False, sort_keys=True),
                 row["first_event"], row["last_event"], now),
            )
        connection.commit()
    finally:
        connection.close()
    return len(companies)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="company_index")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--write", action="store_true", help="写入 company_index 表（幂等）")
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args(argv)

    built = build(args.db)
    companies = built["companies"]
    multi = [c for c in companies if len(c["networks"]) >= 2]
    print(f"  事件 {built['events']} 条 · 公司 {len(companies)} 家 · 出现 ≥2 个网络的 {len(multi)} 家"
          + (f" · 没有实体名而跳过的 {built['skipped']} 条" if built["skipped"] else ""))
    multi.sort(key=lambda c: (-len(c["networks"]), -c["event_count"]))
    for company in multi[: args.top]:
        detail = ", ".join(f"{k}:{v}" for k, v in sorted(company["sources"].items()))
        print(f"    {company['display_name'][:32]:34s} {len(company['networks'])} 个网络"
              f" ({','.join(company['networks'])}) · {company['event_count']} 条 · {detail}")
    if args.write:
        written = write(args.db, companies)
        print(f"  已写入 company_index: {written} 行（含只有 1 个网络的，便于按公司查全部事件）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
