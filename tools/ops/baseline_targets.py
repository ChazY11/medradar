"""基准条目的「标的」是不是一个实体名——发现率分母的守门人。

为什么要有这一条（2026-12-18 实测）
-----------------------------------
`data/baseline/events_baseline.jsonl` 当时 **11 条**，`baseline_audit.py` 把 11 条全部算进发现率的
分母（输出「holdout 0/11 = 0.0%」）。逐条看标的名，其中 **4 条不是公司**，是抽取器从句子中间剪下来的短语：

    Integra LifeSciences  → the product rights
    Glaukos               → certain real property adjacent
    LivaNova              → by a third party
    Integra LifeSciences  → all

它们永远匹配不上任何一条事件——因为「我们没发现」的原因不是雷达慢，是**基准里那一行根本没写标的**。
把这类行留在分母里，就是把基准自己的缺口报成我们的漏报，和目标函数上那个数（发现率）直接相关：
4 条垃圾 + 2 条同一笔交易的两种写法（`Vivasure` / `Vivasure Medical Limited`、`View Point` /
`View Point Medical`）= 11，而真实可匹配的交易是 **5 笔**。

同一判据要生效两次：**写入**（`build_baseline._clean` 不再把这类行写进去）与**读入**
（`baseline_audit._incomplete` 把它们挡在分母之外，旧文件、手改的行也挡得住）。
判据写两份就会漂——这个仓库已经因为抄第二份名单（`baseline_audit` 里那份写死的 10 家监测企业）吃过一次——所以写在这里一次，两边 import。

判据只有两条，都可以一眼复核：

* **必须含至少一个大写字母**（或含中文字符——中文名字没有大小写，不适用这条）：
  `the product rights` / `certain real property adjacent` / `by a third party` / `all` 都没有；
  `Vivasure Medical Limited`、`Versah LLC …`、`iRhythm` 都有；
* **以虚词/量词开头、且下一个词不是专名**（`the` `a` `an` `all` `certain` `such` `by` …）：
  `All of the assets of the Company` 是句子（`of` 小写），`All` 是量词。

**第二条 2026-12-18 收窄过一次**：原先是「以虚词开头就拒绝」，于是
`The Cooper Companies`（真实的械企全称）与测试里的 `Some Target` 都被当成句子碎片挡在分母之外——
那是把一个英文公司名里很常见的冠词读成碎片。收窄后只要**下一个词本身是专名**（大写或数字开头，
如 `The Cooper Companies`、`The 3M Company`）就收下；`the product rights` 这种整串小写的句子仍被第一条
和后一条同时挡住。宁可放过一条脏的，也不要把一条真的公司名当成句子碎片丢掉。

`same_deal()` 与 `same_target()` 是同一件事的另一半：**同一笔交易的两种写法只占一格分母**。
"""
from __future__ import annotations

import re
from datetime import date

#: 以这些词开头的「标的」可能是句子，不是对手方。只收虚词/量词，不收行业词（`Medical`、`Health` 等可以是名字的一部分）。
LEADING_FUNCTION_WORDS = frozenset({
    "the", "a", "an", "all", "any", "some", "such", "certain", "each", "every", "both", "either",
    "its", "their", "our", "his", "her", "this", "these", "those", "there", "here",
    "by", "of", "and", "or", "for", "to", "in", "on", "at", "as", "with", "from", "into", "within",
})

#: 公司名里常见、对「是不是同一家」没有区分度的后缀（去重的键上剥掉）。
_ENTITY_SUFFIXES = (
    "and its wholly owned subsidiaries", "and its subsidiaries", "and subsidiaries",
    "incorporated", "inc", "corporation", "corp", "company", "co", "limited", "ltd", "llc", "llp", "lp",
    "plc", "gmbh", "ag", "sa", "sas", "sarl", "nv", "bv", "ab", "spa", "kk", "pte", "pty",
)

#: 两行基准什么时候算同一笔交易：事件日期相差不超过这个天数。与 `baseline_audit.matches` 的匹配窗口同一条规则。
DEAL_WINDOW_DAYS = 60

_CJK = re.compile(r"[\u4e00-\u9fff]")
_WORD_SPLIT = re.compile(r"[\s,;:]+")
_TRIM = ".,;:\"'“”‘’()[]"


def names_a_company(name: object) -> bool:
    """这个「标的名」看起来是一个实体名吗？空值、句子碎片 -> False。

    `the product rights`、`certain real property adjacent`、`by a third party`、`all` 都是 False；
    `Vivasure Medical Limited`、`Versah LLC and its wholly owned subsidiaries`、`iRhythm`、
    `The Cooper Companies`、`新光维医疗` 都是 True。
    """
    text = str(name or "").strip().strip("\"'“”‘’()[]")
    if not text:
        return False
    if _CJK.search(text):
        # 中文名字没有大小写：大小写那条判据不适用，只剩「不以虚词开头」——中文里也不按空格分词，直接收下。
        return True
    if not any(character.isupper() for character in text):
        return False
    words = [word.strip(_TRIM) for word in _WORD_SPLIT.split(text) if word.strip(_TRIM)]
    if words[0].lower() in LEADING_FUNCTION_WORDS:
        # 冠词/量词开头**不一定**是句子：`The Cooper Companies`、`The 3M Company` 都是真名。
        # 只有当下一个词不是专名（或根本没有下一个词，如 `all`）时，才当它是句子碎片。
        if len(words) < 2 or not (words[1][:1].isupper() or words[1][:1].isdigit()):
            return False
    return True


#: 月份全称/缩写。抽取器会把「时间短语」当标的：`in September 2020`、`on January 1`——它们不是公司，
#: 但通过了 `names_a_company`（`September`、`January` 都是大写开头的专名形态）。
_MONTHS = frozenset({
    "january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
    "november", "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
})

#: 行首的限定语（不分大小写剥掉）：`privately held Cubicure GmbH`。
_LEADING_NOISE = ("privately held", "privately-held", "privately owned", "publicly traded", "publicly-held")

#: 行首介词（**只剥小写的**）：`in September 2020`、`on January 1`。大写的 `In …` 可能是公司名，不剥。
_LEADING_PREPOSITIONS = ("in ", "on ", "by ", "from ", "during ", "under ", "since ", "until ", "as of ")

#: 尾部从句的起点：`Hillrom for a purchase price of $10`、`AMF Medical under the terms`、
#: `MediFox-Dan Investment GmbH and its subs`。切到这些词之前为止。
_CLAUSE_BREAKS = (" for ", " under the terms", " pursuant to", " in connection with", " including ",
                  " as part of", ", which", " and its subs")


def clean_target_name(name: object) -> str:
    """把一个抽出来的「标的名」修剪成实体名：去掉行首限定语与尾部从句，只做形态修剪，不猜。

    实测（2026-12-18，把基准的申报窗口从 3 份季报放到 8 份季报 + 3 份年报之后，33 条里至少 6 条是这种）：

        privately held Cubicure GmbH for total purchase price of …   ->  Cubicure GmbH
        AMF Medical under the terms                                  ->  AMF Medical
        Hillrom for a purchase price of $10 …                        ->  Hillrom
        in September 2020 / on January 1                             ->  ``（时间短语，不是公司）

    为什么这关系到目标函数：这些行留在分母里，每一条都**永远匹配不上**（事件库里不会有标的名叫
    `in September 2020`），于是发现率被自己基准的噪声压低——与 2026-12-18 上一轮那 4 条句子碎片同一个病。

    修完仍要过 `names_a_company`：`the product rights` 这种整串小写的句子没有被这里改成公司名。
    """
    text = " ".join(str(name or "").replace("\u2019", "'").split())
    text = text.strip(" .,;:\"\u201c\u201d\u2018\u2019()[]")
    if not text:
        return ""
    changed = True
    while changed and text:
        changed = False
        lowered = text.lower()
        for prefix in _LEADING_NOISE:
            if lowered.startswith(prefix):
                text = text[len(prefix):].strip(" .,;:-\u2014")
                changed = True
                break
        if changed:
            continue
        for prefix in _LEADING_PREPOSITIONS:  # 小写才剥：`In Vivo Therapeutics` 不被动
            if text.startswith(prefix):
                remainder = text[len(prefix):].strip(" .,;:-")
                head = next((word.strip(_TRIM) for word in _WORD_SPLIT.split(remainder)
                             if word.strip(_TRIM)), "")
                if not head or head.lower() in LEADING_FUNCTION_WORDS:
                    # `by the Company`、`from the NuVasive Merger`：剥掉介词**后面还是虚词开头**，
                    # 那就是句子碎片，不是公司名。返回 `` 让 `names_a_company` 挡住它——
                    # 不修这一条，`by the Company` 会被修成 `the Company`，而下游那条「冠词后面是专名就收下」
                    # 的规则（为 `The Cooper Companies` 开的）会把它当成公司名收进分母（2026-12-18 实测 3 条）。
                    return ""
                text = remainder
                changed = True
                break
    lowered = text.lower()
    for marker in _CLAUSE_BREAKS:
        index = lowered.find(marker)
        if index > 0:
            text = text[:index].strip(" .,;:-\u2014")
            lowered = text.lower()
    words = [word.strip(_TRIM) for word in _WORD_SPLIT.split(text) if word.strip(_TRIM)]
    if not words:
        return ""
    if words[0].lower() in _MONTHS:  # `September 2020`、`January 1`——时间短语，不是对手方
        return ""
    if all(word.isdigit() for word in words):
        return ""
    return text


def target_key(name: object) -> str:
    """去重键：小写、剥掉公司后缀与尾部限定语、剥掉行首冠词 `the`，压掉多余空格。

    `Vivasure Medical Limited` -> `vivasure medical`；`Vivasure` -> `vivasure`（前者以前者开头，见 `same_target`）。
    `Versah LLC and its wholly owned subsidiaries` -> `versah`。
    `the Aliso Building` -> `aliso building`（与 `Aliso Building` 同一个键，见 `matches_target` 的说明）。
    """
    text = str(name or "").strip().lower()
    text = re.sub(r"[^0-9a-z\u4e00-\u9fff&+ ]+", " ", text)
    words = [word for word in text.split() if word]
    if words and words[0] == "the" and len(words) > 1:
        # 行首冠词不是公司名的一部分：基准里写着 `the VI Business`，事件库里写着 `VI Business`（或反过来）
        # 是同一家。只剥 `the`，不剥 `The Cooper Companies` 里的——剥了之后 `cooper companies`
        # 与 `the cooper companies` 键相同，两种写法仍然对得上。
        words = words[1:]
    changed = True
    while changed and words:
        changed = False
        joined = " ".join(words)
        for suffix in _ENTITY_SUFFIXES:
            if joined.endswith(" " + suffix):
                words = joined[: -(len(suffix) + 1)].split()
                changed = True
                break
    return " ".join(words)


def same_target(left: object, right: object) -> bool:
    """两个标的名指的是同一家吗——归一后的键相同，或其中一个是另一个的前缀（`view point` ⊂ `view point medical`）。

    前缀要求至少 4 个字符，免得 `a` 把什么都吞掉；`view point`（10）与 `vivasure`（8）都过线。
    """
    a, b = target_key(left), target_key(right)
    if not a or not b:
        return False
    if a == b:
        return True
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    return len(shorter) >= 4 and longer.startswith(shorter)


def matches_target(left: object, right: object) -> bool:
    """事件库里的标的名与基准里的标的名指的是同一家吗——**匹配**用的判据，比 `same_target` 多一条。

    `canonical()` 归一后相等 **或** `same_target()`（`target_key` 相等/前缀）。两条都要，因为两套归一
    各去掉一部分词，谁也不是谁的超集：

    * 事件侧与基准侧只差行首冠词或公司后缀（`the Aliso Building` / `Aliso Building`、
      `Versah LLC and its wholly owned subsidiaries` / `Versah LLC`、`Novastep SAS` / `Novastep`、
      `LimFlow S` / `LimFlow`、`LimaCorporate S` / `LimaCorporate`）——`target_key` 管；
    * 只差 `canonical` 认得而 `target_key` 不认得的那两个词的差异，如 `Access Point Technologies EP`
      / `Access Point EP`（`canonical` 去掉 `technologies`，`target_key` 不去）——`canonical` 管。

    2026-12-18 实测（`data/baseline/events_baseline_118.jsonl`，46 行）：**8 行**（17%）的标的名有上面这类
    另一种写法；只按 `canonical` 精确相等去匹配时，事件库即使记了这笔交易也会被判成「未发现」——
    目标函数上那个数被自己基准的写法压低。`baseline_audit.matches()` 用的是这一条；
    写法必须是**对称**的，否则同一对名字换个方向就换结论。
    """
    if same_target(left, right):
        return True
    first, second = canonical_name(left), canonical_name(right)
    return bool(first) and first == second


def canonical_name(name: object) -> str:
    """`medradar.intelligence.events.entity_alias.canonical`——中英文别名表 + 后缀归一。"""
    from medradar.intelligence.events.entity_alias import canonical

    return canonical(str(name or ""))


def same_deal(left: object, right: object) -> bool:
    """两个事件日期算不算同一笔交易：都解析得出就要求相差 ≤`DEAL_WINDOW_DAYS` 天，
    有一方缺失/解析不了时只看名字（调用方已经比过 `same_target`）。

    少了这条，「同一家企业的两笔真交易」会被 `same_target` 的前缀判据并成一笔——
    `View Point` 2026-04 与 `View Point Medical` 2027-01 是两笔，不是一笔。
    """
    if not left or not right:
        return True
    try:
        first = date.fromisoformat(str(left)[:10])
        second = date.fromisoformat(str(right)[:10])
    except ValueError:
        return True
    return abs((first - second).days) <= DEAL_WINDOW_DAYS


def same_deal_rows(company_a: object, target_a: object, date_a: object,
                   company_b: object, target_b: object, date_b: object) -> bool:
    """两行基准是不是同一笔交易：同一收购方（归一后相等）+ `same_target` + `same_deal`。

    2026-12-18 加一条：同一收购方 + **归一后完全相同的标的名**（`target_key` 相等，不是前缀）→ 同一笔，
    **不再看日期窗口**。实测 `data/baseline/events_baseline_118.jsonl`（46 行，118 家独立企业）里有 3 对：

        Stereotaxis, Inc. → Access Point Technologies EP   2024-09-30 / 2024-12-31（92 天）
        Stereotaxis, Inc. → Robocath                       2026-04-14 / 2026-09-30（169 天）
        iRhythm Holdings → Vital Connect                   2026-08-05 / 2026-10-05（**61 天**）

    它们此前各占两格分母：46 行报成 40 笔，真实是 37 笔。三条里最短的一条差 61 天，只比 60 天窗口多一天
    ——窗口是随手定的口径，不是事实；同一家公司在同一批申报里把同一笔交易写成「公告日」与「交割日」
    （或 8-K 一份、10-Q 一份）比「同一家把同一家公司买下来两次」常见得多。
    并掉之后**仍然量得到**这笔交易（组里两行的日期都拿去匹配，任一条 ±60 天命中即可），
    而按两笔算会把这一笔的权重翻倍、把 37 笔的分母虚报成 40 笔。

    前缀写法（`View Point` / `View Point Medical`）**不**适用这条：那两个键不同，仍要日期相差 ≤60 天
    才算同一笔——`tests/test_baseline_targets_and_deal_grouping.py` 里
    `test_two_real_deals_far_apart_in_time_both_stay_in_the_denominator` 守着它。
    """
    if _company_key(company_a) != _company_key(company_b) or not _company_key(company_a):
        return False
    if not same_target(target_a, target_b):
        return False
    if target_key(target_a) == target_key(target_b):
        return True
    return same_deal(date_a, date_b)


def ambiguous_deals(deals: list[list[dict]]) -> list[list[list[dict]]]:
    """同一收购方、事件日期相差 ≤`DEAL_WINDOW_DAYS`、但**不是**同一笔（标的名不是同一家）——机器判不了。

    这些组**不进发现率的分母**，也不算我们的漏报，而是单列一节要人判：它们要么是同一笔交易在两个申报里
    写了两个不同的对手方名（实测 2026-12-18：`Haemonetics → Advanced Cooling Therapy` 与
    `Haemonetics → Attune Medical` 同为 2024-03-05，Attune Medical 正是 Advanced Cooling Therapy 改名后的公司），
    要么真是同一家的两笔交易。把机器猜的结果放进分母，发现率就是编的；
    把它们当两笔算，分母就虚增一倍。`deals` 是 `baseline_audit.group_deals()` 的输出（一组 = 一笔）。

    有一方没有事件日期时判不了，**不**并成一组——宁可多算一笔，也不要凭缺失的日期把两笔并成一笔。
    """
    parent = list(range(len(deals)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(first: int, second: int) -> None:
        root_first, root_second = find(first), find(second)
        if root_first != root_second:
            parent[max(root_first, root_second)] = min(root_first, root_second)

    for first in range(len(deals)):
        head_first = deals[first][0]
        for second in range(first + 1, len(deals)):
            head_second = deals[second][0]
            if _company_key(head_first.get("company")) != _company_key(head_second.get("company")):
                continue
            if not _company_key(head_first.get("company")):
                continue
            date_a, date_b = head_first.get("event_date"), head_second.get("event_date")
            if not date_a or not date_b:
                continue
            if same_deal(date_a, date_b):  # 名字相同的同一笔早已被 group_deals 并掉了，剩下的是不同对手方
                union(first, second)
    clusters: dict[int, list[list[dict]]] = {}
    for index, deal in enumerate(deals):
        clusters.setdefault(find(index), []).append(deal)
    return [group for group in clusters.values() if len(group) > 1]


def _company_key(name: object) -> str:
    """收购方比较用的键：小写、压空格（与 `build_baseline._clean` 原来用的 `company.lower()` 一致，
    只是把多余空白也压掉，免得 `ResMed ` 与 `ResMed` 变成两家）。"""
    return " ".join(str(name or "").lower().split())
