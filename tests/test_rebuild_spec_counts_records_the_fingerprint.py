"""Round 363 — rebuilding spec_counts must also record which extractor produced it.

Measured on production 2026-12-14: spec_counts had 51,713 rows (21,630 with specs) and a stored
code_fingerprint of 6ed4e859fef4ccd3 while tools.spec_counts.code_fingerprint() was 682033ec44d5f67f —
rounds 359-362 changed specs.py, so the counts (computed 2026-12-13) lag the extractor. K262933 said
"提取到 10 条规格" while the page now extracts 11 (208 µs). tools/rebuild_spec_counts.py recomputes the
counts but never wrote the fingerprint, so tools/basis_check.py kept saying "由旧规则构建，需要先跑
tools/spec_counts.py 重建" even after a rebuild. It now writes the same code_fingerprint and sets
busy_timeout (a live service writes the same DB).
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

rebuild = pytest.importorskip("tools.rebuild_spec_counts")
spec_counts = pytest.importorskip("tools.spec_counts")


def test_a_rebuild_records_the_current_fingerprint(tmp_path):
    corpus = tmp_path / "corpus510k"
    corpus.mkdir()
    (corpus / "510k_summary_K212301.json").write_text(json.dumps({
        "identifier": "K212301", "status": "text",
        "sections": {"device_description": "The device is 13 cm long and weighs 200 g."},
    }), encoding="utf-8")
    db = tmp_path / "radar.db"

    assert rebuild.main(["--db", str(db), "--corpus", str(corpus)]) == 0

    conn = sqlite3.connect(db)
    row = conn.execute("SELECT specs FROM spec_counts WHERE identifier = 'K212301'").fetchone()
    fp = conn.execute("SELECT value FROM spec_counts_meta WHERE key = 'code_fingerprint'").fetchone()
    conn.close()
    assert row and row[0] >= 1, "sidecar 里的数值要被计数"
    assert fp and fp[0] == spec_counts.code_fingerprint(), "重建后指纹必须与当前抽取规则一致"
