#!/usr/bin/env python3
"""Validate independent blind reviews and score the preregistered Phase III sample.

The scorer is read-only. It verifies the original blind worksheet and sealed
predictions against the manifest hashes, requires the reviewed copy to keep
every non-review field byte-for-byte equivalent, and rejects duplicate/missing
cases. It never edits labels, predictions or production data.

The decision policy is fixed here before any real labels exist:

* The uniform 384-case core is the only population used for the overall
  estimate. Risk-enriched cases are reported separately and never pooled in.
* A completed ``enterprise`` case is correct when the system prediction
  (canonical identifier or resolved name) matches either the reviewer's named
  legal/trade entity or its documented group/parent label after canonical
  normalization.
* ``public_or_academic_organization`` is reported as named-organization
  accuracy but is outside the commercial-enterprise target denominator.
* ``individual_or_nonorganization`` is a false positive for the
  commercial-enterprise target because the event store predicted it as a
  primary organization party.
* Ambiguous/insufficient evidence, unreviewed and out-of-scope cases are
  reported separately and never counted correct.
* The >=99% gate passes only when every core case is reviewed, none is
  undecidable, the point estimate is >=0.99, and the 95% Wilson lower bound is
  also >=0.99. More core cases would be required if the interval is too wide.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.intelligence.events.entity_alias import canonical  # noqa: E402

SCHEMA = "medradar.phase3.event_attribution_blind_score.v1"
TARGET_RATE = 0.99
Z_95 = 1.959963984540054
VALID_STATUSES = {"unreviewed", "complete", "abstain", "out_of_scope"}
ENTERPRISE_KINDS = {
    "enterprise", "public_or_academic_organization", "individual_or_nonorganization",
}
UNDECIDABLE_KINDS = {"ambiguous", "insufficient_evidence"}
IMMUTABLE_BLIND_FIELDS = ("case_id", "source_id", "event_type", "role", "raw_party_mention", "source_context")
DECISION_POLICY = (
    "Core uniform sample only. Completed enterprise cases are correct when canonical prediction "
    "identifier/name matches reviewer reference_label or documented group_or_parent_label. "
    "Public/academic organizations are reported separately outside the commercial-enterprise target. "
    "Individual/nonorganization is a false positive for the enterprise target. Ambiguous/insufficient, "
    "unreviewed and out-of-scope cases are never counted correct. Gate >=0.99 passes only if all core "
    "cases are reviewed, none undecidable, point estimate >=0.99 and 95% Wilson lower bound >=0.99."
)


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return payload


def wilson_interval(correct: int, total: int) -> tuple[float | None, float | None]:
    if total <= 0:
        return None, None
    if not 0 <= correct <= total:
        raise ValueError("correct must be between zero and total")
    p = correct / total
    z2 = Z_95 * Z_95
    denominator = 1 + z2 / total
    center = (p + z2 / (2 * total)) / denominator
    margin = Z_95 * math.sqrt((p * (1 - p) + z2 / (4 * total)) / total) / denominator
    return max(0.0, center - margin), min(1.0, center + margin)


def _identity_keys(*values: Any) -> set[str]:
    keys = set()
    for value in values:
        text = str(value or "").strip()
        if text:
            key = canonical(text)
            if key:
                keys.add(key)
    return keys


def _validate_review(case_id: str, review: Any) -> dict[str, Any]:
    if not isinstance(review, dict):
        raise ValueError(f"{case_id}: review must be an object")
    status = str(review.get("status") or "")
    if status not in VALID_STATUSES:
        raise ValueError(f"{case_id}: invalid review.status {status!r}")
    if status == "unreviewed":
        return {"status": status, "kind": "", "reference": "", "group": "", "correct": None, "bucket": "unreviewed"}
    reviewer = str(review.get("reviewer_id") or "").strip()
    reviewed_at = str(review.get("reviewed_at") or "").strip()
    if not reviewer or not reviewed_at:
        raise ValueError(f"{case_id}: reviewer_id and reviewed_at are required for {status}")
    if status == "out_of_scope":
        return {"status": status, "kind": "", "reference": "", "group": "", "correct": None, "bucket": "out_of_scope"}
    kind = str(review.get("organization_kind") or "").strip()
    if status == "abstain":
        if kind not in ("", *UNDECIDABLE_KINDS):
            raise ValueError(f"{case_id}: abstain organization_kind must be empty/ambiguous/insufficient_evidence")
        return {"status": status, "kind": kind or "insufficient_evidence", "reference": "", "group": "", "correct": None, "bucket": "undecidable"}
    # complete
    if kind in UNDECIDABLE_KINDS:
        return {"status": status, "kind": kind, "reference": "", "group": "", "correct": None, "bucket": "undecidable"}
    if kind not in ENTERPRISE_KINDS:
        raise ValueError(f"{case_id}: complete review needs a recognized organization_kind")
    reference = str(review.get("reference_label") or "").strip()
    group = str(review.get("group_or_parent_label") or "").strip()
    evidence = review.get("evidence_urls")
    if not reference:
        raise ValueError(f"{case_id}: complete review requires reference_label")
    if not isinstance(evidence, list) or not evidence or not all(isinstance(x, str) and x.strip() for x in evidence):
        raise ValueError(f"{case_id}: complete review requires non-empty evidence_urls")
    return {"status": status, "kind": kind, "reference": reference, "group": group, "correct": None, "bucket": kind}


def summarize_bucket(records: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(item["bucket"] for item in records)
    enterprise_correct = sum(item["bucket"] == "enterprise" and item["correct"] is True for item in records)
    public_correct = sum(item["bucket"] == "public_or_academic_organization" and item["correct"] is True for item in records)
    enterprise_denom = counts["enterprise"] + counts["individual_or_nonorganization"]
    org_denom = counts["enterprise"] + counts["public_or_academic_organization"] + counts["individual_or_nonorganization"]
    low, high = wilson_interval(enterprise_correct, enterprise_denom)
    return {
        "total": len(records),
        "unreviewed": counts["unreviewed"],
        "out_of_scope": counts["out_of_scope"],
        "undecidable": counts["undecidable"],
        "enterprise_cases": counts["enterprise"],
        "public_or_academic_cases": counts["public_or_academic_organization"],
        "individual_or_nonorganization_cases": counts["individual_or_nonorganization"],
        "enterprise_target_denominator": enterprise_denom,
        "enterprise_target_correct": enterprise_correct,
        "enterprise_target_accuracy": round(enterprise_correct / enterprise_denom, 8) if enterprise_denom else None,
        "enterprise_target_wilson95": [round(low, 8) if low is not None else None, round(high, 8) if high is not None else None],
        "named_organization_denominator": org_denom,
        "named_organization_correct": enterprise_correct + public_correct,
        "named_organization_accuracy": round((enterprise_correct + public_correct) / org_denom, 8) if org_denom else None,
    }


def score_files(manifest_path: Path, reviewed_path: Path) -> dict[str, Any]:
    manifest_path = Path(manifest_path)
    reviewed_path = Path(reviewed_path)
    manifest = _read_json(manifest_path)
    if manifest.get("schema") != "medradar.phase3.event_attribution_blind_benchmark.v1":
        raise ValueError("unexpected manifest schema")
    if manifest.get("status") != "PREREGISTERED_UNSCORED":
        raise ValueError("manifest is not an unscored preregistration")
    artifacts = manifest["artifacts"]
    base = manifest_path.parent
    blind_path = base / artifacts["blind_cases_file"]
    sealed_path = base / artifacts["sealed_predictions_file"]
    original_blind_sha = _sha256_file(blind_path)
    sealed_sha = _sha256_file(sealed_path)
    if original_blind_sha != artifacts["blind_cases_sha256"]:
        raise ValueError("original blind worksheet hash differs from manifest")
    if sealed_sha != artifacts["sealed_predictions_sha256"]:
        raise ValueError("sealed predictions hash differs from manifest")

    original = _read_json(blind_path)
    sealed = _read_json(sealed_path)
    reviewed = _read_json(reviewed_path)
    original_cases = original.get("cases")
    predictions = sealed.get("predictions")
    reviewed_cases = reviewed.get("cases")
    if not isinstance(original_cases, list) or not isinstance(reviewed_cases, list) or not isinstance(predictions, list):
        raise ValueError("artifact cases/predictions must be arrays")
    original_by_id = {item["case_id"]: item for item in original_cases}
    prediction_by_id = {item["case_id"]: item for item in predictions}
    if len(original_by_id) != len(original_cases) or len(prediction_by_id) != len(predictions):
        raise ValueError("duplicate case_id in original or sealed artifact")
    if set(original_by_id) != set(prediction_by_id):
        raise ValueError("original blind and sealed case-id sets differ")
    if len(reviewed_cases) != len(original_cases):
        raise ValueError("reviewed case count changed")
    seen: set[str] = set()
    scored: list[dict[str, Any]] = []
    for item in reviewed_cases:
        if not isinstance(item, dict):
            raise ValueError("reviewed case must be an object")
        case_id = item.get("case_id")
        if case_id in seen:
            raise ValueError(f"duplicate reviewed case {case_id}")
        if case_id not in original_by_id:
            raise ValueError(f"unknown reviewed case {case_id}")
        seen.add(case_id)
        for field in IMMUTABLE_BLIND_FIELDS:
            if _canonical_bytes(item.get(field)) != _canonical_bytes(original_by_id[case_id].get(field)):
                raise ValueError(f"{case_id}: immutable blind field changed: {field}")
        state = _validate_review(case_id, item.get("review"))
        prediction = prediction_by_id[case_id].get("prediction")
        if not isinstance(prediction, dict):
            raise ValueError(f"{case_id}: sealed prediction missing")
        if state["status"] == "complete" and state["bucket"] in ENTERPRISE_KINDS:
            predicted = _identity_keys(prediction.get("identifier"), prediction.get("name"))
            observed = _identity_keys(state["reference"], state["group"])
            state["correct"] = bool(predicted and observed and predicted & observed)
        scored.append({
            "case_id": case_id,
            "sample_group": prediction_by_id[case_id]["sample_group"],
            **state,
        })
    if seen != set(original_by_id):
        raise ValueError("reviewed case-id set differs from original")

    core = [item for item in scored if item["sample_group"] == "core_probability"]
    risk = [item for item in scored if item["sample_group"] == "risk_enriched"]
    if len(core) != manifest["sample"]["core_probability"]:
        raise ValueError("core sample size differs from manifest")
    core_summary = summarize_bucket(core)
    risk_summary = summarize_bucket(risk)
    denominator = core_summary["enterprise_target_denominator"]
    point = core_summary["enterprise_target_accuracy"]
    lower, _ = core_summary["enterprise_target_wilson95"]
    if denominator == 0 or core_summary["unreviewed"] == len(core):
        gate = "NOT_EVALUATED"
        reason = "No completed commercial-enterprise-target core reviews yet."
    elif core_summary["unreviewed"] > 0 or core_summary["out_of_scope"] > 0:
        gate = "INCOMPLETE_REVIEW"
        reason = "Core probability sample still has unreviewed or out-of-scope cases; partial estimates are provisional."
    elif core_summary["undecidable"] > 0:
        gate = "INCONCLUSIVE_UNDECIDABLE"
        reason = "Some core cases remain ambiguous/insufficient; never counted correct."
    elif point < TARGET_RATE:
        gate = "FAIL"
        reason = "Commercial-enterprise-target point estimate is below 0.99."
    elif lower < TARGET_RATE:
        gate = "INCONCLUSIVE_INTERVAL"
        reason = "Point estimate reaches 0.99 but 95% Wilson lower bound is below 0.99; wider evidence is required."
    else:
        gate = "PASS"
        reason = "All core cases reviewed and decidable; point estimate and 95% Wilson lower bound both >=0.99."

    return {
        "schema": SCHEMA,
        "benchmark_version": manifest["benchmark_version"],
        "policy": {"target_rate": TARGET_RATE, "confidence": 0.95, "decision_rule": DECISION_POLICY},
        "integrity": {
            "original_blind_sha256_verified": original_blind_sha,
            "sealed_predictions_sha256_verified": sealed_sha,
            "reviewed_cases_sha256": _sha256_file(reviewed_path),
            "immutable_fields_preserved": list(IMMUTABLE_BLIND_FIELDS),
            "chronology_note": "Scorer records the reviewed-file hash but cannot prove external timestamp order; a reviewer must hash/timestamp the completed worksheet before unsealing predictions.",
            "inputs_modified_by_scorer": False,
        },
        "core_probability": core_summary,
        "risk_enriched_separate": risk_summary,
        "gate_enterprise_attribution_ge_99pct": {"status": gate, "reason": reason},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--reviewed", required=True, type=Path, help="completed copy of blind_cases; predictions are read only from sealed artifact")
    parser.add_argument("--out", type=Path, help="optional new JSON output path; refuses to overwrite")
    args = parser.parse_args(argv)
    result = score_files(args.manifest, args.reviewed)
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        if args.out.exists():
            raise FileExistsError(args.out)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
