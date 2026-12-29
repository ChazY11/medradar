#!/usr/bin/env python3
"""company_master: every company name an observation carries, whether or not it became an intel_event.

Phase III (2026-12-29). Why this exists
---------------------------------------
`company_index.py` builds only from `intel_event.entities_json`. A company whose only records are older
observations (e.g. Shenzhen Comen Medical Instruments, K250854, decision 2025-12-17 — outside any recent
scan window) therefore never appears in company_index: the observation and its FEED admission exist, the
company cannot be found. This tool builds a company master straight from observation payloads:

  openfda_device.applicant / openfda_recall.recalling_firm / openfda_pma.applicant / openfda_maude.manufacturer

Folding is the same closed legal-suffix fold as company_index (no fuzzy matching). No inferred parent,
brand or subsidiary link is added here — this is only "who is named in an observation".
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from company_index import fold  # noqa: E402

FIELD_BY_SOURCE = {
    "openfda_device": "applicant",
    "openfda_recall": "recalling_firm",
    "openfda_pma": "applicant",
    "openfda_maude": "manufacturer",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS company_master (
    company_key       TEXT PRIMARY KEY,
    display_name      TEXT NOT NULL,
    aliases           TEXT NOT NULL,
    sources           TEXT NOT NULL,
    observation_count INTEGER NOT NULL,
    first_seen        TEXT,
    last_seen         TEXT,
    updated_at        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_company_master_sources ON company_master(sources);
"""


def build(db: str | Path) -> dict:
    connection = sqlite3.connect(f"file:{Path(db)}?mode=ro", uri=True, timeout=60)
    try:
        placeholders = ",".join("?" for _ in FIELD_BY_SOURCE)
        rows = connection.execute(
            "SELECT o.source, o.first_observed_at, v.payload FROM observation o"
            " JOIN observation_version v ON v.version_id = o.latest_version_id"
            f" WHERE o.source IN ({placeholders})", tuple(FIELD_BY_SOURCE)).fetchall()
    finally:
        connection.close()

    per: dict[str, dict] = {}
    skipped = 0
    for source, first_seen, payload in rows:
        try:
            data = json.loads(payload) if isinstance(payload, str) else (payload or {})
        except ValueError:
            data = {}
        name = str((data or {}).get(FIELD_BY_SOURCE.get(source, ""), "") or "").strip()
        if not name:
            skipped += 1
            continue
        key = fold(name)
        if not key:
            skipped += 1
            continue
        entry = per.setdefault(key, {"display_name": name, "aliases": set(), "sources": defaultdict(int),
                                     "count": 0, "dates": []})
        entry["aliases"].add(name)
        entry["sources"][source] += 1
        entry["count"] += 1
        if first_seen:
            entry["dates"].append(str(first_seen)[:10])
        if len(name) > len(entry["display_name"]):
            entry["display_name"] = name

    companies = []
    for key, entry in sorted(per.items()):
        dates = sorted(entry["dates"])
        companies.append({
            "company_key": key, "display_name": entry["display_name"],
            "aliases": sorted(entry["aliases"]), "sources": dict(entry["sources"]),
            "observation_count": entry["count"],
            "first_seen": dates[0] if dates else None, "last_seen": dates[-1] if dates else None,
        })
    return {"companies": companies, "skipped": skipped, "observations": len(rows)}


def write(db: str | Path, companies: list[dict]) -> int:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    connection = sqlite3.connect(str(db), timeout=60)
    try:
        connection.executescript(SCHEMA)
        for row in companies:
            connection.execute(
                "INSERT INTO company_master(company_key, display_name, aliases, sources, observation_count,"
                " first_seen, last_seen, updated_at) VALUES(?,?,?,?,?,?,?,?)"
                " ON CONFLICT(company_key) DO UPDATE SET display_name=excluded.display_name,"
                " aliases=excluded.aliases, sources=excluded.sources, observation_count=excluded.observation_count,"
                " first_seen=excluded.first_seen, last_seen=excluded.last_seen, updated_at=excluded.updated_at",
                (row["company_key"], row["display_name"], json.dumps(row["aliases"], ensure_ascii=False),
                 json.dumps(row["sources"], ensure_ascii=False, sort_keys=True), row["observation_count"],
                 row["first_seen"], row["last_seen"], now),
            )
        connection.commit()
    finally:
        connection.close()
    return len(companies)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="company_master")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--write", action="store_true", help="写入 company_master 表（幂等）")
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args(argv)

    built = build(args.db)
    companies = built["companies"]
    print(f"  observations {built['observations']} 条 · 公司 {len(companies)} 家 · 无公司名跳过 {built['skipped']} 条")
    for company in sorted(companies, key=lambda c: -c["observation_count"])[: args.top]:
        detail = ", ".join(f"{k}:{v}" for k, v in sorted(company["sources"].items()))
        aliases = len(company["aliases"])
        print(f"    {company['display_name'][:40]:42s} {company['observation_count']:6d} 条 · {detail}"
              + (f" · 别名 {aliases}" if aliases > 1 else ""))
    if args.write:
        written = write(args.db, companies)
        print(f"  已写入 company_master: {written} 行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
