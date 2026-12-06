"""List every public function a module exports and whether anything outside it calls that function.

Round 287. `groups.for_entity` existed for seventeen rounds, was tested, and **nothing called it** - so
`/company?q=MEDTRONIC,+INC.` was a dead end while the function that fixes it sat one import away. That is the
second time this session a capability had no door (round 279: ten hub pages, no links to them).

A test that a function works does not notice that nobody uses it. This does.

    python tools/call_sites.py --module medradar/radar/groups.py --users medradar/radar/pages.py

Exit codes follow the house convention: 0 every public name has a call site, 1 at least one does not,
3 cannot say (module unreadable).

Names that are legitimately unused outside their module are declared in `EXEMPT` with the reason, because an
exemption without a reason becomes a place to hide things.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path


#: (module basename, function name) -> why nothing outside the module needs to call it.
EXEMPT: dict[tuple[str, str], str] = {
    # the module's own entry points are called by tests and by the tool that renders a hub; a page is not the
    # only legitimate caller and "no page calls it" is not evidence of a defect for these
    ("groups.py", "summary"): "called by pages and by tools; the hub's own entry point",
    ("groups.py", "by_key"): "routing helper, called from the dispatcher and from tests",
}


def public_functions(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [node.name for node in tree.body
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")]


def call_names(paths: list[Path], module_stem: str) -> set[str]:
    """Every attribute access `<x>.<name>` and `<x>.<name>(` in the given files."""
    found: set[str] = set()
    for path in paths:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                found.add(node.attr)
            elif isinstance(node, ast.Name):
                # `from .groups import for_entity` then `for_entity(...)` - the import binds the bare name
                found.add(node.id)
    return found


def internal_callers(path: Path) -> dict[str, set[str]]:
    """Which of the module's own functions call each other, so one level of indirection is visible.

    Round 287, and the reason is the first result the tool produced: `clearance_coverage` reported as
    "NO CALL SITE" although `summary()` calls it and `pages.py` calls `summary()`. A direct-call check cannot
    see a chain, and a tool with a false positive in its first run is a tool nobody keeps using.
    """
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return {}
    defs = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    out: dict[str, set[str]] = {name: set() for name in defs}
    for name, node in defs.items():
        for sub in ast.walk(node):
            target = None
            if isinstance(sub, ast.Attribute):
                target = sub.attr
            elif isinstance(sub, ast.Name):
                target = sub.id
            if target in defs and target != name:
                out[target].add(name)
    return out


def audit(*, module: Path, users: list[Path]) -> dict[str, object]:
    names = public_functions(module)
    called = call_names(users, module.stem)
    callers = internal_callers(module)
    exempt = {name: EXEMPT[(module.name, name)] for name in names if (module.name, name) in EXEMPT}
    reachable_via: dict[str, str] = {}
    missing: list[str] = []
    for name in names:
        if name in called or name in exempt:
            continue
        reached = sorted(inner for inner in callers.get(name, ()) if inner in called)
        if reached:
            reachable_via[name] = reached[0]
        else:
            missing.append(name)
    return {"module": str(module), "public": names, "exempt": exempt,
            "users": [str(u) for u in users], "via": reachable_via, "uncalled": missing}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--module", required=True)
    parser.add_argument("--users", nargs="*", default=[], help="files that must call the module")
    parser.add_argument("--users-under", action="append", default=[],
                        help="directory to scan for callers; repeatable. Round 287: passing every path "
                             "explicitly exceeded the Windows command-line limit, and a tree scan is the "
                             "shape the question actually has - 'does anything anywhere call this'.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    module = Path(args.module)
    if not module.is_file():
        print("  cannot say: %s is not a file" % module)
        return 3
    users = [Path(item) for item in args.users]
    for directory in args.users_under:
        base = Path(directory)
        if base.is_dir():
            users.extend(sorted(base.rglob("*.py")))
    readable = [item for item in users
                if item.is_file() and "__pycache__" not in item.parts and item.name != module.name]
    if not readable:
        print("  cannot say: no readable --users file and no --users-under directory")
        return 3

    result = audit(module=module, users=readable)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 1 if result["uncalled"] else 0

    print("  %s" % result["module"])
    print("  %-24s %s" % ("public function", "called from the given files?"))
    for name in result["public"]:
        if name in result["exempt"]:
            mark = "exempt - " + result["exempt"][name][:52]
        elif name in result["uncalled"]:
            mark = "<-- NO CALL SITE"
        elif name in result["via"]:
            mark = "via " + result["via"][name] + "()"
        else:
            mark = "yes"
        print("  %-24s %s" % (name, mark))
    print()
    if result["uncalled"]:
        print("  uncalled: %d" % len(result["uncalled"]))
        for name in result["uncalled"]:
            print("    " + name)
    else:
        print("  uncalled: 0")
    return 1 if result["uncalled"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
