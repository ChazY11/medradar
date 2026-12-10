"""Fill what the empty PDFs lost, from the FDA decision page.

Measured 2026-12-10: **1,123 of the corpus's PDFs have no content stream at all** (round 729), and roughly 70 % of
the 11,719 predecessor K numbers we do not hold are scanned or empty. Fetching cannot fix that and OCR cannot
either — both were tested to exhaustion in rounds 727 and 729.

The decision page can. `pmn.cfm?ID=K081917` returned, for a device whose PDF extracts to 0 characters:

    Device Name   DEPUY SPINE BENGAL, CONCORDE, COUGAR, DEVEX AND LEOPARD SYSTEMS
    Applicant     Depuy Spine, Inc. …
    Summary Type  Traditional
    Clinical Trials NCT00215293

A 15-sample measurement put the hit rate at 53 %. **Round 730's own note says to widen that to 100 before
building on it** — round 724 extrapolated a 68 % sample and was wrong by 13.6× — so this tool reports the rate
of whatever it was given, and writes a row only when a device name was actually parsed.

What it is not
--------------
Not a source of technical parameters. It answers 「这台器械是什么、谁做的、有没有临床试验」 and **cannot**
answer 「它的参数是多少」. Item 2's 256-pair ceiling does not move.

    python tools/fetch_510k_pages.py --db /srv/medradar/reference_slim.db --sample 100
    python tools/fetch_510k_pages.py --db ... --only-k /tmp/missing.txt --apply --sleep 0.3
"""

from __future__ import annotations

import argparse
import glob
import os
import random
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

BASE = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm"

SCHEMA = """
CREATE TABLE IF NOT EXISTS fda_510k_page (
    k_number     TEXT PRIMARY KEY,
    device_name  TEXT NOT NULL,
    applicant    TEXT,
    product_code TEXT,
    regulation   TEXT,
    summary_type TEXT,
    nct_numbers  TEXT,
    fetched_at   TEXT NOT NULL
);
"""

_FIELD = {
    "device_name": r"Device Name\s*(.+?)\s*Applicant",
    "applicant": r"Applicant\s*(.+?)\s*(?:Applicant Address|Applicant Contact|Product Code|Regulation)",
    "product_code": r"Product Code\s*([A-Z0-9]{2,6})",
    "regulation": r"Regulation Number\s*([0-9]{3}\.[0-9]{4})",
    "summary_type": r"Summary Type\s*(\w+)",
    "nct_numbers": r"(NCT\d{8})",
}


def _text(html: str) -> str:
    import html as _html

    plain = re.sub(r"<[^>]+>", " ", html)
    return " ".join(_html.unescape(plain).split())


def parse(html: str) -> dict[str, str] | None:
    """The six fields, or None when the page carries no device name (a 404 page, a withdrawn filing)."""
    body = _text(html)
    out: dict[str, str] = {}
    for key, pattern in _FIELD.items():
        found = re.search(pattern, body, re.I | re.S)
        if not found:
            continue
        value = found.group(1).strip() if key != "nct_numbers" else found.group(1)
        out[key] = value[:200]
    # Round 735. **pplicant swallowed the street address.** Measured on the first 33 rows:
    # Resmed, Ltd. 14040 Danie…, Cook, Inc. 925 S. Curry …. The page has no Applicant Address label to stop
    # at, so the capture ran into the address line. A house number followed by a capitalised word is where the
    # company name ends; nothing else in these fields starts with a bare number.
    applicant = out.get("applicant")
    if applicant:
        out["applicant"] = re.split(r"\s+\d{1,5}\s", applicant)[0].strip(" ,.")[:120] or None
    if not out.get("device_name"):
        return None
    ncts = sorted(set(re.findall(r"NCT\d{8}", body)))
    if ncts:
        out["nct_numbers"] = ",".join(ncts[:12])
    return out


def _flush(db: str, rows: list[tuple]) -> int:
    """Write one batch now. Returns how many rows were offered."""
    if not rows:
        return 0
    connection = sqlite3.connect(db, timeout=120)
    try:
        connection.executescript(SCHEMA)
        with connection:
            connection.executemany(
                "INSERT INTO fda_510k_page(k_number, device_name, applicant, product_code, regulation,"
                " summary_type, nct_numbers, fetched_at) VALUES(?,?,?,?,?,?,?,?)"
                " ON CONFLICT(k_number) DO UPDATE SET device_name=excluded.device_name,"
                " applicant=excluded.applicant, product_code=excluded.product_code,"
                " regulation=excluded.regulation, summary_type=excluded.summary_type,"
                " nct_numbers=excluded.nct_numbers, fetched_at=excluded.fetched_at", rows)
    finally:
        connection.close()
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--db", required=True)
    parser.add_argument("--corpus", default="/srv/medradar/intel/corpus510k")
    parser.add_argument("--only-k", help="file of K numbers, one per line")
    parser.add_argument("--sample", type=int, default=0, help="random sample of predecessors missing text")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--flush-every", type=int, default=200,
                        help="write this many rows as they arrive, so an interrupted run keeps its work")
    parser.add_argument("--sleep", type=float, default=0.3)
    args = parser.parse_args(argv)

    if args.only_k:
        wanted = [ln.strip().upper() for ln in open(args.only_k, encoding="utf-8") if ln.strip()]
    else:
        from medradar.radar import lineage

        have = {os.path.basename(p).replace("510k_summary_", "").replace(".json", "").upper()
                for p in glob.glob(os.path.join(args.corpus, "*.json"))}
        connection = lineage.connect(args.db)
        try:
            preds = sorted({row[0] for row in connection.execute(
                "SELECT DISTINCT predicate_k FROM k510_lineage")})
        finally:
            connection.close()
        missing = [k for k in preds if k not in have]
        random.seed(11)
        wanted = random.sample(missing, min(args.sample or 100, len(missing)))

    print(f"  目标 {len(wanted):,} 个 K 号")
    rows: list[tuple] = []
    ok = parsed = 0
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for index, k_number in enumerate(wanted, 1):
        url = f"{BASE}?ID={k_number}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "medradar/1"}),
                                        timeout=45) as response:  # noqa: S310 - public host
                html = response.read().decode("utf-8", "replace")
            ok += 1
            found = parse(html)
            if found:
                parsed += 1
                rows.append((k_number, found["device_name"], found.get("applicant"),
                             found.get("product_code"), found.get("regulation"),
                             found.get("summary_type"), found.get("nct_numbers"), stamp))
        except Exception:  # noqa: BLE001 - one filing is not the run
            pass
        if index % 20 == 0 or index == len(wanted):
            print(f"  {index}/{len(wanted)} · 200 {ok} · 解析出器械名 {parsed}", flush=True)
        # Round 752. **1,316 parsed rows sat in memory for an hour, one Ctrl-C away from gone.**
        #
        # Measured 2026-12-10 at 6,700/11,659: the rows accumulated in a list and were written once at the end, so
        # the whole run's value lived in a process that had to survive to its last request. That is a risk no
        # long crawl needs to carry. Flushing every `--flush-every` rows costs one small transaction each time and
        # makes an interrupted run worth what it fetched.
        if args.apply and len(rows) >= args.flush_every:
            written = _flush(args.db, rows)
            print(f"  flushed {written} 行（累计已落库）", flush=True)
            rows.clear()
        time.sleep(max(0.0, args.sleep))

    print(f"  页面 200 {ok}/{len(wanted)} · 解析出器械名 {parsed}（{parsed / max(len(wanted), 1):.0%}）")
    if not args.apply:
        print("  干跑：未写入。加 --apply 写入 fda_510k_page")
        return 0
    _flush(args.db, rows)
    connection = sqlite3.connect(args.db, timeout=120)
    try:
        total = connection.execute("SELECT COUNT(*) FROM fda_510k_page").fetchone()[0]
        print(f"  fda_510k_page 合计 {total:,} 行")
    finally:
        connection.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
