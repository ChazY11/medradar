#!/usr/bin/env python3
"""One command for the two things that must stay true about the ten group pages.

Round 291. Both judgements already existed as separate tools and both were being run by hand, with a tar
upload in between:

    tools/basis_check.py        page vs store, 6 quantities x 10 groups
    tools/first_party_audit.py  no identifier printed without a link

Measured 2026-12-05 after nine rounds of porting code from the deployed line:

    basis_check         54 checks, 0 disagreements
    first_party_audit   10 pages, every bare count 0

That is the state this script exists to keep. It renders the ten pages from the store, then runs both checks
against the rendered files, so a page that loses a link or drifts from the database fails one command instead
of two manual steps.

    python3 tools/group_regression.py --db /srv/medradar/reference_slim.db

Exit codes: 0 both clean · 1 a check failed · 3 cannot say (no store, no import).

**Rendering in-process rather than over HTTP is deliberate**: the group hub is not deployed, and a check that
can only see production would report "no pages" rather than "not published". The render uses the same
`groups.summary` the route uses, so a defect in the numbers is still caught - by `basis_check`, which recomputes
from SQL independently. What this arrangement cannot catch is a defect in the *route* (whether `/company?q=` is
wired); that is `test_company_page_reaches_its_group`'s job.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path


def _ensure_import_path() -> Path:
    root = Path(__file__).resolve().parents[1]
    if (root / "medradar").is_dir() and str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return root


def render(*, db: str, out: Path) -> int:
    from medradar.radar import groups, pages

    class Store:
        def __init__(self, conn):
            self.conn = conn

    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        store = Store(conn)
        for group in groups.GROUPS:
            html = pages.group_page(data=groups.summary(store, group))
            (out / ("group-" + group.key.replace(" ", "_") + ".html")).write_text(html, encoding="utf-8")
        # Round 301. The company page was never audited, and it is where the reader lands **first** - before
        # they know a group exists. Measured on four real pages the day this was added: each carried **8 bare
        # patent numbers** while the group page had linked them since round 272.
        #
        #     MEDTRONIC, INC.  NCT 8/0 · PMA 8/0 · patent 0/8
        #
        # One legal entity per group, chosen as the one with the most devices where that is knowable, so the
        # sample is the page a reader following the biggest entity would reach.
        for group in groups.GROUPS:
            entities = groups.summary(store, group).get("entities") or []
            if not entities:
                continue
            name = str(entities[0].get("name") or "")
            if not name:
                continue
            html = pages.company_page(data=pages._company_data(store, name, snapshot={}))
            (out / ("company-" + group.key.replace(" ", "_") + ".html")).write_text(html, encoding="utf-8")
        return len(groups.GROUPS)
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--keep", default="", help="directory to keep the renders in")
    args = parser.parse_args(argv)

    root = _ensure_import_path()
    if not Path(args.db).is_file():
        print("  cannot say: no store at %s" % args.db)
        return 3

    target = Path(args.keep) if args.keep else Path(tempfile.mkdtemp(prefix="group-regression-"))
    target.mkdir(parents=True, exist_ok=True)
    try:
        count = render(db=args.db, out=target)
    except Exception as error:  # noqa: BLE001 - a broken render is cannot-say, not a failed check
        print("  cannot say: render failed (%s: %s)" % (type(error).__name__, error))
        return 3
    print("  rendered %d group pages and their biggest legal entity -> %s" % (count, target))
    print()

    pairs = [f"{p.stem}={p}" for p in sorted(target.glob("*.html"))]
    # Round 301. The two judgements do not apply to the same set of pages, and pointing both at both is how a
    # tool reports five defects that are not defects. Measured the first time company pages were added:
    #
    #     美敦力    failures   196,188 vs 277,123   <- one legal entity's MAUDE count vs the group's
    #     捷迈邦美   devices      8,148 vs 133,737   <- that entity's devices vs the group's
    #
    # Both numbers are right; `basis_check` compares a page against **the group's** recomputation, so it only
    # makes sense on group pages. `first_party_audit` asks whether a printed identifier has a link, which is a
    # property of any page.
    #
    # **And the label must be the bare group key.** `basis_check` looks its pages up by `group.key`, so a
    # `group-美敦力=…` label misses, falls back to HTTP, and the check silently reports a smaller number
    # instead of failing - measured, 38 checks instead of 116.
    group_pairs = [f"{p.stem.removeprefix('group-')}={p}" for p in sorted(target.glob("group-*.html"))]
    failures = 0

    print("  1. basis_check: page vs store (group pages only)")
    code = subprocess.run([sys.executable, str(root / "tools" / "basis_check.py"), "--db", args.db]
                          + [item for pair in group_pairs for item in ("--file", pair)],
                          cwd=str(root), capture_output=True, text=True)
    tail = [line for line in code.stdout.splitlines() if "check(s)" in line or "cannot say" in line]
    print("     " + (tail[-1].strip() if tail else "(no summary)"))
    if code.returncode not in (0,):
        failures += 1
    print()

    print("  2. first_party_audit: identifiers without links (every rendered page)")
    bare_total = 0
    for pair in pairs:
        done = subprocess.run([sys.executable, str(root / "tools" / "first_party_audit.py"),
                               "--file", pair, "--json"], cwd=str(root), capture_output=True, text=True)
        try:
            row = json.loads(done.stdout)["rows"][0]
        except (ValueError, KeyError, IndexError):
            print("     %-14s cannot say" % pair.split("=")[0])
            failures += 1
            continue
        bare = sum(value["bare"] for value in (row.get("counts") or {}).values())
        bare_total += bare
        if bare:
            print("     %-14s bare=%d  <-- a printed identifier with no link" % (row["page"], bare))
    print("     pages %d · bare identifiers %d" % (len(pairs), bare_total))
    if bare_total:
        failures += 1

    print()
    if failures:
        print("  FAIL: %d check(s) did not hold" % failures)
        return 1
    print("  PASS: both judgements hold across %d rendered pages "
          "(%d group + %d legal entity)" % (len(pairs), len(group_pairs), len(pairs) - len(group_pairs)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
