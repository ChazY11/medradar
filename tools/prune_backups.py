#!/usr/bin/env python3
"""按保留份数裁剪三类备份，避免磁盘被无尽增长吃满。

为什么需要它：`medradar/data_pipeline/backup.py` 里早就有 `prune_backups()`，但它没有 CLI，也没有任何定时器调用它，
于是 `var/backup/data` 涨到 9 份（历史上 21 份）、`var/backup/reference` 留了 2 份 3.5 G 的库副本、
`data/radar/backups` 每天再写一个 659 MB 的雷达库快照。实测 2026-12-06：磁盘 98%（余 1.6 GB），
而夜间重建需要约 3 GB——**自检当场报红**，靠手工删副本才救回来。手工救一次不够，得让它自己裁。

三类各自的保留份数（默认值按磁盘体量选）：
  data        var/backup/data/data-backup-*      3 份 × ~490 MB
  radar       data/radar/backups/radar-*.db      2 份 × ~659 MB
  reference   var/backup/reference/reference-*.db 1 份 × ~3.7 GB

默认是**干跑**，只有 --apply 才真删；每类只删最旧的那些，最新的 keep 份永不动。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

DEFAULT_ROOT = Path("/srv/medradar")


def _newest_first(paths: list[Path]) -> list[Path]:
    return sorted(paths, key=lambda item: item.stat().st_mtime, reverse=True)


def plan(root: Path, *, keep_data: int, keep_radar: int, keep_reference: int) -> dict[str, dict]:
    """每一类：保留哪些、删哪些。不改变磁盘。"""
    classes = {
        "data": (root / "var" / "backup" / "data", "data-backup-*", keep_data, True),
        "radar": (root / "data" / "radar" / "backups", "radar-*.db", keep_radar, False),
        "reference": (root / "var" / "backup" / "reference", "reference-*.db", keep_reference, False),
    }
    result: dict[str, dict] = {}
    for name, (folder, pattern, keep, is_dir) in classes.items():
        if not folder.is_dir():
            result[name] = {"folder": str(folder), "keep": keep, "kept": [], "removable": [], "missing": True}
            continue
        items = [path for path in folder.glob(pattern) if path.is_dir() == is_dir]
        ordered = _newest_first(items)
        result[name] = {
            "folder": str(folder),
            "keep": keep,
            "kept": [str(path.name) for path in ordered[:keep]],
            "removable": [(str(path), path.stat().st_size if path.is_file() else 0) for path in ordered[keep:]],
            "missing": False,
        }
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="prune_backups", description=__doc__)
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--keep-data", type=int, default=3)
    parser.add_argument("--keep-radar", type=int, default=2)
    parser.add_argument("--keep-reference", type=int, default=1)
    parser.add_argument("--apply", action="store_true", help="真的删除；不加只打印计划")
    args = parser.parse_args(argv)

    root = Path(args.root)
    planned = plan(root, keep_data=args.keep_data, keep_radar=args.keep_radar,
                   keep_reference=args.keep_reference)

    freed = 0
    removed = 0
    for name, info in planned.items():
        if info["missing"]:
            print(f"  {name:<10} 目录不存在（跳过）")
            continue
        size = sum(bytes_ for _, bytes_ in info["removable"])
        print(f"  {name:<10} 保留 {len(info['kept'])} 份（keep={info['keep']}）· 可删 {len(info['removable'])} 份 · "
              f"{size / 1e6:.0f} MB")
        for path, _ in info["removable"]:
            if args.apply:
                target = Path(path)
                if target.is_dir():
                    import shutil
                    shutil.rmtree(target, ignore_errors=True)
                else:
                    for suffix in ("", "-shm", "-wal"):
                        Path(f"{path}{suffix}").unlink(missing_ok=True)
                removed += 1
            print(f"    {'删' if args.apply else '将删'} {Path(path).name}")

    if args.apply:
        print(f"  已删 {removed} 份，释放约 {size_total(planned) / 1e6:.0f} MB")
    else:
        print("  干跑：没有删除任何东西（加 --apply 才生效）")
    return 0


def size_total(planned: dict[str, dict]) -> int:
    return sum(bytes_ for info in planned.values() for _, bytes_ in info["removable"])


if __name__ == "__main__":
    sys.exit(main())
