"""One line per nightly step, so a stalled lane is visible without reading the journal.

Why this exists
---------------
The nightly job runs seven steps and swallows every failure with `|| true`, which is right: a blocked
source is a normal night, not an outage. But it means the only evidence that a step did nothing was a
journal line nobody reads. Measured: the patent lane had been returning 503 for a week and the failure
first surfaced through a health check, not through the pipeline that was failing.

This records what each step did, in a file the web process can read:

    {"run": "2026-11-28T04:20:00Z", "step": "papers:europepmc", "ok": true,
     "started": "...", "ended": "...", "note": "candidates 120, stored 66"}

Append-only, bounded, never fatal: a step that cannot be recorded must not fail the step.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Run as a script from the release directory, so the package is not on the path yet.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEFAULT_PATH = Path("/srv/medradar/data/radar/nightly.jsonl")
KEEP_LINES = 400


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _append(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    # Bound the file: the last few runs are all anyone reads, and an unbounded log on a small server is
    # its own kind of defect.
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        if len(lines) > KEEP_LINES:
            path.write_text("\n".join(lines[-KEEP_LINES:]) + "\n", encoding="utf-8")
    except OSError:
        pass


def start(path: Path | None = None, *, run: str | None = None, dry: bool = False) -> str:
    """Open a run. `dry=True` marks an operator-run rehearsal.

    Measured 2026-11-28: a shortened-sleep rehearsal I ran by hand was presented on /sources as
    最近一次夜间任务, with real step counts and a real record total - indistinguishable from the 04:31 run
    that actually fired. A rehearsal is useful evidence; claiming it was the night's work is not.
    """
    run_id = run or _now()
    row: dict[str, Any] = {"run": run_id, "step": "_start", "ok": True, "at": _now()}
    if dry:
        row["dry"] = True
    _append(path or DEFAULT_PATH, row)
    return run_id


def mark(step: str, ok: bool, note: str = "", *, run: str, path: Path | None = None,
         counts: dict[str, int] | None = None, dry: bool = False, status: str = "") -> None:
    """Append one step row.

    Round 73: `dry` was accepted by `start()` and ignored here, so every step row of a rehearsal looked exactly like a real
    night's row - only the `_start` row carried the flag. Measured: `aborted ok=False dry=None` on a rehearsal that was
    killed on purpose, which is the row most likely to be mistaken for real.
    """
    payload: dict[str, Any] = {"run": run, "step": step, "ok": bool(ok), "at": _now(),
                               "note": str(note)[:300]}
    # Round 167: `ok` is a boolean, so a step that says **skip** («nothing left to sweep») was stored identically to one that failed, and
    # `night_verdict` counted the first real skip as a failure. The status word is kept alongside the boolean - same family as a failed
    # request being recorded as an absence.
    if status:
        payload["status"] = str(status)[:16]
    if dry:
        payload["dry"] = True
    if counts:
        payload["counts"] = {str(key): int(value) for key, value in counts.items()}
    _append(path or DEFAULT_PATH, payload)


def read(path: Path | None = None, *, limit_steps: int = 20) -> dict[str, Any]:
    """Read through the package module, so the script and the page share one parser."""
    from medradar.radar.nightly import read as read_ledger

    target = path or DEFAULT_PATH
    return read_ledger(target.parent, limit_steps=limit_steps)


def main(argv: list[str] | None = None) -> int:
    args = (argv if argv is not None else sys.argv[1:])
    path = Path(args[0]) if args and args[0].endswith(".jsonl") else DEFAULT_PATH
    if path != DEFAULT_PATH:
        args = args[1:]
    if not args:
        print(json.dumps(read(path), ensure_ascii=False, indent=2))
        return 0
    command = args[0]
    if command == "start":
        print(start(path, dry="--dry" in args))
        return 0
    if command == "mark" and len(args) >= 3:
        # Round 73: every `--flag` is a flag, not a positional. Filtering only `--count` meant that an empty note let
        # `--dry` slide into the note slot, so the row carried the flag as its note and no dry marker at all.
        rest = [item for item in args[3:] if not item.startswith("--")]
        run = rest[0] if rest else start(path)
        note = rest[1] if len(rest) > 1 else ""
        # Round 46: a step that says "ok" but stored nothing for six nights is the failure this file exists to show.
        # `--count key=N` records what the step actually produced, so the page can show a delta instead of a tick.
        counts: dict[str, int] = {}
        for index, item in enumerate(args):
            if item == "--count" and index + 1 < len(args):
                for pair in args[index + 1].split(","):
                    if "=" not in pair:
                        continue
                    key, _, value = pair.partition("=")
                    try:
                        counts[key.strip()] = int(value.strip())
                    except ValueError:
                        continue
            elif item.startswith("--count="):
                for pair in item.split("=", 1)[1].split(","):
                    if "=" not in pair:
                        continue
                    key, _, value = pair.partition("=")
                    try:
                        counts[key.strip()] = int(value.strip())
                    except ValueError:
                        continue
        mark(args[1], args[2] in ("ok", "true", "1"), note, run=run, path=path,
             counts=counts or None, dry="--dry" in args, status=args[2])
        return 0
    if command in ("--help", "-h", "help"):
        # Round 144: printing the usage **is** success. This returned 2 for every unknown argument,
        # including `--help`, and `preprint_nightly.sh`'s canary probes exactly that:
        #
        #     log_writer_ok() { MEDRADAR_RADAR_DIR=... "$PY" "$LOG" --help >/dev/null 2>&1; }
        #
        # So the canary concluded "ledger writer unreachable" **every night for six nights** (measured
        # 2026-12-02 .. 2026-12-07 in nightly_fallback.log) while the writer worked perfectly. The nightly
        # then marked its own run aborted, `night verdict` failed, and because the run never completed,
        # `store_stats --refresh` never ran either - one wrong exit code surfaced as three separate red checks.
        print(__doc__)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
