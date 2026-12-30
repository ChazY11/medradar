"""MedRadar Daily: one dated page that answers 「昨天医疗器械行业发生了什么」 without a query.

Round 359, founder directive: 「先把第一份报纸印出来」. `tools/daily_collect.py` fetches and shapes one day's events
from four primary sources; this module renders them.

**What the page must do, from the directive's first phase:**

   1. 自动获取真实医疗器械行业资讯   - four sources, measured reachable, each item carrying its own URL
   2. 使用 DeepSeek 进行筛选、分类、去重和摘要  - **not yet: no API key exists on the host.** The page says so in
      its own method line rather than implying a model ran. Classification and dedupe are rules that can be read.
   3. 优先呈现重要行业事件           - merger > approval > clinical > regulatory > clearance > trial
   4. 提供真实来源、披露时间和原文链接 - every item prints its publication time and links its source(s)
   5. 自动生成每日情报页面，并支持历史日期查询 - /daily is today, /daily/<date> is any day we kept
   6. 将重要资讯关联现有企业、器械、专利和科研档案 - items carry an entity link when a register name appears

**And the honesty rules the rest of the site already holds to.** A day with no items says the day is empty; a source
that failed is listed as failed with its error rather than quietly omitted; an item reported by two outlets is one
item with two sources; and the method line states that no model was called.
"""

from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path
from typing import Any, Mapping, Sequence
from urllib.parse import quote
from .text_utils import esc, n  # noqa: F401 - re-export：外部按旧路径导入仍然可用

KIND_LABEL = {
    "merger": "并购与交易",
    "licensing": "技术授权",
    "approval": "审批与批准",
    "clinical": "临床与科研",
    "regulatory": "监管变化",
    "clearance": "器械清关",
    "trial": "临床试验",
    "adverse_event": "不良事件",
    "other": "其他",
}
#: The collector's kind order, repeated here so the front page can sort without importing a tool.
#: Founder ranking rule: the list is ordered - 并购 > 关键技术授权 > 新型医疗器械审批 > 重大临床结果 > 重要监管
#: 变化. Round 374: an FDA 510(k) clearance **is** 新型医疗器械审批, so it shares the approval tier. It used to sit at
#: 4, below `regulatory` at 3, which inverted the list: a new device reaching the US market ranked under a coverage
#: policy change. Ties inside a tier are broken by the model importance.
KIND_ORDER = {"merger": 0, "licensing": 1, "approval": 2, "clearance": 2,
              "clinical": 3, "regulatory": 4, "trial": 5, "adverse_event": 5, "other": 6}

KIND_TONE = {
    "merger": "hot", "approval": "hot", "clinical": "warm",
    "regulatory": "warm", "clearance": "calm", "trial": "calm", "adverse_event": "warm", "other": "calm",
}
#: The same labels keyed by the collector's source name, for the backfill banner.
SOURCE_LABEL_BY_KEY = {
    "news": "行业媒体",
    "hkex": "港交所披露易",
    "filing": "SEC 申报",
    "clearance": "FDA 清关",
    "trial": "临床试验注册",
    #: Round 572. The radar collected these two all along; the brief did not read them.
    "mhra": "英国 MHRA",
    "health_canada": "加拿大卫生部",
    "recall": "FDA 召回",
    "cninfo": "巨潮资讯（中国）",
    "maude": "FDA MAUDE 不良事件",
    # Round187 real Chrome: the fda_alerts lane was live but missing from this map, so
    # "这一天的采集状态" printed the raw key plus 「未命名的源」 to readers.
    "fda_alerts": "FDA 早期警示",
}

SOURCE_LABEL = dict(SOURCE_LABEL_BY_KEY)


def safe_href(value: Any) -> str:
    """An href that is safe inside `href="..."`, or `#` when the scheme is not one this site emits.

    Round 549b. **`esc` escapes the characters, not the scheme.** Measured against the real renderer: a source whose
    `url` was `javascript:alert(3)` produced `<a href="javascript:alert(3)" rel="noopener">` — `html.escape` turns
    `"` into `&quot;` and leaves `javascript:` alone, because it is a perfectly good string. Titles and summaries were
    already escaped (`&lt;script&gt;`, `&lt;img`); the link was the one hole left in that payload.

    Every URL printed here arrives from SEC, FDA, ClinicalTrials or an outlet's RSS, and a feed's `url` field is as
    attacker-controlled as any other field in it. A scheme allow-list is the only version of this that holds.

    `pages.safe_href` is the same rule; the two modules each own an `esc` and cannot import from each other without a
    cycle, so the predicate is stated in both and pinned by one test that imports both.
    """
    raw = str(value or "").strip()
    if not raw:
        return "#"
    if raw[:24].lower().lstrip().startswith(("http://", "https://", "//", "/")):
        return esc(raw)
    return "#"


def daily_dir(root: Path | None = None) -> Path:
    if root is not None:
        return root
    try:
        from .paths import radar_paths

        return radar_paths().root / "daily"
    except Exception:  # noqa: BLE001
        return Path("data/radar/daily")


def available_dates(root: Path | None = None) -> list[str]:
    """Every date we have a brief for, newest first."""
    directory = daily_dir(root)
    if not directory.is_dir():
        return []
    out = []
    for path in directory.glob("*.json"):
        stem = path.stem
        if len(stem) == 10 and stem[4] == "-" and stem[7] == "-":
            out.append(stem)
    return sorted(out, reverse=True)


def load(date: str, root: Path | None = None) -> dict[str, Any] | None:
    path = daily_dir(root) / f"{date}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - an absent day is None, not an exception
        return None


def coverage(days: int = 30, *, root: Path | None = None,
             today: str | None = None) -> list[dict[str, Any]]:
    """The last `days` calendar days, each marked as briefed or never collected.

    **Why this exists.** `/daily` listed only the dates that had a file, so a stretch of days we never ran looked
    identical to a stretch of quiet days - the reader saw a short list and could not tell which. The founder's rule is
    如实说明监测范围与更新状态; a monitoring window that hides its own gaps is not stating its range.

    A day is `briefed` when a JSON exists, `missing` when it does not. `items` is the count that day carried, and
    `repeats` how many of those were already reported earlier - both read from the file, never assumed.
    """
    try:
        end = dt.date.fromisoformat(today) if today else dt.date.today()
    except ValueError:
        end = dt.date.today()
    briefed = set(available_dates(root))
    out: list[dict[str, Any]] = []
    for offset in range(days):
        day = (end - dt.timedelta(days=offset)).isoformat()
        if day in briefed:
            payload = load(day, root) or {}
            counts = payload.get("counts") or {}
            # Round 381. A backfilled day is not a day the monitoring ran. Measured 2026-12-06: the strip said
            # 「2 天有简报」 for a window where 2026-12-05 held the 2026-12-06 snapshot under a different label -
            # counting it as coverage claims a monitoring day we did not have.
            if payload.get("backfilled"):
                out.append({"date": day, "state": "backfilled",
                            "items": int(counts.get("items") or 0),
                            "repeats": int(counts.get("repeats") or 0)})
                continue
            out.append({"date": day, "state": "briefed",
                        "items": int(counts.get("items") or 0),
                        "repeats": int(counts.get("repeats") or 0)})
        else:
            out.append({"date": day, "state": "missing", "items": 0, "repeats": 0})
    return out


def _coverage_block(days: int = 30, *, root: Path | None = None,
                    today: str | None = None) -> str:
    """A strip of the last 30 days. A gap says so instead of shrinking the list."""
    rows = coverage(days, root=root, today=today)
    if not rows:
        return ""
    briefed = sum(1 for row in rows if row["state"] == "briefed")
    backfilled = sum(1 for row in rows if row["state"] == "backfilled")
    missing = len(rows) - briefed - backfilled
    cells = []
    for row in rows:
        if row["state"] == "briefed":
            cells.append(f'<a class="daily-day daily-day-on" href="/daily/{esc(row["date"])}"'
                         f' title="{esc(row["date"])} · {n(row["items"])} 条">{esc(row["date"][5:])}</a>')
        elif row["state"] == "backfilled":
            cells.append(f'<a class="daily-day daily-day-backfill" href="/daily/{esc(row["date"])}"'
                         f' title="{esc(row["date"])} · 补录：内容是采集当天的源快照，不是这一天发布的">'
                         f'{esc(row["date"][5:])}</a>')
        else:
            cells.append(f'<span class="daily-day daily-day-off"'
                         f' title="{esc(row["date"])} · 这一天没有采集过">{esc(row["date"][5:])}</span>')
    # The backfill clause appears only when there is a backfilled day in the window: explaining a category that is
    # empty is noise, and a reader who has to work out whether the sentence applies learns to skim it.
    note = (f'最近 {len(rows)} 天里，<b>{briefed}</b> 天有简报'
            + (f'、<b>{backfilled}</b> 天是<b>补录</b>' if backfilled else '')
            + f'，<b>{missing}</b> 天<b>没有采集过</b>。')
    if backfilled:
        note += '补录那几天用的是采集当天的源快照，算不得「那天我们跑过」。'
    note += '没有采集过的那些是「我们没跑」，不是「那天行业没事发生」——空白天数越多，这份简报的监测范围就越窄。'
    return ('<section class="card"><h2>监测范围</h2>'
            f'<p class="small muted">{note}</p>'
            f'<p class="daily-days">{"".join(cells)}</p></section>')


#: Kinds where a deal stage is meaningful. An approval or a clearance has no 交割.
_DEAL_KINDS = frozenset({"merger", "licensing", "divestiture"})

#: Round 439. Founder rule 4. Order matters, and the order was measured: 「Acme in talks to buy Beta」 matched 「to
#: buy」 and was labelled 已签约未交割 when nothing had been signed. Precedence is **已交割 → 仅公告 → 已签约未交割**,
#: because a completed deal may quote the agreement it closed and talks may quote the deal they are discussing, but
#: neither may be described as further along than the words support.
_DEAL_STAGE_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("已交割", ("completes", "completed", "closes", "closed", "closing", "完成交割", "交割完成", "已完成",
                "完成收购", "完成出售", "完成剥离")),
    ("仅公告", ("in talks", "explores", "exploring", "considering", "weighs", "磋商", "洽谈", "考虑",
                "正在谈判", "接洽")),
    ("已签约未交割", ("agrees to", "agreed to", "definitive agreement", "signs", "signed", "to acquire",
                      "to buy", "to sell", "to divest", "拟收购", "拟出售", "拟剥离", "签署", "达成协议",
                      "收购协议", "购买协议")),
)


def _deal_stage(item: Mapping[str, Any]) -> str:
    """已完成交割 / 已签约未交割 / 仅公告 / 源里没说明 - decided from the source's own words, never guessed.

    Founder rule 4 says the three states 不得混为一谈. A title with none of these markers gets 「源里没说明」 rather
    than the most likely reading: an unknown status printed as a known one is the error the rule forbids.

    Returns an empty string for kinds with no deal stage, so a 510(k) clearance does not carry a 交割状态 line.
    """
    if str(item.get("kind") or "") not in _DEAL_KINDS:
        return ""
    # Round 487. **The article body is a source too, and it was the only place the status appeared.**
    #
    # Measured 2026-12-08 on `/daily/2026-12-08`: the Boston Scientific divestiture read 「交割状态：源里没说明」 while
    # the body the collector had already fetched said
    # 「Merit Medical Systems said Monday that it **has agreed to buy** Boston Scientific's peripheral embolization
    # coils for $750 million in cash」 — 已签约未交割, in the article's own words.
    #
    # `_deal_stage` only read title + summary, and the summary is a Chinese translation of the title. `source_figures`
    # is now part of the text it looks at, which is the whole point of having fetched it.
    text = " ".join([str(item.get("title") or ""), str(item.get("summary") or ""),
                     str(item.get("source_figures") or "")]).lower()
    for label, markers in _DEAL_STAGE_MARKERS:
        if any(marker.lower() in text for marker in markers):
            return label
    return "源里没说明"


_RECENT_DAYS = 7


def _recent_history(date: str, root: Path | None = None) -> dict[str, list[str]]:
    """Which entities appeared in the previous week's briefs, and on which days.

    Round 440. Measured 2026-12-08: **ABBOTT appeared on 7 rows across 4 briefs, every one of them 4/5**, and
    `BOSTON SCIENTIFIC` on 4 rows including a 5/5. A reader of a single day's brief saw neither - each day's page is
    an island, so the one thing an intelligence desk exists to notice (a company that keeps moving) was invisible.

    Read from the brief files themselves, not stored on the items: the founder's rule is 数字不写死进文件，渲染时从
    库里读, and a count written into the JSON at collection time is stale by the next run.

    Returns `{entity_name: [date, ...]}` for the window ending the day *before* `date`, newest first. Days with no
    brief are simply absent - this is a record of what we published, not a claim about the industry.
    """
    out: dict[str, list[str]] = {}
    try:
        directory = daily_dir(root)
        if not directory.is_dir():
            return out
        earlier = [d for d in available_dates(root) if d < date][:_RECENT_DAYS]
        for day in earlier:
            payload = load(day, root)
            if not payload:
                continue
            for item in payload.get("items") or []:
                name = str(item.get("entity_name") or "").strip()
                if name:
                    out.setdefault(name, []).append(day)
    except Exception:  # noqa: BLE001 - a missing history is one sentence fewer, not a broken page
        return {}
    return out


def _recent_line(item: Mapping[str, Any], history: Mapping[str, list[str]]) -> str:
    """「最近 N 天第 M 次」 for an entity we have written about before, else nothing.

    Counts **days**, not rows: Abbott had seven rows across four briefs, and 「四天里四次」 is the honest sentence -
    row count would read as seven separate events when several were the same story filed twice.
    """
    name = str(item.get("entity_name") or "").strip()
    if not name:
        return ""
    days = history.get(name) or []
    if not days:
        return ""
    unique = sorted(set(days), reverse=True)
    if len(unique) < 2:
        return ""
    return (f'<p class="small muted">这家企业在前 {len(unique)} 份简报里也出现过'
            f'（{esc(unique[0])} 最近）——这是持续变化，不是单日事件。</p>')


def _archive_block(item: Mapping[str, Any], shown_duns: set[str] | None = None) -> str:
    """The archive reading under a row: register counts and the trials the company sponsors.

    Round 444. **Fifth time the second copy went missing.** Rounds 433, 434, 440, 442 and now this one: a rule added
    to `_item` and not to the front page's own row builder. Measured 2026-12-08: the 540-trial line appeared on
    `/daily` and nowhere on `/`, which is the page the founder's reader actually opens.

    Two extraction attempts at moving `_item`'s inline copy here broke the file - the block boundary sits inside a
    nested `if` and `also = ""` follows it, and an `IndentationError` in a 900-line renderer costs a rebuild. So this
    function is written out and the test `test_the_two_archive_blocks_agree` compares its output against what `_item`
    renders: identical today, and a failure the moment one side changes.

    Round 567. **The sixth time, and the subject was round 470's de-duplication.**

    Round 470 stopped the same company's archive block from printing twice on `/daily`, by threading a `shown_duns`
    set through `_item`. Measured 2026-12-09 on `/`: the front page showed Boston Scientific twice, and both rows
    carried the identical six-paragraph block — 「关联档案：DUNS 021717889」, 11,596 台器械, the kindred-entity
    sentence, 540 trials, 1,466 recalls — because `_landing_daily` calls this function directly and it has no set.
    
    `/daily` verified clean the same minute: 021717889 and 015299627 each showed one full block and one pointer.
    So the rule existed, worked, and was missing from the page the founder's reader opens — the same shape as
    rounds 433 through 444, now applied to round 470.
    
    The set lives here, on the shared function, instead of in each row builder.
    """
    context = item.get("entity_context") or {}
    if not (context.get("devices") or context.get("name")):
        # Round 621. **A named company with no device readings is not the same as no company.**
        #
        # Measured 2026-12-10: 33 of 53 rows on `/daily` had no archive block, including
        # `歸創通橋：有關建議收購目標公司股權之須予披露交易` (importance 4). We hold the listing name —
        # `hkex.events_from_records` puts it in `entities` as `role="subject"` — but this issuer is not in
        # the US UDI register, so there are no device readings to print. Staying silent made 「这家公司
        # 我们查过，没有器械读数」indistinguishable from 「我们不知道这条新闻说的是哪家公司」.
        #
        # The sentence therefore names the company and says which register does not hold it. It does not
        # link to `/company`: that page would say 「没有这家公司」, which is a stronger claim than we can make
        # about an issuer that simply files in Hong Kong.
        named = str(item.get("entity_name") or item.get("company") or "").strip()
        if not named:
            return ""
        return (f'<p class="small muted">关联档案：<b>{esc(named)}</b>'
                '——这家公司不在美国 UDI 器械注册表里，所以没有器械读数可给。'
                '这不是「查不到」，是我们查的那张表不覆盖它。</p>')
    name = str(context.get("name") or item.get("entity_name") or "")
    _duns = str(item.get("entity_duns") or "")
    if _duns and shown_duns is not None:
        if _duns in shown_duns:
            return (f'<p class="small muted">关联档案同上（DUNS {esc(_duns)}，'
                    '这一页上面已经列过这家企业的读数）。</p>')
        shown_duns.add(_duns)
    entity = f'<p class="small">关联档案：<span class="muted">DUNS {esc(item.get("entity_duns"))}</span></p>'
    extra = (f'注册表里名叫 <a href="/company?q={esc(quote(name))}">{esc(name)}</a> 的那个法人有 '
             f'<b>{n(context.get("devices"))}</b> 台器械 · '
             f'<b>{n(context.get("codes"))}</b> 个产品码')
    if context.get("premarket_rows"):
        # 2026-12-14 第 45 轮：`/daily` 整页有 41 个链接，但没有一个 /device —— 读者看到「号最大 K894334」
        # 只能照着编号回查询框重新输入。这个号本来就指向一台器械，直接做成设备页链接。
        _max_code = str(context.get("premarket_max") or "").strip()
        _max_html = (f'<a href="/device?q={quote(_max_code)}"><code>{esc(_max_code)}</code></a>'
                     if _max_code else f'<code>{esc(_max_code)}</code>')
        extra += (f' · 批文记录 <b>{n(context.get("premarket_rows"))}</b> 份，号最大 '
                  + _max_html + '（表里没有决定日期，所以不写「最近」）')
    entity += f'<p class="small muted">档案读数：{extra}</p>'
    if context.get("kindred_entities"):
        entity += (f'<p class="small muted">同一前缀下另有 '
                   f'<b>{n(context.get("kindred_entities"))}</b> 个法人、合计 '
                   f'<b>{n(context.get("kindred_devices"))}</b> 台。'
                   '下面那个数只算这一个法人的，不是整个集团的。</p>')
    if context.get("trials"):
        entity += (f'<p class="small muted">ClinicalTrials.gov 上以近似名义登记的在研试验 '
                   f'<b>{n(context.get("trials"))}</b> 项'
                   '<span class="muted">（按申办方名称匹配，不是按 DUNS——子公司可能记在别的名字下）</span>。</p>')
    elif "trials" in context and context.get("name"):
        # Round 570. **Round 568's sentence was correct and, printed nine times, unreadable.**
        #
        # Measured 2026-12-09 on `/daily/2026-12-09`: 9 of 33 rows matched nothing, and each carried the same 74
        # characters — 「…这是「按这个名字查不到」，不是「这家没有试验」；子公司可能登记在别的名字下。」 —
        # **666 identical characters** for a reader who has ten minutes. Worse, 「不是「这家没有试验」」 is a double
        # negative; it takes two passes to parse and says what 「没匹配到」 already said.
        #
        # What survives is the fact and the likeliest cause. The proof that this is a match failure rather than an
        # absence is the phrase 「没匹配到」 itself.
        entity += ('<p class="small muted">按申办方名称<b>没匹配到</b>在研试验'
                   '<span class="muted">（子公司可能登记在别的名字下）。</span></p>')
    elif context.get("name"):
        # Third case: the key is absent, which means the collector never ran the query for this row — a brief written
        # before the field existed, or a row with no usable name. Saying 「没有匹配到」 here would be a claim we did
        # not earn.
        entity += ('<p class="small muted">这一条的试验检索<span class="muted">还没跑过</span>，'
                   '所以这里不写「0 项」——没查和查了没有是两件事。</p>')
    if context.get("reason"):
        entity += f'<p class="small muted">档案读数有缺口：{esc(context.get("reason"))}。</p>'
    # Round 446. The risk side of the same join: how often this firm is the **recalling party**.
    #
    # Measured 2026-12-08: MEDTRONIC 1,938 · BOSTON SCIENTIFIC 1,466 · ABBOTT 916. That is what a development
    # director reads a merger against - the company buying a product line is also the company with a recall history.
    #
    # **The window is stated, not implied.** The count spans the whole database (its newest event is 2026-10-22), so
    # 「1,466 次」 alone would read as a recent figure - the same error as printing 14 devices when the prefix holds
    # 4,457.
    if context.get("recalls"):
        newest = str(context.get("recalls_newest") or "")
        entity += (f'<p class="small muted">FDA 召回库里以该企业为<b>召回方</b>的记录 '
                   f'<b>{n(context.get("recalls"))}</b> 条'
                   '<span class="muted">（全部历史，不是近期；'
                   + (f'最新一条 {esc(newest)}' if newest else '数据库未给出最新日期')
                   + '；按召回方名称匹配）</span>。</p>')
    elif "recalls" in context and context.get("name"):
        # Round 569. **「No recalls on file」 is the best thing a reader can learn about a company, and it printed
        # nothing.**
        #
        # Round 568 fixed the same shape for `trials`; this is the other field the collector defaults to 0 and the
        # renderer treats as absence. Measured 2026-12-09 on `/`: five rows, every one carrying a recall count
        # (1,466 / 33 / 7) — but the branch prints only when the count is non-zero, so a clean record and an unrun
        # query look identical: no line at all.
        #
        # A development director reading a merger wants that line either way. The risk reading is 「this firm has
        # 1,466 recalls」; the reassurance reading is 「zero, and here is the window it was measured over」. Silence
        # gives neither, and the founder's fifth rule says an unprovable place goes into 「还不知道的」.
        #
        # The three-way split matches `trials`: a key that is present and 0 is a real measurement, a missing key is
        # a query that never ran.
        entity += ('<p class="small muted">FDA 召回库里以该企业为<b>召回方</b>的记录 <b>0</b> 条'
                   '<span class="muted">（全部历史，按召回方名称匹配；子公司可能记在别的名字下）。</span></p>')
    elif context.get("name"):
        entity += ('<p class="small muted">这一条的召回检索<span class="muted">还没跑过</span>，'
                   '所以这里不写「0 条」。</p>')
    return entity


def _judgement_block(item: Mapping[str, Any]) -> str:
    """The three judgement lines a row carries: 分析判断, 还不知道的, and why a field was withheld.

    Round 442b. **One function, because the second copy kept going missing.** Rounds 433, 434, 440 and 442 each added
    a rule to `/daily`'s row renderer and left the front page's own builder behind - measured after 442 deployed:
    the top row carried `analysis_dropped: 145` and `/` printed no notice while `/daily` would have. The front page
    has its own `rows` loop, which is fine for layout; it is not fine for rules.

    So the rules live here and both callers use it. Adding a fourth judgement line now means adding it once.
    """
    out = ""
    if item.get("analysis"):
        out += (f'<p class="small daily-judgement"><b>分析判断</b>：{esc(item.get("analysis"))} '
                '<span class="muted">（编辑推断，依据是标题与来源摘要，不是原文全文）</span></p>')
    if item.get("unknown"):
        out += f'<p class="small muted daily-evidence"><b>还不知道的</b>：{esc(item.get("unknown"))}</p>'
    # Round 442. **A withheld judgement says so.** Measured 2026-12-08: the guard dropped the top row's 分析判断
    # because the model wrote 「为145亿美元收购」 and the title names no price - correct, but the reader then saw a
    # top story with no judgement and no reason, which looks exactly like a model with nothing to say.
    if item.get("analysis_dropped") and not item.get("analysis"):
        # Round 598b. Same wording problem as the retraction block: 「模型」 is how this page is built, not what it
        # is, and the reader's first person everywhere else is 「我们」.
        out += ('<p class="small muted"><b>分析判断</b>：我们原先写过一条，但它引用了标题里没有的 '
                f'<b>{esc(item.get("analysis_dropped"))}</b>，所以没有印出来。</p>')
    if item.get("unknown_dropped") and not item.get("unknown"):
        # Round 469. **Two different reasons were sharing one sentence.**
        #
        # Round 436 drops a gap that cites a token the source does not contain; round 463 drops one that contradicts a
        # figure the source states. Both wrote into `unknown_dropped`, and this template reads 「模型写的那句含标题里
        # 没有的 <b>X</b>」 - so the measured page read:
        #
        #   还不知道的：模型写的那句含标题里没有的 源里写着金额，模型仍说未披露 ，所以略去。
        #
        # which is a sentence spliced into another sentence. The contradiction reason is its own sentence, so it gets
        # its own branch rather than being formatted as a token.
        dropped = str(item.get("unknown_dropped") or "")
        if dropped.startswith("源里写着金额"):
            # Round 492. **Name the contradiction instead of describing it.**
            #
            # Measured 2026-12-08 on the live page: the row's 分析判断 says 「剥离外周弹簧圈是为145亿美元收购Penumbra
            # 铺路」 and the very next line read 「模型写「未披露金额」，但源里明明有金额，所以没有印出来」. Read
            # together, the row contradicts itself: it cites the amount, then explains that the amount was withheld.
            # What was withheld is the model's *gap* field, and the sentence never said whose claim it was.
            #
            # The figures are now in `source_figures`, so the two halves can be shown side by side.
            #
            # Round 564. **Round 492 named the contradiction to the reader; that was still a log line.**
            #
            # Measured 2026-12-09 on the Boston Scientific row: the sentence printed 「模型写「未披露金额」，而它自己的
            # 判断里就引用了金额——这两句自相矛盾，所以略去。」 and the line directly below it was
            # 「原文读数：$14.5 billion」. So the page said the amount was undisclosed and then disclosed it.
            #
            # The guard is right — `_contradicted_gap` caught that the model's gap field named an absence the source
            # contradicts — but what a reader needs is not the reason the field was dropped. It is where the number
            # actually is. When the source figures are present they are printed below as 原文读数, so this sentence
            # points at them. Without them there is nothing to point at, and it says only that the model's line
            # contradicts the source and is not used.
            has_figures = bool(str(item.get("source_figures") or "").strip())
            # Round 579. **Two different kinds of honesty shared one label, and the label named the wrong one.**
            #
            # Measured 2026-12-09 on the Boston Scientific row, read as a reader reads it:
            #
            #     还不知道的：模型这一条判「未披露金额」，但原文里有金额——以下面的原文读数为准，模型这句不采用。
            #     原文读数：$14.5 billion 原句
            #
            # 「还不知道的」 is the founder's fifth rule for 不能证实的地方 — a gap in what we know. What followed it
            # was not a gap: it was a correction of our own earlier sentence. Putting a retraction under the gap
            # label tells the reader we do not know something at the exact moment we are telling them we do, and it
            # buries the more valuable fact — that the page caught itself.
            #
            # So the retraction gets its own label. 「这一句不采用」 is what actually happened, and it is the kind of
            # statement that makes the rest of the page easier to trust.
            # Round 598. **The retraction named a sentence the reader could not see, and named our tooling.**
            #
            # Measured 2026-12-10 01:19 on the front page, reading the Boston Scientific card in order:
            #
            #     分析判断：剥离与145亿美元收购绑定，属并购前置条件（编辑推断，依据是标题与来源摘要…）
            #     这一句不采用：模型判「未披露金额」，但原文里有金额——以下面的原文读数为准。
            #     原文读数：$14.5 billion 原句
            #
            # The sentence being retracted is not anywhere on the page - the guard removed it before rendering - so
            # 「这一句不采用」 pointed at nothing the reader could find. And 「模型」 is how this page is built, not
            # what it is: everywhere else the first person is 「我们」 (「它看不见欧盟…」, 「我们没看见」).
            #
            # The value round 579 wanted is real - a page that corrects itself is easier to trust - so the label
            # stays. What changes is that it now says what the reader can verify: our line said one thing, the
            # source says another, and here is the source's.
            if has_figures:
                head = ('<p class="small muted"><b>这一句不采用</b>：我们原先写「未披露金额」，'
                        '原文里写的是下面这个数——以原文为准。</p>')
            else:
                head = ('<p class="small muted"><b>这一句不采用</b>：我们原先写「未披露金额」，'
                        '原文里没有这个说法。</p>')
            out += head
        elif dropped.startswith("官方召回原文"):
            out += ('<p class="small muted"><b>这一句不采用</b>：官方召回原文已经说明具体失效原因或措施，'
                    '原先那句仍把它写成未知——以原文为准。</p>')
        else:
            out += ('<p class="small muted"><b>这一句不采用</b>：我们原先写的那句里，'
                    f'<b>{esc(dropped)}</b> 在标题里没有。</p>')
    # Round 482. **The article's own sentences that carry a figure, printed as what they are.**
    #
    # Measured 2026-12-08 after round 481: the body figures reached the model, the judgement cited 145亿 and survived
    # the guard - and the displayed summary was the model's own 28-character line, so `$750 million` never reached the
    # reader. Folding them into `summary` does not work, because the model writes over it; so they are kept beside it.
    #
    # They stay in the outlet's language and wording on purpose: a figure a reader can check against the article is
    # founder rule 6 (每一项具体事实可追溯一手来源), and translating it here would be a second hand between the source
    # and the reader.
    figures = str(item.get("source_figures") or "").strip()
    if figures:
        # Round 485. **The amount first, the sentence short.**
        #
        # Measured 2026-12-08 on `/daily/2026-12-08`: the six 「原文读数」 lines came to **1,815 characters, 11.3% of a
        # 16,014-character Chinese brief**, each one a whole English sentence with the number somewhere in the middle.
        # A reader with ten minutes was handed an eighth of the page in another language in order to find
        # `$700 million`.
        #
        # So the amounts are lifted out and shown first, and the sentence is cut to what carries them. The full text
        # stays one click away in the article the row already links to - which is what traceability asks for; it does
        # not ask us to reprint it.
        from re import compile as _compile

        _amount = _compile(r"[\u00a5$]\s?[\d,.]+(?:\s*(?:million|billion|bn|mn))?"
                           r"|[\d,.]+\s*(?:%|percent|billion|million)")
        amounts: list[str] = []
        for found in _amount.findall(figures):
            value = " ".join(found.split())
            if value and value not in amounts:
                amounts.append(value)
        short = figures if len(figures) <= 150 else figures[:150].rstrip() + "…"
        # Round 492. The lifted amount is already on this line; do not print it twice by keeping the sentence's own
        # copy at the front. Measured: 「原文读数：14.5 billion planned 14.5 billion acquisition」.
        for value in amounts[:4]:
            if short.startswith(value):
                short = short[len(value):].lstrip(" ,;:、")
        if amounts:
            # Round 546c. **The English sentence is evidence, not reading matter — and it was 23% of the row.**
            #
            # Measured in Chrome on a 390px phone: one list item was 377px, of which the 「原文读数」 line was **86px
            # and 146 characters of English** — four lines in a Chinese brief. The amount had already been lifted to
            # the front of the line in round 485; what stayed behind was the sentence it came from.
            #
            # A reader needs the number and a way to check it. The way to check it is the primary-source link the row
            # already carries, one line below. So the sentence collapses to a control that says what is inside. Above
            # 60 characters, which is where it starts costing a line; below that it stays inline because folding two
            # words is worse than printing them.
            if len(figures) > 60:
                out += ('<div class="small muted daily-evidence"><b>原文读数</b>：'
                        f'<b>{esc("、".join(amounts[:4]))}</b> '
                        '<details class="reading-src"><summary>原句</summary>'
                        f'<span class="muted">{esc(figures)}</span></details></div>')
            else:
                out += (f'<p class="small muted daily-evidence"><b>原文读数</b>：<b>{esc("、".join(amounts[:4]))}</b>'
                        f'　<span class="muted">{esc(short)}</span></p>')
        else:
            out += f'<p class="small muted daily-evidence"><b>原文读数</b>：{esc(short)}</p>'
    return out


def _item(item: Mapping[str, Any], brief_date: str = "",
          history: Mapping[str, list[str]] | None = None,
          shown_duns: set[str] | None = None,
          shown_codes: set[str] | None = None) -> str:
    kind = str(item.get("kind") or "other")
    tone = KIND_TONE.get(kind, "calm")
    # Round 550b. **`sources` is a list of mappings, and a list from disk is not a list of mappings.**
    #
    # Measured: a payload whose `sources` was `[None]` raised `AttributeError: 'NoneType' object has no attribute
    # 'get'` from the label loop below, which runs inside `_item` — so one null in one row took the whole page down,
    # exactly like the score defect one round earlier. A `null` element is a plausible artefact: three lanes merge
    # their link lists, and a merge that appends without filtering can carry one.
    sources = [s for s in (item.get("sources") or []) if isinstance(s, Mapping)]
    # Round 501. **Three filings, three links, one name.** Measured 2026-12-09 on the 歸創通橋 row: three HKEX
    # documents about one event, so the page printed 「港交所披露易 · 港交所披露易 · 港交所披露易」. The links are
    # right - each goes to a different PDF - and the labels are what a reader cannot use. Numbered when a name repeats,
    # so three documents look like three documents.
    _counts: dict[str, int] = {}
    for _s in sources:
        _name = str(_s.get("name") or "")
        _counts[_name] = _counts.get(_name, 0) + 1
    _seen: dict[str, int] = {}

    def _label(s: Mapping[str, Any]) -> str:
        name = str(s.get("name") or "")
        if _counts.get(name, 0) < 2:
            return esc(name)
        _seen[name] = _seen.get(name, 0) + 1
        return f"{esc(name)}（{_seen[name]}/{_counts[name]}）"

    links = " · ".join(
        f'<a href="{safe_href(s.get("url"))}" rel="noopener nofollow">{_label(s)}</a>'
        for s in sources) or '<span class="muted">没有链接</span>'
    entity = ""
    if item.get("entity_name"):
        entity = (f'<p class="small">关联档案：'
                  f'<a href="/company?q={esc(quote(item.get("entity_name")))}">{esc(item.get("entity_name"))}</a>'
                  f' <span class="muted">DUNS {esc(item.get("entity_duns"))}</span></p>')
        # Requirement 6: 将重要资讯关联现有企业、器械、专利和科研档案. A DUNS is an identifier; this is the archive's
        # own reading of the company, so a reader can check the news against what we already hold.
    entity = _archive_block(item)
    # Round 470. **The same four sentences, printed twice for the same company.**
    #
    # Measured 2026-12-08 on `/daily`: 33 rows, **12 archive blocks**, and two companies - DUNS 021717889 and
    # 015299627 - each carried theirs in full twice. One of those blocks is ~200 visible characters, so the page
    # repeated ~400 characters of identical text to a reader who has ten minutes.
    #
    # The second occurrence keeps the fact and drops the repetition: a pointer to the first row, which is the same
    # discipline the hollow rows and the important-count already follow. Nothing is lost, because the first row on
    # the page still carries the whole reading.
    _duns = str(item.get("entity_duns") or "")
    if entity and _duns and shown_duns is not None:
        if _duns in shown_duns:
            entity = (f'<p class="small muted">关联档案同上（DUNS {esc(_duns)}，'
                      '这一页上面已经列过这家企业的读数）。</p>')
        else:
            shown_duns.add(_duns)
    also = ""
    if item.get("also_reported_by"):
        # Round 501. **Deduplicate the names, because the list is of documents, not of outlets.**
        #
        # Measured 2026-12-09 on `/daily/2026-12-09`: the 歸創通橋 row carried three `sources` — three separate HKEX
        # filings about one event, dated 12-07, 12-07 and 12-08 — and the page printed
        # 「原文 港交所披露易 · 港交所披露易 · 港交所披露易」 followed by
        # 「同一事件另由 港交所披露易、港交所披露易 报道」. Merging the filings into one event is right; printing the
        # outlet's name once per document is not, and a reader cannot tell three filings from one.
        names: list[str] = []
        for value in item["also_reported_by"]:
            name = str(value)
            if name not in names:
                names.append(name)
        also = f'<p class="small muted">同一事件另由 {esc("、".join(names))} 报道。</p>'
    # A repeat is not news. It keeps its row so the reader can see we did not lose it, but says when it first ran.
    # Round 382. Founder criterion: 「了解**昨天**发生了哪些重要变化」. Measured 2026-12-06: the brief titled
    # 「每日情报 · 2026-12-06」 carried items published 2026-11-22, 2026-11-30, 2026-12-01 and 2026-12-04, and nothing
    # on the page said so - a reader looking for yesterday read a fourteen-day-old notice as yesterday's. The age
    # is printed beside the published time, because that is the sentence a reader checks it against.
    age = _age_days(str(item.get("published_raw") or ""), brief_date) if brief_date else None
    stale = ""
    # Round 564. **Two sentences, one fact.** Measured on the 2026-12-09 page: the Boston Scientific row printed
    #
    #     这不是今天的新事——首次出现在 2026-12-08 的简报里。
    #     这条不是 2026-12-09 的——它发布于 2 天前，简报按它出现在源上的顺序收了进来。
    #
    # two lines apart. They come from separate conditions that happen to be true together, and both mean 「not new
    # today」. A repeat is by definition older than the brief, so when `repeat_of` is set this sentence adds nothing —
    # the published age is already beside the timestamp below. It stays for the case it was written for: a row that is
    # *not* a repeat but was published days ago, which is the one a reader would otherwise misread as yesterday's.
    if age is not None and age >= _STALE_DAYS and not item.get("repeat_of"):
        stale = (f'<p class="small"><b>这条不是 {esc(brief_date)} 的</b>——它发布于 {age} 天前，'
                 '简报按它出现在源上的顺序收了进来。</p>')
    repeat = ""
    if item.get("repeat_of"):
        # Round 502. **An old event with a new document is not the same as an old event with nothing new.**
        # Measured 2026-12-09: 33 of 35 rows were repeats, and one of them was the 歸創通橋 acquisition at 4/5 — first
        # seen on 12-06, and this morning carrying **three** HKEX filings, the newest dated 12-08. The page printed
        # 「（1/3）（2/3）（3/3）」 beside 「原文」 and said 「这不是今天的新事」 above it, and never connected the two: a
        # reader who stopped at the repeat line would not learn there was a filing from yesterday.
        #
        # The count is printed, not "one of these is new" — comparing against what the previous brief held is a
        # different change, and claiming which document is new without that comparison would be a guess.
        docs = len(item.get("sources") or [])
        more = (f'这一条这次带了 <b>{docs}</b> 份来源文件（见下面的「原文」），'
                '往期条文里没有的文件就是这一天的增量。') if docs > 1 else ''
        repeat = (f'<p class="small"><b>这不是今天的新事</b>——首次出现在 '
                  f'<a href="/daily/{esc(item.get("repeat_of"))}">{esc(item.get("repeat_of"))}</a> 的简报里。'
                  + more + '</p>')
    # The model's importance, when it ran. Shown as a number with its scale, never as a mood.
    score = item.get("importance")
    weight = f'<span class="small muted">重要性 {esc(score)}/5</span> · ' if isinstance(score, int) else ""
    # Round 532. **A product code is three letters unless FDA says what it is.**
    #
    # Measured 2026-12-09: every one of the day's ten clearances printed 「产品码 OLO」 and stopped. A reader who does
    # not already know that OLO is 「Orthopedic Stereotaxic Instrument · Neurology · Class 2 · 882.4560」 was given
    # three letters; the class is the part that decides how much a clearance weighs, because a Class 3 clearance and a
    # Class 2 one are different news. The lookup is a direct read of `product_code_class`, attached in the collector.
    _code_ctx = item.get("product_code_context")
    code_note = ""
    # Round 533. **A missing product code is a fact about the source, and silence reads as our oversight.**
    #
    # Measured 2026-12-09: 9 of the day's 10 clearances carried a description and one — K262355, Shenzhen Kentro's
    # anti-nausea bracelet — carried none. Queried openFDA directly for that K number: the record itself returns
    # product_code **as an empty string**, so this is the source's gap and 9/10 is its ceiling. A row that simply
    # omits the line lets a reader conclude we did not look, which is the one thing the page must never imply.
    if str(kind) == "clearance" and not isinstance(_code_ctx, Mapping):
        code_note = ('<p class="small muted">产品码：<b>源上这一条没有给</b>——'
                     'openFDA 的这条 510(k) 记录 product_code 是空字符串，'
                     '不是我们没查。</p>')
    if isinstance(_code_ctx, Mapping) and str(_code_ctx.get("device_name") or ""):
        # Round 571. **The same dictionary sentence, printed once per row that shares a code.**
        #
        # Measured 2026-12-09 by counting identical paragraphs across `/daily/2026-12-09`: two rows carried
        # 「产品码 QIH：Automated Radiological Image Processing Software · Radiology · FDA 2 类 · …」 and two more
        # carried the OLO sentence. Unlike the per-row facts (「这不是今天的新事」, the importance line), this text is a
        # **dictionary lookup** — the same code always resolves to the same five fields — so printing it twice teaches
        # the reader nothing and costs 76 characters the second time.
        #
        # Round 571 splits it the way `shown_duns` splits the archive block: the first row that names a code spells it
        # out, later rows say 「说明同上」 and leave the code as a link-free label.
        _code = str(item.get("product_code") or "")
        if _code and shown_codes is not None and _code in shown_codes:
            code_note = (f'<p class="small muted">产品码 <b>{esc(_code)}</b>'
                         '<span class="muted">（说明同上）。</span></p>')
        else:
            if _code and shown_codes is not None:
                shown_codes.add(_code)
            _bits = [str(_code_ctx.get("device_name") or "")[:52]]
            if str(_code_ctx.get("medical_specialty") or ""):
                _bits.append(str(_code_ctx.get("medical_specialty")))
            if str(_code_ctx.get("device_class") or ""):
                _bits.append(f"FDA {esc(str(_code_ctx.get('device_class')))} 类")
            if str(_code_ctx.get("regulation_number") or ""):
                _bits.append(str(_code_ctx.get("regulation_number")))
            code_note = (f'<p class="small muted">产品码 <b>{esc(_code)}</b>：'
                         f'{esc(" · ".join(_bits))}</p>')
    summary = str(item.get("summary") or "")
    # Round 540. **A trial's title names the study, not the company doing it.**
    #
    # Measured 2026-12-09: the day carried ten device trials and **none of them were linked to a register entity**, so
    # none carried an 关联档案 block. The row for 「Efficacy Verification of a Personalised SNM System」 printed the
    # study name, the NCT number and a judgement — and never named INOPASE Pty Ltd, although the collector had it in
    # `company` all along. A device R&D director's first question about a trial is who is running it; the answer was
    # collected and not shown.
    #
    # It is stated, not linked: a sponsor name that misses the register produces no `/company` page, and a link to a
    # page that says 「没有这家公司」 is worse than the name alone.
    sponsor_note = ""
    if str(kind) in ("trial", "clinical"):
        _sponsor = str(item.get("company") or "").strip()
        _linked = str(item.get("entity_duns") or "").strip()
        if _sponsor:
            if _linked:
                sponsor_note = ('<p class="small muted">申办方 '
                                f'<a href="/company?q={esc(quote(_sponsor))}">{esc(_sponsor)}</a>'
                                f' <span class="muted">DUNS {esc(str(item.get("entity_duns")))}</span></p>')
            else:
                sponsor_note = (f'<p class="small muted">申办方 <b>{esc(_sponsor)}</b>'
                                '——这个申办方在器械注册表里没有匹配，所以没有档案读数可给。</p>')
    # Founder rule 5: 每条判断标「分析判断」或「推断」，并给依据；不能证实的地方写进「还不知道的」. The label belongs
    # on the page, not implied - a reader has to be able to tell a filed fact from the editor's inference without
    # being told twice. Both fields come from the same model call that writes the summary, and both may be absent.
    # Round 442b. Shared with the front page so a fourth judgement line cannot go missing again.
    judgement = _judgement_block(item)
    # Round 435. **An id, so ``「在第 1、15、23 位」`` can be clicked.**
    #
    # Round 433 put the positions of the important items in the opening sentence, which tells a reader with ten
    # minutes that something is worth scrolling for - and then makes them scroll through thirteen routine clearances
    # to find it. `event_id` is already stable and unique in the brief, so the anchor costs nothing and survives a
    # re-render.
    anchor = str(item.get("event_id") or "").strip()
    anchor_attr = f' id="e{esc(anchor[:10])}"' if anchor else ""
    # Round 439. Founder rule 4: 每条事实带状态：已完成交割 / 已签约未交割 / 仅公告——三者不得混为一谈.
    #
    # Measured 2026-12-08: no item in the brief carried a status, and the day's most important row was
    # 「Boston Scientific offloads peripheral embolization coils ahead of Penumbra buy」. A reader could not tell
    # whether that deal had closed, was signed but not closed, or was merely announced - the one distinction the rule
    # exists for, on the one row where it matters most.
    stage = _deal_stage(item)
    stage_line = (f'<p class="small"><b>交割状态</b>：{esc(stage)}</p>' if stage else '')
    # Round 440. The same company four days running is the story; one day's page cannot say it.
    #
    # The history is **passed in**, computed once per page. The first version called `_recent_history` here, which
    # reads up to seven brief files - and `_item` runs once per row, so a 35-item page would have read 245 files to
    # answer the same question 35 times.
    recent_line = _recent_line(item, history or {})
    # Round 546d. **Eighteen of the thirty-three rows were repeats, fully expanded, and they were 6 screens of the 21.**
    #
    # Measured in Chrome at 390px: a fresh row was 312px and a repeat row was not much less, because the repeat marker
    # was one extra line rather than a different presentation. 18 x ~330px is **5,940px = 7 screens** of news the
    # reader has already been told about — the page says 「18 条往期」 at the top and then makes them scroll it anyway.
    #
    # A repeat keeps its headline, its Chinese summary and its date, so a reader scanning the page still sees what has
    # happened; everything that explains it — the judgement, the gap, the evidence, the archive reading, the metadata —
    # opens in place. Nothing is removed and no row is omitted: `?only=new` still counts them and the tally at the top
    # still says how many there are.
    # Round 547. **The filter was a round trip.** `?only=important` and `?only=new` are server routes, so every press
    # of either one costs a request, a render and a 33-row transfer — for a selector that only shows and hides rows
    # the browser already holds. The server routes stay (a shared link must work, and a crawler must see them); what
    # changes is that the same page also carries the two facts the filter needs, so a browser can answer it locally.
    #
    # `data-imp` is the model's own 1-5 score and `data-fresh` is "not a repeat" — the exact two predicates the server
    # filters on. Nothing is derived twice: if the two ever disagree, that is a bug with one cause.
    _imp = _score(item)
    _fresh = "0" if item.get("repeat_of") else "1"
    # PHASE II (2026-12-23): kind and product line travel with the row so the /daily filters (事件类型 /
    # 产品线) can answer locally. The line comes only from a verified FDA code → product-line map.
    try:
        from .product_lines import line_for_item as _line_for_item
        _line_id = _line_for_item(item)
    except Exception:  # noqa: BLE001 - a missing line map costs one filter value
        _line_id = ""
    _company = str(item.get("company") or item.get("entity_name") or "").strip()
    _data = (f' data-imp="{_imp}" data-fresh="{_fresh}" data-kind="{esc(kind)}"'
             f' data-line="{esc(_line_id)}" data-company="{esc(_company)}"')
    # PHASE III round 60: the daily item already carries the official identifier (e.g. recall:Z-0739-2027). Show
    # its plain form as a chip on the card so the recall number is visible in the brief list itself, not only in the
    # payload / platform safety lane / event library. Unknown or absent identifiers change nothing.
    _raw_ident = str(item.get("identifier") or "").strip()
    _ident_chip = ""
    # Only recall numbers get the chip. The identifier field is also populated for SEC accessions, filing UUIDs and
    # even title-like strings (measured 49 chips on 2026-12-29, some 36-char UUIDs) — a chip on every row is noise.
    if _raw_ident.lower().startswith("recall:"):
        _plain_ident = _raw_ident.split(":", 1)[1]
        _ident_chip = (f'<span class="daily-id" title="官方编号 {esc(_raw_ident)}">'
                       f'编号 {esc(_plain_ident)}</span>')
    _kind_tag = f'<p class="daily-kind">{esc(KIND_LABEL.get(kind, kind))}</p>'
    _tags = f'<div class="daily-tags">{_kind_tag}{_ident_chip}</div>' if _ident_chip else _kind_tag
    _head = (_tags
             + f'<h3>{esc(item.get("title"))}</h3>'
             + (f'<p class="small">{esc(summary)}</p>' if summary else ""))
    _body = (stage_line
             + judgement
             + recent_line
             + entity
             + repeat
             + stale
             + f'<p class="small muted">{weight}披露时间 '
               f'<span title="{esc(item.get("published_raw") or "来源未给")}">'
               f'{esc(_published_label(item.get("published_raw"), brief_date))}</span>'
               f' · 原文 {links}</p>'
             + code_note
             + sponsor_note
             + also)
    if item.get("repeat_of") and _body.strip():
        return (f'<li{anchor_attr} class="daily-item daily-{esc(tone)} daily-repeat"{_data}>'
                '<details class="repeat-detail">'
                f'<summary>{_head}</summary>'
                f'<div class="repeat-detail-body">{_body}</div>'
                '</details></li>')
    return (f'<li{anchor_attr} class="daily-item daily-{esc(tone)}"{_data}>'
            + _head + _body + '</li>'
            )


#: How old a `published_raw` may be before the page says it is not this day's news.
_STALE_DAYS = 2

#: Round 424. Where "worth ten minutes" starts on the model's own 1-5 scale. Chosen against a measurement rather
#: than picked: on 2026-12-07 the brief's 19 unread items scored `{1: 5, 2: 12, 3: 2}` and all five 4/5 items were
#: repeats, so 4 is the line that separated "nothing new and nothing major" from "something to read first". A
#: threshold at 3 would have claimed two items were important when the brief's own ordering puts them below the
#: mergers and approvals it leads with.
_IMPORTANT_AT = 4


def _published_label(raw: Any, brief_date: str = "") -> str:
    """The age in words, or the raw timestamp when the age cannot be computed.

    `Sat, 02 Dec 2026 13:02:14 -0500` -> `2026-12-02（4 天前）`. A reader on a phone is deciding whether this is worth
    their ten minutes, and 「4 天前」 answers that; the seconds and the timezone do not. Nothing is hidden - the raw
    string goes into the `title` attribute of the same element - and an unparseable date falls back to the text the
    source gave, because a wrong age is worse than an ugly one.
    """
    value = str(raw or "").strip()
    if not value:
        return "来源未给"
    published = _published_date(value)
    if not published:
        return value
    if not brief_date:
        return published
    age = _age_days(value, brief_date)
    if age is None:
        return published
    if age <= 0:
        return f"{published}（当天）"
    return f"{published}（{age} 天前）"


def _published_date(raw: str) -> str | None:
    """The ISO date inside a feed's own timestamp, or None.

    Two shapes arrive and both have to survive: openFDA gives `2026-12-04`, an RSS feed gives
    `Wed, 02 Dec 2026 15:59:00 -0500`. Measured 2026-12-06: parsing only the first shape left eleven of fourteen rows
    with no date at all, so the page could not tell a 14-day-old item from yesterday's.
    """
    value = (raw or "").strip()
    if not value:
        return None
    head = value[:10]
    try:
        dt.date.fromisoformat(head)
        return head
    except ValueError:
        pass
    for shape in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S", "%d %b %Y %H:%M:%S %z",
                  "%Y/%m/%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(value, shape).date().isoformat()
        except ValueError:
            continue
    return None


def _age_days(published_raw: str, brief_date: str) -> int | None:
    """How many days before the brief an item was published. None when either date cannot be read."""
    published = _published_date(published_raw)
    if not published:
        return None
    try:
        return (dt.date.fromisoformat(brief_date) - dt.date.fromisoformat(published)).days
    except ValueError:
        return None


_WEEKDAY = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def _company_cluster_note(items: Sequence[Mapping[str, Any]]) -> str:
    """Name the company that had a day, when two of its items are important on the same day.

    Round 434. Measured 2026-12-08: **Boston Scientific held two of the six 4/5 items** - 「offloads peripheral
    embolization coils ahead of the Penumbra buy」(merger) and 「wins FDA approval for IVL catheter to challenge J&J」
    (approval). Presented as two rows in a list of 35, they read as two unrelated facts. Together they are one
    company doing two things at once, which is the thing a reader tracks.

    **The score threshold is what keeps this honest.** A naive 「same name appears twice」 rule grouped
    `Greenwave Technology Solutions` and `Iveda Solutions` under `SOLUTIONS` on the same day - two unrelated
    companies, one false story. Requiring **both** items to reach `_IMPORTANT_AT` leaves Boston Scientific (2 × 4/5)
    and drops Blue Belt (2 × 2-3/5 routine clearances), which is the distinction between a story and volume.

    Returns an empty string unless some company has two important items **and** at least one of them is new.
    """
    groups: dict[str, list[Mapping[str, Any]]] = {}
    for item in items:
        name = str(item.get("entity_name") or item.get("company") or "").strip()
        if not name:
            continue
        if _score(item) < _IMPORTANT_AT:
            continue
        groups.setdefault(name, []).append(item)

    clusters = []
    for name, group in groups.items():
        if len(group) < 2:
            continue
        fresh_in_group = [item for item in group if not item.get("repeat_of")]
        if not fresh_in_group:
            continue
        what = "；".join(str(item.get("summary") or item.get("title") or "").strip()[:40] for item in group)
        # Round 434b. **How many of the two are new.** The front page passes the non-repeat items and `/daily` passes
        # all of them, so the same cluster read 「2 条」 on one page and vanished on the other - measured on
        # 2026-12-08, where the Boston Scientific approval was a repeat and the merger was not. One rule, and the
        # reader is told which half of the story they have already seen.
        tally = (f'（其中 <b>{len(fresh_in_group)}</b> 条是新的）'
                 if len(fresh_in_group) < len(group) else '')
        clusters.append(f'<b>{esc(name.title())}</b> 一天之内 <b>{len(group)}</b> 条重要变化——'
                        f'{esc(what)}{tally}')
    if not clusters:
        return ""
    return ('<div class="gap"><b>同一家企业的多条变化，合起来是一件事。</b>'
            + "　".join(clusters)
            + '　分开读是两条新闻，一起读是一次布局。</div>')


def _beyond_the_cut(items: Sequence[Mapping[str, Any]], shown: int) -> str:
    """The important items the page does not render, as headlines a reader can act on.

    Round 437. Measured 2026-12-08: `/` renders `items[:5]`, and the three new items at 4/5 sat at positions **1, 15
    and 23**. The verdict therefore announced three important changes while the page carried one of them - and the
    reader the acceptance criterion describes reads the front page and stops.

    Each entry is a headline, the judgement if there is one, and a link to the full row on `/daily`. No summary and no
    card: the point is that a ten-minute reader can **read** them here, not that this page repeats the brief.

    Returns an empty string when every important item is already on the page, which is the common case on a quiet day.
    """
    if not items or shown <= 0:
        return ""
    beyond = [(position, item) for position, item in enumerate(items, start=1)
              if position > shown
              and _score(item) >= _IMPORTANT_AT
              and not item.get("repeat_of")]
    if not beyond:
        return ""
    rows = []
    for position, item in beyond:
        anchor = str(item.get("event_id") or "").strip()
        link = (f'<a href="/daily#e{esc(anchor[:10])}">读全文 →</a>' if anchor else '')
        judgement = (f'<br><span class="small"><b>分析判断</b>：{esc(item.get("analysis"))}</span>'
                     if item.get("analysis") else '')
        rows.append(f'<li><b>{esc(item.get("title"))}</b>{judgement}<br>'
                    f'<span class="small muted">{esc(KIND_LABEL.get(str(item.get("kind") or "other"), ""))}'
                    f' · 重要性 {esc(item.get("importance"))}/5 · {link}</span></li>')
    return ('<div class="card"><p class="small muted"><b>下面这几条也够得上重要变化</b>，'
            '但排在前面几条之后，所以没放在上面那几条里。'
            f'一共 <b>{len(beyond)}</b> 条：</p>'
            '<ul class="daily-list">' + "".join(rows) + '</ul></div>')


def _voices_block(date: str, root: Path | None = None) -> str:
    """What the people who build devices are writing, from network G - **not the outlets that report on them**.

    Round 468. Founder directive 004: 「跟踪真正在做产品、持有原创观点的人，而不是搬运信息的账号」. The collector
    (round 383, scheduled from round 467) writes `data/radar/voices/<date>.json`, and until now **nothing read it**:
    `grep -c voices tools/daily_collect.py medradar/radar/daily.py` returned `0 0`, so a source that had just been
    given a daily timer still reached no reader.

    The filter is the `channel` field the collector already records: `media` is excluded, `substack` / `blog` /
    `podcast` are kept. Measured 2026-12-08, the file held 7 voices and the two `media` ones produced five of the
    seven items - so without the filter the block would be an aggregator feed, which is exactly what directive 004
    says not to follow.

    Returns nothing when the file is absent or holds no non-media item: a day without a voice is a day with one
    block fewer, not a day with an empty heading.
    """
    try:
        from . import pages as _pages

        directory = (root or daily_dir(root)).parent / "voices"
        path = directory / f"{date}.json"
        if not path.is_file():
            return ""
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - a missing voices file is one block fewer
        return ""
    rows: list[tuple[str, str, str, str]] = []
    for voice in payload.get("voices") or []:
        if str(voice.get("channel") or "").lower() == "media":
            continue
        name = str(voice.get("name") or "")
        role = str(voice.get("role") or "")
        for item in voice.get("items") or []:
            title = str(item.get("title") or "").strip()
            url = str(item.get("url") or "").strip()
            if title and url:
                rows.append((str(item.get("published") or ""), title, name, url))
                if role:
                    rows[-1] = (rows[-1][0], rows[-1][1], f"{name}（{role}）", url)
    if not rows:
        return ""
    rows.sort(reverse=True)
    shown = "".join(
        f'<li><a href="{esc(url)}" rel="noopener noreferrer" target="_blank">{esc(title)}</a>'
        f'<br><span class="small muted">{esc(by)} · {esc(published)}</span></li>'
        for published, title, by, url in rows[:3])
    return (f'<div class="gap"><b>行业里的声音</b>（不是媒体转载，是这些人在写自己的看法）：'
            f'<ul class="daily-list">{shown}</ul>'
            f'<p class="small muted">这一块来自公开 RSS，不等同于新闻事实；'
            f'点进去是作者自己的原文。<a href="/voices">全部</a></p></div>')


def _coverage_note(payload: Mapping[str, Any]) -> str:
    """What this brief does not look at. The lane table says what ran; this says what never runs.

    Round 448. Measured 2026-12-08: the brief reads **five** lanes - MedTech Dive, SEC EDGAR, openFDA 510(k),
    ClinicalTrials.gov, HKEX - and neither `/daily` nor `/sources` said so. `/sources` has a 「知道什么、不知道什么」
    block, but it describes the **database's** limits (which product codes were swept, which assignees' patents were
    fetched), not the brief's lane coverage.

    That matters more than it sounds: a reader who sees 「35 条」 has no way to know the brief cannot see Europe,
    Japan, or mainland China at all, and does not read PMA approvals, recalls, or new registrations. Silence about
    those is not a judgement that nothing happened there - and this page's whole discipline is that 「我们没看见」 and
    「没发生」 are different statements.

    The numbers that can be measured are measured: the lane count from the payload, and the oldest
    `dataset_updated` across the openFDA family - which is **one upstream**, measured 2026-12-08 as
    `510(k) 2026-11-30 · pma 2026-11-30 · registrationlisting 2026-11-30 · udi 2026-12-01 · recall 2026-12-05`.
    Listing them as separate lanes would suggest independent recoveries.
    """
    lanes = [str(e.get("source") or "") for e in (payload.get("sources") or []) if e.get("source")]
    if not lanes:
        return ""
    labels = "、".join(esc(SOURCE_LABEL.get(k) or k) for k in lanes)
    # Round 494. **The count was right about the news lanes and silent about the sixth source.**
    #
    # Measured 2026-12-08 on the live page: this sentence said 「共 5 路」 and listed five, and directly below it the page
    # printed 「行业里的声音」 - the network G block that has been collected daily since round 467. A reader counting
    # sources saw five and then a sixth one that the sentence had not mentioned.
    #
    # Voices are not a news lane and folding them into the number would overstate the wire: they are authors' own
    # RSS, opinion rather than reporting. So they are named separately, with what they are.
    # Round 508, founder instruction: 「首页行业之声换成别的吧，说实话这方面真的没有什么信息」.
    #
    # Measured 2026-12-09 by reading what came back: the five items were opinion posts - 「The Injector Clicked. What
    # Can the Device Actually Confirm?」, 「A Warning…」 - none of them an event a reader could act on, and none with a
    # date on which something happened. The block is gone from the reader's path. The /voices route still answers for
    # anyone who asks for it, and the collector still runs; what stopped is presenting it as part of the day's news.
    extra = ""
    # Round 497. **How many each lane produced, because a list of five names cannot tell a reader that this brief is
    # US-centric.**
    #
    # Measured 2026-12-08: all five lanes yielded - MedTech Dive 10, openFDA 510(k) 10, ClinicalTrials.gov 10,
    # SEC EDGAR 8-K 5, 港交所披露易 2, total 37. 「共 5 路」 reads as though the five were equal; two Hong Kong items
    # out of thirty-seven is the number that lets a reader calibrate.
    #
    # **The two key spaces are different**, and pairing them naively printed 「行业媒体 0、FDA 清关 0、…」 on a brief
    # where every lane had yielded: `payload["sources"]` names the lane (`news`, `hkex`, …) and `item["source"]` names
    # the outlet (`MedTech Dive`, `openFDA 510(k)`, …). A wrong number is worse than none, so the split is printed only
    # when every lane key resolves and the rows add up.
    outlets = {
        "news": "MedTech Dive",
        "hkex": "港交所披露易",
        "filing": "SEC EDGAR 8-K",
        "clearance": "openFDA 510(k)",
        "trial": "ClinicalTrials.gov",
    }
    tally: dict[str, int] = dict.fromkeys(lanes, 0)
    for row in (payload.get("items") or []):
        outlet = str(row.get("source") or "")
        for lane, name in outlets.items():
            if outlet == name and lane in tally:
                tally[lane] += 1
    split = ""
    if all(lane in outlets for lane in lanes) and sum(tally.values()) > 0:
        split = "。各路的条数：" + "、".join(
            f"{esc(SOURCE_LABEL.get(k) or k)} <b>{n(tally[k])}</b>" for k in lanes)
        # Round 498. **When a whole lane is one outlet, say so.**
        #
        # Measured 2026-12-08: all ten 「行业媒体」 rows came from MedTech Dive. Five candidate outlets were tested the
        # same day and four could not be read - `massdevice.com/feed` **403**, `fiercebiotech.com/rss/xml` **403**,
        # `medicaldevice-network.com/feed` returned an HTML block page (3,038 bytes, no `<item>`), and
        # `fiercehealthcare.com/rss/xml` answered **200 with 25 items** but is healthcare business rather than devices.
        # So the lane is single-outlet for a measured reason, not by preference.
        #
        # A reader is entitled to know that ten items carry one outlet's editorial judgement. The count alone does not
        # say it.
        by_lane: dict[str, set[str]] = {}
        for row in (payload.get("items") or []):
            outlet = str(row.get("source") or "")
            for lane, name in outlets.items():
                if outlet == name and lane in tally:
                    by_lane.setdefault(lane, set()).add(outlet)
        single = [k for k in lanes if k == "news"
                  and len(by_lane.get(k) or ()) == 1 and tally.get(k, 0) > 1]
        if single:
            names = "、".join(sorted({next(iter(by_lane[k])) for k in single}))
            split += (f"。其中行业媒体这几条全部来自一家（{esc(names)}）"
                      f'——它写的是自己的编辑判断，不是行业共识')
    # Round 597. **The sentence said the brief does not read recalls, directly under a list that named FDA 召回.**
    #
    # Measured 2026-12-10 01:05 on `/daily/2026-12-09`:
    #
    #     这份简报只读下面这几路（行业媒体、港交所披露易、SEC 申报、FDA 清关、临床试验注册、英国 MHRA、
    #     加拿大卫生部、FDA 召回、巨潮资讯（中国），共 9 路）。它看不见欧盟、日本、中国大陆的监管数据库，
    #     也不读 PMA 批准、召回和产品注册；
    #
    # The first half is generated from `payload["sources"]` and lists FDA 召回. The second half was written in round
    # 448 when the brief read five lanes (MedTech Dive, SEC EDGAR, openFDA 510(k), ClinicalTrials.gov, HKEX) and
    # none of them was a recall feed — so 「不读…召回」 was true then and is false now. This is the failure mode the
    # docstring itself warns about, pointed the other way: writing 「我们没看见」 about something we do see.
    #
    # Each claim is now tested against the lanes actually present. A lane that is missing is named; a lane that is
    # there is not.
    _have = {str(k) for k in lanes}
    _absent: list[str] = []
    # The keys are the short lane names the payload carries, measured 2026-12-10 on the live JSON:
    # news · hkex · filing · clearance · trial · mhra · health_canada · recall · cninfo. The first version of this
    # test used `openfda_recall` / `openfda_device`, which are the *ledger* source ids, not these — so it would have
    # kept claiming 「不读召回」 with `recall` sitting in the very list above it.
    if "pma" not in _have:
        _absent.append("PMA 批准")
    if "recall" not in _have:
        _absent.append("召回")
    if "clearance" not in _have:
        _absent.append("产品注册")
    _blind = ""
    if _absent:
        _blind = "，也不读 " + "、".join(_absent)
    return ('<div class="gap"><b>这份简报只读下面这几路</b>（' + labels + '，共 <b>' + n(len(lanes)) + '</b> 路'
            + split + '）。'
            f'它<b>看不见</b>欧盟、日本、中国大陆的监管数据库{_blind}；'
            '上面没有的东西，不代表那里没发生事。'
            '<a href="/sources">数据覆盖</a>那页写了库本身还缺什么。' + extra + '</div>')


def _important_note(items: Sequence[Mapping[str, Any]], shown: int | None = None,
                    folded: int = 0, date: str = "", has_tracking: bool = False) -> str:
    """How many items are worth ten minutes, and at which positions. Never a reordering.

    Round 433. The brief's kind-first order is a founder directive, so a 4/5 regulatory item legitimately sits below
    thirteen 2-3/5 clearances. What that costs is a reader who never reaches it. Measured 2026-12-08: six items at
    4/5, three of them unreported, at positions **1, 15 and 23**.

    So the count travels in the opening sentence. A reader with ten minutes can then jump; a reader who reads in order
    loses nothing they had before.

    Returns an empty string when nothing reaches the threshold, and says nothing about scores that do not exist - an
    unscored brief must not be described as quiet (round 424's rule, applied to the same number).
    """
    if not items:
        return ""
    scored = [item for item in items if item.get("importance") is not None]
    if not scored:
        return ""
    important = [item for item in items if _score(item) >= _IMPORTANT_AT]
    if not important:
        return ""
    fresh = [item for item in important if not item.get("repeat_of")]
    if not fresh:
        # Round 512. **A quiet day is not the same message as a dead one, and the page can say where to look.**
        #
        # Measured 2026-12-09: the front page opened with 「4 条标了重要变化，但都是往期已经报过的，没有新的」 — true, and
        # a dead end. Directly below it the new 「这几天一直在变的公司」 block showed ABBOTT carrying a Medicare coverage
        # decision for five consecutive days. The two sentences were about the same files and did not refer to each
        # other, so a reader with ten minutes was told there was nothing new and left to scroll.
        #
        # The pointer is only added when a date is known, because a link to nowhere is worse than a sentence.
        # Round 566. **「下面」 was true on one page and false on the other.**
        #
        # Round 512 wrote this pointer for /, where the 「这几天一直在变的公司」 block sits directly below the
        # sentence. _important_note is shared, and on /daily there is no such block — measured 2026-12-09:
        # the /daily 编辑说明 said 「下面「这几天一直在变的公司」…」 and document.querySelectorAll('h1,h2,h3')
        # contained no heading of that name. A pointer to nothing is the one thing round 512's own comment said
        # it must never be.
        #
        # /daily is the day, and a multi-day trend is not the day's business, so the block stays on /. The
        # sentence there points at where it actually is instead of at 「下面」.
        # Round 566. **「下面」 was true on one page and false on the other.**
        #
        # Round 512 wrote this pointer for `/`, where the 「这几天一直在变的公司」 block sits directly below the
        # sentence. `_important_note` is shared, and on `/daily` there is no such block — measured 2026-12-09:
        # the /daily 编辑说明 said 「下面「这几天一直在变的公司」…」 while `querySelectorAll('h1,h2,h3')` over the
        # page listed no heading of that name. Round 512's own comment says a link to nowhere is worse than a
        # sentence, and this was worse than either.
        #
        # `/daily` is one day; a multi-day trend is not that day's business, so the block stays on `/`. What the
        # sentence can do on `/daily` is say where the block actually is.
        tail = ""
        if date and has_tracking:
            tail = (' ——但<b>不是没事发生</b>：下面「这几天一直在变的公司」列的是连续几天都在动的企业，'
                    '那是走势，不是今天的新闻')
        elif date:
            tail = (' ——但<b>不是没事发生</b>：连续几天都在动的企业列在'
                    '<a href="/">首页</a>的「这几天一直在变的公司」里，那是走势，不是今天的新闻')
        return (f'<b>{len(important)}</b> 条标了 {_IMPORTANT_AT} 分及以上，但都是往期已经报过的，今天没有新的'
                + tail)
    # Positions are 1-based and count only what a reader sees, which is the same `shown` list the page lists.
    # Round 435: each position is a link to that item's anchor, so 「在第 15 位」 can be used rather than obeyed.
    #
    # Round 435b. **A link is only a link if the target is on the page.** The front page renders `items[:5]`, so
    # 「在第 15、23 位」 pointed at anchors that the page never emitted - worse than plain text. `shown` is how many
    # items the caller actually renders; positions beyond it stay as numbers and say where to read them.
    def _jump(item: Mapping[str, Any], position: int) -> str:
        anchor = str(item.get("event_id") or "").strip()
        if shown is not None and position > shown:
            return str(position)
        return (f'<a href="#e{esc(anchor[:10])}">{position}</a>' if anchor else str(position))

    in_page = [position for position, item in enumerate(items, start=1)
               if _score(item) >= _IMPORTANT_AT and not item.get("repeat_of")]
    where = "、".join(_jump(item, position) for position, item in enumerate(items, start=1)
                      if _score(item) >= _IMPORTANT_AT and not item.get("repeat_of"))
    beyond = [position for position in in_page if shown is not None and position > shown]
    hint = ('（第 %s 位不在这 %d 条里，<a href="/daily">全在今天这份简报</a>）'
            % ("、".join(str(p) for p in beyond), shown) if beyond else "")
    # Round 453. **Same words, different sets.** On the full page 「4 条标了 4 分及以上」 counts every important item,
    # repeats included; on `?only=important` the page has just removed the repeats, so the same phrase counts two.
    # Both numbers are right and the sentence does not distinguish them - a reader comparing the two pages sees
    # 4 then 2 and has no way to tell whether something changed or whether they are looking at different questions.
    #
    # So the filtered page says what it is: 「今天新出现的」, and names what was folded away.
    if folded:
        return (f'<b>{len(fresh)}</b> 条<b>今天新出现</b>的 <b>{_IMPORTANT_AT} 分及以上</b>变化'
                f'（另有 <b>{folded}</b> 条往期报过的也在 {_IMPORTANT_AT} 分以上，已折叠在下面）')
    # Round 504. **The number was not a route.** Round 503 added `?only=new`; measured the next read of the live page,
    # the sentence still said 「其中 2 条是新的」 and a reader had no way to act on it — the same defect as 503 one
    # level up: a count with no door. The significant figure is the one worth linking, so it links.
    _new_url = f"/daily/{esc(date)}?only=new" if date else ""
    if _new_url:
        new_bit = f'其中 <a href="{_new_url}"><b>{len(fresh)}</b> 条是新的</a>'
    else:
        new_bit = f'其中 <b>{len(fresh)}</b> 条是新的'
    return (f'<b>{len(important)}</b> 条标了 <b>{_IMPORTANT_AT} 分及以上</b>的重要变化，'
            f'{new_bit}（在第 {where} 位）{hint}')


def _quiet_note(items: Sequence[Mapping[str, Any]], date: str,
                cold: Sequence[str] = ()) -> str:
    """Say why a day is quiet, when it is.

    Round 382. Measured 2026-12-06 - a **Sunday** - every one of thirteen rows was flagged 「这条不是 2026-12-06 的」,
    because all four feeds stop at Friday: MedTech Dive's newest item is Fri 04 Dec, openFDA's newest 510(k) decision
    is 2026-11-22, and ClinicalTrials has posted nothing since 12-05. Industry does not publish at the weekend.

    Thirteen warnings stacked on a page do not read as "the sources are quiet"; they read as "this product is
    broken". The explanation belongs once, at the top, in the same breath as the count - and the per-row flags stay,
    because they are what a reader checks a claim against.

    Returns an empty string unless the *newest* item in the brief is more than `_STALE_DAYS` old.
    """
    ages = [age for age in (_age_days(str(item.get("published_raw") or ""), date) for item in items)
            if age is not None]
    if not ages:
        return ""
    newest = min(ages)
    if newest < _STALE_DAYS:
        return ""
    try:
        weekday = _WEEKDAY[dt.date.fromisoformat(date).weekday()]
    except ValueError:
        weekday = ""
    if newest >= _STALE_DAYS and weekday in ("周六", "周日"):
        return (f'<div class="gap"><b>{esc(date)} 是{esc(weekday)}。四个源的新内容都停在最近一个工作日——'
                f'行业不在周末发布公告，所以这一天没有「昨天的新事」可报。</b>'
                f'下面这些是<b>这一周还没报过的</b>，最新的一条发布于 <b>{newest} 天前</b>；'
                '每一条都标了它自己有多旧。</div>')
    fresh = [item for item in items if not item.get("repeat_of")]
    # Round 424. **How many of the unread items are worth ten minutes, and - just as important - when none are.**
    #
    # Measured 2026-12-07 from the brief itself: 36 items, 19 never shown to this reader, and their scores were
    # `{1: 5, 2: 12, 3: 2}` - **not one reached 4**. All five 4/5 items in the file were repeats the reader had
    # already seen. So 「19 条，其中 3 条是重要变化」 would have been a fabrication.
    #
    # The useful sentence therefore has three shapes, and the third is the one a brief earns trust with:
    #
    #   some are important   → read these first, here is how many
    #   none are important   → the industry was quiet; this is not us missing things
    #   nothing unread       → there is nothing below
    #
    # 「行业确实安静」 and 「我们没看见」 are different statements (round 420 made the same distinction for lanes).
    important = [item for item in fresh if _score(item) >= _IMPORTANT_AT]
    if fresh and important:
        body = (f'这一天没有<b>当天发布</b>的新事。'
                f'下面 <b>{len(fresh)} 条</b>是这一周发布的、<b>还没报过的</b>，'
                f'其中 <b>{len(important)} 条</b>是重要变化——'
                f'按发布时间排，最新的一条在 <b>{newest} 天前</b>。')
    elif fresh:
        # Round 425. A verdict is only as good as what it could see. When a lane is cold, 「没有一条够得上重要变化」
        # is a statement about **the lanes that answered** - and the page must say so, because the very next
        # paragraph names the one that did not answer. Two true sentences in a row that a reader joins into a false
        # one is the failure mode this clause exists to stop.
        body = (f'这一天没有<b>当天发布</b>的新事。'
                f'下面 <b>{len(fresh)} 条</b>是这一周发布的、<b>还没报过的</b>，'
                f'但<b>没有一条够得上重要变化</b>，最新的一条在 <b>{newest} 天前</b>。')
        if cold:
            # `cold` arrives already formatted and escaped by `cold_lane_notes` - escaping it again turned the bold
            # tags into visible `&lt;b&gt;`, which is how this bug was caught.
            body += (f'所以这一天是行业本身安静——<b>但只对看得见的那几路成立</b>：'
                     f'{" · ".join(cold)} 没有数据，上面那个判断看不见它。')
        else:
            body += '所以这一天是行业本身安静，不是我们漏了。'
    elif fresh == [] and items:
        body = (f'这一天没有<b>当天发布</b>的新事，也没有还没报过的积压。'
                f'四个源里最新的一条发布于 <b>{newest} 天前</b>。')
    else:
        body = f'这一天没有<b>当天发布</b>的新事。四个源里最新的一条发布于 <b>{newest} 天前</b>。'
    return f'<div class="gap">{body}</div>'


def _is_hollow(item: Mapping[str, Any]) -> bool:
    """An item the model itself said carries no content, and scored as noise.

    Measured 2026-12-06: four of seventeen rows read 「X 提交 8-K（重大事项）」, and the model wrote exactly the same
    thing about each - 「未披露 8-K 具体内容」 in `unknown`, importance 1 or 2. SEC's Atom feed carries the form type
    and nothing else, so the row is true and empty at once.

    **The test is the model's own words, not a heuristic about titles.** It must have said it does not know the
    content, and it must have scored the item at 2 or below. A 8-K the model could interpret - 「或涉临床与融资」 -
    is not hollow, because a reader can act on it.

    Round 465. **A row whose body has been read is no longer hollow, whatever the model says about one remaining
    gap.** Measured 2026-12-08 after the collector began reading 8-K bodies: the Microbot row carried
    「Microbot 签3000万美元场内发行协议」 in `summary` and 「未说明资金投向与消耗速度」 in `unknown` - a real filing
    with one open question - and this function still called it hollow, so it was folded into 「另外 3 家器械公司提交了
    8-K … 我们读不到它们说了什么」 and the reader never saw the amount.

    So the row must also still *say* it is a bare form: its title has to carry 「（重大事项）」. A row with its own
    reading is rendered, and its `unknown` appears beside it as the gap it is.
    """
    if str(item.get("kind")) not in ("other", "filing"):
        return False
    if "（重大事项）" not in str(item.get("title") or ""):
        return False
    gap = str(item.get("unknown") or "")
    if "未披露" not in gap and "未说明" not in gap:
        return False
    try:
        return int(item.get("importance") or 3) <= 2
    except (TypeError, ValueError):
        return False


#: How old a source's newest publication may be before the page calls it out — **per source, because they do not keep
#: the same rhythm.** Round 409: a single global three-day threshold was my own false alarm. Measured 2026-12-07, an
#: HKEX window reaching back thirty days returned **three rows, dated 2026-11-01 and 2026-11-06** — the exchange
#: publishes on company announcements, not on a schedule, and calling it 「已经不是当天的情报了」 on day four told the
#: reader to distrust a lane that was working exactly as designed.
#:
#: The numbers are the observed beats: the outlet and EDGAR publish every weekday, the two FDA/registry feeds publish
#: daily when they publish at all, and the exchange can go a fortnight between filings without anything being wrong.
STALE_SOURCE_DAYS = 3

STALE_AFTER_DAYS: dict[str, int] = {
    "news": 3,        # weekdays, one to five items a day
    "filing": 3,      # EDGAR current filings, weekdays
    "clearance": 5,   # daily when not frozen; five days still separates a long weekend from a stop
    "trial": 7,       # registrations cluster on weekdays but a quiet week is ordinary
    "hkex": 21,       # company-driven: three rows across the thirty days measured on 2026-12-07
}


def stale_after(key: str) -> int:
    """The threshold for one source. Unknown keys get the conservative three days rather than no threshold."""
    return STALE_AFTER_DAYS.get(key, STALE_SOURCE_DAYS)


def _freshness_note(entry: Mapping[str, Any], day: str | None) -> str:
    """`· 最新 2026-11-22（15 天前，这个源停了）`, or nothing when the entry carries no date.

    Nothing is said when the date is unknown: a row with `newest: ""` means we could not read a date, which is a
    different statement from "it is fresh" and must not be dressed as one.
    """
    newest = str(entry.get("newest") or "").strip()
    # Round 408. The publisher's own dataset date outranks the newest row for diagnosis: measured 2026-12-07, openFDA
    # reported `meta.last_updated: 2026-11-23` while the brief ran on 12-07, and the weekday pattern settled it - 11-16
    # to 11-20 carried 10/15/17/13/26 decisions, and every day from 11-23 carried zero. So the lane is not slow, it is
    # frozen upstream, and saying which one is the difference between 「wait」 and 「find another source」.
    limit = stale_after(str(entry.get("source") or ""))
    dataset = str(entry.get("dataset_updated") or "").strip()
    if dataset:
        frozen = _age_days(dataset, day) if day else None
        if frozen is not None and frozen > limit:
            return (f' · <b>发布方自己最后更新 {esc(dataset)}（{frozen} 天前）——'
                    f'是上游停了，不是我们没读</b>')
    if not newest:
        return ""
    age = _age_days(newest, day) if day else None
    if age is None:
        return f' · 最新 {esc(newest)}'
    if age <= 0:
        return f' · 最新 {esc(newest)}（就是这一天）'
    if age > limit:
        return (f' · 最新 <b>{esc(newest)}</b>（{age} 天前，'
                f'<b>这一路已经不是当天的情报了</b>）')
    return f' · 最新 {esc(newest)}（{age} 天前）'


def _sources_block(payload: Mapping[str, Any], day: str | None = None) -> str:
    rows = []
    for entry in payload.get("sources") or []:
        ok = bool(entry.get("ok"))
        mark = "✓" if ok else "✗"
        detail = (f'{n(entry.get("items"))} 条' if ok else esc(str(entry.get("error") or "失败")[:80]))
        # Round 376. The default was 「离线自测」, so the exchange row - a live feed, two filings fetched - printed as
        # 「离线自测 ✓ 2 条」. A missing label is a missing label: print the key and let it look unfinished, rather
        # than give the reader a confident sentence that is false. Same shape as 「没有专利表」 for a table that exists.
        key = str(entry.get("source"))
        name = SOURCE_LABEL.get(key)
        label = esc(name) if name else f'<code>{esc(key)}</code>（未命名的源）'
        # Round 407. `N 条` answers "did we read it" and says nothing about "is it still publishing". Measured
        # 2026-12-07: the openFDA 510(k) feed had published nothing since 2026-11-22 - fifteen days - and still handed
        # back ten rows, so this table showed it as healthy beside four live sources and the brief printed its rows as
        # if they were current. The figure beside each source is now **its own newest publication date**, which is the
        # fact that distinguishes a quiet source from a stopped one.
        freshness = _freshness_note(entry, day)
        rows.append(f'<tr><td>{label}</td>'
                    f'<td>{mark}</td><td class="small">{detail}{freshness}</td></tr>')
    failed = [e for e in (payload.get("sources") or []) if not e.get("ok")]
    note = ""
    if failed:
        note = ('<p class="small"><b>有源没取到。</b>下面列出的失败项当天的内容缺失——'
                '这不是「那天没有发生那类事件」。</p>')
    return ('<section class="card"><h2>这一天的采集状态</h2>'
            '<table class="grid"><thead><tr><th>源</th><th>状态</th><th>结果</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>{note}</section>')


def _daily_company_options(items: list[dict]) -> str:
    counts: dict[str, int] = {}
    for it in items:
        name = str(it.get("company") or it.get("entity_name") or "").strip()
        if name:
            counts[name] = counts.get(name, 0) + 1
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:30]
    return "".join(f'<option value="{esc(name)}">{esc(name)} ({n})</option>' for name, n in top)


def _daily_line_options() -> str:
    try:
        from .product_lines import PRODUCT_LINES as _PL
        return "".join(f'<option value="{esc(x["id"])}">{esc(x["zh"])}</option>' for x in _PL)
    except Exception:  # noqa: BLE001 - a missing product-line map costs one filter value
        return ""


def _filter_bar(items: list[dict], *, total: int, hidden: int, only: str, date: str) -> str:
    """The three-way selector, answered by the browser instead of the server.

    **Round 547 — the measured cost of the round trip it replaces.**

    `?only=important` and `?only=new` are server routes. Before this change, pressing either one on the live page sent a
    request, rebuilt 33 rows and transferred them, to show or hide rows the browser already held. The routes stay —
    a shared link must open on the same view and a crawler must see it — but the same page now also answers the
    question locally, because `_item` writes the two facts the filter needs onto every row (`data-imp`, `data-fresh`).

    **It renders nothing when the server has already filtered.** In that case the list holds only the surviving rows,
    so a client filter would compute against a partial set and disagree with the page's own count. `len(items) < total`
    is that test, and it is why `_filter_bar` takes both numbers rather than deriving one.

    With script blocked, every row is visible and the bar is inert — which is exactly what the server sends anyway.
    """
    # Round 547b. **"其余 0 条不在这一页" is not a sentence.**
    #
    # The first version had two branches, keyed on `only` and on the row count separately, so three different states
    # collapsed into two outputs: an unrecognised `?only=` (which the page ignores and renders in full) announced a
    # filter that had not happened, and a filter that removed nothing announced that it had removed nothing. Both were
    # measured as failures of the existing tests, which is what those tests were for.
    #
    # The real question is not "was a parameter passed" but "is this page shorter than the day". That is `filtered`.
    filtered = len(items) < total
    if filtered and hidden > 0:
        return (f'<p class="small muted">已按视图筛选，其余 <b>{n(hidden)}</b> 条不在这一页。'
                f'<a href="/daily/{esc(date)}">看全部 {n(total)} 条</a></p>')
    if filtered:
        # The page is shorter than the day but the count says nothing was hidden — a degenerate case; say nothing
        # rather than print "其余 0 条".
        return ""
    # Anything else — no parameter, or a value this page does not recognise — is the full day, so the selector belongs
    # on it. An unknown `?only=` must render byte-identically to no parameter at all; that is what makes it harmless.
    threshold = _IMPORTANT_AT
    important = sum(1 for row in items if _score(row) >= threshold)
    fresh = sum(1 for row in items if not row.get("repeat_of"))
    def button(mode: str, label: str, count: int, current: bool) -> str:
        state = ' aria-pressed="true"' if current else ' aria-pressed="false"'
        return (f'<button type="button" data-mode="{mode}"{state}>'
                f'{label} <b>{n(count)}</b></button>')
    return ('<div class="daily-filter" id="daily-filter"'
            f' data-total="{n(total)}" data-threshold="{n(threshold)}">'
            + '<div class="daily-filter-modes">'
            + button("all", "全部", total, True)
            + button("important", "只看重要", important, False)
            + button("new", "只看今天新的", fresh, False)
            + '</div>'
            # Round 557. **The other half of "let the reader's machine do it": search and sort over rows the page
            # already holds.**
            #
            # `hidden` is set here and cleared by the script, so with JavaScript blocked the page is exactly what it
            # was — no dead input, no sort control that cannot sort. Both operate on the rendered list; neither sends
            # a request. The placeholder states the scope (「在这 N 条里找」) because a search box that silently
            # searches less than the site is worse than no box.
            + '<div class="daily-filter-tools" hidden>'
            + f'<input type="search" id="daily-q" autocomplete="off" '
              f'placeholder="在这 {n(total)} 条里找…" aria-label="在这一天的 {n(total)} 条里找">'
            + '<select id="daily-sort" aria-label="排序方式">'
              '<option value="orig">按类别</option>'
              '<option value="imp">按重要度</option>'
              '</select>'
            # PHASE II (2026-12-23): 每日情报第二代 — filter by event type and by product line, locally.
            + '<select id="daily-kind" aria-label="按事件类型">'
              '<option value="">全部类型</option>'
              + "".join(f'<option value="{esc(k)}">{esc(v)}</option>' for k, v in KIND_LABEL.items())
            + '</select>'
            + '<select id="daily-line" aria-label="按产品线">'
              '<option value="">全部产品线</option>'
              + _daily_line_options()
            + '</select>'
            + '<select id="daily-company" aria-label="按企业">'
              '<option value="">全部企业</option>'
              + _daily_company_options(items)
            + '</select>'
            + '</div>'
            + '<span class="daily-filter-count muted" id="daily-filter-count">'
            + f'{n(total)} 条</span></div>')


#: Round 547. **The first script this project ships, and it is deliberately the smallest thing that pays for itself.**
#:
#: Measured before writing it: `https://medradar.icu/` loaded **0 external and 0 inline scripts**. That stays true —
#: `layout()` only emits a `<script>` when a page passes one, and only `/daily/<date>` does. Everything else this site
#: does (the nav disclosure, the editor notes, the repeat rows, the evidence sentences) is `<details>`, so it works
#: with script blocked and needs no JavaScript at all.
#:
#: What this does: show and hide 33 rows that are already in the DOM, and keep the URL honest with `replaceState`.
#: No fetch, no framework, no listener on anything but one bar.
_DAILY_JS = r"""
(function(){
  var list=document.getElementById('daily-list');
  var bar=document.getElementById('daily-filter');
  if(!list||!bar)return;
  var rows=[].slice.call(list.children);
  var total=+(bar.dataset.total||0);
  // The server already filtered: rows and total disagree, so a local filter would answer from a partial list.
  if(!total||rows.length<total)return;
  var need=+(bar.dataset.threshold||4);
  var out=document.getElementById('daily-filter-count');
  var buttons=[].slice.call(bar.querySelectorAll('button[data-mode]'));
  var tools=bar.querySelector('.daily-filter-tools');
  var input=document.getElementById('daily-q');
  var sortSel=document.getElementById('daily-sort');
  var kindSel=document.getElementById('daily-kind');
  var lineSel=document.getElementById('daily-line');
  var companySel=document.getElementById('daily-company');
  var mode='all';
  var query='';
  var order='orig';
  var kind='';
  var line='';
  var company='';

  // Cache the lowercased text once. Reading `textContent` inside the loop, on every keystroke, over 33 rows of
  // Chinese prose, is the difference between a search that feels instant and one that stutters on a slow phone.
  var haystack=rows.map(function(li){ return (li.textContent||'').toLowerCase(); });
  // The score and the original index travel with the row; re-sorting reads them instead of re-parsing.
  var meta=rows.map(function(li,i){
    return {node:li, imp:+(li.dataset.imp||0), fresh:li.dataset.fresh==='1', at:i,
            kind:li.dataset.kind||'', line:li.dataset.line||'', company:li.dataset.company||''};
  });

  function matches(i){
    var m=meta[i];
    if(mode==='important'&&m.imp<need)return false;
    if(mode==='new'&&!m.fresh)return false;
    if(kind&&m.kind!==kind)return false;
    if(line&&m.line!==line)return false;
    if(company&&m.company!==company)return false;
    if(query&&haystack[i].indexOf(query)===-1)return false;
    return true;
  }

  function paint(){
    var shown=0;
    for(var i=0;i<meta.length;i++){
      var keep=matches(i);
      meta[i].node.hidden=!keep;
      if(keep)shown++;
    }
    if(out)out.textContent=shown+' 条';
    for(var j=0;j<buttons.length;j++){
      buttons[j].setAttribute('aria-pressed',buttons[j].dataset.mode===mode?'true':'false');
    }
    // Say nothing when the box is empty and everything is showing; the count already says it.
    if(out&&query&&shown===0)out.textContent='没有匹配「'+query+'」的条目';
  }

  function reorder(){
    var sorted=meta.slice();
    if(order==='imp'){
      sorted.sort(function(a,b){ return (b.imp-a.imp)||(a.at-b.at); });
    }else{
      sorted.sort(function(a,b){ return a.at-b.at; });
    }
    // Move only what is out of place; a full re-append of 33 nodes would drop scroll position and focus.
    var frag=document.createDocumentFragment();
    for(var i=0;i<sorted.length;i++)frag.appendChild(sorted[i].node);
    list.appendChild(frag);
  }

  bar.addEventListener('click',function(e){
    var b=e.target.closest?e.target.closest('button[data-mode]'):null;
    if(!b)return;
    mode=b.dataset.mode;
    paint();
    try{
      var u=new URL(location.href);
      if(mode==='all')u.searchParams.delete('only');else u.searchParams.set('only',mode);
      history.replaceState(null,'',u);
    }catch(err){}
  });

  if(tools){
    tools.hidden=false;
    if(input){
      input.addEventListener('input',function(){
        // One row of Chinese input is ~10ms on the cached haystack; a full re-render would be 16ms per keystroke.
        query=(input.value||'').trim().toLowerCase();
        paint();
      });
    }
    if(sortSel){
      sortSel.addEventListener('change',function(){
        order=sortSel.value;
        reorder();
        paint();
      });
    }
    if(kindSel){ kindSel.addEventListener('change',function(){ kind=kindSel.value; paint(); }); }
    if(lineSel){ lineSel.addEventListener('change',function(){ line=lineSel.value; paint(); }); }
    if(companySel){ companySel.addEventListener('change',function(){ company=companySel.value; paint(); }); }
  }
})();
"""


def _score(item: Mapping[str, Any]) -> int:
    """The model's 1-5 importance, or **0** when the value is not a number.

    **Round 549 — this was a page-killing boundary, not a theoretical one.**

    Measured against the real renderer: a payload whose `importance` was the string 「高」 instead of `3` raised

        ValueError: invalid literal for int() with base 10: '高'

    from `_item`, which is called once per row, so **one bad row took the whole `/daily/<date>` page to a 500** — and
    the brief file was already written, so every reader on that day saw nothing. There were **12** call sites spelling
    `int(item.get("importance") or 0)` and all twelve had the same hole.

    The model is asked for 1-5 and normally returns it. 「Normally」 is not a contract, and a value coming back from a
    language model is untrusted input exactly like a filename is. Anything that is not a whole number scores 0, which
    sorts last and counts as not-important — the same place an unparseable score would have gone.
    """
    raw = item.get("importance")
    if isinstance(raw, bool):
        # `bool` is an `int` in Python and `True` would silently score 1.
        return 0
    if isinstance(raw, int):
        return max(0, min(5, raw))
    try:
        return max(0, min(5, int(str(raw).strip())))
    except (TypeError, ValueError):
        return 0


def _count(value: Any, fallback: int = 0) -> int:
    """A count from the brief file as an int, or `fallback` when it is not one.

    Round 550b. **This one was mine, one round old.** `_filter_bar(... total=int(counts.get("items") or len(items)))`
    raised `ValueError: invalid literal for int() with base 10: '三十三'` — a `counts` block whose number is a word.
    `n()` next to it already tolerated that, which is why the header rendered and only the round-547 selector broke;
    the two were reading the same value through different guards.

    Every count on this page comes from the same file, so every one of them goes through this.
    """
    if isinstance(value, bool):
        return fallback
    if isinstance(value, float):
        # A count of 3.7 is not a count. Truncating it would print 「3 条」 beside a list of four rows, which is the
        # inconsistency this function exists to prevent; the caller's fallback is the honest answer.
        return int(value) if value.is_integer() else fallback
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def _editor_notes(*blocks: str, headline: str = "", warning: str = "") -> str:
    """The prose about the page, folded so the reader meets the intelligence first.

    **Round 546 — measured on a real phone, not in a test.**

    Driven through Chrome at 390x844 against `https://medradar.icu/daily/2026-12-09`:

        first news item top     1007 px      the reader scrolled 1.2 screens before any news
        prose above the list     677 px      verdict 218 · lede 96 · gap 247 · method 116
        page height           18,375 px      21.8 screens

    Every one of those paragraphs is worth keeping — the counts, the coverage gaps, how the model was used. None of them
    is what a reader came for, and on a phone they pushed the first item past the fold entirely. So the prose moves
    into one disclosure that states what is inside and opens in place. **Nothing is deleted**; the words are the same
    words, one click away.

    Two things stay outside, because a reader has to be able to act on them without knowing to open a drawer:

    - `headline` — the day's counts, one line
    - `warning`  — a lane that has gone cold, a backfilled day, a filtered view

    Those are passed in already shortened by the caller. Everything else goes in.
    """
    inner = "".join(block for block in blocks if block)
    out = headline
    if warning:
        out += warning
    if inner.strip():
        out += ('<details class="editor-notes">'
                '<summary>编辑说明 · 这一天是怎么来的，哪里还空着</summary>'
                '<div class="editor-notes-body">' + inner + '</div>'
                '</details>')
    return out


def _daily_v3_hero(date: str, items: Sequence[Mapping[str, Any]], counts: Mapping[str, Any], *,
                   has_my_radar: bool = False) -> str:
    """Daily Intelligence 3.0 briefing cover (PHASE III round 46).

    The page already knows the day's verdict and counts, but they were spread across the editor notes, the
    headline, the filter bar and the list.  This renders ONE cover above them: verdict first, four comparable
    readings, three fastest ways into the day's fresh items, and the four intelligence layers as one-tap chips.
    It is additive and reads the same payload/score helpers as the list below, so no number has a second basis.
    """
    rows = list(items or [])
    total = _count(counts.get("items"), len(rows))
    fresh = [row for row in rows if not row.get("repeat_of")]
    important = [row for row in rows if _score(row) >= _IMPORTANT_AT]
    important_fresh = [row for row in important if not row.get("repeat_of")]
    repeats = [row for row in rows if row.get("repeat_of")]
    if not rows:
        verdict = "这一天没有采到条目"
        sub = "空的原因是下方采集状态里的失败记录，不是行业没有事情发生。"
    elif not fresh:
        verdict = "今天没有新事"
        sub = (f"今天 {n(total)} 条都是往期已经报过的；每条在下方标了首次出现的日期，顺序是类别优先，不是新闻先后。")
    elif important_fresh:
        overlap = len(important) - len(important_fresh)
        verdict = f"今天有 {n(len(important_fresh))} 条重要新事"
        sub = (f"全天采集 {n(total)} 条；{n(_IMPORTANT_AT)} 分及以上的重要变化 {n(len(important))} 条"
               + (f"，其中 {n(overlap)} 条是往期也报过的" if overlap else "") + "。")
    elif not important:
        verdict = "今天以常规更新为主"
        sub = f"新收 {n(len(fresh))} 条都未达到 {n(_IMPORTANT_AT)} 分重要线；全量条目与出处见下方清单。"
    else:
        verdict = "今天没有重要的新事"
        sub = (f"全天 {n(total)} 条里，重要变化 {n(len(important))} 条均已在往期出现；"
               f"新收的 {n(len(fresh))} 条都不在重要档。")
    try:
        weekday = _WEEKDAY[dt.date.fromisoformat(date).weekday()]
    except ValueError:
        weekday = ""
    date_line = esc(date) + (f" · {weekday}" if weekday else "")
    chips = [("/event-library", "完整事件库"), ("/event-library/trace", "编号追踪")]
    if has_my_radar:
        chips.append(("#my-radar-root", "我的雷达"))
    chips += [("/daily/window?days=7", "近 7 天"), ("/daily/window?days=30", "近 30 天")]
    chip_html = "".join(f'<a class="dv3-chip" href="{href}">{esc(label)}</a>' for href, label in chips)
    kpis = (
        (total, "全天采集", ""),
        (len(fresh), "其中新收", ""),
        (len(important), f"重要（≥{_IMPORTANT_AT} 分）", " dv3-hot" if important else ""),
        (len(repeats), "其中往期", ""),
    )
    kpi_html = "".join(
        f'<div class="dv3-kpi{cls}"><b>{n(value)}</b><span>{esc(label)}</span></div>' for value, label, cls in kpis)
    # Fastest way in: fresh rows, highest score first; ties keep the list's category order, then oldest publish date.
    ranked = sorted(fresh, key=lambda row: (-_score(row), KIND_ORDER.get(str(row.get("kind") or row.get("event_type") or ""), 50),
                                             str(row.get("published_raw") or row.get("event_date") or "")))
    focus_html = ""
    focus_rows: list[str] = []
    for rank, row in enumerate(ranked):
        title = str(row.get("title_zh") or row.get("title_cn") or row.get("title") or "").strip()
        if not title:
            continue
        kind = str(row.get("kind") or row.get("event_type") or "")
        kind_zh = KIND_LABEL.get(kind, kind)
        anchor = str(row.get("event_id") or "")[:10]
        # Long wire titles (FDA recall descriptions run past 150 characters): keep the cover to at most ~3 lines and
        # mark the cut with an ellipsis instead of stopping mid-word without one (seen in the 1440px Chrome check).
        title_short = title[:96].rstrip() + "…" if len(title) > 97 else title
        title_html = (f'<a href="#e{esc(anchor)}">{esc(title_short)}</a>' if anchor else f'<span>{esc(title_short)}</span>')
        focus_rows.append(
            f'<li><span class="dv3-focus-rank">{rank + 1}</span>'
            + (f'<span class="dv3-focus-kind">{esc(kind_zh)}</span>' if kind_zh else "")
            + title_html + f'<span class="dv3-focus-score">重要度 {_score(row)}/5</span></li>')
        if len(focus_rows) >= 3:
            break
    if focus_rows:
        focus_html = ('<div class="dv3-focus"><p class="dv3-focus-title">今日先看 · 新收条目按重要度</p>'
                      '<ol>' + "".join(focus_rows) + '</ol></div>')
    return ('<section class="dv3-hero" id="daily-v3" aria-label="每日情报 3.0 速览">'
            '<div class="dv3-top"><div>'
            '<p class="dv3-kicker">MEDRADAR DAILY · 3.0</p>'
            f'<p class="dv3-date">{date_line}</p>'
            f'<h2 class="dv3-verdict">{esc(verdict)}</h2>'
            f'<p class="dv3-sub">{esc(sub)}</p></div>'
            f'<nav class="dv3-chips" aria-label="情报层级入口">{chip_html}</nav></div>'
            f'<div class="dv3-kpis" role="group" aria-label="今日读数">{kpi_html}</div>'
            + focus_html + '</section>')


def page(date: str, payload: Mapping[str, Any] | None, *, dates: Sequence[str] = (), only: str = "",
         layout: Any = None, crumbs: Any = None, root: Path | None = None,
         today: str | None = None) -> str:
    """One day of the brief. A missing day is stated as missing."""
    from . import pages as _pages
    from . import my_radar

    layout = layout or _pages.layout
    crumbs = crumbs or _pages._crumbs

    # Round 451b. **Declared here, not inside `if items:`.** The count sentence that reports it is built on every
    # branch, so a brief with no items raised `UnboundLocalError: cannot access local variable 'hidden'` - measured
    # by the suite, on the one path (`payload` present, `items` empty) that a quiet day actually produces.
    #
    # Round 452c. `folded` had the same shape and the same failure; both are declared before any branch can skip them.
    hidden = 0
    folded: list[Mapping[str, Any]] = []
    # Round 454. Set on the branch that actually has items; the two sentences that describe the **day** read it, and
    # the row list describes the reader's **view**. Declared here for the same reason as the two above.
    _day_items: list[Mapping[str, Any]] = []

    if payload is None:
        body = (crumbs([("首页", "/"), ("每日情报", "/daily"), (date, "")])
                + f'<h1>每日情报 · {esc(date)}</h1>'
                + '<div class="gap"><b>这一天没有生成过简报。</b>'
                '文件不在盘上，所以这不是「那天没有值得报的事」，而是「我们没有在这一天采集过」。</div>'
                + '<p class="small muted"><a href="/daily">← 回到最新一天</a></p>')
        return layout(title=f"每日情报 {date} · MedRadar", body=body, active="daily")

    items = payload.get("items") or []
    counts = payload.get("counts") or {}
    # Round 599b. **`shown` was only bound inside `if items:`, and `_filter_bar` reads it outside.**
    #
    # Measured the moment `data-total` started using `len(shown)`: a brief with no items raised
    # `UnboundLocalError: cannot access local variable 'shown'`. `hidden` had the same shape before — a comment at
    # the call site records it — and was given a default for exactly this reason. An empty brief renders with
    # `total=0`, and `_DAILY_JS` already refuses to enable local filtering when `total` is zero.
    shown: list[Mapping[str, Any]] = []
    earlier = [d for d in dates if d < date]
    later = [d for d in dates if d > date]
    nav = []
    if later:
        nav.append(f'<a href="/daily/{esc(later[-1])}">← 后一天 {esc(later[-1])}</a>')
    nav.append('<a href="/daily">最新</a>')
    if earlier:
        nav.append(f'<a href="/daily/{esc(earlier[0])}">前一天 {esc(earlier[0])} →</a>')
    # PHASE II (2026-12-23): explicit 近 7 天 / 近 30 天 links (the archive is only as good as its door).
    _upto = [d for d in dates if d <= date]
    _r7 = list(reversed(_upto[:7]))
    _r30 = list(reversed(_upto[:30]))
    _range_nav = ('<p class="small muted"><a href="/daily/window?days=7"><b>近 7 天聚合</b></a> · <a href="/daily/window?days=30"><b>近 30 天聚合</b></a> · <a href="/event-library"><b>完整事件库</b></a> · <a href="/event-library/trace">按编号追踪</a><br>近 7 天：'
                  + " ".join(f'<a href="/daily/{esc(d)}">{esc(d[5:])}</a>' for d in _r7)
                  + ' · 近 30 天：'
                  + " ".join(f'<a href="/daily/{esc(d)}">{esc(d[5:])}</a>' for d in _r30) + '</p>')

    if items:
        # Round 380. A row the model itself said carries no content is not a row a reader needs to scroll past,
        # one at a time. They are collected into a single sentence that names them and says why - the fact that a
        # device company filed something material is kept, the four identical 「重大事项」 rows are not.
        # Round 451. **A reader with ten minutes sometimes wants only the ten minutes' worth.**
        #
        # Measured 2026-12-08: this brief held 35 items of which **2** reached 4/5, at positions 1 and 23. The page
        # says so at the top, but acting on it still means scrolling past everything else. `?only=important` is the
        # same list with the rest removed - no reordering, no new judgement - and the page states how many were
        # hidden, so a reader can tell a quiet day from a filtered one.
        _day_items = list(items)
        _folded_note = ""
        if only == "important" and items:
            # Round 452. **A filtered page wants today's important items, not today's plus yesterday's.**
            #
            # Measured 2026-12-08: the filter kept **4** rows at 4/5, and **2 of them were repeats** -
            # 「Boston Scientific wins FDA approval for IVL catheter」 was 4/5 on 12-06, 12-07 *and* 12-08, and
            # 「Abbott, Dexcom face narrower than expected Medicare coverage」 likewise. A reader who asks for only
            # the important things would get half a page of yesterday's.
            #
            # So the repeats are folded into one sentence, the way hollow rows already are: the fact that they were
            # important is kept, the four rows are not.
            kept = [item for item in items if _score(item) >= _IMPORTANT_AT]
            fresh = [item for item in kept if not item.get("repeat_of")]
            folded = [item for item in kept if item.get("repeat_of")]
            if fresh:
                # Round 452b. **The folded rows are counted once, not twice.** `len(items) - len(fresh)` counts them
                # as hidden, and the folded sentence then names them again - a reader adding the two numbers got
                # **6** items accounted for out of a page that had only removed 4.
                hidden = len(items) - len(fresh) - len(folded)
                items = fresh
            elif folded:
                # Round 537. **When every important item is a repeat, `only=important` filtered nothing.**
                #
                # Measured 2026-12-09: `?only=important` returned **33 rows** — the unfiltered page — because the branch
                # above only reassigned `items` inside `if fresh:`, and today's two 4/5 items are both repeats, so
                # `fresh` was empty and the assignment never ran. A reader who asked for the important ones got the
                # whole day, which is the opposite of the request and silent about it.
                #
                # The folded rows ARE the answer to that question: they are what cleared the threshold. Keeping them
                # (and dropping the rest) is the same arithmetic, one branch over.
                hidden = len(items) - len(folded)
                items = folded
        elif only == "new" and items:
            # Round 503. **The count 「只有 2 条是新的」 was not reachable.**
            #
            # Measured 2026-12-09: the brief carried 35 rows of which **33 were repeats**, and rendered **25 screens** —
            # nine minutes of scrolling to reach two new items. `?only=important` existed and gave **3 screens**, but it
            # answers a different question (what mattered, not what is new), and nothing on the page offered it beside
            # the number. Founder rule 8: 「没有新情报的日子，允许内容很少的简报；可信度永远高于数量」.
            #
            # So `?only=new` keeps exactly the rows the repeat line already counts, and states how many it folded with
            # the same arithmetic the important filter uses - no reordering, no new judgement.
            fresh = [item for item in items if not item.get("repeat_of")]
            if fresh:
                folded_new = len(items) - len(fresh)
                items = fresh
                _folded_note = (f'<p class="small muted">今天 <b>{len(fresh)}</b> 条是新的，'
                                f'另外 <b>{folded_new}</b> 条是往期已经报过的，在这里折叠了。'
                                f'<a href="/daily/{esc(date)}">看全部 {len(fresh) + folded_new} 条</a></p>')
            else:
                _folded_note = ('<p class="small muted">今天没有新条目——'
                                f'<a href="/daily/{esc(date)}">这一天的全部内容都是往期</a>。</p>')
        # Round 587. **「重要」 and 「昨天」 are two different questions, and the order answered neither.**
        #
        # Measured 2026-12-09 on `?only=important`: six rows cleared the 4-point bar, and one of them was an MHRA
        # notice published **six days** earlier, another an FDA recall from **five days** earlier — sitting at
        # positions 3 and 4, above two rows from the day itself. The page knew: each of those two carried 「这条不是
        # 2026-12-09 的——它发布于 6 天前」. Saying it while ordering it first is the same mistake as the round-576
        # block that said 「排在前面几条之后」 above the list.
        #
        # The criterion is 「昨天…发生了哪些重要变化」. A source that first reaches us five days late is real news and
        # must stay — but it is not what happened yesterday, and `repeat_of` cannot separate the two kinds: both
        # rows are new to us.
        #
        # So the order gets a second key. Rows from the brief's own day and the day before keep the founder's
        # KIND_ORDER untouched; rows older than that follow, in their own unchanged order. An unparseable date stays
        # with the recent ones on purpose — not knowing when something happened is not evidence that it happened
        # long ago.
        #
        # **Round 587b: the first version used `age <= 0` and moved nothing.** With the brief dated 2026-12-09, all
        # six rows measured ages 5, 5, 6, 5, 5 and **1** — not one was zero, so every row took the `False` branch
        # and the two lists came out in the same order. The page looked unchanged and the sort was a no-op. The
        # criterion says 「昨天」, not 「今天」: a brief generated this morning covers the last day, so age 1 is
        # inside it and age 5 is not.
        def _recent(item: Mapping[str, Any]) -> bool:
            age = _age_days(str(item.get("published_raw") or ""), date)
            return age is None or age <= 1

        _visible = [item for item in items if not _is_hollow(item)]
        shown = ([item for item in _visible if _recent(item)]
                 + [item for item in _visible if not _recent(item)])
        hollow = [item for item in items if _is_hollow(item)]
        _history = _recent_history(date, root)
        # Round 470. One archive reading per company per page, not per row.
        _shown_duns: set[str] = set()
        #: Round 571. Product-code descriptions are a dictionary lookup; the second row naming a code says 同上.
        _shown_codes: set[str] = set()
        listing = (_folded_note + '<ol class="daily-list" id="daily-list">'
                   + "".join(_item(i, date, _history, _shown_duns, _shown_codes) for i in shown) + '</ol>')
        if hollow:
            names = "、".join(
                str((item.get("entity_name") or item.get("title") or "")).split(" 提交")[0][:28]
                for item in hollow[:8])
            more = f"等 {len(hollow)} 家" if len(hollow) > 8 else f"{len(hollow)} 家"
            listing += (
                f'<div class="gap"><b>另外 {more}器械公司提交了 8-K，但只公告了「重大事项」。</b>'
                f'SEC 的提要里没有正文，所以这些条目<b>没有可判断的内容</b>——'
                f'不是它们不重要，是我们现在还读不到它们说了什么。'
                f'<br>{esc(names)}。'
                f'<br>要跟进就点原文；它们没有排进上面的列表，因为一行「重大事项」占的位置，'
                f'读者读不到任何东西。</div>')
        # Round 452. The repeats that were also important, folded the same way and named so the count adds up.
        if folded:
            # Round 586. **「可以按标题搜到」 asked the reader to search, and the criterion forbids searching.**
            #
            # Measured 2026-12-09 on `?only=important`: six rows, all 监管变化, and below them 「另有 3 条往期报过的也
            # 标了 4 分及以上…要看原文可以按标题搜到」 followed by three bare titles. The founder's sentence is
            # 「不进行任何搜索」, and the page already knows where each of those three first ran: `repeat_of` holds
            # the date and the dated page anchors every row with `e{event_id[:10]}`.
            #
            # So each title becomes a link to the day it first appeared, and the sentence says what the link does
            # instead of naming a search the reader has to perform.
            _folded_links: list[str] = []
            for _f in folded[:6]:
                _day = str(_f.get("repeat_of") or "")
                _title = str(_f.get("title") or "")[:44]
                _anchor = str(_f.get("event_id") or "")[:10]
                if _day:
                    # Built into a variable first, not inline in the f-string: tools/link_audit.py reads this file
                    # as text and would register `/daily/{esc(_day)}` as a literal route.
                    _href = "/daily/" + esc(_day) + ("#e" + esc(_anchor) if _anchor else "")
                    _folded_links.append(f'<a href="{_href}">{esc(_title)}</a>')
                else:
                    _folded_links.append(esc(_title))
            names = "；".join(_folded_links)
            listing += (f'<div class="gap"><b>另有 {len(folded)} 条往期报过的也标了 '
                        f'{_IMPORTANT_AT} 分及以上。</b>它们不是今天新发生的，所以没有占上面的位置；'
                        f'点标题进它首次出现的那一天。<br>{names}。</div>')
    else:
        listing = ('<div class="gap"><b>这一天没有采到条目。</b>'
                   '四个源都试过了，结果是上面那张表——空的原因是表里写的那个，不是「行业没事发生」。</div>')

    # Round 546. **The prose was 677px of a 844px phone screen, and the first item started at 1007px.**
    #
    # Split into what a reader must see to act (one line of counts, one line per warning) and what explains the page.
    # The explanation is not deleted and not paraphrased — same words, inside one disclosure. Founder rules 5 and 8 are
    # about the page *saying* the limits, not about saying them before the news.
    _cold = cold_lane_notes(payload, date)
    # Round 704. **`53 条 · 8 条重要 · 46 条往期` — and 8 + 46 is 54.**
    #
    # Measured 2026-12-10 on `/daily`: the three numbers sit in one line with `·` between them, so a reader adds
    # them. They do not sum: 「重要」 counts rows scoring ≥ 4 and 「往期」 counts rows that appeared in an earlier
    # brief — **a row can be both**, and that day 7 of the 8 important ones were repeats. The line was not wrong;
    # it was unaddable, and a reader who adds it concludes the page lost a row.
    #
    # Two numbers need to say they overlap. One clause does it:
    _important_n = sum(1 for _i in items if _score(_i) >= _IMPORTANT_AT)
    _repeat_n = sum(1 for _i in items if _i.get("repeat_of"))
    _both_n = sum(1 for _i in items if _score(_i) >= _IMPORTANT_AT and _i.get("repeat_of"))
    _count_line = (
        '<p class="dayline">'
        f'<b>{n(counts.get("items"))}</b> 条 · '
        f'<b>{n(_important_n)}</b> 条重要 · '
        f'<b>{n(_repeat_n)}</b> 条往期 · '
        f'<b>{n(len(payload.get("sources") or []))}</b> 路来源'
        # The overlap, stated only when it exists — on a day with no repeats the clause is noise.
        + (f'<span class="small muted">（重要与往期<b>有 {n(_both_n)} 条重叠</b>——'
           '既在今天这一页，也在往期报过；两个数不能相加）</span>'
           if _both_n else '')
        + (f' · 你正在只看重要变化，其余 <b>{n(hidden)}</b> 条已隐藏'
           f'（<a href="/daily/{esc(date)}">看全部</a>）' if hidden else '')
        + '</p>')
    # Round 565. **The page's most useful judgement was inside the fold.**
    #
    # Measured on the 2026-12-09 page as a reader: opening `/daily` and scanning, the first thing I need is whether
    # anything mattered today. The page knows — and said it only in the collapsed 编辑说明:
    #
    #     「4 条标了 4 分及以上，但都是往期已经报过的，今天没有新的」
    #
    # which is the answer to the founder's criterion for that morning. A ten-minute reader does not open a disclosure
    # called 「这一天是怎么来的，哪里还空着」 to find out whether today mattered.
    #
    # The line splits the two kinds of prose the fold holds. Method — how the brief was collected, what the sources
    # cannot see, when it was generated — belongs inside; round 546 was right about that. The **verdict** does not.
    #
    # Round 565b. **The first condition was wrong and the live page said so.**
    #
    # I read that sentence as "every row is a repeat" and keyed the line on `fresh_n == 0`. The page reported 33 rows
    # with 18 repeats, so 15 *were* new — just not important. The sentence is scoped to 重要变化, and so is the
    # reader's question: a routine clearance published this morning does not mean the day had news. The condition is
    # now the one the sentence states: no row at or above `_IMPORTANT_AT` that is also fresh.
    _imp_n = sum(1 for _i in items if _score(_i) >= _IMPORTANT_AT)
    _imp_fresh = sum(1 for _i in items
                     if _score(_i) >= _IMPORTANT_AT and not _i.get("repeat_of"))
    _fresh_n = sum(1 for _i in items if not _i.get("repeat_of"))
    _quiet_line = ""
    if not items:
        _quiet_line = ""
    elif _fresh_n == 0:
        # Nothing new at all. The stronger statement, and it subsumes "nothing important is new".
        _quiet_line = (
            f'<p class="quietline"><b>今天没有新事</b>——{n(len(items))} 条都是往期已经报过的，'
            '每条标了首次出现的日期。顺序是类别优先，不是新闻先后。</p>')
    elif _imp_n == 0:
        # Something arrived, none of it scored above the threshold. Saying so stops the reader hunting for a
        # signal the model never gave.
        #
        # Round 565c: 「另有」 rather than 「其余」. The filter bar uses 「其余 N 条已隐藏」 for a different fact — rows
        # this view removed — and one word serving two meanings is what a reader (and a test) cannot tell apart.
        _quiet_line = (
            f'<p class="quietline"><b>今天没有标到 {n(_IMPORTANT_AT)} 分及以上的事</b>——'
            f'{n(_fresh_n)} 条新收的都在低档，另有 {n(len(items) - _fresh_n)} 条是往期。'
            '下面按类别排，不是按新闻先后。</p>')
    elif _imp_fresh == 0:
        # Round 565b: the case the 2026-12-09 page is actually in — important rows exist, none of them is new.
        _quiet_line = (
            f'<p class="quietline"><b>今天没有重要的新事</b>——{n(len(items))} 条里 '
            f'{n(_imp_n)} 条标了 {n(_IMPORTANT_AT)} 分及以上，但都是往期报过的；'
            f'{n(_fresh_n)} 条今天新收的，都不在重要档。'
            '下面按类别排，不是按新闻先后。</p>')
    # Round 646. **When the day is quiet, say what is worth reading anyway.**
    #
    # Measured 2026-12-10 on `/daily`: the first two blocks a reader sees are
    #
    #     今天没有重要的新事——53 条里 8 条标了 4 分及以上，但都是往期报过的
    #     ⚠ 3 路最近没有新数据…请按天数打折读
    #
    # Both true, both negative, and together they say 「go away」 — while the same page holds
    # `Medtronic leads $38M investment in heart failure startup Berlin Heals`, a real industry signal.
    # A director with ten minutes reads the first two lines, concludes there is nothing, and closes the tab.
    #
    # So after the honest explanation, name the single highest-scoring row on the page and why it scored. It is
    # already in `items`; this only stops hiding it behind a category sort.
    # Only on a quiet day (the explanation above exists), and among **fresh** rows: the highest score on the
    # page belongs to a repeat when the day is quiet, and naming a row the reader already saw last week is not
    # what this line is for. Measured 2026-12-10: max(items) returned a 4/5 repeat, so a score < 4 guard
    # never fired.
    # Round 690. **One row was not enough on a day with three of them.**
    #
    # Measured 2026-12-10 in `/srv/medradar/data/radar/daily/2026-12-10.json`: 53 items, 7 fresh, and the fresh
    # rows sorted to **three distinct 3-point signals** —
    #
    #     3 · merger      Medtronic leads $38M investment in heart failure startup Berlin Heals
    #     3 · regulatory  MHRA: do not use heated or frozen tummy belts for baby colic
    #     3 · regulatory  States are writing their own playbook as federal health AI rules remain murky
    #
    # The page named exactly one of them. A director with ten minutes read 「今天最值得读的一条」, and the other
    # two — an MHRA safety notice and a US state-level regulatory shift — stayed buried under the category sort
    # further down. The line exists to stop a quiet day looking empty; one row does that for the day, not for
    # the reader.
    #
    # Three, not all seven: the low-scoring fresh rows are routine 8-K filings (`NEPHROS INC 提交 8-K`) and
    # naming them beside a $38 M investment would flatten the difference in importance the scores exist to draw.
    _TOP_SIGNALS = 3
    _best: list[dict[str, Any]] = []
    if items and _quiet_line and _imp_fresh == 0:
        _fresh_rows = [_i for _i in items if not _i.get("repeat_of")] or list(items)
        _ranked = sorted(_fresh_rows, key=lambda _i: (-_score(_i),
                                                     str(_i.get("published_raw") or _i.get("event_date") or "")))
        # Only rows that tie the day's best score. A 2-point row does not belong under a heading that calls it
        # the most worth reading.
        if _ranked:
            _top_score = _score(_ranked[0])
            _best = [row for row in _ranked if _score(row) >= _top_score][:_TOP_SIGNALS]
    if _best:
        # The daily item's fields are 	itle (English) and 	itle_zh when the editor supplied one; there
        # is no headline key on this structure.
        _rendered = []
        for _row in _best:
            _headline = str(_row.get("title") or "").strip()
            if not _headline:
                continue
            _zh = str(_row.get("title_zh") or _row.get("title_cn") or "").strip()
            _kind = str(_row.get("kind") or _row.get("event_type") or "").strip()
            # 2026-12-14：列表行早就用 KIND_LABEL 显示中文类别，这一行却印了原始英文（「· regulatory」）。
            # 同一页两处同一件事用两种语言 —— 中文页面上突然冒出英文词，读者以为是数据字段。
            _kind_zh = KIND_LABEL.get(_kind, _kind)
            # 2026-12-14 第 46 轮：这一行此前是纯文字，点不了 —— 读者读完「最值得读」还得在下面找同一条。
            # 有 url 就把标题做成原文链接（safe_href 挡 javascript: 这类 scheme，和别处的行一致）。
            _href = safe_href(_row.get("url") or _row.get("source_url") or "")
            _title_html = (f'<a href="{_href}" rel="noopener nofollow">{esc(_headline[:160])}</a>'
                           if _href and _href != "#" else esc(_headline[:160]))
            _rendered.append(
                f'{" · " + esc(_kind_zh) if _kind_zh else ""}<br>'
                f'<b>{_title_html}</b>'
                + (f'<br><span class="muted small">{esc(_zh[:120])}</span>' if _zh else ""))
        if _rendered:
            _score_top = _score(_best[0])
            _heading = ("今天最值得读的一条" if len(_rendered) == 1
                        else f"今天最值得读的 {n(len(_rendered))} 条")
            _quiet_line += (
                f'<p class="leadline"><b>{_heading}（{n(_score_top)} 分）</b>'
                + "<hr>".join(_rendered)
                + '</p>')
    # Round 547. The selector sits with the counts, above the list, and is answered by the browser.
    #
    # Round 599. **`data-total` said 53 while the list held 51 rows, and the script's own guard then disabled
    # search and sort permanently.**
    #
    # Measured 2026-12-10 01:37 on `/daily/2026-12-09`:
    #
    #     data-total="53"   liCount: 51   toolsHidden: true   scriptLen: 3322
    #
    # `_DAILY_JS` opens with `if(!total||rows.length<total)return;` — the guard exists so a locally-filtered page
    # cannot answer from a partial list. It is right about `?only=` (the server really did drop rows). It is wrong
    # about the two **hollow** rows: they were never `<li>`s in this list, they are named in the sentence below it,
    # so `rows.length` stops at 51 for a full-day page and the guard fired on every load. The consequence was not
    # cosmetic — 「按重要度」 never appeared, which is the one control that surfaces the six 4-5/5 rows sitting at
    # positions 14-19, five and a half screens down.
    #
    # `total` is now the number of rows actually rendered. The guard keeps its meaning: with `?only=important`
    # `hidden` is non-zero and the bar does not offer local filtering over a truncated list.
    _filter_line = _filter_bar(items, total=len(shown) if only in ("", "all") else _count(counts.get("items"), len(items)),
                               hidden=hidden, only=only, date=date)
    _warn_line = ''
    if _cold:
        # Round 596. **「已停更」 reads as our fault, and for every lane in this list it is not.**
        #
        # Measured 2026-12-10 00:41 on production:
        #
        #     ⚠ 3 路已停更：FDA 清关 自 2026-11-30 起 9 天 · 加拿大卫生部 自 2026-12-03 起 6 天 ·
        #       FDA 召回 自 2026-12-04 起 5 天　内容仍在下文，请按天数打折读。
        #
        # Checked against `source_state`: openfda_recall was checked at 2026-12-09T16:42:36 and succeeded, with
        # `consecutive_failures = 0`. Health Canada and openfda_510k the same. These lanes are not stopped - they
        # ran, and the publisher had nothing new. `cold_lane_notes` already separates a failed lane (「今天没采到」,
        # with the reason) from a cold one; only this heading merged the two back together.
        #
        # 「已停更」 says the collection stopped. `源没有新发布` says what happened. A reader deciding whether to trust
        # the numbers below needed that distinction and was being handed the wrong half of it.
        _failed_notes = [note for note in _cold if "今天没采到" in note]
        _cold_only = [note for note in _cold if note not in _failed_notes]
        _warn_parts = []
        if _failed_notes:
            _warn_parts.append('<p class="alertline">⚠ <b>' + n(len(_failed_notes)) + ' 路</b>今天没采到'
                               '（采集/读取失败，不等于该来源没有新发布）：'
                               + " · ".join(_failed_notes) + '</p>')
        if _cold_only:
            _warn_parts.append('<p class="alertline">⚠ <b>' + n(len(_cold_only)) + ' 路</b>最近没有新数据'
                               '（采集成功，源没有新发布，不是采集停了）：'
                               + " · ".join(_cold_only) + '　内容仍在下文，请按天数打折读。</p>')
        _warn_line = "".join(_warn_parts)
    _scope_note = ""
    _mr_payload = None
    if only in ("", "all") and shown:
        _mr_payload = my_radar.build_payload(
            date=date, shown=shown, day_total=_count(counts.get("items"), len(items)),
            visible_total=len(shown), only=only, dates=dates, generated_at=payload.get("generated_at"))
        _scope_note = my_radar.scope_note(_mr_payload["day_total"], _mr_payload["visible_total"])
    _notes = _editor_notes(
        _quiet_line,
        f'<p class="verdict">这一天我们采到 <b>{n(counts.get("items"))}</b> 条，'
        + f'其中 <b>{n(counts.get("linked_to_register"))}</b> 条能挂到已建档的企业上'
        + (f'，<b>{n(counts.get("repeats"))}</b> 条是往期已经报过的（排在后面并标注首次日期）'
           if counts.get("repeats") else '')
        + (f'。<b>你正在只看重要变化</b>，其余 <b>{n(hidden)}</b> 条已隐藏'
           f'（<a href="/daily/{esc(date)}">看全部</a>）'
           if hidden else '')
        + _important_note(items, folded=len(folded), date=date)
        + '。不需要搜索，从上往下读就是这一天的行业动态。</p>',
        _quiet_note(items, date, _cold),
        _company_cluster_note(_day_items),
        _cold_lanes(payload, date),
        # Round 518. **The removal in round 508 was incomplete, and it would have healed itself back tomorrow.**
        #
        # Round 508 took `_voices_block` out of `_coverage_note`, where the block was first noticed, and out of the nav.
        # The second, separate call site in `page()` was left in place. Measured 2026-12-09 at 03:44 it read as done:
        # the live `/daily/2026-12-09` showed 「行业里的声音」 **0 times**. It looked that way for one reason only —
        # `_voices_block('2026-12-09')` returned **0 characters**, because the 05:10 voices timer had not run yet and
        # the file did not exist.
        #
        # So at 05:10 every morning the collector would write the file and the block the founder had removed would
        # reappear on the reader's page, with no code change to blame. The function is kept (it documents what the lane
        # was and the `/voices` route still answers) but nothing on the reader's path calls it.
        _coverage_note(payload),
        _scope_note,
        f'<p class="small muted">生成于 {esc(payload.get("generated_at"))}。'
        + esc(payload.get("method") or "") + '</p>',
        headline=_count_line,
        warning=_warn_line,
    )

    # Round 548. **One page, two column widths, and the reader sees the join.**
    #
    # Measured in Chrome at 1440x900 on the live page:
    #
    #   h1 / .daily-filter / #daily-list / li    996 px      (the 1040px wrap, minus padding)
    #   .dayline / .alertline                    559 px      (`.small.muted{max-width:var(--measure)}`)
    #   every prose paragraph inside a row       559 px
    #
    # 559px is the right *reading* measure — about 37 Chinese characters at 15px. What was wrong is that the headline,
    # the selector and the list ran the full 996px while every sentence under them stopped at 559, so the page had a
    # ragged right edge with **437px of dead space** beside the text it belonged to, and the news rows were 78% wider
    # than the words in them.
    #
    # The reading column is now one width and centred; the two cards below it (collection status, coverage) keep the
    # full wrap because they are tables and a table at 559px is a table that scrolls sideways.
    _mr_html = ""
    if only in ("", "all") and shown and _mr_payload is not None:
        _mr_html = my_radar.render_root(date, _mr_payload)
    elif only not in ("", "all"):
        _mr_html = f'<p class="small muted"><a href="/daily/{esc(date)}">回到完整日报使用“我的雷达” →</a></p>'

    _reading = (
        crumbs([("首页", "/"), ("每日情报", "/daily"), (date, "")])
        + f'<h1>每日情报 · {esc(date)}</h1>'
        + _daily_v3_hero(date, _day_items, counts, has_my_radar=bool(_mr_html))
        + _notes
        + _mr_html
        + _filter_line
        # These two stay outside the disclosure: a backfilled day and a stale newest-file change what the reader is
        # looking at, and both are rare, so neither costs a line on a normal day.
        + _backfill_banner(payload)
        + (_staleness_banner(date, today) if (not dates or str(date) == str(dates[0])) else "")
        + '<p class="small muted">' + " · ".join(nav) + '</p>'
        + _range_nav
        + listing
    )
    body = (
        f'<div class="reading daily-v3">{_reading}</div>'
        + f'<div class="daily-v3-appendix">{_sources_block(payload, date)}{_coverage_block(root=root)}</div>'
        + '<p class="small muted"><a href="/intel">深度报道与并购分析 →</a></p>'
    )
    # Round 547. The only page that ships a script. `layout` emits nothing when `scripts` is empty, so every other
    # page on the site stays byte-identical to what it was before this round.
    return layout(title=f"每日情报 {date} · MedRadar", body=body, active="daily", scripts=_DAILY_JS + "\n" + (my_radar.SCRIPT if _mr_html and only in ("", "all") else ""))


def window_page(days: int = 7, *, root: Path | None = None, layout: Any = None, crumbs: Any = None) -> str:
    """近 7 天 / 近 30 天聚合视图（PHASE II）：合并区间内各日简报条目，按日期+重要性排列。"""
    from . import pages as _pages
    layout = layout or _pages.layout
    crumbs = crumbs or _pages._crumbs
    try:
        days = 30 if int(days) == 30 else 7
    except (TypeError, ValueError):
        days = 7
    dates = available_dates(root)[:days]
    label = "近 30 天" if days == 30 else "近 7 天"
    rows: list[tuple[str, Mapping[str, Any]]] = []
    for d in dates:
        payload = load(d, root)
        if not payload:
            continue
        for it in payload.get("items") or []:
            if isinstance(it, Mapping):
                rows.append((d, it))

    def _imp(item: Mapping[str, Any]) -> int:
        try:
            return int(item.get("importance") or 0)
        except (TypeError, ValueError):
            return 0

    rows.sort(key=lambda r: (r[0], _imp(r[1])), reverse=True)
    cards = []
    for d, it in rows[:300]:
        kind = str(it.get("kind") or "other")
        title = str(it.get("title") or "")
        url = str(it.get("url") or "")
        summary = str(it.get("summary") or "")[:140]
        tone = KIND_TONE.get(kind, "calm")
        link = (f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">原文 ↗</a>' if url.startswith("http") else "")
        cards.append(
            f'<li class="daily-item daily-{esc(tone)}"><p class="daily-kind">{esc(KIND_LABEL.get(kind, kind))} · {esc(d)}</p>'
            f'<h3><a href="/daily/{esc(d)}">{esc(title)}</a></h3>'
            + (f'<p class="small">{esc(summary)}</p>' if summary else "")
            + f'<p class="small muted">{esc(str(it.get("source") or ""))} · {link}</p></li>')
    span = f"{esc(dates[-1])} 至 {esc(dates[0])}" if dates else "—"
    body = (crumbs([("首页", "/"), ("每日情报", "/daily"), (label, "")])
            + f'<h1>每日情报 · {label}</h1>'
            + f'<p class="lede">最近 {len(dates)} 天（{span}）共 {len(rows)} 条，按日期与重要性排列；每条可回到当日简报或原文。</p>'
            + '<p class="small muted"><a href="/daily/window?days=7">近 7 天</a> · <a href="/daily/window?days=30">近 30 天</a> · <a href="/daily">回到最新日报</a></p>'
            + (('<ol class="daily-list">' + "".join(cards) + '</ol>') if cards else '<div class="gap">这个区间还没有简报。</div>'))
    return layout(title=f"每日情报 · {label} · MedRadar", body=body, active="daily")


def index(*, root: Path | None = None, layout: Any = None, crumbs: Any = None) -> str:
    """`/daily`: the newest brief, plus every date we hold."""
    dates = available_dates(root)
    if not dates:
        from . import pages as _pages

        layout = layout or _pages.layout
        crumbs = crumbs or _pages._crumbs
        body = (crumbs([("首页", "/"), ("每日情报", "")])
                + '<h1>每日情报</h1>'
                + '<div class="gap"><b>还没有任何一天的简报。</b>'
                '采集脚本还没有在这一台机器上跑过——所以这里是空的，不是「行业没有动态」。</div>'
                + '<p class="small muted">生成命令：<code>python tools/daily_collect.py</code></p>')
        return layout(title="每日情报 · MedRadar", body=body, active="daily")
    newest = dates[0]
    payload = load(newest, root)
    rendered = page(newest, payload, dates=dates, layout=layout, crumbs=crumbs, root=root)
    if len(dates) > 1:
        links = " · ".join(f'<a href="/daily/{esc(d)}">{esc(d)}</a>' for d in dates[:30])
        rendered = rendered.replace('</main>', f'<p class="small muted">历史：{links}</p></main>', 1)
    # Round 451. The entry point for the filter, beside the date list rather than inside the verdict - a reader who
    # wants it comes looking for a control, not a sentence.
    rendered = rendered.replace(
        '</main>',
        '<p class="small muted"><a href="/daily/' + esc(newest) + '?only=important">只看重要变化</a>'
        '（同一份简报，去掉其余条目；顶部会写明隐藏了多少条）</p></main>', 1)
    return rendered

def cold_lane_notes(payload: Mapping[str, Any], date: str) -> list[str]:
    """The lanes that have gone cold, formatted once. One rule, read by two sentences.

    Round 425 introduced this so `_quiet_note` could ask **whether the verdict it just printed could see them**;
    round 426 gave it the same formatting `_cold_lanes` uses, so the front page can carry one sentence instead of
    naming the same lane twice.

    Returns prose fragments, not labels: 「FDA 清关 自 2026-11-23 起 14 天」. The date is the publisher's own when
    there is one (`dataset_updated`), which is the sharper fact - openFDA says `meta.last_updated: 2026-11-23` while
    its newest decision is 2026-11-22.
    """
    notes = []
    failed = []
    for entry in payload.get("sources") or []:
        # Round 447. **A lane that FAILED is named here too, and ahead of the cold ones.**
        #
        # Measured 2026-12-08 by making one lane fail in a rendered payload: SEC 申报 ✗ HTTP 503 from sec.gov
        # appeared in the sources table two screens down, and the top of the page said nothing. A failed lane is
        # strictly worse than a cold one - a cold lane still delivered what its publisher had, a failed one delivered
        # nothing today - and the rule from round 421 is that a lane the reader cannot see must be named at the top.
        if not entry.get("ok"):
            key = str(entry.get("source") or "")
            label = SOURCE_LABEL.get(key) or key
            why = str(entry.get("error") or "没有跑成")[:60]
            failed.append(f'{esc(label)} <b>今天没采到</b>（{esc(why)}）')
            continue
        key = str(entry.get("source") or "")
        reference = str(entry.get("dataset_updated") or entry.get("newest") or "").strip()
        if not reference:
            continue
        age = _age_days(reference, date) if date else None
        if age is None or age <= stale_after(key):
            continue
        label = SOURCE_LABEL.get(key) or key
        notes.append(f'{esc(label)} 自 <b>{esc(reference[:10])}</b> 起 <b>{age} 天</b>')
    # Round 447. **Failures first, whatever order the payload lists them in** - they are the reason to distrust every
    # count that follows, and the sentence is read top-down.
    return failed + notes


def cold_lane_labels(payload: Mapping[str, Any], date: str) -> list[str]:
    """Just the names, for the code that needs to know *which* lanes rather than how old they are."""
    return [str(entry.get("source") or "") for entry in (payload.get("sources") or [])
            if entry.get("ok") and _lane_is_cold(entry, date)]


def _lane_is_cold(entry: Mapping[str, Any], date: str) -> bool:
    reference = str(entry.get("dataset_updated") or entry.get("newest") or "").strip()
    if not reference:
        return False
    age = _age_days(reference, date) if date else None
    return age is not None and age > stale_after(str(entry.get("source") or ""))


def _cold_lanes(payload: Mapping[str, Any], date: str) -> str:
    """Name the sources that have gone cold, at the top of the page rather than two screens down.

    Round 420. The paragraph above says 「四个源里最新的一条发布于 N 天前」, and that number is computed from the
    **items** - so it answers "how old is the newest thing we printed", not "is one of the five lanes stopped".
    Measured 2026-12-07: it read 「3 天前」 while the openFDA 510(k) feed had published nothing since 2026-11-22,
    fourteen days. A reader who stops after the first paragraph learned a reassuring number and missed the fact that
    a whole lane of the industry was invisible.

    So the lanes are named here, with their own age and their own threshold. A reader who reads one paragraph now
    knows which parts of the world this brief cannot see.
    """
    cold = cold_lane_notes(payload, date)

    failed = [e for e in (payload.get("sources") or []) if not e.get("ok")]
    if not cold and not failed:
        return ""

    parts = []
    if cold:
        parts.append('这一天的简报里有 <b>%d 路</b>已经不是当天的情报了：%s。'
                     '它们的内容仍在下文，但请按各自的天数打折读——'
                     '空着的那一块行业，不是没发生事，是我们这几周没看见。'
                     % (len(cold), " · ".join(cold)))
    if failed:
        parts.append('另有 <b>%d 路</b>这次没取到。' % len(failed))
    return '<p class="lede">' + " ".join(parts) + '</p>'


def _staleness_banner(newest: str, today: str | None = None) -> str:
    """Say how old the newest brief is, when it is not today's.

    The 07:00 timer is the only part of this pipeline with no human in it, and a failed run leaves no trace on the
    page: `/daily` would keep rendering yesterday's brief with yesterday's date, and a reader scanning for 「昨天发生了
    什么」 has no way to tell that the newest thing they can see is two days old. Measured 2026-12-06: nothing on the
    page compared its own date to the clock.

    States the **fact** and not a cause. The page cannot know why a run did not happen - a dead source, a stopped
    timer and a full disk all look the same from here - and guessing would be the thing this project keeps having to
    undo. It names the gap, the day the reader is in, and where to look.
    """
    current = today or dt.date.today().isoformat()
    if not newest or newest >= current:
        return ""
    try:
        gap = (dt.date.fromisoformat(current) - dt.date.fromisoformat(newest)).days
    except ValueError:
        gap = 0
    # Round 596b. **Before 04:30 this block named two causes, and neither of them had happened yet.**
    #
    # Measured 2026-12-10 00:52 on `/`, between the verdict line and the list:
    #
    #     最新一份不是今天的。盘上最新的是 2026-12-09（昨天），今天是 2026-12-10——2026-12-10 这一天的
    #     简报还没有生成。可能是采集失败，也可能是定时任务没有跑。页面上看不出是哪一种，所以这里只报事实…
    #
    # 115 px, saying what `_landing_freshness` had already said one element above it (「今天的简报 04:30 之后
    # 生成——现在是 00:52」). Two sentences about one fact, and the second one reintroduced a cause the first had
    # ruled out: at 00:52 neither a failed collection nor a missing timer can be true, because the timer is set
    # for 04:31.
    #
    # `/daily` carries no "today" of its own — its heading is the date — so this banner is about `/`, where the
    # verdict line already answers it. Returning nothing before the timer's hour removes 115 px from the first
    # screen and stops the page contradicting itself.
    if gap == 1 and dt.datetime.now().time() < dt.time(4, 30):
        return ""
    age = "今天" if gap == 0 else (f"<b>{gap}</b> 天前" if gap > 1 else "昨天")
    return (
        '<div class="gap"><b>最新一份不是今天的。</b>'
        f'盘上最新的是 <b>{esc(newest)}</b>（{age}），今天是 <b>{esc(current)}</b>——'
        f'{esc(current)} 这一天的简报还没有生成。'
        '<br>可能是采集失败，也可能是定时任务没有跑。页面上看不出是哪一种，'
        '所以这里只报事实：<b>你正在读的不是今天的简报</b>。</div>'
    )


def _backfill_banner(payload: Mapping[str, Any]) -> str:
    """A day whose label is not the day it ran is a backfill, and says **which of its rows are real history**.

    Founder rule: 历史补录必须明标，不许冒充实时发现. The first version of this banner said 「源不提供按历史日期回放」
    for all four sources. Measured 2026-12-06, one request each, that is true for two of them:

        ClinicalTrials  from 2026-11-01 -> 10 studies · from 2026-12-06 -> 0    date-aware
        openFDA 510(k)  newest 100 span 2026-11-13 .. 2026-11-22               date-filterable
        SEC 8-K         current listing only, no date parameter                 not
        MedTech Dive    one current feed                                        not

    So a backfilled day is **partly** history: the trials and clearances on it really happened around the run date,
    because those requests carry the date. The filings and news do not - they are whatever the source published when
    we asked. Overstating the gap is as wrong as hiding it.
    """
    if not payload.get("backfilled"):
        return ""
    run = str(payload.get("run_date") or "")
    aware = payload.get("date_aware_sources") or []
    snapshot = payload.get("snapshot_only_sources") or []
    label = SOURCE_LABEL_BY_KEY

    parts = ['<div class="gap"><b>这是补录，不是当天发布的日报。</b>']
    parts.append(
        f'这一次采集跑在 <b>{esc(run)}</b>，只是把文件名标成了这一天。')
    if aware:
        named = "、".join(label.get(k, k) for k in aware)
        parts.append(
            f'<br><b>{esc(named)}</b> 这两类是按日期检索的，所以它们那一天的行<b>是真的</b>——'
            f'试验按首次登记日、清关按决定日划定范围。')
    if snapshot:
        named = "、".join(label.get(k, k) for k in snapshot)
        parts.append(
            f'<br><b>{esc(named)}</b> 只发布当前窗口，没有日期参数，所以这两类是 '
            f'<b>{esc(run)}</b> 当天的快照，不是这一天发布的。')
    parts.append(
        '<br>这份补录<b>不写进去重索引</b>，因此不会让之后真正的运行把内容误标成往期。</div>')
    return "".join(parts)
