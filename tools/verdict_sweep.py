"""Does every page put an answer in front of the reader?

Programme round 9. The page-by-page rebuild (M2/M3) produced verdict sentences one page at a time, and a one-off sweep found **5 of 16 pages**
using the shared `.verdict` component - the rest carried equivalent prose in `small muted`, or had nothing. That is a claim about the site that
was true on the day it was measured and unverifiable afterwards.

This tool makes it checkable:

* **verdict** - does the page render a `.verdict` block (the component the theme styles as "the answer")?
* **answer first** - do the first 300 characters of the page's main text contain a number? A page that opens with a caption and a table fails
  this; a page that opens with "21 个技术领域，合计 5,286,601 条" passes.

It talks to a running server (default `http://127.0.0.1:8791`) so it measures what a reader receives, not what the template intends.

    python tools/verdict_sweep.py                     # table of every page
    python tools/verdict_sweep.py --json              # machine-readable
    python tools/verdict_sweep.py --require 6         # exit 1 below six verdict pages (a ratchet for CI/selfcheck)

Exit codes: 0 all requested invariants hold, 1 a page is missing an answer or the verdict count is below `--require`, 2 the server did not
answer.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request

#: The pages the site's own navigation leads to, plus the detail pages a reader lands on from a search. Sample queries are fixed so two runs
#: are comparable.
PAGES: tuple[tuple[str, str], ...] = (
    ("首页", "/"),
    ("公司", "/company?q=Medtronic"),
    ("器械", "/device?query=K213506"),
    ("产品码", "/code?code=NKB"),
    ("在研试验", "/trials"),
    ("技术领域", "/areas"),
    ("领域详情", "/area?name=Orthopedic"),
    ("四线并查", "/answer?q=Medtronic"),
    ("公司对比", "/compare?q=Medtronic,Bauerfeind"),
    ("器械血缘", "/lineage"),
    ("论文降级", "/preprints"),
    ("科技地图", "/map"),
    ("数据覆盖", "/sources"),
    ("运维", "/ops"),
    ("论文", "/paper?id=PMC12568234"),
    ("实时雷达", "/radar"),
)

FIRST_CHARS = 300


def main_text(html: str) -> str:
    """The visible text of `<main>`, collapsed - what a reader actually reads first."""
    start = html.find("<main")
    end = html.find("</main>")
    body = html[start:end] if start != -1 and end != -1 else html
    body = re.sub(r"<script.*?</script>", " ", body, flags=re.S)
    body = re.sub(r"<style.*?</style>", " ", body, flags=re.S)
    import html as _html

    return " ".join(_html.unescape(re.sub(r"<[^>]+>", " ", body)).split())


def check(base: str, path: str, timeout: float) -> dict[str, object]:
    try:
        request = urllib.request.Request(base + path, headers={"X-Medradar-Selfcheck": "1"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            html = response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        return {"ok": False, "error": f"{type(error).__name__}: {error}"}

    text = main_text(html)
    head = text[:FIRST_CHARS]
    return {
        "ok": True,
        "verdict": 'class="verdict"' in html,
        "answer_first": bool(re.search(r"\d", head)),
        "chars": len(text),
        "head": head[:90],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--require", type=int, default=0,
                        help="fail when fewer than this many pages render a verdict block")
    args = parser.parse_args(argv)

    rows: list[dict[str, object]] = []
    for label, path in PAGES:
        result = check(args.base, path, args.timeout)
        rows.append({"label": label, "path": path, **result})

    if args.json:
        print(json.dumps({"pages": rows}, ensure_ascii=False, indent=2))
    else:
        width = max(len(str(row["label"])) for row in rows)
        for row in rows:
            if not row.get("ok"):
                print(f"  {row['label']:<{width}}  ERR  {row.get('error')}")
                continue
            verdict = "verdict" if row["verdict"] else "-"
            first = "number" if row["answer_first"] else "MISSING"
            print(f"  {row['label']:<{width}}  {verdict:<8} {first:<8} {row['chars']:>6}  {row['head'][:60]}")
        verdicts = sum(1 for row in rows if row.get("verdict"))
        answered = sum(1 for row in rows if row.get("answer_first"))
        print(f"  {len(rows)} pages · {verdicts} with a verdict block · {answered} with a number in the first {FIRST_CHARS} characters")

    if any(not row.get("ok") for row in rows):
        return 2
    if args.require and sum(1 for row in rows if row.get("verdict")) < args.require:
        print(f"  FAIL: fewer than {args.require} pages render a verdict block")
        return 1
    missing = [row for row in rows if not row.get("answer_first")]
    if missing:
        print("  FAIL: no number in the first characters of: " + ", ".join(str(row["label"]) for row in missing))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
