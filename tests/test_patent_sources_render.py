"""render_markdown 的零可用源分支：页首必须写「0 个可用」。

依据 docs/radar/PATENT_SOURCES.md：「八个源，现在零个可用」是这条线的核心结论，
渲染层不能把它写成模糊措辞。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from patent_sources import render_markdown  # noqa: E402


def _row(key: str, verdict: str, reason: str = "") -> dict:
    return {"key": key, "label": key, "url": f"https://example.invalid/{key}",
            "verdict": verdict, "reason": reason}


def test_zero_available_sources_says_zero_in_header():
    rows = [_row("google", "blocked", "HTTP 503"),
            _row("epo", "needs-key", "HTTP 403"),
            _row("patentsview", "gone", "NXDOMAIN")]
    page = render_markdown(rows, generated_at="2026-11-30")
    assert "0 个可用" in page
    assert "3 个源" in page or "3 个" in page


def test_some_available_sources_do_not_say_zero():
    rows = [_row("google", "ok", "HTTP 200 且含记录标记"),
            _row("epo", "needs-key", "HTTP 403")]
    page = render_markdown(rows, generated_at="2026-11-30")
    assert "0 个可用" not in page
    assert "1 个可用" in page
