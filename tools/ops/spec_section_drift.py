#!/usr/bin/env python3
"""Read-only lineage audit: stored sidecar sections vs the sections the device page actually uses.

Why this exists (measured 2026-12-31): frozen/direct readers of `510k_summary_<K>.json` consume its stored
`sections`, while `device_view.summarise_document()` re-decodes and re-splits the raw `.txt` when the stored
`sections_parser_version` is older than `documents.SECTION_PARSER_VERSION`. Of 175 real reports, 172 stored no
parser version and 52 produced different spec counts between the two paths. One stored snapshot published 11
values for K260769 while the refreshed page already published none; K260302 was 33 stored vs 35 refreshed.

This instrument never writes the corpus, SQLite, sidecars or page. It reports both paths side by side so a
replay cannot silently call stale stored sections "live production".

    python tools/ops/spec_section_drift.py --corpus /srv/medradar/intel/corpus510k \
        --ids K260302,K260769,K262765
    python tools/ops/spec_section_drift.py --corpus ... --ids-file ids.txt --json-out /tmp/drift.json
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys


COUNT_KEYS = (
    "count",
    "rejected_implausible",
    "excluded_statistics_boilerplate",
    "excluded_unreadable",
)
SCHEMA = "medradar.spec_section_drift.v1"


def _counts(result: dict) -> dict[str, int]:
    return {key: int(result.get(key) or 0) for key in COUNT_KEYS}


def _sections(mapping: object) -> dict[str, str]:
    if not isinstance(mapping, dict):
        return {}
    return {str(key): str(value) for key, value in mapping.items()}


def compare_document(corpus_root: str | Path, identifier: str) -> dict:
    """Compare one stored sidecar with what the page's own summary path selects."""
    from medradar.radar import device_view, documents, specs

    root = Path(corpus_root)
    ident = str(identifier).strip().upper()
    path = root / f"510k_summary_{ident}.json"
    if not path.is_file():
        return {"identifier": ident, "missing": True}
    payload = json.loads(path.read_text(encoding="utf-8"))
    stored = _sections(payload.get("sections"))
    stored_counts = _counts(specs.specs_from_sections(ident, stored).to_dict())
    summary = device_view.summarise_document(root, ident)
    effective = _sections(getattr(summary, "sections", None))
    effective_counts = _counts(specs.specs_from_sections(ident, effective).to_dict())
    return {
        "identifier": ident,
        "missing": False,
        "stored_parser_version": payload.get("sections_parser_version"),
        "current_parser_version": int(documents.SECTION_PARSER_VERSION),
        "stored_status": payload.get("status"),
        "effective_status": getattr(summary, "status", None),
        "effective_gap": getattr(summary, "gap", None),
        "stored_sections": sorted(stored),
        "effective_sections": sorted(effective),
        "stored_section_lengths": {key: len(value) for key, value in stored.items()},
        "effective_section_lengths": {key: len(value) for key, value in effective.items()},
        "stored": stored_counts,
        "effective": effective_counts,
        "changed": stored_counts != effective_counts,
    }


def audit_corpus(corpus_root: str | Path, identifiers: list[str] | None = None) -> dict:
    """Aggregate the two extraction paths without modifying any input."""
    root = Path(corpus_root)
    if identifiers is None:
        ids = sorted(path.stem.replace("510k_summary_", "") for path in root.glob("510k_summary_*.json"))
    else:
        ids = sorted({str(item).strip().upper() for item in identifiers if str(item).strip()})
    rows = [compare_document(root, ident) for ident in ids]
    found = [row for row in rows if not row["missing"]]
    stored_totals = {key: sum(row["stored"][key] for row in found) for key in COUNT_KEYS}
    effective_totals = {key: sum(row["effective"][key] for row in found) for key in COUNT_KEYS}
    versions = Counter(str(row["stored_parser_version"]) for row in found)
    changed = [row for row in found if row["changed"]]
    return {
        "schema": SCHEMA,
        "corpus": str(root),
        "requested_documents": len(ids),
        "documents_scanned": len(found),
        "missing_documents": [row["identifier"] for row in rows if row["missing"]],
        "stored_parser_versions": dict(sorted(versions.items())),
        "totals": {"stored": stored_totals, "effective": effective_totals},
        "deltas_effective_minus_stored": {
            key: effective_totals[key] - stored_totals[key] for key in COUNT_KEYS
        },
        "changed_document_count": len(changed),
        "unchanged_document_count": len(found) - len(changed),
        "changed_documents": changed,
    }


def _identifiers(args: argparse.Namespace) -> list[str] | None:
    selected: list[str] = []
    for chunk in args.ids or []:
        selected.extend(part for part in chunk.replace(",", " ").split() if part)
    if args.ids_file:
        text = Path(args.ids_file).read_text(encoding="utf-8")
        selected.extend(part for part in text.replace(",", " ").split() if part)
    return selected or None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", default="/srv/medradar/intel/corpus510k")
    parser.add_argument("--ids", action="append", help="K numbers, comma/space separated; repeatable")
    parser.add_argument("--ids-file", help="whitespace/comma separated K numbers")
    parser.add_argument("--json-out", help="optional report path; audit itself is read-only")
    args = parser.parse_args(argv)
    report = audit_corpus(args.corpus, _identifiers(args))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(
        f"spec section drift: scanned {report['documents_scanned']} documents, "
        f"{report['changed_document_count']} changed, "
        f"{len(report['missing_documents'])} missing"
    )
    for key in COUNT_KEYS:
        print(
            f"  {key}: stored={report['totals']['stored'][key]} "
            f"effective={report['totals']['effective'][key]} "
            f"delta={report['deltas_effective_minus_stored'][key]:+d}"
        )
    print(f"  stored parser versions: {report['stored_parser_versions']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
