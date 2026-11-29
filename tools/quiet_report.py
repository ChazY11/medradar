"""Turn the swallow log into "which silent path actually fires, and how often".

`quiet.note()` writes one JSON line per exception the page layer swallows. Reading the raw log tells you what
happened once; this aggregates so a fix can be aimed at the site that fires, not the site that reads worst in
the source (audit 16: 51 sites, "not proven safe" - the number said nothing about which ones run).

    python3 tools/quiet_report.py /srv/medradar/data/radar/quiet.jsonl
    python3 tools/quiet_report.py --self-check        # prove the pipeline works, then discard

Exit code is 0 unless the log is unreadable: a noisy page layer is a finding, not a failed build.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def read(path: Path) -> tuple[Counter, dict[str, str], int]:
    sites: Counter = Counter()
    examples: dict[str, str] = {}
    broken = 0
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                record = json.loads(line)
            except ValueError:
                broken += 1
                continue
            site = str(record.get("site") or "?")
            sites[site] += 1
            examples.setdefault(site, str(record.get("error") or "")[:120])
    return sites, examples, broken


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", nargs="?", default="/srv/medradar/data/radar/quiet.jsonl")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--self-check", action="store_true",
                        help="exercise the writer and the reader together on a temp file")
    args = parser.parse_args()

    if args.self_check:
        import tempfile

        from medradar.radar import quiet

        handle, name = tempfile.mkstemp(suffix=".jsonl")
        Path(name).write_text("", encoding="utf-8")
        quiet.reset()
        quiet._PATH = None  # noqa: SLF001 - the module keeps no path by design
        import os

        os.environ[quiet.LOG_ENV] = name
        quiet.note("self@synthetic", ValueError("no such column: specialty"))
        quiet.note("self@synthetic", RuntimeError("boom"))
        sites, examples, broken = read(Path(name))
        print(f"  wrote 2, read {sum(sites.values())} ({sites.get('self@synthetic')} for one site)")
        print(f"  example kept: {examples.get('self@synthetic')}")
        print(f"  unreadable lines: {broken}")
        print(f"  in-process summary: {quiet.summary()}")
        os.environ.pop(quiet.LOG_ENV, None)
        quiet.reset()
        try:
            Path(name).unlink(missing_ok=True)   # Windows keeps the handle briefly; a leftover temp file is fine
        except OSError:
            pass
        ok = sites.get("self@synthetic") == 2 and broken == 0
        print("  pipeline ok" if ok else "  pipeline BROKEN")
        return 0 if ok else 1

    path = Path(args.log)
    if not path.is_file():
        print(f"no log at {path} - the counter only writes when MEDRADAR_QUIET_LOG is set", file=sys.stderr)
        return 0
    sites, examples, broken = read(path)
    print(f"{'fires':>6}  {'site':34} example")
    for site, count in sites.most_common(args.top):
        print(f"{count:>6}  {site:34} {examples.get(site, '')[:70]}")
    print(f"\n{len(sites)} site(s), {sum(sites.values())} fire(s), {broken} unreadable line(s)",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
