"""CLI for FLAGSHIP-001 engine: python -m medradar flagship <resolve|collect|build|verify|refresh>."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .collect import collect_evidence
from .contract import verify_contract
from .identity import list_seeds, load_seed, resolve
from .pipeline import default_paths, refresh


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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
