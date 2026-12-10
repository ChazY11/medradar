"""Product names taken from the receipts themselves: `submission_identity` says 「Device Name X」.

Why this source and not the UDI brand column
--------------------------------------------
Round 714 measured that the products papers talk about are missing from `udi_device.brand_name`:
`FARAPULSE`, `WATCHMAN`, `MICRA`, `POLARX` all matched **0 rows**, while `AZURION` matched 22. The vocabulary was
the bottleneck, not the matcher. This builds the vocabulary from the 510(k) text we already hold, where the
applicant states the name it is seeking clearance under:

    K212378 Device Name Arsenal Ankle Plating System
    K122826 Page I of I Device Name PreView® Forward-Looking IVUS Catheter and Laptop System
    K173219 Device Name CAMPYLOBACTER CHEK

What the stop rules are for
---------------------------
Measured on 600 sidecars: 38 % contain 「Device Name」, and a naive capture runs past the field into the next one:

    K173372  ExactechGPS Total Shoulder Application Regulation Number: 21 CFR 882.4
    K212336  K182834 (Predicate Device) CS-series-FP with optional CA-100S (This Su…
    K230559  / Manufacturer Primary Predicate K161719 Salter Labs Bubble Humidifier

So capture stops at the next field label, and a name that begins with a K number or a table separator is
rejected. A row stores the name **and the sentence it came from**, so a wrong extraction is visible rather than
silently trusted.

    python tools/build_product_names.py --corpus /srv/medradar/intel/corpus510k \
        --db /srv/medradar/reference_slim.db            # measure only
    python tools/build_product_names.py ... --apply     # write product_name
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone

MIN_NAME, MAX_NAME = 4, 60

#: Where a captured name must stop. These are the field labels that follow 「Device Name」 in the same line.
_STOP = re.compile(
    r"\b(regulation|manufacturer|predicate|model|classification|product\s*code|21\s*cfr|"
    r"primary|established\s*name|trade\s*name|applicant|submitter|address|this\s*submission)\b",
    re.I)
_CAPTURE = re.compile(r"device\s*name\s*[:\uff1a]?\s*(.{3,120})", re.I)
_LEADING_JUNK = re.compile(r"^[\s/\-–—,;:|]+")
_REJECT_START = re.compile(r"^(k\d{6}|\d)", re.I)

SCHEMA = """
CREATE TABLE IF NOT EXISTS product_name (
    k_number    TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    section     TEXT NOT NULL,
    evidence    TEXT,
    extracted_at TEXT NOT NULL
);
"""


def clean_name(raw: str) -> str | None:
    """A product name, or None when the capture cannot be one."""
    text = " ".join(str(raw or "").split())
    stop = _STOP.search(text)
    if stop:
        text = text[:stop.start()]
    text = _LEADING_JUNK.sub("", text).strip(" .;:-–—,|")
    if len(text) < MIN_NAME:
        return None
    if _REJECT_START.match(text):
        return None
    if text.count("(") > text.count(")"):
        return None
    if text.lower().startswith(("page ", "device name")):
        return None
    return text[:MAX_NAME].strip()


def extract(sections: dict) -> tuple[str, str, str] | None:
    """(name, section, evidence) from the sections that state one."""
    for section in ("submission_identity", "device_names", "device_description"):
        body = " ".join(str(sections.get(section) or "").split())
        if not body:
            continue
        match = _CAPTURE.search(body)
        if match:
            name = clean_name(match.group(1))
            if name:
                return (name, section, body[:220])
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--corpus", default="/srv/medradar/intel/corpus510k")
    parser.add_argument("--db", required=True)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    files = sorted(glob.glob(os.path.join(args.corpus, "*.json")))
    if args.limit:
        files = files[:args.limit]
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    connection = sqlite3.connect(args.db, timeout=120)
    try:
        connection.executescript(SCHEMA)
        rows: list[tuple[str, str, str, str, str]] = []
        scanned = 0
        for path in files:
            try:
                document = json.load(open(path, encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            scanned += 1
            stem = os.path.basename(path).replace("510k_summary_", "").rsplit(".", 1)[0].upper()
            found = extract(document.get("sections") or {})
            if found:
                rows.append((stem, found[0], found[1], found[2], stamp))
        print(f"  扫 {scanned:,} 份 · 抽到产品名 {len(rows):,}（{len(rows) / max(scanned, 1):.0%}）")
        for k, name, section, _, _ in rows[:10]:
            print(f"     {k}: 「{name}」  [{section}]")
        distinct = len({name.lower() for _, name, _, _, _ in rows})
        print(f"  不同产品名 {distinct:,}")
        if not args.apply:
            print("  干跑：未写入。加 --apply 写入 product_name")
            return 0
        with connection:
            connection.executemany(
                "INSERT INTO product_name(k_number, name, section, evidence, extracted_at)"
                " VALUES(?,?,?,?,?) ON CONFLICT(k_number) DO UPDATE SET name=excluded.name,"
                " section=excluded.section, evidence=excluded.evidence,"
                " extracted_at=excluded.extracted_at", rows)
        total = connection.execute("SELECT COUNT(*) FROM product_name").fetchone()[0]
        print(f"  product_name 合计 {total:,} 行")
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
