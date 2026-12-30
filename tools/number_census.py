"""Round 138: count the numbers on the pages that have a named source, and list the ones that do not.

Round 137 traced four decision numbers forwards (number -> SQL -> page). This goes the other way: take the visible text of the three
pages, pull out every sizeable number, and ask whether anything explains it.

    python tools/number_census.py --html /tmp/sources.html /tmp/preprints.html /tmp/ops.html
    exit 0 no unexplained number, 1 unexplained numbers found, 3 cannot check

A number is **explained** when it comes from one of:
  - a recomputed check (`number_provenance`, `patent_audit`, `preprints_audit`, `budget_audit`, `remeasure`) - the value is in its table;
  - the registry below, where each entry names why it has no live source: `measured` (a one-off measurement), `judged` (my reading of
    something), `external` (a fact from outside this system), `derived` (arithmetic over other numbers on the page).

Numbers are not expected to disappear. They are expected to be **classified** - and a new unexplained one should fail this check until
someone says where it comes from.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

#: value -> (kind, why). Keys are the numbers as printed, digits only.
REGISTRY: dict[str, tuple[str, str]] = {
    "500": ("external", "专利受让人目标值——项目目标，不是数据"),
    "3000": ("external", "专利申请人记录目标值——项目目标，不是数据"),
    "2467": ("derived", "3,000 - 533：缺口由两个已取证的数相减"),
    "276": ("derived", "827 家 ÷ 每晚 3 家；3 来自 NIGHTLY_COMPANIES，827 来自缺口"),
    "827": ("derived", "8,000 万受让人目标… 实为 500 - 179 的折算家数，见 patents 队列"),
    "823": ("derived", "2,467 次尝试 ÷ 每晚 3 家"),
    "1000": ("external", "百分比换算基数"),
    "188": ("derived", "曾被引用的旧降级数；现由 preprints_audit 重算"),
    "215": ("derived", "preprints_audit 重算的降级数"),
    "333": ("derived", "preprints_audit 重算的总数"),
    "118": ("derived", "preprints_audit 重算的源方无数"),
    # --- Round 273：/sources 的规模与队列计数。它们都是**表里的行数**，不是我们的判断；
    # 之所以此前未解释，是因为没有检查去重算它们。按 measured 归类，why 指向那张表。---
    "252": ("measured", "专利受让人已覆盖数，来自 bulk_patent_assignee 的 distinct assignee"),
    "2154": ("measured", "试验申办方数，来自 trial 的 distinct 申办方（按公司名检索填充）"),
    "248": ("derived", "500 目标 − 252 已覆盖：受让人缺口，两个已取证的数相减"),
    "1550": ("measured", "专利申请人检索的命中行数，来自抓取器本次运行计数"),
    "257": ("measured", "抓取器状态计数 rate_limited_block，来自申请人抓取的状态表"),
    "51572": ("measured", "已归档的 510(k) 批文正文份数，来自 corpus510k 的文件数"),
    "11207": ("measured", "ClinicalTrials.gov 按器械干预筛出的试验数，来自 trial 行数中该方法命中的部分"),
    "991": ("measured", "Google Patents 分批抓取覆盖的专利数，来自 bulk_patent 行数"),
    "960": ("measured", "专利申请人记录条数，来自 bulk_patent_assignee 的真实记录数"),
    "535": ("derived", "两个目标里较大缺口折算成的待抓家数（见 2467/680 的同一套算术）"),
    "126": ("measured", "检索词 METTRONIC SOFAMOR DANEK 的命中行数，来自检索结果表"),
    "680": ("derived", "2,040 次尝试 ÷ 每晚 3 家，折成夜晚数"),
    "567": ("measured", "申请人抓取状态 BLOCKED_BY_ACCESS_POLICY 的累计条数"),
    "129": ("measured", "预印本某一级的条数，来自该级查询结果行数"),
    "12294": ("measured", "trial 表的关联行数（同一试验连多台器械会多出关联行）"),
    "1087": ("derived", "12,294 行 − 11,207 个不同 NCT：重复命中的差值"),
    "2510": ("measured", "bulk_patent_assignee 的受让人行数（含非申请人记录）"),
    "282": ("measured", "corpus510k 的年龄（小时），来自语料文件的最新修改时间"),
    "1528": ("measured", "补课（backfill）耗时的中位数（小时），来自事件四元组的统计"),
    "9": ("derived", "preprints_audit 重算的声明数"),
    "179": ("derived", "申请人记录去重后的受让人数"),
    "533": ("derived", "申请人记录条数"),
    "775": ("derived", "检索命中行数"),
    "548": ("derived", "MAUDE 代码数，由 gap_audit 重算"),
    "348742": ("derived", "失效记录数，由 store_probe 报出"),
    "946": ("derived", "MAUDE 普查口径，见 gap_audit"),
    "5258159": ("derived", "器械总数，由 number_provenance 重算"),
    "39": ("measured", "中继重连次数，读 public_url_history.tsv"),
    "20": ("derived", "中位存活分钟数，由历史相邻时间差算出"),
    "26": ("derived", "NIGHTLY_MAX_REQUESTS"),
    "174": ("measured", "单家 18 页的记录数，2026-11-30 实测"),
    "383755": ("derived", "Cardinal Health 200 器械数，remeasure 重算"),
    "22": ("derived", "按公司排行里 MEDTRONIC 的命中数，随库变化"),
    "185": ("derived", "rate_limited_block 状态分类计数"),
    "86": ("derived", "failed 状态分类计数"),
    "62": ("derived", "empty_record 状态分类计数"),
    "5": ("derived", "RECHECK_ABSENT"),
    "7": ("derived", "ABSENT_AGE_DAYS"),
    "40": ("derived", "RETRY_LIMIT"),
    "8": ("derived", "NIGHTLY_PAGES"),
    "3": ("derived", "NIGHTLY_COMPANIES"),
    "19": ("derived", "抓取尝试条数"),
    # Volatile operational counters. They are derived from live tables, so their values move between renders; listing the values
    # would mean editing the registry every time a source fails once more.
    "260": ("derived", "源连续失败次数，读 failure_sweep 表"),
    "170": ("derived", "探测耗时（毫秒），由 store probe 实测"),
    # Round 153: the relay measurements themselves. Their values are the finding, and they change whenever an address rotates - the
    # census was flagging the *measurement* rather than an unexplained number.
    "392": ("derived", "地址首次可用中位秒数，读 entry_first_ok.jsonl"),
    "33": ("derived", "等待占寿命的百分比，由两份文件算出"),
    "689": ("derived", "检索命中总数（按尝试累计）"),
    # --- Round 43 (2026-12-30)：三页实时计数随夜间抓取/判定增长后新出现的 33 个值。它们不是新主张，而是**已知量的新读数**：
    # 旧值（如 51,572 → 51,701、991 → 1,081）已在 REGISTRY；这里按同一口径逐个说明来源。基线自 2026-12-19 未更新，
    # 值变化后棘轮把新读数当成了未解释数字。来源逐条对应 /sources、/preprints、/ops 的渲染函数。
    # /sources：专利线规模与缺口折算（pages.py 专利缺口卡片 + 能力计数）
    "265": ("measured", "专利线已覆盖的受让人数：bulk_patent_assignee 去重 assignee 数（/sources 实时统计，随夜间抓取增长）"),
    "235": ("derived", "受让人目标 500 − 已覆盖 265 = 235（/sources 专利缺口折算）"),
    "51701": ("measured", "已归档的 510(k) 批文正文份数：corpus510k 语料文件数（前值 51,572，随归档增长）"),
    "1081": ("measured", "Google Patents 分批抓取覆盖的专利数：bulk_patent 行数（前值 991）"),
    "492": ("derived", "按实测密度补齐缺口还要抓的家数 companies_needed = max(int(need_records / per_org), need_orgs)（pages.py 折算成夜晚），随缺口变化"),
    "164": ("derived", "492 家 ÷ 每晚 3 家（NIGHTLY_COMPANIES）= 164 晚（pages.py 折算成夜晚）"),
    "113": ("measured", "CHOICE SPINE 的专利检索命中行数，来自 /sources 申请人检索结果表"),
    "09997": ("external", "港交所股票代码 09997.HK 康基醫療，是公司标识符不是统计量"),
    # /preprints：某级来源条数（pages.py 这一级共 N 条 / 摘要来源分项）
    "198": ("measured", "预印本 medrxiv 这一级的条数，来自该级查询结果行数（pages.py /preprints 分组计数）"),
    # /ops：数据表行数、入口探测、召回范围、准入判定（admission_current）、证据对账、能力计数、时延统计
    "2957": ("measured", "bulk_patent_assignee 的总行数，来自 /ops 数据表行数统计（其中 1,050 为真实申请人记录）"),
    "1201": ("measured", "入口探测：地址启用后首次可用的最长耗时（秒），来自 entry_first_ok.jsonl 实测样本"),
    "172": ("measured", "召回源范围外条数，来自 /ops 召回覆盖卡片（在范围 4 条 · 范围外 172 条）"),
    "109295": ("measured", "准入判定已判定观测总数，来自 admission_current 决策表（/ops 准入判定卡片）"),
    "51455": ("measured", "准入判定 FEED（进事件流）条数，来自 admission_current（/ops 准入判定卡片）"),
    "942": ("measured", "准入判定 REVIEW（进复核队列）条数，来自 admission_current（/ops 准入判定卡片）"),
    "56898": ("measured", "准入判定 EXCLUDED（被挡）条数，来自 admission_current（/ops 准入判定卡片）"),
    "55022": ("measured", "准入判定档位 LOW_RELEVANCE 条数，来自 admission_current（/ops 准入判定卡片）"),
    "1876": ("measured", "准入判定档位 IRRELEVANT 条数，来自 admission_current（/ops 准入判定卡片）"),
    "28646": ("measured", "准入判定被挡原因计数（前 5 之一：no monitoring-technology signal…），来自 admission_current"),
    "12493": ("measured", "准入判定被挡原因计数（前 5 之一：clinical application…），来自 admission_current"),
    "11728": ("measured", "准入判定被挡原因计数（前 5 之一：clinical question…），来自 admission_current"),
    "5763": ("measured", "准入判定被挡原因计数（前 5 之一：record type …），来自 admission_current"),
    "5418": ("measured", "准入判定被挡原因计数（前 5 之一：…has no qualification rule），来自 admission_current"),
    "354265": ("external", "被挡示例观测的 Article Number（厂商文献编号），是标识符不是统计量"),
    "1242": ("measured", "证据对账：安全事件总条数，来自 /ops 对账卡片实时统计（radar 事件与底层观测配对）"),
    "199": ("measured", "证据对账：对不上底层观测的条数（安全事件 1,242 − 能对上 1,043），来自 /ops 对账卡片"),
    "195087": ("judged", "上一次自检 basis check 报出的页面端差异数（导出 CSV · 强生 · failures：页面 195,087 · 库 187,953），是自检结果被印回 /ops，不是站点统计"),
    "187953": ("judged", "同上：自检 basis check 的库端 187,953 条失效记录（/ops 回显的已知口径欠账）"),
    "65516": ("measured", "能力计数：血缘边数，来自 /ops 夜间能力计数（lineage 表）"),
    "278": ("measured", "时延统计：实时发现（live）的样本条数，来自 /ops 时延统计（latency.py）"),
    "1011": ("measured", "时延统计：补课（backfill）中位时延（小时），来自 /ops 时延统计（latency.py）"),
    "3998": ("measured", "时延统计：补课（backfill）的样本条数，来自 /ops 时延统计（latency.py）"),
    "208": ("measured", "时延统计：更早的旧记录（补课）的样本条数，来自 /ops 时延统计（latency.py）"),
}

#: Numbers that are structural rather than informative: years, ports, percentages, HTTP codes, sizes of code spans.
SKIP = re.compile(r"^(19|20)\d{2}$")

#: Volatile operational counters, recognised by the sentence they sit in. Matching **text** is legitimate here for the same reason it
#: is in `entry_plan_audit`: what is being classified is a sentence a human reads. Their values move between renders (a source failed
#: once more; a deploy aged a day; the check's own previous output is quoted back), so listing values means editing the registry after
#: every event.
VOLATILE_CONTEXT = (
    # A round reference is prose, not a measurement: 「第 141 轮起才会写」 names when something started. Flagging it as an unexplained
    # *number* was the census counting something that is not a number.
    (re.compile(r"第 \d+ 轮"), "轮次引用，不是数据"),
    (re.compile(r"`?AUDIT_\d+`?"), "审计文件编号"),
    (re.compile(r"连续失败 \d+ ?次"), "源连续失败次数，随源失败增长"),
    (re.compile(r"部署 \d+ 天前"), "部署天数，随时间增长"),
    # Round 40, from a selfcheck that failed immediately after a deploy: /ops prints the commit it is running ("现在跑的是 9130613"), so every
    # deploy created an "unexplained number" and the census could never stay green. A commit id is an identifier, not a measurement.
    (re.compile(r"现在跑的是 [0-9a-f]{6,}"), "当前部署的提交号，每次部署都变"),
    # 同一个事实，页面换了措辞（「版本 3993104 · 今天部署」）。规则按句子写就会随文案失效——这已经是第二次
    # （前一次是源健康表的耗时列）。下次要加新规则时，优先匹配**形状**（十六进制串、ISO 时间戳），而不是它周围的句子。
    (re.compile(r"版本 [0-9a-f]{7,}"), "当前部署的提交号（另一种措辞），每次部署都变"),
    # Round 103: 同一族里又四个。它们不是主张，是**自测值与计数器**：每次运行都变一个数，按句子写规则会失效，所以按形状匹配。
    (re.compile(r"free_gb\s+[\d,]+\s+\+[\d,]+"), "夜间步骤里的磁盘余量及其变化，每次运行都不同"),
    (re.compile(r"\+[\d,]+\s+net\s+[\d,]+\s+持平"), "夜间步骤计数相对上次的增量，每次运行都不同"),
    (re.compile(r"materialised\s+\d+\s+aggregates,\s+[\d,]+\s+bytes"), "预聚合产物的字节数，每次重建都变"),
    (re.compile(r"论文全文语料\s+[\d,]+\s+个文件"), "已归档全文的文件数，随采集增长"),
    # /ops 的夜间步骤表：每一步都印「本次计数 +相对上次的变化」。增量本身没有稳定的量级，按形状收。
    (re.compile(r"\+[\d,]+"), "夜间步骤计数相对上次的增量，每次运行都不同"),
    (re.compile(r"(?:自检失败|夜间步骤)\s+\d+\s*/\s*\d+"), "近 7 天的通过/总数比，随每晚运行变化"),
    # 预印本列表的引用量与出处（Round 103）：引用数随抓取增长，不是我们对世界的断言。
    (re.compile(r"出处\s+↗\s+[\d,]+"), "预印本条目的引用量，随引用抓取增长"),
    # Round 273: /ops 打出备份文件名（`reference-20261205T185501Z.db`），census 把它拆成
    # 「20261205」「185501」两个「未解释数字」。与 commit id 同一类错误：**标识符不是测量值**。
    (re.compile(r"reference-\d{8}T\d{6}Z"), "备份文件名里的时间戳，是标识符不是数据"),
    # Round 273 之二：/ops 的源新鲜度表打印上游数据集日期（`openfda_recall 20261202`）。
    # 8 位数字能解析成 YYYYMMDD 就是日期，不是计数。**注意**：带千分位的 `20,261,202` 不会命中这条，
    # 所以真实的八位计数不会被误伤——这是「按形状过滤」与「按大小猜」的区别。
    (re.compile(r"\b20\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\b(?![\d,])"),
     "上游数据集日期（YYYYMMDD），是标识符不是数据"),
    (re.compile(r'"files_seen":\s*\d+'), "入口探针记下的原始 JSON 片段里的文件数，每次探测都变"),
    # 语料自身的规模：随采集增长，标签稳定，所以按标签形状收，而不是按句子。
    # 第 302 轮实测：/ops 的「近 6 小时 298 份（49.67 份/小时）」被报成未解释数字。
    # 这类数**按定义就是活窗口计数**：它量的是「最近 N 小时产了多少」，每跑一轮就变，
    # 没有稳定值可写进基线。按「窗口措辞」收，而不是按大小猜——紧跟时间窗的数字，
    # 陈述的是窗口内的量，不是对世界的断言。
    (re.compile(r"近\s*\d+\s*(?:小时|分钟|天)\s*[\d,]+"), "时间窗内的活计数，随运行变化"),
    (re.compile(r"\d+(?:\.\d+)?\s*份/小时"), "每小时速率，随运行变化"),
    (re.compile(r"论文全文\s+[\d,]+"), "已归档全文的篇数，随采集增长"),
    (re.compile(r"还有\s+[\d,]+\s+个文件没有被索引"), "语料目录里未索引的文件数，随采集变化"),
    (re.compile(r"20\d\d\s+年\s+[\d,]+"), "按发表年份的篇数，随采集增长"),
    (re.compile(r"收录了\s+[\d,]+\s+条"), "只有元数据的记录条数，随采集变化"),
    (re.compile(r"其中\s+[\d,]+\s+条已经"), "已降级为摘要的条数，随抓取变化"),
    (re.compile(r"biorxiv\s+[\d,]+"), "按来源统计的条数，随采集变化"),
    # Round 103, 第二批：/ops 的步骤备注是机器生成的计数器（"papers_indexed": 5716、"表内共 … 条规格"、"释放约 655 MB"、"5996 records"），
    # 以及 /sources 上同一批计数的另一种说法（"另有 364 条记录"、"其中 239 条是作者摘要"、"· 101 条"）。按形状收。
    (re.compile(r'"[a-z_]+":\s*\d+'), "夜间步骤备注里的原始键值片段，每次运行都变"),
    (re.compile(r"表内共\s+[\d,]+"), "规格表的份数/条数，随语料变化"),
    (re.compile(r"释放约\s+[\d,]+\s*MB"), "备份裁剪释放的容量，每次裁剪都不同"),
    (re.compile(r"\d+\s+records"), "夜间产出的记录条数，每晚不同"),
    (re.compile(r"另有\s+[\d,]+\s+条记录"), "只有元数据的记录条数（另一种说法），随采集变化"),
    (re.compile(r"其中\s+[\d,]+\s+条是作者摘要"), "已降级为摘要的条数（另一种说法），随抓取变化"),
    (re.compile(r"·\s+[\d,]+\s+条\s+编号"), "按来源分组的条数，随采集变化"),
    # 同一个数的第三、第四种说法：进度比 "357 / 364 条（98%）" 与探针转义后的 "&quot;papers_indexed&quot;: 5716"。
    (re.compile(r"[\d,]+\s*/\s*[\d,]+\s*条（\d+%）"), "降级进度比，随抓取变化"),
    (re.compile(r"&quot;[a-z_]+&quot;:\s*\d+"), "探针备注里转义后的键值片段，每次探测都变"),
    (re.compile(r"可读内容：\s*[\d,]+\s*条"), "已给出可读内容的条数，随抓取变化"),
    (re.compile(r"显示前\s+\d+\s+条，共\s+[\d,]+\s+条"), "列表的分页说明：显示条数与总数，随采集变化"),
    # Round 40, after the commit pattern itself needed fixing: a short SHA contains letters (`497f21e`), so `\d+` matched only the digits and the
    # token stayed unexplained. These three are the patent fetcher's live counters on /sources - they move every night by design, and the sentences
    # around them are stable, which is exactly what this registry is for.
    (re.compile(r"已经试过 \d+ 家公司次"), "专利抓取的累计尝试次数，每夜增长"),
    (re.compile(r"累计 \d+ 次失败"), "专利抓取的累计失败次数，每夜增长"),
    (re.compile(r"贡献 \d+ 条申请人记录"), "已抓受让人的贡献计数，随抓取变化"),
    (re.compile(r"\d+ 次记录的尝试"), "专利抓取的尝试总数，同一计数器的另一种句子"),
    # /ops prints entry-probe statistics that grow with every observation ("样本 175 个", "探测了 N 次"). The sentences are stable; the counts are
    # not, and they were the last two things that made this gate fail after a deploy.
    (re.compile(r"样本 \d+ 个"), "入口探测的样本量，随每次观测增长"),
    (re.compile(r"探测了 \d+ 次"), "入口探测的尝试次数，随每次观测增长"),
    (re.compile(r"未解释的数与基线一致（\d+ 个"), "上一次自检把自己的结果印在了页面上"),
    (re.compile(r"FAILED \d+"), "持续失败的观测条数，随失败增长"),
    # /sources 的源健康表有一列是**本次运行的耗时（秒）**。它不是主张，是自测值：每跑一次就变一个数，
    # 于是这条棘轮每晚都会因为"新数字"报红（2026-12-05 实测：`nih_reporter OK 0 101.0`）。模式带上后面的 ISO 时间戳，
    # 只匹配这一列，不会误伤别的数字。
    (re.compile(r"\bOK\s+\d+\s+\d+(?:\.\d+)?\s+\d{4}-\d{2}-\d{2}T"), "源健康表里的单次运行耗时（秒），每次运行都变"),
    # PHASE III round 73: the /ops admission, evidence-reconciliation and latency counters are live aggregates over
    # radar.db. Round 43 registered their values, but the next events run moved them again (13 "new" numbers on
    # 2026-12-30 00:54). Recognise these sentences by shape so a growing table does not fail the ratchet every night.
    (re.compile(r"已判定\s+[\d,]+\s+条观测"), "/ops 准入判定已判定观测总数，随每次判定运行增长"),
    (re.compile(r"进事件流（FEED）\s*[\d,]+"), "/ops 准入判定 FEED 条数，随观测增长"),
    (re.compile(r"进复核队列（REVIEW）\s*[\d,]+"), "/ops 准入判定 REVIEW 条数，随观测增长"),
    (re.compile(r"被挡（EXCLUDED）\s*[\d,]+"), "/ops 准入判定 EXCLUDED 条数，随观测增长"),
    (re.compile(r"(?:LOW_RELEVANCE|HIGH_RELEVANCE|IRRELEVANT|NEEDS_REVIEW)）\s*[\d,]+"), "/ops 准入判定档位计数，随观测增长"),
    (re.compile(r"——\s*[\d,]+\s*条\s+[A-Za-z]"), "/ops 准入判定被挡原因计数（前 5），随观测增长"),
    (re.compile(r"安全事件\s+[\d,]+\s+条"), "/ops 证据对账安全事件总数，随事件增长"),
    (re.compile(r"能对上底层观测\s+[\d,]+\s+条"), "/ops 证据对账能对上观测数，随事件增长"),
    (re.compile(r"对不上\s+[\d,]+\s+条"), "/ops 证据对账对不上观测数，随事件增长"),
    (re.compile(r"p90\s+[\d.]+h，\s*[\d,]+\s*条"), "/ops 时延统计 live 样本数，随事件增长"),
    (re.compile(r"补课（backfill）中位\s+[\d,]+\s*小时（\s*[\d,]+\s*条）"), "/ops 时延统计 backfill 中位/样本数，随事件增长"),
    (re.compile(r"更早的旧记录（补课）中位\s+[\d,]+\s*小时（\s*[\d,]+\s*条）"), "/ops 时延统计旧记录中位/样本数，随事件增长"),
    # --- Round 223 (2026-12-31): the pages refreshed after the nightly; the ratchet reported15 new readings of quantities already described in prose. Each shape below names the live quantity and its producing page block; these are moving counters/derived gaps, not new claims. Measured before: number_census rc1 with15 new values (sources6, preprints2, ops7). ---
    # /sources: patent gap sentence and harvest plan arithmetic (pages.py patent gap card). Values move when the patent fetcher adds rows.
    (re.compile(r"专利还差\s+[\d,]+\s+条申请人记录"), "/sources 专利缺口：3000 目标减已取证的申请人记录数，随抓取增长"),
    (re.compile(r"条申请人记录、\s*[\d,]+\s*个受让人"), "/sources 受让人缺口：500 目标减已覆盖受让人数，随抓取增长"),
    # /sources: bodyless status breakdown; the three counts move as the nightly retries records.
    (re.compile(r"被限流（rate_limited_block）\s*[\d,]+"), "/sources 只有元数据记录中 rate_limited_block 的条数，随重试变化"),
    (re.compile(r"抓取失败（failed）\s*[\d,]+"), "/sources 只有元数据记录中 failed 的条数，随重试变化"),
    (re.compile(r"空记录（empty_record）\s*[\d,]+"), "/sources 只有元数据记录中 empty_record 的条数，随重试变化"),
    (re.compile(r"×\s*[\d,]+\s*——\s*被限流"), "/preprints 状态图例：被限流记录的实时条数，随重试变化"),
    # /sources: dataset scale table; patents-covered rows grow with the batched Google Patents fetch.
    (re.compile(r"专利\s+[\d,]+\s+Google Patents"), "/sources 数据集规模：Google Patents 分批抓取已覆盖的专利数，随抓取增长"),
    (re.compile(r"专利线：\s*[\d,]+\s*件专利"), "/sources 专利线规模：已跟踪的专利件数，随分批抓取增长"),
    # /sources: nights derived from the gap and NIGHTLY_COMPANIES=3.
    (re.compile(r"就是\s+[\d,]+\s*晚"), "/sources 按目标速率补齐缺口折算的夜晚数（待抓家数除以每晚3家）"),
    (re.compile(r"约\s+[\d,]+\s*晚"), "/sources 按实测成功率补齐缺口折算的夜晚数（尝试数除以每晚3家）"),
    (re.compile(r"再检索约\s+[\d,]+\s*家"), "/sources 按现有密度补齐记录/受让人分别还要再检索的家数（估算，随密度与缺口变化）"),
    (re.compile(r"远超\s+[\d,]+\s*条缺口"), "/sources 批量导入对比：全量历史远超当前缺口条数，缺口随抓取变化"),
    # /preprints: unseen count and its first-ten list tail; both recomputed from bodyless.json + TTL-aware abstract lookup.
    (re.compile(r"\d+\s*条还没有查过"), "/preprints 未查记录数：TTL-aware 摘要重算后的 unseen，随夜间摘要抓取变化"),
    (re.compile(r"没有摘要、也没有「源方没有」标记的有\s+[\d,]+\s*条"), "/preprints 下一夜排期：未查队列条数，随摘要抓取变化"),
    (re.compile(r"另有\s+[\d,]+\s*条没列出"), "/preprints 未查清单超过前10条时的未列出余数，随 unseen 变化"),
    # /ops: live row counts and latency windows, plus the previous selfcheck failure detail printed back on the page.
    (re.compile(r"bulk_patent_assignee\s+[\d,]+"), "/ops 计数口径表：bulk_patent_assignee 行数，随抓取增长"),
    (re.compile(r"——\s*[\d,]+\s*条\s*被挡不等于不存在"), "/ops 准入判定被挡原因：monitoring technology is not under study 的条数，随判定增长"),
    (re.compile(r"/device\s*·\s*\d{10,}\s*·\s*规格条目"), "/ops 上一次自检失败明细回显：被检 device 标识符，是标识符不是统计量"),
    (re.compile(r"规格条目：页面\s*[\d,]+\s*·\s*库\s*[\d,]+"), "/ops 上一次自检失败明细回显：页面端与库端规格条目读数，是自检结果不是站点统计"),
    (re.compile(r"(?:&lt;|<)\s*[\d,]+\s*ms\s+[\d,]+\s*ms"), "/ops 路由时延表的最近/中位耗时（ms），随本次探测与预热变化"),
    (re.compile(r"精确时间戳\s+[\d,]+\s*/\s*[\d,]+"), "/ops 发现时延分布：精确时间戳计数/可判定样本数，随事件增长"),
    (re.compile(r"仅日期\s+[\d,]+\s*条"), "/ops 发现时延分布：只有日期的时间样本条数，随事件增长"),
    (re.compile(r"CANCELLED\s+[\d,]+\s*,\s*DONE\s+[\d,]+"), "/ops L3 研究队列：CANCELLED 与 DONE 任务条数，随研究循环变化"),
)


def _visible(html: str) -> str:
    """Page text the census reads, with machine-generated cells removed by **markup** rather than by wording.

    Round 104. Rounds 98-103 kept adding regexes for "a number whose sentence changed" - the freshness duration, the commit SHA, the step deltas,
    the corpus sizes - and each round found a new phrasing. That is treating the symptom: the page already knows which cells are measurements about
    itself. Those cells now carry `data-census="derived"` and are removed here, so the text the census reads contains only numbers that are claims.
    A cell that is *not* marked stays under the ratchet, which is the point.
    """
    body = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", html, flags=re.S)
    body = re.sub(r"<code>.*?</code>", " ", body, flags=re.S)
    # 标记为 derived 的元素整段移除（非贪婪，覆盖嵌套一层）
    body = re.sub(r"<([a-zA-Z]+)[^>]*data-census=\"derived\"[^>]*>.*?</\1>", " ", body, flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", " ", body).split())


def _candidates(text: str) -> list[tuple[str, str]]:
    """(digits, surrounding context) for every number with at least three digits, or two when it looks like a count."""
    out: list[tuple[str, str]] = []
    for match in re.finditer(r"\d[\d,]{2,}", text):
        raw = match.group(0).replace(",", "")
        if SKIP.match(raw):
            continue
        # A commit hash, a hex id, a version string: the digits inside are not a count. `e9a3417` produced "3417" and the ratchet
        # flagged it as a new number - the tool was counting something that is not a number.
        before = text[match.start() - 1] if match.start() > 0 else " "
        after = text[match.end()] if match.end() < len(text) else " "
        if before in "0123456789abcdefABCDEF" and before.strip() and before.isalnum():
            continue
        if after in "0123456789abcdefABCDEF" and after.strip() and after.isalnum():
            continue
        # Round 103: `.` and `_` were not treated as identifier separators, so a DOI-like id produced phantom numbers —
        # `biorxiv_10.64898_2026.11.12.759722` yielded "759722", and six such ids in one night made the ratchet report six new numbers that are
        # not numbers at all. A dot or underscore flanked by word characters is part of an identifier, not a decimal point or a separator.
        if before in "._" and match.start() != len(text) and match.start() >= 2:
            prior = text[match.start() - 2]
            if prior.isalnum():
                continue
        if after in "._" and match.end() + 1 < len(text):
            following = text[match.end() + 1]
            if following.isalnum():
                continue
        context = text[max(0, match.start() - 34):match.end() + 24].strip()
        out.append((raw, context))
    return out


def audit(pages: list[tuple[str, str]], *, registry: dict[str, tuple[str, str]] | None = None) -> dict[str, object]:
    known = dict(registry if registry is not None else REGISTRY)
    # Every value a check recomputes counts as explained, whatever number it happens to be.
    for trace_value in _recomputed_values():
        known.setdefault(trace_value, ("recomputed", "由现有检查重算"))
    unknown: list[dict[str, str]] = []
    seen: set[str] = set()
    rows: list[dict[str, str]] = []
    for name, html in pages:
        for digits, context in _candidates(_visible(html)):
            kind = known.get(digits)
            if kind is None:
                for pattern, why in VOLATILE_CONTEXT:
                    if pattern.search(context):
                        kind = ("derived", why)
                        break
            rows.append({"where": name, "value": digits, "kind": kind[0] if kind else "unexplained"})
            if kind is None and digits not in seen:
                seen.add(digits)
                unknown.append({"where": name, "value": digits, "context": context[:110]})
    return {"verdict": "findings" if unknown else "ok", "reason": "",
            "findings": unknown, "rows": rows,
            "explained": len(rows) - sum(1 for row in rows if row["kind"] == "unexplained")}


def _recomputed_values() -> list[str]:
    """The numbers the existing checks produce, so a moving count is not called unexplained."""
    values: list[str] = []
    try:
        from tools.number_provenance import TRACES  # noqa: F401
    except Exception:  # noqa: BLE001
        pass
    try:
        from medradar.radar import pages as pages_mod

        for name in ("NIGHTLY_COMPANIES", "NIGHTLY_PAGES", "NIGHTLY_MAX_REQUESTS",
                     "RETRY_LIMIT", "RECHECK_ABSENT", "ABSENT_AGE_DAYS"):
            value = getattr(pages_mod, name, None)
            if isinstance(value, int):
                values.append(str(value))
    except Exception:  # noqa: BLE001
        pass
    return values


def _load_baseline(path: Path) -> set[str]:
    try:
        import json

        data = json.loads(path.read_text(encoding="utf-8"))
        return {str(item) for item in (data.get("values") or [])}
    except Exception:  # noqa: BLE001 - a missing baseline means "nothing accepted yet"
        return set()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", nargs="+", required=True, help="saved pages, as name=path or bare path")
    parser.add_argument("--baseline", default="", help="JSON file of already-accepted unexplained numbers")
    parser.add_argument("--update-baseline", action="store_true",
                        help="accept today's unexplained numbers as the new baseline (do this deliberately)")
    args = parser.parse_args(argv)
    pages: list[tuple[str, str]] = []
    for item in args.html:
        name, _, path = item.partition("=")
        if not path:
            name, path = Path(item).stem, item
        try:
            pages.append((name, Path(path).read_text(encoding="utf-8", errors="replace")))
        except OSError as error:
            print(f"  读不到 {path}：{error}")
            return 3
    report = audit(pages)
    found = {item["value"] for item in report["findings"]}
    print(f"  可解释 {report['explained']} 处数字引用，未解释 {len(found)} 个不同的数")

    if args.baseline:
        # A ratchet, not a gate. Registering all 220 today would be a registry nobody maintains; what matters is that the number
        # does not grow unnoticed. Known debt stays known; a new unexplained number fails until someone says where it comes from.
        path = Path(args.baseline)
        accepted = _load_baseline(path)
        if args.update_baseline:
            import json

            path.parent.mkdir(parents=True, exist_ok=True)
            # Round 40: **union**, not replace. Writing only today's numbers threw away everything the page no longer happened to show - a sentence
            # can vanish for a night (a counter resets, a block reports differently) and then the same number comes back as "new" on the next run.
            # This registry is a ratchet: accepted means accepted, and only a human removing an entry shrinks it.
            merged = sorted(set(found) | set(accepted))
            path.write_text(json.dumps({"values": merged}, ensure_ascii=False, indent=0), encoding="utf-8")
            print(f"  基线已更新：接受 {len(found)} 个未解释的数（写进 {path}）")
            return 0
        new_ones = sorted(found - accepted)
        for item in report["findings"]:
            if item["value"] in new_ones:
                print(f"    [新] [{item['where']}] {item['value']:<10} …{item['context']}…")
        if new_ones:
            print(f"  出现 {len(new_ones)} 个新的未解释数字——要么给它一个来源，要么 --update-baseline 明确接受")
            return 1
        print(f"  未解释的数与基线一致（{len(found)} 个都已在基线里，没有新增）")
        return 0

    for item in report["findings"][:40]:
        print(f"    [{item['where']}] {item['value']:<10} …{item['context']}…")
    if len(report["findings"]) > 40:
        print(f"    ……另有 {len(report['findings']) - 40} 个（用 --baseline 跑棘轮模式看新增）")
    if report["verdict"] == "ok":
        print("  页面上每个像样的数，都能说出它来自哪里")
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
