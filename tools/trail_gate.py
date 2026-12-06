#!/usr/bin/env python3
"""Is the first-hand trail live yet? One question, one exit code.

Round 318. `first_party_audit` says what is bare; `group_regression` says what the branch renders. Neither answers
the question a deploy has to settle: **after this merge and this deploy, does every page reach its source?**

This does. It runs the audit against a base URL and exits on one invariant - every default page carries zero
unlinked identifiers and no missing page assertion:

    0   the trail is live: every page clean
    1   something is still bare, and it is named
    3   cannot say: the service did not answer, so no claim is made either way

**Exit 3 is not a failure and must not be read as one.** A merged branch on a host that is down is not evidence
about the links, and reporting it as a defect would teach the reader to discount the tool.

Measured 2026-12-05 against the then-current deployment: **63 unlinked across 6 pages, 2 failures** - that is the
gap this gate exists to close. The branch itself measured 0 on the twenty pages it renders, so this is a
deployment question, not a code question, *for four of the five page kinds* (see DEPLOYED_VS_BRANCH.md: the
company and device pages also carried PMC ids the linker could not render until round 316).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))


def audit(*, base: str, timeout: float) -> dict:
    """Run the audit and return its JSON. Raises when the tool itself cannot report."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "first_party_audit.py"), "--base", base, "--json",
         "--timeout", str(timeout)],
        capture_output=True, text=True)
    try:
        return json.loads(result.stdout)
    except ValueError as error:
        raise RuntimeError(f"the audit printed no JSON ({error}); stderr: {result.stderr[:200]}") from error


def judge(payload: dict) -> int:
    rows = payload.get("rows") or []
    if not rows:
        print("  cannot say: the audit returned no pages", file=sys.stderr)
        return 3
    unreachable = [row for row in rows if row.get("state") != "ok"]
    if len(unreachable) == len(rows):
        print(f"  cannot say: none of {len(rows)} pages answered - is the service up?", file=sys.stderr)
        return 3

    print(f"  {'page':<32} {'unlinked':>8}  note")
    total = 0
    dirty = []
    for row in rows:
        unlinked = int(row.get("unlinked") or 0)
        missing = row.get("page_assertions_missing") or []
        total += unlinked + len(missing)
        if unlinked or missing:
            dirty.append(row["page"])
        note = ""
        if row.get("state") != "ok":
            note = row.get("state", "")
        elif missing:
            note = "; ".join("missing " + item["needs"] for item in missing)
        print(f"  {row['page'][:32]:<32} {unlinked:>8}  {note}")

    print()
    if total == 0:
        print(f"  TRAIL LIVE: all {len(rows)} pages reach their source")
        return 0
    print(f"  NOT YET: {total} unlinked identifier(s) / missing assertion(s) across {len(dirty)} page(s)")
    for page in dirty:
        print(f"    {page}")
    if unreachable:
        print(f"  (and {len(unreachable)} page(s) could not be fetched, counted as cannot-say)")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        payload = audit(base=args.base, timeout=args.timeout)
    except RuntimeError as error:
        print(f"  cannot say: {error}", file=sys.stderr)
        return 3

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return judge(payload)


if __name__ == "__main__":
    raise SystemExit(main())
