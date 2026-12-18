"""基准的**独立企业集**（holdout）必须干净：不重复、不和采集名单重叠、够大、窗口够宽。

为什么这几条要写成测试而不是只写在注释里
----------------------------------------
发现率的分母（`data/baseline/events_baseline.jsonl`）是从 `build_baseline.COMPANIES` 里枚举出来的：

* **一个 CIK 写两遍**（两个名字指同一家公司）→ 同一批申报被爬两次，同一笔交易在基准里占两格分母；
* **和 `scan_commercial_events.WATCHLIST` 重叠** → 那条基准不再是「没被优化过的企业」，
  holdout 的数字变成自己练过的数字（`baseline_audit.monitored()` 会把它的漏报判成「已监测但未抽出」）；
* **名单缩回去**（28 家只挤得出 5 笔可匹配交易，目标是 30 条）→ 分母又回到个位数；
* **窗口退回 3 份季报**（`build()` 曾经写死 limit=3）→ 2026-12-18 实测把窗口放到 8 份季报 + 3 份年报后
  才有足够的事件可抽。

2026-12-18 的实测（EDGAR `data.sec.gov/submissions/CIK{cik}.json`，118/118 全部 200，0 个错误）：

    118 家 · 0 个重复 CIK · 与 WATCHLIST(40 家) 的 CIK 与 canonical 名都不重叠
    2024-01-01 起：8-K 带 item 2.01 **51 份**（36 家）；10-Q **922 份**；10-K **314 份**
    90 家新增企业的名字逐字等于 EDGAR submissions 的 `name`（大小写也未改写）
    没有一家 8-K 少于 10 份，也没有一家 2024 年起交白卷
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "ops"
for p in (str(ROOT), str(TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import build_baseline as bb  # noqa: E402
from medradar.intelligence.events.entity_alias import canonical  # noqa: E402
from scan_commercial_events import WATCHLIST  # noqa: E402


def _cik(value: object) -> str:
    return f"{int(str(value).lstrip('0') or 0):010d}"


def test_the_holdout_set_does_not_shrink_back_below_the_expanded_size():
    """28 家只挤得出 5 笔可匹配交易；30 条目标需要百家量级的独立企业。"""
    assert len(bb.COMPANIES) >= 118, f"holdout 企业集缩到 {len(bb.COMPANIES)} 家"


def test_no_two_names_point_at_the_same_company():
    seen: dict[str, str] = {}
    for name, cik in bb.COMPANIES.items():
        key = _cik(cik)
        assert key not in seen, f"{name} 与 {seen.get(key)} 是同一个 CIK {key}——同一批申报会被算两格分母"
        seen[key] = name


def test_every_cik_is_a_positive_integer():
    for name, cik in bb.COMPANIES.items():
        assert isinstance(cik, int) and cik > 0, f"{name}: CIK 必须是正整数，得到 {cik!r}"


def test_holdout_companies_are_not_in_the_collection_watchlist():
    """holdout 的定义是「我们没在盯的企业」；在 WATCHLIST 里就不是独立的验证样本。

    CIK 与 canonical 名两边都查：CIK 是权威身份，名字兜住同一家公司的不同写法。
    """
    watched_ciks = {_cik(cik) for cik in WATCHLIST.values()}
    watched_names = {canonical(name) for name in WATCHLIST}
    for name, cik in bb.COMPANIES.items():
        assert _cik(cik) not in watched_ciks, f"{name}（CIK {_cik(cik)}）已经在采集名单里"
        assert canonical(name) not in watched_names, f"{name} 的名字与采集名单重叠"


def test_the_filing_window_is_eight_quarters_and_three_annuals_by_default(monkeypatch):
    """默认窗口不能悄悄退回 3 份季报：窗口不够，事件就抽不出来，分母又变成个位数。"""
    calls: list[tuple[tuple[str, ...], int]] = []

    def fake_filings(cik, *, forms=(), since="", limit=200):
        calls.append((tuple(forms), limit))
        return []

    monkeypatch.setattr(bb, "COMPANIES", {"Sole Test Company": 1})
    monkeypatch.setattr(bb.edgar, "filings", fake_filings)
    assert bb.build(since="2024-01-01") == []
    assert calls == [(("8-K",), 40), (("10-Q",), 8), (("10-K",), 3)], calls


def test_the_window_can_be_narrowed_on_the_command_line(monkeypatch, tmp_path):
    """`--quarters` / `--annuals` 要真的走到 `build()`，否则参数只是摆设。"""
    seen: dict[str, int] = {}

    def fake_build(*, since, quarters, annuals):
        seen.update({"since": since, "quarters": quarters, "annuals": annuals})
        return []

    monkeypatch.setattr(bb, "build", fake_build)
    assert bb.main(["--since", "2024-01-01", "--quarters", "4", "--annuals", "2",
                    "--out", str(tmp_path / "events_baseline.jsonl")]) == 0
    assert seen == {"since": "2024-01-01", "quarters": 4, "annuals": 2}, seen
