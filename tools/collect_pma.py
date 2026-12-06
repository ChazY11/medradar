#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect FDA premarket approvals (PMA) - the high-risk half of the device record.

Why this source and not "one more feed"
---------------------------------------
The store holds 510(k) clearances, which cover moderate-risk devices, and nothing else from that
lane. PMA is the other half: implants, pacemakers, heart valves, joint replacements - the devices
whose failures hurt people, and the ones MedRadar's readers actually ask about. Measured
2026-12-05: **57,592 PMA records**, of which Medtronic has 12,928, Zimmer 161 and Stryker 130 -
companies the store already describes from the 510(k) side only.

Why it is sharded by year
-------------------------
openFDA refuses `skip` above 25,000 (`skip=25001` -> 400 `"Skip value must 25000 or less."`, K-2).
57,592 rows cannot be walked with one offset, so the collection walks `decision_date` year by year:
measured annual totals run 2,169 (2015), 2,503 (2020), 2,230 (2024), and the years 1980-2026 sum to
57,478 of the 57,592 total. Every shard is three orders of magnitude below the ceiling, which is the
point - a cursor cannot walk past a wall it never approaches.

Output: one JSON object per record, carrying the url it came from, so any row can be re-fetched.

    python3 tools/collect_pma.py --out pma.jsonl [--from-year 1980] [--delay 0.05]
"""

from __future__ import print_function

import http.client
import json
import os
import random
import sys
import time
import urllib.parse
from datetime import datetime, timezone

HOST = "api.fda.gov"
ENDPOINT = "/device/pma.json"
LIMIT = 1000                     # openFDA's ceiling for an unidentified client
#: Per-request politeness. openFDA asks for a key above ~240 requests/minute; this stays far below.
DEFAULT_DELAY = 0.05
USER_AGENT = "medradar/1 (PMA collection; contact via medradar.icu)"


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Session(object):
    """One kept-alive HTTPS connection: the handshake was most of the wall clock (see collect_officials)."""

    def __init__(self, timeout=30.0):
        self.timeout = timeout
        self.connection = None

    def close(self):
        if self.connection is not None:
            try:
                self.connection.close()
            except (OSError, http.client.HTTPException):
                pass
            self.connection = None

    def get(self, path, attempts=4):
        last = "unknown"
        for attempt in range(attempts):
            try:
                if self.connection is None:
                    self.connection = http.client.HTTPSConnection(HOST, timeout=self.timeout)
                self.connection.request("GET", path,
                                        headers={"User-Agent": USER_AGENT,
                                                 "Accept": "application/json"})
                response = self.connection.getresponse()
                body = response.read()
                if response.status == 200:
                    return json.loads(body.decode("utf-8")), None
                # openFDA answers 404 with a body for "no matches": that is an empty page, not a fault.
                if response.status == 404:
                    try:
                        payload = json.loads(body.decode("utf-8"))
                    except ValueError:
                        payload = {}
                    if (payload.get("error") or {}).get("code") == "NOT_FOUND":
                        return {"meta": {"results": {"total": 0}}, "results": []}, None
                self.close()
                last = "HTTP %s" % response.status
                time.sleep(1.0 * (attempt + 1) + random.random() * 0.4)
            except (http.client.HTTPException, OSError, ValueError) as problem:
                self.close()
                last = str(problem)
                time.sleep(0.8 * (attempt + 1) + random.random() * 0.3)
        return None, last


def shard_path(year, skip):
    search = "decision_date:[%d0101 TO %d1231]" % (year, year)
    query = urllib.parse.urlencode({"search": search, "limit": LIMIT, "skip": skip})
    return "%s?%s" % (ENDPOINT, query)


def rows_of(payload):
    return [row for row in (payload or {}).get("results") or [] if isinstance(row, dict)]


#: openFDA's device records carry raw CP1252 bytes where the source text used typographic
#: characters. Sent as UTF-8 they arrive in the C1 control range: 0x99 (CP1252 ™) becomes U+0099.
#: Measured 2026-12-05: **1,566 of 4,288 trade names - 36.5% -** carried one. This is not cosmetic:
#: a reader searching "AGENT" does not match "AGENT\u0099", and the character renders as an invisible
#: box on every page that shows it. Only strings that actually contain a C1 byte are touched, so
#: ordinary text (including CJK) passes through unchanged.
C1_FLOOR, C1_CEILING = "\x80", "\x9f"


def clean_text(value):
    if not value:
        return None
    text = str(value).strip()
    if not any(C1_FLOOR <= character <= C1_CEILING for character in text):
        return text or None
    try:
        return text.encode("latin-1", errors="ignore").decode("cp1252", errors="replace").strip() or None
    except (UnicodeError, LookupError):
        return text or None


def total_of(payload):
    return int((((payload or {}).get("meta") or {}).get("results") or {}).get("total") or 0)


def shape(row, year, fetched_at):
    """One PMA row, flattened. Nothing invented: a missing field stays missing."""
    openfda = row.get("openfda") or {}
    return {
        "pma_number": clean_text(row.get("pma_number")),
        "supplement_number": clean_text(row.get("supplement_number")),
        "applicant": clean_text(row.get("applicant")),
        "trade_name": clean_text(row.get("trade_name")),
        "generic_name": clean_text(row.get("generic_name")),
        "product_code": clean_text(row.get("product_code")),
        "decision_date": clean_text(row.get("decision_date")),
        "date_received": clean_text(row.get("date_received")),
        "decision_code": clean_text(row.get("decision_code")),
        "supplement_type": clean_text(row.get("supplement_type")),
        "supplement_reason": clean_text(row.get("supplement_reason")),
        "advisory_committee": clean_text(row.get("advisory_committee_description")),
        "city": clean_text(row.get("city")),
        "state": clean_text(row.get("state")),
        "device_class": (openfda.get("device_class") or [None])[0],
        "regulation_number": (openfda.get("regulation_number") or [None])[0],
        "year_shard": year,
        "source_url": "https://%s%s" % (HOST, shard_path(year, 0)),
        "source_field": "openFDA device/pma",
        "fetched_at": fetched_at,
    }


def done_years(path):
    """Years already finished, so a rerun resumes rather than refetching 57k rows."""
    seen = set()
    if not os.path.exists(path):
        return seen
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            try:
                seen.add(int(json.loads(line)["year_shard"]))
            except (ValueError, KeyError, TypeError):
                continue
    return seen


def main(argv):
    out_path, first_year, delay = "pma.jsonl", 1980, DEFAULT_DELAY
    for index, value in enumerate(argv):
        if value == "--out" and index + 1 < len(argv):
            out_path = argv[index + 1]
        elif value == "--from-year" and index + 1 < len(argv):
            first_year = int(argv[index + 1])
        elif value == "--delay" and index + 1 < len(argv):
            delay = float(argv[index + 1])

    finished = done_years(out_path)
    last_year = datetime.now(timezone.utc).year
    session = Session()
    written = pages = failures = 0
    started = time.time()
    skipped_years = []

    with open(out_path, "a", encoding="utf-8") as sink:
        for year in range(first_year, last_year + 1):
            if year in finished:
                skipped_years.append(year)
                continue
            skip = 0
            got = 0
            total = None
            while True:
                payload, reason = session.get(shard_path(year, skip))
                if payload is None:
                    failures += 1
                    print("  [fail] %d skip=%d %s" % (year, skip, reason), flush=True)
                    break
                pages += 1
                rows = rows_of(payload)
                if total is None:
                    total = total_of(payload)
                stamp = now()
                for row in rows:
                    sink.write(json.dumps(shape(row, year, stamp), ensure_ascii=False) + "\n")
                sink.flush()
                written += len(rows)
                got += len(rows)
                skip += len(rows)
                # Stop on a short page or when the year is exhausted. The 24,000 guard below is
                # belt-and-braces: a normal year is ~2,500 rows, so reaching it means the shard is
                # not what we think it is and the offset must not walk into the API's wall.
                if len(rows) < LIMIT or (total is not None and skip >= total):
                    break
                if skip >= 24_000:
                    print("  [cap] %d hit the 24,000 guard at %d rows" % (year, skip), flush=True)
                    break
                time.sleep(delay + random.random() * delay)
            if got:
                print("  %d: %d rows (total said %s)" % (year, got, total), flush=True)

    session.close()
    print(json.dumps({
        "written": written, "pages": pages, "failures": failures,
        "skipped_years": len(skipped_years),
        "seconds": round(time.time() - started, 1), "out": out_path,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
