#!/usr/bin/env python3
"""Build the 510(k) lineage: which clearance claims which earlier clearance as its predicate.

Why this is here at all: clause (1) of the objective wants patent coverage, and the patent source refuses this host
(measured: google patents 503, PatentsView NXDOMAIN, EPO OPS needs a key). The 510(k) corpus is a substitute evidence
lane that needs no credential, and it carries something patents do not: **a regulatory claim of continuity**. A filing
that names K123456 as its predicate is asserting "this device is the same thing, with these changes". Chains of those
claims are the regulatory shape of a product line's iteration.

What this is not: a claim of ownership or of novelty. The predicate is the applicant's own assertion to the FDA; two
different companies can claim the same predicate, and a filing may name several. Every edge keeps the evidence that
produced it.

    python3 tools/k510_lineage.py                        # stats over the whole corpus
    python3 tools/k510_lineage.py --limit 2000 --json
    python3 tools/k510_lineage.py --write                # write data/radar/k510_lineage.json

Method, and why the section matters: a K number can appear anywhere in a summary (a performance table, a competitor
comparison). Only the `substantial_equivalence` section is where the applicant states equivalence, so the primary
extraction reads that section; a whole-document fallback is recorded with `method=mention` and a lower confidence so a
later round can measure whether it was worth keeping.
"""

from __future__ import annotations

import argparse
import glob
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

DEFAULT_CORPUS = "/srv/medradar/intel/corpus510k"
DEFAULT_OUT = "/srv/medradar/data/radar/k510_lineage.json"

K_PATTERN = re.compile(r"\bK(\d{6})\b")
#: Phrases that make it a predicate claim rather than a passing reference.
EQUIVALENCE_CUES = ("substantially equivalent", "substantial equivalence", "predicate device",
                    "predicate", "same as", "equivalent to")


def _load(path: str) -> dict | None:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def parents_for(record: dict) -> list[dict[str, str]]:
    """Every K number this filing claims, with the method that found it."""
    ident = str(record.get("identifier") or "").upper()
    sections = record.get("sections") or {}
    out: list[dict[str, str]] = []
    seen: set[str] = set()

    def add(knum: str, method: str, confidence: str) -> None:
        if knum == ident or knum in seen:
            return
        seen.add(knum)
        out.append({"parent": knum, "method": method, "confidence": confidence})

    equivalence = str(sections.get("substantial_equivalence") or "")
    if equivalence:
        lowered = equivalence.lower()
        cued = any(cue in lowered for cue in EQUIVALENCE_CUES)
        for match in K_PATTERN.finditer(equivalence):
            add(f"K{match.group(1)}", "substantial_equivalence",
                "high" if cued else "medium")
    if not out:
        # Fallback only when the section is absent: a mention anywhere in the summary is weaker evidence, and it is
        # labelled as such rather than mixed in with the section-derived edges.
        whole = " ".join(str(value) for value in sections.values())
        for match in K_PATTERN.finditer(whole):
            add(f"K{match.group(1)}", "mention", "low")
    return out


def build(corpus: Path, *, limit: int = 0, progress=None) -> dict:
    files = sorted(glob.glob(str(corpus / "*.json")))
    edges: dict[str, list[dict[str, str]]] = {}
    scanned = readable = 0
    methods: Counter[str] = Counter()
    started = time.time()
    for path in files:
        scanned += 1
        if limit and readable >= limit:
            break
        record = _load(path)
        if not record or record.get("status") != "text":
            continue
        readable += 1
        parents = parents_for(record)
        if parents:
            edges[str(record.get("identifier") or "").upper()] = parents
            for item in parents:
                methods[item["method"]] += 1
        if progress and readable % 5000 == 0:
            progress(readable, len(edges))
    return {"edges": edges, "scanned": scanned, "readable": readable,
            "methods": dict(methods), "seconds": round(time.time() - started, 1)}


def stats(result: dict, corpus: Path) -> dict:
    edges: dict[str, list[dict[str, str]]] = result["edges"]
    known = {str(name).split("_")[-1].replace(".json", "").upper()
             for name in glob.glob(str(corpus / "*.json"))}
    total = sum(len(v) for v in edges.values())
    resolved = sum(1 for parents in edges.values() for item in parents if item["parent"] in known)
    # Chain depth: how far back a single clearance's lineage reaches inside this corpus.
    depth_cache: dict[str, int] = {}

    def depth(node: str, seen: frozenset[str] = frozenset()) -> int:
        if node in depth_cache:
            return depth_cache[node]
        if node in seen or node not in edges:
            return 0
        best = 0
        for item in edges[node]:
            best = max(best, 1 + depth(item["parent"], seen | {node}))
        depth_cache[node] = best
        return best

    depths = Counter(depth(node) for node in list(edges)[:4000])
    multi = sum(1 for parents in edges.values() if len(parents) > 1)
    return {"filings_with_claims": len(edges), "edges": total,
            "edges_resolving_in_corpus": resolved,
            "resolution_percent": round(100.0 * resolved / total, 1) if total else 0.0,
            "filings_claiming_more_than_one": multi,
            "depth_histogram": dict(sorted(depths.items())),
            "methods": result["methods"], "readable": result["readable"],
            "scanned": result["scanned"], "seconds": result["seconds"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", default=DEFAULT_CORPUS)
    parser.add_argument("--limit", type=int, default=0, help="stop after N readable filings (0 = all)")
    parser.add_argument("--write", default="", nargs="?", const=DEFAULT_OUT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    corpus = Path(args.corpus)
    if not corpus.is_dir():
        print(f"  语料目录不存在: {corpus}", file=sys.stderr)
        return 2
    result = build(corpus, limit=args.limit,
                   progress=lambda done, found: print(f"    … {done} 份，{found} 条有声称", file=sys.stderr))
    summary = stats(result, corpus)
    if args.write:
        out = Path(args.write)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                   "stats": summary, "edges": result["edges"]},
                                  ensure_ascii=False), encoding="utf-8")
        print(f"  wrote {out}  ({out.stat().st_size / 1024:.0f} KB)")
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    print(f"  扫描 {summary['scanned']} 个文件，{summary['readable']} 份有正文（{summary['seconds']}s）")
    print(f"  {summary['filings_with_claims']} 份声称了前代器械 · {summary['edges']} 条边"
          f"（其中 {summary['edges_resolving_in_corpus']} 条能连到语料里的另一份，"
          f"{summary['resolution_percent']}%）")
    print(f"  声称多个前代的: {summary['filings_claiming_more_than_one']} 份")
    print(f"  按方法: {summary['methods']}")
    print(f"  血缘深度分布（前 4000 份）: {summary['depth_histogram']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
