"""第 173 轮：57% 的事件「算不了延迟」，其中 700 条本来算得了。

实测 2026-12-09（`tc`）：

    改前  算不了 712 条（uspto_patents 400 · usaspending_procurement 300 · nih_reporter 12）
    改后  算不了  12 条（只剩 nih_reporter）

两处立场修正，都是我自己先前写错的：

1. **专利**：第 159 轮把 `source_published_at` 设成 None，理由是「授权日不是发布时间」。对**已授权专利**这条不成立——
   授权文本就是在授权日公开的。400 条事件因此被算成"算不了"，而它们一直算得了。
2. **采购**：改用 FPDS 记录的 `payload.last_modified_date`，并**标明它是下界**：真实公开时刻 ≤ 记录修改时刻，
   所以算出来的延迟是"我们最多慢了多少"，不是精确值。仍然**不**用 `available_at`（取快照那天）——那是第 160 轮
   造出「300 条全是 12 小时」的原因。
"""

from pathlib import Path


def test_a_granted_patent_is_published_on_its_grant_date():
    module = (Path(__file__).resolve().parents[1] / "medradar" / "intelligence" / "events"
              / "patents_events.py").read_text(encoding="utf-8")

    assert "source_published_at=date," in module, "授权日要进事件，否则专利的延迟永远算不了"
    assert "source_published_at=None" not in module, "第 159 轮的判断已修正"
    assert "grant date" in module or "授权日" in module


def test_procurement_latency_is_labelled_as_a_lower_bound():
    module = (Path(__file__).resolve().parents[1] / "medradar" / "intelligence" / "events"
              / "procurement.py").read_text(encoding="utf-8")

    assert "def _fpds_modified(" in module, "要用 FPDS 的记录修改时间"
    assert '"latency_basis": "lower_bound_from_fpds_last_modified"' in module, "下界必须写在事件里"
    # 取快照那天不是发布时刻
    assert "source_published_at=str(row.get(\"available_at\")" not in module
    assert "source_published_at=None" not in module


def test_the_fpds_helper_returns_aware_timestamps_or_nothing():
    import json
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from medradar.intelligence.events.procurement import _fpds_modified

    assert _fpds_modified({"payload": json.dumps({"last_modified_date": "2026-07-06 11:34:37"})}) \
        == "2026-07-06T11:34:37Z"
    # 已经带时区的原样保留
    assert _fpds_modified({"payload": json.dumps({"last_modified_date": "2026-07-06T11:34:37+00:00"})}) \
        == "2026-07-06T11:34:37+00:00"
    # 拿不到就是 None，不猜
    assert _fpds_modified({"payload": None}) is None
    assert _fpds_modified({"payload": "not json"}) is None


def test_the_media_lane_keeps_real_publication_times():
    """第 176 轮：B 网络三个抓取器合计只有 13 条事件，而行业媒体 RSS 里带**真实的 `pubDate`**。

    实测 2026-12-09 探测：MedCity News 200/30 条、DeviceTalks 200/3 条；GDELT 对本出口 IP 持续 429（限流按 IP），
    MassDevice / Fierce* 403 / 522。所以这条车道只收能取到的，并且**明确记下**哪些不行。

    两个必须守住的规矩（都有实测代价）：
    1. `pubDate` 是发布时间，不是取数时间——它进 `source_published_at`，相位由它导出。
    2. RSS 里 `-05`（缺分钟）是合法写法，但 `parsedate_to_datetime` 会读成 `-00:05`，**时间因此偏 5 小时**。
    """
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from medradar.intelligence.events.rss_media import _published, is_device_headline, parse

    # 1) 时区偏移必须被读懂
    assert _published("Tue, 08 Dec 2026 15:27:07 -05").utcoffset().total_seconds() == -5 * 3600
    assert _published("Tue, 08 Dec 2026 15:27:07 -0500").utcoffset().total_seconds() == -5 * 3600

    # 2) 器械词过滤：健康科技媒体大量报道药物与支付
    assert is_device_headline("Surgical robot wins FDA clearance") is True
    assert is_device_headline("Insurer raises premiums for 2027") is False

    # 3) 解析出的发布时间进事件
    xml = ("<rss><channel><item><title>Robotic catheter wins clearance</title><link>http://a</link>"
           "<pubDate>Tue, 08 Dec 2026 15:27:07 -05</pubDate></item></channel></rss>")
    events = parse(xml, feed={"source_id": "news_test", "name": "Test", "url": "http://x"})
    assert len(events) == 1
    assert events[0].source_published_at == "2026-12-08T15:27:07-05:00"
    assert events[0].event_type == "product_launch"


def test_a_media_item_is_identified_by_its_own_link():
    """第 177 轮：`notice` 实体原来存的是 **feed 名**，于是同一 feed 的所有条目拿到同一个 `event_id`
    并互相覆盖——实测 news_mpo 10 条观测只剩 1 条事件。这与 MHRA / Health Canada 是同一个坑。

    同时修掉两个更小的问题：
    * 标题里的 HTML 实体要还原（`&#8217;` 是弯引号）；
    * `"ct "` 会把 `Project Operational` 判成器械（实测假阳性），必须写成 `ct scanner` / `ct scan`。
    """
    from medradar.intelligence.events.rss_media import is_device_headline, parse

    assert is_device_headline("Providers Need a Tool to Better Project Operational Costs") is False
    assert is_device_headline("CT scanner wins clearance") is True

    feed = {"source_id": "news_t", "name": "Trade", "url": "http://x", "device_only": "1"}
    xml = ("<rss><channel>"
           "<item><title>A&#8217;s device line</title><link>http://x/a</link>"
           "<pubDate>Tue, 08 Dec 2026 15:27:07 -05</pubDate></item>"
           "<item><title>B device line</title><link>http://x/b</link>"
           "<pubDate>Tue, 08 Dec 2026 15:27:07 -05</pubDate></item>"
           "</channel></rss>")
    events = parse(xml, feed=feed)
    assert len(events) == 2
    # 两条同 feed、同日的事件必须各有各的身份
    assert events[0].event_id != events[1].event_id
    assert "&#" not in events[0].title, "标题里的实体要还原"


def test_each_openfda_sub_source_records_its_own_success():
    """第 179 轮：`openfda_maude` 连续失败 3 次后恢复正常，台账却一直显示 DEGRADED。

    原因：成功只记在 `openfda` 这一行上，子源（510k / recall / maude / pma）只写进 jsonl 账本，
    从不更新 `source_state`。**一个恢复了的源永远显示"坏了"，比坏掉本身更误导人**——
    它会让下一个人去排查一个已经不存在的问题。

    实测：修前 `openfda_maude  DEGRADED  失败 3 · 最近成功 66.7 小时前`；
    修后 `OPERATIONAL  失败 0 · 最近成功 23:36`，全库 DEGRADED 归零。
    """
    from pathlib import Path

    scanner = (Path(__file__).resolve().parents[1] / "tools" / "ops"
               / "scan_regulatory.py").read_text(encoding="utf-8")

    assert "ObservationLedger" in scanner, "扫描器要自己写台账"
    assert "for source_id in sorted(buckets)" in scanner, "逐个桶（子源）记成功，而不是只记 openfda"
    assert "note_source_success(source_id" in scanner
