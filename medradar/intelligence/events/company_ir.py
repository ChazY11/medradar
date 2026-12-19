"""企业自有新闻中心的 RSS：SEC 之外的主动披露（网络 A 的第三类来源）。

为什么单独一条车道
------------------
`news_rss.py` 读的是**行业媒体**（MedTech Dive / MDO / PR Newswire 健康类）：报道「别人已经披露过的事」。
这里读的是**企业自己发的稿子**——第一条披露。2026-12-19 实测四家美国械企的新闻中心都提供 RSS：

    Boston Scientific   https://news.bostonscientific.com/news-releases?pagetemplate=rss   200 · 5 item · 最新 12-02
    Medtronic           https://news.medtronic.com/press-releases?pagetemplate=rss        200 · 5 item · 最新 12-17
    Abbott              https://abbott.mediaroom.com/press-releases?pagetemplate=rss     200 · 5 item · 最新 12-11
    Johnson & Johnson   https://www.jnj.com/media-center/press-releases.rss               200 · 10 item · 最新 12-13

四条 feed 一共 25 条条目，`news_rss.lead_events` 从中读出 **7 条线索**，其中一条正是波士顿科学那类漏报的形状：

    completed acquisition | Medtronic completes acquisition of Contego Medical … | 2026-12-14

（指令 §1 的失败例子是「10-Q 正文里写得清清楚楚，系统一条都没有」；企业新闻稿比 10-Q 更早，也更容易读。）

**它不改置信度。** 企业自己的新闻稿确实是披露本身，但 RSS 里只有标题与链接、没有正文，所以按 RSS 线索层
处理（`news_rss.lead_events` 给出 0.45 / 0.30，上限 0.5）。要抬高，得先抓正文并把句子存成 `quote`——
那是下一轮的事，不是改一个数字就能算的。这里只把 `source_type` 改成 `company_ir`：读者必须能看出这条
证据是**企业自己说的**，还是**媒体说的**。

为什么复用 `news_rss` 而不是再写一套解析
----------------------------------------
解析器（RSS/Atom、实体反转义、pubDate 时区、无时区按 UTC 记 `SOURCE_TZ`）、交易动词表、
`live/backfill` 相位判定都已经被实测打磨过（round 116 / 303 / 740）。第二份解析器只会是第二份会悄悄漂移的
实现。这里只加三样：FEEDS 表、`source_type` 的重标、以及一个不改数字的车道标记。

「谁说的」记在证据上，不记在车道上
----------------------------------
`feeds.LANE_OF_SOURCE` 的车道回答的是「**怎么量**」（`leads` 用交易过滤后的头部，`media` 用原始头部），
企业新闻中心与行业媒体走同一个扫描器、同一把尺，所以车道仍是 `leads`。把「企业说的」塞进车道会让尺子
跟着来源改，那就又是一处会漂移的判据。区分靠两处，都是既有字段：

* `Evidence.source_type == "company_ir"` —— 读者看到的就是这一条；
* `extra["feed"]` 以 `ir_` 开头 —— 账本与延迟统计按 `source_id` 分得开。

`is_company_ir()` 是这两处的唯一判据，计数也问它，不再另记一个标记键。
"""
from __future__ import annotations

from dataclasses import replace

from . import news_rss
from .schema import Event

#: source_id → 企业新闻中心 RSS。**实测可达才写进来**（2026-12-19，HTTP 200 且能解析出条目）。
#: 不在表里就等于没有覆盖，别用「大概有这个地址」补位——那正是静默零条的形状。
FEEDS: dict[str, str] = {
    "ir_bostonscientific": "https://news.bostonscientific.com/news-releases?pagetemplate=rss",
    "ir_medtronic": "https://news.medtronic.com/press-releases?pagetemplate=rss",
    "ir_abbott": "https://abbott.mediaroom.com/press-releases?pagetemplate=rss",
    "ir_jnj": "https://www.jnj.com/media-center/press-releases.rss",
}

#: RSS 正文里只有标题，所以置信度不越过线索层的上限。写在这里是要让它**可见**：
#: 下一次有人想抬高它，得先有正文证据。
CONFIDENCE_CAP = 0.5

#: 证据的 `source_type`：证据是公司自己发的，不是媒体转述的。读者要能一眼分清。
SOURCE_TYPE = "company_ir"


def is_company_ir(source_id: object) -> bool:
    """这个 `source_id` 是不是企业自己的新闻中心（而不是行业媒体）。

    计数与分来源都问这一个函数：多记一个 `extra["lane"]` 之类的标记键，就等于多一处会和
    `FEEDS` 漂移的判据。
    """
    return str(source_id or "") in FEEDS


def collect(feeds: dict[str, str] | None = None) -> tuple[list[Event], dict[str, str]]:
    """取所有可达的企业新闻中心 RSS，返回（线索事件, 失败原因）。

    一个源坏了不影响其他源，失败原因照实写出来——失败的源不算覆盖。
    """
    events, failures = news_rss.collect(feeds if feeds is not None else FEEDS)
    relabelled: list[Event] = []
    for event in events:
        # 只改来源类别，句子、链接、时间一个都不动。`replace` 而不是重新构造：Evidence 以后加字段，
        # 重新构造的写法会静默丢掉它。
        event.evidence = [replace(evidence, source_type=SOURCE_TYPE) for evidence in event.evidence]
        event.confidence = min(event.confidence, CONFIDENCE_CAP)
        relabelled.append(event)
    return relabelled, failures
