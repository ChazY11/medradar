"""Operator CLI: ``python -m medradar radar <command>``.

Every command reports what it actually did. ``run`` prints the per-source outcome including
"no change", which is a real result; ``status`` prints measured values and explicit unknowns;
``verify`` fails loudly on an integrity problem instead of printing a green light.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

from .engine import advance, ingest
from .graph import open_graph
from .health import detection_latency, source_status, system_status
from .ledger import ObservationLedger
from .paths import radar_paths
from .records import ORIGIN_BACKFILLED, ORIGIN_LIVE, PHASE_LABELS_EN
from .research import (
    RESEARCH_RETRY_DELAYS as _RESEARCH_RETRY_DELAYS,
    RESEARCH_TRANSIENT_SQLITE_MARKERS as _RESEARCH_TRANSIENT_SQLITE_MARKERS,
    ensure_research_tables, event_research, refresh_reports, research_subject, save_report,
)
from .research_tasks import candidates as research_candidates
from .research_tasks import statistics as research_statistics
from . import research_queue
from .scheduler import RadarScheduler, build_fetcher
from .taxonomy import TaxonomyError, load_taxonomy


def _print_json(value: Any) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False, default=str))


def _table(rows: list[list[str]], header: list[str]) -> str:
    widths = [len(item) for item in header]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(str(cell)))
    lines = ["  ".join(str(cell).ljust(widths[index]) for index, cell in enumerate(header))]
    lines.append("  ".join("-" * width for width in widths))
    for row in rows:
        lines.append("  ".join(str(cell).ljust(widths[index]) for index, cell in enumerate(row)))
    return "\n".join(lines)


def _open(args) -> tuple[Any, ObservationLedger, Any]:
    taxonomy = load_taxonomy()
    # Round 113：`ensure()` 会**创建**目录与库。没有显式 --data-dir 时，这等于允许一条命令在任意工作目录里
    # 悄悄造出第二个情报台账（实测发生过一次）。所以打开既有台账前先确认它存在。
    refusal = _require_existing_ledger(args)
    if refusal is not None:
        raise SystemExit(refusal)
    paths = radar_paths(args.data_dir).ensure()
    ledger = ObservationLedger(paths.ledger)
    graph = open_graph(paths.graph, taxonomy)
    return paths, ledger, graph


# ---------------------------------------------------------------------- commands
def cmd_init(args) -> int:
    taxonomy = load_taxonomy()
    paths = radar_paths(args.data_dir).ensure()
    ledger = ObservationLedger(paths.ledger)
    from .graph import open_graph as _open

    graph = _open(paths.graph, taxonomy)
    print(f"radar data directory : {paths.root}")
    print(f"observation ledger   : {paths.ledger}")
    print(f"technology graph     : {paths.graph}")
    print(f"taxonomy             : {taxonomy.version} (fingerprint {taxonomy.fingerprint[:16]})")
    print(f"topics               : {len(taxonomy.topics)}")
    print(f"organizations        : {', '.join(org.id for org in taxonomy.organizations)}")
    rows = []
    for source in taxonomy.sources():
        access = (source.get("access") or {})
        rows.append([
            source.get("id"), "yes" if source.get("enabled") else "no",
            access.get("verification"), str(source.get("cadence_hours")),
        ])
    print()
    print(_table(rows, ["source", "enabled", "access", "cadence_h"]))
    print()
    print("A disabled source is listed on purpose: 'not monitored' must be distinguishable")
    print("from 'nothing found'.")
    graph.store.close()
    ledger.close()
    return 0


def _require_existing_ledger(args) -> int | None:
    """没有现成台账时，必须显式给 --data-dir，否则拒绝执行。

    Round 113 实测：从 release 目录跑 `cli run --source openalex`，没带 --data-dir、SSH 里也没有 MEDRADAR_RADAR_DIR，
    目录解析退回"源码树的 data/radar"，于是**静默新建了一个空库**（release/data/radar/radar.db，30 MB），
    而真台账在 /srv/medradar/data/radar。结果是：命令打印"记了 200 条"，真库里一条没有。
    一个能悄悄造出第二份情报库的命令，比它坏掉更危险——所以这里改成硬失败。
    """
    paths = radar_paths(args.data_dir)
    # 更狠的一条：部署出来的 release 目录永远不是台账的家。在那里跑命令、又没显式给 --data-dir，
    # 无论台账存在与否都拒绝——否则一次误操作就能让"静默第二库"复活（实测：清理后我在 release 里验证防护，
    # 结果又建了一次）。
    if not args.data_dir and "/releases/" in str(paths.root):
        print(f"  拒绝执行：{paths.root} 在部署目录里，不是台账的家。")
        print("  请用 --data-dir /srv/medradar/data/radar（或 export MEDRADAR_RADAR_DIR=/srv/medradar/data/radar）。")
        return 2
    if paths.ledger.is_file():
        return None
    if args.data_dir:
        return None  # 明确指定的新目录：允许 init 建库
    print(f"  拒绝执行：{paths.ledger} 不存在。")
    print("  没有显式 --data-dir，也没有 MEDRADAR_RADAR_DIR，目录解析会退回当前检出里的 data/radar——那会造出第二个台账。")
    print("  要跑生产台账：加 --data-dir /srv/medradar/data/radar（或先 export MEDRADAR_RADAR_DIR）。")
    return 2


def cmd_run(args) -> int:
    taxonomy = load_taxonomy()
    paths, ledger, graph = _open(args)
    try:
        from .adapters import build_adapters

        sources = args.source.split(",") if args.source else None
        adapters = build_adapters(taxonomy, sources)
        fetcher = build_fetcher(taxonomy, max_requests=args.max_requests)
        backfill_reason = getattr(args, "backfill_reason", None)
        report = ingest(adapters, ledger, taxonomy, fetcher=fetcher, trigger="cli",
                        limit=args.limit, dry_run=args.dry_run,
                        origin=ORIGIN_BACKFILLED if backfill_reason else ORIGIN_LIVE,
                        backfill_reason=backfill_reason, log=print)
        print()
        rows = []
        for item in report.sources:
            counters = item.get("counters") or {}
            rows.append([
                item.get("source"), item.get("status"), item.get("outcome") or "",
                counters.get("records_new", 0), counters.get("records_updated", 0),
                counters.get("records_unchanged", 0), counters.get("records_failed", 0),
                counters.get("requests", 0),
            ])
        print(_table(rows, ["source", "status", "outcome", "new", "upd", "same", "fail", "req"]))
        print()
        print(report.as_dict()["statement"])
        if args.dry_run:
            print("(dry run: no observation, version, admission or run was written)")
            return 0
        advanced = advance(ledger, graph, taxonomy, log=print,
                           enqueue_ai=not getattr(args, "no_ai", False))
        print()
        print("pipeline: " + json.dumps(advanced, ensure_ascii=False))
        if args.json:
            _print_json({"ingest": report.as_dict(), "advance": advanced})
        return 0
    finally:
        graph.store.close()
        ledger.close()


def cmd_brief(args) -> int:
    """Render the weekly brief from the ledger. Read-only; it writes no ledger state."""
    from .intelligence import build_brief, evaluate, render_markdown

    paths = radar_paths(args.data_dir)
    if not paths.ledger.is_file():
        print(f"No radar ledger at {paths.ledger}")
        return 1
    import datetime as _dt

    today = _dt.date.today()
    start = args.since or (today - _dt.timedelta(days=7)).isoformat()
    end = args.until or today.isoformat()
    review = _read_json_map(args.review) if args.review else {}
    reference = _read_json_list(args.reference) if getattr(args, "reference", None) else []
    feedback = _read_json_list(args.feedback) if getattr(args, "feedback", None) else []
    ledger = ObservationLedger(paths.ledger, create=False, read_only=True)
    try:
        brief = build_brief(
            ledger,
            start=start,
            end=end,
            generated_at=_dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat(),
            review=review,
            max_items=int(args.max_items),
        )
    finally:
        ledger.close()
    markdown = render_markdown(brief)
    metrics = evaluate(brief, reference, feedback)
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(markdown, encoding="utf-8")
        print(f"wrote {path}")
    body = brief.as_dict()
    if not getattr(args, "with_index", False):
        # The index maps every loaded event identity to a view. It is what the metric script
        # needs and what a reader never does; printing it made the JSON unreadable.
        body.pop("index", None)
    if args.json:
        _print_json({"brief": body, "metrics": metrics})
    elif not args.output:
        print(markdown)
    if args.metrics:
        _print_json(metrics)
    return 0


def _read_json_map(path: str) -> dict[str, Any]:
    import json as _json

    value = _json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise SystemExit(f"{path}: expected a JSON object mapping event identity to review state")
    return {str(key): str(item) for key, item in value.items()}


def _read_json_list(path: str) -> list[dict[str, Any]]:
    import json as _json

    value = _json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if isinstance(value, dict):
        value = value.get("events") or value.get("items") or []
    if not isinstance(value, list):
        raise SystemExit(f"{path}: expected a JSON array")
    return [dict(item) for item in value if isinstance(item, dict)]


def cmd_advance(args) -> int:
    taxonomy = load_taxonomy()
    paths, ledger, graph = _open(args)
    try:
        result = advance(ledger, graph, taxonomy, limit=args.limit, log=print)
        _print_json(result)
        return 0
    finally:
        graph.store.close()
        ledger.close()


def cmd_status(args) -> int:
    taxonomy = load_taxonomy()
    paths = radar_paths(args.data_dir)
    if not paths.ledger.is_file():
        print(f"No radar ledger at {paths.ledger}. Run: python -m medradar radar run")
        return 1
    ledger = ObservationLedger(paths.ledger, create=False, read_only=True)
    graph = open_graph(paths.graph, taxonomy) if paths.graph.is_file() else None
    try:
        payload = system_status(ledger, graph, taxonomy, data_dir=str(paths.root))
    finally:
        ledger.close()
        if graph is not None:
            graph.store.close()
    if args.json:
        _print_json(payload)
        return 0
    print(f"state          : {payload['state']}")
    counts = payload["counts"]
    print(f"observations   : {counts['observations']} ({counts['versions']} versions, "
          f"{counts['change_events']} change events)")
    queue = payload["backlog"]
    print(f"ai backlog     : {queue['backlog']} pending / {queue['running']} running")
    resources = payload["resources"]
    print(f"memory avail   : {resources['available_mb']} MB of {resources['total_mb']} MB "
          f"({resources['cpus']} cpus)")
    print()
    rows = []
    for source in payload["sources"]:
        latency = source["detection_latency"]
        rows.append([
            source["source_id"], source["status"], source["access_state"],
            source["last_checked_at"] or "never",
            source["last_observed_update_at"] or "-",
            source["watermark"] or "-", source["consecutive_failures"],
            source["backlog"], latency["exact_median_hours"] if latency["exact_median_hours"] is not None else "-",
        ])
    print(_table(rows, ["source", "status", "access", "last_checked", "last_update",
                        "watermark", "fails", "backlog", "latency_h"]))
    if payload.get("graph"):
        graph_info = payload["graph"]
        print()
        print(f"graph          : {graph_info['nodes']} nodes, {graph_info['edges']} edges "
              f"({graph_info['graph_version']}, taxonomy {graph_info['taxonomy_version']})")
    if payload["blocked_sources"]:
        print()
        print("Blocked sources: " + ", ".join(payload["blocked_sources"]))
        print(payload.get("blocked_explanation", ""))
    consistency = payload["consistency"]
    print()
    print("integrity      : " + ("ok" if consistency["ok"] else json.dumps(consistency["problems"])))
    return 0


def cmd_feed(args) -> int:
    paths = radar_paths(args.data_dir)
    if not paths.ledger.is_file():
        print(f"No radar ledger at {paths.ledger}. Run: python -m medradar radar run")
        return 1
    ledger = ObservationLedger(paths.ledger, create=False, read_only=True)
    try:
        rows, total = ledger.feed(
            limit=args.limit,
            sources=args.source.split(",") if args.source else None,
            organizations=args.organization.split(",") if args.organization else None,
            topics=args.topic.split(",") if args.topic else None,
        )
    finally:
        ledger.close()
    if args.json:
        _print_json({"total": total, "items": rows})
        return 0
    print(f"{total} observation(s); showing {len(rows)}")
    for row in rows:
        topics = ",".join(candidate["value"] for candidate in row["facets"].get("topic", [])) or "-"
        orgs = ",".join(candidate["value"] for candidate in row["facets"].get("organization", [])) or "-"
        print(f"- [{row['source']}] {row['title'][:88]}")
        print(f"    change={row['current_change_state']} phase={PHASE_LABELS_EN.get(row['discovery_phase'], row['discovery_phase'])}")
        print(f"    published={row['published_at'] or row['event_at'] or 'unknown'} "
              f"first_observed={row['first_observed_at']}")
        print(f"    orgs={orgs} topics={topics}")
        print(f"    evidence={row['source_url']}")
    return 0


def cmd_map(args) -> int:
    taxonomy = load_taxonomy()
    paths = radar_paths(args.data_dir)
    if not paths.graph.is_file():
        print(f"No technology graph at {paths.graph}. Run: python -m medradar radar advance")
        return 1
    graph = open_graph(paths.graph, taxonomy)
    try:
        known_at, valid_at = (args.at, None) if args.mode == "knowledge" else (None, args.at)
        payload = graph.technology_map(
            companies=args.company.split(",") if args.company else None,
            known_at=known_at, valid_at=valid_at,
        )
    finally:
        graph.store.close()
    if args.json:
        _print_json(payload)
        return 0
    print(f"mode: {payload['mode']}  known_at={payload['known_at']}  valid_at={payload['valid_at']}")
    print(payload["time_semantics"]["statement"])
    print()
    if not payload["topics"]:
        print("No technology branch has evidence in this view.")
        print("That is an evidence statement, not a capability statement.")
        return 0
    for topic in payload["topics"]:
        print(f"* {topic['topic_id']}  [{topic['family']}]  {topic['label_en']}")
        for company in topic["companies"]:
            products = ", ".join(product["name"] for product in company["products"][:3]) or "-"
            print(f"    {company['display_name']:<16} products={len(company['products'])} "
                  f"evidence={len(company['evidence'])} earliest={company['earliest_evidence'] or '-'}")
            print(f"        {products[:110]}")
    return 0


def cmd_compare(args) -> int:
    taxonomy = load_taxonomy()
    paths = radar_paths(args.data_dir)
    if not paths.graph.is_file():
        print(f"No technology graph at {paths.graph}. Run: python -m medradar radar advance")
        return 1
    graph = open_graph(paths.graph, taxonomy)
    try:
        known_at, valid_at = (args.at, None) if args.mode == "knowledge" else (None, args.at)
        payload = graph.company_compare(
            companies=args.company.split(",") if args.company else None,
            known_at=known_at, valid_at=valid_at,
        )
    finally:
        graph.store.close()
    if args.json:
        _print_json(payload)
        return 0
    companies = [cell["display_name"] for cell in payload["rows"][0]["cells"]] if payload["rows"] else []
    print(f"mode: {payload['mode']}  companies: {', '.join(companies)}")
    print()
    header = ["topic"] + companies
    rows = []
    for row in payload["rows"]:
        cells = []
        for cell in row["cells"]:
            cells.append(
                f"{cell['state'][:12]} c{cell['reported_capability_evidence']} "
                f"r{cell['regulatory_topic_evidence']} p{cell['publication_topic_evidence']}"
            )
        rows.append([row["topic_id"]] + cells)
    print(_table(rows, header))
    print()
    print("c = official reported capability, r = regulatory records, p = affiliated publications")
    print(payload["no_evidence_means"])
    print(payload["not_comparable_warning"])
    return 0


def cmd_backup(args) -> int:
    from .backup import backup

    paths = radar_paths(args.data_dir)
    result = backup(paths, destination=args.destination, keep=args.keep, log=print)
    if args.json:
        _print_json(result.as_dict())
    return 0 if result.manifest.get("verified") else 2


def cmd_restore_check(args) -> int:
    from .backup import restore_check

    report = restore_check(backup_path=args.backup, work_dir=args.work_dir,
                           rebuild_graph=not args.no_graph, log=print)
    if args.json:
        _print_json(report)
    return 0 if report["ok"] else 2


def cmd_reproject(args) -> int:
    """Apply the current qualification rules to observations that have no decision yet.

    Append-only: it adds ``observation_admission`` rows for the current version. It never edits or
    deletes an observation and never rewrites ``first_observed_at``.
    """
    from .engine import apply_admissions
    from .relevance import ADMISSION_VERSION, TIER_ORDER

    paths = radar_paths(args.data_dir)
    if not paths.ledger.is_file():
        print(f"No radar ledger at {paths.ledger}")
        return 1
    ledger = ObservationLedger(paths.ledger, create=False)
    total = 0
    try:
        for _ in range(400):
            applied = apply_admissions(ledger, limit=args.batch)
            if not applied:
                break
            total += applied
            if args.verbose:
                print(f"  decided {total} observations")
            if args.limit and total >= args.limit:
                print(f"stopped at --limit {args.limit}")
                break
        summary = ledger.admission_summary(ADMISSION_VERSION, days=args.days)
    finally:
        ledger.close()
    print(f"admission version : {ADMISSION_VERSION}")
    print(f"decided now       : {total}")
    print(f"views             : latest={summary['latest']} observed={summary['observed']} "
          f"archive={summary['archive']} review={summary['review']}")
    print(f"tiers             : " + ", ".join(
        f"{tier}={summary['tiers'].get(tier, 0)}" for tier in TIER_ORDER))
    return 0


def cmd_project_pma(args) -> int:
    """Copy the ledger's PMA observations into `pma_approval`, the table pages read.

    This is the incremental half of a two-path table: `tools/import_pma.py` supplies the 57,478-row
    backfill once, and this supplies the change every cycle. Both use the same key, so both are
    idempotent.

    It lives behind the CLI rather than at a path in `tools/` because the scheduler box names its
    release directories by commit hash - a projection that runs every cycle cannot live at a path
    that changes with each deploy.
    """
    import json as _json

    from .project import ProjectionError, project

    try:
        report = project(radar_paths(args.data_dir).root, args.db, dry_run=args.dry_run)
    except ProjectionError as problem:
        print(str(problem))
        return 2
    if args.json:
        print(_json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("ledger: %d observations -> %d rows, %d rejected"
              % (report["ledger_observations"], report["projected_rows"], report["rejected"]))
        for example in report["rejected_examples"]:
            print("  rejected %(official)s: %(reason)s" % example)
        if report["dry_run"]:
            print("dry run: table untouched")
        else:
            print("pma_approval %d -> %d (+%d)"
                  % (report["table_rows_before"], report["table_rows_after"], report["new_rows"]))
    return 1 if report["rejected"] else 0


def cmd_rebuild_graph(args) -> int:
    """Rebuild graph.db from radar.db into a new file, then swap it in atomically.

    Deleting the derived graph is never deleting intelligence: the observation ledger is the
    record, and this command proves the graph is a projection of it.
    """
    import os

    taxonomy = load_taxonomy()
    paths = radar_paths(args.data_dir)
    if not paths.ledger.is_file():
        print(f"No radar ledger at {paths.ledger}")
        return 1
    staged = paths.root / "graph.db.rebuild"
    if staged.exists():
        staged.unlink()
    graph = open_graph(staged, taxonomy)
    ledger = ObservationLedger(paths.ledger, create=False)
    total_materialized = 0
    errors: list[dict[str, Any]] = []
    try:
        # A rebuild must ignore the existing materialisation ledger: those rows describe what the
        # *old* graph contains. Clearing this work state makes every observation pending again;
        # it is safe because materialising is idempotent and a failed rebuild simply leaves the
        # old graph in place while the next normal advance repopulates it.
        ledger.con.execute("DELETE FROM graph_materialization")
        # Drain in batches until nothing is pending: one batch would silently stop at ``limit``
        # and leave a partial graph that looks rebuilt.
        for _ in range(200):
            step = graph.materialize(ledger, limit=args.limit, log=print)
            total_materialized += int(step["materialized"])
            errors.extend(step["errors"])
            del errors[20:]
            if int(step["materialized"]) == 0:
                break
        summary = graph.summary()
    finally:
        ledger.close()
        graph.store.close()
    if paths.graph.exists():
        os.replace(paths.graph, paths.root / "graph.db.previous")
    os.replace(staged, paths.graph)
    payload = {"materialized": total_materialized, "errors": errors,
               "nodes": summary["nodes"], "edges": summary["edges"], "graph": str(paths.graph)}
    if args.json:
        _print_json(payload)
    else:
        print(f"rebuilt {paths.graph}: {summary['nodes']} nodes / {summary['edges']} edges")
    return 0


def cmd_corroborate_doi(args) -> int:
    """Confirm PubMed works against the DOI registration agency.

    A PubMed record usually states a DOI. Asking Crossref for that exact DOI returns the
    registration record for the same work from an independent API, which is what makes the
    cross-source relation *verifiable*: the join key is the normalised DOI, and the title is
    never used as identity. The corroborating record is stored as its own observation, so the
    two sources remain separable and the second one is genuine corroboration rather than a merge.
    """
    from urllib.parse import quote

    from .adapters.crossref import WORKS, CrossrefAdapter, _record_from_item
    from .classify import RuleMapper, publication_relevance
    from .scheduler import build_fetcher

    taxonomy = load_taxonomy()
    paths, ledger, graph = _open(args)
    fetcher = build_fetcher(taxonomy, max_requests=args.max_requests)
    mapper = RuleMapper(taxonomy)
    adapter = CrossrefAdapter(taxonomy)
    attempted = corroborated = rejected = failed = 0
    failures: list[dict[str, Any]] = []
    try:
        rows = ledger.raw(
            "SELECT i.observation_id, i.value AS doi, o.discovery_phase"
            " FROM observation_identifier i JOIN observation o USING(observation_id)"
            " WHERE i.source='pubmed' AND i.kind='DOI'"
            "   AND NOT EXISTS (SELECT 1 FROM observation_identifier c"
            "                   WHERE c.kind='DOI' AND c.value=i.value"
            "                     AND c.observation_id<>i.observation_id)"
            " ORDER BY o.first_observed_at DESC, i.value LIMIT ?",
            (int(args.limit),),
        )
        run_id = "corroborate-doi:" + str(int(__import__("time").time()))
        for row in rows:
            doi = str(row["doi"])
            attempted += 1
            try:
                payload = fetcher.get_json(f"{WORKS}/{quote(doi, safe='')}")
            except Exception as error:  # noqa: BLE001 - one DOI must not stop the batch
                failed += 1
                failures.append({"doi": doi, "error": f"{type(error).__name__}: {error}"[:200]})
                continue
            message = (payload or {}).get("message") if isinstance(payload, dict) else None
            if not isinstance(message, dict):
                failed += 1
                failures.append({"doi": doi, "error": "no registration record returned"})
                continue
            record = _record_from_item(message)
            if record is None or str(record.payload.get("doi") or "").lower() != doi.lower():
                rejected += 1
                failures.append({"doi": doi, "error": "registration record does not match the DOI"})
                continue
            mapping = mapper.map(record)
            accepted, reason = publication_relevance(mapping)
            if not accepted:
                rejected += 1
                failures.append({"doi": doi, "error": str(reason)[:200]})
                continue
            outcome = ledger.record_observation(
                record, mapping, run_id=run_id, adapter_version=adapter.adapter_version,
                mapping_version=mapping.method_version, phase=str(row["discovery_phase"]),
            )
            corroborated += 1 if outcome.is_new or outcome.is_updated else 0
        advanced = advance(ledger, graph, taxonomy, log=print)
    finally:
        graph.store.close()
        ledger.close()
    report = {
        "attempted": attempted,
        "corroborated": corroborated,
        "rejected_or_incompatible": rejected,
        "failed": failed,
        "failures": failures[:10],
        "advance": advanced,
        "note": (
            "Each Crossref record is a second, independent observation of the same work, joined "
            "later by exact normalised DOI equality. Nothing was merged and no title was used."
        ),
    }
    if args.json:
        _print_json(report)
    else:
        print(f"attempted={attempted} corroborated={corroborated} rejected={rejected} failed={failed}")
        print(report["note"])
    return 0


def cmd_watch(args) -> int:
    taxonomy = load_taxonomy()
    paths, ledger, graph = _open(args)
    scheduler = RadarScheduler(paths, ledger, graph, taxonomy,
                               sources=args.source.split(",") if args.source else None,
                               ai_enabled=not args.no_ai)
    try:
        result = scheduler.watch(interval_seconds=args.interval, max_cycles=args.cycles)
    finally:
        graph.store.close()
        ledger.close()
    print(json.dumps({"cycles": result["cycles"], "stopped": result["stopped"]}, indent=2))
    return 0


def cmd_verify(args) -> int:
    taxonomy = load_taxonomy()
    paths = radar_paths(args.data_dir)
    if not paths.ledger.is_file():
        print(f"No radar ledger at {paths.ledger}")
        return 1
    ledger = ObservationLedger(paths.ledger, create=False, read_only=True)
    try:
        consistency = ledger.consistency_check()
        latency = detection_latency(ledger)
        counts = ledger.counts().__dict__ if hasattr(ledger.counts(), "__dict__") else {}
    finally:
        ledger.close()
    graph_info = None
    if paths.graph.is_file():
        graph = open_graph(paths.graph, taxonomy)
        try:
            graph_info = graph.summary()
        finally:
            graph.store.close()
    payload = {"consistency": consistency, "latency": latency, "counts": counts,
               "graph": graph_info}
    if args.json:
        _print_json(payload)
    else:
        print("integrity: " + ("OK" if consistency["ok"] else "FAILED"))
        for problem in consistency["problems"]:
            print(f"  - {problem}")
        print(f"counts: {consistency['counts']}")
        print(f"latency exact median: {latency['exact_median_hours']} h "
              f"({latency['exact_samples']} exact samples, {latency['approximate_samples']} approximate)")
        if graph_info:
            print(f"graph: {graph_info['nodes']} nodes / {graph_info['edges']} edges")
            print(f"confirmations: {graph_info['confirmations']}")
    return 0 if consistency["ok"] else 2


def cmd_ai(args) -> int:
    from . import ai as ai_package

    taxonomy = load_taxonomy()
    paths = radar_paths(args.data_dir)
    if args.action == "status":
        ledger = ObservationLedger(paths.ledger, create=False, read_only=True) if paths.ledger.is_file() else None
        if ledger is None:
            print("No radar ledger yet.")
            return 1
        try:
            payload = {
                "queue": ledger.queue_summary(),
                "ai_state": ledger.get_runtime("ai_state", {}),
                "candidates": ledger.ai_stats(),
                "model_path": str(ai_package.default_model_path() or "not found"),
            }
        finally:
            ledger.close()
        _print_json(payload)
        return 0
    if args.action == "candidates":
        ledger = ObservationLedger(paths.ledger, create=False, read_only=True)
        try:
            from .ai.evaluate import build_candidate_set

            _print_json(build_candidate_set(ledger, limit=args.limit))
        finally:
            ledger.close()
        return 0
    if args.action == "cancel":
        ledger = ObservationLedger(paths.ledger)
        try:
            result = ledger.cancel_ai_backlog(args.reason or "AI stage disabled by policy")
        finally:
            ledger.close()
        _print_json(result)
        return 0
    if args.action == "run":
        ledger = ObservationLedger(paths.ledger)
        try:
            result = ai_package.run_batch(ledger, taxonomy, limit=args.limit, model_path=args.model)
            ledger.set_runtime("ai_state", result)
        finally:
            ledger.close()
        _print_json({key: value for key, value in result.items() if key != "results"})
        return 0
    if args.action == "eval":
        ledger = ObservationLedger(paths.ledger, create=False, read_only=True)
        try:
            from .ai.evaluate import load_eval_set, run_evaluation

            eval_path = args.eval_set or str(Path(__file__).resolve().parents[2] /
                                             "config" / "radar" / "ai_eval_set.json")
            report = run_evaluation(ledger, taxonomy, load_eval_set(eval_path), model_path=args.model)
        finally:
            ledger.close()
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                      encoding="utf-8")
            print(f"wrote {args.out}")
        _print_json({key: value for key, value in report.items() if key != "items"})
        return 0
    raise SystemExit(f"unknown ai action {args.action!r}")


def cmd_export(args) -> int:
    taxonomy = load_taxonomy()
    paths = radar_paths(args.data_dir)
    output = Path(args.out)
    output.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {"generated_at": None, "root": str(paths.root)}
    if paths.graph.is_file():
        graph = open_graph(paths.graph, taxonomy)
        try:
            payload["technology_map"] = graph.technology_map()
            payload["compare"] = graph.company_compare()
            payload["graph_summary"] = graph.summary()
        finally:
            graph.store.close()
    if paths.ledger.is_file():
        ledger = ObservationLedger(paths.ledger, create=False, read_only=True)
        try:
            rows, total = ledger.feed(limit=args.limit)
            payload["feed"] = {"total": total, "items": rows}
            payload["health"] = system_status(ledger, None, taxonomy)
        finally:
            ledger.close()
    import datetime

    payload["generated_at"] = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    target = output / "radar_export.json"
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str) + "\n",
                      encoding="utf-8")
    print(f"wrote {target}")
    return 0


def cmd_digest(args) -> int:
    """Print the daily digest, and deliver it when a channel is configured."""
    from .deliver import deliver, render_text
    from .digest import digest as build_digest
    from .human import HumanStore

    paths = radar_paths(args.data_dir)
    if not paths.ledger.is_file():
        print("radar: no ledger at %s" % paths.ledger, file=sys.stderr)
        return 2
    ledger = ObservationLedger(paths.ledger, create=False, read_only=True)
    try:
        payload = build_digest(ledger, hours=args.hours, limit=args.limit)
    finally:
        ledger.close()

    text = render_text(payload, lang=args.lang)
    if args.format == "json":
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    else:
        print(text)

    channels: dict[str, Any] = {}
    if args.webhook:
        channels["webhook"] = args.webhook
    if args.smtp_host:
        channels["smtp"] = {
            "host": args.smtp_host,
            "port": args.smtp_port,
            "sender": args.smtp_from,
            "recipients": [item.strip() for item in (args.smtp_to or "").split(",") if item.strip()],
            "username": args.smtp_user,
            # A password on the command line ends up in ps output and shell history; the
            # environment variable is the supported way to pass one.
            "password": os.environ.get("MEDRADAR_SMTP_PASSWORD"),
            "starttls": not args.smtp_no_starttls,
        }
    dry_run = bool(args.dry_run) or not channels
    if dry_run and not channels:
        print("(no channel configured: dry run, nothing was sent)", file=sys.stderr)
    store = HumanStore(str(paths.human))
    try:
        outcome = deliver(payload, human=store, channels=channels, lang=args.lang,
                          dry_run=dry_run)
    finally:
        store.close()
    if not dry_run:
        for result in outcome.get("results", []):
            status = "ok" if result.get("ok") else "FAILED"
            print("%s: %s %s" % (result.get("channel"), status,
                                 result.get("error") or ""), file=sys.stderr)
        if any(not result.get("ok") for result in outcome.get("results", [])):
            return 1
    return 0

# ------------------------------------------------------------------------ parser
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="medradar radar",
                                     description="RADAR-001 live intelligence and technology graph.")
    parser.add_argument("--data-dir", default=None, help="radar data directory")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="create the radar store and print the active registry")
    init.set_defaults(func=cmd_init)

    run = sub.add_parser("run", help="perform a real incremental check of the sources")
    run.add_argument("--source", default=None, help="comma-separated source ids")
    run.add_argument("--limit", type=int, default=0)
    run.add_argument("--max-requests", type=int, default=400)
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--no-ai", action="store_true",
                     help="do not queue enrichment work (AI is disabled on this host)")
    run.add_argument("--backfill-reason", default=None,
                     help="import a historical inventory on purpose; every observation is"
                          " recorded as BACKFILLED with this reason and never as new news")
    run.add_argument("--json", action="store_true")
    run.set_defaults(func=cmd_run)

    brief = sub.add_parser(
        "brief",
        help="render the weekly brief: archive / candidate / deliverable intelligence",
    )
    brief.add_argument("--since", default=None, help="window start (YYYY-MM-DD), default 7 days ago")
    brief.add_argument("--until", default=None, help="window end (YYYY-MM-DD), default today")
    brief.add_argument("--max-items", type=int, default=15, help="maximum deliverable items")
    brief.add_argument("--output", default=None, help="write the Markdown brief to this path")
    brief.add_argument("--json", action="store_true", help="print the structured brief and metrics")
    brief.add_argument("--metrics", action="store_true", help="print the pilot metrics as JSON")
    brief.add_argument("--review", default=None, help="JSON object: event identity -> review state")
    brief.add_argument("--reference", default=None, help="JSON array of independently found events")
    brief.add_argument("--feedback", default=None, help="JSON array of user verdicts")
    brief.add_argument("--with-index", action="store_true",
                       help="include the per-event view index (for the metric script)")
    brief.set_defaults(func=cmd_brief)

    adv = sub.add_parser("advance", help="resolve, link and publish pending observations")
    adv.add_argument("--limit", type=int, default=400)
    adv.set_defaults(func=cmd_advance)

    status = sub.add_parser("status", help="source status, latency, backlog and integrity")
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=cmd_status)

    feed = sub.add_parser("feed", help="print the latest intelligence events")
    feed.add_argument("--limit", type=int, default=10)
    feed.add_argument("--source", default=None)
    feed.add_argument("--organization", default=None)
    feed.add_argument("--topic", default=None)
    feed.add_argument("--json", action="store_true")
    feed.set_defaults(func=cmd_feed)

    techmap = sub.add_parser("map", help="print the company technology tree")
    techmap.add_argument("--company", default=None)
    techmap.add_argument("--mode", choices=["public", "knowledge"], default="public")
    techmap.add_argument("--at", default=None)
    techmap.add_argument("--json", action="store_true")
    techmap.set_defaults(func=cmd_map)

    compare = sub.add_parser("compare", help="compare evidence coverage across companies")
    compare.add_argument("--company", default=None)
    compare.add_argument("--mode", choices=["public", "knowledge"], default="public")
    compare.add_argument("--at", default=None)
    compare.add_argument("--json", action="store_true")
    compare.set_defaults(func=cmd_compare)

    watch = sub.add_parser("watch", help="run the scheduler loop")
    watch.add_argument("--interval", type=float, default=300.0)
    watch.add_argument("--cycles", type=int, default=None)
    watch.add_argument("--source", default=None)
    watch.add_argument("--no-ai", action="store_true")
    watch.set_defaults(func=cmd_watch)

    corroborate = sub.add_parser(
        "corroborate-doi",
        help="confirm PubMed works against Crossref by exact DOI (stores a second observation)",
    )
    corroborate.add_argument("--limit", type=int, default=50)
    corroborate.add_argument("--max-requests", type=int, default=200)
    corroborate.add_argument("--json", action="store_true")
    corroborate.set_defaults(func=cmd_corroborate_doi)

    backup_cmd = sub.add_parser("backup", help="consistent online backup of radar.db, verified")
    backup_cmd.add_argument("--destination", default=None)
    backup_cmd.add_argument("--keep", type=int, default=14)
    backup_cmd.add_argument("--json", action="store_true")
    backup_cmd.set_defaults(func=cmd_backup)

    restore = sub.add_parser("restore-check",
                             help="restore a backup into an isolated directory and rebuild the graph")
    restore.add_argument("--backup", required=True)
    restore.add_argument("--work-dir", required=True)
    restore.add_argument("--no-graph", action="store_true")
    restore.add_argument("--json", action="store_true")
    restore.set_defaults(func=cmd_restore_check)

    reproject = sub.add_parser(
        "reproject",
        help="apply the current qualification rules as an append-only admission projection")
    reproject.add_argument("--limit", type=int, default=0)
    reproject.add_argument("--batch", type=int, default=500)
    reproject.add_argument("--days", type=int, default=14)
    reproject.add_argument("--verbose", action="store_true")
    reproject.set_defaults(func=cmd_reproject)

    rebuild = sub.add_parser("rebuild-graph", help="rebuild graph.db from radar.db atomically")
    rebuild.add_argument("--limit", type=int, default=5000)
    rebuild.add_argument("--json", action="store_true")
    rebuild.set_defaults(func=cmd_rebuild_graph)

    project_cmd = sub.add_parser(
        "project-pma",
        help="copy openfda_pma observations from the ledger into pma_approval")
    project_cmd.add_argument("--db", required=True,
                             help="reference store holding pma_approval")
    project_cmd.add_argument("--dry-run", action="store_true")
    project_cmd.add_argument("--json", action="store_true")
    project_cmd.set_defaults(func=cmd_project_pma)

    verify = sub.add_parser("verify", help="integrity, latency and graph audit")
    verify.add_argument("--json", action="store_true")
    verify.set_defaults(func=cmd_verify)

    ai = sub.add_parser("ai", help="local enrichment worker")
    ai.add_argument("action", choices=["run", "status", "eval", "candidates", "cancel"])
    ai.add_argument("--limit", type=int, default=8)
    ai.add_argument("--model", default=None)
    ai.add_argument("--eval-set", default=None)
    ai.add_argument("--out", default=None)
    ai.add_argument("--reason", default=None, help="why the backlog is being retired")
    ai.set_defaults(func=cmd_ai)

    export = sub.add_parser("export", help="export a JSON snapshot for review")
    export.add_argument("--out", default="out/radar")
    export.add_argument("--limit", type=int, default=100)
    export.set_defaults(func=cmd_export)

    digest = sub.add_parser("digest", help="print the daily digest and optionally deliver it")
    digest.add_argument("--hours", type=int, default=24)
    digest.add_argument("--limit", type=int, default=5)
    digest.add_argument("--format", choices=("text", "json"), default="text")
    digest.add_argument("--lang", choices=("zh", "en"), default="zh")
    digest.add_argument("--webhook", default=None, help="POST a Slack-compatible JSON body here")
    digest.add_argument("--smtp-host", default=None)
    digest.add_argument("--smtp-port", type=int, default=587)
    digest.add_argument("--smtp-from", default=None)
    digest.add_argument("--smtp-to", default=None, help="comma-separated recipients")
    digest.add_argument("--smtp-user", default=None)
    digest.add_argument("--smtp-no-starttls", action="store_true")
    digest.add_argument("--dry-run", action="store_true",
                        help="build the digest but send nothing (the default without a channel)")
    digest.set_defaults(func=cmd_digest)

    # Round 725. L3: discovery -> research task -> research record. Two commands, deliberately separate:
    # enqueue decides what deserves research (and refuses to queue anything when no node is alive),
    # run executes one batch and writes an evidence-backed record.
    research_enqueue = sub.add_parser(
        "research-enqueue",
        help="turn events that name a submission number into research tasks")
    research_enqueue.add_argument("--limit", type=int, default=20)
    research_enqueue.add_argument("--days", type=int, default=30)
    research_enqueue.add_argument("--node", default="tc-scheduler",
                                  help="node id that owns the queue lease (a heartbeat is written)")
    research_enqueue.add_argument("--subject", default=None,
                                  help="强制重排一个主体（不要求它有窗口内的事件）——重渲染档时用")
    research_enqueue.add_argument("--json", action="store_true")
    research_enqueue.set_defaults(func=cmd_research_enqueue)

    research_run = sub.add_parser(
        "research-run",
        help="claim one batch of research tasks and write an evidence-backed record for each")
    research_run.add_argument("--limit", type=int, default=3)
    research_run.add_argument("--node", default="tc-scheduler")
    research_run.add_argument("--reference", default="/srv/medradar/reference_slim.db")
    research_run.add_argument("--json", action="store_true")
    research_run.set_defaults(func=cmd_research_run)

    research_refresh = sub.add_parser(
        "research-refresh",
        help="re-render stored research reports (latest per subject) from current data")
    research_refresh.add_argument("--limit", type=int, default=50)
    research_refresh.add_argument("--subject", default=None)
    research_refresh.add_argument("--reference", default="/srv/medradar/reference_slim.db")
    research_refresh.add_argument("--oldest", action="store_true",
                                  help="refresh the oldest reports first (rotation)")
    research_refresh.add_argument("--json", action="store_true")
    research_refresh.set_defaults(func=cmd_research_refresh)

    research_audit = sub.add_parser(
        "research-audit",
        help="how much of the event stream is research-addressable, and what the queue holds")
    research_audit.add_argument("--days", type=int, default=30)
    research_audit.add_argument("--json", action="store_true")
    research_audit.set_defaults(func=cmd_research_audit)

    # Round 730 (EVOLUTION-002 R11). L5's first layer: which of the changes we found belong to one R&D
    # direction. The words are published with every result, because a reader is entitled to know what
    # "relevant to patient monitoring" was taken to mean.
    specialty = sub.add_parser(
        "specialty-digest",
        help="events in one R&D direction, matched by a published word list")
    specialty.add_argument("--specialty", default="all",
                           help="patient_monitoring | respiratory_anesthesia | cardiovascular | all")
    specialty.add_argument("--days", type=int, default=7)
    specialty.add_argument("--limit", type=int, default=20)
    specialty.add_argument("--json", action="store_true")
    specialty.set_defaults(func=cmd_specialty_digest)
    return parser


def cmd_research_enqueue(args) -> int:
    """Events -> research tasks. Refuses to queue when nothing can consume the queue."""
    paths = radar_paths(args.data_dir)
    ensure_research_tables(paths.ledger)
    forced = getattr(args, "subject", None)
    existing = research_queue.task_subjects(str(paths.ledger))
    items = research_candidates(paths.ledger, limit=args.limit, since_days=args.days,
                                exclude_subjects=existing, include_strategic=True)
    if forced:
        # **重渲染档不该依赖「窗口内有没有新事件」。** 实测 2026-12-12：`K263887` 已抽出规格数值，
        # 但重排时 `research-enqueue` 找不到候选（它 90 天内没有新事件），于是那份档案永远停在旧样子。
        # 显式给 `--subject` 时直接排它，label 写明这是人工重排，读者一眼能看出它不是事件驱动。
        items = [{"subject": forced, "title": f"{forced}（人工重排）", "priority": 1,
                  "event_id": None, "event_type": "manual_rerun", "event_date": None,
                  "source_id": "manual"}] + [item for item in items if item["subject"] != forced]
    research_queue.heartbeat(str(paths.ledger), args.node, note="research-enqueue")
    queued, already, refused = [], [], []
    for item in items:
        task_kind = item.get("kind") or "device_research"
        outcome = research_queue.enqueue(
            str(paths.ledger), kind=task_kind, subject=item["subject"],
            label=item["title"][:200], mode="live", priority=item["priority"],
            payload={"event_id": item["event_id"], "event_type": item["event_type"],
                     "event_date": item["event_date"], "source_id": item["source_id"]},
            dedupe_key=f"{task_kind}|{item['subject']}|live")
        (queued if outcome.reason == "queued" else already if outcome.ok else refused).append(
            {"subject": item["subject"], "reason": outcome.reason})
    backlog = research_queue.backlog(str(paths.ledger))
    result = {"candidates": len(items), "queued": len(queued), "already_queued": len(already),
              "refused": len(refused), "backlog": backlog, "refusals": refused[:5]}
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"候选事件 {result['candidates']} 条 → 新任务 {result['queued']} · "
              f"已存在 {result['already_queued']} · 被拒 {result['refused']}")
        for row in backlog.get("by_state", {}).items():
            print(f"  {row[0]:<10s}{row[1]:>6d}")
        print(f"活跃研究节点：{backlog.get('live_nodes')}")
        if refused:
            print(f"被拒原因：{refused[0]['reason'][:120]}")
    return 0


def cmd_research_refresh(args) -> int:
    """第 357 轮：已存的研究报告按当前数据重生成（每个 subject 取最新一条）。"""
    paths = radar_paths(args.data_dir)
    ensure_research_tables(paths.ledger)
    result = refresh_reports(paths.ledger, args.reference,
                             limit=args.limit, subject=args.subject or "",
                             oldest_first=bool(getattr(args, "oldest", False)))
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"候选 {result['candidates']} 条 → 重生成 {result['regenerated']} · "
              f"失败 {result['failed']}")
        for item in result["items"]:
            if item.get("error"):
                print("  失败:", item["subject"], item["error"][:200])
    return 1 if result["failed"] else 0


def _run_research_task_with_retry(paths: Any, args: Any, task: dict[str, Any]) -> dict[str, Any]:
    """Run one claimed task, retrying only transient SQLite open/lock errors.

    Building a record is read-only and saving uses ``INSERT OR REPLACE``, so repeating the original
    task is safe.  The queue claim already counted one attempt; these short infrastructure retries
    deliberately do not consume the task's failure budget.  Non-transient and persistent errors
    propagate to the existing fail-fast handler.
    """
    is_event = task.get("kind") == "event_research"
    report_kind = "event" if is_event else "device"
    retries = len(_RESEARCH_RETRY_DELAYS)
    for attempt in range(retries + 1):
        try:
            if is_event:
                record = event_research(paths.ledger, args.reference, task["subject"],
                                        title=task.get("label") or "")
            else:
                record = research_subject(paths.ledger, args.reference, task["subject"],
                                          title=task.get("label") or "")
            report_id = save_report(paths.ledger, record, task_id=task["task_id"], kind=report_kind)
            result = {"report_id": report_id, "facts": record.facts_count,
                      "gaps": record.gaps_count, "evidence": record.evidence_count}
            research_queue.report(str(paths.ledger), task_id=task["task_id"], node_id=args.node,
                                  ok=True, result=result)
            return {"subject": task["subject"], **result}
        except sqlite3.OperationalError as error:
            text = str(error).lower()
            transient = any(marker in text for marker in _RESEARCH_TRANSIENT_SQLITE_MARKERS)
            if not transient or attempt >= retries:
                raise
            delay = float(_RESEARCH_RETRY_DELAYS[attempt])
            print(f"  SQLite瞬时错误，原任务退避重试 {attempt + 1}/{retries}："
                  f"{task['subject']} · {error}"[:300])
            if delay > 0:
                time.sleep(delay)
    raise AssertionError("unreachable")


def cmd_research_run(args) -> int:
    """Claim and execute. One record per task, written whether or not the evidence was there.

    Return nonzero when a task fails and the batch stops early, so systemd and operators do not
    mistake a partial pass for a completed one.  The queue report and final backlog are still
    emitted before returning, in both text and JSON modes.  An empty queue is a successful pass.
    """
    paths = radar_paths(args.data_dir)
    ensure_research_tables(paths.ledger)
    reports = []
    failed = False
    for _ in range(max(0, int(args.limit))):
        claimed = research_queue.claim(str(paths.ledger), node_id=args.node)
        if not claimed.ok or not claimed.task:
            break
        task = claimed.task
        try:
            reports.append(_run_research_task_with_retry(paths, args, task))
        except Exception as error:  # noqa: BLE001 - a failed task must not stop the batch
            research_queue.report(str(paths.ledger), task_id=task["task_id"], node_id=args.node,
                                  ok=False, error=f"{type(error).__name__}: {error}"[:400])
            reports.append({"subject": task["subject"], "error": f"{type(error).__name__}: {error}"[:200]})
            failed = True
            # Round 725. **Stop the batch on a failure.** `report(ok=False)` returns the task to PENDING, so the
            # next `claim()` hands back the same row - measured on production: one broken task consumed all three
            # attempts of a `--limit 3` batch and the other 19 tasks never ran. The failure is the batch's
            # finding; draining the queue behind it only hides which task is broken.
            print(f"  失败即停：{task['subject']} · {type(error).__name__}: {error}"[:300])
            break
    if args.json:
        print(json.dumps({"reports": reports,
                          "backlog": research_queue.backlog(str(paths.ledger))},
                         indent=2, ensure_ascii=False))
    else:
        print(f"本轮研究 {len(reports)} 条")
        for row in reports:
            if "error" in row:
                print(f"  {row['subject']}: 失败 {row['error']}")
            else:
                print(f"  {row['subject']}: 事实 {row['facts']} · 缺口 {row['gaps']} · "
                      f"证据 {row['evidence']} → {row['report_id']}")
        backlog = research_queue.backlog(str(paths.ledger))
        print(f"队列：{backlog.get('by_state', {})} · 活跃节点 {backlog.get('live_nodes')}")
    return 1 if failed else 0


def cmd_research_audit(args) -> int:
    """The number that bounds L3: how much of the event stream a research record can be keyed on.

    Two paths, and the readout names both: a submission number (`device_research`) and a strategic event
    keyed by its own `event_id` (`event_research`). Before this split the command reported only the first,
    so it printed 0 addressable on the very procurement award the queue was draining.
    """
    paths = radar_paths(args.data_dir)
    stats = research_statistics(paths.ledger, since_days=args.days)
    stats["queue"] = research_queue.backlog(str(paths.ledger))
    if args.json:
        print(json.dumps(stats, indent=2, ensure_ascii=False))
    else:
        print(f"窗口 {stats['window_days']} 天：事件 {stats['events']:,} 条，"
              f"其中 {stats['with_subject']:,} 条（{stats['addressable_rate']:.1%}）"
              f"提到可研究的提交号，涉及 {stats['subjects']:,} 个提交号")
        print(f"  另有 {stats['strategic']:,} 条无提交号但可进入事件研究（event_research）；"
              f"可研究合计 {stats['with_subject'] + stats['strategic']:,} 条"
              f"（{stats['researchable_rate']:.1%}），无法下钻 {stats['no_subject']:,} 条")
        if stats.get("duplicate_accession"):
            print(f"  其中 {stats['duplicate_accession']:,} 条是同一份披露的重复抽取行"
                  "（队列只研究最早一行），不计入可研究")
        # The two breakdowns are printed separately and labelled: `by_kind` covers the
        # submission-number path only, `strategic_by_kind` the event_research path. Printing one
        # unlabelled list under the combined total let a reader take it for the whole population.
        if stats["by_kind"]:
            print(f"  提交号路径按类型（{stats['with_subject']:,} 条）：")
            for kind, count in sorted(stats["by_kind"].items(), key=lambda kv: -kv[1]):
                print(f"    {kind:<22s}{count:>6d}")
        if stats.get("strategic_by_kind"):
            print(f"  事件研究路径按类型（{stats['strategic']:,} 条）：")
            for kind, count in sorted(stats["strategic_by_kind"].items(), key=lambda kv: -kv[1]):
                print(f"    {kind:<22s}{count:>6d}")
        queue = stats["queue"]
        print(f"队列：{queue.get('by_state', {})} · 活跃节点 {queue.get('live_nodes')}")
    return 0


def cmd_specialty_digest(args) -> int:
    """One R&D direction, one window, and the words that decided it."""
    from .specialties import BY_KEY, SPECIALTIES, digests

    paths = radar_paths(args.data_dir)
    keys = None if args.specialty == "all" else [args.specialty]
    if keys and keys[0] not in BY_KEY:
        print(f"unknown specialty {keys[0]!r}; known: {', '.join(s.key for s in SPECIALTIES)}")
        return 2
    results = digests(paths.ledger, days=args.days, limit=args.limit, keys=keys)
    if args.json:
        print(json.dumps([result.as_dict() for result in results], indent=2, ensure_ascii=False))
        return 0
    for result in results:
        print(f"\n== {result.specialty.label} · 近 {result.window_days} 天 · "
              f"扫描 {result.scanned} 条 · 命中 {result.count} 条 ==")
        print(f"   问题：{result.specialty.question}")
        if not result.items:
            print("   这个窗口里没有匹配到——是「没有匹配」，不是「这个方向没有变化」。")
            continue
        for item in result.items:
            words = "/".join(item["matched_words"])
            print(f"   {item['date'] or item['detected_at'][:10]} [{item['event_type']}] "
                  f"{item['title'][:90]}  ({words})")
        print(f"   分布：{result.by_type()}")
    print("\n词表随结果公布：匹配只按标题，不做重要性评分。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except TaxonomyError as error:
        print(f"radar configuration error: {error}", file=sys.stderr)
        return 2
    except FileNotFoundError as error:
        print(f"radar data error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
