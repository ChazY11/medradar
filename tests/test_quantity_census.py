"""普查工具只做三件事：列出数量、标出谁在复算、标出同一名词多值。

它**不判断数字真假**——那是 basis_check 的事。这条界线要写进测试，
否则下一个人会以为这份清单等于「都核对过了」。
"""

from __future__ import annotations

from tools.ops.quantity_census import checked_nouns, quantity_rows


def test_bold_quantities_keep_their_noun():
    html = '<td><b>1,678</b> 在研试验</td><td><b>98,258</b> 台器械</td>'
    rows = quantity_rows(html)
    pairs = {(r["number"], r["noun"]) for r in rows}
    assert ("1,678", "在研试验") in pairs
    assert ("98,258", "台器械") in pairs


def test_a_quantity_without_a_noun_is_skipped_not_guessed():
    rows = quantity_rows('<td><b>42</b></td>')
    assert rows == []


def test_the_same_pair_is_counted_once_per_page():
    """同一 (number, noun) 在一页里出现两次只算一次——否则 unchecked 会被重复计入，
    「无人复算 N 个」这个数字就虚高。"""
    html = '<b>1,678</b> 在研试验 <b>1,678</b> 在研试验'
    rows = quantity_rows(html)
    assert [r for r in rows if r["noun"] == "在研试验"] == [
        {"number": "1,678", "noun": "在研试验", "strong": "yes"}
    ]


def test_plain_quantities_are_found_without_bold():
    """非粗体的数量也要进普查（_PLAIN 路径），否则页面上大半数量被漏掉。"""
    rows = quantity_rows('<p>共 5,229 个注册名</p>')
    assert {"number": "5,229", "noun": "个注册名", "strong": "no"} in rows


def test_checked_nouns_are_read_from_the_checker_itself():
    import pathlib

    basis = pathlib.Path(__file__).resolve().parents[1] / "tools" / "basis_check.py"
    nouns = checked_nouns(basis)
    # basis_check 的词典里有这些名词；它没有「在研试验」这个写法（那是页面的词，
    # 检查器用的是「试验拆分」那一组）——所以普查会把「在研试验」标成「无人复算」。
    # 这不是 bug：**标出来正是它的用途**。
    assert "个法人" in nouns or "台器械" in nouns
    assert "在研试验" not in nouns


def test_the_census_does_not_claim_to_verify_numbers():
    import pathlib

    source = (pathlib.Path(__file__).resolve().parents[1] / "tools" / "ops" / "quantity_census.py").read_text(encoding="utf-8")
    assert "does not decide whether a number is true" in source


def test_a_missing_checker_yields_no_nouns_not_an_exception():
    """basis 文件读不到时 checked_nouns 必须返回空集（OSError 分支），
    好让 main() 的 MIN_CHECKED_NOUNS 护栏拦住「无人复算全是假的」。"""
    import pathlib

    missing = pathlib.Path(__file__).resolve().parent / "__no_such_basis__.py"
    assert not missing.exists()
    assert checked_nouns(missing) == set()


def test_the_min_checked_nouns_guard_still_exists():
    """MIN_CHECKED_NOUNS 护栏必须还在，且 main() 真的用它拦「名词太少」。

    第 18 轮加这条护栏时漏了常量定义，main() 一跑就 NameError；若有人再删掉常量
    或删掉 main() 里的 `len(covered) < MIN_CHECKED_NOUNS` 分支，检查器路径写错时
    「无人复算 N 个」会静默变成全量，普查就失去意义。"""
    import pathlib

    from tools.ops import quantity_census

    assert quantity_census.MIN_CHECKED_NOUNS >= 5
    source = (pathlib.Path(__file__).resolve().parents[1] / "tools" / "ops" / "quantity_census.py").read_text(encoding="utf-8")
    assert "len(covered) < MIN_CHECKED_NOUNS" in source
    assert "return 3" in source

def test_two_bases_in_one_sentence_are_not_ambiguous():
    """第 291 轮实测：`/sources` 上「扫过 946 个产品码，注册表里有 5,229 个」被旧版报成含混，
    而它恰恰把两个口径说清了。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p>扫过 <b>946</b> 个产品码，注册表里有 <b>5,229</b> 个</p>"
    assert disambiguated(html, ["946", "5,229"])


def test_a_bare_pair_with_no_contrast_stays_ambiguous():
    from tools.ops.quantity_census import disambiguated

    html = "<p><b>14</b> 个法人；<b>22</b> 个 DUNS</p>"
    # 「14 个法人」与「22 个 DUNS」是不同名词，本函数只判断同名词的多值；
    # 同一句话没有任何对比词时，返回空串 = 仍需人读。
    assert disambiguated(html, ["14", "22"]) == ""


def test_same_noun_two_values_without_contrast_stays_ambiguous():
    """同一名词在一句里出现两个值、却没有任何对比词时，必须返回空串——
    这正是「14 个法人 vs 22 个 DUNS」那类含混的形状，不能被当成已说清。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p><b>14</b> 个法人，<b>22</b> 个法人</p>"
    assert disambiguated(html, ["14", "22"]) == ""


def test_a_single_value_cannot_be_said_clear():
    """只有一个数时谈不上「对比说清」——即便句子里有对比词，也必须返回空串。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p>扫过 <b>946</b> 个产品码，注册表里有别的数</p>"
    assert disambiguated(html, ["946"]) == ""
    assert disambiguated(html, []) == ""


def test_two_values_in_separate_sentences_are_not_said_clear():
    """两个数分处两句、各自没有对比词时，不能拼成「说清」。

    disambiguated() 按句切分（_sentences），只在**同一句**里找两个值。若有人把它改成
    整页扫描，跨句拼合会把「946 个产品码。注册表里有 5,229 个」误判为已说清——
    这正是第 291 轮那类含混的形状。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p><b>946</b> 个产品码。注册表里有 <b>5,229</b> 个</p>"
    assert disambiguated(html, ["946", "5,229"]) == ""


def test_two_values_in_separate_sentences_are_not_said_clear():
    """两个数分处两句、各自没有对比词时，不能拼成「说清」。

    disambiguated() 按句切分（_sentences），只在**同一句**里找两个值。若有人把它改成
    整页扫描，跨句拼合会把「946 个产品码。注册表里有 5,229 个」误判为已说清——
    这正是第 291 轮那类含混的形状。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p><b>946</b> 个产品码。注册表里有 <b>5,229</b> 个</p>"
    assert disambiguated(html, ["946", "5,229"]) == ""


def test_contrast_word_in_one_sentence_does_not_clear_values_in_another():
    """对比词只出现在一句、两个值却分处两句时，不能算说清。

    disambiguated() 逐句判断：对比词与两个值必须**同句**。若有人改成整页扫描，
    「扫过 946 个产品码。注册表里有 5,229 个」会被误判为已说清——这正是第 291 轮
    那类含混的形状，含混数字就漏检。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p>扫过 <b>946</b> 个产品码。注册表里有 <b>5,229</b> 个</p>"
    assert disambiguated(html, ["946", "5,229"]) == ""


def test_contrast_word_must_share_the_sentence_with_both_values():
    """对比词只出现在一句、两个值分处两句时，不能算说清。

    disambiguated() 逐句判断：对比词与两个值必须**同句**。若有人改成整页扫描，
    「扫过 946 个产品码。注册表里有 5,229 个」会被误判为已说清——这正是第 291 轮
    那类含混的形状，含混数字就漏检。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p>扫过 <b>946</b> 个产品码。注册表里有 <b>5,229</b> 个</p>"
    assert disambiguated(html, ["946", "5,229"]) == ""


def test_contrast_word_in_sentence_without_second_value_does_not_clear():
    """对比词与第一个值同句、第二个值在另一句时，不能算说清。

    disambiguated() 逐句判断：同一句里必须同时出现两个值与至少一个对比词。
    若有人把 `len(present) >= 2` 放宽成「整页出现过两个值」，这句
    「扫过 946 个产品码。注册表里有 5,229 个」会被误判为已说清——
    这正是第 291 轮那类含混的形状，含混数字就漏检。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p>扫过 <b>946</b> 个产品码。另有 <b>5,229</b> 个注册名</p>"
    assert disambiguated(html, ["946", "5,229"]) == ""


def test_contrast_word_before_both_values_still_counts_as_said_clear():
    """对比词出现在两个值**之前**、且三者同句时，仍算说清。

    disambiguated() 用 `any(marker in sentence)` 判断，与对比词在值前还是值后无关。
    若有人把判断改成「对比词必须夹在两值之间」，这种已说清的句子会被误报为含混，
    含混清单虚高，人就得重读一遍本来已经说清的数字。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p>分别扫过 <b>946</b> 个产品码与 <b>5,229</b> 个注册名</p>"
    assert disambiguated(html, ["946", "5,229"])


def test_contrast_word_after_both_values_still_counts_as_said_clear():
    """对比词出现在两个值**之后**、且三者同句时，仍算说清。

    disambiguated() 用 `any(marker in sentence)` 判断，与对比词在值前还是值后无关。
    若有人把判断改成「对比词必须夹在两值之间」或「对比词必须在值前」，这种已说清的
    句子会被误报为含混，含混清单虚高，人就得重读一遍本来已经说清的数字。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p><b>946</b> 个产品码与 <b>5,229</b> 个注册名分别扫过</p>"
    assert disambiguated(html, ["946", "5,229"])


def test_contrast_word_after_both_values_still_counts_as_said_clear():
    """对比词出现在两个值**之后**、且三者同句时，仍算说清。

    disambiguated() 用 `any(marker in sentence)` 判断，与对比词在值前还是值后无关。
    若有人把判断改成「对比词必须夹在两值之间」或「对比词必须在值前」，这种已说清的
    句子会被误报为含混，含混清单虚高，人就得重读一遍本来已经说清的数字。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p><b>946</b> 个产品码与 <b>5,229</b> 个注册名分别扫过</p>"
    assert disambiguated(html, ["946", "5,229"])


def test_two_different_nouns_in_one_sentence_without_contrast_stay_ambiguous():
    """同一句里两个数、两个不同名词、没有任何对比词时，必须返回空串。

    这是「14 个法人 vs 22 个 DUNS」那类含混的另一种形状：数字同句出现，但
    没有「注册表里有 / 还差 / 分别」这类词把两个口径说清，仍需人读。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p><b>14</b> 个法人，<b>22</b> 个 DUNS</p>"
    assert disambiguated(html, ["14", "22"]) == ""


def test_same_noun_two_values_in_one_sentence_without_contrast_stay_ambiguous():
    """同一名词在一句里出现两个值、却没有任何对比词时，必须返回空串。

    disambiguated() 的条件是 `len(present) >= 2 and any(marker in sentence)`。
    若有人把 `and` 改成 `or`（或删掉对比词判断），这句「14 个法人，22 个法人」
    会被误判为已说清——正是「14 个法人 vs 22 个 DUNS」那类含混的形状，含混数字就漏检。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p><b>14</b> 个法人，<b>22</b> 个法人</p>"
    assert disambiguated(html, ["14", "22"]) == ""


def test_stall_audit_structural_step_does_not_hide_a_real_stall():
    """结构性步骤（failure sweep / maude scope）与真停摆步骤同轮时，两者必须各归各位。

    audit() 的循环里 structural 分支用 `continue` 跳过 stalled 追加。若有人把它改成
    `break`，排在结构性步骤之后的真停摆步骤会被漏报；若删掉 `continue`，结构性步骤
    会进 stalled——第 57 轮那类「平就是对的」假警报就会重现。"""
    from tools import stall_audit

    fake = {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": [
            {"step": "failure sweep", "streak": 5, "counts": {"swept": 0, "pending": 0}},
            {"step": "preprints", "streak": 4, "counts": {"stored": 0}},
        ],
        "steps": [{"step": "failure sweep"}, {"step": "preprints"}],
    }

    import medradar.radar.nightly as nightly

    original = nightly.read
    nightly.read = lambda directory=None: fake
    try:
        result = stall_audit.audit("/nonexistent", nights=3)
    finally:
        nightly.read = original

    stalled_steps = {row["step"] for row in result["stalled"]}
    assert "failure sweep" not in stalled_steps
    assert "preprints" in stalled_steps
    assert result["verdict"] == "stalled"


def test_stall_audit_mixed_nights_keep_in_sync_and_stalled_apart():
    """同一轮里既有 gap==0 的已同步步骤、又有真停摆步骤时，两者必须各归各位。

    audit() 的循环里 in_sync 分支用 `continue` 跳过 stalled 追加。若有人把它改成
    `break`，后面的真停摆步骤会被漏报；若删掉 `continue`，gap==0 的步骤会同时进
    stalled——第 283 轮 11 晚假警报（索引完好却被判停摆）就会重现。"""
    from tools import stall_audit

    fake = {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": [
            {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 0}},
            {"step": "preprints", "streak": 5, "counts": {"stored": 0}},
        ],
        "steps": [{"step": "search index"}, {"step": "preprints"}],
    }

    import medradar.radar.nightly as nightly

    original = nightly.read
    nightly.read = lambda directory=None: fake
    try:
        result = stall_audit.audit("/nonexistent", nights=3)
    finally:
        nightly.read = original

    assert result["verdict"] == "stalled"
    assert [row["step"] for row in result["in_sync"]] == ["search index"]
    assert [row["step"] for row in result["stalled"]] == ["preprints"]


def test_stall_audit_gap_zero_is_in_sync_not_stalled():
    """`search index` 连续多晚 indexed:0 但 gap==0 时，是「已同步」不是「停了」。

    stall_audit.audit() 里 `if "gap" in counts and int(counts.get("gap") or 0) == 0`
    分支把这类步骤放进 in_sync 而非 stalled。若有人删掉这段或把判断写反，
    第 283 轮实测过的假警报（11 晚 indexed:0 被判停摆，而索引完好）会重现。
    这里用 monkeypatch 伪造夜间账本，直接验证 verdict 与 in_sync/stalled 的归属。"""
    from tools import stall_audit

    fake = {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": [
            {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 0}},
        ],
        "steps": [{"step": "search index"}],
    }

    import medradar.radar.nightly as nightly

    original = nightly.read
    nightly.read = lambda _d=None: fake
    try:
        result = stall_audit.audit("/nonexistent", nights=3)
    finally:
        nightly.read = original

    assert result["verdict"] == "ok", result
    assert result["stalled"] == [], result["stalled"]
    assert [r["step"] for r in result["in_sync"]] == ["search index"], result["in_sync"]


def test_stall_audit_gap_positive_still_stalls():
    """gap>0 且连续多晚无新增时，仍必须进 stalled——gap 分支不能把真停摆也放过。"""
    from tools import stall_audit

    fake = {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": [
            {"step": "search index", "streak": 5, "counts": {"indexed": 0, "gap": 42}},
        ],
        "steps": [{"step": "search index"}],
    }

    import medradar.radar.nightly as nightly

    original = nightly.read
    nightly.read = lambda _d=None: fake
    try:
        result = stall_audit.audit("/nonexistent", nights=3)
    finally:
        nightly.read = original

    assert result["verdict"] == "stalled", result
    assert [r["step"] for r in result["stalled"]] == ["search index"], result["stalled"]
    assert result["in_sync"] == [], result["in_sync"]


def test_networks_of_covers_all_six_networks_and_rejects_unknown():
    """networks_of 是页面判断「这条死源让哪块能力变空」的唯一依据。

    空源/未知源必须返回 []（否则空串会误命中某个网络，覆盖判断就错了）；
    六个网络名必须各能查到至少一个源（否则页面会把整块能力误报为空）。
    第 285 轮把 NETWORKS 定为唯一来源，运维工具反过来引用它——这里守住它。"""
    from medradar.radar.source_health import NETWORKS, networks_of

    assert networks_of("") == []
    assert networks_of("   ") == []
    assert networks_of("__no_such_source__") == []
    assert len(NETWORKS) == 6
    for name, members in NETWORKS.items():
        assert members, f"网络 {name} 没有任何源"
        for source in members:
            assert name in networks_of(source), f"{source} 查不到所属网络 {name}"


def test_classify_failure_prefers_blocked_over_upstream():
    """403 与 5xx 同时出现时，必须归为 blocked（对方拒绝我们），不是 upstream。

    classify_failure 先判 403/blocked 再判 _UPSTREAM_MARKERS。若有人调换顺序，
    「403 Forbidden; 503 Service Unavailable」会被误归为 upstream，页面就会
    让读者「等它」而不是「换通道或停用」，判断方向反了。"""
    from medradar.radar.source_health import classify_failure

    kind, _ = classify_failure("403 Forbidden; 503 Service Unavailable")
    assert kind == "blocked"


def test_networks_of_unknown_and_empty_source_returns_empty_list():
    """未知源与空源必须返回空列表——页面靠这个判断「这条死源让哪块能力变空」，
    若匹配放宽成子串或漏了 strip，空串会误命中某个网络，覆盖判断就错了。"""
    from medradar.radar.source_health import networks_of

    assert networks_of("") == []
    assert networks_of("   ") == []
    assert networks_of("no_such_source") == []


def test_every_network_has_at_least_one_source():
    """六个网络名各自必须能查到至少一个源。

    networks_of 是页面判断「这条死源让哪块能力变空」的唯一映射（NETWORKS）。
    若某个网络的成员被误删或改名，该网络会静默变成永远查不到源，
    页面就会把「这块能力没有源」和「这块能力的源都死了」混为一谈。"""
    from medradar.radar.source_health import NETWORKS, networks_of

    assert len(NETWORKS) == 6
    for name, members in NETWORKS.items():
        assert members, f"网络 {name} 没有任何源"
        for source in members:
            assert name in networks_of(source), f"{source} 查不到所属网络 {name}"


def test_classify_failure_403_is_blocked_not_ours():
    """403 / access_blocked / forbidden 必须归 blocked（对方拒绝我们），不能落到 ours。

    classify_failure 先查 blocked 再查 upstream 再兜底 ours；若顺序被改或标记被删，
    对方封禁会被页面写成「我们这边的问题」，运维就会去读自己的采集器。"""
    from medradar.radar.source_health import classify_failure

    assert classify_failure("HTTP 403 Forbidden")[0] == "blocked"
    assert classify_failure("access_blocked by vendor")[0] == "blocked"
    assert classify_failure("403")[0] == "blocked"


def test_classify_failure_503_is_upstream_not_ours():
    """503 / 429 / Timeout 必须归 upstream（等它），不能落到 ours。

    classify_failure 先查 blocked 再查 upstream 再兜底 ours；_UPSTREAM_MARKERS 若被删
    或大小写处理被改，上游故障会被页面写成「我们这边的问题」，运维就会去读采集器。"""
    from medradar.radar.source_health import classify_failure

    assert classify_failure("HTTP 503 Service Unavailable")[0] == "upstream"
    assert classify_failure("429 Too Many Requests")[0] == "upstream"
    assert classify_failure("request timed out")[0] == "upstream"


def test_classify_failure_empty_message_is_unknown_not_ours():
    """空原因必须归 unknown（没记录），不能落到 ours（我们坏了）。

    classify_failure 开头对空串/纯空白返回 ("unknown", "没有记录失败原因")。
    若这条判断被删，空原因会一路兜底成 ours，页面把「没记录原因」写成
    「我们这边的问题」，运维就会去读一个根本没报错的采集器。"""
    from medradar.radar.source_health import classify_failure

    assert classify_failure("")[0] == "unknown"
    assert classify_failure("   ")[0] == "unknown"
    assert classify_failure(None)[0] == "unknown"


def test_classify_failure_is_case_insensitive_for_word_markers():
    """大写/混合大小写的标记词也必须归类正确。

    classify_failure 对 blocked 用 `"access_blocked" in lowered`、对 upstream 用
    `marker.lower() in lowered`，两处都做了大小写归一。真实日志里常见
    `ACCESS_BLOCKED`、`Forbidden`、`SERVICE UNAVAILABLE`；若有人把归一去掉，
    这些会被兜底成 ours，页面把对方封禁/上游故障写成「我们这边的问题」。"""
    from medradar.radar.source_health import classify_failure

    assert classify_failure("ACCESS_BLOCKED by vendor")[0] == "blocked"
    assert classify_failure("Forbidden")[0] == "blocked"
    assert classify_failure("SERVICE UNAVAILABLE")[0] == "upstream"
    assert classify_failure("Request TIMED OUT")[0] == "upstream"


def test_contrast_word_in_one_sentence_does_not_clear_values_in_another():
    """对比词只出现在一句、两个值却分处两句时，不能算说清。

    disambiguated() 逐句判断：对比词与两个值必须**同句**。若有人改成整页扫描，
    「扫过 946 个产品码。注册表里有 5,229 个」会被误判为已说清——这正是第 291 轮
    那类含混的形状，含混数字就漏检。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p>扫过 <b>946</b> 个产品码。注册表里有 <b>5,229</b> 个</p>"
    assert disambiguated(html, ["946", "5,229"]) == ""


def test_a_value_that_is_a_substring_of_another_does_not_count_twice():
    """两个 wanted 值互为子串时，不能因为短值在长值里出现就凑成「两个都在」。

    disambiguated() 用 `v in sentence` 判断在场。若 wanted=["14", "1,4"]，
    句子里只有 "1,4" 时，"14" 并不在句里——但若有人把判断改成子串宽松匹配，
    单值会被数成两个，含混数字被误报成已说清。"""
    from tools.ops.quantity_census import disambiguated

    # 句子里只有 "1,4"，没有 "14"；即便带对比词，也只能算一个值在场。
    html = "<p>扫过 <b>1,4</b> 个产品码</p>"
    assert disambiguated(html, ["14", "1,4"]) == ""

    html = "<p>扫过 <b>1,4</b> 个产品码</p>"
    # 句里只有 "1,4"，"14" 不在其中；只有一个值在场，谈不上对比说清。
    assert disambiguated(html, ["14", "1,4"]) == ""

    # 句子里只有 "1,4"，没有 "14"；即便有对比词，也只能算一个值在场。
    html = "<p>扫过 <b>1,4</b> 个产品码</p>"
    assert disambiguated(html, ["14", "1,4"]) == ""

    html = "<p>扫过 <b>1,4</b> 个产品码，注册表里有别的</p>"
    assert disambiguated(html, ["14", "1,4"]) == ""


def test_substring_value_does_not_count_as_two_present():
    """wanted 里短值是长值子串时，句子里只有一个值不能凑成「两个都在」。

    disambiguated() 用 `v in sentence` 判断在场。若 wanted=["14", "1,4"]，
    句子里只有 "1,4" 时 "14" 并不在句里；若有人把判断改成宽松子串匹配，
    单值会被数成两个，含混数字被误报成已说清。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p>扫过 <b>1,4</b> 个产品码，注册表里有别的</p>"
    assert disambiguated(html, ["14", "1,4"]) == ""


def test_one_value_with_contrast_words_is_still_not_said_clear():
    """只有一个数、句子里却满是「分别 / 其中 / 共」这类对比词时，仍必须返回空串。

    disambiguated() 的下界是 len(present) >= 2：对比词再多，也得**两个数都在同一句**
    才算说清。若有人把条件放宽成 >= 1，单值页面会被误报成「已说清」，含混数字就漏检。"""
    from tools.ops.quantity_census import disambiguated

    html = "<p>其中 <b>946</b> 个产品码，分别来自注册表与扫描</p>"
    assert disambiguated(html, ["946"]) == ""
    assert disambiguated(html, ["946", "5,229"]) == ""
