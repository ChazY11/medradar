"""Snapshot the technology map so the page can answer in milliseconds.

Why a snapshot
--------------
The map page called `/api/radar/technology-map` in-process. Measured on the production graph
(122,849 nodes, 107,115 edges): the first call after a restart took longer than two minutes, and a
page that makes a reader wait two minutes is not a page. The answer itself changes at most once per
scheduler cycle (300 s), so computing it per request is also simply wasted work.

This writes the payload to a file; the page reads the file. Refreshed by the nightly job.

    python3 tools/build_map.py --out /srv/medradar/data/radar/map_page.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEFAULT_OUT = "/srv/medradar/data/radar/map_page.json"
DEFAULT_RADAR = "/srv/medradar/data/radar"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--out", default=DEFAULT_OUT)
    # `--max-products` / `--max-evidence` / `--timeout-note` are gone. The first two defaulted to 8 and 3 while
    # `view_job.DEFAULT_PARAMS` — the parameters the page and the precompute must share, per that module's own
    # comment — are 25 and 10. A signature mismatch is invisible: the payload is built, the page asks for a
    # different shape, and the result is work that never gets read. `--timeout-note` was declared and never
    # referenced anywhere, which is the second half of the same problem.
    args = parser.parse_args()

    from medradar.radar.paths import radar_paths
    from medradar.radar.view_job import DEFAULT_PARAMS, ensure_payload

    # Round 591. **The nightly called the API endpoint, and the endpoint answered 503 to itself.**
    #
    # Measured in `journalctl -u medradar-preprint.service` on 2026-12-09 05:00:05:
    #
    #     File ".../medradar/radar/api.py", line 1238, in technology_map
    #     fastapi.exceptions.HTTPException: 503: 技术图谱正在后台重建，请 5 秒后重试；其他页面不受影响
    #
    # `endpoint()` is `technology_map()`, which starts a subprocess build and waits `_BUILD_WAIT_SECONDS = 5.0`
    # before raising `SnapshotBuilding` — and a build takes 12-35 s. So the nightly lost that race every time the
    # snapshot was cold, wrote nothing, and `/map` kept showing 2026-12-06 04:48 for three days while the page
    # correctly said 「已过期——夜间任务可能没有在跑」.
    #
    # `ensure_payload` is the path `medradar-map.service` already uses: `compute_view` calls `build_to_disk` first
    # and only then opens the graph, so the snapshot is built *before* it is needed. It runs in this process on
    # purpose — this is a nightly, not the web server.
    graph = str(radar_paths(args.radar).graph)
    target = ensure_payload(graph, DEFAULT_PARAMS, force=True)
    if target is None:
        print("the technology-map payload could not be built", file=sys.stderr)
        return 2
    payload = json.loads(Path(target).read_text(encoding="utf-8"))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    # Atomic replace: a reader must never see half a snapshot.
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out)
    topics = len(payload.get("topics") or [])
    print(json.dumps({"written": str(out), "topics": topics,
                      "bytes": out.stat().st_size}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
