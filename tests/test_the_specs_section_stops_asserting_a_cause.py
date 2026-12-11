"""R85: after the corpus caught up, the stale sections had to be re-derived - and one sentence was lying.

Measured on production 2026-12-11, after regenerating 112 stale dossiers and giving every archived SSED a
`spec_counts` row:

```
技术参数    before:  present 116 · absent 157 · unknown 129
           after:   present 145 · absent 235 · unknown  22
re-research flip:  29/112 = 26%   95% 区间 19%–35%
```

The second movement is the larger one and worth stating as progress: 78 dossiers moved from `unknown` to `absent`, which
is 「不知道」 becoming 「看过，段落里没有带单位的数值」. An honest `absent` outranks a vague `unknown` under
「No Evidence, No Claim」.

The false sentence: 27 archived subjects had no `spec_counts` row (zero sections), so the section printed
「这份 PMA 的 SSED 没有归档在本库」 about documents that were in the library. Every archived SSED now gets a zero row,
and the branch that remains no longer asserts a cause it cannot know.
"""
from __future__ import annotations

import sqlite3

from medradar.radar.research import _specs_section

PRESENT, ABSENT, UNKNOWN = "present", "absent", "unknown"


def _radar(tmp_path, rows: list[tuple[str, int, int]]) -> sqlite3.Connection:
    connection = sqlite3.connect(tmp_path / "radar.db")
    connection.row_factory = sqlite3.Row
    connection.execute("CREATE TABLE spec_counts (identifier TEXT PRIMARY KEY, sections INTEGER,"
                       " specs INTEGER, rejected INTEGER, computed_at TEXT, file_mtime REAL)")
    for identifier, sections, specs in rows:
        connection.execute("INSERT INTO spec_counts VALUES (?,?,?,?,?,0)",
                           (identifier, sections, specs, 0, "2026-12-11T00:00:00Z"))
    connection.commit()
    return connection


def test_an_archived_document_with_no_values_is_absent_not_unknown(tmp_path):
    """The zero row is the difference between 「没有归档」 and 「归档了，但片段里没有数值」."""
    connection = _radar(tmp_path, [("P010014", 1, 0)])
    try:
        section = _specs_section(connection, "P010014")
        assert section.status == ABSENT
        assert "1,200" in " ".join(section.facts), section.facts
        assert "没有归档" not in (section.gap or "")
    finally:
        connection.close()


def test_a_document_with_values_is_present(tmp_path):
    connection = _radar(tmp_path, [("P020036", 3, 3)])
    try:
        section = _specs_section(connection, "P020036")
        assert section.status == PRESENT
        assert any("3 条规格" in fact for fact in section.facts), section.facts
    finally:
        connection.close()


def test_no_row_does_not_claim_the_document_is_missing(tmp_path):
    """18 subjects have no SSED at all. The section may state what it knows, not a cause it cannot see."""
    connection = _radar(tmp_path, [])
    try:
        section = _specs_section(connection, "P900056")
        assert section.status == UNKNOWN
        assert "没有归档在本库" not in (section.gap or ""), section.gap
        assert "不作判断" in (section.gap or ""), section.gap
    finally:
        connection.close()
