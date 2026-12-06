r"""Every file `LEARNINGS.md` names must exist - and the file is measured, not trusted.

Round 323, on the brief's last method rule: 「项目自己的文档也算被测对象」.

First measurement: **31 entries, and only one names a test file** (`test_deploy_reachability.py`, which exists).
A keyword sweep said eleven entries named no enforcement mechanism at all - **and that count was about the wrong
subject**: it read the entry's text, not the repository. Joining the eleven to the test *names* showed most are
held by something:

    「The page capped at 10 and the export did not」   -> test_compare_export_does_not_lie.py
    「Three instruments, three lies…」                 -> test_deploy_stamp_measures_code_not_directory.py
                                                         test_ir_urls_were_probed_not_built.py
    「I overwrote four production rows…」              -> test_radar_backup.py
    「从 release 搬代码…」                              -> test_release.py

So the tests mostly exist and **the entries do not say which one holds them**. That is the real gap, and it is a
different problem from 「no test exists」 - the same distinction rounds 306, 313, 314, 315 and 317 each had to
make about a count.

**What is enforceable now**, without inventing an enforcement for a lesson whose test I have not identified: every
`tests/test_*.py` and every `tools/*.py` the document names must exist. A learning that cites a test which was
since deleted is worse than one that cites none, because it reads as covered.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "LEARNINGS.md"


def _text() -> str:
    return DOC.read_text(encoding="utf-8")


def test_every_test_it_names_exists():
    named = sorted(set(re.findall(r"tests/(test_[a-z_]+\.py)", _text())))
    for name in named:
        assert (ROOT / "tests" / name).is_file(), f"LEARNINGS names {name}, which does not exist"


def test_every_tool_it_names_exists():
    named = sorted(set(re.findall(r"tools/([a-z_]+\.py)", _text())))
    for name in named:
        assert (ROOT / "tools" / name).is_file(), f"LEARNINGS names tools/{name}, which does not exist"


def test_the_document_still_has_its_entries():
    sections = re.findall(r"^## ", _text(), re.M)
    assert len(sections) >= 31, len(sections)


def test_the_measurement_is_stated_somewhere_a_reader_can_find_it():
    """A reading nobody recorded is a reading that gets re-derived, badly, next quarter."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "31 entries" in source
    assert "only one names a test file" in source


def test_the_wrong_count_is_recorded_with_its_correction():
    """The keyword sweep said eleven; the join said most are held. Keeping both is the point."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "eleven entries named no enforcement" in source
    assert "about the wrong subject" in source
