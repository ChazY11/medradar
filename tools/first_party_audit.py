"""Which identifiers does a page show, and which of them actually open the record?

Round 212 measured this by hand - strip every `<a>`, count what is left - and found 16 bare NCT numbers
on `/trials`, 1 bare `K…` on `/device` (in prose, correctly unlinked), and none on `/paper`. That is a
repeatable judgement, so it belongs in a tool rather than in a session's memory.

The rule it encodes: **a reader who sees an identifier must be able to reach the record it names.** A bare
`NCT00005807` in a table is a dead end; the same string inside a sentence is a citation and stays text.
The tool cannot tell prose from data, so it reports both and leaves the judgement to the reader - what it
refuses to do is let the total go unmeasured.

    python tools/first_party_audit.py                       # the default page set
    python tools/first_party_audit.py --url /trials?q=abbott
    python tools/first_party_audit.py --json

Exit codes follow this project's convention: 0 when every identifier on every page is linked or
explicitly excused, 1 when one is bare, 3 when a page could not be fetched (cannot say).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request

UA = ('Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) '
      'Chrome/120.0 Safari/537.36')

#: Identifier shapes this project holds. Order matters only for reporting.
SHAPES = (
    ("NCT", re.compile(r"\bNCT\d{8}\b")),
    ("PMA", re.compile(r"\bP\d{6}\b")),
    ("510k", re.compile(r"\bK\d{6}\b")),
    ("patent", re.compile(r"\b(?:US[A-Z]?\d{6,}[A-Z]\d?|[A-Z]{2}\d{6,}[A-Z]\d?)\b")),
)

#: Pages worth auditing by default: the ones that render rows of records.
DEFAULT_URLS = (
    "/",
    "/trials?q=medtronic",
    "/paper?q=medtronic",
    "/company?q=medtronic",
    "/company?q=abbott",
    "/device?query=infusion",
    "/lineage",
    "/code?code=NGY",
    "/preprints",
    "/sources",
)

#: `(page fragment, shape)` pairs that are citations inside sentences, not table cells. Each needs a
#: reason, and a reason that stops being true should be deleted rather than left as a comment.
EXCUSED = {
    ("/device", "510k"):
        "the page cites /device?query=K213506 as an example inside an explanation - prose, not a row",
    # Round 227: the landing page and the lineage form each name one K number in a sentence telling the
    # reader what they can search by. A citation is not a row, and linking it would add a link to a
    # sentence rather than a route to a record. The table of deepest chains below the form IS linked.
    ("/", "510k"):
        "the landing page names K213506 in the sentence explaining what can be searched - prose",
    ("/lineage", "510k"):
        "the lineage form names K213440 in the sentence explaining what the form takes - prose",
}


def _fetch(url: str, timeout: float) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def _counts(html: str) -> dict[str, dict[str, int]]:
    """For each shape: how many appear inside an anchor, and how many outside one."""
    inside = " ".join(re.findall(r"<a\b[^>]*>(.*?)</a>", html, flags=re.S))
    outside = re.sub(r"<a\b[^>]*>.*?</a>", " ", html, flags=re.S)
    out: dict[str, dict[str, int]] = {}
    for name, pattern in SHAPES:
        linked = len(pattern.findall(inside))
        bare = len(pattern.findall(outside))
        if linked or bare:
            out[name] = {"linked": linked, "bare": bare}
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--url", action="append", default=None,
                        help="page path to audit; repeatable")
    parser.add_argument("--file", action="append", default=None, metavar="LABEL=PATH",
                        help="audit a saved HTML file instead of a URL, as `label=path`; repeatable. "
                             "Round 279, for pages that are not deployed yet - the group hub exists only "
                             "on this branch, and a judge that can only see production would say the "
                             "page has no identifiers rather than that it has not shipped.")
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    pages = args.url or (list(DEFAULT_URLS) if not args.file else [])
    rows: list[dict[str, object]] = []
    failures: list[str] = []
    bare_total = 0

    for spec in (args.file or []):
        if "=" not in spec:
            failures.append("%s: expected LABEL=PATH" % spec)
            rows.append({"page": spec, "state": "unreachable", "detail": "expected LABEL=PATH"})
            continue
        label, _, path = spec.partition("=")
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                html = handle.read()
        except OSError as error:
            failures.append("%s: %s" % (label, error))
            rows.append({"page": label, "state": "unreachable", "detail": str(error)[:160]})
            continue
        counts = _counts(html)
        excused = {shape for (frag, shape) in EXCUSED if label.startswith(frag)}
        bare = sum(v["bare"] for k, v in counts.items() if k not in excused)
        bare_total += bare
        rows.append({"page": label, "state": "ok", "counts": counts,
                     "excused": sorted(excused), "unlinked": bare, "bytes": len(html)})

    for page in pages:
        url = args.base.rstrip("/") + (page if page.startswith("/") else "/" + page)
        try:
            html = _fetch(url, args.timeout)
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as error:
            failures.append("%s: %s: %s" % (page, type(error).__name__, error))
            rows.append({"page": page, "state": "unreachable", "detail": str(error)[:160]})
            continue
        counts = _counts(html)
        excused = {shape for (frag, shape) in EXCUSED if page.startswith(frag)}
        bare = sum(v["bare"] for k, v in counts.items() if k not in excused)
        bare_total += bare
        rows.append({"page": page, "state": "ok", "counts": counts,
                     "excused": sorted(excused), "unlinked": bare,
                     "bytes": len(html)})

    if args.json:
        print(json.dumps({"rows": rows, "failures": failures, "unlinked": bare_total}, indent=2))
    else:
        print("  %-26s %s" % ("page", "identifier shapes (linked / bare)"))
        for row in rows:
            if row["state"] != "ok":
                print("  %-26s cannot say: %s" % (row["page"], str(row.get("detail"))[:60]))
                continue
            counts = row["counts"] or {}
            parts = []
            for shape, value in sorted(counts.items()):
                mark = "" if shape in (row["excused"] or []) else ("  <-- bare" if value["bare"] else "")
                parts.append("%s %d/%d%s" % (shape, value["linked"], value["bare"], mark))
            print("  %-26s %s" % (row["page"], " · ".join(parts) or "no identifiers"))
        print()
        print("  unlinked identifiers: %d" % bare_total)
        if failures:
            print("  pages that could not be fetched: %d" % len(failures))
            for line in failures:
                print("    " + line)

    if failures:
        return 3
    return 1 if bare_total else 0


if __name__ == "__main__":
    raise SystemExit(main())
