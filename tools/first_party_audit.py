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
    # Round 315. **`/preprints` links seventy PMC ids and the audit could not see any of them.** It reported
    # `0 bare` on a page carrying seventy-one, which is a zero about the shape list rather than about the page -
    # the same sentence rounds 306, 313 and 314 each produced.
    #
    # Both patterns are precise, which is why they are here and the three-uppercase one is not: `PMC\d{6,9}` and
    # `10.\d{4,9}/…` match nothing else on these pages. Measured on the deployed `/preprints` before adding them:
    # PMID 0/0, and the only DOI outside an anchor is inside a quoted retraction notice.
    ("PMCID", re.compile(r"\bPMC\d{6,9}\b")),
    ("DOI", re.compile(r"\b10\.\d{4,9}/[A-Za-z0-9._()/:+-]{3,}")),
)

#: Pages worth auditing by default: the ones that render rows of records.
#: Pages that must carry an outbound link, checked at page level rather than by shape.
#:
#: Round 313. `_first_party_url` handles **six** shapes; `SHAPES` above matches **four** - `product_code` and
#: `udi_di` are unguarded. Adding `product_code` as a bare three-uppercase pattern was measured and rejected:
#:
#:     /code?code=NGY            bare=7    NGY×4 · CFR · FDA · UDI
#:     /trials?q=medtronic       bare=5    RAS×2 · URO · FDA · UDI
#:     /device?query=K213506     bare=109  ISO×24 · IRU×17 · DQG×16 · ELI×6 · DZE×5 · FDA×4 · CFA …
#:
#: A hundred-and-nine findings on one page, of which `ISO` alone is twenty-four, is not a guard - it is noise that
#: would train a reader to ignore the tool. So the case that matters is asserted at the page level instead, where
#: it has no false positives: a product-code page must reach the FDA's own classification record.
PAGE_ASSERTIONS: tuple[tuple[str, str, str], ...] = (
    ("/code", "fda.gov", "a product-code page must link to the FDA classification record"),
)


def _page_findings(page: str) -> list[dict[str, str]]:
    """Page-level assertions - a fact about the page, not about an identifier shape."""
    out: list[dict[str, str]] = []
    for fragment, host, reason in PAGE_ASSERTIONS:
        if not _matches(page, fragment) and not _matches(page, fragment + "*"):
            continue
        out.append({"page": page, "needs": host, "reason": reason})
    return out


DEFAULT_URLS = (
    "/",
    "/trials?q=medtronic",
    "/paper?q=medtronic",
    "/company?q=medtronic",
    "/company?q=abbott",
    "/device?query=infusion",
    # Round 302. The device page was in this list as `query=infusion`, which is a *brand* search and renders
    # the "not found" path. An identifier search renders the clearance table - measured `/device?query=K213506`
    # carries **20 bare K numbers**, and `query=INFUSE` five. The default list was sampling the one shape of
    # that page which could not show the defect.
    "/device?query=K213506",
    "/lineage",
    "/groups",
    # Round 319. **「一家一页」 did have URLs after all** - `/company?q=<group>` is reversed to the group hub by
    # the router (round 286), so all ten are reachable and gate-checkable. Measured on the deployed service:
    # `/company?q=Medtronic` renders 「美敦力（Medtronic）在 FDA 注册表里是 14 个法人、98,258 台器械…」, the group
    # verdict, not a legal-entity page. `/groups` itself answers **404** there because it is not deployed yet.
    #
    # The ten are listed by their English names as `groups.py` holds them, quoted the way a browser sends them.
    # This is the only place the coverage of 「每页可核查」 can be asserted for the ten, so it belongs in the
    # default list rather than in a hand-run command.
    "/company?q=Medtronic",
    "/company?q=Johnson%20%26%20Johnson",
    "/company?q=Boston%20Scientific",
    "/company?q=Zimmer%20Biomet",
    "/company?q=Stryker",
    "/company?q=Becton%20Dickinson",
    "/company?q=Abbott",
    "/company?q=Siemens%20Healthineers",
    "/company?q=Baxter",
    "/company?q=GE%20HealthCare",
    # Round 312. `/groups` links every shared code to its `/code` page, so that page is the landing point of the
    # trail - and it was only ever audited under `NGY`. Measured on 2026-12-05: the deployed page carries
    # **0 outbound links**, the branch carries exactly **1**, `accessdata.fda.gov/…/cfPCD/classification.cfm?ID=…`.
    # GCJ is one of the eight-group codes, which is the case the matrix sends a reader into.
    "/code?code=NGY",
    "/code?code=GCJ",
    "/preprints",
    "/sources",
)

#: `(page fragment, shape)` pairs that are citations inside sentences, not table cells. Each needs a
#: reason, and a reason that stops being true should be deleted rather than left as a comment.
EXCUSED = {
    # Round 303. **The fragment says whether it is a prefix.** A fragment ending in `*` matches by prefix;
    # anything else must match the page exactly.
    #
    # Round 302 added caps and that was not enough, because the root cause was the match itself: `("/", "510k")`
    # used `page.startswith("/")`, which is true of **every path on the site**. The first run of the capped
    # version excused `/company?q=medtronic` - a page nobody had ever written an excuse for. Measured:
    #
    #     "/".startswith("/")             True
    #     "/company?q=medtronic".startswith("/")   True
    #
    # A cap bounds how much an over-broad pattern can hide; it does not narrow the pattern. `/device*` is a
    # prefix on purpose (any query), `/` and `/lineage` are exact.
    ("/device*", "510k"):
        ("a form or an explanation naming one K number in a sentence - prose, not a row", 2),
    # Round 227: the landing page and the lineage form each name one K number in a sentence telling the
    # reader what they can search by. A citation is not a row, and linking it would add a link to a
    # sentence rather than a route to a record.
    ("/", "510k"):
        ("the landing page names K213506 in the sentence explaining what can be searched - prose", 1),
    ("/lineage", "510k"):
        ("the lineage form names K213440 in the sentence explaining what the form takes - prose", 1),
    # Round 315. Two PMC ids appear inside sentences rather than in a table cell, and `PMC\d{6,9}` is precise
    # enough that the distinction is worth making rather than excusing the page wholesale.
    ("/", "PMCID"):
        ("the landing page names PMC13713206 as an example of what the box takes - prose", 1),
    ("/paper*", "PMCID"):
        ("the paper form names PMC13713206 in the sentence explaining what to type - prose", 1),
}


def _matches(page: str, fragment: str) -> bool:
    """`/device*` is a prefix on purpose; everything else must be the page exactly.

    Round 303. The first version used `page.startswith(fragment)` for all of them, and `("/", "510k")` therefore
    matched every path on the site - the landing page's one-sentence excuse covered `/company`, `/device`,
    `/trials`, and anything else with a single bare K number. A cap did not help: it bounded how much the
    pattern could hide, not how wide it was.
    """
    if fragment.endswith("*"):
        # Round 303. A prefix must end at a boundary. Measured: `"/devicex".startswith("/device")` is True, so a
        # bare `startswith` would have let a `/device*` excuse reach a path that is not the device page at all.
        # The next character after the prefix has to be `?` or nothing.
        stem = fragment[:-1]
        if not page.startswith(stem):
            return False
        rest = page[len(stem):]
        return rest == "" or rest.startswith("?")
    return page == fragment


def _excused(page: str, counts: dict[str, dict[str, int]]) -> set[str]:
    """Shapes excused on this page - and only while the bare count stays within the entry's cap.

    Round 302 added the cap; round 303 fixed the match. Both were needed: six real device queries carried
    **42 bare identifiers, zero linked**, and the largest - `/device?query=K213506` - had **20 bare K numbers**
    that a prefix rule was passing as prose. A citation is one identifier; the cap says so.
    """
    out: set[str] = set()
    for (fragment, shape), (reason, cap) in EXCUSED.items():
        if not _matches(page, fragment):
            continue
        present = counts.get(shape) or {}
        bare = int(present.get("bare", 0) or 0)
        # Round 315. **Only a shape that is actually on the page can be excused.** The first version read
        # `counts.get(shape, {}).get("bare", 0)`, which is 0 for an absent shape - and 0 is within every cap, so
        # `/` "excused" PMCID before PMCID was a shape at all. Harmless to the total (an absent shape contributes
        # no bare count either way) but wrong to report, and it only surfaced when a second shape landed on a
        # page that already had an excuse entry.
        if bare and bare <= cap:
            out.add(shape)
    return out


def _fetch(url: str, timeout: float) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def _counts(html: str, url: str = "") -> dict[str, dict[str, int]]:
    """For each shape: how many appear inside an anchor, and how many outside one.

    Round 317. **HTML comments are stripped first.** The device page ships five rationale comments between the
    whole site - `<!-- Round 201: the lede used to sit below the form … -->`, `<!-- Round 6 (programme): … measured
    on /device?query=K213506, the field word-cloud started at character 409 -->` - and the last one contains a K
    number. The audit counted it as a bare identifier, which it is not: a reader never sees it, so nothing was
    asked of it and nothing broke. A check that measures source rather than content reports defects nobody can
    act on, and one of those is enough to teach a reader to ignore the tool.

    Measured before stripping: `/` 3 comments, `/device?query=K213506` 2, and no other default page any.
    """
    without_comments = re.sub(r"<!--.*?-->", " ", html, flags=re.S)
    # Round 269: 引用原文（`<pre>` / `<details>`）**也是文本**。
    # 规则原文是「表格里的裸号是死路，句子里的同一个串是引用」——引用原文是这条规则的极端情形：
    # FDA 摘要自己就印着「K213506 - April Lee Page 2」。若把引用算成死号，`/device` 永远到不了 0，
    # 而那 0 说的不是页面有缺陷，是工具量错了对象。
    without_quotes = re.sub(r"<(pre|details)\b[^>]*>.*?</\1>", " ", without_comments, flags=re.S)
    inside = " ".join(re.findall(r"<a\b[^>]*>(.*?)</a>", without_quotes, flags=re.S))
    outside = re.sub(r"<a\b[^>]*>.*?</a>", " ", without_quotes, flags=re.S)
    out: dict[str, dict[str, int]] = {}
    # Round 269: 页面**自己的**那个号不是死路——读者已经在它指向的那条记录上。
    # `/device?query=K213506` 的标题、时间轴（「FDA 批准 K213506」）、反向栏自引都属于这一类。
    # 把它算成裸号只会让页面为了「0 裸号」去自链，那是为了指标而做的动作，不是给读者的功能。
    own = _own_identifier(url)
    for name, pattern in SHAPES:
        linked = len(pattern.findall(inside))
        bare_tokens = pattern.findall(outside)
        if own:
            bare_tokens = [token for token in bare_tokens if token.upper() != own]
        bare = len(bare_tokens)
        if linked or bare:
            out[name] = {"linked": linked, "bare": bare}
    return out


def _own_identifier(url: str) -> str:
    """从 URL 的查询串里认出这个页面自己的标识符（K/P/NCT/DOI/PMCID）。"""
    match = re.search(r"[?&](?:query|q)=([A-Za-z0-9._/-]+)", url)
    if not match:
        return ""
    candidate = match.group(1).strip().upper()
    for _name, pattern in SHAPES:
        found = pattern.fullmatch(candidate)
        if found:
            return candidate
    return ""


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
        counts = _counts(html, url)
        excused = _excused(label, counts)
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
        counts = _counts(html, url)
        excused = _excused(page, counts)
        bare = sum(v["bare"] for k, v in counts.items() if k not in excused)
        bare_total += bare
        # Round 313. Page-level assertions run here, where the rendered page is in hand. A missing outbound link
        # is a finding even though no identifier shape accounts for it - a product-code page prints `GCJ` four
        # times and it is the page's own subject, not a stray token.
        missing = []
        for finding in _page_findings(page):
            if finding["needs"] not in html:
                missing.append(finding)
                bare_total += 1
                failures.append("%s: must link to %s (%s)" % (page, finding["needs"], finding["reason"]))
        rows.append({"page": page, "state": "ok", "counts": counts,
                     "excused": sorted(excused), "unlinked": bare,
                     "page_assertions_missing": missing,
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
