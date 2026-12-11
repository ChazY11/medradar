"""A second channel carrying the same items is not a second source.

Measured 2026-12-12 (round 307): `https://www.gov.uk/drug-device-alerts.atom` returns 50 entries and
the newest four are the **same four** alerts our existing `mhra_alerts` source already stored,
title for title and day for day:

    DSI/2026/017 heated tummy belts      2026-12-09
    Safe use of insulin pumps            2026-12-08
    Steriflush prefilled syringes        2026-12-03
    MHRA Safety Roundup: November 2026   2026-11-26

Wiring it would give the C network a bigger count and **no extra information** - two ledgers for
one piece of intelligence, which the event protocol forbids (跨源去重). The temptation is real
because C 监管 has almost no live samples; this test exists so that pressure cannot be paid for
with a duplicate.

The check is deliberately about the *documented* decision, not about live network access: a test
suite that needs gov.uk to answer is a test suite that fails in CI for the wrong reason.
"""

from __future__ import annotations

import pathlib

DOC = pathlib.Path(__file__).resolve().parents[1] / "docs" / "radar" / "C_LIVE_CANDIDATES.md"


def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


def test_the_duplicate_channel_is_recorded_as_rejected():
    doc = _doc()
    assert "gov.uk/drug-device-alerts.atom" in doc
    assert "同一份内容" in doc
    assert "不接" in doc


def test_the_rejection_cites_the_evidence_not_an_opinion():
    """The doc must carry the four matching titles/two matching dates, or it is a claim."""
    doc = _doc()
    for fragment in ("DSI/2026/017", "insulin pumps", "Steriflush", "MHRA Safety Roundup"):
        assert fragment in doc, fragment


def test_sources_that_never_returned_device_items_are_not_registered():
    """`fda_press` / `fda_recalls` may exist as an adapter, but must not appear in the
    registry as live sources - 200 with zero device items is not an ingest."""
    registry = (pathlib.Path(__file__).resolve().parents[1]
                / "tools" / "ops" / "source_registry.py").read_text(encoding="utf-8")
    assert '"fda_press"' not in registry
    assert '"fda_recalls"' not in registry


def test_the_atom_url_is_not_configured_anywhere_in_the_scanner_path():
    root = pathlib.Path(__file__).resolve().parents[1] / "medradar" / "intelligence" / "events"
    for path in root.glob("*.py"):
        assert "drug-device-alerts.atom" not in path.read_text(encoding="utf-8"), path.name


def test_challenge_protected_channels_are_recorded_as_blocked():
    """第 308 轮实测：accessdata 检索返回 `Challenge Validation`，CMDE 返回 202，
    ANVISA 页面带 antibot 表单。三条都写进文档，免得下一个人再花一轮去试。"""
    doc = _doc()
    for fragment in ("Challenge Validation", "cmde.org.cn", "anvisa", "202"):
        assert fragment in doc, fragment


def test_none_of_the_blocked_hosts_is_configured():
    """被机器人校验挡住的站点不能出现在扫描器或注册表里——那只会每天失败一次。"""
    root = pathlib.Path(__file__).resolve().parents[1]
    files = list((root / "medradar" / "intelligence" / "events").glob("*.py"))
    files += [root / "tools" / "ops" / "source_registry.py"]
    for path in files:
        text = path.read_text(encoding="utf-8")
        for host in ("accessdata.fda.gov", "cmde.org.cn", "anvisa"):
            assert host not in text, f"{host} in {path.name}"
