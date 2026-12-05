#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Project PMA observations from the ledger into `pma_approval` - the checkout-side entry point.

The implementation lives in `medradar/radar/project.py` and is exposed to operators as
`python -m medradar radar project-pma --db ...`. This file is the same thing for use from a checkout,
where calling a module by name is more friction than running a script.

Why the logic is not here
-------------------------
It was here first. Then it had to run every cycle on a box whose release directories are named by
commit hash, so there is no stable path to a script inside a release. The CLI solved that;
duplicating the code would have been the alternative.

    python3 tools/project_pma.py --radar-dir /srv/medradar/data/radar --db reference_slim.db
    python3 tools/project_pma.py --radar-dir ... --db ... --dry-run

Exit codes: 0 projected, 1 rows rejected, 2 usage or input error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Tools run from a checkout, so the package is a sibling of this directory.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from medradar.radar.project import ProjectionError, project  # noqa: E402


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--radar-dir", required=True, help="directory holding radar.db")
    parser.add_argument("--db", required=True, help="reference store holding pma_approval")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        report = project(args.radar_dir, args.db, dry_run=args.dry_run)
    except ProjectionError as problem:
        print(str(problem), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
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


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
