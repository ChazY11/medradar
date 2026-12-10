#!/usr/bin/env python3
"""Recover the 510(k) summaries whose text arrived through a broken font, and rewrite their sidecars.

Round 626. Why this exists
--------------------------
Round 625 taught `documents.py` to decode the +29 shift before splitting, and proved on the live corpus that
`510k_summary_K263827.txt` goes from **0 sections to 7** — including `device_description`, which is the answer to
「这个产品是什么，怎么工作的」. That change is deployed.

**But `sections` is written when the document is collected.** Every sidecar already on disk was written by the
old code, so `/device?query=K263827` still says 「卡在我们的分段器」. Fixing the reader without rewriting the
stored answer is the same shape as round 621: code correct, data stale, page unchanged.

What it does
------------
For every `510k_summary_K*.json` whose `sections` is empty:

1. read the sibling `.txt`;
2. run `decode_document` (no-op when the text is ordinary);
3. when the decode fires, re-split and write the sections back into the sidecar, with
   `text_was_shifted: true` so the page can say the numbers in that text are missing;
4. `.bak-before-626` before the first write to any file, `--dry` to change nothing, `--limit` to stop early.

Idempotent: a sidecar that already has sections is skipped, and a sidecar whose text does not shift is skipped.
Re-running after a success does nothing.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
except (AttributeError, ValueError):  # pragma: no cover
    pass

from medradar.radar.documents import SECTION_PARSER_VERSION, split_sections  # noqa: E402
from medradar.radar.pdf_shift import decode_document  # noqa: E402

BACKUP_SUFFIX = ".bak-before-626"


def patch_one(sidecar: Path, *, dry: bool, recompute: bool = False) -> str:
    """`'skipped' | 'no_text' | 'not_shifted' | 'empty_after' | 'recovered' | 'reparsed'`."""
    try:
        payload = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "skipped"
    if payload.get("sections"):
        return "skipped"
    if int(payload.get("text_chars") or 0) <= 0:
        return "no_text"

    text_path = sidecar.with_suffix(".txt")
    try:
        raw = text_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "no_text"

    recovered, decoded = decode_document(raw)
    sections = split_sections(recovered)

    # Round 630. **350 sidecars were written before `SECTION_PATTERNS` grew its pre-2013 and European
    # entries**, so they hold `sections: {}` about text that splits perfectly well today. Measured
    # 2026-12-10: of the 4,398 sidecars with no sections, 350 re-split into 2–7 sections with **no**
    # decoding at all (`K101057` → 7, `K100533` → 5). They were never a parser problem; they were a
    # stale-result problem, and the fix is to recompute rather than to keep an empty answer.
    if not sections and not decoded:
        if not recompute:
            return "not_shifted"
        return "empty_after"

    if not sections:
        return "empty_after"

    if not dry:
        backup = sidecar.with_suffix(sidecar.suffix + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(sidecar, backup)
        payload["sections"] = sections
        if decoded:
            payload["text_was_shifted"] = True
        payload["sections_recomputed"] = True
        payload["sections_parser_version"] = SECTION_PARSER_VERSION
        sidecar.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return "recovered" if decoded else "reparsed"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="backfill_shifted_summaries")
    parser.add_argument("--corpus", default="/srv/medradar/intel/corpus510k")
    parser.add_argument("--limit", type=int, default=0, help="最多处理多少份（0 = 全部）")
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--recompute", action="store_true",
                        help="也重算那些不解码但现在分段器能读出的（Round 630：350 份）")
    parser.add_argument("--only", default="", help="只处理这一个 K 号（调试用）")
    args = parser.parse_args(argv)

    corpus = Path(args.corpus)
    if not corpus.is_dir():
        print(f"  语料目录不存在: {corpus}")
        return 1

    files = sorted(corpus.glob("510k_summary_*.json"))
    if args.only:
        files = [f for f in files if f.stem.replace("510k_summary_", "") == args.only]
    if args.limit:
        files = files[: args.limit]
    if not files:
        print("  没有要处理的文件")
        return 0

    counts: dict[str, int] = {}
    recovered_names: list[str] = []
    for path in files:
        outcome = patch_one(path, dry=args.dry, recompute=args.recompute)
        counts[outcome] = counts.get(outcome, 0) + 1
        if outcome in ("recovered", "reparsed"):
            recovered_names.append(path.stem.replace("510k_summary_", ""))

    print(f"  看过 {len(files):,} 份")
    for key in ("recovered", "reparsed", "not_shifted", "no_text", "empty_after", "skipped"):
        if counts.get(key):
            print(f"    {key:14} {counts[key]:,}")
    if recovered_names:
        print(f"  恢复的样本: {', '.join(recovered_names[:8])}"
              + (" …" if len(recovered_names) > 8 else ""))
    if args.dry:
        print("  --dry：没有写回任何 sidecar")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
