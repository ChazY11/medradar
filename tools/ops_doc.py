#!/usr/bin/env python3
"""Generate the parts of `docs/radar/OPS.md` that a machine already knows.

Audit 19 wrote the runbook by hand and recorded its own limit: it is a snapshot that will drift the way the previous
runbook did. This removes the drift from the parts that have an authoritative source:

    units            tools/deploy_drift.py's MANIFEST   (the live files this deployment runs)
    nightly steps    the `mark "<name>"` calls in deploy/preprint_nightly.sh
    data paths       medradar/radar/data_inventory.py's DATASETS
    self-checks      the tools/*.py files that exist

    python3 tools/ops_doc.py            # print the block
    python3 tools/ops_doc.py --write    # rewrite OPS.md's generated section in place
    python3 tools/ops_doc.py --check    # exit 1 if OPS.md's section is stale

The prose stays hand-written: "why this is a tunnel rather than a port" is not derivable from a file list, and
pretending otherwise would produce a document that is generated and wrong.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

START = "<!-- GENERATED:START -->"
END = "<!-- GENERATED:END -->"

#: Prose that has no file to read it from, kept beside the generated tables so the block reads as one section.
PURPOSE = {
    "medradar-radar-web": "127.0.0.1:8791 上的站点",
    "medradar-radar-scheduler": "站点内部调度",
    "medradar-public-tunnel": "localhost.run 出站 ssh：中国境内可达的公网入口",
    "medradar-radar-tunnel": "Cloudflare quick tunnel：海外可达的公网入口",
    "medradar-intel-pipeline": "抓取 → OCR → MAUDE 扫描",
    "medradar-preprint.service": "每天 04:20 跑的夜间任务本体",
    "medradar-preprint.timer": "夜间任务的定时器",
}


def _manifest(root: Path) -> list[tuple[str, str]]:
    source = (root / "tools" / "deploy_drift.py").read_text(encoding="utf-8")
    pairs = re.findall(r'"([^"]+)"\s*:\s*"([^"]+)"', source)
    return [(live, repo) for live, repo in pairs if live.startswith("/")]


def _nightly_steps(root: Path) -> list[str]:
    path = root / "deploy" / "preprint_nightly.sh"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    return re.findall(r'^mark "([^"]+)"', text, re.MULTILINE)


def _datasets(root: Path) -> list[tuple[str, str]]:
    sys.path.insert(0, str(root))
    from medradar.radar.data_inventory import DATASETS  # noqa: PLC0415 - path set above

    return [(label, purpose) for _key, label, _kind, purpose, _cycle in DATASETS]


def _tools_inventory() -> list[dict[str, str]]:
    """Every tool the self-check drives, derived from the check table rather than listed by hand.

    Round 109. `OPS.md` is the handover manual, and it listed the tools it knew about when it was written - so `entry_promote`,
    `entry_probe_check`, `night_consistency` and `selfcheck_sensitivity` were missing from it. A hand-written inventory of a
    moving set goes stale silently; this one is generated from `selfcheck.CHECKS`, so a new tool appears the moment it is
    wired to a check.
    """
    import sys
    from pathlib import Path as _P

    root = _P(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    try:
        from tools.selfcheck import CHECKS  # type: ignore[import-not-found]
    except Exception:  # noqa: BLE001 - the doc still renders without the inventory
        return []

    out: list[dict[str, str]] = []
    for name, argv, meaning, _slow in CHECKS:
        tool = ""
        for item in argv:
            if isinstance(item, str) and item.endswith(".py"):
                tool = str(_P(item).name)
                break
        out.append({"check": str(name), "tool": tool or "（内联在 selfcheck.py 里）",
                    "meaning": str(meaning)})
    return out


def _self_checks(root: Path) -> list[str]:
    """The tools this deployment runs, from the check table plus the ones that are not checks.

    Round 109: the list was hand-written, so `entry_promote`, `entry_probe_check`, `night_consistency` and
    `selfcheck_sensitivity` never appeared in the handover manual. Anything wired to a self-check now shows up on its own; the
    remainder is a short list of tools that are called by the nightly or by hand rather than by a check, and the last section
    of the document says which is which.
    """
    derived = [row["tool"] for row in _tools_inventory() if row["tool"].endswith(".py")]
    extra = ("selfcheck.py",       # the entry point itself
             "ops_doc.py",         # this generator
             "store_probe.py", "quiet_report.py", "live_breakage.py",
             "patent_sources.py", "access_paths.py",
             "rising_terms.py", "fill_abstracts.py", "patent_audit.py")
    seen: list[str] = []
    for name in [*derived, *extra]:
        if name not in seen and (root / "tools" / name).is_file():
            seen.append(name)
    return seen


def render(root: Path) -> str:
    manifest = _manifest(root)
    steps = _nightly_steps(root)
    datasets = _datasets(root)
    checks = _self_checks(root)

    units = [(live, repo) for live, repo in manifest if live.endswith(".service") or live.endswith(".timer")]
    scripts = [(live, repo) for live, repo in manifest if not live.endswith((".service", ".timer"))]

    lines = [START, "",
             "### 单元与命令（由 tools/ops_doc.py 从部署清单生成）", "",
             "| 单元 | 作用 | 仓库副本 |", "| --- | --- | --- |"]
    for live, repo in units:
        # Keep the suffix: a unit and its timer share a stem, and printing "medradar-preprint" twice in one table
        # is exactly the kind of ambiguity this document exists to remove.
        key = Path(live).name
        name = key
        purpose = PURPOSE.get(key) or PURPOSE.get(name) or "—"
        lines.append(f"| `{name}` | {purpose} | `{repo}` |")

    lines += ["", "### 服务器上的脚本（同一份清单）", "", "| 路径 | 仓库副本 |", "| --- | --- |"]
    for live, repo in scripts:
        lines.append(f"| `{live}` | `{repo}` |")

    lines += ["", "### 夜间任务的步骤（从脚本里的 mark 调用读出）", ""]
    if steps:
        lines += [f"{index}. `{step}`" for index, step in enumerate(steps, 1)]
    else:
        lines.append("（读不到夜间脚本）")

    lines += ["", "### 每份数据的用途（从 data_inventory 读出）", "",
              "| 数据 | 回答什么 |", "| --- | --- |"]
    for label, purpose in datasets:
        lines.append(f"| {label} | {purpose} |")

    lines += ["", "### 自检工具", ""]
    # The tool list carries what each one answers, because a list of filenames is a list of things to look up.
    rows = _tools_inventory()
    detail = {row["tool"]: row["meaning"] for row in rows}
    if checks:
        lines += [f"- `tools/{name}`" + (f" —— {detail[name]}" if name in detail else "") for name in checks]
    else:
        lines += ["- （没有找到自检工具）"]
    lines += ["", END]
    return "\n".join(lines)


def splice(document: str, block: str) -> str:
    """Replace the marked section, or append it when the markers are missing."""
    if START in document and END in document:
        head = document.split(START)[0]
        tail = document.split(END, 1)[1]
        return head + block + tail
    return document.rstrip("\n") + "\n\n" + block + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--doc", default="docs/radar/OPS.md")
    parser.add_argument("--write", action="store_true", help="rewrite the section in place")
    parser.add_argument("--check", action="store_true", help="exit 1 when the section is stale")
    args = parser.parse_args()

    root = Path(args.root)
    block = render(root)
    doc_path = root / args.doc

    if args.write:
        current = doc_path.read_text(encoding="utf-8") if doc_path.is_file() else ""
        doc_path.write_text(splice(current, block), encoding="utf-8")
        print(f"  wrote {len(block.splitlines())} generated lines into {doc_path}")
        return 0
    if args.check:
        current = doc_path.read_text(encoding="utf-8") if doc_path.is_file() else ""
        if START not in current or END not in current:
            print("  OPS.md 里没有生成段标记")
            return 1
        existing = current.split(START)[1].split(END)[0]
        wanted = block.split(START)[1].split(END)[0]
        if existing.split() == wanted.split():
            print("  生成段与来源一致")
            return 0
        print("  生成段与来源不一致——运行 --write 更新")
        return 1
    print(block)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
