"""Build `k510_lineage` from the archived 510(k) text.

Reads the sidecar corpus, takes the two sections that can name a predecessor, extracts the K numbers with
the sentence each appeared in, and replaces that subject's rows wholesale.

    python tools/build_lineage.py --corpus /srv/medradar/intel/corpus510k \
        --db /srv/medradar/reference_slim.db --limit 4000
    python tools/build_lineage.py --db ... --report

`--report` prints coverage from the table itself: edges, distinct subjects, distinct predicates. Edges are
never quoted without those three numbers, because 447 K numbers were extracted from 229 documents in a
4,000-file sample and the corpus holds 51,320 files — a rate, not a total.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

from medradar.radar import lineage  # noqa: E402


def _subject_from_path(path: str) -> str:
    name = os.path.basename(path)
    stem = name[len("510k_summary_"):] if name.startswith("510k_summary_") else name
    return stem.rsplit(".", 1)[0].upper()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--corpus", default="/srv/medradar/intel/corpus510k")
    parser.add_argument("--db", required=True)
    parser.add_argument("--limit", type=int, default=0, help="0 = every file")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--from-json", default="",
                        help="fold an existing k510_lineage.json into the table")
    args = parser.parse_args(argv)

    connection = lineage.connect(args.db)
    try:
        if args.report:
            print("  ", json.dumps(lineage.coverage(connection), ensure_ascii=False))
            print("   by_source:", json.dumps(lineage.by_source(connection), ensure_ascii=False))
            return 0

        if args.from_json:
            payload = json.load(open(args.from_json, encoding="utf-8"))
            stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            result = lineage.import_json(connection, payload, extracted_at=stamp)
            print("  import:", json.dumps(result, ensure_ascii=False))
            print("  by_source:", json.dumps(lineage.by_source(connection), ensure_ascii=False))
            return 0

        files = sorted(glob.glob(os.path.join(args.corpus, "*.json")))
        if args.limit:
            files = files[:args.limit]
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        scanned = with_text = with_rows = total_rows = 0
        for index, path in enumerate(files, 1):
            try:
                document = json.load(open(path, encoding="utf-8"))
            except Exception:  # noqa: BLE001 - one unreadable sidecar is not the run
                continue
            scanned += 1
            sections = document.get("sections") or {}
            subject = _subject_from_path(path)
            rows: list[dict[str, str]] = []
            seen_sections = 0
            applicant = lineage.document_applicant(document)
            for name in lineage.PREDICATE_SECTIONS:
                text = sections.get(name) or ""
                if not text:
                    continue
                seen_sections += 1
                with_text += 1
                rows.extend(lineage.extract(text, subject, name, subject_applicant=applicant))
            # 第 322 轮（#574 的第二个案例）：`K251702` 的前代编号落在 `substantial_equivalence`
            # 与 `applicant_identity` 里，两个都不在 PREDICATE_SECTIONS，于是被判成"没读到"。
            # 这两节只在**句子带前代线索**时才收（cue_only），不把整节的号码都当声称。
            for name in lineage.CUE_SECTIONS:
                text = sections.get(name) or ""
                if not text:
                    continue
                cued = lineage.extract(text, subject, name, cue_only=True,
                                       subject_applicant=applicant)
                if cued:
                    seen_sections += 1
                    with_text += 1
                    rows.extend(cued)
            # Round 720. Record the scan even when it found nothing, so the page can tell
            # 「读过了，它没声称」 apart from 「我们还没读这一份」.
            lineage.record_scan(connection, subject, predicate_sections=seen_sections,
                                edges=len(rows), scanned_at=stamp)
            if rows:
                with_rows += 1
            # Replace even when the new answer is zero. Otherwise a relationship removed by a
            # corrected parser remains on the page forever as a stale, apparently confirmed edge.
            total_rows += lineage.replace_subject(connection, subject, rows, extracted_at=stamp)
            if index % 2000 == 0:
                print(f"  {index}/{len(files)} · 有 predicate 段 {with_text:,} · 出边 {total_rows:,}",
                      flush=True)
        print(f"  扫 {scanned:,} 份 · predicate 段 {with_text:,} · 出边的器械 {with_rows:,} · 边 {total_rows:,}")
        print("  ", json.dumps(lineage.coverage(connection), ensure_ascii=False))
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
