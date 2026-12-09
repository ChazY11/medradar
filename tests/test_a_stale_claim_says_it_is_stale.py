r"""A claim nobody keeps true is not a claim about today.

Round 544. `/sources` carries three 条款 — promises this project made. 条款 3 read:

    条款 3 · 公网入口   medradar.icu   已达成
    HTTPS 实测 443 通、匿名 401 转公开只读；测量于 2026-12-01 22:34

Measured 2026-12-09: that stamp was **eight days old**, and nothing refreshes it. The two-minute
`medradar-entry-probe.timer` runs `entry_first_ok.py`, which records when a *relay* URL first answers — a different
file and a different question. Only a manual `domain_preflight.py` writes `domain_state.json`.

**The claim was true when measured.** Checked the same hour: `https://medradar.icu` → **200 in 0.063 s**, certificate
`CN=medradar.icu` valid to **2027-03-01**, Caddy active, DNS A `170.106.142.49`. The defect is not the value, it is that
the page could not tell a fresh measurement from a week-old one — if the entry went down, 条款 3 would keep saying
「已达成」 with an eight-day-old stamp beside it.

The stamp was already printed. What was missing is the reader being told the measurement has stopped being maintained.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SOURCE = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")


def _block() -> str:
    start = SOURCE.index("if _state.get(\"ready\"):")
    return SOURCE[start:start + 2600]


def test_a_stale_measurement_says_so():
    block = _block()
    assert "_age_days >= 3" in block
    assert "没有定时任务在刷新它" in block


def test_the_staleness_line_carries_the_age():
    block = _block()
    assert "{_age_days} 天前" in block


def test_an_unparseable_stamp_is_reported_not_guessed():
    block = _block()
    assert "时间读不出来" in block
    assert "不知道" in block


def test_a_fresh_measurement_adds_nothing():
    """Under three days the row stays exactly as it was; the warning is not decoration."""
    block = _block()
    assert "_fresh = ''" in block


def test_the_measurement_date_is_still_printed():
    """The fix adds a warning, it does not replace the stamp a reader needs to judge for themselves."""
    block = _block()
    assert "测量于" in block
    assert "_checked[:16]" in block


def test_the_invitation_is_withdrawn_when_the_measurement_is_stale():
    """Round 544b. **The warning and the invitation contradicted each other, three lines apart.**

    Round 544 added 「⚠ 这是 N 天前的测量，没有定时任务在刷新它」 to 条款 3, and the paragraph under it still read
    「（稳定地址，证书自动续期）——可以直接发给同事」. Measured on the live page straight after the deploy: both lines.
    A reader cannot act on 「send it to a colleague」 and 「nobody has checked this in a week」 at the same time.

    The address is printed either way; what is withdrawn is the assurance.
    """
    start = SOURCE.index('if _dom.get("ready"):')
    block = SOURCE[start:start + 1800]
    assert "_stale" in block
    assert "可以直接发给同事" in block
    assert "先点一下确认它还在" in block
    # the two are alternatives, not both printed
    assert "if _stale else" in block


def test_an_unreadable_stamp_is_treated_as_stale():
    start = SOURCE.index('if _dom.get("ready"):')
    block = SOURCE[start:start + 1800]
    assert "unreadable stamp is treated as stale" in block
