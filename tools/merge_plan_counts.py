"""Print the numbers `docs/radar/MERGE_PLAN.md` states, so the file never has to carry them by hand.

Round 282. The plan says of itself:

    **这是给执行合并那个人看的操作单，不是状态文件。** 合并前请重新取一遍数字
    **复核 2026-12-05（第 93 轮）。80 个本分支独有 commit，66 个文件。**
    这一行原来写「48 个 commit，49 个文件」……所以它给的从来不是「当前值」，是「写它那天的值」。

Measured on 2026-12-05 at round 282, the second sentence had itself gone stale:

    claim (round 93)      measured now
    80 unique commits     126
    66 changed files      100
    upstream behind 3      18

That is the third time this pair has been wrong (48 → 34 → 80 → 126), and it is not anyone's carelessness:
a number in a document has to be corrected by a person, and a person only reads the document when they are
about to merge. So the plan will now tell the reader to run this instead.

Exit codes follow the house convention: 0 printed, 3 cannot say (no git, not a repository).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def _git(*args: str, cwd: Path) -> tuple[int, str]:
    try:
        done = subprocess.run(("git",) + args, cwd=str(cwd), capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as error:
        return 3, "%s: %s" % (type(error).__name__, error)
    return done.returncode, (done.stdout if done.returncode == 0 else done.stderr).strip()


def collect(*, upstream: str, root: Path) -> dict[str, object]:
    """Everything the plan asserts, taken from git rather than from the file."""
    out: dict[str, object] = {"upstream": upstream}
    code, text = _git("rev-list", "--count", "%s..HEAD" % upstream, "--no-merges", cwd=root)
    out["unique_commits"] = int(text) if code == 0 and text.isdigit() else None
    code, text = _git("diff", "--name-only", "%s...HEAD" % upstream, cwd=root)
    out["changed_files"] = len([line for line in text.splitlines() if line]) if code == 0 else None
    code, text = _git("rev-list", "--count", "HEAD..%s" % upstream, "--no-merges", cwd=root)
    out["upstream_ahead"] = int(text) if code == 0 and text.isdigit() else None
    code, text = _git("rev-parse", "--short", "HEAD", cwd=root)
    out["head"] = text if code == 0 else None
    code, text = _git("merge-base", "HEAD", upstream, cwd=root)
    out["merge_base"] = text[:8] if code == 0 else None
    # A conflict check is the one thing a count cannot tell you, and the plan claims 「merge-tree 无冲突」
    code, text = _git("merge-tree", "--write-tree", "HEAD", upstream, cwd=root)
    out["clean_merge"] = (code == 0) if code in (0, 1) else None
    if code not in (0, 1):
        out["merge_tree_error"] = text[:200]
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--upstream", default="feat/intel-v2")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    code, _ = _git("rev-parse", "--git-dir", cwd=root)
    if code != 0:
        print("  cannot say: %s is not a git repository" % root)
        return 3

    data = collect(upstream=args.upstream, root=root)
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    def show(label: str, value: object, unit: str = "") -> None:
        print("  %-16s %s" % (label, "cannot say" if value is None else "%s%s" % (value, unit)))

    print("  上游            %s" % data["upstream"])
    show("HEAD", data["head"])
    show("merge base", data["merge_base"])
    show("本分支独有", data["unique_commits"], " commit（不含 merge）")
    show("改动文件", data["changed_files"])
    show("上游领先", data["upstream_ahead"], " commit")
    clean = data.get("clean_merge")
    show("合并冲突", "无" if clean else ("有" if clean is False else None))
    if data.get("merge_tree_error"):
        print("  merge-tree: %s" % data["merge_tree_error"])
    print()
    print("  （这就是 MERGE_PLAN.md 里那一组数；文件本身不再抄它们）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
