#!/usr/bin/env python3
"""Will the next write fit?

Round 13 of the programme. On 2026-12-04 the box hit **100 % disk** (`Avail 1.4M`): `deploy_stamp.py` died with
`OSError: [Errno 28] No space left on device`, and the nightly job was 26 minutes away. Nothing warned — the site answered 200 the whole time,
because reading a page needs no new bytes.

What had filled 59 GB:

    /var/log/postgresql/postgresql-16-main.log   2.9 GB   a service this product does not use, logging without rotation
    /srv/medradar/var/backup/data                 6.3 GB   21 dated copies of the same 400-500 MB payload
    releases/                                    2.3 GB   37 releases, each a full tree

The lesson is not "clean up occasionally" — it is that a read-only site can be perfect while the writes it depends on (nightly, deploy,
snapshots) are already failing. So this is a check with a threshold, not a report:

    python3 tools/disk_headroom.py                 # table + exit code
    python3 tools/disk_headroom.py --min-free-gb 5 # fail below 5 GB (default 3)
    python3 tools/disk_headroom.py --json

Exit codes: 0 there is room, 1 the filesystem is below the threshold, 2 the filesystem cannot be read.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

#: What the next night needs at once: a reference rebuild (~2.7 GB), the snapshot it writes (~0.5 GB), and a release unpack (~250 MB).
#: Three gigabytes is the floor below which the run cannot finish; five is the number that leaves room for a second attempt.
DEFAULT_MIN_FREE_GB = 3.0

#: Directories that grow without anybody deciding they should. Reported so the operator sees the cause next to the number.
GROWERS: tuple[str, ...] = (
    "/srv/medradar/var/backup",
    "/srv/medradar/radar/releases",
    "/srv/medradar/data/radar",
    "/var/log",
)


def _dir_size(path: Path) -> int:
    total = 0
    try:
        for child in path.rglob("*"):
            try:
                if child.is_file() and not child.is_symlink():
                    total += child.stat().st_size
            except OSError:
                continue
    except OSError:
        return 0
    return total


def inspect(root: str = "/", min_free_gb: float = DEFAULT_MIN_FREE_GB) -> dict[str, object]:
    try:
        usage = shutil.disk_usage(root)
    except OSError as error:
        return {"ok": False, "reason": f"{type(error).__name__}: {error}"}
    free_gb = usage.free / 1e9
    total_gb = usage.total / 1e9
    growers = []
    for name in GROWERS:
        path = Path(name)
        if path.is_dir():
            growers.append({"path": name, "bytes": _dir_size(path)})
    growers.sort(key=lambda item: item["bytes"], reverse=True)
    return {
        "ok": free_gb >= min_free_gb,
        "free_gb": round(free_gb, 2),
        "total_gb": round(total_gb, 1),
        "used_percent": round(usage.used * 100.0 / usage.total, 1) if usage.total else 0.0,
        "min_free_gb": min_free_gb,
        "growers": growers,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="/")
    parser.add_argument("--min-free-gb", type=float, default=DEFAULT_MIN_FREE_GB)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = inspect(args.root, args.min_free_gb)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if "free_gb" not in result:
            print(f"  读不到 {args.root}: {result.get('reason')}")
            return 2
        print(f"  {result['free_gb']} GB free of {result['total_gb']} GB ({result['used_percent']}% used · floor {result['min_free_gb']} GB)")
        for item in result["growers"]:
            print(f"    {item['bytes'] / 1e9:6.2f} GB  {item['path']}")
        if not result["ok"]:
            print("  FAIL: the next nightly rebuild needs ~3 GB; below that it dies with ENOSPC "
                  "— and the site keeps answering 200 while it does.")
    if "free_gb" not in result:
        return 2
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
