#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect the people a trial names, so the graph can carry a `person` node.

Why this exists
---------------
`trial` in the reference store holds nct_id, sponsor, title, status, phase, interventions and
countries - and no people at all. So "expert - product - company" cannot be drawn: there is
nobody to connect. ClinicalTrials.gov v2 publishes ``overallOfficials`` for each study
(``name``, ``affiliation``, ``role``), which is exactly the missing edge, and it is a *field in
the record*, not an inference: the claim is "this person is recorded as STUDY_DIRECTOR of
NCT01473134", never "this person recommends this product".

Output: one JSON object per line, one line per (trial, official) pair, carrying the url the line
came from so any row can be re-fetched and checked. Trials with no officials produce no line -
absence is the caller's business, and this file does not invent a row to say so.

Written for Python 3.6 (TencentOS 3.3 ships 3.6.8). Standard library only.

    python3 collect_officials.py --ids nct_ids.txt --out officials.jsonl --limit 20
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

HOST = "clinicaltrials.gov"
API = "https://%s/api/v2/studies/" % HOST
FIELDS = ",".join([
    "protocolSection.identificationModule",
    "protocolSection.sponsorCollaboratorsModule",
    "protocolSection.armsInterventionsModule",
    "protocolSection.contactsLocationsModule",
])
USER_AGENT = "medradar/1 (trial officials collection; contact via medradar.icu)"


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Session(object):
    """One kept-alive HTTPS connection.

    Measured on this host 2026-12-05: a fresh request costs dns 0.001 s, connect 0.2 s and
    **tls 0.55-0.87 s** - the handshake was three quarters of the wall clock, and it was paid
    once per trial. Reusing the connection removes it; the per-request cost drops to the
    transfer time. That is the difference between a 3-hour collection and a 15-minute one.
    """

    def __init__(self, timeout=25.0):
        self.timeout = timeout
        self.connection = None

    def _connection(self):
        if self.connection is None:
            self.connection = http.client.HTTPSConnection(HOST, timeout=self.timeout)
        return self.connection

    def close(self):
        if self.connection is not None:
            try:
                self.connection.close()
            except (OSError, http.client.HTTPException):
                pass
            self.connection = None

    def get(self, nct_id, attempts=3):
        """Return (parsed, None) or (None, reason). Transport errors reconnect; 404 does not retry."""
        path = "/api/v2/studies/%s?fields=%s" % (
            urllib.parse.quote(nct_id), urllib.parse.quote(FIELDS, safe=","))
        last = "unknown"
        for attempt in range(attempts):
            try:
                connection = self._connection()
                connection.request("GET", path,
                                   headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
                response = connection.getresponse()
                body = response.read()
                if response.status == 200:
                    return json.loads(body.decode("utf-8")), None
                # A reuse-after-close often shows up as a 4xx on the first try; reconnect either way.
                self.close()
                if response.status == 404:
                    return None, "not found"
                last = "HTTP %s" % response.status
                time.sleep(1.2 * (attempt + 1) + random.random() * 0.5)
            except (http.client.HTTPException, OSError, ValueError) as problem:
                self.close()
                last = str(problem)
                time.sleep(0.7 * (attempt + 1) + random.random() * 0.3)
        return None, last


def rows_for(nct_id, study):
    """Flatten one study into (trial, official) rows. No officials means no rows."""
    section = (study or {}).get("protocolSection") or {}
    ident = section.get("identificationModule") or {}
    sponsor = section.get("sponsorCollaboratorsModule") or {}
    arms = section.get("armsInterventionsModule") or {}
    contact = section.get("contactsLocationsModule") or {}

    officials = contact.get("overallOfficials") or []
    if not officials:
        return []

    lead = (sponsor.get("leadSponsor") or {}).get("name")
    collaborators = [entry.get("name") for entry in (sponsor.get("collaborators") or [])
                     if entry.get("name")]
    interventions = [entry.get("name") for entry in (arms.get("interventions") or [])
                     if entry.get("name")]
    title = ident.get("briefTitle")
    fetched = now()
    source_url = "%s%s" % (API, nct_id)

    rows = []
    for official in officials:
        name = (official.get("name") or "").strip()
        if not name:
            continue
        rows.append({
            "nct_id": nct_id,
            "person": name,
            "affiliation": (official.get("affiliation") or "").strip() or None,
            "role": (official.get("role") or "").strip() or None,
            "lead_sponsor": lead,
            "collaborators": collaborators,
            "interventions": interventions,
            "title": title,
            "source_url": source_url,
            "source_field": "protocolSection.contactsLocationsModule.overallOfficials",
            "fetched_at": fetched,
        })
    return rows


def already_done(path):
    """nct ids already in the output, so a rerun resumes instead of refetching."""
    done = set()
    if not os.path.exists(path):
        return done
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            try:
                done.add(json.loads(line)["nct_id"])
            except (ValueError, KeyError):
                continue
    return done


def main(argv):
    ids_path, out_path, limit, delay = None, "officials.jsonl", 0, 0.25
    for index, value in enumerate(argv):
        if value == "--ids" and index + 1 < len(argv):
            ids_path = argv[index + 1]
        elif value == "--out" and index + 1 < len(argv):
            out_path = argv[index + 1]
        elif value == "--limit" and index + 1 < len(argv):
            limit = int(argv[index + 1])
        elif value == "--delay" and index + 1 < len(argv):
            delay = float(argv[index + 1])
    if not ids_path:
        print("usage: collect_officials.py --ids nct_ids.txt [--out officials.jsonl] "
              "[--limit N] [--delay 0.25]", file=sys.stderr)
        return 2

    with open(ids_path, encoding="utf-8") as handle:
        ids = [line.strip() for line in handle if line.strip()]
    done = already_done(out_path)
    pending = [n for n in ids if n not in done]
    if limit:
        pending = pending[:limit]

    print("ids=%d done=%d pending=%d" % (len(ids), len(done), len(pending)), flush=True)
    written = empty = failed = 0
    started = time.time()
    session = Session()
    with open(out_path, "a", encoding="utf-8") as sink:
        for position, nct_id in enumerate(pending, 1):
            study, reason = session.get(nct_id)
            if study is None:
                failed += 1
                print("  [fail] %s %s" % (nct_id, reason), flush=True)
            else:
                rows = rows_for(nct_id, study)
                if not rows:
                    empty += 1
                for row in rows:
                    sink.write(json.dumps(row, ensure_ascii=False) + "\n")
                sink.flush()
                written += len(rows)
            if position % 50 == 0:
                rate = position / max(time.time() - started, 0.001)
                print("  %d/%d  rows=%d empty=%d failed=%d  %.1f req/s"
                      % (position, len(pending), written, empty, failed, rate), flush=True)
            time.sleep(delay + random.random() * delay)

    print(json.dumps({
        "ids": len(ids), "processed": len(pending), "rows": written,
        "trials_without_officials": empty, "failed": failed,
        "seconds": round(time.time() - started, 1), "out": out_path,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
