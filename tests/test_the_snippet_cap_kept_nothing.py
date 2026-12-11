"""R86: the 1,200-character snippet cap threw away every spec value it could have kept.

Measured on production 2026-12-11, 8 archived documents that had zero values:

```
K263827  正文  16,974 · 0 节 · 全文 0 · 截断后 0 · 丢掉  0
P010014  正文  37,859 · 1 节 · 全文 0 · 截断后 0 · 丢掉  0
P010033  正文  46,883 · 1 节 · 全文 21 · 截断后 0 · 丢掉 21
P030053  正文  83,560 · 1 节 · 全文 90 · 截断后 0 · 丢掉 90
...
合计：全文 111 条 · 截断后 0 条 · 丢掉 111 条
```

**So the cap is not "costing a little" - on the two documents that had values at all, it kept none of them.** The numbers
sit beyond character 1,200 of the section body, which is exactly where `fda_documents.SNIPPET_LIMIT` cuts. 208 of the
library's 236 sections are exactly 1,200 characters, so this is the normal case, not an edge.

That makes raising the stored length a corpus lever with a measured payoff (111 values from 2 of 8 documents), and it is
recorded in `KNOWN_ISSUES.md` K-72 rather than silently left as 「片段限制」.

The tool's comparison is a pure function so the invariant can be tested without the network: capped never yields more
values than full, and the capped input is exactly `SNIPPET_LIMIT` characters per section.
"""
from __future__ import annotations

from medradar.radar.fda_documents import SNIPPET_LIMIT
from tools.ops.snippet_cap_cost import CAP, compare


def test_the_cap_matches_the_package_constant():
    assert CAP == SNIPPET_LIMIT, (CAP, SNIPPET_LIMIT)


def test_capped_never_yields_more_than_full():
    sections = {"Device Description": "The device is 6 Fr. " * 200}
    result = compare("X1", sections)
    assert result["values_capped"] <= result["values_full"]
    assert result["lost"] >= 0


def test_the_capped_input_is_exactly_the_limit_per_section():
    sections = {"Device Description": "x" * 5000, "Indications": "y" * 3000}
    result = compare("X1", sections)
    assert result["full_chars"] == 8000
    assert result["capped_chars"] == 2 * CAP, result["capped_chars"]


def test_short_sections_are_unchanged_by_the_cap():
    sections = {"Indications": "short body without numbers"}
    result = compare("X1", sections)
    assert result["capped_chars"] == result["full_chars"]
    assert result["values_full"] == result["values_capped"]
