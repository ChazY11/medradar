#!/usr/bin/env python3
"""Compare the files this deployment actually runs against the copies in the repo.

Round 186 found the reverse of a usual problem: the two units that make this product **public** (the reverse
tunnel) and **fresh** (the nightly pass) existed only on the server. Rebuilding from the repo would have produced a
site nobody outside could reach and nothing that runs at 04:20, and no test would have said so.

    python3 tools/deploy_drift.py                 # table, exit 1 on drift
    python3 tools/deploy_drift.py --json          # machine-readable
    python3 tools/deploy_drift.py --root /path    # compare against another checkout

The manifest is explicit rather than discovered: a file is only checked if it is listed here, so a new live unit
is a deliberate addition to the list rather than something silently ignored. Timestamps are not compared, only
content; a trailing newline difference is reported as a difference, because a systemd unit that parses either way
is still two files.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

#: live path -> path inside the repo checkout.
MANIFEST: dict[str, str] = {
    # The health probe lived only on the server until round 12 - 14 KB of logic nobody could review, change or redeploy
    # from the repository, and it was the file that went red during a deploy. Server-only files drift silently.
    "/srv/medradar/ops/radar_health.py": "deploy/ops/radar_health.py",
    # Round 32: the Caddy config ships with the repo so the console click is followed by one install, and so the proxy
    # behaviour (pass-through of Authorization) is reviewable instead of typed on the box.
    "/srv/medradar/radar/app/deploy/ops/Caddyfile.radar": "deploy/ops/Caddyfile.radar",
    # Round 82: `deploy/ops/` holds units too, and none of them were in this map - which is why
    # `medradar-pma-project.service` could ship in round 53, never be installed, and look fine here.
    # Written out rather than globbed so the list is reviewable, same as the rest of this map.
    "/etc/systemd/system/medradar-warm.service": "deploy/ops/medradar-warm.service",
    "/etc/systemd/system/medradar-warm.timer": "deploy/ops/medradar-warm.timer",
    "/etc/systemd/system/medradar-watchdog.service": "deploy/ops/medradar-watchdog.service",
    "/etc/systemd/system/medradar-entry-probe.service": "deploy/ops/medradar-entry-probe.service",
    "/etc/systemd/system/medradar-patent-window.service":
        "deploy/ops/medradar-patent-window.service",
    "/etc/systemd/system/medradar-pma-project.service":
        "deploy/ops/medradar-pma-project.service",
    "/etc/systemd/system/medradar-pma-project.timer": "deploy/ops/medradar-pma-project.timer",
    "/etc/systemd/system/medradar-reference-backup.service":
        "deploy/ops/medradar-reference-backup.service",
    "/etc/polkit-1/rules.d/50-medradar-warm.rules":
        "deploy/ops/50-medradar-warm.rules",
    "/etc/systemd/system/medradar-radar-web.service": "deploy/systemd/medradar-radar-web.service",
    "/etc/systemd/system/medradar-radar-scheduler.service": "deploy/systemd/medradar-radar-scheduler.service",
    "/etc/systemd/system/medradar-public-tunnel.service": "deploy/systemd/medradar-public-tunnel.service",
    "/etc/systemd/system/medradar-preprint.service": "deploy/systemd/medradar-preprint.service",
    "/etc/systemd/system/medradar-preprint.timer": "deploy/systemd/medradar-preprint.timer",
    "/etc/systemd/system/medradar-radar-web.service.d/cwd.conf":
        "deploy/systemd/medradar-radar-web.service.d/cwd.conf",
    "/etc/systemd/system/medradar-radar-web.service.d/intel.conf":
        "deploy/systemd/medradar-radar-web.service.d/intel.conf",
    "/etc/systemd/system/medradar-radar-web.service.d/quiet.conf":
        "deploy/systemd/medradar-radar-web.service.d/quiet.conf",
    "/srv/medradar/intel/preprint_nightly.sh": "deploy/preprint_nightly.sh",
    "/srv/medradar/intel/public_tunnel.sh": "deploy/scripts/public_tunnel.sh",
    "/etc/systemd/system/medradar-radar-tunnel.service": "deploy/systemd/medradar-radar-tunnel.service",
    "/srv/medradar/intel/cloudflared_tunnel.sh": "deploy/scripts/cloudflared_tunnel.sh",
    "/etc/systemd/system/medradar-intel-pipeline.service": "deploy/systemd/medradar-intel-pipeline.service",
    "/srv/medradar/intel/pipeline.py": "deploy/intel/pipeline.py",
    # These three are manual tools rather than units: nothing references them, which is why they were invisible
    # in the first sweep. Listed so a rebuild keeps them and so a change to one is seen.
    "/srv/medradar/intel/fill_papers.sh": "deploy/intel/fill_papers.sh",
    "/srv/medradar/intel/fill_patents.sh": "deploy/intel/fill_patents.sh",
    "/srv/medradar/intel/harvest_papers.sh": "deploy/intel/harvest_papers.sh",
    # The sweep tools live in the release tree only, but they run on the host; a change to one on the server that
    # never reaches the repo is the same drift as a unit file.
    "/srv/medradar/radar/releases/intel-v4-202611231850/tools/host_audit.py": "tools/host_audit.py",
}


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except PermissionError:
        raise
    except OSError:
        return None


def compare(root: Path, *, ignore_missing_live: bool = False) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for live, relative in MANIFEST.items():
        repo_text = _read(root / relative)
        try:
            live_text = _read(Path(live))
        except PermissionError:
            rows.append({"live": live, "repo": relative, "state": "unreadable",
                         "live_lines": None, "repo_lines": None if repo_text is None else repo_text.count("\n")})
            continue
        if live_text is None:
            # On a workstation none of the live paths exist. That is not drift; it is a different host. The
            # server run stays strict, because there a missing live file is the failure this tool exists for.
            state = "skipped" if ignore_missing_live else "live-missing"
        elif repo_text is None:
            state = "repo-missing"
        elif live_text == repo_text:
            state = "same"
        else:
            state = "differs"
        rows.append({"live": live, "repo": relative, "state": state,
                     "live_lines": None if live_text is None else live_text.count("\n"),
                     "repo_lines": None if repo_text is None else repo_text.count("\n")})
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]),
                        help="checkout to compare against (default: this one)")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--ignore-missing-live", action="store_true",
                        help="workstation mode: live files absent is 'skipped', not drift")
    args = parser.parse_args()

    root = Path(args.root)
    # Round 32, found by pointing --root at the wrong directory by hand: the tool reported 「20 files checked, 20 drifted」
    # instead of saying the checkout side was missing. A wrong input must not look like a confident finding - every one of
    # the twenty files was fine; the comparison base was the releases/ parent instead of one release.
    missing_repo = [repo for repo in MANIFEST.values() if not (root / repo).exists()]
    if missing_repo:
        message = (f"--root {root} 指向的不是这个项目的 checkout："
                   f"{len(missing_repo)}/{len(MANIFEST)} 个仓库侧文件不存在（例如 {missing_repo[0]}）。"
                   "这里应当指向 release 目录（含 medradar/ tools/ deploy/）。")
        if args.json:
            print(json.dumps({"error": "bad-root", "message": message, "missing": missing_repo[:5]},
                             ensure_ascii=False, indent=2))
        else:
            print(f"  {message}")
        return 2

    rows = compare(root, ignore_missing_live=args.ignore_missing_live)
    drift = [row for row in rows if row["state"] not in {"same", "skipped", "unreadable"}]
    if args.json:
        print(json.dumps({"checked": len(rows), "drift": len(drift), "rows": rows}, ensure_ascii=False, indent=2))
        return 1 if drift else 0

    print(f"  {'state':<12} {'live':<62} repo")
    for row in rows:
        print(f"  {str(row['state']):<12} {str(row['live']):<62} {row['repo']}")
    print(f"  {len(rows)} files checked, {len(drift)} drifted")
    if drift:
        print("  A live file that differs from the repo will be lost on the next rebuild from source.")
    return 1 if drift else 0


if __name__ == "__main__":
    raise SystemExit(main())
