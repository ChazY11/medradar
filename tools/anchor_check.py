#!/usr/bin/env python3
"""Given a file and a candidate anchor, print every place it matches - before you edit.

Round 345 (audit 14/20). Three edits went wrong in this session the same way, and the file's own shape explains why:

    medradar/radar/pages.py   12,090 lines
      body = f\"\"\"               12 occurrences
      return {                    26 occurrences
      def                        265 functions
      <p class="small muted">    193 occurrences

**Any anchor shorter than a few lines is likely to be ambiguous**, and the failure is silent in one of two ways:

  * two matches  -> the edit hits the first one, which may be a different function (round 9: `"sample": sample}`
                    matched `_patents`' return instead of `summary`'s)
  * one match    -> **uniqueness is not location**. Round 13's anchor was unique in the file and still lived 4,500
                    lines above the function it was meant for; only a `NameError` at render time caught it.

So this prints every match with its line number **and its enclosing function**, which is the thing that tells you
whether the one match is the one you meant. Exit codes:

    0   exactly one match - read the enclosing function before editing
    1   more than one match - ambiguous, use a longer anchor
    2   no match - the anchor does not exist in this file

Usage:

    python tools/anchor_check.py medradar/radar/pages.py --anchor-file anchor.txt
    python tools/anchor_check.py medradar/radar/groups.py 'return {"studies"'
    python tools/anchor_check.py medradar/radar/pages.py --context 3 'return {'

The anchor is matched **literally**, so the answer is the same one `edit` would give - a regular expression here would
be a different question from the one being asked.

**Do not put a literal triple quote inside this docstring.** It closed the string twice while this tool was being
written - once here and once in round 13's test file - and both times the error surfaced only at import.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

DEF = re.compile(r"^(?P<indent>\s*)(?:async )?def (?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\(")
CLASS = re.compile(r"^(?P<indent>\s*)class (?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*[\(:]")


def enclosing(lines: list[str], line_number: int) -> str:
    """The innermost `def` or `class` that contains this 1-based line, as `def name` / `class name`."""
    for index in range(line_number - 1, -1, -1):
        match = DEF.match(lines[index]) or CLASS.match(lines[index])
        if match:
            kind = "class" if CLASS.match(lines[index]) else "def"
            return f"{kind} {match.group('name')} (line {index + 1})"
    return "(module level)"


def matches(text: str, anchor: str) -> list[int]:
    """1-based line numbers where the anchor starts. Literal match, like `edit`."""
    out: list[int] = []
    start = 0
    while True:
        found = text.find(anchor, start)
        if found < 0:
            return out
        out.append(text.count("\n", 0, found) + 1)
        start = found + 1


def report(path: Path, anchor: str, context: int) -> int:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    hits = matches(text, anchor)
    if not hits:
        print(f"{path}: anchor not found ({len(anchor)} chars)")
        return 2
    print(f"{path}: {len(hits)} match{'es' if len(hits) != 1 else ''} for {anchor!r}")
    for line_number in hits:
        print(f"  line {line_number:>6}  in {enclosing(lines, line_number)}")
        if context:
            low = max(1, line_number - context)
            high = min(len(lines), line_number + context)
            for number in range(low, high + 1):
                mark = ">" if number == line_number else " "
                print(f"      {mark} {number:>6} | {lines[number - 1][:110]}")
    if len(hits) == 1:
        print("  -> unique. Confirm the enclosing function is the one you meant before editing.")
        return 0
    print("  -> ambiguous. Use a longer anchor, or one that includes the enclosing def line.")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Report where a literal anchor matches, with its enclosing function.")
    parser.add_argument("path")
    parser.add_argument("anchor", nargs="?", default="")
    parser.add_argument("--anchor-file", default="", help="read the anchor from a file (avoids shell quoting)")
    parser.add_argument("--context", type=int, default=0, help="lines of context around each match")
    args = parser.parse_args()

    anchor = args.anchor
    if args.anchor_file:
        anchor = Path(args.anchor_file).read_text(encoding="utf-8")
    if not anchor:
        parser.error("give an anchor as an argument or with --anchor-file")
    return report(Path(args.path), anchor, args.context)


if __name__ == "__main__":
    raise SystemExit(main())
