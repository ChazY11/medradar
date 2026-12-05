#!/usr/bin/env python3
"""Does the coverage page admit every source the health probe knows about?

Programme round 61. Round 60 found three sources dead for weeks and added a gate so a **new** breakage is news. Checking the page afterwards turned up
something I had asserted wrongly in that audit: `/sources` **already** has a 「雷达源」 table with status, consecutive failures, hours since success
and the watermark - it says `openalex 持续失败` in plain sight. The gap was never the page; it was that nothing compared the page against the probe.

So this check answers exactly one question, precisely and without parsing a table: **every source the probe observed is named on the page.** A page
that omits a dead feed is a page whose silence is indistinguishable from health, and that is the failure this programme keeps finding in different
clothes.

Why not compare statuses cell by cell: the page's statuses come from the ledger (its own honest source, stated on the page) while the probe's come
from its checklist, and the two use different words for the same thing. Comparing words would produce mismatches that mean nothing. Comparing
**presence** cannot: a source that exists in the world and is absent from the disclosure is a defect no matter which vocabulary either side chose.

    python tools/source_parity.py                     # exit 0 every source named, 1 one missing, 3 cannot read

Exit 3 when either side is unreadable - "cannot tell" is not "fine".
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from medradar.radar.source_health import rows as probe_rows  # noqa: E402

DEFAULT_BASE = "http://127.0.0.1:8791"


def page_text(base: str, timeout: float = 60.0) -> str | None:
    try:
        with urllib.request.urlopen(base.rstrip("/") + "/sources", timeout=timeout) as response:
            return response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, TimeoutError):
        return None


def audit(base: str, state: str | None = None, *, timeout: float = 60.0) -> dict:
    probe = probe_rows(state)
    if not probe.get("available"):
        return {"verdict": "unknown", "reason": str(probe.get("reason") or "读不到探针状态"), "missing": []}
    sources = [str(item.get("source_id") or "") for item in probe.get("sources") or [] if item.get("source_id")]
    if not sources:
        return {"verdict": "unknown", "reason": "探针状态里没有数据源", "missing": []}

    html = page_text(base, timeout)
    if html is None:
        return {"verdict": "unknown", "reason": f"页面取不到（{base}/sources）", "missing": []}

    missing = [source for source in sources if not re.search(re.escape(source), html, re.IGNORECASE)]
    stopped = [item["source_id"] for item in probe["sources"] if str(item.get("status") or "").upper() != "OK"]
    missing_stopped = [source for source in missing if source in stopped]
    return {
        "verdict": "fail" if missing else "pass",
        "missing": missing,
        "missing_stopped": missing_stopped,
        "counts": {"probe": len(sources), "stopped": len(stopped), "missing": len(missing)},
        "summary": (f"探针知道 {len(sources)} 个源（{len(stopped)} 个已停止），页面提到了 {len(sources) - len(missing)} 个"
                    + (f"；没提到：{', '.join(missing[:5])}" if missing else "")),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="source_parity", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=DEFAULT_BASE)
    parser.add_argument("--state", default=None)
    # Round 62: a test that proves "cannot tell" must not be able to take a minute doing it. A closed port fails fast, but a firewall that **drops**
    # packets makes the same call hang for the full timeout - so the timeout is a flag and the test passes one second.
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args(argv)

    result = audit(args.base, args.state, timeout=args.timeout)
    if result["verdict"] == "unknown":
        print(f"  说不了：{result['reason']}")
        return 3
    print(f"  {result['summary']}")
    for source in result.get("missing_stopped", []):
        print(f"    页面没有提到已停止的源：{source}")
    return 0 if result["verdict"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
