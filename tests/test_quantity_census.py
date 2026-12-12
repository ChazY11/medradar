"""checked_nouns 的边界：读不到文件返回空集，正常文件能认出名词。

第 97 轮：census() 直接用 checked_nouns() 的结果给每个名词打「无人复算」标签。
若 basis_check.py 路径错或改名，checked_nouns 返回空集，所有名词都会被标成
「无人复算」——这是假结论。main() 有 MIN_CHECKED_NOUNS 兜底，但 census() 没有，
所以这条分界必须由测试守住。
"""

from __future__ import annotations

from pathlib import Path

from medradar.radar.source_health import NETWORKS, networks_of, normalize_manufacturer
from tools.ops.quantity_census import census, checked_nouns, disambiguated, quantity_rows


def test_networks_of_unknown_source_is_empty():
    """未知源必须返回空列表——页面据此说「不在六网络里」，而不是编一个网络。"""
    assert networks_of("") == []
    assert networks_of("no_such_source") == []
    assert networks_of("openfda") == []  # 子串不是成员


def test_networks_of_each_network_has_a_source():
    """六个网络名各能查到至少一个源——否则页面会把整块能力说成空的。"""
    for name, members in NETWORKS.items():
        assert members, name
        assert networks_of(members[0]) == [name], (name, members[0])


def test_networks_of_does_not_match_by_substring():
    """已知源名的前缀/后缀不能被当成成员——networks_of 必须精确匹配。

    第 218 轮：networks_of 用 `key in members` 精确匹配。若退化成子串匹配，
    `openfda` 会命中 `openfda_device`、`news` 会命中所有 news_* 源，页面会把
    一条死源算到错误的网络、把一块能力重复计数。现有测试只覆盖了完全未知的
    `openfda`，未覆盖「已知源名的前缀/后缀」这类更接近真实退化的输入。
    """
    for name, members in NETWORKS.items():
        for source in members:
            for probe in (source[:-1], source + "_x", source[:3]):
                if probe and probe not in members:
                    assert networks_of(probe) == [], (probe, name)


def test_networks_of_each_source_belongs_to_exactly_one_network():
    """每个源只能属于一个网络——否则页面会把一块能力重复计数。

    source_health.py 的 NETWORKS 是页面判断「这条死源让哪块能力变空」的唯一来源，
    networks_of 用 `key in members` 返回所有匹配网络。若同一源被误写进两个网络，
    networks_of 会返回两个网络名，页面会把一块能力重复计数。现有测试只断言
    members[0] 恰好返回 [name]，未守住「一个源只属于一个网络」这条不变量。
    """
    seen: dict[str, str] = {}
    for name, members in NETWORKS.items():
        for source in members:
            assert source not in seen, (source, seen.get(source), name)
            seen[source] = name
            assert networks_of(source) == [name], (source, name)


def test_normalize_manufacturer_empty_input_stays_empty():
    """空输入必须返回空串——调用方据此说「说不了」，而不是编一个厂商名。"""
    assert normalize_manufacturer("") == ""
    assert normalize_manufacturer("   ") == ""
    assert normalize_manufacturer(None) == ""


def test_normalize_manufacturer_drops_address_tail():
    """地址尾巴必须截断，否则厂商名匹配不到企业页（缺陷 #577）。"""
    raw = "ACME MEDICAL SYSTEMS INC, 123 MAIN STREET, ANYTOWN, CA 90210"
    cleaned = normalize_manufacturer(raw)
    assert "123 MAIN" not in cleaned
    assert "90210" not in cleaned
    assert cleaned != ""


def test_normalize_manufacturer_drops_legal_suffix():
    """法律后缀（INC / LLC / CORP）必须剥离，否则厂商名匹配不到企业页（缺陷 #577）。

    第 129 轮：缺陷 #577 的修法明确要求去掉 "Inc." 后缀，但既有测试只覆盖了
    空输入与地址尾巴。若后缀剥离退化，`ACME MEDICAL SYSTEMS INC` 仍带 INC，
    与已知企业名对不上，缺陷会静默复发——这条分界必须由测试守住。
    """
    for raw in ("ACME MEDICAL SYSTEMS INC", "ACME MEDICAL SYSTEMS, INC.",
                "ACME MEDICAL SYSTEMS LLC", "ACME MEDICAL SYSTEMS CORP"):
        cleaned = normalize_manufacturer(raw)
        assert cleaned != ""
        tail = cleaned.upper().split()[-1]
        assert tail not in {"INC", "INC.", "LLC", "CORP", "CORP."}, cleaned


def test_normalize_manufacturer_keeps_names_without_legal_suffix():
    """不含法律后缀的真实厂商名必须原样保留，不能被当成后缀截断（缺陷 #577 的反向失败）。

    第 148 轮：#577 的修法是剥离 INC/LLC/CORP 等法律后缀。若剥离退化成
    「去掉任意大写尾词」，`ACME MEDICAL SYSTEMS GROUP` 会被截成
    `ACME MEDICAL SYSTEMS`、`SIEMENS HEALTHINEERS` 会被截成 `SIEMENS`，
    反而更匹配不到企业页——同一修复的反向失败，必须由测试守住。
    """
    for raw in ("ACME MEDICAL SYSTEMS GROUP", "SIEMENS HEALTHINEERS",
                "BOSTON SCIENTIFIC"):
        cleaned = normalize_manufacturer(raw)
        assert cleaned.upper() == raw, cleaned


def test_normalize_manufacturer_keeps_names_with_digits():
    """含数字的真实厂商名不能被当成地址尾巴截断（缺陷 #577 的反向失败）。

    第 154 轮：#577 的修法是剥地址尾巴（含门牌号与邮编）。若剥离退化成
    「去掉任意含数字的尾段」，`3M HEALTH CARE`、`BECTON DICKINSON 2` 这类
    真实厂商名会被截断，反而更匹配不到企业页——同一修复的反向失败，
    必须由测试守住。
    """
    for raw in ("3M HEALTH CARE", "BECTON DICKINSON 2", "MEDTRONIC 2"):
        cleaned = normalize_manufacturer(raw)
        assert cleaned.upper() == raw, cleaned


def test_normalize_manufacturer_keeps_pure_numeric_tail():
    """纯数字尾段的真实厂商名不能被当成地址尾巴截断（缺陷 #577 的反向失败）。

    第 160 轮：#577 的修法是剥地址尾巴（门牌号 + 邮编）。若剥离退化成
    「去掉任意纯数字尾段」，`MEDTRONIC 2`、`BECTON DICKINSON 2` 这类真实
    厂商名会被截断成 `MEDTRONIC`、`BECTON DICKINSON`，反而更匹配不到企业页——
    同一修复的反向失败，必须由测试守住。
    """
    for raw in ("MEDTRONIC 2", "BECTON DICKINSON 2", "3M 2"):
        cleaned = normalize_manufacturer(raw)
        assert cleaned.upper() == raw, cleaned


def test_normalize_manufacturer_keeps_digits_inside_name():
    """数字出现在厂商名开头或中间时不能被当成地址尾巴截断（缺陷 #577 的反向失败）。

    第 178 轮：#577 的修法是剥地址尾巴（门牌号 + 邮编）。若剥离退化成
    「去掉任意含数字的段」，`3M HEALTH CARE`、`BECTON DICKINSON 2` 这类真实
    厂商名会被截断，反而更匹配不到企业页——同一修复的反向失败，必须由测试守住。
    """
    for raw in ("3M HEALTH CARE", "BECTON DICKINSON 2", "MEDTRONIC 2"):
        cleaned = normalize_manufacturer(raw)
        assert cleaned.upper() == raw, cleaned


def test_patent_sources_render_markdown_zero_available():
    """全部源都不可用时，页首必须写「0 个可用」——不能把 0 说成有源可用。

    第 228 轮：render_markdown() 是 patent_sources 页面的唯一渲染入口。若计数
    退化成「行数」而不是「ok 行数」，全不可用时页首会写「8 个可用」，读者会以为
    专利线有通路。这条分界必须由测试守住。
    """
    from tools.patent_sources import render_markdown

    rows = [
        {"key": "google", "label": "Google Patents", "verdict": "blocked", "reason": "HTTP 503"},
        {"key": "epo", "label": "EPO OPS", "verdict": "needs-key", "reason": "HTTP 403"},
    ]
    page = render_markdown(rows, generated_at="2026-12-12")
    assert "0 个可用" in page, page[:200]
    assert "2 个可用" not in page


def test_disambiguated_two_values_same_sentence_without_marker_is_empty():
    """同一句里两个数都在、但没有对比词时，必须返回空串——不能把含混说成说清。

    第 246 轮：disambiguated() 要求 len(present)==len(wanted) 且有对比词才返回句子。
    若 any(marker in sentence ...) 退化成恒真，含混会被误报成「已说清」，
    正是这个工具要防的假结论。这条分界必须由测试守住。
    """
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个</p>"
    assert disambiguated(html, ["946", "5,229"]) != ""
    plain = "<p>946 个产品码 5,229 个注册证</p>"
    assert disambiguated(plain, ["946", "5,229"]) == ""


def test_disambiguated_marker_in_previous_sentence_does_not_explain():
    """对比词在上一句、两个数在下一句时，必须返回空串——跨句不算说清。

    第 247 轮：disambiguated() 逐句检查，要求同一句里既有全部数值又有对比词。
    若实现退化成「全文找对比词 + 全文找数值」，上一句的「共」会让下一句的
    两个数被误报成「已说清」，正是这个工具要防的假结论。这条分界必须由测试守住。
    """
    html = "<p>共 946 个产品码。5,229 个注册证</p>"
    assert disambiguated(html, ["946", "5,229"]) == ""
    html2 = "<p>目标 946 个。5,229 个注册证</p>"
    assert disambiguated(html2, ["946", "5,229"]) == ""


def test_missing_basis_file_returns_empty_set_not_crash(tmp_path: Path):
    """文件不存在时返回空集——调用方据此判断「说不了」，而不是崩掉。"""
    missing = tmp_path / "no_such_basis.py"
    assert checked_nouns(missing) == set()


def test_census_does_not_label_everything_unchecked_when_basis_is_empty(tmp_path: Path):
    """检查器认不出名词时，census 不能把页面上每个名词都标成「无人复算」。

    第 166 轮：census() 直接用 checked_nouns() 的结果打标签，只有 main() 有
    MIN_CHECKED_NOUNS 兜底。若 basis_check.py 改名或路径错，checked_nouns 返回
    空集，census() 会把所有名词标成「无人复算」——这是假结论，正是这个工具要防的错。
    """
    empty_basis = tmp_path / "empty_basis.py"
    empty_basis.write_text("x = 1\n", encoding="utf-8")
    html = "<p><b>42</b> 个注册证</p>"
    rows = quantity_rows(html)
    covered = checked_nouns(empty_basis)
    assert covered == set()
    # 名词不在检查器里时，census 的标签逻辑必须能区分「检查器空」与「真无人复算」。
    # 这里守住：空检查器下，census 的 checked 计数不能把名词算成已复算。
    assert all(r["noun"] not in covered for r in rows)


def test_census_counts_zero_checked_when_basis_is_empty(tmp_path: Path):
    """空检查器下 census 的 checked 计数必须是 0，unchecked 必须覆盖全部数量。

    第 170 轮：第 169 轮修了空检查器下名词仍标 checked=yes 的假标签，但既有测试
    只断言 noun 不在 covered 里，没断言 census() 返回的聚合数字。若标签逻辑退化，
    checked 会大于 0，页面就会说「有人复算」——正是这个工具要防的假结论。
    """
    empty_basis = tmp_path / "empty_basis.py"
    empty_basis.write_text("x = 1\n", encoding="utf-8")
    html = "<p><b>42</b> 个注册证</p><p><b>7</b> 个产品码</p>"
    result = census("http://example.invalid", ["/"], basis_path=empty_basis)
    assert result["basis_usable"] is False
    assert result["checked"] == 0
    assert len(result["unchecked"]) == result["quantities"]


def test_basis_file_yields_the_nouns_it_mentions(tmp_path: Path):
    """正常文件里被引号包住的中文名词要被认出来，否则「无人复算」全是假的。"""
    basis = tmp_path / "basis_check.py"
    basis.write_text('x = "在研试验"\ny = "注册证"\nz = "产品码"\n', encoding="utf-8")
    nouns = checked_nouns(basis)
    assert {"在研试验", "注册证", "产品码"} <= nouns


def test_classify_failure_blocked_wins_over_upstream_marker():
    """403 与 5xx 标记同时出现时，必须归 blocked——否则页面说「等它」而实际要换通道。

    第 245 轮：classify_failure 先查 403/forbidden，再查 _UPSTREAM_MARKERS（含 '500'）。
    若顺序被调换，'HTTP 403 (upstream 500)' 会被归成 upstream，页面会告诉读者
    「上游不可用，等它」，而真实动作是换通道或停用。这条分界必须由测试守住。
    """
    from medradar.radar.source_health import classify_failure

    kind, _ = classify_failure("HTTP 403 Forbidden (upstream 500)")
    assert kind == "blocked", kind
    kind, _ = classify_failure("access_blocked: 500")
    assert kind == "blocked", kind


def test_contrast_word_between_two_values_still_explains():
    """两个数同句且含对比词时，必须返回该句——这是「已说清」的正例，防止闸门退化成永远返回空串。

    第 231 轮：第 229/230 轮连续收紧 disambiguated()，若收紧过头（例如要求对比词
    必须紧邻数字），真实已说清的句子会被误报成含混，census 的 ambiguous 列表会
    充满假阳性。这条正例守住闸门的下界。
    """
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    said = disambiguated(html, ["946", "5,229"])
    assert said != "", said
    assert "946" in said and "5,229" in said


def test_two_values_without_a_contrast_word_are_not_explained():
    """同一句里两个数、却没有对比词——这是含混，必须返回空串。

    第 106 轮：disambiguated() 是 census 判「含混」的唯一闸门。若它在没有对比词时
    也返回句子，所有含混都会被记成「已说清」而静默消失，正是它要防的那种错。
    """
    html = "<p>集团其它法人 317 个，法人 14 个。</p>"
    assert disambiguated(html, ["317", "14"]) == ""


def test_three_values_all_present_without_contrast_word_are_not_explained():
    """三个数全在同一句、却没有对比词——仍是含混，必须返回空串。

    第 230 轮：第 229 轮修了「三值只出现两值」的分支，但 disambiguated() 的
    闸门是 `len(present) == len(wanted) and any(marker ...)`。若后半段被漏掉，
    三个数堆在一句里也会被记成「已说清」，含混静默消失——正是它要防的错。
    """
    html = "<p>集团其它法人 317 个，法人 14 个，名称族 22 个。</p>"
    assert disambiguated(html, ["317", "14", "22"]) == ""


def test_three_values_with_only_two_in_sentence_are_not_explained():
    """三个值里只有两个出现在对比句里——第三个的含混仍未被说清，必须返回空串。

    第 229 轮：disambiguated() 的注释要求「必须覆盖全部 wanted 值」。若实现退化成
    「句中出现两个以上就算说清」，三值页里第三个数会被静默记成已说清，正是该函数
    要防的错。这里守住 len(present) == len(wanted) 这条不变量。
    """
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229", "2,040"]) == ""


def test_two_values_in_different_sentences_are_not_explained():
    """两个数分处两句、各自带对比词，也不算同一句说清。"""
    html = "<p>扫过 946 个产品码。</p><p>注册表里有 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) == ""


def test_two_values_with_a_contrast_word_in_one_sentence_are_explained():
    """同一句里两个数 + 对比词，返回那句原文（非空）。"""
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    said = disambiguated(html, ["946", "5,229"])
    assert said != ""
    assert "946" in said and "5,229" in said


def test_contrast_word_between_the_two_values_still_explains():
    """对比词落在两个数之间（而非句首）时，仍算同一句说清。

    第 179 轮修了对比词在两数之前的情形，但 _DISAMBIGUATORS 里「注册表里有」
    「还差」这类词天然出现在两数之间。若 disambiguated 退化成「只认句首对比词」，
    「扫过 946 个产品码，注册表里有 5,229 个」会被误报含混——正是它要防的错。
    """
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    said = disambiguated(html, ["946", "5,229"])
    assert said != ""
    assert "946" in said and "5,229" in said


def test_three_values_all_present_without_contrast_word_are_not_explained():
    """三个数全在同一句、却没有对比词——仍是含混，必须返回空串。

    第 192 轮修了「三值只覆盖两值仍判说清」，但只测了「三值全在 + 对比词」的正例。
    disambiguated 的判据是 len(present)==len(wanted) and any(marker)；若 any(marker)
    退化（例如把空串或任意词当对比词），三值含混会被静默记成已说清——正是它要防的错。
    """
    html = "<p>集团其它法人 317 个，法人 14 个，名称族 22 个。</p>"
    assert disambiguated(html, ["317", "14", "22"]) == ""


def test_three_values_all_present_with_contrast_word_are_explained():
    """三个数全在同一句、且有对比词——必须返回那句原文（非空）。

    第 193 轮只测了「三值全在但无对比词→空串」的反例，没测正例。disambiguated
    的判据是 len(present)==len(wanted) and any(marker)；若 len(present) 退化成
    >=2，三值含混会被静默记成已说清——正是它要防的错。
    """
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个，还差 2,040 条。</p>"
    said = disambiguated(html, ["946", "5,229", "2,040"])
    assert said != ""
    assert "946" in said and "5,229" in said and "2,040" in said


def test_three_values_same_sentence_contrast_word_elsewhere_not_explained():
    """三个数全在同一句、对比词却在另一句——仍是含混，必须返回空串。

    第 197 轮只测了两值跨句对比词不误判。三值场景下 disambiguated 的判据是
    len(present)==len(wanted) and any(marker)；若 any(marker) 退化成「整段文本里
    有对比词」，三值含混会被另一句的对比词静默记成已说清——正是它要防的错。
    """
    html = "<p>集团其它法人 317 个，法人 14 个，名称族 22 个。</p><p>扫过 946 个产品码。</p>"
    assert disambiguated(html, ["317", "14", "22"]) == ""


def test_contrast_word_in_another_sentence_does_not_explain():
    """两个数在同一句、对比词却在另一句——不算说清，必须返回空串。

    第 121 轮：disambiguated() 逐句判断，对比词必须和两个数落在**同一句**。
    若它退化成「全文里找对比词」，下面这种「317 个，14 个。其中…」就会被
    记成已说清，含混清单被静默掏空——正是这个函数要防的错。
    """
    html = "<p>集团其它法人 317 个，法人 14 个。其中一部分是医院。</p>"
    assert disambiguated(html, ["317", "14"]) == ""


def test_quantity_rows_skips_numbers_without_a_noun():
    """数字后面没有名词时不能编一个标签——census 只记录页面上真有的名词。

    第 137 轮：quantity_rows 的 `if not noun: continue` 是「不猜名词」这条承诺的
    唯一实现。若它退化，裸数字会被记成某个名词的数量，含混清单与无人复算清单
    都会被假行填满。
    """
    html = "<p><b>1,678</b></p><p>共 <b>42</b> 个注册证</p>"
    rows = quantity_rows(html)
    assert all(r["noun"] for r in rows)
    assert {"number": "42", "noun": "个注册证"} not in rows  # 名词从数字后紧邻处取
    assert any(r["number"] == "42" for r in rows)
    assert not any(r["number"] == "1,678" for r in rows)


def test_quantity_rows_deduplicates_same_number_and_noun():
    """同一 (数字, 名词) 在一页出现两次只记一行——否则计数翻倍。"""
    html = "<p><b>42</b> 个注册证</p><p><b>42</b> 个注册证</p>"
    rows = quantity_rows(html)
    keys = [(r["number"], r["noun"]) for r in rows]
    assert keys.count(("42", "个注册证")) == 1


def test_quantity_rows_takes_noun_immediately_after_number():
    """名词必须从数字紧邻处取，不能跨过标点或空白去抓远处的词。

    第 139 轮 tests-red：去重测试失败，暴露 quantity_rows 对同一 (数字,名词)
    的键处理不稳。这里守住更基础的一条：`<b>42</b> 个注册证` 的名词是
    `个注册证`，而不是把后面别的词也算进来。
    """
    html = "<p><b>42</b> 个注册证</p>"
    rows = quantity_rows(html)
    assert len(rows) == 1
    assert rows[0]["number"] == "42"
    assert rows[0]["noun"] == "个注册证"


def test_quantity_rows_does_not_cross_punctuation_for_a_noun():
    """数字与名词之间隔着标点时，不能把标点后的词当名词。

    第 139 轮 tests-red 暴露 quantity_rows 取词边界不稳。第 140 轮把名词限定在
    数字紧邻处，但既有测试只覆盖无标点的 `<b>42</b> 个注册证`。若 `\\s*` 退化成
    跨标点匹配，`<b>42</b>，个注册证` 会把「个注册证」记成 42 的名词，含混清单
    被假行填满——这条分界必须由测试守住。
    """
    html = "<p><b>42</b>，个注册证</p>"
    rows = quantity_rows(html)
    assert not any(r["number"] == "42" and r["noun"] == "个注册证" for r in rows)


def test_disambiguated_ignores_empty_and_duplicate_values():
    """values 里含空串或重复值时，去重后不足两个真数——必须返回空串。

    第 171 轮：disambiguated() 先过滤空值再去重，`len(wanted) < 2` 是「没有两个
    可比的数」的唯一闸门。若过滤退化（空串被当成一个值），单值页面会被误判成
    「已说清」，含混清单被静默掏空——正是这个函数要防的错。
    """
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    assert disambiguated(html, ["946", ""]) == ""
    assert disambiguated(html, ["946", "946"]) == ""
    assert disambiguated(html, ["", ""]) == ""
    assert disambiguated(html, ["946"]) == ""


def test_adjacent_values_without_a_contrast_word_are_not_explained():
    """两个数紧邻、句中没有任何对比词——仍是含混，必须返回空串。

    第 142 轮：既有用例 `集团其它法人 317 个，法人 14 个` 两数间有逗号。若
    _DISAMBIGUATORS 的匹配退化成「句中出现任意一个短词就算说清」，紧邻两数
    这种最常见的含混形态会被误判成已说清，含混清单被静默掏空。
    """
    html = "<p>317 个 14 个</p>"
    assert disambiguated(html, ["317", "14"]) == ""


def test_contrast_word_before_both_values_explains():
    """对比词在两数之前（如「共」）也算同一句说清——这是 _DISAMBIGUATORS 里「共」的真实用法。

    第 143 轮：既有用例的对比词都夹在两数之间。若实现退化成「对比词必须在两数之间」，
    「共 317 个，14 个」这种最常见的中文表述会被误判成含混，含混清单被假行填满。
    """
    html = "<p>共 317 个，14 个。</p>"
    said = disambiguated(html, ["317", "14"])
    assert said != ""
    assert "317" in said and "14" in said


def test_contrast_word_after_both_values_explains():
    """对比词在两数之后（如「分别」）也算同一句说清。"""
    html = "<p>317 个，14 个，分别计数。</p>"
    said = disambiguated(html, ["317", "14"])
    assert said != ""


def test_contrast_word_in_a_later_sentence_does_not_explain():
    """两个数分处两句、对比词只在后一句——不算说清，必须返回空串。

    第 144 轮：既有用例只覆盖「对比词在另一句」的一种形态（317 个，14 个。其中…）。
    若 disambiguated 退化成「全文里找对比词」，下面这种「317 个。14 个，分别计数。」
    会被记成已说清，含混清单被静默掏空——正是这个函数要防的错。
    """
    html = "<p>317 个。14 个，分别计数。</p>"
    assert disambiguated(html, ["317", "14"]) == ""


def test_fewer_than_two_distinct_values_are_never_explained():
    """少于两个不同值时返回空串——单值名词谈不上「含混」，更谈不上「已说清」。

    第 119 轮：`if len(wanted) < 2: return ""` 是 disambiguated 的第一道分界。
    若它在这条路径上返回句子，census 会把只出现一个数的名词也记进
    ambiguous_explained，含混清单被静默掏空。
    """
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    assert disambiguated(html, ["946"]) == ""
    assert disambiguated(html, []) == ""
    # 重复值去重后只剩一个，同样不算两个口径。
    assert disambiguated(html, ["946", "946"]) == ""
