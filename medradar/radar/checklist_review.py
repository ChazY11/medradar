"""Round 135: the 29 checks reviewed against the two rules in `docs/radar/CHECKLIST.md`.

Why a registry and not a heuristic
----------------------------------
Judging 「用结构选还是用文本选」 automatically would mean writing a text heuristic that decides whether a check is text-based - which is
rule A's mistake one level up. So the judgement is recorded by hand and the tool verifies only facts:

- every check in `selfcheck.CHECKS` appears exactly once (a check with no review is a gap, not a pass);
- every entry's `evidence` string occurs in the file the check runs.

A wrong judgement stays wrong; a **false claim about the code** cannot survive, because the evidence is checked every run. The first
version of this file named five checks that do not exist (`live breakage`, `map coverage`, …) and omitted `closure scan` - found by
cross-checking against `CHECKS` before anything shipped.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Review:
    check: str            # selfcheck item name, exactly as CHECKS spells it
    selects: str          # "结构" or "文本"
    unit: str             # "有" / "部分" / "无"
    evidence: str         # literal that must exist in the tool's source
    note: str = ""


REVIEWS: tuple[Review, ...] = (
    Review("deploy drift", "结构", "有", "manifest", "按清单逐文件比哈希，不是按内容猜"),
    Review("deploy stamp", "结构", "有", "DEPLOYED_SHA", "读一个文件的一个字段"),
    # Round 125: the two-hour sweep was installed and enabled, and nothing reported whether it swept. The judgement reads the ledger the sweep
    # itself writes - a structural read (one JSONL row per source per run), not a guess from "events stopped arriving", because a quiet two
    # hours and a stopped radar look identical from the outside.
    Review("event sweeps", "结构", "有", "events_scan.jsonl", "读账本里每源最后一次成功的时刻，超过三个周期即判停摆"),
    # Round 13: found by a real ENOSPC on 2026-12-04 — the site answered 200 while deploy and nightly writes were already failing.
    Review("disk headroom", "结构", "有", "disk_usage", "读文件系统自己的余量，阈值低于夜间一次重建所需（约 3 GB）"),
    # Round 18: proven by looking, not by assuming - there was no backup at all.
    Review("reference backup", "结构", "有", "SQLite format 3", "读文件头 + 查一行数，不跑十分钟的 integrity_check"),
    Review("ops doc", "结构", "有", "splice", "生成段与文档里那一段逐字比"),
    Review("host audit", "结构", "有", "listener", ""),
    # Round 46: added after four minutes of 500s that no hand check reproduced — every manual probe opened the store read-only, while the service
    # opens it write-capable and runs the schema check. This one takes the service's own path.
            Review("basis check", "结构", "有", "basis_check",
           "把页面渲染出的文字与库里的 SQL 各算一遍；不复用页面代码，共用代码会共用错误"),
    Review("stats parity", "结构", "有", "store_stats",
           "页面读的物化计数与库实时计数比对；快照新时容忍小漂移，旧了就是旧数"),
    Review("source parity", "结构", "有", "source_parity",
           "探针观测到的每个源，页面上都必须被提到；只比存在性，不比措辞"),
    Review("source freshness", "结构", "有", "KNOWN_DEAD",
           "读探针的 last.json：一个源今天新坏掉就红；2026-12-05 前已失效的记 K-23，不算新问题"),
Review("db open", "结构", "有", "PRAGMA user_version", "以服务的方式打开（读写连接 + schema 读），不是只读探测"),
    Review("store probe", "结构", "有", "SELECT", ""),
    Review("quiet report", "结构", "有", "sites", "按站点聚合，不经文本匹配"),
    Review("tool smoke", "结构", "有", "_cases", "用例表是数据，不是正则"),
    Review("closure scan", "结构", "有", "def ", "遍历名字定义，不是搜索字符串"),
    Review("population match", "结构", "有", "def ", "两侧都从库里重算"),
    Review("remeasured claims", "结构", "有", "MEASUREMENTS", ""),
    Review("budget constants", "结构", "有", "PAIRS", ""),
    Review("corrections doc", "结构", "有", "CORRECTIONS", ""),
    Review("claims covered", "结构", "有", "CLAIMS", ""),
    Review("preprints numbers", "结构", "有", "patterns()", "措辞来自 bodyless_text 模板，不是第二份正则"),
    # The one textual selection, and it is legitimate: the claim is about what a human reads in a comment.
    Review("entry plan", "文本", "部分", "INSTALL_IN_COMMENT", "正则从注释里取路径——被检查的对象本身就是文本"),
    Review("entry promote", "结构", "有", "APPLY_STEPS", ""),
    Review("check sensitivity", "结构", "有", "CHECKS", "条目表来自 selfcheck，不是手抄"),
    Review("night consistency", "结构", "有", "STEP_BY_LABEL", "中文标签到步骤名用显式映射"),
    Review("export parity", "结构", "有", "X-Medradar-Rows", "响应头是机器标记"),
    Review("patent numbers", "结构", "有", "medradar-count", "页面上的 <meta> 标记，不是正文"),
    Review("entry probe", "结构", "有", "vantage", ""),
    Review("truncation audit", "结构", "有", "TRIAGE", ""),
    Review("link audit", "结构", "有", "def ", ""),
    Review("pages warm", "结构", "有", "timeout", ""),
    Review("answer lanes", "结构", "有", "parse_lanes", ""),
    Review("export audit", "结构", "有", "identity", ""),
    Review("night verdict", "结构", "有", "done", ""),
    Review("stall audit", "结构", "有", "def ", ""),
    # Round 105: 第 104 轮的标记机制制造了一块 census 看不见的盲区（实测 183 格）。评审要回答的是"它凭什么算检查"：
    # 它不比数据，比的是**盲区的大小**，并把"变大"变成需要人点头的动作。
    Review("marked cells", "结构", "有", "盲区变大了", "基线是显式同意的产物"),
    # Round 109: 它不比页面、不比库里的数，比的是**机器自身的状态**（WAL 大小、谁持有库文件）。评审要回答的正是这个：
    # 一项不看数据的检查凭什么算检查——凭它盯的是一个会悄悄变坏、而页面仍然 200 的东西。
    Review("db wal", "结构", "有", "WAL 超过", "阈值是实测定的：正常 0.0 MB，出事时 1033 MB"),
    Review("gap audit", "结构", "有", "COLLECTIONS", ""),
    # The review of the reviews. It selects by name from `CHECKS`, and the rule applies to it as much as to anything else - leaving it
    # out was the first thing the checker caught, on itself.
    Review("caddy config", "结构", "有", "caddy validate",
           "有 caddy 就让它校验，没有则查域名、反代目标、端口式 site 块这三件事并明说是弱检查"),
    Review("nightly syntax", "结构", "有", "sh -n",
           "有 sh 就让 sh 判，没有就查 do/done、then/fi、case/esac 的配平并明说是弱检查"),
    Review("budget rows", "结构", "有", "NOTE_PATTERN",
           "按 run/step 字段配对，不是按行顺序猜；旧行的 note 文本只作为补充识别"),
    Review("audit evidence", "结构", "有", "measured",
           "从库与文件重算审计引用的数，再和报告里的字面量比——不读报告的语气"),
    Review("number census", "结构", "有", "baseline",
           "从可见文本里取数字后按注册表与基线判定；判定依据是集合成员，不是语义猜测"),
    Review("number provenance", "结构", "有", "TRACES",
           "每个数带一条 SQL 与单位，重算后与页面上的数字比——不是用正则从正文里猜"),
    Review("checklist review", "结构", "有", "REVIEWS",
           "评审表本身是数据；它验的是「声称的依据是否存在于工具里」，不判读判断对不对"),
    # Round 213: measured on the box, `/trials?q=medtronic` carried 16 NCT numbers and zero links - the
    # reader could see which studies exist and could not open one. `number census` asks whether a number can
    # be traced; this asks whether an identifier can be *reached*, which needs the HTML, not the database.
    Review("first-party links", "结构", "有", "EXCUSED",
           "剥掉每个 <a> 后数剩下的标识符（NCT/PMA/510(k)/专利）；散文里的引用按名字豁免，表里的裸号就是红"),
)


def by_check() -> dict[str, Review]:
    return {item.check: item for item in REVIEWS}
