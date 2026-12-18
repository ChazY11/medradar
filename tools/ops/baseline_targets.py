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


def target_key(name: object) -> str:
    """去重键：小写、剥掉公司后缀与尾部限定语，压掉多余空格。

    `Vivasure Medical Limited` -> `vivasure medical`；`Vivasure` -> `vivasure`（前者以前者开头，见 `same_target`）。
    `Versah LLC and its wholly owned subsidiaries` -> `versah`。
    """
    text = str(name or "").strip().lower()
    text = re.sub(r"[^0-9a-z\u4e00-\u9fff&+ ]+", " ", text)
    words = [word for word in text.split() if word]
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
    """两行基准是不是**同一笔交易的两种写法**：同一收购方（归一后相等）+ `same_target` + `same_deal`。"""
    if _company_key(company_a) != _company_key(company_b) or not _company_key(company_a):
        return False
    return same_target(target_a, target_b) and same_deal(date_a, date_b)


def _company_key(name: object) -> str:
    """收购方比较用的键：小写、压空格（与 `build_baseline._clean` 原来用的 `company.lower()` 一致，
    只是把多余空白也压掉，免得 `ResMed ` 与 `ResMed` 变成两家）。"""
    return " ".join(str(name or "").lower().split())
