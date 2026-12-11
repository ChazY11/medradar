"""R84: the gap was partly hidden by a limit applied before the filter.

Measured on production 2026-12-11, over all 86 unarchived subjects:

```
公开可得但未收：67     -> fetched (75 -> 142 documents)
公开也没有（未发布/编号不适用）：19
subject coverage: 139/402 dossiers now have an archived SSED
```

The tool used to truncate the subject list **before** dropping archived PMAs, so `--limit 3` probed three archived
subjects and reported 「未收：0」「公开可得但未收：0」 - a batch with no work presented as a gap with no content.
Third occurrence in this series of a window applied before a filter (R63's `LIMIT`, R72's sampling window, this).
"""
from __future__ import annotations

import sqlite3

from tools.ops.fda_docs_gap import archived, measure, subjects


def _db(tmp_path):
    radar = tmp_path / "radar.db"
    connection = sqlite3.connect(radar)
    connection.execute("CREATE TABLE research_report (subject TEXT)")
    for pma in ("P000001", "P000002", "P000003", "P000004"):
        connection.execute("INSERT INTO research_report VALUES (?)", (pma,))
    connection.commit()
    connection.close()

    reference = tmp_path / "reference.db"
    connection = sqlite3.connect(reference)
    connection.execute("CREATE TABLE fda_document (product_id TEXT)")
    for pma in ("P000001", "P000002"):  # the first two are already archived
        connection.execute("INSERT INTO fda_document VALUES (?)", (pma,))
    connection.commit()
    connection.close()
    return str(radar), str(reference)


def test_a_limited_run_measures_unarchived_subjects_not_archived_ones(tmp_path):
    """The bug: `--limit 2` used to inspect P000001/P000002 (already held) and report zero outstanding."""
    radar, reference = _db(tmp_path)
    data = measure(radar, reference, limit=2, do_probe=False)
    assert data["subjects"] == 2, data["subjects"]
    assert [row["pma"] for row in data["rows"]] == ["P000003", "P000004"]
    assert all(row["archived"] is False for row in data["rows"])


def test_without_a_limit_it_covers_every_unarchived_subject(tmp_path):
    radar, reference = _db(tmp_path)
    data = measure(radar, reference, limit=None, do_probe=False)
    assert data["subjects"] == 2
    assert len(data["rows"]) == 2


def test_the_archived_set_and_subject_list_disagree_by_design(tmp_path):
    radar, reference = _db(tmp_path)
    assert subjects(radar) == ["P000001", "P000002", "P000003", "P000004"]
    assert archived(reference) == {"P000001", "P000002"}
