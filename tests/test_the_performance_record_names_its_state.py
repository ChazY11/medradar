r"""The performance record must name the state it measured.

Round 396. The first version of `PERF_20_ROUNDS.md` wrote `/groups` as `0.019 s 冷 / 0.013 s 热`. **Both numbers were
wrong about their subject**: 0.019 was a warm request, not a cold one, and 0.013 differs from 0.019 only inside the
noise of one measurement - printing them as two states implies a distinction that is not there.

The controlled measurement, in a fresh process with both caches empty:

    十组 summary + product_codes（真冷）   6.602 s
    同样十组（热）                        0.000450 s     14,670 倍
    单页渲染                              0.0049 s

So the honest statement is 「冷 6.6 秒，热 0.5 毫秒」, and a speed-up factor has to carry which one it means. This
test enforces the wording rather than the numbers - the numbers will move, the requirement that each one names its
state will not.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "radar" / "PERF_20_ROUNDS.md"


def _text() -> str:
    return DOC.read_text(encoding="utf-8")


def test_cold_and_warm_are_not_printed_as_two_neighbouring_numbers():
    """`0.019 s 冷 / 0.013 s 热` read as two states; they were one state and one measurement of noise.

    The old string survives once on purpose - in the paragraph that records the mistake and its two failures. Outside
    that paragraph, a line carrying both timings is the shape that misled, and it must not come back.
    """
    text = _text()
    for line in text.splitlines():
        if "0.019" not in line:
            continue
        assert "上一版" in line or "标错了" in line or "两个数都错" in line, (
            f"the old wording reappeared outside its own correction: {line.strip()[:120]}")


def test_the_record_says_what_cold_means():
    text = _text()
    assert "一个刚起来的进程" in text
    assert "同一个进程的第二次" in text


def test_every_speedup_outside_a_table_names_its_path():
    """A bare 「N 倍」 on a memoised function is ambiguous; in prose the document must say warm or cold.

    Table rows are exempt: the table has a state column and every row is read against the paragraph that defines
    cold and warm. The prose is what a reader quotes, so the prose carries the obligation.
    """
    text = _text()
    # Skip the preamble that quotes the founder's own wording 「性能优化 100 倍」 - that is the requirement, not a
    # measurement, and the sentence right after it says a factor must carry its subject.
    prose = "\n".join(line for line in text.splitlines()
                      if not line.lstrip().startswith("|")
                      and "指令" not in line
                      and "必须先有主语" not in line)
    # A factor must name **its subject**, not specifically cold/warm: `1.9 倍` for page bytes is fine because the
    # sentence says 「页面字节：首页 30,119 → 15,718」. What is not fine is a bare 「N 倍」 whose subject the reader has
    # to guess - that is how 「性能优化 100 倍」 became 「0.019 s 冷 / 0.013 s 热」.
    subjects = ("热", "冷", "进程内", "字节", "渲染", "页面", "扫描", "往返", "请求")
    for match in re.finditer(r"([\d,\.]+)\s*[×倍]", prose):
        window = prose[max(0, match.start() - 70):match.end() + 70]
        assert any(word in window for word in subjects), (
            f"a factor with no stated subject: {window.strip()!r}")


def test_the_layering_table_states_which_layer_is_coarser():
    text = _text()
    assert "页面 HTML | 300 s" in text
    assert "60 s（mtime 舍入）" in text
    assert "更粗的是 HTML" in text


def test_the_record_names_what_writes_the_store():
    """The mtime churn that broke the cache had a cause; the document must keep it."""
    text = _text()
    assert "intel/pipeline.py" in text
    assert "reference_slim.db" in text
