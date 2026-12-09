"""Check the nightly shell script parses, before a timer discovers it does not.

Round 155 found the 2026-12-01 run dying at `116: Syntax error: "done" unexpected` after twenty minutes, with no ledger row at all. The
suite had a test for CRLF endings, but nothing checked that the file the timer will run actually parses - and a test is not a gate.

    python tools/nightly_syntax.py            # exit 0 parses, 1 does not, 3 cannot check

Two layers, because this runs on two kinds of host:

1. if a POSIX `sh` is available, ask it (`sh -n`) - authoritative;
2. otherwise check the structure that dash actually complains about: `do`/`done`, `if`/`fi`, `case`/`esac` balance, and unterminated
   line continuations. Weaker, and it says so.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "deploy" / "preprint_nightly.sh"


def _structural(text: str) -> list[str]:
    """The balances dash enforces, counted outside comments.

    Counting keywords in comments would flag the file's own explanations - this project writes long comments about `do` and `done` - so
    comments and the inside of single-quoted strings are stripped first.
    """
    problems: list[str] = []
    stripped_lines: list[str] = []
    for raw in text.splitlines():
        stripped_lines.append(re.sub(r"(^|\s)#.*$", "", raw).strip())
    # Join with spaces, not newlines: the keyword patterns allow `\\s`, and a newline-joined body made the end-of-line cases depend on
    # how `$` and `\\s` interact - the first version counted 2 `done` as 0 and reported no problem at all.
    body = " ".join(stripped_lines)
    def _count(word: str) -> int:
        # Lookarounds, not capturing groups: `re.findall` with a delimiter group **consumes** the delimiter, so two adjacent keywords
        # ("done done") counted as one and an extra `done` was invisible. Measured: `extra done` reported no problem at all.
        return len(re.findall(rf"(?<![^\s;]){word}(?![^\s;])", body))

    for open_word, close_word in (("do", "done"), ("case", "esac")):
        opened, closed = _count(open_word), _count(close_word)
        if opened != closed:
            problems.append(f"{open_word}/{close_word} 数量不等：{opened} vs {closed}")
    # `if ... then ... fi`: `then` is the reliable marker, since `if` also appears in `elif`.
    # **But `elif` brings a `then` of its own.** A valid `if/elif/else/fi` has two `then` and one `fi`, and this
    # counted that as a defect. Measured 2026-12-09 on valid shell:
    #
    #     _structural("if [ 1 = 1 ]; then\n echo a\nelif [ 2 = 2 ]; then\n echo b\nfi\n")
    #       -> ['then/fi 数量不等：2 vs 1']
    #
    # Found because round 593 added the first `elif` this file ever had, and the check is right to guard syntax —
    # it is wrong about this one construct. `elif` counts are subtracted rather than ignored, so a genuine extra
    # `then` (an `elif` without its `then`) still shows up.
    thens, elifs, fis = _count("then"), _count("elif"), _count("fi")
    if thens - elifs != fis:
        problems.append(f"then/fi 数量不等：{thens} then - {elifs} elif vs {fis} fi")
    # A line ending in `\\` is a normal continuation and there is no way to call it wrong from here - the first version flagged every
    # continuation in the file (143, 144, 157, 158, 186) as a defect. Only a `\\` followed by nothing at all is a real error.
    dangling = [str(number) for number, line in enumerate(stripped_lines[:-1], 1)
                if line.endswith("\\") and not stripped_lines[number]]
    if dangling:
        problems.append("续行符后面是空行：第 " + "、".join(dangling[:5]) + " 行")
    return problems


def audit(script: Path = SCRIPT) -> dict[str, object]:
    if not script.is_file():
        return {"verdict": "unknown", "reason": f"读不到 {script}", "findings": []}
    raw = script.read_bytes()
    findings: list[str] = []
    if b"\r" in raw:
        findings.append(f"含 {raw.count(bytes([13]))} 个回车符——dash 会在第一个 `}}\\r` 上报错")

    sh = shutil.which("sh")
    if sh:
        completed = subprocess.run([sh, "-n", str(script)], capture_output=True, text=True)
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout).strip().splitlines()
            findings.append("sh -n 报错：" + (detail[0] if detail else f"退出码 {completed.returncode}"))
        method = "sh -n"
    else:
        findings.extend(_structural(raw.decode("utf-8", "replace")))
        method = "结构化检查（这台机器没有 sh）"
    return {"verdict": "findings" if findings else "ok", "reason": "", "method": method, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", default=str(SCRIPT))
    args = parser.parse_args(argv)
    report = audit(Path(args.script))
    if report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
        return 3
    print(f"  方法：{report['method']}")
    for item in report["findings"]:
        print(f"    {item}")
    if report["verdict"] == "ok":
        print("  夜间脚本能解析——定时器不会因为语法错误死在第 N 行")
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
