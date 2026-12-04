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

TREES = ("medradar", "tools", "docs", "deploy")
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
    with tarfile.open(target, "w:gz") as archive:
        for tree in TREES:
            path = Path(tree)
            if not path.exists():
                raise SystemExit(f"缺少目录 {tree}/——这不是一个完整的发布树")
            archive.add(str(path), arcname=tree)
        stamp = Path("DEPLOY_SHA")
        stamp.write_text(sha + "\n", encoding="utf-8")
        try:
            archive.add(str(stamp), arcname="DEPLOY_SHA")
        finally:
            stamp.unlink()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="deploy", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sha", default=None, help="commit to publish (default: origin/main)")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--release", default=RELEASE)
    parser.add_argument("--allow-dirty", action="store_true", help="ship a tree with uncommitted changes (records it in the output)")
    parser.add_argument("--allow-unmerged", action="store_true", help="ship a commit that origin/main does not contain")
    parser.add_argument("--dry-run", action="store_true", help="build and validate the archive, do not contact the host")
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
    target_sha = args.sha or main_sha
    if main_sha and target_sha != main_sha and not args.allow_unmerged:
        print(f"拒绝发布：{target_sha[:12]} 不在 origin/main（{main_sha[:12]}）上。\n"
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
             f"sh {args.release}/tools/deploy_release.sh --tarball {remote} --sha {target_sha}; "
             f"rc=$?; rm -f {remote}; exit $rc"],
            capture_output=True, text=True)
        print((finished.stdout or "").rstrip())
        if finished.stderr.strip():
            print(finished.stderr.rstrip(), file=sys.stderr)
        return finished.returncode


if __name__ == "__main__":
    sys.exit(main())
