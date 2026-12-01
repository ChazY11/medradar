"""Write or check `docs/radar/CLAIMS.md` - the hand-written claims and what stands behind each.

    python tools/claims_doc.py --write
    python tools/claims_doc.py --check     # exit 1 when the document is stale or a claim names a check that does not exist

A claim may name a check; if it names one that is not in `selfcheck.CHECKS`, that is a finding, because the claim then reads as
covered while nothing covers it.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The tool imports `medradar.radar.claims`, so the repository root has to be importable before the first import happens - the
# first run died with `ModuleNotFoundError: No module named 'medradar'` because it was only added inside `_checks()`.
if __package__ in (None, ""):
    import sys as _sys

    if str(ROOT) not in _sys.path:
        _sys.path.insert(0, str(ROOT))

START = "<!-- claims:start -->"
END = "<!-- claims:end -->"


def _checks() -> list[str]:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tools.selfcheck import CHECKS  # type: ignore[import-not-found]

    return [str(case[0]) for case in CHECKS]


def problems() -> list[dict[str, str]]:
    from medradar.radar.claims import CLAIMS

    known = set(_checks())
    out: list[dict[str, str]] = []
    for claim in CLAIMS:
        if claim.covered_by and claim.covered_by not in known:
            out.append({"claim": claim.id, "why": f"写着由「{claim.covered_by}」覆盖，但自检里没有这一项"})
        if not claim.covered_by and not claim.note:
            out.append({"claim": claim.id, "why": "既没有检查覆盖，也没写为什么还留着手写"})
    return out


def render() -> str:
    from medradar.radar.claims import CLAIMS

    lines = [START, "",
             "### 手写断言清单（由 tools/claims_doc.py 从 medradar/radar/claims.py 生成）", "",
             "页面上的两句话不是一回事：算出来的那句有检查重算，写下来的那句没有。这张表列出**写下来的**，",
             "以及有没有东西替它们站岗。", "",
             "| 断言 | 出现位置 | 谁在盯着 | 说明 |",
             "| --- | --- | --- | --- |"]
    for claim in CLAIMS:
        guard = f"`{claim.covered_by}`" if claim.covered_by else "**没有**"
        lines.append(f"| {claim.text} | {claim.where} | {guard} | {claim.note or ''} |")
    covered = sum(1 for claim in CLAIMS if claim.covered_by)
    lines += ["", f"共 {len(CLAIMS)} 条手写断言，其中 {covered} 条有检查重算、{len(CLAIMS) - covered} 条只有说明。", END]
    return "\n".join(lines)


def splice(document: str, block: str) -> str:
    if START in document and END in document:
        head = document.split(START)[0]
        tail = document.split(END, 1)[1]
        return head + block + tail
    return document.rstrip("\n") + "\n\n" + block + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--doc", default="docs/radar/CLAIMS.md")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root)
    block = render()
    doc = root / args.doc
    found = problems()
    if found:
        for item in found:
            print(f"  [{item['claim']}] {item['why']}")
        return 1
    if args.write:
        current = doc.read_text(encoding="utf-8") if doc.is_file() else "# 手写断言\n"
        doc.write_text(splice(current, block), encoding="utf-8")
        print(f"  wrote {len(block.splitlines())} generated lines into {doc}")
        return 0
    if args.check:
        current = doc.read_text(encoding="utf-8") if doc.is_file() else ""
        if block.strip() not in current:
            print("  清单与 claims.py 不一致——运行 --write 更新")
            return 1
        print("  手写断言清单与来源一致")
        return 0
    print(block)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
