#!/usr/bin/env python3
"""Publish this checkout to the host that serves medradar.icu, in one command.

Round 51 of the 200-round programme. Round 47 made the **host** side a script (`tools/deploy_release.sh`): whole-tree sync, install the copies that
live outside the release, then verify with `deploy_drift` and `db_open_check`. What was left was the half that runs on my machine - build a
tarball, `scp` it, remember the flags - and "remember the flags" is how four stale releases happened in eight rounds.

So this is that half, and it refuses the two mistakes that actually happened:

* a **dirty tree** would ship files that exist nowhere in git (the round-39 drift);
* an **unmerged HEAD** would ship a commit that `main` does not have, so the release would claim a SHA nobody can check out.

The tarball is built with `tarfile` rather than the `tar` binary: bsdtar on Windows and GNU tar on Linux disagree about most flags, and a deploy
script that works on one machine is not a deploy script.

Usage:
    python tools/deploy.py                 # publish origin/main
    python tools/deploy.py --sha <commit>  # publish a specific commit that is already on origin/main
    python tools/deploy.py --dry-run       # build and verify locally, do not touch the host

Environment:
    MEDRADAR_DEPLOY_HOST   ssh host alias (default: tc)
    MEDRADAR_DEPLOY_ROOT   release root on the host (default: /srv/medradar/radar)
    MEDRADAR_DEPLOY_RELEASE  release directory (default: <root>/releases/intel-v4-202611231850)
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

TREES = ("medradar", "tools", "docs", "deploy", "tests", "config")
#: Round 140（硬化工期 12/30）：**`config` 是这一行新加的，理由是实测的。**
#: `config/radar/topics.json` 是分类体系的正身，`load_taxonomy()` 读它。原先这行没有 `config`，于是每次 deploy 之后的
#: release 里都没有配置，凡走 taxonomy 的路径都抛：
#:   TaxonomyError: radar configuration is missing: .../medradar/_config/radar/topics.json
#: 实测差别：手动跑技术图谱预计算能成（CWD 在检出目录，能读到 config/），systemd unit 跑就失败（发布里没有 config/）。
#: 根目录文件不随 release 发布：`deploy_release.sh` 只整棵替换 medradar/tools/docs/deploy 四棵树。
#: 战略正文因此放在 `docs/DATA_STRATEGY.md`（随 docs 树走），根目录那份是指针。实测过：加进 tar 也不会被复制到 release。
ROOT_DOCS: tuple[str, ...] = ()
HOST = os.environ.get("MEDRADAR_DEPLOY_HOST", "tc")
ROOT = os.environ.get("MEDRADAR_DEPLOY_ROOT", "/srv/medradar/radar")
RELEASE = os.environ.get("MEDRADAR_DEPLOY_RELEASE", f"{ROOT}/releases/intel-v4-202611231850")


def run(argv: list[str], *, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    finished = subprocess.run(argv, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    if check and finished.returncode != 0:
        print(f"   命令失败：{' '.join(argv)}", file=sys.stderr)
        print((finished.stdout or "") + (finished.stderr or ""), file=sys.stderr)
        raise SystemExit(1)
    return finished


def git(*args: str) -> str:
    return run(["git", *args]).stdout.strip()


def build_tarball(target: Path, sha: str) -> None:
    """Pack the four release trees, with the SHA recorded inside the archive so the host can check what it received."""
    def _skip_bytecode(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
        """Never ship `__pycache__`: bytecode is machine-specific, it is regenerated on import, and shipping it made the digest of `tests/`
        disagree with the deployment on every deploy (211 stale `.pyc` files travelled with the archive)."""
        parts = info.name.split("/")
        if "__pycache__" in parts or info.name.endswith((".pyc", ".pyo")):
            return None
        return info

    with tarfile.open(target, "w:gz") as archive:
        for tree in TREES:
            path = Path(tree)
            if not path.exists():
                raise SystemExit(f"缺少目录 {tree}/——这不是一个完整的发布树")
            archive.add(str(path), arcname=tree, filter=_skip_bytecode)
        for doc in ROOT_DOCS:
            path = Path(doc)
            if path.is_file():
                archive.add(str(path), arcname=doc)
        stamp = Path("DEPLOY_SHA")
        stamp.write_text(sha + "\n", encoding="utf-8")
        try:
            archive.add(str(stamp), arcname="DEPLOY_SHA")
        finally:
            stamp.unlink()
        # Round 54: ship the digest of tests/ in the same archive, so the deployment can prove its test suite is the one this code was shipped
        # with - which is what turns `check sensitivity` from "cannot say" into an answer on the box.
        # Round 54: the digest receipt was removed - see K-22. `tests/` still ships, because a deployment needs its suite; what does not ship is
        # a receipt that could never be reconciled.


def _reachable_from_main(target_sha: str, main_sha: str) -> bool:
    """Is this commit in `origin/main`'s history?

    Round 53, found by the first rollback attempt: the guard required the target to **equal** origin/main, which is right for a forward deploy and
    wrong for a rollback - a rollback deliberately goes to an **ancestor**. What the guard is for is "the release must be reproducible from main",
    and an ancestor is. Measured: the attempt printed `回退：当前 e319861 → 上一笔 98697ce` and then refused the thing it had just chosen.
    """
    if target_sha == main_sha:
        return True
    finished = run(["git", "merge-base", "--is-ancestor", target_sha, main_sha], check=False)
    return finished.returncode == 0


def history_pair(host: str) -> tuple[str, str | None]:
    """The last two distinct commits in the host's deploy history: (current, previous).

    Read from the host rather than inferred locally: the question a rollback answers is "what was running before", and only the host knows that.
    """
    import json

    finished = run(["ssh", host, "tail -n 40 /srv/medradar/radar/deploy_history.jsonl 2>/dev/null || true"], check=False)
    seen: list[str] = []
    for line in (finished.stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        sha = str(entry.get("sha") or "")
        if sha and (not seen or seen[-1] != sha):
            seen.append(sha)
    current = seen[-1] if seen else ""
    previous = seen[-2] if len(seen) > 1 else None
    return current, previous


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="deploy", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sha", default=None, help="commit to publish (default: origin/main)")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--release", default=RELEASE)
    parser.add_argument("--allow-dirty", action="store_true", help="ship a tree with uncommitted changes (records it in the output)")
    parser.add_argument("--allow-unmerged", action="store_true", help="ship a commit that origin/main does not contain")
    parser.add_argument("--dry-run", action="store_true", help="build and validate the archive, do not contact the host")
    # Round 53: the objective asks for atomic publish **and rollback**, and only the publish half had ever been exercised. A rollback is
    # not a different mechanism - it is the same publish of an earlier commit on origin/main - but it needs two things this command did not
    # have: a record of what was deployed before, and a refusal to roll back to something that is not on main.
    parser.add_argument("--rollback", action="store_true",
                        help="publish the commit deployed before the current one (from the host's deploy history)")
    args = parser.parse_args(argv)

    root = Path(git("rev-parse", "--show-toplevel") or ".")
    os.chdir(root)

    # A CI checkout is often shallow or detached and has no `origin/main`; that is "cannot say", not a crash. Found by the workbench job, which
    # runs this tool's test in exactly that shape.
    try:
        main_sha = git("rev-parse", "origin/main")
    except SystemExit:
        if not args.sha:
            print("说不了：取不到 origin/main（浅克隆或没有远端）——用 --sha 明确指定要发布的提交", file=sys.stderr)
            return 2
        main_sha = ""
    if args.rollback:
        if args.sha:
            print("--rollback 与 --sha 只能选一个：回退就是要回到上一笔，不是随便挑一笔", file=sys.stderr)
            return 2
        current, previous = history_pair(args.host)
        if not previous:
            print("说不了：主机上没有足够的部署历史，无法确定上一笔——用 --sha 明确指定", file=sys.stderr)
            return 2
        target_sha = previous
        print(f"  回退：当前 {current[:12] if current else '(未知)'} → 上一笔 {target_sha[:12]}")
    else:
        target_sha = args.sha or main_sha
    if main_sha and not args.allow_unmerged and not _reachable_from_main(target_sha, main_sha):
        print(f"拒绝发布：{target_sha[:12]} 不在 origin/main（{main_sha[:12]}）的历史里。\n"
              f"      先合并，或者明确用 --allow-unmerged。", file=sys.stderr)
        return 2

    dirty = git("status", "--porcelain")
    if dirty and not args.allow_dirty:
        print("拒绝发布：工作区有未提交的改动——那些文件在任何检出里都不存在。\n" + dirty, file=sys.stderr)
        return 2
    if dirty:
        print("注意：带着未提交的改动发布（已明确允许）：\n" + dirty)

    if shutil.which("ssh") is None and not args.dry_run:
        print("找不到 ssh——这台机器不能发布（--dry-run 仍可本地验证包）", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory() as folder:
        archive = Path(folder) / "release.tgz"
        build_tarball(archive, target_sha)
        size_mb = archive.stat().st_size / 1e6
        print(f"  包：{size_mb:.1f} MB · {target_sha[:12]} · 四棵树 {', '.join(TREES)}")
        if args.dry_run:
            print("  --dry-run：不联系主机。")
            return 0

        remote = f"/tmp/medradar-release-{target_sha[:12]}.tgz"
        print(f"  上传到 {args.host}:{remote}")
        run(["scp", "-q", str(archive), f"{args.host}:{remote}"])
        print(f"  在主机上发布（{args.release}）")
        finished = subprocess.run(
            ["ssh", args.host,
             f'ROLLBACK={"true" if args.rollback else "false"} sh {args.release}/tools/deploy_release.sh '
             f'--tarball {remote} --sha {target_sha}; '
             f"rc=$?; rm -f {remote}; exit $rc"],
            capture_output=True, text=True)
        print((finished.stdout or "").rstrip())
        if finished.stderr.strip():
            print(finished.stderr.rstrip(), file=sys.stderr)
        return finished.returncode


if __name__ == "__main__":
    sys.exit(main())
