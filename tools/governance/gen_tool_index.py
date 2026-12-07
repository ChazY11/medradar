#!/usr/bin/env python3
"""Generate `tools/README.md` from the tools themselves, and say which of them a document names.

Round 352, closing the gap round 15 measured: **117 files in `tools/`, zero index.** A tool nobody can find is a tool
nobody runs, and that is not a hypothetical - the two tools this audit added (`anchor_check.py`, `fda_id_check.py`)
went into that directory and were reachable only by someone who already knew their names.

**Generated rather than written**, because a hand-kept index of 117 entries drifts the first time a file is renamed.
`--check` compares the committed file against a fresh generation and exits non-zero on any difference, which makes it
fittable into CI the way `gen_views.py` already is.

**And it records the 「谁跑它」 answer per tool**: which of `AGENTS.md`, `QUALITY_GATES.md`, `BACKLOG.md`,
`constraints` or a test names it. A tool named nowhere is still listed - but it is marked as such, because a row that
says 「unreferenced」 is a reading and a row that says nothing is a decoration.

    python tools/governance/gen_tool_index.py            # write tools/README.md
    python tools/governance/gen_tool_index.py --check    # exit 1 if the file is stale
    python tools/governance/gen_tool_index.py --stdout   # print, write nothing

Exit codes: 0 written or current, 1 stale (with `--check`), 2 could not read the directory.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
INDEX = TOOLS / "README.md"

#: Documents a session reads, and a test file counts as naming a tool too.
NAMED_BY = ("AGENTS.md", "QUALITY_GATES.md", "BACKLOG.md", "docs/radar/AUDIT_20_ROUNDS.md",
            "docs/radar/LINK_VERIFICATION.md", "docs/radar/MERGE_PLAN.md", "LEARNINGS.md",
            "KNOWN_ISSUES.md", "CONSTITUTION.md")


def summary_of(path: Path) -> str:
    """First meaningful line of the module docstring, or a stated absence."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return "**（这个文件解析不了，没有可读的说明）**"
    doc = ast.get_docstring(tree) or ""
    for line in doc.strip().splitlines():
        line = line.strip()
        if line:
            return re.sub(r"\s+", " ", line)[:150]
    return "（没有模块 docstring）"


def naming_corpus() -> str:
    """Every document a tool could be named in, concatenated once."""
    parts: list[str] = []
    for relative in NAMED_BY:
        path = ROOT / relative
        if path.exists():
            parts.append(path.read_text(encoding="utf-8", errors="replace"))
    tests = ROOT / "tests"
    if tests.exists():
        for path in sorted(tests.glob("test_*.py")):
            parts.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def _is_tool_package(path: Path) -> bool:
    """A subdirectory counts only if it holds a ``.py`` file of its own.

    The gate was red on every pull request, including ones that never touched ``tools/``. Cause: this
    enumeration used to be "any directory that is not dot-prefixed", which includes whatever the
    machine happens to have - chief offender ``tools/__pycache__/``. The committed index therefore
    carried a `__pycache__/` bullet while a CI checkout, which has no bytecode, regenerated a file
    without it, so ``--check`` could never agree. Measured 2026-12-08: ``--check`` exited 1 on a
    detached worktree at ``origin/main`` ``8fe0bb12`` with no local changes at all.

    Requiring a real module is the fix rather than a name list: a cache dir holds only ``.pyc``, so
    it drops out by the same rule that keeps an empty scratch directory out - and a contributor can
    no longer turn the gate red by running a tool before running the check.
    """
    if not path.is_dir() or path.name.startswith("."):
        return False
    return any(path.glob("*.py"))


def render() -> str:
    corpus = naming_corpus()
    files = sorted(p for p in TOOLS.glob("*.py") if p.name != "__init__.py")
    packages = sorted(p.name for p in TOOLS.iterdir() if _is_tool_package(p))
    named = 0
    rows: list[tuple[str, str, str]] = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        hit = path.name in corpus
        named += 1 if hit else 0
        rows.append((path.name, summary_of(path), "是" if hit else "**否**"))
    header = (
        "# tools/ — 这个目录里有什么\n\n"
        "**这份文件是生成的，不要手改。**\n\n"
        "```\n"
        "python tools/governance/gen_tool_index.py           # 重新生成\n"
        "python tools/governance/gen_tool_index.py --check   # 过期时 exit 1\n"
        "```\n\n"
        f"`tools/*.py` **{len(files)}** 个，其中 **{named}** 个被某份文档或某个测试点名；"
        f"**{len(files) - named}** 个没有任何东西引用——它们仍然列出来，但那一列写着「否」，"
        "因为一个被点名却没人跑的工具和一个没被点名的工具都不是答案，而看不出区别最糟。\n\n"
        "「点名」统计的是："
        + "、".join(f"`{name}`" for name in NAMED_BY)
        + "，以及 `tests/test_*.py` 的全文。\n\n"
    )
    table = ["| 文件 | 它说自己是干什么的（模块 docstring 首行） | 有东西点名吗 |", "| --- | --- | --- |"]
    table += [f"| `{name}` | {summary} | {hit} |" for name, summary, hit in rows]
    tail = ""
    if packages:
        tail = ("\n\n## 子目录\n\n" + "\n".join(f"- `{name}/`" for name in packages) + "\n")
    return header + "\n".join(table) + tail


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate tools/README.md from the tools themselves.")
    parser.add_argument("--check", action="store_true", help="exit 1 if the committed file is stale")
    parser.add_argument("--stdout", action="store_true", help="print, write nothing")
    args = parser.parse_args()

    if not TOOLS.exists():
        print(f"no tools directory at {TOOLS}", file=sys.stderr)
        return 2

    body = render()
    if args.stdout:
        print(body, end="")
        return 0
    current = INDEX.read_text(encoding="utf-8") if INDEX.exists() else ""
    if args.check:
        if current != body:
            print("tools/README.md is stale - run: python tools/governance/gen_tool_index.py", file=sys.stderr)
            return 1
        print("tools/README.md is current")
        return 0
    INDEX.write_text(body, encoding="utf-8", newline="\n")
    print(f"wrote {INDEX.relative_to(ROOT)} ({len(body)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
