# -*- coding: utf-8 -*-
"""Round 15: the rotating paper pass in deploy/preprint_nightly.sh must keep its command continuation intact.

Production tc 2026-12-29 (manually re-run nightly, nightly.jsonl step papers:Obstetrics/Gynecology / Radiology /
Neurology): "stored=0 · 失败：/srv/medradar/intel/preprint_nightly.sh: 301: --reference: not found".
Two assignments and two comment lines had been inserted between '--out "$OUT" \\' and '--reference ...', so the
continuation ended at the first comment and --reference ran as a command. The log path is now computed before the
command. This test pins the shape that dash actually executes.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "deploy" / "preprint_nightly.sh"


def test_paper_pass_command_continuation_reaches_reference_and_log_is_computed_first():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "_papers_log=\"$WORK/step_papers_${_spec_file}.log\"" in text
    assert text.index("_papers_log=\"$WORK/step_papers_") < text.index('"$PY" "$REL/tools/fulltext.py" --source europepmc')
    # the fulltext.py invocation ends with a backslash and the very next physical line is its continuation
    m = re.search(r'"\$PY" "\$REL/tools/fulltext\.py" --source europepmc[^\n]*\\\n([^\n]*)\n', text)
    assert m, "fulltext.py invocation with a continuation line not found"
    continuation = m.group(1)
    assert continuation.strip().startswith("--reference"), continuation
    assert '--specialty "$spec" > "$_papers_log" 2>&1 ; ST=$?' in continuation
    # no comment or assignment may sit between the backslash and --reference
    between = text[text.index('--out "$OUT" \\') + len('--out "$OUT" \\'):text.index(continuation)]
    assert between.strip() == "", between


def test_paper_failure_note_still_distinguishes_limit_from_no_new_papers():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "（上游不可用，不是「没有新论文」）" in text
    assert "stored=" in text
