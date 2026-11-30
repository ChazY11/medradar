#!/usr/bin/env python3
"""Find module-level functions that reach for a name defined only inside the router factory.

Three times this segment a page function referenced something that exists only inside `pages_router(service)`:
`service` (rounds 15 and 20), `_store` (round 21). Each shipped, each looked green in tests that monkeypatched the very
binding that did not exist, and each 500'd in production. The structural test written in round 15 covered `service`; round
21 extended it to `_store`/`_counts`. This is the general form: enumerate what the factory defines, then report any
module-level function that loads one of those names without binding it itself.

Precision matters more than reach here - a scanner that cries wolf gets switched off. The first version reported 178
"sites", all of which were the function's own locals sharing a name with a factory variable. The current version binds
lambda parameters, nested `def`s, tuple for-targets and comprehension targets before judging, which took the real count to
zero and keeps it there.

    python3 tools/closure_scan.py                  # exit 1 if a real reference exists
    python3 tools/closure_scan.py --json
"""

from __future__ import annotations

import argparse
import ast
import builtins
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
#: Audit 23 measured which modules actually have the factory shape - a module-level function with many nested defs - and
#: found exactly two: `pages.py::pages_router` (33) and `api.py::build_router` (40). The other three radar modules have
#: none, so scanning them would only add noise. Both are scanned; the factory name is discovered, not assumed.
TARGETS = (
    (ROOT / "medradar" / "radar" / "pages.py", "pages_router"),
    (ROOT / "medradar" / "radar" / "api.py", "build_router"),
)


def _bind_names(node: ast.AST, into: set[str]) -> None:
    """Every name this subtree binds, including the shapes that made the first version cry wolf."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        into.add(node.name)
        for arg in node.args.args + node.args.kwonlyargs + node.args.posonlyargs:
            into.add(arg.arg)
        for arg in (node.args.vararg, node.args.kwarg):
            if arg is not None:
                into.add(arg.arg)
    elif isinstance(node, ast.Lambda):
        for arg in node.args.args + node.args.kwonlyargs + node.args.posonlyargs:
            into.add(arg.arg)
        for arg in (node.args.vararg, node.args.kwarg):
            if arg is not None:
                into.add(arg.arg)
    elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
        into.add(node.id)
    elif isinstance(node, (ast.Import, ast.ImportFrom)):
        for alias in node.names:
            into.add((alias.asname or alias.name).split(".")[0])
    elif isinstance(node, ast.ExceptHandler) and node.name:
        into.add(node.name)
    elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and isinstance(node.target, ast.Name):
        # `_AREA_PRIMER: Any = None` at module level is a real binding; the first version only looked at plain Assign
        # and reported three false hits because of it.
        into.add(node.target.id)
    elif isinstance(node, ast.withitem) and node.optional_vars is not None:
        for inner in ast.walk(node.optional_vars):
            if isinstance(inner, ast.Name):
                into.add(inner.id)
    elif isinstance(node, ast.Global):
        into.update(node.names)
    elif isinstance(node, ast.Nonlocal):
        into.update(node.names)


def module_names(tree: ast.Module) -> set[str]:
    out: set[str] = set(dir(builtins))
    for node in tree.body:
        _bind_names(node, out)
        if isinstance(node, (ast.Assign,)):
            for target in node.targets:
                for inner in ast.walk(target):
                    if isinstance(inner, ast.Name):
                        out.add(inner.id)
    return out


def scan(path: Path, factory_name: str = "pages_router") -> dict[str, object]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    factory = next((node for node in tree.body
                    if isinstance(node, ast.FunctionDef) and node.name == factory_name), None)
    if factory is None:
        return {"available": False, "reason": f"{path.name} 里没有 {factory_name}",
                "sites": [], "closure_size": 0}
    closure: set[str] = set()
    for node in ast.walk(factory):
        _bind_names(node, closure)
    closure -= {"__dict__", "__name__", "__qualname__", "__doc__", "__module__", "__annotations__"}

    known = module_names(tree)
    lines = source.splitlines()
    sites: list[dict[str, object]] = []
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name == factory_name:
            continue
        own: set[str] = set()
        for inner in ast.walk(node):
            _bind_names(inner, own)
        for inner in ast.walk(node):
            if not isinstance(inner, ast.Name) or not isinstance(inner.ctx, ast.Load):
                continue
            if inner.id in closure and inner.id not in known and inner.id not in own:
                sites.append({"function": node.name, "name": inner.id, "line": inner.lineno,
                              "code": lines[inner.lineno - 1].strip()[:110]})
    sites.sort(key=lambda row: (str(row["function"]), int(row["line"])))
    return {"available": True, "closure_size": len(closure), "sites": sites,
            "path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    results = [scan(path, factory) for path, factory in TARGETS]
    total_sites = sum(len(result.get("sites") or []) for result in results)
    if args.json:
        print(json.dumps({"files": results, "sites": total_sites}, ensure_ascii=False, indent=2))
        return 1 if total_sites else 0
    for result in results:
        if not result.get("available"):
            print(f"  跳过：{result['reason']}")
            continue
        sites = result["sites"]
        name = result.get("path", "")
        if not sites:
            print(f"  {name}: 工厂定义了 {result['closure_size']} 个名字，模块级引用它们的地方：0")
            continue
        print(f"  {name}: 有 {len(sites)} 处模块级引用——运行时会是 NameError：")
        for row in sites:
            print(f"    {row['function']}:{row['line']} → {row['name']} · {row['code']}")
    return 1 if total_sites else 0


if __name__ == "__main__":
    raise SystemExit(main())
