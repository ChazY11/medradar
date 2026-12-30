#!/usr/bin/env python3
"""Bounded, guarded backfill for MAUDE gaps referenced by safety events.

2026-12-30 production read-only census: 199 safety events reference an MDR report
absent from ``observation``; all 199/199 were still retrievable from openFDA.
This is a collection gap, not a key-scheme or upstream-withdrawal problem.

The default is a read-only plan.  A real write requires both ``--apply`` and a
new ``--backup NEW_PATH``.  A complete SQLite backup must pass
``PRAGMA quick_check=ok`` before the first write.  Each missing report goes
through the ledger's normal ``record_observation()`` path with
``origin=BACKFILLED`` and an explicit reason, so ``first_observed_at`` is the
real time it was recovered, never a fabricated historical timestamp.

Only the requested MDR observations are written.  Existing observations are
kept (record_observation is idempotent); existing intel_event rows are never
modified.  Any fetch, mapping, ledger or post-verification failure restores the
backup and closes the run without leaving a partial commit.

    # read-only plan (does not call upstream or write disk)
    python tools/ops/maude_backfill.py --radar-dir /srv/medradar/data/radar

    # approved operator write
    python tools/ops/maude_backfill.py --radar-dir /srv/medradar/data/radar \\
        --apply --backup /srv/medradar/data/radar/radar.before-maude-gap.db
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Mapping

API = "https://api.fda.gov/device/event.json"
_KEY = re.compile(r"mdr_report_key[:=]\s*(\d{6,10})")
REASON = "event_observation_gap: a safety_event references this MDR but no observation row existed"


def unpaired_maude_keys(ledger_path: Path) -> list[str]:
    """Distinct MDR keys referenced by MAUDE safety events but absent as ``mdr:<key>``."""
    connection = sqlite3.connect(f"file:{Path(ledger_path).as_posix()}?mode=ro", uri=True, timeout=30)
    try:
        events = connection.execute(
            "SELECT evidence_json, title FROM intel_event"
            " WHERE event_type = 'safety_event' AND source_id = 'openfda_maude'").fetchall()
        missing: list[str] = []
        seen: set[str] = set()
        for evidence, title in events:
            match = _KEY.search(str(evidence or "")) or _KEY.search(str(title or ""))
            if not match:
                continue
            key = match.group(1)
            if key in seen:
                continue
            if connection.execute("SELECT 1 FROM observation WHERE source_record_id = ? LIMIT 1",
                                  ("mdr:" + key,)).fetchone() is None:
                seen.add(key)
                missing.append(key)
        return missing
    finally:
        connection.close()


def fetch_raw(key: str, *, timeout: int = 25) -> dict | None:
    """Fetch one official openFDA MAUDE report, or None on transport/format miss."""
    url = API + "?search=mdr_report_key:" + urllib.parse.quote(key) + "&limit=1"
    request = urllib.request.Request(url, headers={"User-Agent": "MedRadarDataBot/2.0 (+https://medradar.icu)"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    results = payload.get("results") or []
    return results[0] if results else None


def _quick_check(path: Path) -> str:
    con = sqlite3.connect(f"file:{Path(path).resolve().as_posix()}?mode=ro", uri=True, timeout=30)
    try:
        rows = [str(row[0]) for row in con.execute("PRAGMA quick_check")]
        return "; ".join(rows) if rows else "no-result"
    finally:
        con.close()


def _backup(db: Path, backup: Path) -> None:
    backup.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{db.resolve().as_posix()}?mode=ro", uri=True, timeout=30)
    dst = sqlite3.connect(str(backup))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def _restore(db: Path, backup: Path) -> None:
    src = sqlite3.connect(f"file:{backup.resolve().as_posix()}?mode=ro", uri=True, timeout=30)
    dst = sqlite3.connect(str(db), timeout=30)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def run(
    radar_dir: str | Path,
    *,
    apply: bool = False,
    backup: str | Path | None = None,
    limit: int = 0,
    sleep: float = 0.35,
    fetcher: Callable[[str], Mapping[str, Any] | None] | None = None,
) -> dict[str, Any]:
    """Plan by default; guarded apply only with a new backup path.

    ``fetcher`` is injectable for offline tests.  It returns the same raw mapping
    as openFDA's ``results[0]``; the production default is :func:`fetch_raw`.
    """
    ledger_path = Path(radar_dir) / "radar.db"
    if not ledger_path.is_file():
        raise FileNotFoundError(f"找不到账本 {ledger_path}")
    if limit < 0:
        raise ValueError("limit must be >= 0")
    if sleep < 0:
        raise ValueError("sleep must be >= 0")
    if apply and backup is None:
        raise ValueError("apply requires a new backup path")
    if backup is not None and not apply:
        raise ValueError("backup requires --apply")
    backup_path = Path(backup).resolve() if backup is not None else None
    if apply and backup_path is not None and backup_path.exists():
        raise FileExistsError(f"backup path already exists: {backup_path}")

    keys = unpaired_maude_keys(ledger_path)
    plan = keys[:limit] if limit else keys
    counters = {"records_seen": 0, "records_new": 0, "records_updated": 0,
                "records_unchanged": 0, "records_failed": 0}
    result: dict[str, Any] = {
        "mode": "apply" if apply else "dry-run",
        "db": str(ledger_path.resolve()),
        "pending_before": len(keys), "planned": len(plan),
        "planned_keys": plan, "db_written": False,
        "backup_path": None, "backup_quick_check": None,
        **counters,
        "missing_after": len(keys), "idempotent": not keys,
    }
    if not apply or not plan:
        return result

    assert backup_path is not None
    _backup(ledger_path, backup_path)
    check = _quick_check(backup_path)
    if check != "ok":
        raise RuntimeError(f"backup quick_check failed: {check}")
    result["backup_path"] = str(backup_path)
    result["backup_quick_check"] = check

    repo = Path(__file__).resolve().parents[2]
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    ledger = None
    try:
        from medradar.radar.adapter import CollectContext
        from medradar.radar.adapters.maude import MaudeAdapter
        from medradar.radar.ledger import ObservationLedger
        from medradar.radar.records import ORIGIN_BACKFILLED, PHASE_BACKFILL, RUN_OK

        from medradar.radar.taxonomy import load_taxonomy

        taxonomy = load_taxonomy()
        adapter = MaudeAdapter(taxonomy)
        ledger = ObservationLedger(ledger_path, create=False)
        run_id = ledger.start_run(adapter.source_id, trigger="backfill",
                                  adapter_version=adapter.adapter_version)
        ctx = CollectContext(fetcher=None, ledger=ledger, run_id=run_id, trigger="backfill",
                             adapter_version=adapter.adapter_version, origin=ORIGIN_BACKFILLED,
                             backfill_reason=REASON, phase=PHASE_BACKFILL)
        fetch = fetcher or fetch_raw
        for index, key in enumerate(plan, start=1):
            raw = fetch(key)
            if raw is None:
                raise RuntimeError(f"upstream returned nothing for mdr:{key}")
            if str(raw.get("mdr_report_key") or "").strip() != key:
                raise RuntimeError(f"upstream returned a different mdr_report_key for mdr:{key}")
            record = adapter._record(raw)
            if record is None:
                raise RuntimeError(f"adapter produced no record for mdr:{key}")
            mapping = adapter.map_record(record, ctx)
            outcome = ledger.record_observation(
                record, mapping, run_id=run_id, adapter_version=adapter.adapter_version,
                origin=ORIGIN_BACKFILLED, backfill_reason=REASON, phase=PHASE_BACKFILL)
            counters["records_seen"] += 1
            state = getattr(outcome, "state", "")
            if state == "NEW":
                counters["records_new"] += 1
            elif state == "UPDATED":
                counters["records_updated"] += 1
            else:
                counters["records_unchanged"] += 1
            if sleep:
                time.sleep(sleep)
        ledger.finish_run(run_id, status=RUN_OK, counters=counters, errors=[])
        ledger.close()
        ledger = None
        remaining = unpaired_maude_keys(ledger_path)
        still_missing = sorted(set(plan).intersection(remaining))
        if still_missing:
            raise RuntimeError(f"post-apply verification still missing {len(still_missing)} requested keys")
    except Exception as exc:
        if ledger is not None:
            try:
                ledger.close()
            except Exception:  # noqa: BLE001 - restore below is the important cleanup
                pass
        restore_error: Exception | None = None
        try:
            _restore(ledger_path, backup_path)
        except Exception as restore_exc:  # noqa: BLE001 - preserve both failures
            restore_error = restore_exc
        suffix = f"; restore also failed: {type(restore_error).__name__}" if restore_error else "; backup restored"
        raise RuntimeError(f"apply failed: {type(exc).__name__}: {exc}{suffix}") from exc

    result.update(counters)
    result["db_written"] = True
    result["missing_after"] = len(remaining)
    result["idempotent"] = not remaining
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-dir", default="/srv/medradar/data/radar")
    parser.add_argument("--limit", type=int, default=0, help="最多补几条（0 = 全部）")
    parser.add_argument("--dry-run", action="store_true", help="兼容旧参数；默认已经是只读计划")
    parser.add_argument("--apply", action="store_true", help="写缺失观测；必须同时给 --backup NEW_PATH")
    parser.add_argument("--backup", help="apply 前新建并通过 quick_check 的 SQLite 备份路径")
    parser.add_argument("--sleep", type=float, default=0.35, help="每条请求后的限速等待秒数")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.apply and not args.backup:
        parser.error("--apply requires --backup NEW_PATH")
    if args.backup and not args.apply:
        parser.error("--backup requires --apply")
    try:
        result = run(args.radar_dir, apply=args.apply, backup=args.backup,
                     limit=args.limit, sleep=args.sleep)
    except (ValueError, FileExistsError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f"{result['mode']}：待补 {result['pending_before']} 个，计划 {result['planned']} 个；"
              f"写入 {result['db_written']}，new {result['records_new']}，剩余 {result['missing_after']}；"
              f"backup={result['backup_path'] or '未创建'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
