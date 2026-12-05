r"""Audit 6/20 - the flag works and costs nothing, but it moves the lane's focus. That trade goes on the record.

Round 5 added `--prefer-groups` and measured coverage 3/10 -> 10/10. This round asked whether it can go into the
timer, and what else changes if it does.

Measured on the box 2026-12-06, zero request budget so nothing is fetched:

    带 --prefer-groups    skipped 5 covered · skipped 4 cooldown · attempted 1 · budget_hit true   0.59 s
    不带                 skipped 12 cooldown · attempted 0 · budget_hit false                     0.55 s

**Cost is nil** - 0.59 s against 0.55 s. **And so is the trade**: `skipped 12 companies in cooldown` becomes
`skipped 4`, because round-robin fills all 25 slots with the ten groups' entities. The spine companies that used to
have the window to themselves (Biomet, Globus, Orthofix, Life Spine …) get no turn at all.

So the flag is not a free improvement. **It moves what the lane collects from a spine sample to the ten named
companies.** That is a decision for whoever deploys, and the reason to make it is the brief: a patent column that
can never fill for seven of the ten companies is not 「每页可核查」.

**And the change is on the machine, not in the repository** - `/srv/medradar/intel/patent_window.sh`. This session
does not edit it: it is an operations action, and it must come after the branch is merged and deployed, because
until then `--prefer-groups` does not exist in `$REL` and `google_patents.py` would exit non-zero - which `slice()`
would record as a `blocked` request.

Order recorded: merge → deploy → edit that one line → watch one `patent_window.jsonl` row's `mode` and `attempted`.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs" / "radar" / "MERGE_PLAN.md"


def _text() -> str:
    return PLAN.read_text(encoding="utf-8")


def test_the_section_exists_and_names_the_flag():
    text = _text()
    assert "## 专利采集：`--prefer-groups` 该不该进定时器" in text
    assert "--prefer-groups" in text


def test_it_records_both_timings():
    text = _text()
    assert "0.59" in text and "0.55" in text


def test_it_records_the_trade_rather_than_only_the_gain():
    """12 cooldown becoming 4 is the cost, and it belongs beside the 3/10 -> 10/10."""
    text = _text()
    assert "skipped 12 companies in cooldown" in text
    assert "skipped 4" in text
    assert "不是纯改进" in text


def test_it_says_the_change_is_on_the_machine_not_in_the_repository():
    text = _text()
    assert "/srv/medradar/intel/patent_window.sh" in text
    assert "本会话不改它" in text


def test_the_order_is_recorded_because_the_reverse_order_breaks():
    """Editing the shell first would make the tool exit non-zero and the ledger record a blocked request."""
    text = _text()
    assert "合并 → 部署 → 改" in text
    assert "非零退出" in text or "非零" in text


def test_the_current_timer_command_is_quoted_so_the_edit_is_exact():
    text = _text()
    assert "--budget-report --skip-covered --stop-after-failures 1" in text
