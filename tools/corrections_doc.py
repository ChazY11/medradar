"""Write or check `docs/radar/CORRECTIONS.md` - the register of claims that were wrong.

    python tools/corrections_doc.py --write
    python tools/corrections_doc.py --check     # exit 1 when the document is stale
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

START = "<!-- corrections:start -->"
END = "<!-- corrections:end -->"


def render() -> str:
    from medradar.radar.corrections import CORRECTIONS, by_kind

    counts = by_kind()
    lines = [START, "",
             "### 说过但说错了的（由 tools/corrections_doc.py 从 medradar/radar/corrections.py 生成）", "",
             "这张表只收**说过的话是假的**，不收「做完了什么」。分成三类，读一遍就能看出这个项目最常犯哪一种：", "",
             "| 类别 | 次数 | 它是什么 |", "| --- | --- | --- |"]
    meaning = {
        "stale-constant": "算术没错，输入已经变了",
        "counted-the-wrong-thing": "数了一个不是那个东西的东西",
        "failed-request-as-absence": "请求没完成，却被记成了源方的事实",
    }
    for kind, count in counts.items():
        lines.append(f"| `{kind}` | {count} | {meaning.get(kind, '（还没有写下它是什么）')} |")
    lines += ["", "| 轮 | 当时说的话 | 类别 | 为什么错 | 怎么修的 |", "| --- | --- | --- | --- | --- |"]
    for item in CORRECTIONS:
        lines.append(f"| {item.round_no} | {item.said} | `{item.kind}` | {item.why} | {item.fix} |")
    lines += ["", f"共 {len(CORRECTIONS)} 条。下一类错误如果出现，也应该先进这张表。", END]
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
    parser.add_argument("--doc", default="docs/radar/CORRECTIONS.md")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root)
    block = render()
    doc = root / args.doc
    if args.write:
        current = doc.read_text(encoding="utf-8") if doc.is_file() else "# 说过但说错了的\n"
        doc.write_text(splice(current, block), encoding="utf-8")
        print(f"  wrote {len(block.splitlines())} generated lines into {doc}")
        return 0
    if args.check:
        current = doc.read_text(encoding="utf-8") if doc.is_file() else ""
        if block.strip() not in current:
            print("  更正清单与 corrections.py 不一致——运行 --write 更新")
            return 1
        print("  更正清单与来源一致")
        return 0
    print(block)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
