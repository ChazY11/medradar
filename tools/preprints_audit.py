"""Re-derive the four numbers on `/preprints` from the files behind them and compare.

Why this exists
---------------
Audit 29's third question was: is there a surface no check covers at all? This one was: the page's four numbers - total,
downgraded, absent-at-source, unseen - were read by eye every time I touched the page, and never by anything automatic. Round 113
had just shown how a copy of a procedure rots; numbers in prose rot the same way.

    python tools/preprints_audit.py                     # fetch the page, recompute from disk, compare
    python tools/preprints_audit.py --html saved.html    # compare a saved page
    exit 0 agree, 1 disagree, 3 cannot check

The recomputation does not call the page's own code: it reads `bodyless.json` and `paper_abstracts.json` and applies the rules in
words - a record is downgraded when the cache has an abstract for it, absent-at-source when the cache marks it so and it has no
abstract, and unseen is whatever is left.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

#: The four sentences, as the page writes them. Deliberately narrow: if the wording changes, this must be updated with it,
#: and a parse failure then shows up as "cannot say" rather than as a passing check.
def _patterns() -> dict[str, "re.Pattern[str]"]:
    """The four sentences as patterns, built from `bodyless_text` - the same templates the page renders.

    Round 122. These were hand-written Chinese regexes, which made the wording a second copy: changing one word on the page made
    this check answer 「说不了」 and nothing warned anybody. Now the templates are the single source, so a reworded sentence moves
    both sides at once.
    """
    import sys
    from pathlib import Path as _P

    root = _P(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from medradar.radar.bodyless_text import patterns

    return patterns()


PATTERNS = _patterns()


def _int(text: str) -> int:
    return int(text.replace(",", ""))


def page_numbers(html: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for key, pattern in PATTERNS.items():
        match = pattern.search(html)
        if match:
            out[key] = _int(match.group(1))
    return out


def recompute(radar_dir: str) -> dict[str, int]:
    base = Path(radar_dir)
    try:
        payload = json.loads((base / "bodyless.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    rows = payload.get("rows") if isinstance(payload, dict) else payload
    rows = [row for row in (rows or []) if isinstance(row, dict)]
    try:
        cache = json.loads((base / "paper_abstracts.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    cache = cache if isinstance(cache, dict) else {}

    def positive(ident: str, doi: str) -> bool:
        for key in (ident, doi):
            if key and isinstance(cache.get(key), dict) and (cache[key].get("abstract") or "").strip():
                return True
        return False

    def marked(ident: str, doi: str) -> bool:
        for key in (ident, doi):
            entry = cache.get(key) if key else None
            if isinstance(entry, dict) and entry.get("no_abstract"):
                return True
        return False

    from medradar.radar.paper_abstract import notice_kind

    # Round 19: an excerpt of open full text is a different level of downgrade from an author abstract, and the page says so with its own
    # number (215 作者摘要 + 118 只节选 + 12 未查 = 345). This auditor counted all 333 as abstracts and scanned excerpt body text for
    # retraction phrases - the same two errors the page fixed in round 14, still live one level down. Page and checker must read the same
    # corpus the same way or the checker measures a different page.
    downgraded = absent = notices = excerpts = 0
    for row in rows:
        ident, doi = str(row.get("identifier") or ""), str(row.get("doi") or "")
        if positive(ident, doi):
            entry = None
            for key in (ident, doi):
                candidate = cache.get(key) if key else None
                if isinstance(candidate, dict) and str(candidate.get("abstract") or "").strip():
                    entry = candidate
                    break
            if isinstance(entry, dict) and entry.get("excerpt"):
                excerpts += 1
                continue
            downgraded += 1
            # Of the downgraded, how many are a retraction or withdrawal notice rather than an abstract. Round 130: the page
            # said 「215 条已降级」 and 9 of those are notices - true as a count, misleading as a description.
            text = str(entry.get("abstract") or "") if isinstance(entry, dict) else ""
            if notice_kind(text):
                notices += 1
        elif marked(ident, doi):
            absent += 1
    return {"total": len(rows), "downgraded": downgraded, "absent": absent, "excerpts": excerpts,
            "unseen": max(0, len(rows) - downgraded - excerpts - absent), "notices": notices}


def audit(html: str | None, radar_dir: str, *, base: str = "http://127.0.0.1:8791",
          auth: str = "", timeout: float = 120.0) -> dict[str, Any]:
    if html is None:
        request = urllib.request.Request(base.rstrip("/") + "/preprints")
        if auth:
            import base64

            request.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                html = response.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError, TimeoutError) as error:
            return {"verdict": "unknown", "reason": f"页面取不到（{type(error).__name__}）", "findings": []}

    shown = page_numbers(html)
    # A sentence may be absent on purpose: the page omits 「N 条其实是撤稿声明」 when N is zero. That is consistent, not unknown -
    # but only if the recomputation agrees the value is zero, which is why the check runs first here.
    provisional = recompute(radar_dir)
    missing = [key for key in PATTERNS
               if key not in shown and not (provisional and provisional.get(key) == 0)]
    # Fail closed. Comparing only the numbers that happened to parse is how a checker reports "ok" while having read half the
    # page - and the first version did exactly that with two of four.
    if missing:
        return {"verdict": "unknown",
                "reason": f"页面上这几处没解析出来：{'、'.join(missing)}（要么措辞变了，要么页面没渲染完）",
                "findings": [], "missing": missing, "shown": shown}
    actual = provisional
    if not actual:
        return {"verdict": "unknown", "reason": f"读不到 {radar_dir} 里的 bodyless.json", "findings": []}

    findings = [{"key": key, "page": shown[key], "recomputed": actual[key]}
                for key in PATTERNS if key in shown and shown[key] != actual.get(key)]
    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings,
            "missing": missing, "shown": shown, "actual": actual}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--html", default="")
    parser.add_argument("--radar-dir", default=os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    parser.add_argument("--auth-file", default="/etc/medradar/export-audit.cred")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    auth = ""
    if not args.html and args.auth_file:
        try:
            auth = Path(args.auth_file).read_text(encoding="utf-8").strip()
        except OSError:
            auth = ""
    html = Path(args.html).read_text(encoding="utf-8", errors="replace") if args.html else None
    report = audit(html, args.radar_dir, base=args.base, auth=auth)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
    else:
        print(f"  页面：{report['shown']}")
        print(f"  重算：{ {k: report['actual'][k] for k in report['shown']} }")
        for item in report["findings"]:
            print(f"    [{item['key']}] 页面 {item['page']} · 重算 {item['recomputed']}")
        if report["verdict"] == "ok":
            print("  页面上的四个数都能从文件重算出来")
    if report["verdict"] == "unknown":
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
