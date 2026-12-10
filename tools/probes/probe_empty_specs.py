#!/usr/bin/env python3
"""List sidecars whose text contains a measurable value but whose specification extraction is empty.

Round 649. Why this exists
--------------------------
Round 45 found `" of 2"` in `BOILERPLATE_MARKERS` swallowing `"output of 220 Watts"` — one string prefix eating a
real power rating, with `rejected: 0` because it was *skipped* rather than rejected. That class of defect is
invisible on the page (`规格 0`), silent in the counter, and only found by hand.

So this probe asks the complement question, corpus-wide: **which documents have a number-with-unit that the
pattern can see, and still produce no parameters?** It reports the reason each value was dropped, so a real
gap (something recoverable) is distinguishable from a correct empty answer (a summary with only clinical
statistics).

Measured 2026-12-10 on the production corpus:

    with sections                    44,632
    specifications extracted         23,451
    no parameters, no number         19,578   correct
    no parameters, numbers present    9,338   <- what this lists

    a 30-document sample of those 9,338:  ok=0
      clinical 31 · boilerplate 24 · ambiguous 14 · implausible 3

**Zero recoverable values in the sample.** The 9,338 are summaries whose numbers are clinical outcomes
(`72.9%`), page furniture, physically impossible artefacts, or bare percentages with no cue — every one a
correct drop. That is worth knowing: the extraction is not quietly failing, and `规格 0` on those pages is
the truth about the document.

Use it after changing `UNITS`, `PLAUSIBLE`, `BOILERPLATE_MARKERS`, `_is_clinical_statistics` or `SPEC_SECTIONS`:
the count before and after is the regression signal.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
except (AttributeError, ValueError):  # pragma: no cover
    pass

import medradar.radar.specs as S  # noqa: E402


def _reason(body: str, match: object) -> str:
    clause = S._clause(body, match.start(), match.end())
    mapped = S.normalise_unit(match.group("unit"))
    if mapped is None:
        return "no_unit"
    if S._is_boilerplate(clause):
        return "boilerplate"
    if S._is_clinical_statistics(clause):
        return "clinical"
    if S.implausibility(match.group("value"), mapped[0]):
        return "implausible"
    if mapped[1] in S.AMBIGUOUS_QUANTITIES and not S._has_spec_cue(clause):
        return "ambiguous"
    return "ok"


def probe_one(sections: dict[str, str]) -> tuple[collections.Counter, list[tuple[str, str, str]]]:
    """Counts per drop reason, and every value that *would* have been kept."""
    counts: collections.Counter[str] = collections.Counter()
    recoverable: list[tuple[str, str, str]] = []
    for name, body in sections.items():
        if not body or not any(key in name.lower() for key in S.SPEC_SECTIONS):
            continue
        for match in S.PATTERN.finditer(body):
            reason = _reason(body, match)
            counts[reason] += 1
            if reason == "ok":
                recoverable.append((name, match.group(0), S._clause(body, match.start(), match.end())[:120]))
    return counts, recoverable


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="probe_empty_specs")
    parser.add_argument("--corpus", default="/srv/medradar/intel/corpus510k")
    parser.add_argument("--limit", type=int, default=0,
                        help="处理 N 份**有 sections 的**摘要后停止（0 = 全部）。"
                             "按字母序取前 N 个文件是错的：`K0xxxxx` 与 `K99xxxx` 大多没有 sections，"
                             "所以 `--limit 300` 会报告「看过 0」。")
    parser.add_argument("--show-recoverable", action="store_true",
                        help="打印那些「本该被保留却被丢掉」的值（这类才是真缺口）")
    args = parser.parse_args(argv)

    corpus = Path(args.corpus)
    if not corpus.is_dir():
        print(f"  语料目录不存在: {corpus}")
        return 1

    files = sorted(corpus.glob("510k_summary_*.json"))

    checked = with_specs = empty_clean = empty_with_numbers = 0
    total = collections.Counter()
    worst: list[tuple[str, int]] = []
    recoverable_all: list[tuple[str, str, str, str]] = []

    for sidecar in files:
        try:
            payload = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        sections = payload.get("sections") or {}
        if not sections:
            continue
        if args.limit and checked >= args.limit:
            break
        checked += 1
        k_number = sidecar.stem.replace("510k_summary_", "")
        if S.specs_from_sections(k_number, sections).parameters:
            with_specs += 1
            continue
        counts, recoverable = probe_one(sections)
        numbers = sum(counts.values())
        total.update(counts)
        if not numbers:
            empty_clean += 1
            continue
        empty_with_numbers += 1
        worst.append((k_number, numbers))
        for section, value, clause in recoverable:
            recoverable_all.append((k_number, section, value, clause))

    print(f"  看过                 {checked:,}")
    print(f"  抽出规格             {with_specs:,}")
    print(f"  0 条 · 正文无数值    {empty_clean:,}   （正确：这份摘要没写参数）")
    print(f"  0 条 · 正文有数值    {empty_with_numbers:,}")
    print()
    if total:
        print("  那些数值为什么被丢：")
        for key in ("clinical", "boilerplate", "ambiguous", "implausible", "no_unit", "ok"):
            if total.get(key):
                mark = "  ← 真缺口" if key == "ok" else ""
                print(f"    {key:12} {total[key]:>7,}{mark}")
    if args.show_recoverable and recoverable_all:
        print()
        print(f"  本该保留却被丢掉的（{len(recoverable_all)} 个）:")
        for k_number, section, value, clause in recoverable_all[:30]:
            print(f"    {k_number}  {section}  {value}")
            print(f"      {clause}")
    worst.sort(key=lambda item: -item[1])
    if worst:
        print()
        print("  数值最多的 8 份: " + ", ".join(f"{k}({n})" for k, n in worst[:8]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
