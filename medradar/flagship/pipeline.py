"""Resumable flagship pipeline: resolve -> collect -> build -> verify."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .collect import collect_evidence, utc_now
from .contract import build_contract, stable_hash, verify_contract
from .diff import diff_contracts
from .identity import DEFAULT_REFERENCE_DB, load_seed, resolve

ROOT = Path(__file__).resolve().parents[2]


def _display_path(value: Any) -> Any:
    if not value: return value
    try:
        p = Path(str(value)).resolve()
        return p.relative_to(ROOT).as_posix()
    except Exception:
        return str(value)


def default_paths(slug: str, seed: dict[str, Any] | None = None) -> dict[str, str | None]:
    ref = os.environ.get("MEDRADAR_REFERENCE_DB") or DEFAULT_REFERENCE_DB
    rad = os.environ.get("MEDRADAR_RADAR_DB") or "/srv/medradar/data/radar/radar.db"
    snapshot = ROOT / "docs" / "data" / "flagship" / f"{slug}.db-snapshot.json"
    dossier = ROOT / "docs" / "data" / "flagship" / f"{slug}.json"
    if isinstance(seed, dict) and seed.get("dossier_path"):
        dp = ROOT / str(seed.get("dossier_path"))
        if dp.is_file(): dossier = dp
    pdf_audit = ROOT / "docs" / "data" / "flagship" / f"{slug}.fda-pages.json"
    return {"reference_db": ref if Path(ref).is_file() else None,
            "radar_db": rad if Path(rad).is_file() else None,
            "reference_snapshot": str(snapshot) if snapshot.is_file() else None,
            "dossier": str(dossier) if dossier.is_file() else None,
            "pdf_audit": str(pdf_audit) if pdf_audit.is_file() else None,
            "out": str(ROOT / "docs" / "data" / "flagship" / f"{slug}.contract-v1.json"),
            "state": str(ROOT / "docs" / "data" / "flagship" / "runs" / f"{slug}.run.json")}


def _fingerprint(paths: dict[str, Any], seed: dict[str, Any]) -> str:
    h = hashlib.sha256()
    h.update(json.dumps(seed, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    for key in ("reference_snapshot", "dossier", "pdf_audit"):
        p = paths.get(key)
        if p and Path(str(p)).is_file():
            h.update(key.encode()); h.update(Path(str(p)).read_bytes())
    return h.hexdigest()


def _sanitize_paths(obj: Any) -> Any:
    if isinstance(obj, str):
        out = obj
        for prefix in (str(ROOT) + "\\", str(ROOT) + "/", str(ROOT).replace("\\", "/") + "/"):
            if prefix in out:
                out = out.replace(prefix, "")
        return out.replace("\\", "/") if out != obj else out
    if isinstance(obj, list): return [_sanitize_paths(x) for x in obj]
    if isinstance(obj, dict): return {k: _sanitize_paths(v) for k, v in obj.items()}
    return obj


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def refresh(product: str, *, query: str | None = None, reference_db: str | None = None, radar_db: str | None = None,
            reference_snapshot: str | None = None, dossier: str | None = None, pdf_audit: str | None = None, out_path: str | None = None,
            state_path: str | None = None, force: bool = False, seed_path: str | None = None) -> dict[str, Any]:
    seed = load_seed(seed_path or product)
    slug = str(seed.get("slug") or product)
    defaults = default_paths(slug, seed)
    paths = {"reference_db": reference_db if reference_db is not None else defaults["reference_db"],
             "radar_db": radar_db if radar_db is not None else defaults["radar_db"],
             "reference_snapshot": reference_snapshot if reference_snapshot is not None else defaults["reference_snapshot"],
             "dossier": dossier if dossier is not None else defaults["dossier"],
             "pdf_audit": pdf_audit if pdf_audit is not None else defaults.get("pdf_audit"),
             "out": out_path or defaults["out"], "state": state_path or defaults["state"]}
    for _k in ("reference_db", "radar_db", "reference_snapshot", "dossier", "pdf_audit"):
        if paths.get(_k) == "": paths[_k] = None
    state_file = Path(str(paths["state"])); out_file = Path(str(paths["out"]))
    fp = _fingerprint(paths, seed)
    prior_state: dict[str, Any] = {}
    if state_file.is_file():
        try: prior_state = json.loads(state_file.read_text(encoding="utf-8"))
        except ValueError: prior_state = {}
    previous_hash = prior_state.get("content_hash")
    if not force and prior_state.get("status") == "completed" and prior_state.get("input_fingerprint") == fp and out_file.is_file():
        return {"status": "unchanged", "cached": True, "product": slug, "artifact": _display_path(out_file),
                "content_hash": previous_hash, "verify": prior_state.get("verify"), "state": str(state_file)}
    run_id = "run:" + slug + ":" + utc_now().replace(":","").replace("-","")
    started = utc_now(); stages: list[dict[str, Any]] = []
    try:
        resolution = resolve(query or str((seed.get("identity") or {}).get("ref") or slug), seed, paths.get("reference_db"))
        stages.append({"name": "resolve", "status": "ok", "finished_at": utc_now(), "detail": {"status": resolution.get("status"), "selected": (resolution.get("selected") or {}).get("candidate_id"), "candidates": len(resolution.get("candidates") or [])}})
    except Exception as exc:
        resolution = {"status": "failed", "reason": f"{type(exc).__name__}: {exc}"}
        stages.append({"name": "resolve", "status": "failed", "finished_at": utc_now(), "detail": resolution})
    try:
        collection = collect_evidence(seed, reference_db=paths.get("reference_db"), radar_db=paths.get("radar_db"),
                                      reference_snapshot=paths.get("reference_snapshot"), dossier=paths.get("dossier"), pdf_audit=paths.get("pdf_audit"))
        collection = _sanitize_paths(collection)
        stages.append({"name": "collect", "status": "ok", "finished_at": utc_now(), "detail": {"coverage_rows": len(collection.get("coverage") or []), "dossier": bool(collection.get("dossier"))}})
    except Exception as exc:
        collection = {"coverage": [{"source": "collector", "status": "failed", "error_reason": f"{type(exc).__name__}: {exc}"}], "inputs": paths}
        stages.append({"name": "collect", "status": "failed", "finished_at": utc_now(), "detail": {"error": f"{type(exc).__name__}: {exc}"}})
    public_paths = {k: _display_path(v) for k, v in paths.items()}
    run_entity = {"id": run_id, "product_id": seed.get("product_id"), "status": "building", "started_at": started, "finished_at": None, "stages": stages, "inputs": public_paths, "idempotency_key": fp, "resume_token": slug + ":" + fp[:16]}
    try:
        contract = build_contract(seed, resolution, collection, run=run_entity, generated_at=started)
        current_hash = stable_hash(contract)
        existing_hash = previous_hash
        old_contract = None
        if out_file.is_file():
            try: old_contract = json.loads(out_file.read_text(encoding="utf-8"))
            except ValueError: old_contract = None
        if not existing_hash and old_contract is not None:
            existing_hash = stable_hash(old_contract)
        changes = diff_contracts(old_contract, contract)
        unchanged = bool(existing_hash and existing_hash == current_hash and out_file.is_file() and not force)
        stages.append({"name": "build", "status": "unchanged" if unchanged else "ok", "finished_at": utc_now(), "detail": {"content_hash": current_hash, "entities": {k: len(v) for k, v in (contract.get("entities") or {}).items() if v}, "claims": len(contract.get("claims") or [])}})
        if not unchanged:
            run_entity["status"] = "built"; run_entity["finished_at"] = utc_now()
            _atomic_write(out_file, json.dumps(contract, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    except Exception as exc:
        stages.append({"name": "build", "status": "failed", "finished_at": utc_now(), "detail": {"error": f"{type(exc).__name__}: {exc}"}})
        report = {"status": "failed", "product": slug, "stages": stages, "error": f"{type(exc).__name__}: {exc}"}
        _atomic_write(state_file, json.dumps(report, ensure_ascii=False, indent=2) + "\n"); return report
    try:
        verify = verify_contract(contract, seed, previous_hash=(existing_hash if existing_hash == current_hash else None))
        stages.append({"name": "verify", "status": "ok" if verify.get("passed") else "failed", "finished_at": utc_now(), "detail": {"passed": verify.get("passed"), "checks_passed": verify.get("checks_passed"), "checks_total": verify.get("checks_total")}})
    except Exception as exc:
        verify = {"passed": False, "error": f"{type(exc).__name__}: {exc}"}
        stages.append({"name": "verify", "status": "failed", "finished_at": utc_now(), "detail": verify})
    try:
        saved = json.loads(out_file.read_text(encoding="utf-8")) if out_file.is_file() else contract
        for r in saved.get("entities", {}).get("ResearchRun", []):
            if r.get("id") == run_id:
                r["status"] = "verified" if verify.get("passed") else "built"; r["finished_at"] = utc_now(); r["stages"] = stages
                r["idempotency_key"] = fp; r["resume_token"] = slug + ":" + fp[:16]; r["verify_passed"] = bool(verify.get("passed"))
        if not unchanged: _atomic_write(out_file, json.dumps(saved, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    except Exception:
        saved = contract
    report = {"status": "completed", "product": slug, "product_id": seed.get("product_id"), "run_id": run_id,
              "stage_status": {s["name"]: s["status"] for s in stages}, "artifact": _display_path(out_file),
              "content_hash": current_hash, "input_fingerprint": fp, "created": not unchanged, "cached": False,
              "verify": verify, "stages": stages, "changes": changes, "generated_at": started}
    _atomic_write(state_file, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return report


__all__ = ["refresh", "default_paths", "ROOT"]
