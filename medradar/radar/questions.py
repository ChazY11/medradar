"""The 17 questions a competitor analysis asks, answered on one screen.

Why this exists
---------------
`/device` grew section by section: clearances, failures, trials, patents, papers, gaps. Each section was written
when its data became available, and a reader who wanted to know "how complete is this page" had to scroll about
fourteen screens and count. Measured 2026-12-10 on `/device?query=K263827`: eleven h2 headings, five of them
numbered, plus 「哪些信息仍未知」 and 「无法回答的部分」 — accurate, and impossible to see at once.

This module answers a different question from any single section: **given this device, which of the questions an
engineer would ask have an answer here, which do not, and why.** It reads only objects the page already built;
it opens no query of its own.

The honest part
---------------
A row saying 「有」 must point at the section that holds it, and a row saying 「没有」 must say whether the blank is
our gap or the world's. Three states, not two:

* **有** — the section has content.
* **我们没取到** — the data exists publicly and our chain is broken (a clearance with no linked UDI row, a
  sponsor name never searched). The reader can wait for us.
* **公开资料里没有** — no public source carries this for any device (internal design, whether a patent is used in
  a product). The reader must look elsewhere.

Collapsing the last two into one 「没有」 is the defect this file exists to prevent: they lead a reader to opposite
next actions.
"""

from __future__ import annotations

from typing import Any


def _has(value: Any) -> bool:
    """True when a section actually produced something. A zero and a `None` are both empty here."""
    if value is None:
        return False
    if isinstance(value, (int, float)):
        return value > 0
    try:
        return len(value) > 0
    except TypeError:
        return bool(value)


def _clearance_text(timeline: Any) -> bool:
    """Whether any clearance carries a parsed summary section."""
    official = getattr(timeline, "official", None) or {}
    for _number, sections in (official or {}).items():
        if sections:
            return True
    return False


def question_rows(timeline: Any, failures: Any, trials: Any, patents: Any, papers: Any, lineage_state: str = "", lineage_note: str = "",
        decision_page: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """One row per question: what it is, where it is answered, and which kind of blank it is.

    Order follows the list the founder wrote, so a reader comparing the page against that list finds them in the
    same order. `where` is the section heading a reader can scroll to; an empty string means the page has no
    section for it.
    """
    clearances = getattr(timeline, "clearances", None) or {}
    specs = getattr(timeline, "specs", None) or {}
    materials = getattr(timeline, "materials", None) or {}
    areas = getattr(timeline, "areas", None) or {}

    # Round 685b. **`len()` on these values counts dictionary keys, not findings.**
    #
    # `timeline.specs[number]` and `timeline.materials[number]` are `to_dict()` payloads, not lists:
    #
    #     specs[number]     = {"count": N, "items": [...], "rejected_implausible": ...}
    #     materials[number] = {"mentions": [...], ...}
    #
    # So `len(v)` is 3 or 2 — the number of fields in the payload — and the first version of this file told a
    # reader that `K133006` had 「8 条」 parameters when the card above it said 32. Measured 2026-12-10 on
    # `/device?query=K133006`: the page printed both numbers and they disagreed, which is the worst outcome for
    # a table whose only job is to summarise the sections honestly.
    #
    # The page's own expression is the correct one (`sum(b.get("count"))`), so this mirrors it rather than
    # inventing a second convention.
    def _count_of(value: Any) -> int:
        if isinstance(value, dict):
            try:
                return int(value.get("count") or 0) or len(value.get("items") or [])
            except (TypeError, ValueError):
                return 0
        try:
            return len(value or [])
        except TypeError:
            return 0

    def _mentions_of(value: Any) -> int:
        if isinstance(value, dict):
            mentions = value.get("mentions")
            try:
                return len(mentions or [])
            except TypeError:
                return 0
        try:
            return len(value or [])
        except TypeError:
            return 0

    spec_count = sum(_count_of(v) for v in specs.values())
    unreadable_spec_count = sum(
        int(v.get("excluded_unreadable") or 0) for v in specs.values() if isinstance(v, dict))
    material_count = sum(_mentions_of(v) for v in materials.values())
    has_text = _clearance_text(timeline)
    decision_codes = {getattr(s, "decision_code", None) for s in clearances.values()}
    decision_codes.discard(None)
    has_predicate = any(getattr(s, "predicate", None) for s in clearances.values())

    failure_events = getattr(failures, "events", None)
    trial_count = int(getattr(trials, "trials", 0) or 0)
    patent_count = int(getattr(patents, "patents", 0) or 0)
    paper_count = int(getattr(papers, "papers", 0) or 0)
    # ENG-238 把 `PaperHistory.direct` 定为**标题级论文的列表**（有 PMID 与标题），
    # 而这里原先假定它是整数，于是生产 `/device?query=WATCHMAN` 直接 500：
    #   TypeError: int() argument must be a string ... not 'list'
    # 修法：列表取长度、整数原样用——**同一字段的两种历史形态都要能读**，
    # 因为下一个人不该知道它是哪一版改的。
    _direct_raw = getattr(papers, "direct", 0)
    direct_papers = (len(_direct_raw) if isinstance(_direct_raw, (list, tuple))
                     else int(_direct_raw or 0))

    rows: list[dict[str, Any]] = []

    def add(question: str, where: str, state: str, why: str = "") -> None:
        rows.append({"question": question, "where": where, "state": state, "why": why})

    # 1–2. Both live in the clearance summary text; the page has one section for them (§1).
    # Round 737. **The first question was answered 「我们没取到」 for filings whose PDF has no text layer, even
    # where the FDA decision page states the device name, applicant and product code.**
    #
    # Measured 2026-12-10: 1,123 corpus PDFs have no content stream; 11 of the 103 `no_text_layer` clearances do
    # have a decision page carrying identity facts (round 736). Those facts answer the question — 「这台器械是
    # 什么、谁做的」 — and the source is named so nobody thinks the parameters came with it.
    if decision_page:
        _name = str(decision_page.get("device_name") or "").strip()
        _code = str(decision_page.get("product_code") or "").strip()
        add("产品是什么、解决什么临床问题", "§1 FDA 决定页", "部分",
            f"批文 PDF 无文字层，但 FDA 决定页给出了器械名「{_name}」"
            + (f"、产品码 {_code}" if _code else "")
            + "——<b>只有身份信息，没有临床问题与参数</b>")
    else:
        add("产品是什么、解决什么临床问题", "§1 批文与规格",
            "有" if has_text else ("我们没取到" if clearances else "我们没取到"),
            "" if has_text else "没有读到 510(k) 摘要正文——这台器械没有关联批文，或摘要未公开")
    add("核心工作原理", "§1 批文与规格（摘要正文）" if has_text else "§1 批文与规格",
        "有" if has_text else "我们没取到",
        "" if has_text else "原理写在摘要正文里；正文没有，就没有可读的来源")
    # 3. Modules and parts — the page quotes material/process clauses, it does not draw a BOM.
    add("由哪些功能模块和关键部件组成",
        "§1（材料与工艺原文摘录）" if material_count else "§1 批文与规格",
        "部分" if material_count else "公开资料里没有",
        (f"{material_count} 条原文摘录只提到材料或工艺词，<b>不构成部件清单</b>——"
         "公开摘要从不逐件列模块；BOM 属内部资料")
        if material_count else "公开摘要不列部件清单；BOM 属内部资料")
    # 4. Route — FDA's own classification, not our inference.
    add("采用什么技术路线", "器械类别 + 同法规号下的其他器械名",
        "部分" if areas else "我们没取到",
        ("FDA 只给了分类（专业 + 器械名 + 法规号），<b>没有给「技术路线」这个维度</b>——"
         "同法规号下还有哪些器械名已列出，哪两个名字算不同路线需要人判断")
        if areas else "产品码分类库里没有这个码")
    # 5. Published parameters.
    #
    # Round 714b. **The link must not point at a block that did not render.** `spec_html` is emitted only when
    # `specs["by_quantity"]` is non-empty, so the anchor `s1-specs` does not exist on a device whose specs were
    # extracted but never grouped by quantity — measured 2026-12-10 on `K263827` and `K100037`, both of which had
    # the anchor in the ledger and no target on the page. When there is nothing there, the row points at the
    # section, which always exists.
    # 第 353 轮（Dot #571）。没参数时要说清**读到了什么**——实测 K160176（Signia，K160176）的语料
    # 只有 3,939 字符的 FDA 批准函首页、唯一章节 device_names；全文唯一的「数值+单位」是法规号
    # 「Parts 800 to 898」的误匹配。笼统一句「摘要里没有带单位的数值」读起来像提取失败。
    # 实测（部署后）：`has_text` 查的是 `timeline.official`（A 级段落表），K160176 的章节在
    # `clearances[*].sections` 里，所以第一版新措辞没出现——判断要用 clearances 的章节。
    _sec_names: list[str] = []
    _chars = 0
    for _s in (clearances or {}).values():
        _sec_names.extend(list((getattr(_s, "sections", None) or {}).keys()))
        _chars = max(_chars, int(getattr(_s, "text_chars", 0) or 0))
    if spec_count:
        _spec_why = f"{spec_count} 条"
        if unreadable_spec_count:
            _spec_why += f"；另有 {unreadable_spec_count} 条来自乱码 / 编码损坏原句的命中已扣留，不计入"
    elif unreadable_spec_count:
        _spec_why = (f"提取到 {unreadable_spec_count} 条数字命中来自乱码 / 编码损坏的原句，"
                     "全部扣留，不作为已确认的规格事实")
    elif _sec_names or has_text:
        _sec_text = "、".join(dict.fromkeys({"ocr_full_text": "OCR 全文（未分段）"}.get(n, n) for n in _sec_names)) or "无章节"
        _spec_why = (f"读到正文 {_chars:,} 字符，章节 {_sec_text}——正文里没有带单位的数值"
                     "（不是被过滤掉的）")
    else:
        _spec_why = "摘要里没有带单位的数值"
    add("公开技术参数", "§1 规格" if spec_count else "§1 批文与规格",
        "有" if spec_count else "我们没取到", _spec_why)
    # 6. Generation change — the predicate claim.
    #
    # Round 721. **This row asserted a negative the page could not support.** It printed
    # 「这份批文没有声称前代，也没有别的批文声称它是前代」 whenever `has_predicate` was falsy, while the
    # card beside it now distinguishes three states: edges exist / we read the text and it named no usable
    # predecessor / we have not read the document at all. Measured 2026-12-10: `K263827`'s own text says
    # `510k# K262165`, and this row still called that 「没有声称前代」.
    #
    # `lineage_state` and `lineage_note` come from the caller, which reads `k510_lineage`; when they are
    # absent the old wording is kept so no other caller changes behaviour.
    if lineage_state:
        add("与上一代相比的技术变化", "§1 血缘", lineage_state, lineage_note)
    else:
        add("与上一代相比的技术变化", "§1 血缘",
            "有" if has_predicate else ("公开资料里没有" if clearances else "我们没取到"),
            "" if has_predicate else "这份批文没有声称前代，也没有别的批文声称它是前代")
    # 7. Materials and processes.
    add("新材料 / 新结构 / 新算法 / 新工艺",
        "§1（材料与工艺原文摘录）" if material_count else "§1 批文与规格",
        "部分" if material_count else "我们没取到",
        (f"{material_count} 条<b>原文摘录</b>——是厂家自己写的句子，不是我们归纳的成分表或工艺路线；"
         "摘录里的词是我们用来定位它的，不是结论")
        if material_count else "摘要里没有出现材料或工艺词")
    # 8–9. Papers, split by whether they study the device or its principle.
    add("哪些论文直接研究它", "§5 相关论文",
        "有" if direct_papers else "我们没取到",
        f"{direct_papers} 篇标题级" if direct_papers else "已入库的论文里没有提到这个名称")
    # Round 687. The count alone was ambiguous: `K111958` printed 「共 1 篇，其中标题级 0 篇」 and the one paper
    # was a dental-impression study that names the brand in passing — nothing about it explains this product's
    # principle, and the row implied otherwise by calling the lane 「解释其基础原理」 at all. The text now says
    # which lane the number comes from.
    add("哪些论文解释其基础原理", "§5 相关论文",
        "部分" if paper_count else "我们没取到",
        (f"共 {paper_count} 篇<b>正文提及</b>（标题级 {direct_papers} 篇）——正文提到不等于解释原理，"
         "这几篇需要人读标题判断")
        if paper_count else "已入库的论文里没有提到这个名称")
    # 10. Patents — company-level only, and the row says so.
    add("哪些专利可能相关", "§4 专利",
        "部分" if patent_count else "我们没取到",
        f"{patent_count} 件，<b>公司级</b>受让人匹配，不是这台器械的专利" if patent_count
        else "这个受让人名下没有命中")
    # 11. The one that is unavailable for every device, not just this one.
    add("是否有证据证明专利实际应用于它", "§4 专利",
        "公开资料里没有",
        "专利与产品的对应关系属于企业内部设计信息；公开资料里没有任何来源能证明某件专利用在某台器械上")
    # 12–13. Trials and what FDA relied on.
    add("临床前实验、性能测试与临床试验", "§3 在研试验",
        "部分" if trial_count else "我们没取到",
        f"{trial_count} 项，<b>按申办方</b>检索，不等于这台设备自己的试验" if trial_count
        else "这个申办方名下没有命中")
    # Round 750. **「我们没取到」 with no explanation — and only random sampling found it.**
    #
    # Measured 2026-12-10: six devices drawn at random from `udi_device` all failed the acceptance harness on this
    # row alone — state 「我们没取到」, `why` empty. The five hand-picked devices never showed it because they all
    # have clearance text. A bare 「我们没取到」 is the one thing the ledger's own rule forbids: a state without a
    # reason. The reason here is specific and worth stating — both sources are empty, which is not the same as
    # 「there is no evidence」.
    add("FDA 依据什么证据批准", "§1 批文与规格（摘要正文）" if has_text else "§1 批文与规格",
        "有" if (has_text or decision_codes) else "我们没取到",
        ("决定代码：" + "、".join(sorted(str(c) for c in decision_codes))) if decision_codes
        else ("" if has_text else
              "这一栏的两个来源都空：摘要正文没读到，也没有决定代码。"
              "<b>不是「没有证据」</b>——是我们这两处都没取到。"))
    # 14. Failures.
    add("公开故障召回与技术风险", "§2 现场失效",
        "部分" if _has(failure_events) else "我们没取到",
        (f"{failure_events} 条，来自<b>已扫过的产品码窗口</b>——"
         "MAUDE 按产品码与型号/品牌归档，写作方式不同就会漏，所以这是下界不是全量")
        if _has(failure_events)
        else "已扫过的窗口里没有匹配记录——不等于没有发生")
    # 15. Competitors — three lanes, each with its own limit.
    add("采用不同技术路线的直接竞品", "同一产品码下还有谁 + 同法规号下的其他器械名",
        "部分" if areas else "我们没取到",
        "同产品码的对手已列全；跨技术路线需要人判断，页面只给候选")
    # 16. What is still unknown — the page's own gap summary.
    gaps = getattr(timeline, "gaps", None) or []
    add("哪些技术信息仍未知", "哪些信息仍未知",
        "有", f"{len(gaps)} 条已声明的空缺" if gaps else "五节都有内容")

    return rows


_STATE_STYLE = {
    "有": ("var(--ok)", "有"),
    "部分": ("var(--warn, #b45309)", "部分"),
    "我们没取到": ("var(--bad)", "我们没取到"),
    "公开资料里没有": ("var(--muted, #6b7280)", "公开资料里没有"),
}


def ledger_html(rows: list[dict[str, Any]]) -> str:
    """The table. Placed near the top, because its whole point is to be seen before the sections."""
    if not rows:
        return ""
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["state"]] = counts.get(row["state"], 0) + 1
    summary = " · ".join(f"{_STATE_STYLE.get(state, ('', state))[1]} {n}"
                         for state, n in sorted(counts.items(), key=lambda kv: -kv[1]))
    body = "".join(
        f'<tr><td>{esc_question(row["question"])}</td>'
        f'<td class="small muted">{where_html(row["where"])}</td>'
        f'<td class="small" style="color:{_STATE_STYLE.get(row["state"], ("", ""))[0]}">'
        f'<b>{_STATE_STYLE.get(row["state"], ("", row["state"]))[1]}</b></td>'
        f'<td class="small muted">{row["why"]}</td></tr>'
        for row in rows)
    # Round 688. **「部分」 was carrying eight different meanings, and the word said none of them.**
    #
    # Counted across the sixteen rows: material/process (quoted clauses but no composition table), technical route
    # (a classification but no cross-route judgement), papers (body mentions but no title-level study), patents
    # (company-level assignee match, not device-level), trials (sponsor-level search, not the device's own),
    # failures (a swept window, not the whole registry), competitors (same code listed, cross-route needs a
    # person). Measured 2026-12-10 on `/device?query=K111958`: three of the sixteen rows said 「部分」 and each
    # meant something different — 3 of 16 is small, but the word was doing seven jobs.
    #
    # They do share one shape, and naming it is enough: **there is content, and its evidence grade is weaker than
    # the device itself** — company-level instead of device-level, a body mention instead of a title, one swept
    # window instead of the register. That is a single sentence a reader can hold, and the `why` column carries
    # which grade each row actually reached.
    # Round 693. **The heading said 17 and the table had 16 rows.**
    #
    # Counted the founder's own list in the objective statement — comma-separated, it is **sixteen** questions:
    # what it is · how it works · modules and parts · technical route · published parameters · change from the
    # previous generation · new material/structure/algorithm/process · papers studying it · papers on its
    # principle · related patents · evidence a patent is used in it · preclinical and clinical testing · what FDA
    # relied on · failures and recalls · competitors on a different route · what is still unknown.
    #
    # 「17 问」 was my own miscount, repeated in this session's notes from round 82 onward. A reader who counts the
    # rows finds sixteen under a heading that promises seventeen and has no way to know whether one is missing.
    # **A heading that names a number the body does not deliver is a defect even when the body is right** — the
    # reader's next thought is 「which one was dropped」.
    #
    # So the heading no longer carries a count. The sentence under it says how many rows there are, computed.
    # 2026-12-14 — **这张表是运维视角，不是读者视角。** 十六行说的是「我们取到没取到」，而读者第一屏要找的是
    # 「这台器械获批了吗、有没有安全信号、有没有研究」（`_device_one_liner` 已经答了）。一张 16 行的表挡在
    # 结论与正文之间，读者会把它当数据库目录。计数那一句留在外面（它本身是信息），明细折进 <details>。
    return ('<div class="card"><h4>这些问题，这一页答了哪几条</h4>'
            f'<p class="small muted">共 {len(rows)} 条 —— {summary} —— '
            '<b>「我们没取到」与「公开资料里没有」是两件事</b>：前者可以等我们补，后者要换个地方找。</p>'
            f'<details><summary class="small">展开这 {len(rows)} 条：每条在哪一节、状态、缺的是哪一级</summary>'
            '<p class="small muted"><b>「部分」= 有内容，但证据等级低于这台设备本身</b>：'
            '可能是公司级而不是器械级（专利、试验）、正文提及而不是标题级（论文）、'
            '扫过的一个窗口而不是全部注册表（失效），或者有分类但没有跨路线判断（技术路线、竞品）。'
            '每一行缺的是哪一级，写在最后一列。</p>'
            '<p class="small muted">这张表只汇总下面各节已经产出的内容，自己不生成任何事实。</p>'
            '<table><thead><tr><th>问题</th><th>在哪一节</th><th>状态</th><th>为什么</th></tr></thead>'
            f'<tbody>{body}</tbody></table></details></div>')


#: §N → the id on that section's `<h2>` in the device dossier.
_SECTION_IDS = {"§1": "s1", "§2": "s2", "§3": "s3", "§4": "s4", "§5": "s5"}


def esc_question(value: Any) -> str:
    """Minimal escaping — the question strings are ours, but `why` can carry section output."""
    text = str(value or "")
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def where_html(value: Any) -> str:
    """The 「在哪一节」 cell, with its §N turned into a link to that section.

    Round 711. **Sixteen rows said where the answer is, and none of them could take you there.**

    Measured 2026-12-10 on `/device?query=K263827`: every row's `where` reads like 「§1 批文与规格」 or
    「§5 相关论文」, and the page is about 500 lines long — so a reader who wants to check 「公开技术参数 → 我们没取到」
    has to scroll and find the section themselves. The ledger's whole job is to say what the page contains, and
    the one action it implies (go there) was not available.

    Only the leading `§N` becomes a link; the rest of the string is kept verbatim, because those words name the
    section's *content* (「（摘要正文）」, 「（材料与工艺原文摘录）」) and a reader needs them to know what to expect.
    A `where` with no § prefix is returned as plain text — this must not invent a link that goes nowhere
    (round 710: eleven such links).
    """
    text = str(value or "")
    head = text[:2]
    target = _SECTION_IDS.get(head)
    # Round 714. **Seven of the sixteen rows point at §1, and §1 is 11,818 characters.**
    #
    # Measured 2026-12-10: the ledger's §1 rows name three different sub-blocks — 「（摘要正文）」,
    # 「（材料与工艺原文摘录）」, 「规格」 — and all of them landed at the top of the section. A reader who asked
    # 「公开技术参数」 arrived at the clearance card and had to find the specs table themselves, inside a section
    # four screens long. The parenthetical was already telling them which block; now the link goes there.
    if target == "s1":
        # 精确匹配，不用子串：§1 批文与规格 里也有「规格」两个字，子串匹配会把它当成规格表。
        for needle, sub in (("（摘要正文）", "s1-text"), ("材料与工艺原文摘录", "s1-materials"),
                            ("§1 规格", "s1-specs")):
            if needle in text:
                target = sub
                break
    if not target:
        return esc_question(text)
    return (f'<a href="#{target}">{esc_question(head)}</a>'
            + esc_question(text[2:]))
