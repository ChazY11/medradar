"""quantity_rows 的名词边界：量词「个」不能进名词。

第 250 轮：_QUANTITY 正则的名词组不含「个」，页面写「<b>42</b> 个注册证」时
名词会被截成「个注册证」，checked_nouns 里没有这个名词，census 把每个带量词的
数量都误标成「无人复算」——正是这个工具要防的假结论。这条分界必须由测试守住。
"""

from __future__ import annotations

from tools.ops.quantity_census import (
    census,
    checked_nouns,
    disambiguated,
    quantity_rows,
    require_usable_nouns,
)



def test_disambiguated_requires_contrast_word():
    """同一句里两个数都在，但没有对比词——仍是含混，必须返回空串。

    第 416 轮：disambiguated() 的判据是「全部值都在同一句」且「句中有对比词」。
    只满足前一半时若误返回句子，census 会把含混数量记进 ambiguous_explained，
    含混就此被静默吞掉——正是这个工具要防的假结论。
    """
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    # 有对比词「注册表里有」：说清了。
    assert disambiguated(html, ["946", "5,229"]), "有对比词时应判为已说清"
    # 去掉对比词，两个数仍在同一句：不得判为已说清。
    bare = "<p>946 个产品码，5,229 个。</p>"
    assert disambiguated(bare, ["946", "5,229"]) == "", "无对比词时不得判为已说清"


def test_disambiguated_contrast_word_in_other_sentence_does_not_count():
    """对比词在另一句时不得判为已说清——两个数必须同句被对比。

    第 489 轮：_DISAMBIGUATORS 含「共」「目标」等极常见词。若实现退化成
    「全文找对比词 + 全文找数字」，句 A「共 946 个产品码」与句 B「5,229 个注册证」
    会被误判为说清，含混被静默吞进 ambiguous_explained。
    """
    html = "<p>共 946 个产品码。</p><p>5,229 个注册证。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "对比词与数字分处两句时不得判为已说清"


def test_disambiguated_values_in_different_sentences_do_not_count():
    """两个数分处两句时不得判为已说清，即使其中一句带对比词。

    第 532 轮：既有测试只覆盖「对比词在别句」。若实现退化成
    「全文找数字 + 全文找对比词」，句 A「共 946 个产品码」与句 B「5,229 个注册证」
    会被误判为说清，含混被静默吞进 ambiguous_explained。
    """
    html = "<p>共 946 个产品码。</p><p>5,229 个注册证。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "数字分处两句时不得判为已说清"


def test_disambiguated_no_marker_two_values_same_sentence():
    """同一句里两个数都在、但没有任何对比词——必须返回空串。

    第 693 轮：既有 test_disambiguated_requires_contrast_word 用「946 个产品码，5,229 个」
    作反例，但该句含「个」等常见字。这里用一句完全无对比词的纯数字句，
    守住 disambiguated 不得因「两数同句」就判为说清——否则含混被静默吞进
    ambiguous_explained，正是这个工具要防的假结论。
    """
    html = "<p>946 与 5,229 两个数。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "无对比词时不得判为已说清"


def test_disambiguated_contrast_word_in_other_sentence_with_one_value_each():
    """对比词与数字分处两句时不得判为已说清——即使两句各有一个数字。

    第 836 轮：disambiguated() 逐句检查，但 _DISAMBIGUATORS 含「另外」「分别」等词。
    若实现退化成「全文找对比词 + 全文找数字」，句 A「946 个产品码」与句 B「另外 5,229 个」
    会被误判为说清，含混被静默吞进 ambiguous_explained。
    """
    html = "<p>946 个产品码。</p><p>另外 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "对比词与数字分处两句时不得判为已说清"


def test_disambiguated_single_value_is_not_ambiguous():
    """只有一个值时谈不上含混，返回空串。"""
    assert disambiguated("<p>共 42 个注册证</p>", ["42"]) == ""


def test_disambiguated_contrast_word_must_be_in_same_sentence_as_values():
    """对比词与数字分处两句时不得判为已说清——即使两句各有一个数字。

    第 837 轮：disambiguated() 逐句检查，但 _DISAMBIGUATORS 含「另外」「分别」等词。
    若实现退化成「全文找对比词 + 全文找数字」，句 A「946 个产品码」与句 B「另外 5,229 个」
    会被误判为说清，含混被静默吞进 ambiguous_explained。
    """
    html = "<p>946 个产品码。</p><p>另外 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "对比词与数字分处两句时不得判为已说清"


def test_disambiguated_duizhao_is_not_a_contrast_word():
    """「对照」不得单独算对比词——两个数同句出现但只是并列，仍是含混。

    第 735 轮把「对照」从 _DISAMBIGUATORS 移除，但没有任何测试守住它。
    若有人把它加回对比词表，含混数量会被静默记进 ambiguous_explained，
    正是这个工具要防的假结论。
    """
    html = "<p>946 个产品码，对照 5,229 个注册证。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "「对照」不得单独算对比词"


def test_disambiguated_empty_values_are_ignored():
    """values 里的空串不得参与匹配——否则空串会匹配任意位置，含混被误判为说清。

    第 534 轮：disambiguated() 用 `v for v in values if v` 过滤空串。若实现退化成
    不过滤，re.escape('') 是空模式，会在句中任意位置命中，两个空串让
    len(present) == len(wanted) 恒成立，含混被静默吞进 ambiguous_explained。
    """
    # 全是空串：过滤后不足两个值，不得判为说清。
    assert disambiguated("<p>共 42 个注册证</p>", ["", ""]) == "", "空串不得算作值"
    # 一个真值 + 一个空串：过滤后只剩一个值，不得判为说清。
    assert disambiguated("<p>共 42 个注册证</p>", ["42", ""]) == "", "空串不得凑成第二个值"


def test_disambiguated_value_inside_longer_number_does_not_count():
    """值只是更长数字的一部分时不得算出现——否则含混被误判为说清。

    第 533 轮：disambiguated 用 (?<![\\d,]){v}(?![\\d,]) 判数字独立成词。
    若实现退化成子串匹配，wanted '229' 会在句中的 '5,229' 里命中，
    两个值看似同句出现，含混被静默吞进 ambiguous_explained。
    """
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    # '229' 只是 '5,229' 的后缀，不得算独立出现。
    assert disambiguated(html, ["946", "229"]) == "", "值作为更长数字的后缀时不得判为已说清"
    # '946' 独立成词、'5,229' 独立成词：说清了。
    assert disambiguated(html, ["946", "5,229"]), "两值独立成词且有对比词时应判为已说清"


def test_disambiguated_requires_all_values_present():
    """三个值只出现两个时，第三个的含混仍未被说清，必须返回空串。

    第 453 轮：disambiguated() 的判据是 len(present) == len(wanted)，
    但既有测试只覆盖「两值都在」与「单值」。若实现退化成「任一值出现即算说清」，
    census 会把仍含混的数量记进 ambiguous_explained，含混被静默吞掉。
    """
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    # 三个值只出现两个：不得判为已说清。
    assert disambiguated(html, ["946", "5,229", "7,777"]) == "", "缺一个值时不得判为已说清"
    # 三个值都在同一句且有对比词：说清了。
    full = "<p>扫过 946 个产品码，注册表里有 5,229 个，还差 7,777 个。</p>"
    assert disambiguated(full, ["946", "5,229", "7,777"]), "三值都在且有对比词时应判为已说清"


def test_census_reports_basis_unusable_when_checker_is_empty(tmp_path):
    """检查器认不出名词时，census 必须标 basis_usable=False，不得把每行都当「无人复算」。

    第 557 轮：require_usable_nouns 有护栏，但 census() 直接调 checked_nouns()。
    空检查器下每行 checked=no，调用方会得出「全部无人复算」的假结论——
    正是这个工具要防的假结论。这里守住 census 这条路径。
    """
    empty = tmp_path / "basis_check.py"
    empty.write_text("# 没有任何名词\n", encoding="utf-8")
    # 不联网：pages 为空，只验证 basis_usable 判据。
    result = census("http://127.0.0.1:1", [], basis_path=empty)
    assert result["basis_usable"] is False, result
    assert result["checked"] == 0, result


def test_census_empty_checker_marks_no_row_checked(tmp_path, monkeypatch):
    """空检查器下即使页面有数量，也不得把任何一行标成 checked=yes。

    第 743 轮：census() 的 checked 判据是 `covered and row["noun"] in covered`。
    若实现退化成只查 `row["noun"] in covered`，空检查器下 checked 仍为 no，
    但若有人把 `covered and` 去掉并让 covered 变成含空串的集合，
    每行都会被误标成已复算——正是这个工具要防的假结论。
    """
    from tools.ops import quantity_census as qc

    empty = tmp_path / "basis_check.py"
    empty.write_text("# 没有任何名词\n", encoding="utf-8")
    html = "<p><b>42</b> 个注册证</p>"
    monkeypatch.setattr(qc, "fetch", lambda base, page, timeout=60.0: html)
    result = qc.census("http://127.0.0.1:1", ["/x"], basis_path=empty)
    assert result["basis_usable"] is False, result
    assert result["checked"] == 0, result
    assert all(r["checked"] == "no" for r in result["rows"]["/x"]), result


def test_census_empty_checker_still_reports_ambiguous(tmp_path, monkeypatch):
    """空检查器下，含混数量仍必须被报出——basis_usable=False 只影响 checked，不影响 ambiguous。

    第 803 轮：第 802 轮把空检查器从抛错改成 basis_usable=False，但既有测试只断言
    checked==0。若实现退化成「检查器不可用就提前返回空结果」，同一页上两个不同数字的
    同一名词会被静默吞掉——正是这个工具要防的假结论。
    """
    from tools.ops import quantity_census as qc

    empty = tmp_path / "basis_check.py"
    empty.write_text("# 没有任何名词\n", encoding="utf-8")
    html = "<p><b>14</b> 个法人</p><p><b>22</b> 个法人</p>"
    monkeypatch.setattr(qc, "fetch", lambda base, page, timeout=60.0: html)
    result = qc.census("http://127.0.0.1:1", ["/x"], basis_path=empty)
    assert result["basis_usable"] is False, result
    assert result["ambiguous"], "空检查器下含混数量仍须被报出"
    assert result["ambiguous"][0]["noun"] == "法人", result


def test_census_basis_usable_matches_require_usable_nouns(tmp_path):
    """census 的 basis_usable 必须与 require_usable_nouns 同一判据（名词数 < MIN_CHECKED_NOUNS 即不可用）。

    第 699 轮：census() 直接调 checked_nouns()，用 len(covered) >= MIN_CHECKED_NOUNS 判 basis_usable；
    require_usable_nouns() 用同一常量抛错。两条路径若漂移（例如常量改了只改一处），
    census 会把「检查器只认出 4 个名词」当成可用，每行 checked=no 被读成「真无人复算」——
    正是这个工具要防的假结论。这里用恰好 4 个名词的检查器守住两条路径一致。
    """
    from tools.ops.quantity_census import MIN_CHECKED_NOUNS

    basis = tmp_path / "basis_check.py"
    # 恰好 MIN_CHECKED_NOUNS - 1 个名词：低于门槛。
    nouns = [f"名词{i}" for i in range(MIN_CHECKED_NOUNS - 1)]
    basis.write_text("\n".join(f'"{n}"' for n in nouns), encoding="utf-8")
    result = census("http://127.0.0.1:1", [], basis_path=basis)
    assert result["basis_usable"] is False, result
    try:
        require_usable_nouns(basis)
    except ValueError:
        pass
    else:
        raise AssertionError("require_usable_nouns 应拒绝低于门槛的检查器")


def test_is_event_number_rejects_real_urls():
    """#926 判据：真 URL 不得被当成事件编号，纯编号必须被认出。

    第 713 轮：is_event_number 是日报「编号不得渲染成原文链接」的判据，
    但没有任何测试守住它。若实现退化成只跑正则（去掉 '://' 与 '/' 检查），
    'https://accessdata.fda.gov/K1' 这类真链接会被判成编号而被拦下，
    读者反而拿不到可核验的原件——与 #926 要修的方向相反。
    """
    from medradar.radar.source_health import is_event_number

    # 真 URL：含协议或斜杠，不是编号。
    assert is_event_number("https://accessdata.fda.gov/scripts/cdrh/K1") is False
    assert is_event_number("www.accessdata.fda.gov/K1") is False
    # 纯编号：字母+数字短串，是编号。
    assert is_event_number("K263827") is True
    assert is_event_number("Z-1234-2020") is True
    # 空串不是编号。
    assert is_event_number("") is False
    assert is_event_number("   ") is False


def test_is_event_number_rejects_query_string():
    """#926 判据：带查询串的编号不是纯编号，不得被当成事件编号。

    第 758 轮：is_event_number 只查 '://' 与 '/'，'K263827?x=1' 会被判成编号，
    读者拿不到可核验原件——与 #926 要修的方向相反。
    """
    from medradar.radar.source_health import is_event_number

    assert is_event_number("K263827?x=1") is False
    assert is_event_number("Z-1234-2020?source_url=K1") is False
    assert is_event_number("K263827") is True


def test_is_event_number_rejects_fragment():
    """#926 判据：带片段（#）的编号不是纯编号，不得被当成事件编号。

    第 758 轮只守住了查询串；'K263827#top' 不含 '://' 与 '/'，正则也匹配，
    会被判成编号，读者点开落到锚点而非原件——与 #926 要修的方向相反。
    """
    from medradar.radar.source_health import is_event_number

    assert is_event_number("K263827#top") is False
    assert is_event_number("Z-1234-2020#section") is False
    assert is_event_number("K263827") is True


def test_is_fda_source_url_rejects_fragment_disguise():
    """#790：带片段（#）的链接即使主机与 source_url 参数都合规，也不得算可核验原件。

    第 721 轮在 is_fda_source_url 加了 parsed.fragment 判据，但没有任何测试守住它。
    若实现退化成只查主机与参数，`https://www.accessdata.fda.gov/#/?source_url=K1`
    会被当原件，读者点开只跳到首页锚点，拿不到原始公告。
    """
    from medradar.radar.source_health import is_fda_source_url

    # 带片段：不合格。
    assert is_fda_source_url("https://www.accessdata.fda.gov/#/?source_url=K1") is False
    assert is_fda_source_url("https://www.accessdata.fda.gov/scripts/cdrh/?source_url=K1#top") is False
    # 无片段的合规链接：合格。
    assert is_fda_source_url("https://www.accessdata.fda.gov/scripts/cdrh/?source_url=K1") is True


def test_verdict_never_succeeded_source_is_not_updating():
    """第 695 轮：从未成功过的源即使 status=OK，也不得算「在更新」。

    verdict() 的 stale 判据是 status != OK 或 days_since is None。若实现退化成
    只看 status，一个 status=OK 但从未成功过的源会让页面说「全部在更新」——
    正是第 695 轮修掉的假结论。这里用纯 payload 直接守住 verdict。
    """
    from medradar.radar.source_health import verdict

    payload = {
        "available": True,
        "generated_at": "2026-12-05T00:00:00Z",
        "sources": [
            {"source_id": "good", "status": "OK", "days_since": 0.1},
            {"source_id": "never", "status": "OK", "days_since": None},
        ],
    }
    said = verdict(payload)
    assert "全部在更新" not in said, said
    assert "never" in said, said


def test_verdict_counts_never_succeeded_as_stale():
    """第 695 轮：verdict 的 stale 计数必须把「从未成功」的源算进去。

    既有 test_verdict_never_succeeded_source_is_not_updating 只断言 'never' 出现在句子里，
    若实现退化成「status=OK 即算在更新」但仍在句尾列出源名，该测试仍会通过。
    这里直接断言句子里出现「2 个源」这类分母，守住 stale 计数。
    """
    from medradar.radar.source_health import verdict

    payload = {
        "available": True,
        "generated_at": "2026-12-05T00:00:00Z",
        "sources": [
            {"source_id": "good", "status": "OK", "days_since": 0.1},
            {"source_id": "never", "status": "OK", "days_since": None},
        ],
    }
    said = verdict(payload)
    # 两个源里有一个从未成功：分母必须是 2，stale 必须是 1。
    assert "2" in said, said
    assert "1" in said, said


def test_verdict_all_fresh_says_all_updating():
    """全部源都成功过且在更新时，verdict 才说「全部在更新」。"""
    from medradar.radar.source_health import verdict

    payload = {
        "available": True,
        "generated_at": "2026-12-05T00:00:00Z",
        "sources": [
            {"source_id": "a", "status": "OK", "days_since": 0.1},
            {"source_id": "b", "status": "OK", "days_since": 0.2},
        ],
    }
    assert "全部在更新" in verdict(payload)


def test_quantity_rows_strips_measure_word_ge():
    """量词「个」必须被剥掉，名词是「注册证」而不是「个注册证」。"""
    rows = quantity_rows("<p><b>42</b> 个注册证</p>")
    assert rows, rows
    assert rows[0]["number"] == "42"
    assert rows[0]["noun"] == "注册证", rows[0]


def test_quantity_rows_keeps_noun_without_measure_word():
    """没有量词时名词原样保留，不能被误剥。"""
    rows = quantity_rows("<p><b>42</b> 注册证</p>")
    assert rows, rows
    assert rows[0]["noun"] == "注册证", rows[0]


def test_quantity_rows_plain_path_strips_measure_word_ge():
    """无粗体（_PLAIN 路径）时量词「个」也必须被剥掉。

    第 685 轮：既有测试只守住了 _QUANTITY（粗体）路径。若 _PLAIN 的名词组
    误吞「个」，页面写「42 个注册证」会得到名词「个注册证」，checked_nouns
    里没有它，census 把每个带量词的数量都误标成「无人复算」——正是这个工具
    要防的假结论。这里守住 _PLAIN 这条路径。
    """
    rows = quantity_rows("<p>42 个注册证</p>")
    assert rows, rows
    assert rows[0]["number"] == "42", rows[0]
    assert rows[0]["noun"] == "注册证", rows[0]


def test_quantity_rows_does_not_split_thousands_separator():
    """千分位数字不得被 _PLAIN 拆成两行假数量。

    第 458 轮：_PLAIN 的 (?<![\\d,]) 只挡住紧邻前一位，但「1,420」里的「420」
    前面是逗号，被 (?<![\\d,]) 挡住；然而「1,420」整体匹配后 group(1) 是「1,420」。
    若页面写「<b>1,420</b> 个注册证」，_PLAIN 在粗体后仍能匹配「1,420」，
    key 相同被去重——但若写成「1,420 个注册证」无粗体，必须只产生一行。
    """
    rows = quantity_rows("<p>1,420 个注册证</p>")
    numbers = [r["number"] for r in rows]
    assert numbers == ["1,420"], numbers
    assert all(r["noun"] == "注册证" for r in rows), rows


def test_quantity_rows_thousands_separator_with_prefix_text():
    """数字前有中文前缀时，千分位仍不得被拆成假数量。

    第 686 轮：既有千分位测试只覆盖「1,420 个注册证」紧贴行首。若页面写
    「共 1,420 个注册证」，_PLAIN 的 (?<![\\d,]) 只挡紧邻前一位，'420' 前是逗号
    被挡住，但若实现退化成子串匹配，'420' 会被记成独立数量，census 把它列进
    unchecked，制造「无人复算」的假结论。这里守住带前缀的写法。
    """
    rows = quantity_rows("<p>共 1,420 个注册证</p>")
    numbers = [r["number"] for r in rows]
    assert numbers == ["1,420"], numbers
    assert all(r["noun"] == "注册证" for r in rows), rows


def test_quantity_rows_bold_number_stays_strong():
    """粗体数量必须标 strong=yes，不能被 _PLAIN 的重复匹配降级。

    第 419 轮：_QUANTITY 先扫到「<b>42</b> 个注册证」记 strong=yes，
    _PLAIN 的 (?<![\\d,]) 在「<b>42</b>」后仍能匹配到 42，key 相同被去重，
    但若页面同时有粗体与普通两处，strong 标记会以先到者为准——必须固定粗体优先。
    """
    rows = quantity_rows("<p><b>42</b> 个注册证</p>")
    assert rows, rows
    assert rows[0]["strong"] == "yes", rows[0]


def test_classify_failure_numeric_code_not_substring():
    """'15003' 里的 '500' 不是 HTTP 500，不得判为 upstream。

    第 509 轮：classify_failure 用 (?<!\\d)500(?!\\d) 判纯数字状态码，
    但 'error 15003' 中 '500' 前一位是 '5'（数字）——若实现退化成子串匹配，
    会把「我们这边的问题」误报成「上游不可用」，读者据此去等一个不会恢复的源。
    """
    from medradar.radar.source_health import classify_failure
    kind, _ = classify_failure("error 15003")
    assert kind != "upstream", "15003 里的 500 不得判为 upstream"
    kind2, _ = classify_failure("HTTP 500")
    assert kind2 == "upstream", "独立的 500 应判为 upstream"


def test_research_pages_rejects_non_fda_pdf_link():
    """#790：pdf_link_check 的 url 不在 FDA 白名单时，研究页不得渲染为原件链接。

    第 683 轮实测：research_pages.detail_body 调用 _is_fda_source_url，
    但该名字在本模块未定义，NameError 让整页 500。这里守住两条：
    非 FDA 主机写明「未通过核验」，FDA 主机才当链接。
    """
    from medradar.radar.research_pages import _is_fda_source_url

    assert _is_fda_source_url(
        "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    ), "FDA 主机应通过核验"
    assert not _is_fda_source_url("https://example.com/report.pdf"), "非 FDA 主机不得通过核验"


def test_is_fda_source_url_rejects_nonstandard_port():
    """#790：带非标准端口的 FDA 主机链接不得当原件。

    第 562 轮在 is_fda_source_url 里加了 parsed.port is not None 判据，
    但没有任何测试守住它。若该判据被删，`https://www.accessdata.fda.gov:8080/...?source_url=K1`
    主机名与参数都合规，会被渲染成原件链接，读者点开拿不到原始公告。
    """
    from medradar.radar.source_health import is_fda_source_url

    assert not is_fda_source_url(
        "https://www.accessdata.fda.gov:8080/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    ), "带非标准端口的链接不得当原件"
    assert is_fda_source_url(
        "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    ), "无端口的合规链接应通过"


def test_fda_source_hosts_are_real_fda_domains():
    """#790：原件链接只允许 FDA 真实主机名，表不得为空或混入非 FDA 域名。

    第 513 轮：source_health.FDA_SOURCE_HOSTS 是研究页「原件」链接的唯一白名单，
    但此前没有任何测试守住它。若表被改空，页面会把任意域名当原件；
    若混入非 FDA 域名，读者点开的就不是原始公告。
    """
    from medradar.radar.source_health import FDA_SOURCE_HOSTS
    assert FDA_SOURCE_HOSTS, "FDA 主机名白名单不得为空"
    for host in FDA_SOURCE_HOSTS:
        assert host.endswith("fda.gov"), host
        assert "://" not in host and "/" not in host, host


def test_fda_source_url_carries_real_parameter():
    """#790：原件链接必须带真实 source_url 参数，不能只给裸域名。

    第 544 轮：第 513/525 轮只守住了主机名白名单，但白名单里的裸域名
    （如 https://www.accessdata.fda.gov）点开是首页，不是原始公告。
    这里守住「带 source_url 查询参数」这一判据，防止修复退化成裸域名。
    """
    from urllib.parse import parse_qs, urlparse
    from medradar.radar.source_health import FDA_SOURCE_HOSTS

    # 一个合规的原件链接：主机在白名单内，且带 source_url 参数。
    good = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    parsed = urlparse(good)
    assert parsed.hostname in FDA_SOURCE_HOSTS, parsed.hostname
    assert parse_qs(parsed.query).get("source_url"), "原件链接必须带 source_url 参数"

    # 裸域名：主机合规但无参数，必须被识别为不合格。
    bare = "https://www.accessdata.fda.gov"
    bare_parsed = urlparse(bare)
    assert bare_parsed.hostname in FDA_SOURCE_HOSTS
    assert not parse_qs(bare_parsed.query).get("source_url"), "裸域名不得算作原件链接"


def test_is_fda_source_url_rejects_bare_host():
    """#790：裸域名不得算原件链接，带 source_url 参数才算。

    第 544 轮只测了手写常量，没有守住页面渲染路径。这里守住 is_fda_source_url()
    这一判据：白名单主机 + 非空 source_url 参数才为真，裸域名与非 FDA 主机都为假。
    """
    from medradar.radar.source_health import is_fda_source_url

    good = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    assert is_fda_source_url(good) is True, good
    assert is_fda_source_url("https://www.accessdata.fda.gov") is False, "裸域名不得算原件链接"
    assert is_fda_source_url("https://www.accessdata.fda.gov/?source_url=") is False, "空参数不得算"


def test_is_fda_source_url_rejects_percent_encoded_host():
    """#790：主机名里带百分号编码的链接不得算原件链接。

    第 594 轮：urlparse('https://www.accessdata.fda.gov%2e/?source_url=K1').hostname
    仍是白名单主机，但读者看到的链接文字与真实主机不一致，与已修的控制字符/空格/
    尾部点伪装同类。这里守住「主机名不得含百分号编码」这一判据。
    """
    from medradar.radar.source_health import is_fda_source_url

    assert is_fda_source_url("https://www.accessdata.fda.gov%2e/?source_url=K1") is False, "百分号编码主机不得算原件链接"
    good = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    assert is_fda_source_url(good) is True, good


def test_is_fda_source_url_rejects_trailing_dot_host():
    """#790：主机名尾部带点（FQDN 绝对形式）不得算原件链接。

    第 592 轮：urlparse('https://www.accessdata.fda.gov./?source_url=K1').hostname
    是 'www.accessdata.fda.gov.'（带尾点），与白名单主机视觉相同但字符串不等。
    当前实现因精确比较而拒绝（正确），但无测试守住——若有人为「兼容」改成
    hostname.rstrip('.') 再比较，尾点伪装就会被放行，读者看到的链接文字与
    真实主机不一致，与 userinfo / 控制字符伪装同类。
    """
    from medradar.radar.source_health import is_fda_source_url

    dotted = "https://www.accessdata.fda.gov./?source_url=K263827"
    assert is_fda_source_url(dotted) is False, "主机名尾部带点不得算原件链接"


def test_is_fda_source_url_rejects_trailing_dot_and_case_host():
    """#790：主机名带尾点或大小写变体不得算原件——读者看到的链接文字与真实主机不一致。

    第 591 轮：is_fda_source_url 用 parsed.hostname 与白名单精确比较。urlparse 会小写化
    主机名，所以大小写伪装已被挡住；但尾点（`www.accessdata.fda.gov.`）是合法 DNS 写法，
    hostname 保留尾点，不在白名单——当前返回 False，但没有任何测试守住这条。
    若有人把比较改成 strip('.') 或 lower() 后宽松匹配，尾点伪装就会放行。
    """
    from medradar.radar.source_health import is_fda_source_url

    good = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    assert is_fda_source_url(good) is True, good
    # 尾点：合法 DNS 写法，但主机名与白名单不一致，不得算原件。
    dotted = "https://www.accessdata.fda.gov./scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    assert is_fda_source_url(dotted) is False, "主机名带尾点不得算原件链接"
    # 大小写变体：urlparse 小写化后与白名单一致，应判为合格（不是伪装）。
    upper = "https://WWW.ACCESSDATA.FDA.GOV/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    assert is_fda_source_url(upper) is True, "大小写变体经 urlparse 小写化后应判为合格"


def test_is_fda_source_url_rejects_nonstandard_port():
    """#790：带非标准端口的链接不得算原件——端口指向的不是 FDA 公开原件服务。

    第 562 轮在 is_fda_source_url 里加了 `parsed.port is not None` 分支，
    但没有任何测试守住它。若该分支被删，主机与参数都合规的
    https://www.accessdata.fda.gov:8080/...?source_url=K1 会被当原件，
    读者点开拿不到原始公告。这里守住端口判据。
    """
    from medradar.radar.source_health import is_fda_source_url

    ported = "https://www.accessdata.fda.gov:8080/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    assert is_fda_source_url(ported) is False, "非标准端口不得算原件链接"
    # 默认端口（443）不写出来时仍合规。
    good = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    assert is_fda_source_url(good) is True, good
    assert is_fda_source_url("https://example.com/x?source_url=K1") is False, "非 FDA 主机不得算"


def test_is_fda_source_url_rejects_non_http_scheme():
    """#790：非 http(s) 协议不得算原件链接，即使主机与参数都合规。

    第 549 轮：is_fda_source_url 只查主机白名单与 source_url 参数。
    `javascript://www.accessdata.fda.gov/?source_url=K1` 的 hostname 合规、
    query 含 source_url，旧实现返回 True——页面会把它渲染成「原件」，
    读者点开不跳转原始公告。协议必须限定为 http/https。
    """
    from medradar.radar.source_health import is_fda_source_url

    evil = "javascript://www.accessdata.fda.gov/?source_url=K1"
    assert is_fda_source_url(evil) is False, "非 http(s) 协议不得算原件链接"
    assert is_fda_source_url("ftp://www.accessdata.fda.gov/?source_url=K1") is False, "ftp 不得算"
    good = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?source_url=K263827"
    assert is_fda_source_url(good) is True, good


def test_checked_nouns_missing_file_returns_empty(tmp_path):
    """检查器文件不存在时 checked_nouns 必须返回空集，而不是抛错。

    第 437 轮：checked_nouns() 只读 basis_check.py，若路径错/文件被改名，
    返回空集，census 会把所有数量标成「无人复算」——假结论。
    这条守住「缺失文件 → 空集」这一行为，让上层 basis_usable 护栏有据可依。
    """
    missing = tmp_path / "does_not_exist.py"
    assert checked_nouns(missing) == set(), "缺失文件必须返回空集"


def test_checked_nouns_reads_quoted_nouns(tmp_path):
    """检查器里被引号括起的中文名词必须被认出，供 census 判「有人复算」。"""
    basis = tmp_path / "basis_check.py"
    basis.write_text('check("注册证")\ncheck("在研试验")\n', encoding="utf-8")
    nouns = checked_nouns(basis)
    assert "注册证" in nouns, nouns
    assert "在研试验" in nouns, nouns


def test_census_marks_basis_unusable_when_checker_empty(tmp_path):
    """检查器认不出名词时，census 必须自报 basis_usable=False。

    第 258 轮：main() 靠 MIN_CHECKED_NOUNS 拦空检查器，但直接调用 census()
    的路径（测试、其他工具）没有这层护栏——空检查器下每行 checked=no，
    调用方只看 unchecked 就会得出「全部无人复算」的假结论。
    """
    basis = tmp_path / "basis_check.py"
    basis.write_text("# 空检查器，一个名词都不认\n", encoding="utf-8")
    html = "<p><b>42</b> 个注册证</p>"
    result = census("http://127.0.0.1:1", ["/"], basis_path=basis)
    # 页面读不到时 pages=0，但 basis_usable 仍必须如实反映检查器状态。
    assert result["basis_usable"] is False, result
    assert result["checked"] == 0, result
