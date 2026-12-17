"""漏报原因必须读**真正在采的那份名单**，而且身份按 CIK 判。

`tools/ops/baseline_audit.py` 的「漏报原因」把漏报分成两类，指向两个完全不同的下一轮动作：

    未监测该企业   → 去扩采集名单（覆盖问题）
    已监测但未抽出 → 去修抽取规则（抽取问题）

2026-12-17 之前这里写死了 round 112 的 10 家字面量（`MONITORED = {...}`）。`scan_commercial_events.WATCHLIST`
在 round 122 扩到 40 家之后，它没有跟着变——**已经在采**的 AxoGen / STAAR Surgical / TransMedics 的漏报
仍会被判成「未监测该企业」：报的是覆盖问题，实际是抽取问题。名单抄第二份就一定会漂，所以现在
`baseline_audit` 直接读 `scan_commercial_events.WATCHLIST`（`deploy/intel/scan_events.sh` 的 `sec_edgar`
步骤 `--watchlist` 用的就是它）。

身份也改成 **CIK 优先**：基准条目带着 CIK 时按 CIK 判——名字相似但 CIK 不同就是不同的公司；只有没带 CIK
的老行/人工行才退回 canonical 名字比较（而名字比较本身不可靠：`canonical("Becton, Dickinson and Company")`
是 `becton dickinson and`，对不上 `becton dickinson`）。
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "ops"
for p in (str(ROOT), str(TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import baseline_audit as ba  # noqa: E402
from scan_commercial_events import WATCHLIST  # noqa: E402

SCHEMA = """
CREATE TABLE intel_event (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'completed',
    title TEXT NOT NULL,
    event_date TEXT,
    source_published_at TEXT,
    first_detected_at TEXT NOT NULL,
    source_id TEXT NOT NULL DEFAULT '',
    entities_json TEXT NOT NULL DEFAULT '[]'
);
"""

#: AxoGen（CIK 805928）在 round 122 进了监测名单；Medtronic（CIK 1613103）在首批 10 家里；
#: 10456 是 Baxter（基准侧，**不在**监测名单里）。
AXOGEN_CIK = "0000805928"
MEDTRONIC_CIK = "0001613103"
BAXTER_CIK = "0000010456"


def _row(**kw) -> dict:
    base = {"company": "AxoGen", "target": "Some Target", "event_date": "2026-01-10", "split": "holdout"}
    base.update(kw)
    return base


def test_the_monitored_name_set_is_the_watchlist_not_a_second_copy():
    """同一份名单：改了 WATCHLIST，监视判定必须跟着变，不能有一份会漂的抄写。"""
    assert ba.WATCHED is WATCHLIST, "baseline_audit must read scan_commercial_events.WATCHLIST itself"
    _ciks, names = ba.monitored()
    assert names == {ba.canonical(name) for name in WATCHLIST}, "the name set must come from the watchlist"
    assert len(WATCHLIST) == 40, f"watchlist size drifted: {len(WATCHLIST)}"

    text = (TOOLS / "baseline_audit.py").read_text(encoding="utf-8")
    assert "MONITORED = {" not in text, "a hardcoded second copy of the watchlist is the bug this guards"
    assert "from scan_commercial_events import WATCHLIST" in text, "the source of the list must be named in code"


def test_the_original_ten_are_still_watched():
    """扩容是加法：round 112 的首批 10 家一个都不能被扩掉。"""
    names = {ba.canonical(n) for n in WATCHLIST}
    for company in ("boston scientific", "medtronic", "johnson & johnson", "stryker", "ge healthcare",
                    "philips", "becton dickinson", "abbott", "zimmer biomet", "edwards lifesciences"):
        assert company in names, f"{company} fell out of the watchlist"


def test_a_company_that_was_added_in_round_122_is_reported_as_extraction_not_coverage():
    """AxoGen is in WATCHLIST -> a miss is "monitored but not extracted", never "not monitored"."""
    ciks, names = ba.monitored()
    assert ba.miss_reason(_row(company="AxoGen", cik=AXOGEN_CIK), ciks, names) == "已监测但未抽出"
    assert ba.miss_reason(_row(company="STAAR Surgical", cik="0000718937"), ciks, names) == "已监测但未抽出"
    assert ba.miss_reason(_row(company="TransMedics", cik="0001756262"), ciks, names) == "已监测但未抽出"


def test_a_company_nobody_collects_is_still_reported_as_coverage():
    ciks, names = ba.monitored()
    assert ba.miss_reason(_row(company="Baxter International", cik=BAXTER_CIK), ciks, names) == "未监测该企业"


def test_cik_is_authoritative_over_a_similar_name():
    """A watched name on a different CIK is a different company; a stray name must not override the CIK."""
    ciks, names = ba.monitored()
    # watched CIK, unrelated name -> still "在采"（名字写歪了不代表没采它）
    assert ba.miss_reason(_row(company="Totally Different Inc.", cik=AXOGEN_CIK), ciks, names) == "已监测但未抽出"
    # unwatched CIK, name that canonicalises to a watched company -> 未监测（不靠名字盖 CIK）
    assert ba.miss_reason(_row(company="Medtronic", cik=BAXTER_CIK), ciks, names) == "未监测该企业"


def test_without_a_cik_it_falls_back_to_the_canonical_name():
    ciks, names = ba.monitored()
    assert ba.miss_reason(_row(company="AxoGen, Inc.", cik=None), ciks, names) == "已监测但未抽出"
    assert ba.miss_reason(_row(company="Somebody Else"), ciks, names) == "未监测该企业"
    # 名字比较是近似的：这是为什么 CIK 优先，而不是反过来。
    assert ba.canonical("Becton, Dickinson and Company") != ba.canonical("Becton Dickinson")


def test_a_baseline_row_without_a_target_is_not_our_miss_even_with_a_watched_cik():
    ciks, names = ba.monitored()
    assert ba.miss_reason(_row(target="", cik=AXOGEN_CIK), ciks, names) == "基准条目无标的名"
    assert ba.miss_reason(_row(target=None, cik=BAXTER_CIK), ciks, names) == "基准条目无标的名"


def test_cik_padding_and_garbage():
    assert ba._cik(805928) == "0000805928"
    assert ba._cik("0000805928") == "0000805928"
    assert ba._cik("805928") == "0000805928"
    assert ba._cik(" 805928 ") == "0000805928"
    assert ba._cik(None) is None
    assert ba._cik("") is None
    assert ba._cik("not-a-cik") is None, "a non-numeric CIK must not be guessed into one"


def test_the_reason_lands_in_the_printed_audit_output(tmp_path, capsys):
    """End to end: a watched company with no event says 已监测但未抽出 in the report, and the
    watchlist size is printed so a reader can check which list was used."""
    db = tmp_path / "radar.db"
    conn = sqlite3.connect(db)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
    baseline = tmp_path / "events_baseline.jsonl"
    rows = [
        _row(company="AxoGen", cik=AXOGEN_CIK),
        _row(company="Baxter International", cik=BAXTER_CIK),
        _row(company="Medtronic", target="", cik=MEDTRONIC_CIK),
    ]
    baseline.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    assert ba.main(["--baseline", str(baseline), "--db", str(db)]) == 0
    out = capsys.readouterr().out

    assert "监测名单 40 家" in out, out
    assert "scan_commercial_events.WATCHLIST" in out, "the report must name which list it judged against"
    assert "AxoGen" in out and "已监测但未抽出" in out, out
    assert "Baxter International" in out and "未监测该企业" in out, out
    assert "基准条目无标的名" in out, out
    # the watchlist-drift failure mode: AxoGen mislabelled as coverage
    axogen_line = next(line for line in out.splitlines() if "AxoGen" in line)
    assert "未监测该企业" not in axogen_line, f"a watched company was reported as coverage:\n{out}"
