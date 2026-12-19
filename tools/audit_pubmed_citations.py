#!/usr/bin/env python3
"""Audit every PubMed reference in the research library manifest against NCBI.

Why this exists
---------------
The 2026-12-19 pass proved that "the PMID exists" is not the same claim as
"the PMID is the paper the report cites".  19 of 103 linked PMIDs resolved to
*unrelated* papers (a MitraClip citation pointed at colon-cancer survivin, the
RADIANCE II trial at a lithium-battery paper).  Existence checks passed 102/102
while the citation was wrong.

This tool re-runs that audit end to end so the claim can be re-verified after a
repair instead of being asserted:

  1. every PubMed URL / ``PubMed <id> — ...`` title prefix in
     ``medradar/radar/library_data/manifest.json`` is collected;
  2. the number in the title prefix must equal the number in the URL
     (offline, no network needed);
  3. titles come from NCBI esummary in batches of 100;
  4. the manifest's own source title is compared with the NCBI title by token
     overlap, and anything under the threshold is printed for human review.

Verdicts
--------
``mislinked``   the NCBI title is known and shares **zero** distinctive words with
                the manifest title.  Measured 2026-12-19: all 19 mislinked PMIDs
                scored containment 0.00.  This is a hard failure.
``needs_review`` 0 < containment < threshold.  A short descriptive manifest title
                ("ULTIMATE randomized IVUS trial") scores 0.50 against the paper
                it really is, so this is printed for a human, not a failure.
``missing_in_ncbi``  the PMID does not resolve — a broken link, hard failure.
``title_url_number_mismatches``  the ``PubMed <id>`` prefix and the URL disagree;
                hard failure, detectable offline.

Exit codes: 0 no hard failure, 1 at least one hard failure (see above),
2 the audit itself could not run (network / NCBI error).

Output numbers are measured, never assumed.  ``--json`` prints a machine
readable report.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "medradar" / "radar" / "library_data" / "manifest.json"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"

PMID_URL = re.compile(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)")
PUBMED_TITLE_PREFIX = re.compile(r"^\s*PubMed\s+(\d+)\s+[—\-–]\s*")

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "by", "for", "from", "in", "into", "is",
    "of", "on", "or", "the", "to", "versus", "vs", "with", "without", "after",
    "before", "among", "during", "over", "under", "between", "its", "their",
}

TOKEN = re.compile(r"[a-z0-9]+")


def normalise_tokens(text: str) -> set[str]:
    words = TOKEN.findall(text.lower())
    return {w for w in words if w not in STOPWORDS and len(w) > 1}


def overlap(manifest_title: str, ncbi_title: str) -> tuple[float, float]:
    """Return (containment, jaccard) between the manifest and NCBI titles.

    ``containment`` is how much of the *manifest* title's vocabulary appears in
    the NCBI title — the metric the 2026-12-19 audit used.  Descriptive
    manifest titles ("SAPIEN 3 TAVR vs SAVR") score low without being wrong, so
    both numbers are printed and a human decides.
    """
    a = normalise_tokens(manifest_title)
    b = normalise_tokens(ncbi_title)
    if not a or not b:
        return 0.0, 0.0
    shared = len(a & b)
    return shared / len(a), shared / len(a | b)


def collect_references(manifest: dict) -> list[dict]:
    refs: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for report in manifest.get("reports", []):
        rid = report.get("id", "?")
        for source in report.get("sources", []):
            url = source.get("url") or ""
            sid = source.get("source_id") or ""
            title = source.get("title") or ""
            url_match = PMID_URL.search(url)
            prefix_match = PUBMED_TITLE_PREFIX.match(title)
            if not url_match and not prefix_match:
                continue
            pmid = url_match.group(1) if url_match else prefix_match.group(1)
            key = (rid, pmid)
            if key in seen:
                continue
            seen.add(key)
            refs.append({
                "report": rid,
                "source_id": sid,
                "pmid": pmid,
                "url_pmid": url_match.group(1) if url_match else None,
                "title_pmid": prefix_match.group(1) if prefix_match else None,
                "manifest_title": PUBMED_TITLE_PREFIX.sub("", title).strip(),
                "raw_title": title,
            })
    return refs


def fetch_summaries(pmids: list[str], timeout: float, pause: float) -> dict[str, dict]:
    summaries: dict[str, dict] = {}
    for start in range(0, len(pmids), 100):
        chunk = pmids[start:start + 100]
        query = urllib.parse.urlencode({
            "db": "pubmed", "id": ",".join(chunk), "retmode": "json",
        })
        request = urllib.request.Request(
            f"{EUTILS}?{query}",
            headers={"User-Agent": "MedRadar-citation-audit/1.0 (research library QA)"},
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        result = payload.get("result", {})
        for pmid in chunk:
            record = result.get(pmid)
            if isinstance(record, dict) and record.get("error"):
                summaries[pmid] = {"error": str(record["error"])}
            elif isinstance(record, dict):
                summaries[pmid] = record
            else:
                summaries[pmid] = {"error": "absent from esummary response"}
        if start + 100 < len(pmids):
            time.sleep(pause)
    return summaries


def audit(manifest_path: Path, threshold: float, timeout: float,
          pause: float, offline: bool) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    refs = collect_references(manifest)

    mismatched_ids = [
        ref for ref in refs
        if ref["url_pmid"] and ref["title_pmid"] and ref["url_pmid"] != ref["title_pmid"]
    ]

    pmids = sorted({ref["pmid"] for ref in refs})
    summaries: dict[str, dict] = {}
    if not offline:
        summaries = fetch_summaries(pmids, timeout=timeout, pause=pause)

    results = []
    for ref in refs:
        record = summaries.get(ref["pmid"], {})
        if offline:
            ncbi_title = ""
            year = ""
            ncbi_error = ""
        elif record.get("error"):
            ncbi_title = ""
            year = ""
            ncbi_error = record["error"]
        else:
            ncbi_title = record.get("title", "") or ""
            year = record.get("pubdate", "") or ""
            ncbi_error = ""
        containment, jaccard = (overlap(ref["manifest_title"], ncbi_title)
                                if ncbi_title else (0.0, 0.0))
        results.append({
            **ref,
            "ncbi_title": ncbi_title,
            "ncbi_pubdate": year,
            "ncbi_error": ncbi_error,
            "containment": round(containment, 3),
            "jaccard": round(jaccard, 3),
            # measured on 2026-12-19: all 19 mislinked PMIDs scored containment
            # 0.00 — not one distinctive word of the manifest title appeared in
            # the NCBI title.  Zero overlap is therefore a hard verdict, while a
            # low-but-non-zero overlap is only a question for a human (a short
            # descriptive title such as "ULTIMATE randomized IVUS trial" scores
            # 0.5 against the paper it really is).
            "mislinked": bool(not offline and ncbi_title and containment == 0.0),
            "needs_review": bool(ncbi_error) or (
                not offline and ncbi_title and 0.0 < containment < threshold
            ),
        })

    return {
        "manifest": str(manifest_path.relative_to(ROOT) if manifest_path.is_relative_to(ROOT)
                        else manifest_path),
        "references": len(refs),
        "unique_pmids": len(pmids),
        "offline": offline,
        "threshold": threshold,
        "title_url_number_mismatches": mismatched_ids,
        "missing_in_ncbi": [r["pmid"] for r in results if r["ncbi_error"]],
        "mislinked": [r for r in results if r["mislinked"]],
        "needs_review": [r for r in results if r["needs_review"]],
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--threshold", type=float, default=0.6,
                        help="manifest-title containment below which a row is flagged")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--pause", type=float, default=0.4,
                        help="seconds between esummary batches (NCBI: <=3 req/s)")
    parser.add_argument("--offline", action="store_true",
                        help="only check title-prefix vs URL numbers; no network")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        report = audit(args.manifest, args.threshold, args.timeout, args.pause, args.offline)
    except Exception as exc:  # network or manifest failure — not a citation verdict
        print(f"audit could not run: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"PubMed 引用审计 · {report['manifest']}")
        print(f"引用条目 {report['references']} · 唯一 PMID {report['unique_pmids']} · "
              f"阈值 {report['threshold']}" + (" · 离线" if report["offline"] else ""))
        if report["title_url_number_mismatches"]:
            print(f"\n标题前缀与 URL 的 PMID 不一致 {len(report['title_url_number_mismatches'])} 条：")
            for ref in report["title_url_number_mismatches"]:
                print(f"  {ref['report']} {ref['source_id']}: 标题前缀 {ref['title_pmid']} "
                      f"≠ URL {ref['url_pmid']}")
        if report["missing_in_ncbi"]:
            print(f"\nNCBI 查不到 {len(report['missing_in_ncbi'])} 条：")
            for pmid in report["missing_in_ncbi"]:
                print(f"  PMID {pmid}")
        hard = report["mislinked"]
        if report["offline"]:
            # The title comparison needs NCBI.  Printing "错链 0 条" here would be
            # a number this run never measured — the same shape of quiet lie the
            # 2026-12-19 audit was written to stop.  Say what was actually checked.
            print("\n错链：未判定（离线未取 NCBI 标题；本次只核对了标题前缀与 URL 的 "
                  "PMID 号码一致性）")
        else:
            print(f"\n错链 {len(hard)} 条（manifest 标题与 NCBI 标题**一个实词都不重合**，"
                  f"重合度 0.00）")
            for row in hard:
                print(f"\n  {row['report']} {row['source_id']} · PMID {row['pmid']}")
                print(f"    manifest: {row['manifest_title']}")
                print(f"    NCBI    : {row['ncbi_title']}")

            flagged = report["needs_review"]
            print(f"\n低重合待人工确认 {len(flagged)} 条（0 < 重合度 < {report['threshold']}；"
                  f"描述性短标题会落在这里，不是错链）")
            for row in flagged:
                print(f"\n  {row['report']} {row['source_id']} · PMID {row['pmid']} · "
                      f"重合 {row['containment']} / jaccard {row['jaccard']}")
                print(f"    manifest: {row['manifest_title']}")
                print(f"    NCBI    : {row['ncbi_title'] or row['ncbi_error']}")

    hard_failure = (report["title_url_number_mismatches"] or report["mislinked"]
                    or report["missing_in_ncbi"])
    return 1 if hard_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
