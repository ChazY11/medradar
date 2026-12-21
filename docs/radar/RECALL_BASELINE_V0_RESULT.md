# 漏报基准 v0：关键词命中 8/10，但**同一件事**只有 1/10

**轮次**：EVOLUTION-002 R20（2026-12-11 07:4x CST）
**样本**：`docs/radar/RECALL_BASELINE_V0.json`（10 条，**C 级证据**：公开知识整理，未逐条核一手公告）
**工具**：`tools/ops/recall_baseline.py`（只读，输出世界日期，让读者自己判断是不是同一件事）
**一手来源核验**：2026-12-20，见 §五（`docs/radar/RECALL_BASELINE_V0_VERIFICATION.json`）

## 一、结果（生产实测）

| 事件 | 关键词命中 | 世界日期 | 与样本日期相差 | 判读 |
| --- | --- | --- | ---: | --- |
| bsx-axonics-2024 | **未命中** | — | — | 缺口 |
| bsx-silkroad-2024 | 命中 openfda_recall | 2026-07-09 | +752 天 | **另一件事**（2026 年的 ENROUTE 召回，不是 2024 年并购） |
| medtronic-hawkone-2024 | **未命中** | — | — | 缺口 |
| philips-respironics-2021 | 命中 openfda_recall | 2026-03-02 | +1,723 天 | **另一件事**（2026 年 Trilogy Evo 召回，不是 2021 年泡沫召回） |
| abbott-heartmate3-2024 | 命中 intel_event | 2026-10-19 | +963 天 | **另一件事**（2026 年 PMA 补充，不是 2024 年召回） |
| masimo-rad97-2024 | 命中 openfda_recall | **2024-02-15** | −76 天 | **同一件事**（窗口内） |
| getinge-hamilton-2024 | 命中 openfda_recall | 2025-06-03 | +488 天 | **另一件事** |
| medtronic-minimed780g-2023 | 命中 openfda_recall | 2025-01-31 | +651 天 | **另一件事**（620G 召回，不是 780G 批准） |
| edwards-pascal-2022 | 命中 openfda_pma | 2025-02-20 | +903 天 | **另一件事**（INTUITY，不是 PASCAL） |
| ge-carescape-2023 | 命中 openfda_recall | 2025-09-05 | +918 天 | **另一件事** |

**三个层次，必须分开说：**

1. **关键词覆盖 8/10** —— 库里存在「同一家公司 + 同一类产品」的记录。
2. **同时间同事件 1/10** —— 只有 Masimo 那条的世界日期落在样本日期 ±90 天内。
3. **另外 7 条是「看起来像」** —— 同公司、同产品类别、但是**更晚的另一件事**。

第一版工具只看第 1 层，会给出 8/10 这个让人放心的数。加上世界日期后，真实结论是 **1/10**。
这正是「一个数在对错的题目上」的又一次实例，只不过这次是我自己的工具犯的。

## 二、这说明什么

我们的语料**没有** 2021–2024 年的这些具体事件，只有 2025–2026 年同公司的其它事件。
`first_observed_at` 全在 2026，说明历史是**回填了才会出现**，而回填的口径显然不是「按事件逐年补齐」，
而是「按来源当前能取到多少」。

所以：
* **覆盖面**：对 2021–2024 的行业记忆，我们的命中是 1/10（样本 10 条，不可外推）。
* **发现速度**：这一列现在无意义——全部是回填，量的不是当时能否看见。

## 三、两条未命中，形态问题而不是数据缺失

* **bsx-axonics-2024（并购）**：SEC 8-K 的标题是原文格式，产品名常不在标题里。
* **medtronic-hawkone-2024（安全通告）**：MAUDE 的 device_name 与召回通告的产品名形态不同。

这两类是**词表与标题形态对不上**，可以单独修（R21 的产品级别名 + 标题形态规则），不是覆盖缺口。

## 四、下一步

1. **R21 产品级别名与标题形态**：兄弟产品（620G/780G、INTUITY/PASCAL）靠子串分不开；
   SEC 8-K 与 MAUDE 各有一条形态规则要补。
2. **R22 live 发现速度**：对**未来 7 天**新发生的事件量真实时延（不是回填）。这是唯一能回答
   「公开披露到我们看见是几小时」的量法。
3. **R23 默认流取舍**（R19 遗留）：文献流 / 事件流 / 两栏并列，由 Founder 定。

## 五、一手来源核验：日期的分母只有 5/10 被一手来源确认（2026-12-20）

§一 的表是 **C 级样本**：`docs/radar/RECALL_BASELINE_V0.json` 的每一行都写着日期由公开知识整理、没有逐条回一手
公告核对。这个日期不是装饰——`recall_baseline.py` 拿它比 ±90 天判「是不是同一件事」，它就是发现率的分母；
日期错 10 个月，判出来的不是「我们漏了」，是「我们判错了」。

`tools/ops/recall_baseline_verify.py` 把每行**自己声明**的 openFDA 查询拿去和一手记录对日期（查询串不带日期），
产物是 `docs/radar/RECALL_BASELINE_V0_VERIFICATION.json`，带被核样本的 sha256、见证记录号与器械描述。

核验总计 10 条：confirmed 5 · drifted 3 · not_found 0 · unverifiable 2 · error 0

| 事件 | 判定 | 样本日期 | 最近一手记录 | 相差 | 见证记录 |
| --- | --- | --- | --- | ---: | --- |
| bsx-axonics-2024 | unverifiable | 2024-01-08 | — | — | — |
| bsx-silkroad-2024 | unverifiable | 2024-06-18 | — | — | — |
| medtronic-hawkone-2024 | drifted | 2024-09-01 | 2022-01-19 | -956 天 | 89229 · Medtronic HawkOne Directional Atherectomy System, Catalog  |
| philips-respironics-2021 | confirmed | 2021-06-14 | 2021-06-14 | 0 天 | 88058 · DreamStation ASV, DreamStation ST, AVAPS, SystemOne ASV4,  |
| abbott-heartmate3-2024 | confirmed | 2024-03-01 | 2024-03-01 | 0 天 | 94232 · Thoratec HeartMate 3, LVAS Implant Kit, REF:106524US, Ster |
| masimo-rad97-2024 | confirmed | 2024-05-01 | 2024-04-12 | -19 天 | 94170 · Masimo Rad-G, Pulse Oximeter with temperature (W/Sensor),  |
| getinge-hamilton-2024 | drifted | 2024-02-01 | 2024-05-15 | +104 天 | 94671 · Ventilator HAMILTON-C6, PN: 160021 |
| medtronic-minimed780g-2023 | confirmed | 2023-04-21 | 2023-04-21 | 0 天 | P160017 · MiniMed 780G System · Automated insulin dosing device syst |
| edwards-pascal-2022 | confirmed | 2022-09-01 | 2022-09-14 | +13 天 | P220003 · PASCAL Precision Transcatheter Valve Repair System · Mitra |
| ge-carescape-2023 | drifted | 2023-03-01 | 2022-06-13 | -261 天 | 90242 · CARESCAPE Central Station (CSCS) V2, Model numbers 2082278 |

**三件必须跟着数字一起读的事：**

1. **日期是手填的，只有 5/10 被一手来源确认。** 8 条声明了一手来源（两条并购不在 openFDA 里，判 `unverifiable`
   ——是「这个来源答不了」，不是失败）；其中 5 条落在 ±90 天、**3 条漂了**：HawkOne -956 天、HAMILTON +104 天、
   CARESCAPE -261 天。所以 §一 的「同一件事 1/10」是用**未经核验的日期**算出来的分母，应读作「按手填日期算的」，
   不是「按已核日期算的」。
2. **日期对上不等于器械对上。** `masimo-rad97-2024` 判 `confirmed`（-19 天），但见证记录的器械是 **Rad-G**
   （记录 94170），样本写的是 Rad-97 / Radical；`product_words_matched` 只命中通用词 `pulse oximeter`。§一 里
   那一行「同一件事（窗口内）」是**日期**在窗口内，不是型号对上了。
3. **语料那条与见证不是同一条记录，且没核。** §一 记录 masimo 在库里命中的世界日期是 2024-02-15（-76 天），
   核验见证是 2024-04-12，相差 57 天。本轮没有生产台账可复查语料那一行的 `res_event_number`，所以「语料那条
   是不是同一个型号」没核——没核就不写。

**仍未做**：拿核验过的日期重算发现率。`recall_baseline.py` 仍读样本里手填的 `date`；要改，先得决定三条 drift
以哪个日期为准（HawkOne 最近的一手记录是 2022 年的那条召回，不是样本描述的那次），这是判断，不是工具能代劳的。

**同一个发现率在一个经一手来源确认过的分母上再算一次（2026-12-21）**：`1/10` 里那 3 行 drifted 用的日期在一手
记录里并不存在，所以 CLI 在日期核验的下一行再印一行 `同事件发现·只算一手来源 confirmed 的日期 X/5`，分母只含
`sample_date_verdict == "confirmed"` 的行（手填 date 与一手记录相差 ≤ ±90 天）；drifted / unverifiable /
not_found / absent / error 一律不计入；核验产物缺失或过期时这个分母是空的（JSON 里
`discovery_rate_confirmed_dates` 为 `null`），不套用别人的判定。两个分数**不能互换**：出厂 10 条样本在一条
Masimo Rad-97 命中台账上实测 `1/10 (10.0%)` 与 `1/5 (20.0%)`（唯一那条同事件 `masimo-rad97-2024` 正是 5 条
confirmed 之一），空台账上是 `0/10` 与 `0/5`。样本日期被一手来源否掉的行连 id 与带符号的天数一起印出来
（`medtronic-hawkone-2024 -956 天 · getinge-hamilton-2024 +104 天 · ge-carescape-2023 -261 天`，JSON 里是
`sample_date_drifted`），让读者看见哪些行的 date 只是「样本这么写」。

**仍未做**（读了上面这一行仍成立）：**用一手日期替换** drifted 那一行的 `date` 再算一次。工具现在做的是
「把 confirmed 的行单独算一个分母」，不是「给 drifted 的行换一个日期」——以哪个一手日期为准（HawkOne 最近的
一手记录是 2022 年的那条召回，不是样本描述的那次）仍是判断，不是工具能代劳的。

**发现率现在自己印出分母的等级（2026-12-21）**：`recall_baseline.py` 在「同事件发现 X/10」的下一行印出
`日期核验（一手来源）5/10 confirmed（confirmed 5 · drifted 3 · not_found 0 · unverifiable 2 · error 0 · absent 0；
核于 2026-12-20T…）`，同一份数据也在 JSON 的 `date_verification` 里，每行的判定挂在 `sample_date_verdict`。
发现率的分母就是这 10 个手填日期，所以这个数不能再单独引用。核验产物缺失、读不出，或它的 `sample.sha256`
与本次样本不符（**过期**）时，写明是哪一种并且**不套用**别人的判定——每一行照旧未核；`absent` 表示产物里
没有这一行（例如核验之后才加进样本的行），不算 confirmed。

**第三个分母：一手来源见证记录自己的日期（2026-12-21）**：前两行判的都是「样本手填的 date」（一个全样本、
一个只留 confirmed），而 drifted 那 3 行的手填日期在一手记录里并不存在。所以工具再把**见证记录自己的日期**
（核验产物里 `witness.date`，一手来源真的印过的那天）当判据算一次，CLI 在 confirmed 那一行之后印
`同事件发现·只算一手来源见证记录的日期 X/8`，JSON 里是 `discovery_rate_witness_dates`、
`witness_dates_rated`、`witness_dates_same_event`。分母 8/10 = 可检索且核验带日期见证的行（两条并购
`unverifiable`，没有见证记录）；**drifted 的行留在这个分母里**——它们的见证日期一手记录里真的有。判据与
发现率相同（命中行世界日期与该日期相差 ≤ ±90 天）。核验产物缺失/过期/没有一行带日期的见证时这个分母是空的
（`null`）。三个分数**不能互换**：出厂 10 条样本在一条 Masimo Rad-97 命中台账（世界日期 2024-04-20，见证日期
2024-04-12）上实测 `1/10 (10.0%)` · `1/5 (20.0%)` · `1/8 (12.5%)`，空台账上是 `0/10` · `0/5` · `0/8`。
这一行量的是「一手来源当天打印的那条见证记录，我们看到了没有」——见证记录是查询最近的一手记录，对 HawkOne
是 2022 年那条召回，不是样本描述的那次，所以它仍**不是**「给 drifted 行换一个日期」的头条发现率。

**见证日期的分子现在指出它数的是哪一行（2026-12-21）**：`discovery_rate_witness_dates` 的分子此前只有一个布尔
（`witness_same_event`），而列表主行印的一直是离**样本手填 date** 最近的那一行——drifted 的行于是出现
「主行写 `世界日期 2025-06-03 … 另一件事`，而上面一行写 `同事件发现·只算一手来源见证记录的日期 1/8`」，
分子背后没有读者看得见的那一行，看得见的那行还是另一件事。现在 `witness_best` 用与其它同事件挑选相同的
**最早观测**规则选出见证日期命中的那一行（带自己的世界日期与时延，行文本走同一个 `_latency_text`），CLI 在主行
下印一行 `↑ 一手见证日期 2022-01-19：同一件事 · … 世界日期 2022-01-20 时延 2.0 天
（published_at→first_observed_at）`；`other_event_witness_same` 统计「手填 date 判另一件事、见证日期判同一件事」
的行数，并在「其中：」一行里写明 `其中 N 条按一手见证记录的日期是同一件事`——否则「另一件事」会被读成
「库里没有这件事的记录」。实测（合成台账 2026-12-21：HawkOne 样本 date 2024-09-01、见证日期 2022-01-19；
库里有 2022-01-20 发布、2022-01-22 观测的召回与 2025-06-03 的召回）：`same_event` 0/1、
`witness_dates_same_event` 1/1、`other_event_witness_same` 1，主行仍是 2025-06-03 的「另一件事」，
其下 `↑` 行是 2022-01-20、时延 2.0 天（`published_at→first_observed_at`）。

**见证日期命中的那一批行也有自己的时延中位数（2026-12-21）**：`latency_median_days` 数的是**样本手填 date**
判为同一件事的行，而 `同事件发现·只算一手来源见证记录的日期` 数的是另一批行（HawkOne 在后者里、不在前者里）。
后一批行各自的时延此前只出现在分行列表的 `↑` 行上，没有一个汇总，所以「一手来源那天打印的那些记录，我们是
多久看到的」这个问题没有数可答，只能一条条读。现在 CLI 在见证发现率那一行之后印
`同事件时延·一手见证日期命中的行 X 天（N 条可计）`，JSON 里是 `witness_latency_median_days`、`witness_latency_n`、
`witness_latency_inconsistent`。取样规则与头条时延相同但**取的是见证行自己的时延**（`witness_best.latency_days`），
不是头条那一行：没有公开日期、没有观测时间、或者观测**早于**公开日期的行不是 0 也不是一个数（`_latency_of`
写明是哪一种），不进中位数；最后一种单独印
`时延 未核 N 条（一手见证日期命中的行）`，因为「两个日期相矛盾」本身是一条数据发现。实测（合成台账
2026-12-21，与上一段同一台：HawkOne 样本 date 2024-09-01、见证日期 2022-01-19；库里有 2022-01-20 发布、
2022-01-22 首次观测的召回与 2025-06-03 的召回）：`同事件时延·一手见证日期命中的行 2.0 天（1 条可计）`
——头条的 `同事件时延中位数 —（0 条可计）` **不变**，因为手填 date 把 2025 那条判成另一件事；两条线互不代答。
这两行是同一个台账上分别跑出来的，本轮重跑 CLI 逐字核对。

**命中行现在写出是哪几个词让它命中的（2026-12-21）**：`命中` 一直只说是「命中」，没说是样本行的哪个词决定了它，
§五 第 2 条于是只能手写「见证记录的器械是 Rad-G，`product_words_matched` 只命中通用词 `pulse oximeter`」。
现在每个候选行带 `company_words_matched` / `product_words_matched`，结果行带 `company_words_offered` /
`product_words_offered`，CLI 在 `✓` 主行与 `↑ 一手见证日期` 行都印
`命中词 公司 Masimo（1/1） · 产品 pulse oximeter（1/3）`——括号是「样本行提供了几个词 · 这一行命中了几个」，
所以三个产品词里只命中一个家族词会写成 `1/3`，与型号名 `1/1` 在纸上就分得开；`↑` 行带的是**它自己那一行**的
命中词。工具不新增判断：哪个词算「通用」仍由读者定，工具只把命中了的词印在声称命中的那一行上。
实测（合成台账 2026-12-21：`masimo-rad97-2024` 提供公司词 `Masimo` 1 个、产品词 `Rad-97` / `Radical` /
`pulse oximeter` 3 个，标题 `Masimo Rad-G Pulse Oximeter recall`）：`同事件发现 1/1` 的 `✓` 行印
`命中词 公司 Masimo（1/1） · 产品 pulse oximeter（1/3）`；见证行（HawkOne 样本 date 2024-09-01、见证日期
2022-01-19，标题 `Medtronic HawkOne Directional Atherectomy catheter recall`）印
`命中词 公司 Medtronic（1/1） · 产品 HawkOne / Directional Atherectomy / catheter（3/3）`。未命中的行仍在 JSON
里带 `company_words_offered` / `product_words_offered`，所以漏报仍可与命中按同一分母比较。

**Confirmed 日期的命中也有自己的时延中位数（2026-12-21）**：`latency_median_days` 数的是**样本手填 date** 判为
同一件事的行（其中含着 3 条 drifted 的日期），所以它答不了「一手来源确认过日期的那些命中，我们是多久看到的」。
现在 CLI 在 `同事件发现·只算一手来源 confirmed 的日期` 那一行之后印
`同事件时延·一手来源 confirmed 的日期命中的行 X 天（N 条可计）`，JSON 里是 `confirmed_latency_median_days`、
`confirmed_latency_n`、`confirmed_latency_inconsistent`。规则与头条时延相同（无公开日期 / 无观测时间 / 观测早于
公开日期都不报数，最后一种单独印 `时延 未核 N 条（一手来源 confirmed 的日期命中的行）`），**只差在行集**：
只算 `confirmed_dates_same_event` 那批行，drifted 的行不在其中。实测（合成台账 2026-12-21：Masimo 样本 date
2024-05-01 判 confirmed、公开 2024-04-20、首次观测 2024-04-25；Getinge 样本 date 2024-02-01 判 drifted +104 天、
公开 2024-02-10、首次观测 2024-03-01）：头条 `同事件时延中位数 12.5 天（2 条可计）`（5.0 与 20.0 的中位），
confirmed 行为 `同事件时延·一手来源 confirmed 的日期命中的行 5.0 天（1 条可计）`——两个中位数各自只在自己的
行集上算，互不代答。没有一行 confirmed（核验产物缺失或过期）时中位数是 `null`，CLI 也不印这一行。
