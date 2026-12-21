#!/usr/bin/env python3
"""Validate a MedRadar flagship batch manifest (Newhost 200-product delivery contract)."""
from __future__ import annotations
import argparse, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

STATES = ("queued", "identity_resolved", "sources_collected", "extracted", "draft", "verification_required", "verified", "published", "failed")
ALLOWED_TO_PUBLISH = {"verified", "published"}

def check_record(r, root, seen):
    fails = []
    pid = str(r.get("product_id") or "")
    slug = str(r.get("slug") or "")
    status = str(r.get("status") or "")
    if not pid: fails.append("missing product_id")
    if not slug: fails.append("missing slug")
    if status not in STATES: fails.append("invalid status: " + status)
    ident = r.get("identity") if isinstance(r.get("identity"), dict) else {}
    ref = str(ident.get("ref") or "").strip(); udi = str(ident.get("udi_di") or "").strip()
    if not ref and not udi: fails.append("identity needs ref or udi_di")
    if ref and ("ref", ref.upper()) in seen: fails.append("duplicate ref: " + ref)
    if udi and ("udi", udi) in seen: fails.append("duplicate udi_di: " + udi)
    if slug and ("slug", slug.lower()) in seen: fails.append("duplicate slug: " + slug)
    if pid and ("pid", pid) in seen: fails.append("duplicate product_id: " + pid)
    for k, v in (("ref", ref.upper()), ("udi", udi), ("slug", slug.lower()), ("pid", pid)):
        if v: seen.add((k, v))
    title = str(r.get("title_zh") or "")
    if not title or not re.search(r"[\u4e00-\u9fff]", title): fails.append("missing or non-Chinese title_zh")
    sources = r.get("sources") if isinstance(r.get("sources"), list) else []
    if status in ("verified", "published") and not sources: fails.append("verified record needs sources")
    for i, s in enumerate(sources):
        if not isinstance(s, dict): fails.append(f"sources[{i}] not object"); continue
        grade = str(s.get("grade") or s.get("evidence_grade") or "")
        if grade and grade not in ("A","B","C","D","E"): fails.append(f"sources[{i}] invalid grade {grade}")
        p = str(s.get("path") or "")
        if p:
            fp = Path(p) if Path(p).is_absolute() else root / p
            if not fp.is_file(): fails.append(f"source file missing: {p}")
    if r.get("inference") and not r.get("inference_boundary"): fails.append("inference without inference_boundary")
    for i, spec in enumerate(r.get("specifications") or []):
        if not isinstance(spec, dict): continue
        val = str(spec.get("value") or "")
        if re.search(r"\d", val) and spec.get("numeric") and not str(spec.get("unit") or "").strip(): fails.append(f"spec[{i}] numeric value lacks unit")
    img_model = str(r.get("image_model") or "")
    if img_model and ref and img_model.upper() != ref.upper(): fails.append(f"image_model {img_model} != target ref {ref}")
    if status in ("verified", "published"):
        pdf = str(r.get("pdf") or "")
        if pdf:
            fp = Path(pdf) if Path(pdf).is_absolute() else root / pdf
            if not fp.is_file(): fails.append("pdf missing: " + pdf)
            elif fp.stat().st_size < 100000: fails.append("pdf too small / likely empty: " + pdf)
        if not r.get("claims") and not r.get("evidence_count"): fails.append("verified record has no evidence/claims count")
    if status == "published" and status not in ALLOWED_TO_PUBLISH: fails.append("draft cannot publish")
    return fails

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--manifest", required=True); ap.add_argument("--root", default="."); ap.add_argument("--out")
    args = ap.parse_args(); root = Path(args.root)
    data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    records = data.get("records") if isinstance(data, dict) else data
    if not isinstance(records, list): raise SystemExit("manifest needs records[]")
    counts = Counter(); failures = []; seen = set()
    for r in records:
        if not isinstance(r, dict): failures.append({"product_id": "", "fails": ["record not object"]}); continue
        f = check_record(r, root, seen); counts[str(r.get("status") or "unknown")] += 1
        if f: failures.append({"product_id": r.get("product_id"), "slug": r.get("slug"), "status": r.get("status"), "fails": f})
    out = {"schema": "medradar.flagship.batch-qa.v1", "total": len(records), "by_status": dict(counts), "failures": failures, "failed_records": len(failures), "ok": not failures}
    text = json.dumps(out, ensure_ascii=False, indent=2)
    if args.out: Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text); return 0 if not failures else 1

if __name__ == "__main__": raise SystemExit(main())
