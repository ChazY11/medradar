"""CLI for FLAGSHIP-001 engine: python -m medradar flagship <resolve|collect|build|verify|refresh>."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .candidates import discover, load_candidates, scan_candidates
from .seeding import write_draft_seeds, promote_seed
from .seeds import validate_seed
from .evidence import build_evidence_index
from .pdf_extract import extract_pdf
from .benchmark import benchmark_products
from .checks import run_checks
from .report import build_markdown_report
from .spec_schema import load_schemas
from .ui_export import build_ui_payload
from .collect import build_snapshot, collect_evidence
from .contract import verify_contract
from .identity import list_seeds, load_seed, resolve
from .pipeline import default_paths, refresh
from .quality import summarize_contract
from .index import build_index
from .diff import diff_contracts


def _emit(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=1, default=str))


def cmd_resolve(args: argparse.Namespace) -> int:
    seed = load_seed(args.seed) if args.seed else None
    result = resolve(args.query, seed, args.reference_db)
    _emit(result)
    return 0 if result.get("status") in ("resolved", "ambiguous") else 1


def cmd_collect(args: argparse.Namespace) -> int:
    seed = load_seed(args.product); paths = default_paths(seed.get("slug") or args.product)
    collection = collect_evidence(seed, reference_db=args.reference_db or paths.get("reference_db"),
                                  radar_db=args.radar_db or paths.get("radar_db"),
                                  reference_snapshot=args.reference_snapshot if args.reference_snapshot is not None else paths.get("reference_snapshot"),
                                  dossier=args.dossier if args.dossier is not None else paths.get("dossier"))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(collection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _emit({"product": seed.get("slug"), "coverage": collection.get("coverage"), "inputs": collection.get("inputs")})
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    result = refresh(args.product, reference_db=args.reference_db, radar_db=args.radar_db,
                     reference_snapshot=args.reference_snapshot, dossier=args.dossier,
                     out_path=args.out, state_path=args.state, force=args.force)
    _emit(result)
    return 0 if (result.get("verify") or {}).get("passed") else 1


def cmd_verify(args: argparse.Namespace) -> int:
    seed = load_seed(args.product)
    contract = json.loads(Path(args.contract).read_text(encoding="utf-8"))
    report = verify_contract(contract, seed, previous_hash=args.previous_hash)
    _emit(report)
    return 0 if report.get("passed") else 1


def cmd_refresh(args: argparse.Namespace) -> int:
    result = refresh(args.product, query=args.query, reference_db=args.reference_db, radar_db=args.radar_db,
                     reference_snapshot=args.reference_snapshot, dossier=args.dossier,
                     out_path=args.out, state_path=args.state, force=args.force)
    _emit(result)
    return 0 if result.get("status") in ("completed", "unchanged") and (result.get("verify") or {}).get("passed") else 1


def cmd_list(args: argparse.Namespace) -> int:
    _emit({"seeds": list_seeds()}); return 0


def cmd_quality(args: argparse.Namespace) -> int:
    if args.product:
        seed = load_seed(args.product); paths = default_paths(seed.get("slug") or args.product); contract_path = args.contract or paths.get("out")
    else:
        contract_path = args.contract
    if not contract_path:
        raise SystemExit("need --contract or --product")
    contract = json.loads(Path(str(contract_path)).read_text(encoding="utf-8"))
    _emit(summarize_contract(contract)); return 0


def cmd_index(args: argparse.Namespace) -> int:
    from .pipeline import ROOT
    args.contracts_dir = args.contracts_dir or str(ROOT / "docs" / "data" / "flagship")
    args.candidates = args.candidates or str(ROOT / "config" / "flagship" / "candidates.json")
    out = args.out or str(ROOT / "docs" / "data" / "flagship" / "index.json")
    result = build_index(args.contracts_dir, args.candidates, seeds_dir=args.seeds_dir or str(ROOT / "config" / "flagship"))
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _emit({"out": out, "summary": result.get("summary")}); return 0


def cmd_diff(args: argparse.Namespace) -> int:
    old = json.loads(Path(args.old).read_text(encoding="utf-8")) if args.old else None
    new = json.loads(Path(args.new).read_text(encoding="utf-8"))
    _emit(diff_contracts(old, new)); return 0


def cmd_snapshot(args: argparse.Namespace) -> int:
    seed = load_seed(args.product); paths = default_paths(seed.get("slug") or args.product)
    ref = args.reference_db or paths.get("reference_db")
    if not ref:
        raise SystemExit("need --reference-db (path to read-only reference_slim.db)")
    snap = build_snapshot(seed, ref, args.radar_db or paths.get("radar_db"))
    out = Path(args.out or paths.get("reference_snapshot") or "")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _emit({"out": str(out), "udi_rows": len(snap.get("udi_device") or []), "pma_rows": len(snap.get("pma_approval") or []),
           "trial_rows": len(snap.get("trial") or []), "fda_documents": len(snap.get("fda_document") or []),
           "sections": ((snap.get("fda_document_sections") or {}).get("count") or 0), "radar_events": len(snap.get("radar_events") or [])})
    return 0


def cmd_ui(args: argparse.Namespace) -> int:
    from .pipeline import ROOT
    seed = load_seed(args.product); paths = default_paths(seed.get("slug") or args.product, seed)
    cpath = args.contract or paths.get("out")
    contract = json.loads(Path(str(cpath)).read_text(encoding="utf-8"))
    payload = build_ui_payload(contract)
    out = args.out or str(ROOT / "docs" / "data" / "flagship" / f"{seed.get('slug')}.ui.json")
    Path(out).parent.mkdir(parents=True, exist_ok=True); Path(out).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _emit({"out": out, "specs": len(payload["specifications"]), "sources": len(payload["sources"]), "questions": len(payload["research_questions"])}); return 0


def cmd_report(args: argparse.Namespace) -> int:
    from .pipeline import ROOT
    seed = load_seed(args.product); paths = default_paths(seed.get("slug") or args.product, seed)
    cpath = args.contract or paths.get("out")
    contract = json.loads(Path(str(cpath)).read_text(encoding="utf-8"))
    text = build_markdown_report(contract)
    out = args.out or str(ROOT / "docs" / "data" / "flagship" / f"{seed.get('slug')}.summary.md")
    Path(out).parent.mkdir(parents=True, exist_ok=True); Path(out).write_text(text, encoding="utf-8")
    _emit({"out": out, "chars": len(text)}); return 0


def cmd_schemas(args: argparse.Namespace) -> int:
    _emit(load_schemas()); return 0


def cmd_check(args: argparse.Namespace) -> int:
    from .pipeline import ROOT
    result = run_checks(args.product or None)
    out = args.out or str(ROOT / "docs" / "data" / "flagship" / "check.json")
    Path(out).parent.mkdir(parents=True, exist_ok=True); Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _emit({"ok": result["ok"], "count": result["count"], "out": out, "results": [{"slug": r["slug"], "ok": r.get("ok"), "verify_passed": r.get("verify_passed"), "checks": f"{r.get('checks_passed')}/{r.get('checks_total')}"} for r in result["results"]]})
    return 0 if result["ok"] else 1


def cmd_bench(args: argparse.Namespace) -> int:
    from .pipeline import ROOT
    products = args.product or [s["slug"] for s in list_seeds()]
    result = benchmark_products(products, iterations=args.iterations)
    out = args.out or str(ROOT / "docs" / "data" / "flagship" / "bench.json")
    Path(out).parent.mkdir(parents=True, exist_ok=True); Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _emit({"out": out, "results": [{"product": r["product"], "avg_ms": r["avg_ms"], "max_ms": r["max_ms"], "verified": all(x["verify_passed"] for x in r["runs"])} for r in result["results"]]})
    return 0


def cmd_validate_seeds(args: argparse.Namespace) -> int:
    from .pipeline import ROOT
    d = Path(args.dir or str(ROOT / "config" / "flagship"))
    results = []
    for sp in sorted(d.glob("*.json")):
        if sp.name == "candidates.json": continue
        try:
            seed = json.loads(sp.read_text(encoding="utf-8"))
        except ValueError as exc:
            results.append({"file": sp.name, "ok": False, "errors": [f"invalid JSON: {exc}"], "warnings": []}); continue
        r = validate_seed(seed); r["file"] = sp.name; results.append(r)
    _emit({"count": len(results), "ok": all(r.get("ok") for r in results), "results": results})
    return 0 if all(r.get("ok") for r in results) else 1


def cmd_evidence(args: argparse.Namespace) -> int:
    from .pipeline import ROOT
    if args.product:
        seed = load_seed(args.product); paths = default_paths(seed.get("slug") or args.product); cpath = args.contract or paths.get("out")
        out_default = str(ROOT / "docs" / "data" / "flagship" / f"{seed.get('slug')}.evidence.json")
    else:
        cpath = args.contract; out_default = None
    if not cpath: raise SystemExit("need --contract or --product")
    contract = json.loads(Path(str(cpath)).read_text(encoding="utf-8"))
    idx = build_evidence_index(contract)
    out = args.out or (out_default if args.product else None)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True); Path(out).write_text(json.dumps(idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _emit({"counts": idx["counts"], "out": out}); return 0


def cmd_pdf_extract(args: argparse.Namespace) -> int:
    docs = []
    for spec in args.pdf or []:
        parts = spec.split("|")
        if len(parts) < 3: raise SystemExit("--pdf format: DOC_ID|KIND|PATH")
        doc_id, kind, path = parts[0], parts[1], "|".join(parts[2:])
        docs.append({"doc_id": doc_id, "kind": kind, "product_id": args.pma or "", "title": args.title or "", "source_url": args.url or "", "path": path})
    out_docs = []
    for d in docs:
        meta = {"doc_id": d["doc_id"], "kind": d["kind"], "product_id": d["product_id"], "title": d["title"], "source_url": d["source_url"]}
        res = extract_pdf(d["path"], document=meta)
        if "error" in res:
            _emit({"error": res["error"], "doc": d["doc_id"]}); return 1
        res["document"].pop("path", None); out_docs.append(res)
    payload = {"schema": "flagship-001.pdf-pages.v1", "product_id": args.product_id, "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z"), "documents": out_docs}
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True); Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _emit({"out": args.out, "documents": [{"doc_id": x["document"].get("doc_id"), "pages": x["document"].get("pages"), "sha256": x["document"].get("sha256"), "integrity": x["audit"].get("document_integrity"), "spec_candidates": len(x.get("spec_candidates") or [])} for x in out_docs]})
    return 0


def cmd_discover(args: argparse.Namespace) -> int:
    _emit(discover(args.query, args.reference_db)); return 0


def cmd_draft_seeds(args: argparse.Namespace) -> int:
    from .pipeline import ROOT
    config = args.config or str(ROOT / "config" / "flagship" / "candidates.json")
    out_dir = args.out_dir or str(ROOT / "config" / "flagship" / "drafts")
    _emit(write_draft_seeds(config, out_dir)); return 0


def cmd_promote_seed(args: argparse.Namespace) -> int:
    from .pipeline import ROOT
    res = promote_seed(args.slug, draft_dir=args.draft_dir or str(ROOT / "config" / "flagship" / "drafts"),
                       seeds_dir=args.seeds_dir or str(ROOT / "config" / "flagship"), confirm=args.confirm, reviewer=args.by or "", overwrite=args.overwrite)
    _emit(res); return 0 if res.get("status") == "promoted" else 1


def cmd_candidates(args: argparse.Namespace) -> int:
    _emit(load_candidates(args.config)); return 0


def cmd_scan_candidates(args: argparse.Namespace) -> int:
    result = scan_candidates(args.reference_db, args.config)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _emit({"candidates": len(result.get("candidates") or []), "error": result.get("error"), "out": args.out or None,
           "summary": [{"number": c.get("number"), "slug": c.get("slug"), "udi": len(c.get("udi_rows") or []),
                        "pma": len(c.get("pma_samples") or []), "k510": len(c.get("k510_samples") or []),
                        "trials": len(c.get("trial_samples") or [])} for c in result.get("candidates") or []]})
    return 0 if result.get("candidates") else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="medradar flagship", description="FLAGSHIP-001 product intelligence engine")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("resolve", help="resolve a product identity; ambiguous names are never auto-selected")
    p.add_argument("--query", required=True); p.add_argument("--seed", default=None); p.add_argument("--reference-db", default=None)
    p.set_defaults(func=cmd_resolve)
    p = sub.add_parser("collect", help="collect evidence coverage for one seeded product")
    for name in ("--reference-db","--radar-db","--reference-snapshot","--dossier","--out"): p.add_argument(name, default=None)
    p.add_argument("--product", required=True); p.set_defaults(func=cmd_collect)
    p = sub.add_parser("build", help="resolve + collect + build contract + verify")
    for name in ("--reference-db","--radar-db","--reference-snapshot","--dossier","--out","--state"): p.add_argument(name, default=None)
    p.add_argument("--product", required=True); p.add_argument("--force", action="store_true"); p.set_defaults(func=cmd_build)
    p = sub.add_parser("verify", help="verify a built contract against seed acceptance")
    p.add_argument("--product", required=True); p.add_argument("--contract", required=True); p.add_argument("--previous-hash", default=None)
    p.set_defaults(func=cmd_verify)
    p = sub.add_parser("refresh", help="resumable/idempotent full pipeline")
    for name in ("--reference-db","--radar-db","--reference-snapshot","--dossier","--out","--state","--query"): p.add_argument(name, default=None)
    p.add_argument("--product", required=True); p.add_argument("--force", action="store_true"); p.set_defaults(func=cmd_refresh)
    p = sub.add_parser("list", help="list seeded products"); p.set_defaults(func=cmd_list)
    p = sub.add_parser("ui", help="export compact UI-oriented payload"); p.add_argument("--product", required=True); p.add_argument("--contract", default=None); p.add_argument("--out", default=None); p.set_defaults(func=cmd_ui)
    p = sub.add_parser("report", help="generate Markdown summary from a contract"); p.add_argument("--product", required=True); p.add_argument("--contract", default=None); p.add_argument("--out", default=None); p.set_defaults(func=cmd_report)
    p = sub.add_parser("schemas", help="show device-type technical parameter schemas"); p.set_defaults(func=cmd_schemas)
    p = sub.add_parser("check", help="cross-product seed/contract quality gate"); p.add_argument("--product", action="append", default=None); p.add_argument("--out", default=None); p.set_defaults(func=cmd_check)
    p = sub.add_parser("bench", help="offline benchmark of seeded products"); p.add_argument("--product", action="append", default=None); p.add_argument("--iterations", type=int, default=1); p.add_argument("--out", default=None); p.set_defaults(func=cmd_bench)
    p = sub.add_parser("pdf-extract", help="page-level audit/extraction of local FDA PDFs (no full text committed)"); p.add_argument("--product-id", required=True); p.add_argument("--pma", default=None); p.add_argument("--title", default=None); p.add_argument("--url", default=None); p.add_argument("--pdf", action="append", required=True); p.add_argument("--out", default=None); p.set_defaults(func=cmd_pdf_extract)
    p = sub.add_parser("validate-seeds", help="validate seed configs"); p.add_argument("--dir", default=None); p.set_defaults(func=cmd_validate_seeds)
    p = sub.add_parser("evidence", help="build claim-to-evidence trace index"); p.add_argument("--contract", default=None); p.add_argument("--product", default=None); p.add_argument("--out", default=None); p.set_defaults(func=cmd_evidence)
    p = sub.add_parser("snapshot", help="build a body-free snapshot from read-only reference/radar DBs"); p.add_argument("--product", required=True); p.add_argument("--reference-db", default=None); p.add_argument("--radar-db", default=None); p.add_argument("--out", default=None); p.set_defaults(func=cmd_snapshot)
    p = sub.add_parser("discover", help="discover UDI candidates for an unconfigured product name"); p.add_argument("--query", required=True); p.add_argument("--reference-db", required=True); p.set_defaults(func=cmd_discover)
    p = sub.add_parser("draft-seeds", help="generate draft seeds for anchor-ready candidates"); p.add_argument("--config", default=None); p.add_argument("--out-dir", default=None); p.set_defaults(func=cmd_draft_seeds)
    p = sub.add_parser("promote-seed", help="promote a draft seed after explicit industry confirmation"); p.add_argument("--slug", required=True); p.add_argument("--confirm", action="store_true"); p.add_argument("--by", default=None); p.add_argument("--draft-dir", default=None); p.add_argument("--seeds-dir", default=None); p.add_argument("--overwrite", action="store_true"); p.set_defaults(func=cmd_promote_seed)
    p = sub.add_parser("index", help="build multi-product flagship index"); p.add_argument("--contracts-dir", default=None); p.add_argument("--candidates", default=None); p.add_argument("--seeds-dir", default=None); p.add_argument("--out", default=None); p.set_defaults(func=cmd_index)
    p = sub.add_parser("diff", help="diff two contract JSON files"); p.add_argument("--old", default=None); p.add_argument("--new", required=True); p.set_defaults(func=cmd_diff)
    p = sub.add_parser("quality", help="summarize evidence/coverage quality for a contract"); p.add_argument("--contract", default=None); p.add_argument("--product", default=None); p.set_defaults(func=cmd_quality)
    p = sub.add_parser("candidates", help="show configured candidate scan definitions"); p.add_argument("--config", default=None); p.set_defaults(func=cmd_candidates)
    p = sub.add_parser("scan-candidates", help="scan candidates against a read-only reference DB"); p.add_argument("--reference-db", required=True); p.add_argument("--config", default=None); p.add_argument("--out", default=None); p.set_defaults(func=cmd_scan_candidates)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
