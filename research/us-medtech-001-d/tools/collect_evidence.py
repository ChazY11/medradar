#!/usr/bin/env python3
"""Collect read-only, reproducible evidence snapshots from MedRadar production.

No production writes, refresh jobs, authentication attempts or database access.
Requires requests and beautifulsoup4. Output is evidence about what the site
exposed at access time, not a claim that a missing record does not exist.
"""
from __future__ import annotations
import argparse, json, re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

BASE = "https://medradar.icu"
DEFAULT_QUERIES = [
    "Voluson", "LOGIQ", "SIGNA", "Revolution CT", "Butterfly", "Hologic",
    "Selenia", "Alinity", "Abbott", "Beckman Coulter", "Thermo Fisher",
    "GE HealthCare", "photon counting", "tomosynthesis",
]

def clean(node):
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)) if node else ""

def fetch(session, url):
    response = session.get(url, timeout=45)
    response.raise_for_status()
    return response

def collect(output: Path, queries=DEFAULT_QUERIES):
    session = requests.Session()
    session.headers["User-Agent"] = "MedRadar-Research-001D/1.0 (read-only evidence audit)"
    snapshot = {"schema":"medradar.production-evidence-snapshot.v1",
                "accessed_at":datetime.now(timezone.utc).isoformat(),
                "base_url":BASE, "queries":[], "records":[], "gaps":[]}
    subjects = set()
    for term in queries:
        url = f"{BASE}/research"
        try:
            response = session.get(url, params={"q":term,"kind":"device"}, timeout=45)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            rows = []
            for row in soup.select(".research-index-row"):
                link = row.select_one("a.research-index-title")
                if not link:
                    continue
                subject = clean(link.select_one("code")) or link.get("href","").rsplit("/",1)[-1]
                item = {"subject":subject, "url":urljoin(BASE,link.get("href","")),
                        "text":clean(row)}
                rows.append(item)
                subjects.add(subject)
            snapshot["queries"].append({"term":term,"url":response.url,"status":response.status_code,
                                        "hit_count":len(rows),"hits":rows})
            if not rows:
                snapshot["gaps"].append({"query":term,"kind":"no_device_research_hit",
                                         "meaning":"当前生产研究索引未命中；不等于 FDA 或外部来源没有记录"})
        except Exception as exc:
            snapshot["queries"].append({"term":term,"url":url,"error":f"{type(exc).__name__}: {exc}"})
            snapshot["gaps"].append({"query":term,"kind":"query_failed","meaning":str(exc)})
    for subject in sorted(subjects):
        url = f"{BASE}/research/{subject}"
        try:
            response = fetch(session, url)
            soup = BeautifulSoup(response.text, "html.parser")
            main = soup.select_one("main") or soup
            links = [{"text":clean(a),"url":urljoin(BASE,a.get("href"))}
                     for a in main.select("a[href]")]
            snapshot["records"].append({"subject":subject,"url":url,"http_status":response.status_code,
                                        "text":clean(main),"links":links})
        except Exception as exc:
            snapshot["gaps"].append({"subject":subject,"kind":"record_fetch_failed","meaning":str(exc)})
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    return snapshot

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--query", action="append", dest="queries")
    args = parser.parse_args()
    data = collect(args.output, args.queries or DEFAULT_QUERIES)
    print(json.dumps({"queries":len(data["queries"]),"records":len(data["records"]),
                      "gaps":len(data["gaps"]),"output":str(args.output)},ensure_ascii=False))
if __name__ == "__main__":
    main()
