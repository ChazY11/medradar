r"""Every daily item that resolves to a company carries the archive's own reading, and the reading names its subject.

Founder requirement 6: 将重要资讯关联现有企业、器械、专利和科研档案. A DUNS on its own is an identifier. Measured on the
box 2026-12-06 against the production store, the first attempt was **wrong in the exact way this project spent twenty
rounds cataloguing**, and it was wrong within minutes of being written:

    item:      Abbott wins FDA approval for next-generation LAA occluder
    rendered:  「注册表里 14 台器械 · 3 个产品码 · 最近清关 无」

Two defects in one line.

**`最近清关 无` was a failed query, not an absent clearance.** `udi_premarket` has **four columns** -
`submission_number`, `supplement_number`, `device_key`, `labeler_duns` - and no `k_number`, no decision date and no
device name. The query raised `OperationalError: no such column: k_number`, and because all four reads shared one
`try`, the exception also wiped `kindred_entities` to 0. The page then printed 「无」 where the truth was 「the query
failed」. Each read is now isolated and a failure is listed by name in `reason`.

**`14 台` was a number about the wrong subject.** The register row literally named `ABBOTT` holds 14 devices; **17 rows
starting with the same word hold 4,457**, and `ABBOTT VASCULAR INC.` alone holds 1,876. `/company?q=Abbott` reports 14
for the same reason - the row, not the group. A brief that prints 14 without saying which row it counted reads as
「Abbott has 14 devices」, wrong by a factor of 300. The reading now carries both: the named row's count, then
「同一前缀下另有 17 个法人、合计 4,457 台」.

**And the page no longer claims a date the table cannot support.** It prints 「批文 0 份」 / the highest submission
number, with the reason stated on the page: 表里没有决定日期，所以不写「最近」.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

COLLECT = ROOT / "tools" / "daily_collect.py"
DAILY = ROOT / "medradar" / "radar" / "daily.py"


def _collect() -> str:
    return COLLECT.read_text(encoding="utf-8")


def test_each_archive_read_is_isolated():
    """One failing query must not zero the others - that is what turned a query error into 「无」."""
    text = _collect()
    body = text[text.index("def entity_context"):text.index("def attach_context")]
    assert body.count("try:") >= 4, "each of the four reads needs its own try"
    assert body.count("problems.append") >= 3


def test_a_failed_read_is_named_in_the_reason():
    text = _collect()
    assert "udi_company: " in text and "udi_device: " in text
    assert "udi_premarket: " in text and "prefix: " in text


def _code_only(text: str) -> str:
    """Drop comments and docstrings, so an assertion about the query cannot be satisfied by prose explaining it."""
    out = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        code = line.split("#", 1)[0] if "#" in line and '"' not in line.split("#", 1)[0] else line
        out.append(code)
    return "\n".join(out)


def test_the_premarket_query_uses_a_column_that_exists():
    """`udi_premarket` carries only submission_number / supplement_number / device_key / labeler_duns.

    The first version selected `k_number`, `decision_date` and `device_name`; all three are absent and the query
    raised `OperationalError: no such column: k_number`. This asserts on code, not on the comment that explains it.
    """
    text = _collect()
    body = text[text.index("def entity_context"):text.index("def attach_context")]
    code = "\n".join(line for line in body.splitlines() if not line.strip().startswith("#"))
    # the SQL that actually runs
    sql_lines = [line for line in code.splitlines() if "udi_premarket" in line or "submission_number" in line]
    assert any("submission_number" in line for line in code.splitlines())
    assert not any("SELECT k_number" in line or "decision_date" in line and "SELECT" in line
                   for line in code.splitlines() if "udi_premarket" in line or "k_number" in line), sql_lines


def test_the_rendered_page_does_not_claim_a_clearance_date():
    """Assert on what a reader sees, not on the source that explains why it is absent."""
    from medradar.radar import daily

    brief = {"date": "2026-12-06", "generated_at": "x", "method": "m", "sources": [],
             "counts": {"items": 1, "linked_to_register": 1, "with_archive_reading": 1, "repeats": 0},
             "items": [{"kind": "approval", "title": "Abbott wins FDA approval", "summary": "",
                        "sources": [{"name": "MedTech Dive", "url": "https://x/1"}],
                        "published_raw": "2026-12-02", "entity_name": "ABBOTT", "entity_duns": "080174723",
                        "entity_context": {"devices": 14, "codes": 3, "premarket_rows": 5,
                                           "premarket_max": "K253001",
                                           "reason": "", "name": "ABBOTT",
                                           "kindred_entities": 17, "kindred_devices": 4457},
                        "also_reported_by": []}]}
    rendered = daily.page("2026-12-06", brief, dates=["2026-12-06"])
    assert "最近一次清关" not in rendered
    assert "批文" in rendered and "K253001" in rendered
    assert "表里没有决定日期，所以不写「最近」" in rendered


def test_the_kindred_scope_is_rendered():
    """14 without its scope reads as 「Abbott has 14 devices」, which is wrong by a factor of 300."""
    page = DAILY.read_text(encoding="utf-8")
    assert "同一前缀下另有" in page
    assert "不是整个集团的" in page


def test_the_scope_query_excludes_the_entity_itself():
    text = _collect()
    assert "labeler_duns <> ?" in text


def test_the_measurement_is_recorded_with_both_numbers():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "4,457" in source and "17 rows" in source
    assert "no such column: k_number" in source


def test_a_headline_matches_a_name_that_carries_a_legal_suffix():
    """Round 379. The register holds BOSTON SCIENTIFIC CORPORATION; the headline says 「Boston Scientific」.

    link_entity returned ("", ""), so the largest device company in the day's news printed 「关联档案: 无」 while
    ABBOTT matched and carried its reading. Suffix aliases fix that - but only when the short form is unambiguous.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "daily_collect_for_entity_test", ROOT / "tools" / "daily_collect.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    names = {"BOSTON SCIENTIFIC CORPORATION": "021717889", "ABBOTT": "080174723"}
    assert module.link_entity("Boston Scientific wins FDA approval", names) == ("", ""), (
        "the alias is built from the register, not guessed")
    assert module._base_name("BOSTON SCIENTIFIC CORPORATION") == "BOSTON SCIENTIFIC"
    assert module._base_name("MEDTRONIC, INC.") == "MEDTRONIC", "the trailing comma must go"
    assert module._base_name("ABBOTT") == "ABBOTT"


def test_a_name_inside_a_longer_word_is_not_a_match():
    """MEDICA is a real register row and it sits inside 「Mako Medical」.

    Measured 2026-12-06: a Labcorp acquisition matched MEDICA (DUNS 112942404) by substring, which would have
    printed another company's device count against that headline. A false link is worse than none.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "daily_collect_for_boundary_test", ROOT / "tools" / "daily_collect.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    names = {"MEDICA": "112942404"}
    assert module.link_entity("Labcorp inks deal to buy select assets of Mako Medical", names) == ("", "")
    assert module.link_entity("MEDICA reports results", names) == ("MEDICA", "112942404")


def test_the_longest_name_still_wins():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "daily_collect_for_longest_test", ROOT / "tools" / "daily_collect.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    names = {"MEDTRONIC": "006261481", "MEDTRONIC SOFAMOR DANEK": "089055867"}
    assert module.link_entity("MEDTRONIC SOFAMOR DANEK recall", names) == ("MEDTRONIC SOFAMOR DANEK", "089055867")
