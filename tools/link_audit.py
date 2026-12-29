"""Every link this site emits must name parameters its route actually accepts.

Why this exists
---------------
Round 80 (audit 27) found that all the "go look up this company's trials" actions pointed at `/trials?q=<name>`, while the
route accepted only `limit` and `dir`. The parameter was dropped in silence: the reader landed on the unfiltered list and
believed they had searched. One instance was caught by hand; the class is checkable by machine, so it should be.

What it checks
--------------
1. Every `@router.get("/path")` / `@router.post(...)` route in `medradar/radar/pages.py`,
   `medradar/radar/api.py` and `medradar/radar/event_library.py`, and the query-parameter names
   each one accepts (`name: ... = Query(...)`, plus path parameters from `{braces}`).
2. Every link target in `medradar/radar/gaps.py` (`GAP_ACTIONS`) and every literal `href="/route?..."` / f-string
   `href="/route?..."` in the page modules.
3. A target whose path matches a route but whose query names are not accepted by that route is a **finding**.

What it deliberately does not do
--------------------------------
It does not follow a link, resolve a placeholder, or judge whether the link is a *good* idea. A link that resolves is not
a link that helps - but a link that cannot resolve is always wrong.

    python tools/link_audit.py            # exit 0 = every target resolves, 1 = findings, 3 = nothing could be checked
    python tools/link_audit.py --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("medradar/radar/pages.py", "medradar/radar/api.py", "medradar/radar/gaps.py")
#: The event library is mounted alongside the page router and is linked from device pages. Teach the
#: audit its routes without scanning its own helper-built hrefs (which use function calls for escaping).
ROUTE_MODULES = (*MODULES, "medradar/radar/event_library.py")

#: Routes mounted on the same app outside the radar routers. `/favicon.svg` is implemented by
#: `medradar/product/api.py` (`@app.get("/favicon.svg")`) and is linked by every page head.
EXTERNAL_ROUTES = {"/favicon.svg": {"name": "favicon", "params": set()}}

#: `@router.get("/trials")` and friends. The prefix is stripped: pages are mounted at the site root.
ROUTE = re.compile(r'@router\.(?:get|post)\(\s*["\']([^"\']+)["\']')
#: `def trials_view(limit: int = Query(50, ...), dir: str = Query("", ...), q: str = Query("", ...))`
DEF_NAME = re.compile(r"\bdef\s+(\w+)\s*\(")
QUERY_PARAM = re.compile(r"(\w+)\s*:\s*[^,=]+=\s*Query\(")
#: Any href, in a plain string or an f-string, with or without a query string.
HREF = re.compile(r"""href=\\?["'](/[^"']*)["']""")
#: `("/some/path", "/other")` pairs inside GAP_ACTIONS.
GAP_PAIR = re.compile(r'\(\s*"[^"]+→?"?\s*,\s*(?:f?)["\']([^"\']+)["\']')


def routes(text: str) -> dict[str, dict[str, Any]]:
    """Path -> {name, params}. A parameter is accepted if it appears as `x: T = Query(...)` or as `{x}` in the path."""
    out: dict[str, dict[str, Any]] = {}
    for match in ROUTE.finditer(text):
        path = match.group(1)
        tail = text[match.end():match.end() + 2000]
        name_match = DEF_NAME.search(tail)
        name = name_match.group(1) if name_match else ""
        signature = tail[:name_match.end() + 900] if name_match else tail
        params = set(QUERY_PARAM.findall(signature))
        params |= set(re.findall(r"\{(\w+)\}", path))
        out[path] = {"name": name, "params": params}
    return out


def _strip_query(target: str) -> tuple[str, list[str]]:
    """The path and the query names, with placeholders ignored (`{where}` is a value, not a parameter name).

    `&amp;` is decoded first: page markup writes `&amp;` inside f-strings, and splitting on a raw `;` turned `dir=` into
    `amp;dir` - four false findings on the first run (round 81).
    """
    parts = urlsplit(target.replace("&amp;", "&"))
    names = []
    for key, _value in parse_qsl(parts.query, keep_blank_values=True):
        if "{" in key or "}" in key:
            continue
        names.append(key)
    path = parts.path or "/"
    return path, names


def links(text: str) -> list[tuple[int, str]]:
    out = []
    for match in HREF.finditer(text):
        line = text[:match.start()].count("\n") + 1
        out.append((line, match.group(1).replace("\\/", "/")))
    return out


def gap_links(text: str) -> list[tuple[int, str]]:
    out = []
    for match in GAP_PAIR.finditer(text):
        line = text[:match.start()].count("\n") + 1
        out.append((line, match.group(1)))
    return out


def audit() -> dict[str, Any]:
    known: dict[str, dict[str, Any]] = {}
    problems: list[dict[str, Any]] = []
    checked = 0
    for module in ROUTE_MODULES:
        path = ROOT / module
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for path_name, info in routes(text).items():
            # The same path can exist in two modules (a page route and an API route). Keep every variant and accept a
            # parameter if *some* route with that path takes it - otherwise the later module silently hides the earlier one.
            known.setdefault(path_name, {"name": info["name"], "params": set()})
            known[path_name]["params"] |= info["params"]

    for _path, _info in EXTERNAL_ROUTES.items():
        known.setdefault(_path, {"name": _info["name"], "params": set(_info["params"])})

    if not known:
        return {"verdict": "unknown", "reason": "一个路由都没解析到——这个检查器自己坏了", "findings": [],
                "checked": 0, "routes": 0}

    for module in MODULES:
        path = ROOT / module
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        found = links(text) + (gap_links(text) if module.endswith("gaps.py") else [])
        for line, target in found:
            if not target.startswith("/"):
                continue
            route_path, names = _strip_query(target)
            route_path = re.sub(r"\{[^}]*\}", "{x}", route_path)
            route = known.get(route_path) or known.get(route_path.rstrip("/")) or known.get(route_path + "/")
            if route is None:
                problems.append({"module": module, "line": line, "target": target, "kind": "no-route",
                                 "detail": f"没有 {route_path} 这个路由"})
                continue
            checked += 1
            unknown = [name for name in names if name not in route["params"]]
            if unknown:
                problems.append({
                    "module": module, "line": line, "target": target, "kind": "unknown-param",
                    "detail": (f"{route_path} 只接受 {'/'.join(sorted(route['params'])) or '（无参数）'}，"
                               f"而链接给了 {'/'.join(unknown)}——参数会被静默丢掉"),
                })
    return {"verdict": "findings" if problems else "ok", "reason": "",
            "findings": problems, "checked": checked, "routes": len(known)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = audit()

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"  解析到 {report['routes']} 个路由 · 核对了 {report['checked']} 条链接")
        for item in report["findings"]:
            print(f"    [{item['kind']}] {item['module']}:{item['line']}  {item['target']}")
            print(f"        {item['detail']}")
        if report["verdict"] == "ok":
            print("  每条链接的参数都能被对应路由接受")

    if report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
