"""The extraction must work on companies it has never seen.

Every test here uses invented or unrelated companies. If a test needed Boston Scientific, Scivita or TingSN to pass, the extractor would only be
finding those deals because a human wrote their names into it - which is exactly the failure mode the founder directive forbids ("不得针对这两家企业
编写硬编码特例来假装系统具有发现能力").
"""
from __future__ import annotations

from medradar.intelligence.events.extract import extract_acquisitions
from medradar.intelligence.events.schema import Event, dedupe, status_from_phrase

URL = "https://example.invalid/filing.htm"


def _extract(text: str, acquirer: str = "Example Holdings Inc.") -> list[Event]:
    return extract_acquisitions(text, acquirer_name=acquirer, source_url=URL, source_type="sec_10q")


def test_a_completed_acquisition_is_found_on_a_company_never_seen():
    text = "On March 4, 2027, we completed our acquisition of 100 percent of Northwind Instruments, Inc."
    events = _extract(text)
    assert len(events) == 1
    event = events[0]
    assert event.event_type == "acquisition"
    assert event.status == "completed"
    assert event.event_date == "2027-03-04"
    assert event.event_date_precision == "day"
    assert [e.name for e in event.entities] == ["Example Holdings Inc.", "Northwind Instruments"]
    assert event.extra["ownership_percent"] == 100


def test_a_signed_agreement_is_not_reported_as_completed():
    """已签署与已完成是两件事，这是雷达存在的理由，也是指令 §6 点名的区别。"""
    text = "On September 11, 2026, we entered into a definitive agreement to acquire 100 percent of Riverside Robotics Co."
    event = _extract(text)[0]
    assert event.status == "signed", event.status
    assert event.title.startswith("Example Holdings Inc. 签署协议收购")


def test_an_announcement_of_a_definitive_agreement_counts_as_signed():
    text = "On January 15, 2026, we announced our entry into a definitive agreement to acquire 100 percent of Halcyon Devices, Inc."
    assert _extract(text)[0].status == "signed"


def test_a_share_purchase_names_the_company_not_the_phrase():
    text = "On April 1, 2025, we completed our acquisition of the remaining shares of Lantern Medical, Inc."
    event = _extract(text)[0]
    # 目标名在逗号处截断：正则的字符类排除 `,`，所以 "Lantern Medical, Inc." 记为 "Lantern Medical"。
    # 这是刻意的取舍——宁可少一个法定后缀，也不要把后面整句吞进公司名；raw 保留了原文。
    assert event.entities[1].name == "Lantern Medical", event.entities[1].name
    # raw 是来源原话（"the remaining shares of Lantern Medical"），name 是清洗后的实体——这正是 raw 与 name 分开的意义
    assert "Lantern Medical" in event.entities[1].raw
    assert event.extra["stake_purchase"] is True
    assert event.extra["ownership_percent"] is None


def test_confidence_and_importance_are_separate_axes():
    """一件很大的事如果只有一条弱证据，重要度高、置信度低；反过来也一样。两者不能互相推导。"""
    strong = _extract("On May 2, 2027, we completed our acquisition of 100 percent of Anchor Systems Ltd.")[0]
    third_party = _extract("On May 2, 2027, Zed Corporation acquired 40 percent of Anchor Systems Ltd.")[0]
    assert strong.confidence > third_party.confidence
    assert strong.importance > third_party.importance != 0.0
    # 置信度只由"这句话本身证明了什么"决定，不由交易大小决定
    assert strong.confidence >= 0.8 and strong.importance < 0.95


def test_one_event_reported_twice_is_one_event():
    text = (
        "On January 15, 2026, we announced our entry into a definitive agreement to acquire 100 percent of Halcyon Devices, Inc.\n\n"
        "Contractual Obligations and Commitments On January 15, 2026, we announced our entry into a definitive agreement to acquire 100 percent "
        "of Halcyon Devices, a privately held company."
    )
    hits = _extract(text)
    assert len(hits) == 2, "两处都应命中"
    assert len(dedupe(hits)) == 1, "同一笔交易只有一条事件"


def test_a_date_is_never_invented():
    """没有日期就不报，而不是拿今天的日期顶上。

    实测（round 111）：把日期改成可选，同一份 10-Q 的命中从 8 抬到 18，而文档只陈述 7 笔收购——多出来的十处是复述与风险因素段落里的提法。
    在精确率还没有更好的答案之前，宁可不报：一条没有日期的事件会被读者当成「今天发生」。
    """
    text = "We completed our acquisition of 100 percent of Unnamed Targets Ltd."
    assert _extract(text) == [], "无日期句子不得产生事件"


def test_status_vocabulary_prefers_the_most_specific_phrase():
    assert status_from_phrase("entered into a definitive agreement") == "signed"
    assert status_from_phrase("announced") == "announced"
    assert status_from_phrase("completed") == "completed"
    assert status_from_phrase("something else entirely") == "unknown"
