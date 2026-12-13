#!/usr/bin/env python3
"""PRODUCT DEFECT OFFENSIVE-001 / v5 acceptance for #576 proactive intelligence.

Offline replay covers source discovery, exact new-model identity, technical excerpts and admission.
--live performs a bounded real Getinge sitemap+article read. Live proves current source access, not
unsupervised scheduler delivery; production discovery/research/publication timestamps remain open.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]


def _offline() -> dict:
    command = [sys.executable, "-m", "pytest", "tests/test_getinge_official.py",
               "tests/test_radar_parsers.py", "--no-header"]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    return {"command": command, "exit_code": result.returncode,
            "summary": result.stdout.strip().splitlines()[-1], "passed": result.returncode == 0,
            "output_tail": "\n".join(result.stdout.splitlines()[-20:]) if result.returncode else ""}


def _live() -> dict:
    from medradar.radar.adapters.getinge import GetingeAdapter
    from medradar.radar.http import HostPolicy, PoliteFetcher
    from medradar.radar.records import Scope
    from medradar.radar.taxonomy import clear_cache, load_taxonomy

    class Ledger:
        def known_source_records(self, source):
            return {}

    clear_cache()
    fetcher = PoliteFetcher(
        user_agent="MedRadar/0.1 (+https://github.com/ChazY11/medradar; research)",
        policies={"www.getinge.com": HostPolicy(requests_per_second=0.25, timeout_seconds=120)},
        max_requests=3,
    )
    adapter = GetingeAdapter(load_taxonomy(), max_new_pages=2)
    try:
        page = adapter.fetch_page(
            SimpleNamespace(fetcher=fetcher, ledger=Ledger(), watermark=None), Scope("sitemap"), None)
        cardiosave = next((row for row in page.records if row.extra.get("product_hint") == "Cardiosave II"), None)
        values = {
            "records": len(page.records), "watermark": page.watermark, "note": page.note,
            "cardiosave_found": cardiosave is not None,
            "other_recent_announcement": any(row.extra.get("product_hint") != "Cardiosave II"
                                               for row in page.records),
        }
        if cardiosave:
            excerpt = cardiosave.payload["article_excerpt"]
            values.update({
                "published_at": cardiosave.published_at,
                "fluid_ingress": "fluid-ingress" in excerpt,
                "thermal_management": "thermal management" in excerpt,
                "future_availability": "mid-2027" in excerpt,
            })
        values["passed"] = (
            values["cardiosave_found"] and values["other_recent_announcement"]
            and values.get("fluid_ingress") and values.get("thermal_management")
            and values.get("future_availability")
        )
        return values
    except Exception as error:
        return {"passed": False, "error": f"{type(error).__name__}: {error}"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    values: dict[str, object] = {"version": "v5", "offline": _offline()}
    if args.live:
        values["live_source"] = _live()
    values["automatic_production_delivery_claimed"] = False
    values["passed"] = values["offline"]["passed"] and values.get("live_source", {}).get("passed", True)
    record = {
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        "command": [sys.executable, *sys.argv], "exit_code": 0 if values["passed"] else 1,
        "values": values,
    }
    runs = ROOT / "verifier" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    with (runs / "product-defect-offensive-v5.txt").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
