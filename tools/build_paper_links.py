"""Link papers to devices by **product name AND company name in the same title**.

Why this signal and not a keyword
---------------------------------
Round 713 measured the alternative twice and both failed:

* `brand_token` (654,423 rows) is built by splitting brand names into words, so its terms include `with`
  (in 21.6 % of titles), `case` (11.7 %), `patient` (8.0 %). Matching on it selects **100 %** of papers.
* `brand_name` matching fares no better: the column itself contains `Implant` (323 titles), `Device` (118),
  `CANCER` (116), `CATHETER` (99).

So a single name proves nothing. What the existing 105 rows do is require **both** a product and the company
that sells it — `"WATCHMAN" AND "Boston Scientific"` — and that shape is the one kept here.

What it writes
--------------
`paper_device_link` with `match_level='title_cooccurrence'` and `source='udi_cooccurrence'`.

That level is deliberately **not** 「直接研究」. A title naming a product and its maker establishes that the
paper is about that product family, not that it studies this device, its generation, or any parameter of it.
The page must keep that distinction visible; `paper_device_link` already carries `match_level` for it.

What it does not do
-------------------
No PubMed calls. It reads the titles already in `paper_meta` and the pairs already in `udi_device`, so a run
costs nothing and cannot loop. Coverage is therefore bounded by the 5,862 titles on disk — a limit the caller
must report, never a claim about the literature.

    python tools/build_paper_links.py --db /srv/medradar/reference_slim.db --dry-run
    python tools/build_paper_links.py --db ... --apply
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from datetime import datetime, timezone

#: A brand shorter than this, or equal to one of these, cannot identify anything: it is a word.
MIN_BRAND = 5
GENERIC = {
    "implant", "device", "system", "catheter", "surgical", "dental", "cancer", "imaging",
    "current", "fixation", "monitoring", "therapy", "diagnostic", "guide", "needle", "screw",
    "plate", "kit", "set", "pack", "probe", "sensor", "filter", "coil", "stent", "graft",
    "bone", "skin", "wound", "care", "test", "assay", "reagent", "solution", "fluid",
}
#: A company shorter than this cannot co-occur meaningfully.
MIN_COMPANY = 6

#: Round 728. **The first run matched zero pairs because the company column holds legal names.**
#:
#: `udi_device.company_name` is `BOSTON SCIENTIFIC CORPORATION`; a paper title says `Boston Scientific`. Requiring
#: the whole legal name as a substring therefore never matches — measured 2026-12-10: 337,725 candidate pairs,
#: **0 hits**, while the hand-written rows in `paper_device_link` prove the papers do name the maker.
#:
#: The suffix is stripped and the remaining stem is what must appear in the title. Stripping cannot create a
#: false positive: it makes the test looser only by the corporate form, never by the distinctive part.
_CORPORATE_SUFFIXES = (
    "corporation", "incorporated", "limited", "company", "holdings", "group",
    "inc", "llc", "ltd", "gmbh", "ag", "co", "corp", "plc", "sa", "bv", "nv", "srl", "spa",
    "sas", "kk", "pty", "ab", "oy", "as", "kg", "sarl", "sdn", "bhd",
)


def _company_stem(company: str) -> str:
    """The distinctive part of a legal company name, lowercased."""
    words = [w for w in str(company or "").lower().replace(",", " ").split() if w]
    while words and words[-1].strip(".") in _CORPORATE_SUFFIXES:
        words.pop()
    return " ".join(words)


_WORD = re.compile(r"[a-z0-9\u00ae\u2122\+\-\.]+")


def _pairs(connection: sqlite3.Connection, limit: int) -> list[tuple[str, str]]:
    """Distinct (brand, company) pairs that can plausibly identify a product."""
    rows = connection.execute(
        "SELECT DISTINCT brand_name, company_name FROM udi_device"
        " WHERE brand_name IS NOT NULL AND company_name IS NOT NULL").fetchall()
    out: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for brand, company in rows:
        b = " ".join(str(brand or "").split()).strip()
        c = " ".join(str(company or "").split()).strip()
        if len(b) < MIN_BRAND or b.lower() in GENERIC:
            continue
        if len(c) < MIN_COMPANY:
            continue
        key = (b.lower(), c.lower())
        if key in seen:
            continue
        seen.add(key)
        out.append((b, c))
        if limit and len(out) >= limit:
            break
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--db", required=True)
    parser.add_argument("--limit", type=int, default=0, help="0 = every distinct pair")
    parser.add_argument("--apply", action="store_true", help="write rows; default is a dry run")
    args = parser.parse_args(argv)

    connection = sqlite3.connect(args.db, timeout=120)
    try:
        titles = connection.execute(
            "SELECT paper_id, title FROM paper_meta WHERE title IS NOT NULL AND title != ''").fetchall()
        if not titles:
            print("  paper_meta 没有标题，无事可做")
            return 1
        # Index titles by 1..4-word n-gram once; a pair lookup is then a dict hit, not a scan.
        index: dict[str, set[str]] = {}
        lowered: dict[str, str] = {}
        for paper_id, title in titles:
            low = " ".join(str(title).lower().split())
            lowered[paper_id] = low
            words = _WORD.findall(low)
            for n in (1, 2, 3, 4):
                for i in range(len(words) - n + 1):
                    index.setdefault(" ".join(words[i:i + n]), set()).add(paper_id)
        pairs = _pairs(connection, args.limit)
        print(f"  论文 {len(titles):,} 篇 · 候选（产品, 公司）对 {len(pairs):,}")

        found: dict[tuple[str, str], set[str]] = {}
        for brand, company in pairs:
            candidates = index.get(brand.lower())
            if not candidates:
                continue
            low_company = _company_stem(company)
            if len(low_company) < MIN_COMPANY:
                continue
            # Round 728b. **A brand equal to its own maker is a company, not a product.**
            #
            # Measured with the suffix fix in place: 337,725 candidate pairs produced three survivors —
            # `Cochlear × COCHLEAR LIMITED` (90 papers), `TARGET × TARGET CORPORATION` (10), `AMPLITUDE ×
            # AMPLITUDE SAS` (2). The first is a company-level match wearing `match_level='title_cooccurrence'`,
            # the other two are English words that happen to be registered as brands. Writing any of them would
            # be 「把公司级包装成产品级」 and 「关键词命中包装成直接研究」 at once.
            if brand.lower() == low_company or brand.lower() in GENERIC:
                continue
            hits = {pid for pid in candidates if low_company in lowered[pid]}
            if hits:
                found[(brand, company)] = hits
        total = sum(len(v) for v in found.values())
        print(f"  共现命中：{len(found):,} 个产品 · {total:,} 条（论文, 产品）对")
        for (brand, company), hits in sorted(found.items(), key=lambda kv: -len(kv[1]))[:8]:
            print(f"     {len(hits):>3} 篇  {brand[:34]:34} × {company[:26]}")

        if not args.apply:
            print("  干跑：未写入。加 --apply 写入 paper_device_link（match_level=title_cooccurrence）")
            return 0

        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        written = 0
        with connection:
            for (brand, company), pids in found.items():
                for pid in pids:
                    cursor = connection.execute(
                        "INSERT OR IGNORE INTO paper_device_link"
                        "(brand, company, paper_id, pmid, title, year, match_level, source, query, fetched_at)"
                        " VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (brand, company, pid, None,
                         next((str(t) for p, t in titles if p == pid), None), None,
                         "title_cooccurrence", "udi_cooccurrence",
                         f'"{brand}" AND "{company}"', stamp))
                    written += cursor.rowcount
        after = connection.execute("SELECT COUNT(*) FROM paper_device_link").fetchone()[0]
        by_level = dict(connection.execute(
            "SELECT match_level, COUNT(*) FROM paper_device_link GROUP BY 1").fetchall())
        print(f"  新增 {written:,} 行 · 表内合计 {after:,} · 分布 {by_level}")
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
