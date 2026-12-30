#!/usr/bin/env python3
"""Pre-register a blind sample of Phase III event-party attributions.

This tool does not grade attribution.  It freezes the sampling design and
separates what an independent reviewer may see (source context and the raw
party mention) from what the system predicted (canonical name/identifier and
resolution method).  Accuracy remains unevaluated until an independent
reviewer fills the blind worksheet from documentary evidence.

The production database is opened with SQLite ``mode=ro``.  Outputs are three
new files in a caller-selected directory; existing artifacts are never
overwritten, so a failed or tuned sample cannot silently replace the
pre-registered one.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

SCHEMA = "medradar.phase3.event_attribution_blind_benchmark.v1"
BENCHMARK_VERSION = "event-attribution-blind-v1"
ROUND = 113
SEED = "medradar-phase3-round113-event-attribution-20261230"
PREFIX = "phase3_event_attribution_blind_v1_20261230"
CORE_N = 384
RISK_PER_STRATUM = 32

#: The broad party roles already used by the Phase III attribution coverage
#: census.  This is deliberately about event-party identity, not a claim that
#: every party is a commercial enterprise (government, universities and
#: research institutes can also appear).  The reviewer records organization
#: kind, so enterprise-specific accuracy can be reported separately later.
PRIMARY_ROLES = frozenset({
    "subject", "owner", "manufacturer", "applicant", "assignee",
    "supplier", "buyer", "acquirer", "target",
})

#: Empty manufacturer/application placeholders are abstentions, not attribution
#: decisions.  They are counted separately and never padded into the sample.
PLACEHOLDER_NAMES = frozenset({"（无厂商）", "（无申请人）", "(无厂商)", "(无申请人)"})

#: Enriched audit flags.  They are fixed before seeing the sample and never
#: change the probability sample or constitute labels of incorrectness.
HEADLINE_FRAGMENT_RE = re.compile(
    r"\b(?:announces?|launches?|receives?|expands?|partners?|collaboration|"
    r"partnership|acquires?|acquisition|appoints?|unveils?|wins?)\b",
    re.IGNORECASE,
)
RISK_STRATA = {
    "R1_canonical_or_alias": "resolved_by=alias or a non-empty canonical identifier",
    "R2_news_or_ir_party": "source_id begins news_ or ir_ and role is a primary party",
    "R3_headline_fragment_pattern": "raw or resolved name contains a pre-registered corporate-action verb pattern",
}

#: Safe source-record anchors a blind reviewer may use to find the original
#: filing/record.  In particular, never expose company_key/matched_alias here:
#: those are prediction-side fields and would unblind alias cases.
OFFICIAL_KEY_WHITELIST = (
    "k_number", "pma_number", "supplement_number", "recall_number",
    "recall_event_number", "mdr_report_key", "patent_id", "accession",
    "project_num", "announcement_id", "stock_code", "sec_code", "news_id",
    "pathway", "decision_code", "product_code",
)


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json_value(text: Any, default: Any) -> Any:
    if not text:
        return default
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return default


def _clean(value: Any, limit: int = 2000) -> str:
    return str(value or "").strip()[:limit]


def _connect_readonly(db: Path) -> sqlite3.Connection:
    if not db.is_file():
        raise FileNotFoundError(db)
    return sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=30)


def build_frame(connection: sqlite3.Connection) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return all named primary-party occurrences plus aggregate exclusions."""
    rows = connection.execute(
        "SELECT event_id,source_id,event_type,title,summary,event_date,source_published_at,"
        "entities_json,evidence_json,extra_json FROM intel_event ORDER BY event_id"
    ).fetchall()
    frame: list[dict[str, Any]] = []
    events_with_occurrence: set[str] = set()
    excluded_nonprimary = 0
    excluded_missing = Counter()
    malformed = 0
    for row in rows:
        (event_id, source_id, event_type, title, summary, event_date,
         source_published_at, entities_json, evidence_json, extra_json) = row
        try:
            entities = json.loads(entities_json or "[]")
        except (TypeError, ValueError):
            entities = None
        if not isinstance(entities, list):
            malformed += 1
            continue
        evidence_raw = _json_value(evidence_json, [])
        evidence = []
        if isinstance(evidence_raw, list):
            for item in evidence_raw[:5]:
                if not isinstance(item, dict):
                    continue
                evidence.append({
                    "url": _clean(item.get("url"), 1000),
                    "quote": _clean(item.get("quote"), 1200),
                    "location": _clean(item.get("location"), 300),
                    "source_type": _clean(item.get("source_type"), 100),
                    "published_at": _clean(item.get("published_at"), 100),
                })
        extra = _json_value(extra_json, {})
        anchors = {}
        if isinstance(extra, dict):
            for key in OFFICIAL_KEY_WHITELIST:
                value = extra.get(key)
                if isinstance(value, (str, int, float, bool)) and str(value).strip():
                    anchors[key] = value
        for entity_index, entity in enumerate(entities):
            if not isinstance(entity, dict):
                continue
            role = _clean(entity.get("role"), 80).lower()
            if role not in PRIMARY_ROLES:
                excluded_nonprimary += 1
                continue
            raw = _clean(entity.get("raw"), 500)
            name = _clean(entity.get("name"), 500)
            if not raw or not name or raw in PLACEHOLDER_NAMES or name in PLACEHOLDER_NAMES:
                excluded_missing[str(source_id or "MISSING")] += 1
                continue
            occurrence_key = f"{event_id}#{entity_index}"
            frame.append({
                "occurrence_key": occurrence_key,
                "event_id": str(event_id),
                "entity_index": entity_index,
                "source_id": str(source_id or "MISSING"),
                "event_type": str(event_type or ""),
                "role": role,
                "raw": raw,
                "prediction": {
                    "name": name,
                    "identifier": _clean(entity.get("identifier"), 200) or None,
                    "resolved_by": _clean(entity.get("resolved_by"), 80) or None,
                },
                "source_context": {
                    "title": _clean(title, 500),
                    "summary": _clean(summary, 1600),
                    "event_date": _clean(event_date, 80) or None,
                    "source_published_at": _clean(source_published_at, 80) or None,
                    "evidence": evidence,
                    "official_record_keys": anchors,
                },
            })
            events_with_occurrence.add(str(event_id))
    aggregates = {
        "events_total": len(rows),
        "events_with_named_primary_party": len(events_with_occurrence),
        "named_primary_party_occurrences": len(frame),
        "excluded_nonprimary_role_occurrences": excluded_nonprimary,
        "excluded_missing_or_placeholder_primary_occurrences": sum(excluded_missing.values()),
        "excluded_missing_by_source": dict(sorted(excluded_missing.items())),
        "malformed_entities_json_rows": malformed,
        "by_source": dict(sorted(Counter(item["source_id"] for item in frame).items())),
        "by_role": dict(sorted(Counter(item["role"] for item in frame).items())),
        "by_resolved_by": dict(sorted(Counter(str(item["prediction"]["resolved_by"]) for item in frame).items())),
        "occurrences_with_canonical_identifier": sum(bool(item["prediction"]["identifier"]) for item in frame),
    }
    return frame, aggregates


def _case_id(occurrence_key: str) -> str:
    material = f"{BENCHMARK_VERSION}|{SEED}|{occurrence_key}".encode("utf-8")
    return "ea_" + _sha256_bytes(material)[:20]


def _rank_key(namespace: str, occurrence_key: str) -> tuple[str, str]:
    material = f"{SEED}|{namespace}|{occurrence_key}".encode("utf-8")
    return _sha256_bytes(material), occurrence_key


def _take(items: Iterable[dict[str, Any]], namespace: str, limit: int,
          exclude: set[str] | None = None) -> list[dict[str, Any]]:
    excluded = exclude or set()
    eligible = [item for item in items if item["occurrence_key"] not in excluded]
    return sorted(eligible, key=lambda item: _rank_key(namespace, item["occurrence_key"]))[:limit]


def _headline_pattern(item: dict[str, Any]) -> bool:
    return bool(HEADLINE_FRAGMENT_RE.search(item["raw"]) or
                HEADLINE_FRAGMENT_RE.search(item["prediction"]["name"]))


def _risk_tags(item: dict[str, Any]) -> list[str]:
    tags = []
    prediction = item["prediction"]
    if prediction["resolved_by"] == "alias" or prediction["identifier"]:
        tags.append("R1_canonical_or_alias")
    if item["source_id"].startswith("news_") or item["source_id"].startswith("ir_"):
        tags.append("R2_news_or_ir_party")
    if _headline_pattern(item):
        tags.append("R3_headline_fragment_pattern")
    return tags


def _blind_case(item: dict[str, Any]) -> dict[str, Any]:
    # Prediction.name / identifier / resolved_by are intentionally absent.
    return {
        "case_id": _case_id(item["occurrence_key"]),
        "source_id": item["source_id"],
        "event_type": item["event_type"],
        "role": item["role"],
        "raw_party_mention": item["raw"],
        "source_context": item["source_context"],
        "review": {
            "status": "unreviewed",
            "organization_kind": "",
            "reference_label": "",
            "group_or_parent_label": "",
            "reviewer_id": "",
            "reviewed_at": "",
            "evidence_urls": [],
            "notes": "",
        },
    }


def draw_sample(frame: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    core = _take(frame, "core_probability", CORE_N)
    core_keys = {item["occurrence_key"] for item in core}
    risk_sets: list[tuple[str, list[dict[str, Any]]]] = [
        ("R1_canonical_or_alias", [item for item in frame if "R1_canonical_or_alias" in _risk_tags(item)]),
        ("R2_news_or_ir_party", [item for item in frame if "R2_news_or_ir_party" in _risk_tags(item)]),
        ("R3_headline_fragment_pattern", [item for item in frame if "R3_headline_fragment_pattern" in _risk_tags(item)]),
    ]
    risk_by_key: dict[str, dict[str, Any]] = {}
    for name, candidates in risk_sets:
        for item in _take(candidates, name, RISK_PER_STRATUM, core_keys):
            risk_by_key.setdefault(item["occurrence_key"], item)

    blind = [_blind_case(item) for item in core]
    sealed = [{
        "case_id": _case_id(item["occurrence_key"]),
        "sample_group": "core_probability",
        "prediction": item["prediction"],
        "risk_tags": _risk_tags(item),
    } for item in core]
    for item in risk_by_key.values():
        blind.append(_blind_case(item))
        sealed.append({
            "case_id": _case_id(item["occurrence_key"]),
            "sample_group": "risk_enriched",
            "prediction": item["prediction"],
            "risk_tags": _risk_tags(item),
        })
    blind.sort(key=lambda item: item["case_id"])
    sealed.sort(key=lambda item: item["case_id"])
    return blind, sealed


def generate(db: Path, out_dir: Path) -> dict[str, Any]:
    db = Path(db)
    out_dir = Path(out_dir)
    paths = {
        "manifest": out_dir / f"{PREFIX}_manifest.json",
        "blind_cases": out_dir / f"{PREFIX}_blind_cases.json",
        "sealed_predictions": out_dir / f"{PREFIX}_sealed_predictions.json",
    }
    existing = [str(path) for path in paths.values() if path.exists()]
    if existing:
        raise FileExistsError("refusing to overwrite pre-registered artifact(s): " + ", ".join(existing))
    connection = _connect_readonly(db)
    try:
        frame, aggregates = build_frame(connection)
    finally:
        connection.close()
    if len(frame) < CORE_N:
        raise ValueError(f"frame has {len(frame)} occurrences; fewer than CORE_N={CORE_N}")
    blind, sealed = draw_sample(frame)
    if len({item["case_id"] for item in blind}) != len(blind):
        raise AssertionError("case_id collision")
    if {item["case_id"] for item in blind} != {item["case_id"] for item in sealed}:
        raise AssertionError("blind and sealed case ids differ")

    out_dir.mkdir(parents=True, exist_ok=True)
    blind_payload = {
        "schema": SCHEMA,
        "artifact": "blind_cases",
        "benchmark_version": BENCHMARK_VERSION,
        "round": ROUND,
        "instruction": "Do not open sealed_predictions while labelling. Fill each review object independently from the cited source record and documentary evidence.",
        "cases": blind,
    }
    sealed_payload = {
        "schema": SCHEMA,
        "artifact": "sealed_predictions",
        "benchmark_version": BENCHMARK_VERSION,
        "round": ROUND,
        "instruction": "Open only after blind worksheet has been completed and its hash recorded.",
        "predictions": sealed,
    }
    for key, payload in (("blind_cases", blind_payload), ("sealed_predictions", sealed_payload)):
        with paths[key].open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")

    frame_digest = _sha256_bytes(b"\n".join(_canonical_bytes(item) for item in frame))
    risk_counts = {name: sum(name in _risk_tags(item) for item in frame) for name in RISK_STRATA}
    manifest = {
        "schema": SCHEMA,
        "benchmark_version": BENCHMARK_VERSION,
        "round": ROUND,
        "created_at_utc": _utc_now(),
        "status": "PREREGISTERED_UNSCORED",
        "question": "What is the correctness of MedRadar Phase III event-party attribution across named primary-role occurrences?",
        "db_access": {"file": db.name, "sqlite_mode": "ro", "production_written": False},
        "design": {
            "seed": SEED,
            "core_probability_n": CORE_N,
            "risk_per_stratum_n": RISK_PER_STRATUM,
            "primary_roles": sorted(PRIMARY_ROLES),
            "placeholder_names": sorted(PLACEHOLDER_NAMES),
            "headline_fragment_pattern": HEADLINE_FRAGMENT_RE.pattern,
            "risk_strata": RISK_STRATA,
            "selection": "SHA-256 rank of seed|namespace|occurrence_key; ascending; no replacement",
            "core_design": "uniform simple random sample of all named primary-party occurrences",
            "risk_design": "separate enriched audit sets, disjoint from core; never pooled into the core estimate",
            "case_id": "ea_ + first 20 hex chars of SHA-256(version|seed|occurrence_key)",
        },
        "frame": {**aggregates, "frame_sha256": frame_digest, "risk_flag_counts": risk_counts},
        "sample": {
            "core_probability": CORE_N,
            "risk_unique_total": sum(item["sample_group"] == "risk_enriched" for item in sealed),
            "total_unique_cases": len(blind),
            "by_group": dict(Counter(item["sample_group"] for item in sealed)),
            "risk_by_stratum_selected": dict(Counter(tag for item in sealed if item["sample_group"] == "risk_enriched" for tag in item["risk_tags"])),
        },
        "artifacts": {
            "blind_cases_file": paths["blind_cases"].name,
            "blind_cases_sha256": _sha256_file(paths["blind_cases"]),
            "sealed_predictions_file": paths["sealed_predictions"].name,
            "sealed_predictions_sha256": _sha256_file(paths["sealed_predictions"]),
        },
        "gate_conclusion": {
            "enterprise_attribution_ge_99pct": "NOT_EVALUATED",
            "reason": "No independent reviews have been entered. This artifact freezes the blind sample; it is not an accuracy result.",
            "next": "An independent reviewer completes blind_cases from cited source records without seeing sealed_predictions; hash and timestamp the completed worksheet; only then unseal and score under a separately pre-registered rule.",
        },
    }
    with paths["manifest"].open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path, help="radar.db opened with SQLite mode=ro")
    parser.add_argument("--out-dir", required=True, type=Path, help="new directory for the three pre-registration artifacts")
    args = parser.parse_args(argv)
    manifest = generate(args.db, args.out_dir)
    print(json.dumps({
        "status": manifest["status"],
        "occurrences": manifest["frame"]["named_primary_party_occurrences"],
        "cases": manifest["sample"]["total_unique_cases"],
        "blind_sha256": manifest["artifacts"]["blind_cases_sha256"],
        "gate": manifest["gate_conclusion"]["enterprise_attribution_ge_99pct"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
