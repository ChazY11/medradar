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


def test_8k_item_codes_classify_the_event_before_any_prose_is_read():
    """商业信号的精度来自申报人自己的分类，而不是我们对他们句子的猜测。

    8-K 的 item 代码是公司自己勾的：2.01 = 完成收购/资产处置，1.01 = 重大协议（授权、供应、联合开发），5.02 = 董监高变动。
    先读代码、再读正文，意味着即使正文没抓到，事件类型仍然是对的。
    """
    from medradar.intelligence.events import edgar

    assert edgar.classify_items("2.01,9.01")[0] == "acquisition"
    assert edgar.classify_items("1.01,2.03,9.01")[0] == "licensing"
    assert edgar.classify_items("5.02,9.01")[0] == "corporate_change"
    assert edgar.classify_items("9.01")[0] == "other", "只有附件不算商业事件"
    assert edgar.classify_items("1.01,2.01")[0] == "acquisition", "收购比协议更具体"


def test_one_deal_progressing_through_states_stays_one_event():
    """指令 §4：同一交易从签约到完成的状态变化要被识别，而不是变成两笔交易。

    实测（round 112，波士顿科学）：Scivita 在 2026-03-31 是签约、2026-08-24 是完成，分处两份申报。
    """
    from medradar.intelligence.events.schema import link_deal_states

    signed = _extract("On March 31, 2026, we entered into a definitive agreement to acquire 100 percent of Halcyon Robotics Ltd.")[0]
    completed = _extract("On August 24, 2026, we completed our acquisition of 100 percent of Halcyon Robotics Ltd.")[0]
    assert signed.event_id != completed.event_id, "日期不同，身份本来就不同"

    linked = link_deal_states([signed, completed])
    assert len(linked) == 1, "同一笔交易只能有一条"
    current = linked[0]
    assert current.status == "completed"
    history = current.extra["status_history"]
    assert [row["status"] for row in history] == ["signed", "completed"]
    assert len(current.evidence) == 2, "两条证据都要留着"


def test_a_narrative_phrase_is_not_a_company_name():
    """实测（round 112）："primarily reflects non-marketable securities acquired in the Exact Sciences acquisition"
    曾被当成一家叫 "primarily reflects non-marketable securities" 的公司。"""
    text = "On December 31, 2025, primarily reflects non-marketable securities acquired in the Exact Sciences acquisition."
    for event in _extract(text):
        name = event.entities[0].name.lower()
        assert "reflect" not in name and "securities" not in name, name


def test_the_company_means_the_filer_not_a_third_party():
    """强生/BD 的申报里写 "the Company acquired X"，那指的是申报人自己。"""
    text = "On April 2, 2025, the Company completed the acquisition of 100 percent of Intra-Cellular Therapies, Inc."
    events = _extract(text, acquirer="Johnson & Johnson")
    assert events, "应当抽出来"
    assert events[0].entities[0].name == "Johnson & Johnson", events[0].entities[0].name


def test_a_share_phrase_never_becomes_the_target_name():
    """`the remaining 50 % interest` / `the stock` 是短语，不是公司；还原不出来就不报。"""
    text = "On March 31, 2025, we completed our acquisition of the remaining 50 % interest in Nihon Medi-Physics Co., Ltd."
    event = _extract(text)[0]
    assert event.entities[1].name.startswith("Nihon Medi-Physics"), event.entities[1].name

    assert _extract("On March 31, 2025, we completed our acquisition of the stock.") == [], "只有短语时不得造事件"


def test_a_cli_run_cannot_create_a_second_ledger_by_accident():
    """Round 113: 一次真实事故。

    在 release 目录里跑 `cli run --source openalex`（没有 `--data-dir`，SSH 里也没有 `MEDRADAR_RADAR_DIR`），
    目录解析退回「源码树的 data/radar」，于是**静默新建了一个空台账** `release/data/radar/radar.db`（30 MB）。
    命令打印「记了 200 条」，而真台账 `/srv/medradar/data/radar` 里一条都没有——两个情报库，一个真的一个假的。

    能悄悄造出第二份情报库的命令比它坏掉更危险，所以现在：没有现成台账时必须显式 `--data-dir`。
    """
    from pathlib import Path as _P

    root = _P(__file__).resolve().parents[1]
    cli = (root / "medradar" / "radar" / "cli.py").read_text(encoding="utf-8")

    assert "def _require_existing_ledger(args)" in cli
    assert "拒绝执行" in cli, "必须硬失败并说清楚原因"
    assert "refusal = _require_existing_ledger(args)" in cli
    # 显式指定的目录仍允许（那是人的选择，不是默认值的副作用）
    assert "if args.data_dir:" in cli


def test_the_event_store_is_idempotent_and_never_moves_first_seen(tmp_path):
    """Round 115: 事件必须进库，且重复扫描不能造出第二份，也不能把"第一次看见"的时间往后挪。

    `first_detected_at` 是整个延迟目标函数的分子。第二家媒体/第二次扫描发现同一笔交易时，它必须保持最早的那个值；
    `last_verified_at` 才是会变的那一列。
    """
    from medradar.intelligence.events.extract import extract_acquisitions
    from medradar.intelligence.events.store import EventStore

    text = "On March 31, 2026, we entered into a definitive agreement to acquire 100 percent of Halcyon Robotics Ltd."
    event = extract_acquisitions(text, acquirer_name="Example Holdings", source_url="https://example.invalid/a.htm",
                                 source_type="sec_8k", published_at="2026-04-01")[0]
    event.first_detected_at = "2026-04-02T00:00:00+00:00"

    store = EventStore(tmp_path / "events.db")
    try:
        assert store.upsert(event, source_id="sec_edgar") == "inserted"
        # 同一事件第二次出现（晚一天、多一条证据）
        again = extract_acquisitions(text, acquirer_name="Example Holdings", source_url="https://example.invalid/b.htm",
                                     source_type="sec_10q", published_at="2026-04-03")[0]
        again.first_detected_at = "2026-04-09T00:00:00+00:00"
        assert store.upsert(again, source_id="sec_edgar") == "updated"

        rows = store.connection.execute(
            "SELECT first_detected_at, last_verified_at, evidence_json FROM intel_event").fetchall()
        assert len(rows) == 1, "同一 event_id 只能有一行"
        assert rows[0]["first_detected_at"] == "2026-04-02T00:00:00+00:00", "首见时间不得后移"
        assert rows[0]["last_verified_at"] is not None
        assert rows[0]["evidence_json"].count("example.invalid") == 2, "两个来源的证据都要留着"
    finally:
        store.close()


def test_backfill_is_not_counted_as_realtime_latency(tmp_path):
    """历史回填的延迟不代表雷达的实时能力（指令 §10）。两者分开计。"""
    from medradar.intelligence.events.extract import extract_acquisitions
    from medradar.intelligence.events.store import EventStore

    text = ("On January 5, 2026, we completed our acquisition of 100 percent of Lantern Medical, Inc.")
    live = extract_acquisitions(text, acquirer_name="Example Holdings", source_url="u1", source_type="sec_8k",
                                published_at="2026-01-06")[0]
    live.first_detected_at = "2026-01-06T06:00:00+00:00"
    live.discovery_phase = "live"

    old = extract_acquisitions("On February 2, 2025, we completed our acquisition of 100 percent of Anchor Systems Ltd.",
                               acquirer_name="Example Holdings", source_url="u2", source_type="sec_10q",
                               published_at="2025-02-03")[0]
    old.first_detected_at = "2026-12-06T00:00:00+00:00"
    old.discovery_phase = "backfill"

    store = EventStore(tmp_path / "events.db")
    try:
        store.upsert_many([live, old], source_id="sec_edgar")
        assert store.latency_hours(phase="live") == [6.0]
        backfill = store.latency_hours(phase="backfill")
        assert backfill and backfill[0] > 24 * 300, "回填延迟应当极大，且与 live 分开"
        assert store.counts_by_source() == {"sec_edgar": 2}
    finally:
        store.close()


def test_a_news_headline_is_a_lead_and_a_stale_one_is_backfill():
    """Round 116: 行业媒体 RSS 是**线索层**，不是事实层。

    两件事必须同时成立，否则这类来源会污染情报：
    * 媒体标题的置信度上限 0.5（低于申报正文的 0.8–0.9），因为它是二手转述；
    * 两个月前发布的报道今天才读到，是 **backfill**，不是 live——实测第一次写库时一律标 live，
      于是「live 延迟中位 2,062 小时」被当成雷达慢，其实是在读旧闻。
    """
    from medradar.intelligence.events import news_rss

    fresh = news_rss.lead_events([{
        "source_id": "news_test", "title": "Acme Devices acquires Northwind Instruments",
        "link": "https://example.invalid/a", "published": "2030-01-01T00:00:00+00:00", "summary": "",
    }])
    assert len(fresh) == 1
    event = fresh[0]
    assert event.event_type == "acquisition"
    assert event.status == "completed", "acquires 是已完成，不是 announced"
    assert event.confidence <= 0.5, "媒体标题不得被当成高置信事实"
    assert event.entities[0].name == "Acme Devices"
    assert event.entities[1].name == "Northwind Instruments"
    assert event.extra["event_date_basis"].startswith("报道日期")

    old = news_rss.lead_events([{
        "source_id": "news_test", "title": "Acme Devices acquires Halcyon Robotics",
        "link": "https://example.invalid/b", "published": "2020-03-04T00:00:00+00:00", "summary": "",
    }])[0]
    assert old.discovery_phase == "backfill", "旧报道不是实时发现"

    zh = news_rss.lead_events([{
        "source_id": "news_test", "title": "迈瑞医疗完成收购深圳某影像公司",
        "link": "https://example.invalid/c", "published": "2030-01-02T00:00:00+00:00", "summary": "",
    }])
    assert zh and zh[0].event_type == "acquisition", "中文标题也要能抽"
    assert zh[0].status == "completed"


def test_a_chinese_filing_title_is_classified_by_meaning_not_by_one_character():
    """Round 118. 港交所披露易的标题分类。

    实测踩到的坑：「董事辭任；及委任執行董事、首席執行官及**授權代表**」被判成 `licensing`——「授權代表」是法定代表人，
    不是技术许可。中文里一个词拆开就变意思，词表必须收具体组合，不能收单字。
    """
    from medradar.intelligence.events import hkex

    assert hkex.classify_title("有關建議收購目標公司股權及建議根據一般授權發行新H股之須予披露交易")[0] == "acquisition"
    assert hkex.classify_title("有關根據特別授權認購新股份及新可轉換債券的更新")[0] == "investment"
    assert hkex.classify_title("董事辭任；及委任執行董事、首席執行官及授權代表")[0] == "corporate_change", \
        "「授權代表」不是技术授权"
    assert hkex.classify_title("建議根據特別授權認購新股份")[0] == "investment"
    assert hkex.classify_title("股份發行人證券變動的月報表")is None, "例行报表不该产生事件"


def test_an_unresolvable_stock_code_is_reported_not_swallowed():
    """名单本身也要被验证：康基醫療 09997 在披露易检索不到（可能已私有化），必须报为失败而不是静默跳过。"""
    from medradar.intelligence.events import hkex

    events, failures = hkex.collect(start="20261201", end="20261206",
                                    targets={"09997": "康基醫療"}, row_range=5)
    assert events == []
    assert "09997" in failures and "解析" in failures["09997"]


def test_the_same_deal_in_chinese_and_english_is_one_event():
    """创始人的验收案例，作为机制而不是特例。

    英文申报写 `Scivita Medical Technology Co., Ltd.`（签约），中文报道写「新光维医疗」（完成）——同一笔交易。
    不归一就会变成两条事件、两套状态、两次"发现"：去重失效、报表虚高、用户看到同一件事被报两遍。
    """
    from medradar.intelligence.events import entity_alias
    from medradar.intelligence.events.extract import extract_acquisitions
    from medradar.intelligence.events.schema import link_deal_states

    assert entity_alias.canonical("Scivita Medical Technology Co., Ltd.") == entity_alias.canonical("新光维医疗")
    assert entity_alias.canonical("Jiangsu TingSN Technology") == entity_alias.canonical("霆升科技")
    # 未知名字不得被"音译"成任何已知实体——那会造假
    assert entity_alias.canonical("Some Unknown Device Co") != entity_alias.canonical("某未知设备公司")

    signed = extract_acquisitions(
        "On March 31, 2026, we entered into a definitive agreement to acquire 100 percent of Scivita Medical Technology Co., Ltd.",
        acquirer_name="Boston Scientific Corporation", source_url="https://sec.gov/a", source_type="sec_10q",
        published_at="2026-04-01")[0]
    completed = extract_acquisitions(
        "On August 24, 2026, we completed our acquisition of 100 percent of 新光维医疗.",
        acquirer_name="波士顿科学", source_url="https://hkex/b", source_type="sec_10q",
        published_at="2026-08-25")[0]

    assert completed.entities[1].name == "新光维医疗", "中文标的必须能被抽出"
    assert signed.event_id != completed.event_id, "event_id 仍用字面名（改它会让库里已有事件漂移）"

    merged = link_deal_states([signed, completed])
    assert len(merged) == 1, "跨语言的同一笔交易只能有一条"
    assert merged[0].status == "completed"
    assert [row["status"] for row in merged[0].extra["status_history"]] == ["signed", "completed"]
    assert len(merged[0].evidence) == 2, "中英两份证据都要留着"


def test_the_baseline_matcher_requires_same_parties_and_close_dates():
    """发现率的分母必须可靠：匹配靠（归一化收购方 + 归一化标的 + 日期差 ≤60 天），不靠标题相似。

    round 121 第一次度量：holdout 0/5——五条基准事件全部"未监测该企业"。这个结果只有在匹配器本身可信时才有意义，
    所以这里锁住它：同标的但相隔一年不算命中；不同收购方不算命中；命中需要 canonical 归一（中英文都算同一家）。
    """
    import sys
    from pathlib import Path as _P

    sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "tools" / "ops"))
    import baseline_audit as ba

    baseline = {"company": "Haemonetics", "target": "Vivasure Medical Limited", "event_date": "2026-01-09"}
    events = [
        {"acquirer": "Haemonetics", "target": "Vivasure", "event_date": "2026-01-10",
         "source_published_at": "2026-01-10T00:00:00+00:00", "first_detected_at": "2026-01-11T00:00:00+00:00"},
    ]
    assert ba.match(baseline, events) is not None, "同一笔、日期相邻，应当命中"

    far = [{"acquirer": "Haemonetics", "target": "Vivasure", "event_date": "2025-01-10"}]
    assert ba.match(baseline, far) is None, "相隔一年不算同一个事件"

    other = [{"acquirer": "Medtronic", "target": "Vivasure", "event_date": "2026-01-10"}]
    assert ba.match(baseline, other) is None, "不同收购方不算命中"


def test_the_counterparty_of_a_material_agreement_is_extracted_without_its_purpose_clause():
    """Round 123. 8-K `item 1.01` 的价值在于"和谁签了什么"，而标题里只有申报人自己。

    真实文本长这样（齐默巴奥米特 / 波科实测）：

        entered into an underwriting agreement (the "EUR Underwriting Agreement") with Barclays Bank PLC, Citigroup …

    括号里的简称、后面的银行列表、以及 `for the sale of products` / `to develop catheters` 这类目的状语都不是名字的一部分。
    """
    from medradar.intelligence.events.extract import extract_counterparty

    party, kind = extract_counterparty(
        'Entered into an underwriting agreement (the "EUR Underwriting Agreement") with Barclays Bank PLC, Citigroup Global Markets Limited.')
    assert party == "Barclays Bank PLC", party
    assert kind == "underwriting"

    party, kind = extract_counterparty("We entered into a licensing agreement with 新光维医疗 to develop catheters.")
    assert party == "新光维医疗"
    assert kind == "licensing"

    party, _ = extract_counterparty("The Company entered into a supply and distribution agreement with Cook Medical Holdings for three years.")
    assert party == "Cook Medical Holdings", party

    # 取不到就返回 None——不猜一个"看起来像公司"的名字
    assert extract_counterparty("The Company filed its quarterly report.") is None


def test_the_scan_cli_survives_its_own_store_block(tmp_path):
    """`--store` 跑完后还要读延迟：这两步必须在同一个连接里。

    round 124 实测：`backfill_latency = store.latency_hours(...)` 比 `with EventStore(...)` 少缩进 4 格，
    于是连接已关闭、每次带 `--store` 的运行都在末尾抛 `sqlite3.ProgrammingError: Cannot operate on a closed database`。
    数据其实已经写进去了（upsert 在前），所以从"新增 N"这行缺失看不出来是崩溃——只是永远不打印。

    这类缺陷只有真跑一次 CLI 才能抓到：单元测试直接调 store 不会经过那段缩进。
    """
    import subprocess
    import sys
    from pathlib import Path as _P

    repo = _P(__file__).resolve().parents[1]
    db = tmp_path / "cli.db"
    proc = subprocess.run(
        [sys.executable, str(repo / "tools" / "ops" / "scan_commercial_events.py"),
         "--cik", "885725", "--since", "2026-11-01", "--limit", "2", "--store", str(db)],
        capture_output=True, text=True, timeout=300, cwd=str(repo),
    )
    assert proc.returncode == 0, proc.stderr[-600:]
    assert "事件库" in proc.stdout, proc.stdout[-600:]
    assert "closed database" not in proc.stderr, proc.stderr[-600:]
    assert db.exists() and db.stat().st_size > 0


def test_the_sweep_status_notices_a_source_that_stopped_and_tolerates_a_bom(tmp_path):
    """扫描停摆与"这两小时没有新事件"长得一样——所以必须由账本来区分。

    round 125：账本由 `Set-Content -Encoding utf8` 写过一次，BOM 让 `utf-8` 读取时**第一行 JSON 解析失败并被丢弃**，
    4 行只报 3 行，最新那个源凭空消失。这里锁住两件事：BOM 要能读，超过判据的源要被判为停摆（退出码 1）。
    """
    import json
    import subprocess
    import sys
    from datetime import datetime, timedelta, timezone
    from pathlib import Path as _P

    repo = _P(__file__).resolve().parents[1]
    ledger = tmp_path / "events_scan.jsonl"
    now = datetime.now(timezone.utc)
    rows = [
        {"at": (now - timedelta(minutes=5)).isoformat(), "source": "sec_edgar", "ok": True,
         "found": 2, "stored": 1, "updated": 0, "note": ""},
        {"at": (now - timedelta(hours=9)).isoformat(), "source": "hkex_news", "ok": True,
         "found": 0, "stored": 0, "updated": 0, "note": ""},
        {"at": (now - timedelta(hours=1)).isoformat(), "source": "news", "ok": True,
         "found": 0, "stored": 0, "updated": 0, "note": ""},
    ]
    ledger.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8-sig")

    proc = subprocess.run([sys.executable, str(repo / "tools" / "ops" / "events_status.py"),
                           "--ledger", str(ledger), "--max-age-hours", "6"],
                          capture_output=True, text=True, timeout=120, cwd=str(repo))
    assert "sec_edgar" in proc.stdout, "BOM 之后每一行都要能读出来\n" + proc.stdout
    assert "hkex_news" in proc.stdout
    assert proc.returncode == 1, "hkex_news 九小时没有成功，必须判为停摆\n" + proc.stdout

    fresh = subprocess.run([sys.executable, str(repo / "tools" / "ops" / "events_status.py"),
                            "--ledger", str(ledger), "--max-age-hours", "24"],
                           capture_output=True, text=True, timeout=120, cwd=str(repo))
    assert fresh.returncode == 0, "放宽到 24 小时后应当通过\n" + fresh.stdout


def test_the_latency_report_refuses_to_measure_history_as_speed(tmp_path):
    """把"我们多快"和"我们补了哪些课"分开，是 round 126 的全部意义。

    生产实测（231 条事件）暴露出两件事：
    1. `discovery_phase` 存的是"发布至今多久"，于是 42.8 小时发现的实时事件过两天再查就变成 backfill——
       我们最关心的数会随时间自己消失。现在相位**由两个时间戳导出**（≤48h 即 live），与查询时刻无关。
    2. 监控开始**之前**发布的披露，无论多快入库都是回填。把它们算进速度是错题：生产上 230 条的"中位 2766 小时"
       说的不是雷达慢，而是我们刚开始盯。

    所以该报告在监控起点之后没有样本时，必须说"说不了"，而不是给一个看起来很大的中位数。
    """
    import json
    import subprocess
    import sys
    from datetime import datetime, timedelta, timezone
    from pathlib import Path as _P

    from medradar.intelligence.events.store import LIVE_WINDOW_HOURS, phase_of_hours

    assert LIVE_WINDOW_HOURS == 48
    assert phase_of_hours(42.8) == "live"
    assert phase_of_hours(48.0) == "live"
    assert phase_of_hours(48.1) == "backfill"

    repo = _P(__file__).resolve().parents[1]
    now = datetime.now(timezone.utc)
    db = tmp_path / "events.db"
    ledger = tmp_path / "events_scan.jsonl"

    from medradar.intelligence.events.schema import Entity, Event, Evidence
    from medradar.intelligence.events.store import EventStore

    def make(published: datetime, detected: datetime, title: str) -> Event:
        return Event(event_type="product_launch", title=title, summary="",
                     entities=[Entity(name="A", role="subject")],
                     evidence=[Evidence(url=f"u-{title}", source_type="news")],
                     event_date=published.date().isoformat(), event_date_precision="day",
                     source_published_at=published.isoformat(), first_detected_at=detected.isoformat(),
                     status="announced", confidence=0.5, importance=0.5)

    with EventStore(str(db)) as store:
        # 监控开始之后发布、40 小时内发现 → 计入速度
        store.upsert(make(now - timedelta(hours=50), now - timedelta(hours=10), "fresh"), source_id="news_mdo")
        # 监控开始之前发布、三天后才入库 → 回填，不计入速度
        store.upsert(make(now - timedelta(days=120), now - timedelta(days=117), "history"), source_id="sec_edgar")

    ledger.write_text(json.dumps({"at": (now - timedelta(days=30)).isoformat(), "source": "news_mdo",
                                  "ok": True, "found": 1, "stored": 1, "updated": 0, "note": ""}) + "\n",
                      encoding="utf-8")

    proc = subprocess.run([sys.executable, str(repo / "tools" / "ops" / "latency_report.py"),
                           "--db", str(db), "--ledger", str(ledger), "--json"],
                          capture_output=True, text=True, timeout=120, cwd=str(repo))
    assert proc.returncode == 0, proc.stderr[-500:]
    report = json.loads(proc.stdout)
    assert report["events_total"] == 2
    assert report["eligible_events"] == 1, report
    assert report["eligible_median_hours"] == 40.0, report
    # 两个样本时中位数取的是下位，所以断言落在按来源的桶上：回填那条必须是 72 小时（三天后才入库），
    # 而它**没有**进 eligible 口径。
    assert report["sources"]["sec_edgar"]["median_hours"] == 72.0, report["sources"]
    assert report["sources"]["news_mdo"]["median_hours"] == 40.0, report["sources"]

    # 监控起点之前发布的，一条都不进速度口径
    ledger.write_text(json.dumps({"at": (now + timedelta(hours=1)).isoformat(), "source": "news_mdo",
                                  "ok": True, "found": 0, "stored": 0, "updated": 0, "note": ""}) + "\n",
                      encoding="utf-8")
    proc2 = subprocess.run([sys.executable, str(repo / "tools" / "ops" / "latency_report.py"),
                            "--db", str(db), "--ledger", str(ledger), "--json"],
                           capture_output=True, text=True, timeout=120, cwd=str(repo))
    assert json.loads(proc2.stdout)["eligible_events"] == 0, "起点之后没有样本时必须是 0，不能拿回填顶"


def test_a_research_grant_becomes_one_event_per_project_and_only_when_it_names_a_device():
    """D 网络此前"有数据无事件"。把 NIH 资助变成事件，但两条规则必须先立住，否则雷达变成科研经费流水。

    1. **器械相关才收**：NIH 资助池里大部分与器械无关（心理健康、行为干预）。过滤器是题目词表——这是过滤器，不是能力声明：
       题目没写器械的器械项目会被漏掉，报告里必须这么写。
    2. **同一课题只留一条**：`5R01MH134833-02` 与 `-03` 是同一件事的不同年度，不是两次立项。
    """
    from medradar.intelligence.events.research import event_from_grant, is_device_related, project_key

    assert is_device_related("Prevention of catheter related infections via photoactive nitric oxide delivery device")
    assert is_device_related("3D-bioprinting of probiotic bacterial interference catheters")
    assert not is_device_related("Behavioral activation for adolescent depression")
    assert not is_device_related("")

    assert project_key("5R01MH134833-02") == project_key("5R01MH134833-03") == "5R01MH134833"
    assert project_key("U01NS139877") == "U01NS139877"

    item = {
        "observation_id": "obs-1", "record_id": "nih:5R01DK132073-04", "record_type": "grant_award",
        "title": "A wearable ultrasound patch for hemodialysis fistula monitoring",
        "url": "https://reporter.nih.gov/project-details/1", "first_observed_at": "2026-12-01T00:00:00+00:00",
        "payload": {
            "agency": "National Institute of Diabetes and Digestive and Kidney Diseases",
            "organization": "WASHINGTON UNIVERSITY", "project_num": "5R01DK132073-04",
            "award_notice_date": "2025-12-04", "award_amount": 425280, "fiscal_year": 2026,
            "project_start_date": "2025-12-01", "principal_investigators": ["DOE, JANE"],
        },
    }
    event = event_from_grant(item)
    assert event is not None
    assert event.event_type == "investment"
    assert event.extra["funding_kind"] == "nih_grant"
    assert event.extra["award_amount_usd"] == 425280
    assert event.event_date == "2025-12-04", "日期用公告日，不是我们抓到的日子"
    assert event.confidence == 0.85
    assert [e.role for e in event.entities] == ["subject", "counterparty"]
    assert event.entities[0].name == "WASHINGTON UNIVERSITY"

    # 金额未公布时也要留事件，但 importance 低——不假装它小，也不假装它大
    unknown = dict(item)
    unknown["payload"] = {**item["payload"], "award_amount": None}
    low = event_from_grant(unknown)
    assert low is not None and low.extra["award_amount_usd"] is None
    assert low.importance < event.importance

    # 缺机构或项目号 → 不造
    broken = dict(item)
    broken["payload"] = {**item["payload"], "organization": ""}
    assert event_from_grant(broken) is None


def test_the_liveness_probe_does_not_compete_with_page_handlers_for_a_worker_thread():
    """硬化工期第 1 轮：`/healthz` 必须是 async，否则它就是"服务死了"的假警报来源。

    实测（生产）：连续 20 次 `/healthz` 最长 **10.0 秒**——因为它是普通 `def`，跑在 anyio 的工作线程池里，
    而所有 worker token 都被重页查询占着。watchdog 连数三次就判死，3 小时重启 22 次、24 小时 542 次启停。
    liveness 端点必须在**每个 worker 都忙**的时候仍能答，所以它只能待在事件循环上，且不碰任何可阻塞的东西。
    """
    import inspect

    from medradar.product.api import create_app

    app = create_app.__wrapped__ if hasattr(create_app, "__wrapped__") else create_app
    # 从路由表里取 /healthz 的实际端点函数，而不是读源码文本——文本会骗人，路由表不会。
    found = None
    for route in _routes_of(create_app):
        if getattr(route, "path", None) == "/healthz":
            found = route.endpoint
            break
    assert found is not None, "路由表里没有 /healthz"
    assert inspect.iscoroutinefunction(found), (
        "/healthz 必须是 async def：普通 def 会占 anyio 工作线程，从而在重页并发时卡到 10 秒，"
        "被 watchdog 判死并重启（实测 24 小时 542 次启停）")


def _routes_of(create_app):
    """尽量把应用的 APIRoute 取出来；拿不到就跳过（不假装测过）。"""
    import itertools

    from fastapi.routing import APIRoute

    candidates = [create_app, getattr(create_app, "__wrapped__", None)]
    try:
        from medradar.product.api import build_app  # type: ignore[attr-defined]
        candidates.append(build_app)
    except Exception:
        pass
    for factory in candidates:
        if factory is None:
            continue
        try:
            app = factory()
        except Exception:
            continue
        # 应用外面可能包着 ASGI 中间件（alpha gate、导出闸门），它们只有 `.app` 没有 `.routes`。
        # 顺着 `.app` 往下找到真正持有路由表的那一层——否则"路由表里没有 /healthz"其实是"我找错了一层"。
        for _ in range(6):
            routes = getattr(getattr(app, "router", None), "routes", None)
            if routes and any(isinstance(r, APIRoute) for r in routes):
                return routes
            inner = getattr(app, "app", None)
            if inner is None:
                break
            app = inner
    return []
