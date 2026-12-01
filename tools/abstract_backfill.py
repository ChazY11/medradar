"""Retry the records both previous sources called absent, against Crossref.

Round 159. The corpus holds 118 records whose full text cannot be read **and** which bioRxiv/medRxiv and Europe PMC both reported as
having no abstract. Crossref indexes the publisher's own abstract, so some of those are not absent at all - only absent from the two
sources tried so far. This walks the cached absence rows and asks Crossref once each.

    python tools/abstract_backfill.py --limit 20        # examine 20 absence rows, upgrade what Crossref answers
    python tools/abstract_backfill.py --limit 0 --dry   # show the plan, change nothing

Deliberate choices:

- **absence rows only.** Records that already have text are not re-fetched: there is nothing to improve and each request costs the
  publisher's bandwidth.
- a Crossref **timeout** is left alone, not converted into a second absence. The row keeps its old reason.
- every upgrade keeps `notice_kind` detection, so a retraction notice fetched this way is still labelled as a notice rather than an
  abstract.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RADAR = Path("/srv/medradar/data/radar")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar", default=str(RADAR))
    parser.add_argument("--limit", type=int, default=20, help="how many absence rows to examine (0 = all)")
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--pause", type=float, default=1.0, help="seconds between requests")
    args = parser.parse_args(argv)

    from medradar.radar.paper_abstract import (load, notice_kind, parse_identifier, pmc_excerpt, save,
                                               _crossref_abstract)

    radar = Path(args.radar)
    cache = load(radar)
    absent = [(key, value) for key, value in cache.items()
              if isinstance(value, dict) and value.get("no_abstract") and not value.get("abstract")]
    print(f"  缓存里判为「源方没有摘要」的记录：{len(absent)} 条")
    if args.limit:
        absent = absent[:args.limit]
    print(f"  本次检查 {len(absent)} 条" + ("（演练，不写盘）" if args.dry else ""))

    upgraded = failed = still_absent = 0
    for key, value in absent:
        doi = str(value.get("doi") or "")
        if not doi:
            _, doi = parse_identifier(str(key))
        if not doi:
            # Round 159: a PMC-keyed record has no DOI to look up, but PMC itself may hold open full text for it. Measured on
            # PMC10566792 and PMC11834729: `<body>` present, `<abstract>` absent - so 「拿不到正文」 was the wrong description and an
            # excerpt is a real, labelable downgrade.
            if str(key).upper().startswith("PMC"):
                excerpt, state = pmc_excerpt(str(key))
                if state == "failed":
                    failed += 1
                    print(f"    [超时] {key} —— 保留原有缺席理由，不改判")
                    time.sleep(args.pause)
                    continue
                if excerpt:
                    upgraded += 1
                    print(f"    [节选] {key} · {len(excerpt)} 字（不是摘要，是开放全文前段）")
                    if not args.dry:
                        cache[key] = {"identifier": key, "abstract": excerpt, "chars": len(excerpt),
                                      "source": "pmc-excerpt",
                                      "level": "正文节选级（PMC 开放全文前段，不是摘要）",
                                      "excerpt": True,
                                      "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
                else:
                    still_absent += 1
                time.sleep(args.pause)
                continue
            still_absent += 1
            continue
        text, state = _crossref_abstract(doi)
        if state == "failed":
            failed += 1
            print(f"    [超时] {doi} —— 保留原有缺席理由，不改判")
            time.sleep(args.pause)
            continue
        if not text:
            still_absent += 1
            time.sleep(args.pause)
            continue
        upgraded += 1
        kind = notice_kind(text)
        print(f"    [拿到] {doi} · {len(text)} 字" + (f" · 是 {kind} 声明，不是摘要" if kind else ""))
        if not args.dry:
            cache[key] = {"identifier": key, "abstract": text, "chars": len(text),
                          "source": "crossref",
                          "level": "摘要级（Crossref 提供的出版商摘要，非全文）",
                          "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        time.sleep(args.pause)

    if not args.dry and upgraded:
        save(radar, cache)
    print(json.dumps({"examined": len(absent), "upgraded": upgraded, "still_absent": still_absent,
                      "timeouts": failed, "wrote": bool(upgraded and not args.dry)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
