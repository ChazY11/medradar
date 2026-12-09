r"""A merger is also a research story; the row must reach the trials, not only the register.

Round 443. Founder deliverable 「用户能将事件与已有研究证据关联」 had no mechanism: a brief row linked the company's
**register** (devices, product codes, premarket rows) and stopped there. “Boston Scientific is divesting a coil line
to fund Penumbra” says nothing about what Boston Scientific is *running*, which is what a development director reads
the news for.

`entity_context.trials` is that number, read at generation time like the device count beside it.

**Two things had to be measured before the number was trustworthy.**

1. `trial` holds **several rows per trial** - 7,356 rows over far fewer distinct ids - so `COUNT(*)` reported **1,083
   for both Medtronic and Johnson & Johnson**. Two unrelated companies with identical counts is not a coincidence, it
   is a wrong question: the project rule is 「行不是记录」. The count is `COUNT(DISTINCT nct_id)`.
2. `lead_sponsor` is a **name string, not a DUNS**. So the join is a candidate, not an identity: it misses subsidiaries
   filed under other names and can match a partner. The sentence says 「以近似名义登记」 and states the limitation on
   the page, because a reader who takes it as an identity link would be misled by exactly the subsidiaries that
   matter most in medical devices.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402

_SPEC = importlib.util.spec_from_file_location("daily_collect_under_test", ROOT / "tools" / "daily_collect.py")
dc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dc)


def _item(trials: int = 540):
    return {"event_id": "abc123", "kind": "merger", "importance": 4, "title": "X", "summary": "",
            "entity_name": "BOSTON SCIENTIFIC",
            "entity_context": {"devices": 11596, "codes": 108,
                               "name": "BOSTON SCIENTIFIC CORPORATION", "trials": trials}}


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_the_row_names_the_trial_count():
    out = _text(daily._item(_item(), "2026-12-08"))
    assert "540" in out
    assert "在研试验" in out


def test_the_row_states_that_the_join_is_by_name_not_by_identity():
    """The honest limitation: a DUNS join is unavailable, and subsidiaries are filed under other names."""
    out = _text(daily._item(_item(), "2026-12-08"))
    assert "近似名义" in out
    assert "不是按 DUNS" in out


def test_zero_trials_does_not_read_as_zero():
    """「0 项」 for a company whose trials are filed under a subsidiary name would be a false negative.

    Round 568. **Silence had the same defect in the other direction.** Measured 2026-12-09 on `/`: five rows, three
    carried a ClinicalTrials line and Blue Belt Technologies carried none, so a reader sees 「56 台器械 · 1 个产品码」
    and the recall count and concludes the company sponsors nothing. The founder's fifth rule puts an unprovable
    place into 「还不知道的」; it does not leave it blank.

    The guard is unchanged — the page still must not claim zero — but it now says the match failed and why.
    """
    out = daily._item(_item(trials=0), "2026-12-08")
    assert "<b>0</b> 项" not in out, "must not claim the company has no trials"
    assert "没匹配到" in out, "and must not be silent either - silence reads as 'sponsors nothing'"
    # Round 570: the double negative 「不是「这家没有试验」」 was dropped for a shorter sentence, because nine rows
    # printed it verbatim. What carries the meaning now is 「没匹配到」 itself.
    assert "子公司可能登记在别的名字下" in out


def test_the_collector_counts_distinct_trials_not_rows():
    """Measured: `COUNT(*)` said 1,083 for both Medtronic and Johnson & Johnson."""
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert "COUNT(DISTINCT nct_id)" in source
    block = source[source.index('out["trials"]'):]
    assert "COUNT(*)" not in block[:600]


def test_a_one_word_entity_name_claims_no_trials():
    """Measured 2026-12-08: `SOLUTIONS` - extracted from two unrelated non-medical 8-K filers - matched 51 trials.

    A one-word name is not a name. Requiring two tokens turns 「SOLUTIONS」 into no claim at all and keeps
    「MICROPORT ORTHOPEDICS」.
    """
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert "if len(words) >= 2:" in source
    assert "len(words) >= 2" in source


def test_the_field_defaults_to_zero_so_an_absent_store_is_not_an_error():
    """An unknown store leaves the count at zero, and the page prints nothing rather than 「0 项」."""
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert '"trials": 0' in source
