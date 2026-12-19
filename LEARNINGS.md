## 2026-12-19 — 15 个测试在日期翻过十天后集体变红，规则一个字没改

`tests/` 里五个文件把「今天」写死成字面量（`2026-12-09` / `2026-12-10`），而被测函数拿这些值和墙上时钟比较。
到 2026-12-19 窗口已经把它们排除在外：`python -m pytest` 实测 **15 failed / 32 passed**，报错是
「最近成功 225.7 小时前」「超过预期周期 24h 的两倍」这类**关于夹具年龄**的话，不是关于被测规则的话。

修法不是放宽断言，而是把夹具换成相对时间：`_day(n)` / `_hours_ago(h)` 用 `datetime.now(timezone.utc)` 回推，
规则与断言原样保留。修后同一批 **48 passed**。

**预防**：任何拿 ISO 时间戳和 `datetime.now()` 比较的测试夹具都不该写字面日期，写相对时间或把时钟注入。
另：CI 的 `selftest` 走 `unittest` 发现，只跑 `TestCase`，这些 pytest 函数**不在 CI 里**，所以它们红了很久也没人拦——
本地 `python -m pytest` 才能看见。

（`tests/test_events_status_respects_cadence.py` 里另有 3 条不是日期问题：`uspto_patents` / `news_mdo` 自 #1376
起被并回父步骤 `patents` / `news`，夹具里的退役名过时了。已改用当前账本名，并新增一条测试钉住合并本身。）

## 2026-12-12 — 两栏都返回 200，浏览器却一条也看不到

首页模块把 `510k` 当成未加引号的 JS 键名。两种宽度的 Chromium 都在第一次 fetch 前停止，
查页面文案的测试却全部通过。现在直接在 Node 下执行渲染出的模块，模拟一栏 503、另一栏返回 K 号。
另外，03:02 UTC 同一次只读查询里，ISO 时间戳与 SQLite 的空格分隔时间按文本比较得 104 条，
按时刻比较只有 43 条。预防措施是窗口两端使用同一时间表示，用跨日测试分别验证来源日期与首次发现。

## 2026-12-09 — 我想为症状改创始人的排序规则，四个测试拦住了

2026-12-09 的简报有 6 条 FDA 召回：Datascope 的 Cardiosave IABP（自动充气失败报警）、Abbott 的 GLP 离心模块、
RayOne 人工晶体等。它们排在**第 17、18、19、23、24、25 位**，而 10 条 510(k) 清关排在 4–13 位。首页只显示 5 条，
一条召回都看不到。

我的判断：KIND_ORDER 里 clearance 和 pproval 同级（都是 2），而 
egulatory 是 4，所以一条 importance 3
的 IABP 召回排在 importance 2 的清关之后。我把 clearance 降到 5，让召回浮上来。改完两处表格一致、页面排序如我所愿。

**跑测试，4 条红了**，都来自 	est_the_ranking_tiers_follow_the_founder_list.py：

    test_clearance_shares_the_approval_tier
    test_clearance_outranks_regulatory
    test_the_whole_list_is_in_the_founders_order
    test_a_clearance_sorts_before_a_regulatory_change_whatever_the_scores

读那个文件的头，Round 374 写得很清楚：

> The list, verbatim: 「优先呈现大型并购、关键技术授权、新型医疗器械审批、重大临床结果和重要监管变化」
>
> KIND_ORDER had clearance at 4 and 
egulatory at 3, so **an FDA clearance for a new device ranked below a
> Medicare coverage policy change** — the list inverted for exactly the category the founder names third.

**510(k) 就是「新型医疗器械审批」。** 每一次 clearance 都是「这个新器械可以上市」。它和 PMA 同级是对的。

而我以为属于「低价值的注册数据」的 510(k)，在代码里另有一处说得更准：

    #  Round 403: registration is the highest-volume, lowest-value lane. Measured 2026-12-07, a three-day window
    #  still returned 50 rows because pageSize=50 is the real cap, so a 66-item brief was 43 trials

**「低价值的注册数据」指的是 	rial（ClinicalTrials 注册），不是 510(k)。**

所以 6 条召回排 17–25 位**不是缺陷，是规则的正常结果**。我改的是症状，代价是推翻创始人明确写下、并且已经
被一次真实倒置教训过的规则。

**回滚了。** 两个表格恢复原值，测试全绿（3957 passed）。

判断链上我错在这一步：看到「重要的事排在后面」就断定排序错了，没有先问**这条排序规则是谁定的、为什么**。
clearance 和 pproval 同级这个事实，在文件里有一条 2026-12-06 的测量撑着（SteriLance 足跟安全采血针的
510(k) 排在两条监管变化之下）——我改之前没读它。



**Prevention**

排序是**规则**，不是**观感**。KIND_ORDER 的每一个档位都能追到创始人给出的顺序；看到某一类事件排在后面，先问「它按规则应该在第几档」，而不是先调档位去让今天的样例好看。

自动化的防线已经在了：`tests/test_the_ranking_tiers_follow_the_founder_list.py` 把档位钉死，**改档位必须同时改测试并说明理由**，否则 CI 红。所以真正的预防不是「更小心」，而是**把规则写成断言**——这样「为了让今天好看」这种动机在动手前就会被拦住。

识别信号：如果我的改动**只影响今天这一批数据**的可见性，而说不出规则层面的理由，那是在改症状。
## 2026-12-08 — 守卫的误伤率是 1/103，而我把那 1 条查清楚了才没有去改它

要判断「_ungrounded 丢判断」是不是太严，先量它丢多少：四天的简报，**103 条里判断被丢 1 条**（12-05 到 12-08：
0 / 0 / 0 / 1）。

那一条是：

    title  : Evaluation of the Superiority of Treatment With RAvulizumab vs Plasma Exchange …
    summary: RAvulizumab对比血浆置换治疗急性NMOSD
    dropped: NMOSD

`NMOSD` 确实在 source 里——所以第一反应是「守卫量错了」。再读一遍：`_pristine` 是**模型的输入**，
而输入是英文标题；`NMOSD` 是**模型自己写出来的缩写**，中文摘要里的「急性NMOSD」也是模型写的。
所以守卫没错：字面上这个记号不在源里。

能不能加缩写匹配？`NMOSD` 展开是 `Neuromyelitis Optica` + `Spectrum Disorder`，首字母给出 **NOSD**，
不是 **NMOSD**（NMO 是 Neuromyelitis Optica 的传统缩写，M 来自 Optica 之外的旧称）。
**首字母法在这里是错的**，而一个错的缩写匹配会把真正的编造放过去。为 1/103 付这个价不值得。

**这一轮什么都没改，改的是我手上的一个数：从「守卫可能太严」变成「守卫误伤 1%，且那 1 条查清了」。**

**Prevention:** 想知道一个校验器是不是太严，先量它在真实产出上的丢弃率，再把丢弃的样本逐条查一遍。
**查完发现该改代码的改代码，发现不该改的，把校准值写下来** —— 否则下一个人会再查一遍，或者更糟，
凭「感觉太严」把校验放松掉。

---

## 2026-12-08 — 一轮里三次：「量出来是 1，其实是 10」

同一轮里我三次把一个正确的实现判成坏的，三次都是命令写错，不是代码错。

**一、`grep -c` 数的是行，不是出现次数。**
简报页是一整行 HTML。`curl … | grep -c 'company?q='` 报 `1`，而那页上有 **10** 个企业链接，我据此说
「回退把功能弄丢了」。`grep -o … | wc -l` 才是次数。

**二、`while read` 循环里嵌 Python heredoc，会吃掉循环的 stdin。**
逐条打开 10 个链接的循环里，每条都调一次 `python -c`；第一条之后循环就结束或读到空，于是打印出
「落空 7 条」。改成先 `write` 到文件再读，同一批链接 **9/9 全部落地**（第 10 个是重复）。

**三、URL 编码手写错。**
`BLUE BELT TECHNOLOGIES, INC.` 我写成 `%2C%20INC.` 手工拼，服务端回「没有这家公司」；而页面生成的那条
（正确编码）打到同一家公司。我拿手写的当证据，差点去改一个没坏的解析器。

**这一轮的共同形状**：三次都是 `2>&1 | Select-Object`、`grep -c`、`while read` 这类**测量工具**出错，
而代码一直是对的。AGENTS.md 列的六个「会骗人的仪器」之外，这三个属于同一类：
**先问这条命令数的是什么，再引用它数出来的数。**

**Prevention**（预防）：凡是「统计/遍历」类命令，先在 3 条数据的样本上验证它数得对，再上真实数据；`2>&1 | Select-Object` 会把 stderr 混进计数、`grep -c` 在无匹配时返回 1、`while read` 里嵌 heredoc 会吃掉 stdin——这三个都在本仓库真实坑过。需要遍历时优先 `python` 单进程跑完（一次解释器启动），而不是 shell 循环套多次 `python -c`。

**Prevention:**
- 数出现次数一律 `grep -o … | wc -l`，不写 `grep -c`；
- 循环里要跑 Python 就把清单先落文件，绝不在 `while read` 里 heredoc；
- 手工拼的 URL 不能当证据，要用页面自己生成的那一条。

--- 

## 2026-12-06 — 用 `git reset --hard` 去"规范化行尾"，把一整个 round 的改动丢掉了

Windows 工作区的 CRLF 让三个"生成物是否最新"的测试在本地红、在 CI 绿。我的处置是
`git rm -r --cached . && git reset --hard`——行尾确实归一到 LF 了，同时**未提交的四处改动整片消失**
（新的 `events_status.py` 之外的三个已跟踪文件回到旧版本，`selfcheck` 从 47 项退回 46 项）。

发现方式很偶然：提交后 `git log -1` 显示的是别人的提交号，`selfcheck` 项数不是我以为的 47。改动本身有记录，
用 `tools/ops/replay_round125.py` 重放回来了——但这是运气，不是流程。

**Prevention:** 行尾问题只处理行尾——`git add --renormalize .`，或对具体文件做 CRLF→LF 转换；
`git reset --hard`／`git checkout -- .` 在有任何未提交改动时都不该出现。要整树归一，先提交，再归一，
然后确认 `git log -1` 的提交号和关键文件的存在性都还是自己刚才那次。


## A page-cached file tests the RAM, not the network (round 93)

Measuring whether the second box could hold offsite backups, a 20 MB `dd` file transferred between the two servers in **3.8 s (4888 KB/s)**. I reported that
as the link speed and started a 2.89 GB transfer on the strength of it. The real rate, measured over a 30 s window during an actual transfer of a file
written long before, was **17 KB/s** - 288x slower. The 20 MB test file was still in page cache: `dd` had just written it, and 2 GB of RAM holds 20 MB
easily, so the transfer never touched the disk.

**Prevention**: measure a rate on data that is (a) much larger than the page cache or (b) written long enough ago to be evicted, and confirm with a
second window while the real job runs. And when two directions are possible, measure both: push `tc -> tc2` was 14 KB/s while pull `tc2 -> tc` (also
cache-warm) looked 300x faster - the direction matters, but not by the factor the cache made it look.

**Corollary for backups**: gzip is the only thing that makes a 15 KB/s link usable. `radar.db` 670 MB compressed to **150 MB (4.5x) in 11 s**, turning
a 13 h transfer into ~2.8 h.

## A single print of a 25,580-key dict cost more than the round itself (round 88)

Reading `k510_lineage.json` to verify four numbers, I printed the whole top-level dict. `edges` holds **25,580** filenames and each holds a list of
predecessors, so the dump was tens of thousands of lines - the tool truncated it, the session burned its output budget, and the four numbers I actually
wanted (`stats.readable`, `filings_with_claims`, `edges`, `edges_resolving_in_corpus`) were five lines deep.

**Prevention**: when inspecting a JSON/DB structure, print **keys and counts only** (`{k: (type(v).__name__, len(v)) for k, v in d.items()}`), then read the
one block that matters. The same rule applies to `SELECT *` on wide tables: select the columns, and `LIMIT` the rows.
## 2026-12-05 — 31 条教训，只有 1 条点名了守它的测试

第 323 轮，按「项目自己的文档也算被测对象」量的。

同一个问题问了两次，第一次的答案是错的：

**第一次（关键词扫）**：31 个条目，11 个正文里没出现 `test_` / `pytest` / `tools/` / `check` 之类的词——
所以「11 条没有执行机制」。

**第二次（把 11 条对到测试文件名）**：大部分其实有。

```
「The page capped at 10 and the export did not」  -> test_compare_export_does_not_lie.py
「Three instruments, three lies…」                -> test_deploy_stamp_measures_code_not_directory.py
                                                   test_ir_urls_were_probed_not_built.py
「I overwrote four production rows…」             -> test_radar_backup.py
「从 release 搬代码…」                             -> test_release.py
```

**所以「11 条没机制」是关于文本的计数，不是关于仓库的计数。** 那是 306、313、314、315、317 每一次都要做的
同一个区分：这个数在数谁。

**真正的缺口是另一件事：31 条里只有 1 条点名了守它的是哪个测试**（`test_deploy_reachability.py`）。
测试大多存在，而条目没说哪一个守着它——**于是下一个人既不能确认它还被守着，也不能发现它已经没人守了。**

**这一轮能钉死的不变量**：文档里点名的每一个 `tests/test_*.py` 和 `tools/*.py` 都必须存在。
一条引用了已被删掉的测试的教训，比一条不引用测试的教训更糟——**因为它读起来像是有人守着。**

`tests/test_learnings_names_only_real_files.py` 守这条。

**还没做的**：给每个条目补一行「守它的是 X」。那需要逐条确认测试真的在测那件事，而不是名字像——
31 条我这一轮没做完，也不打算靠猜补完。

**Prevention:** 每条教训必须点名守它的那个测试；答不出来的，写进 `KNOWN_ISSUES.md` 并在下一轮补测试，不能只留故事。

## 2026-12-07 — 一个一直在变的 mtime，和一个靠样式表色值通过的断言（20 轮性能专项第 12–15 轮）

专项的第 390 轮到第 394 轮，我在同一件事上花了四轮：`/groups` 的缓存**永远不命中**，而我三次都以为是自己键设计错了。

**真相是三行实测：**

```
第 1 轮 mtime 1796595339.6736095
第 2 轮 mtime 1796595340.6226099    ← 差 0.95 秒
第 3 轮 mtime 1796595340.8526099
```

**`reference_slim.db` 正在被 `intel/pipeline.py` 写，所以 mtime 每次调用都在变。拿一个持续写入的文件的 mtime 做缓存失效键，
它永远失效。** 证据不是推理出来的，是缓存条目数：十组的缓存从 10 → 20 → 30，**每次调用都新建一条**。

**为什么我三次都没看出来**：前三次我都在读代码找设计错误，而错误不在代码里——**在我假设「mtime 稳定」这件事上。**
第 4 次我改去打印缓存条目数，一次就看见了。**读数先于读代码。**

**修法**：mtime 舍入到分钟。页面自身有 300 秒缓存，60 秒粒度比它细，读者看不到差别。

**另一件事，同一轮里发现的**：`/groups` 有**两条**重活，`summary` 缓存了，`groups_chart.product_codes` 从来没缓存过
（实测十组 1.833 s）。**我修了一条就以为修完了，因为页面变快了——从 26 秒到 4.7 秒，看起来已经赢了。**
4.7 秒里还躺着另一条 1.8 秒的路。

---

**同一次专项里第二个形状：一条假测试活了很久。**

`tests/test_radar_intel_sources.py` 里有一句 `assert "4" in text`，断言页面里出现了数字 4。

它**一直是通过的**，因为样式表内联在页面里，而 `#4a5568` 这类色值里有 4。

第 392 轮我把样式表抽出到 `/static/app.css`，那个 4 消失了，断言立刻失败。**它从来没在测页面内容，它在测调色板。**

**这个形状和「一个数在对错的题目上」是同一个**：一个数（这里是「4 在不在」）在对错的题目上（调色板而不是正文）。

**同一轮还有第三个**：`assert len(html) > 5000`（当「这是个真页面」的代理）。抽出 CSS 后页面合法地只有 4,045 字节，
断言失败。**用字节数当「内容存在」的代理，会在内容没变而壳变小时误报。** 改成断言 `<!doctype html>`、`<body>`、页脚。

---

**第四个，关于我自己的量具：**

```
grep -c voices_collect /srv/.../tools/voices_collect.py
```

**在文件内容里搜它自己的文件名，得到「0 次」，我据此判断「部署缺失」。** 实际文件 20,525 字节、就在那里、能跑。

**一个变量名和一个路径长得像，我就把两个问题混成一个。**

---

**Prevention:**

1. **缓存失效键要问「这个文件会被写吗」。** 会被写的文件，mtime 是持续变化的信号，不是版本号。
   要么舍入，要么用 `PRAGMA data_version`，要么用内容摘要。
2. **页面变快了不等于修完了。** 修完一条重活后重新量一次，看剩下的时间里还有几条。
3. **字节数和「某个字符在不在」都不是内容断言。** 断言结构（doctype / body / 页脚）或断言那句话本身。
4. **量具本身要能证伪。** 一条断言在改动前后都通过，就要问它到底在测什么——
   第 392 轮的 CSS 抽取不是制造了这个 bug，是**暴露**了它。
5. 守这两条的测试：`tests/test_ten_group_summaries_are_not_recomputed.py`（含 mtime 舍入的两条契约）、
   `tests/test_what_is_actually_removable.py`、`tools/perf_audit.py`（把它做成可重跑的仪器而不是一次性核对）。

## 2026-12-06 — 一个数在对错的题目上（十轮审计的第三次确认）

二十轮专项审计的前十轮，只找一件事：**页面上每一个数，能不能回答「你数的是谁」。**
十轮里这个形状出现了十一次，而我每次都要重新学一遍。

**已经记过的实例**（第 1 条正文里点过名，但一直没单独成条）：

| 轮 | 数 | 它在数谁 | 我以为它在数谁 |
| --- | --- | --- | --- |
| 306 | （数字未记录，见第 1 条） | 渲染文本 | 数据 |
| 313 | 3 个大写产品码的 bare 计数（109） | 页面里的 `ISO`/`IRU`/`DQG` | 产品码 |
| 314 | `EXCUSED` 里 1 个谓词命中了全部路径 | 所有路径的前缀 | 一个路径的形状 |
| 315 | 放过了 0 个 bare 的形状 | `counts[shape]` 缺省为 0 | 该形状的 bare 数 |
| 317 | bare 68 -> 66（剥掉注释后） | 5 条注释里的字符串 | 可见内容 |
| 323 | 「11 条没执行机制」 | 词频 | 仓库里的测试 |
| 328 | 3 条分支全部误报 NO | 正则 `class="crumbs"` | `class="crumbs small muted"` |

**十轮审计新增的三个**：

| 轮 | 数 | 它在数谁 | 我以为它在数谁 |
| --- | --- | --- | --- |
| 1 | `已落库 0`（六页） | `patent_query_total` 里没有那一行 | 抓了 0 条 |
| 2 | 0 行分组表 | `PATENT_NAMES` 为空 | 没有数据 |
| 10 | `已检查 946 个` | `swept_codes` = 普查集（946） | 索引里的行（838） |

**第 10 轮那次尤其值得记**：页面是对的，**是 `failure_index.py` 的注释说 `swept_codes`「数的是索引里有行的码」。**
我信了那句注释，去找一张只有 838 个码的表里的 946 行，用掉一轮才推翻。**注释也是被测对象。**

**而两次是关于我自己的，不是关于代码的**：

- 第 4 轮：第一次计时读 156 秒，因为同时有别的只读工作在跑。干净的是 11.02 / 0.62。
- 第 8 轮：一次改动失败四次，因为我在 1,200 行的文件里用 PowerShell 包 Python heredoc 改，
  引号和锚点歧义是两个独立的错误源。

**这一轮能钉死的不变量**：这张表里每一行都必须同时有轮号、一个数字、和「它在数谁」——
三个都写全才叫一条读数，缺一个就是一句形容。`tests/test_a_count_names_its_subject.py` 守这条。

**还没做的**：把这七条老实例逐条对回它当时的测试，确认测试测的是那件事而不是名字像。
那是第 1 条条目已经记下的同一个缺口，这一轮不再重复记账。

**Prevention:** 引用任何数字前先写清分子/分母、来源表与测量窗口；审计文档里的每个数都要能指回一条命令或一张表。

## 2026-12-05 — 从 release 搬代码，会把 release 之后分支上的一切都漏掉

第 282 轮。上一轮我写下一条规则：搬函数之前先读那个文件的模块说明和每一条 `Round N` 注释。这一轮它
立刻又救了一次，而这次的根因**不是**我没读注释——是我读的那个文件本身太旧。

**发生了什么**：`_patents` 是从**部署的那份代码**里抄的——目录名是 `intel-v4-202611231850`，而
`DEPLOYED_SHA` 指的是 `067305ea`（今天 07:33 的一个合并）。上游 `feat/intel-v2` 在第 81 轮给每个专利分母
加了一个 `at` 字段——那个数**哪一天为真**——落在我抄的那个版本之后。所以我抄到的是一份**没有这个字段**的
`_patents`，注释读得再仔细也读不到它，因为那段注释不在那个版本里。

**怎么发现的**：核对 `MERGE_PLAN.md` 时比了上游和本分支的 `groups.py`。上游一行 `rows.append` 带 `at`，
我的一行不带。两个文件的 `_patents` 逐键比下来，**唯一的差别就是 `"at"`**——而我这边多一个 `sample`。

**量出来的距离**（2026-12-05 第 282 轮）：

```
部署的代码                067305ea，2026-12-05 07:33 —— 「Merge pull request #153 from
                          ChazY11/feat/intel-v2」，pages.py 9,838 行、groups.py **3 组**、
                          `_first_party_url` 出现 **0** 次
那个提交在本分支之下吗      **不是祖先**；本分支领先它 **127** 个提交
目录名说的事               目录叫 `intel-v4-202611231850`（11-23），而 `DEPLOYED_SHA` 指的是**今天**
                          的合并——**目录名是一个时间点，戳记是另一个，两者差了两周**

所以「release 比分支旧」不只是「旧 18 个提交」：部署的是一份 **3 组、零第一手链接**的状态，
而分支是 **10 组、四种第一手形状**。从那份代码搬函数，搬来的是两周前的设计。
```

**规则（第 262 轮的规则要加一句）**：

> 搬函数之前先读那个文件的模块说明和每一条 `Round N` 注释——**而且要从 `feat/intel-v2` 读，不是从
> `/srv/medradar/radar/releases/` 读。** release 是一个时间点，分支是一条线；从时间点抄东西，抄不到那个
> 时间点之后的修复。

**为什么这个错容易犯**：release 目录是「正在生产的那份」，它读起来像是权威。而它恰恰是**最旧**的那份——
比 merge base 还旧。判断哪份是新的，要看 `git rev-list --count <release 那一版>..feat/intel-v2`，不能看
它「在不在线上」。

**同一条根因的三种形态，现在都在这个文件里**：

    第 262 轮   读对了文件，漏了它下面的 4 行修复        （_union_totals）
    第 267 轮   读对了文件，只读了要搬的那几个函数        （Round 68/72/73 全在 _entities 里）
    第 282 轮   读了注释，但注释来自一个落后 18 个提交的版本（_patents 的 at）

**Prevention:** 不从 release 目录搬代码回仓库；从分支 `git show`/`git checkout` 取，并在提交前 `git diff` 确认没把发布版当源码。

## 2026-12-05 — Porting code is not copying functions; it is carrying what they were fixed to do

Round 262. I moved `groups.py` from the deployed release into the branch to give the ten-group pages a
patent block. I read the three functions I needed - `_patents`, `PATENT_NAMES`, and enough of `summary` to
wire them - copied them, and moved on. The page then reported **1,764 trials for Medtronic**.

The right number is **1,682**, and the deployed file says so in a docstring I did not read:

    Round 74, measured: the group page printed 2,170 trials for 强生 and 90 clearances, while the union
    of the same rows holds **2,099** and **85**. Summing `COUNT(DISTINCT x)` per query key (or per
    entity) double-counts anything that two of them share.

    trials       sum of per-query-key DISTINCT   1,764
                 union of the same rows          1,682     <- 82 studies found by two search names
    clearances   sum of per-DUNS DISTINCT          270
                 union of the same rows            268     <- 2 submissions filed under two labelers

`_union_totals` was four lines below the last function I looked at. It is the fix; I copied the code the fix
was written against.

**What made this findable**: the branch and the release express the same number two ways, so running both
against the same store gives a diff for free. J&J came out **2,099 / 85** on the branch after the fix, and
the deployed docstring quotes exactly those two. Two code paths, same numbers, no argument.

**What would have made it preventable**: when copying a function out of a file, read that file's module-level
docstring and every `Round N` comment in it first. A fix leaves two traces - the code that changed and the
comment that explains what changed - and I only ever copy the first.

**The pattern, now five times in this session**: a description and the thing it describes disagree, and the
description is what gets read first.

    K-5  the Caddyfile's comment promised a www redirect; the config did not contain one
    217  a comment said "link by DUNS"; both branches wrote `?q=<name>`
    236  the age was measured from a directory but labelled as the code's age
    K-21 the mitigation's note said a recurrence would leave a trail; the trail went to a log
         nobody read, and the retry had fired 15,247 times
    262  the docstring said "count the union", and I copied the sum

**The one-line version**: 搬函数之前先读那个文件的模块说明和它每一条 `Round N` 注释 - 修复留下两条痕迹，
代码和解释，而我每次只搬代码。

## 2026-12-05 — Delivery is not part of the fix in my head, only in the checklist

Four rounds in a row found the same thing, each in a different place, each time **after** I had written
"fixed":

    81   `for script in deploy/ops/*.sh` - only `.sh`, so `radar_health.py` never shipped to
         `/srv/medradar/ops/`. The live copy and the release copy had the **same md5**, which read
         as "in sync" and was actually "never touched since November".

    82   `deploy/ops/` also holds five units and a polkit rule. No loop copied them; they had been
         installed by hand, one at a time. `medradar-pma-project.service` - shipped in round 53 - was
         never installed, so the PMA projection timer has never run in production.

    87   `tools/selfcheck.py` has no timer and no unit calls it. Forty-two checks, documented as a
         command a maintainer types. Every check added to it, including round 85's schema comparison,
         is only as live as somebody's memory.

    94   The merge plan lived at `map-proto/MERGE_PLAN.md`, beside the worktree rather than in it, and
         carried three different commit counts at once (48, 34, 80).

**The common shape:** the change was correct in all four cases. The question "who runs this, and from
where" was not asked, because it is not part of the change - it sits between writing the code and
verifying the code, and neither side's checklist includes it.

**Prevention, in the order that worked:**

1. Ask the question out loud before claiming done: *does this exist somewhere other than my worktree?*
   That single sentence, asked deliberately in round 94, found the fourth case immediately - the first
   three were found by accident while doing something else.
2. Where a file must travel, make the travelling checkable. `tests/test_deploy_reachability.py` requires
   every file under `deploy/` to be matched by a glob, listed in the drift map, or named in an explicit
   exception with a reason. A new file with no route turns the suite red.
3. Do not test what moves. The merge plan's counts change with every commit; a test on them would be red
   most of the time and green by coincidence, which teaches people to ignore it. Test instead that the
   file is reachable and that it still warns the reader its numbers age.
4. A checker compensating for a deployer is a smell, not a fix. `deploy_drift.py` knew about
   `deploy/ops/radar_health.py` while `deploy_release.sh` silently skipped it - so the symptom was
   watched and the cause was not.

**What made these hard to see:** in three of the four, both sides showed green. Same md5, exit 0, a
passing suite. A gap that both ends describe as fine is not visible from either end.

## 2026-12-05 — A sentence I put in a commit message and later disproved

Commit `f9e04745` ends with a parenthetical:

> (Incidentally: `/ops` at 464 ms is far from the 4-14 s this round's predecessor measured under
> load - worth knowing that the wide range was load, not the page.)

That is wrong, and it sits in the history where a reader will find it without the correction. The
history cannot be rewritten - forty commits later, a rebase to edit a sentence costs more than the
sentence - so the correction goes here and in the next commit.

What the measurements actually say:

    2026-12-05, ten samples from tc2 (Nanjing -> Guangzhou):
        3.63 / 1.31 / 3.59 / 1.55 / 2.33 / 2.02 / 1.41 / 1.12 / 502 / 21.72 s

    2026-12-05, six samples on the host itself (127.0.0.1:8791):
        14.89 / 0.06 / 0.07 / 0.08 / 0.01 / 0.06 s

The 14.89 s is **local**. No wide-area hop is involved, so the wide range is the page and not the
path: K-24's "4-14 s" reproduces on the box that serves it. The single 464 ms reading I generalised
from was one sample of a distribution whose tail I had already been told about, in the entry I was
responding to.

Two failures, and the second is the worse one. A single sample described as representative is an
ordinary mistake. Writing a conclusion about a distribution into a permanent record **while holding
an unresolved question about it** is not: K-24 exists because nobody could explain the range, and I
answered it with one number.

**The transferable part.** A commit message is immutable evidence; it deserves the same standard as
the code beside it. When a reading is a sample, say "one sample"; when the question it touches is
open, do not close it in a parenthetical.

**Prevention:** 提交说明里的每个断言都必须能在仓库或服务器上复现；复现不了的写「待验证」，不写结论。

## 2026-12-05 — Auditing templates with the generator's guard proves nothing

Round 46 built `voice.say`, the check a generated sentence must pass: every number must belong to the
facts. Round 47 tried to run it over the site's existing sentences, on the theory that a page whose
verdict carried a figure the data could not account for would show up.

It cannot work, and the attempt is worth recording so nobody runs it again.

The first method was "a number that appears only inside the verdict, nowhere else on the page, is
probably hand-written". Measured across ten pages: **twelve numbers appear only there** - 5,286,601
and 27.1 on `/areas`, 985 on `/answer`, 138,327 and 108,778 on `/map`, and more. Every one of them
is an aggregate: a total or a percentage that the page's table shows as detail and does not repeat
as a total. The heuristic cannot tell an aggregate from an invention, so it reports a false positive
on the most careful pages.

The second method died on the same rock, one level down: those sentences are **templates**. Each
figure in them comes from `n(some_count)` in the code that renders the page. Running them through
`stray_numbers` and observing that they pass says only that the template was filled - not that it was
filled correctly. **A guard on generated text cannot audit text that was not generated.**

Two process mistakes as well, both mine: I matched `<p class="verdict">` while the site uses
`class="verdict"` on several tags, so five pages looked like they had no verdict at all; and I picked
my own page list, so my "10 of 14" was never comparable to `verdict_sweep`'s "15 of 16". A
comparison is only a comparison when the two sides are the same list.

**The transferable part.** A constraint is only meaningful against something that can violate it. Ask
what class of input the checker is for before pointing it at the inputs you already have - a
trivially-passing audit looks like a success and is the opposite of one.

**Prevention:** 生成物用**独立于生成器**的检查器审计；拿同一套规则自证等于没查。

## 2026-12-05 — A cache that looked broken because I measured it while something else was writing

Round 37 set out to explain the technology map's 17-second cold build. The first measurement said:

    technology_map  cold 21.44 s
    technology_map  warm 15.06 s     <- "the cache never engages"

Two conclusions followed from that second line, and both were wrong.

It does engage. `open_graph(path, taxonomy, read_only=True)` is what the serving path uses, and with
that flag the same call measures `_cut` at **11.63 s cold, 0.00 s warm**. My test script had opened
the graph read-write, and `snapshot_cached` deliberately bypasses itself unless `store.read_only` -
so I was measuring a different function than production runs.

And the 15 seconds was not the cache being slow; it was **the scheduler writing `graph.db` during my
run**. The cache key includes the file's `(mtime, size)`, so a write invalidates it - correctly, since
the projection changed. Repeating the measurement without a writer present gave
**0.75 / 1.22 / 1.24 / 0.82 s**.

I had already written "the TTL change from round 4 never took effect" into a draft commit message
before checking. That claim would have been a false accusation against working code.

**The transferable part.** A latency figure taken on a box where another process is writing is a
measurement of the write, not of the cache. Before concluding that a cache is broken, name the flag
the serving path passes and check that nothing else is touching the file - and when a second reading
disagrees with the first by an order of magnitude, the first thing to suspect is the conditions, not
the code.

**Prevention:** 测缓存/时效前先确认没有写者在跑（检查 load、库 mtime、进程），并把测量窗口写进结论。

## 2026-12-05 — A page tested at the function, and 404 for everyone

Round 36 added `/person`. I verified it the way the earlier rounds had taught me: call `person_page`
with real data, confirm the SVG, the NCT labels, the links, the organisation branch. Nine tests,
green.

Round 38's pre-merge sweep asked a different question - "can a request reach this page" - and the
answer was no. `/person` was mounted on the router but absent from `alpha_gate.PUBLIC_PAGES`, and the
gate returns **404 for unknown paths** rather than 401, with a comment explaining why: "so a page
added without its allowlist entry is invisible rather than unauthorised". Invisible is exactly what
it was. A second assertion in `test_radar_intel_sources.py` pinned the router's route list and failed
too, and neither of them runs inside the tests I had chosen to run.

**The transferable part.** Testing the rendering function proves the function, not the route. This
project already has a check for the route (`test_the_pages_router_mounts_at_the_site_root`) and one
for the gate; the mistake was running a subset chosen by the feature's name instead of by what had
changed. A new page touches four things - handler, route, allowlist, tests - and a green suite over
one of them says nothing about the other three.

**Prevention:** 页面级结论必须打真实路由（HTTP 200 + 关键内容）；函数级测试只能证明函数，不能证明页面。

## 2026-12-05 — Re-serialising JSON is a silent rewrite

Adding one entry to `config/radar/sources.json` produced a diff of **+154 −24**. I had used
`json.load` → `json.dumps(indent=2)`, which is a round trip through a different formatter than the
one the file was written with: every short array the authors had kept on one line was expanded,
every `"record_types": ["regulatory_record"]` became four lines. The actual change was 20 lines.

I reverted the file and inserted the entry as text, keeping the file's own style, and the diff became
**+20**.

**The transferable part.** In a repository where the review of a diff is the review of the change,
re-formatting is not neutral - it hides the change inside itself and makes the reviewer read a
formatter's opinion. Parse, modify, and serialise only when the file is generated; when it is
hand-maintained, edit it as text.

**Prevention:** 改 JSON 前先记原字节摘要；比较用 `read_bytes()`（`read_text()` 会把 CRLF 归一，掩盖差异）。

## 2026-12-05 — A 4-second first byte that was the network, and a warm cycle that could not have helped

Round 62 found an **uncommitted** edit sitting in `tools/warm_pages.py` since round 41: it added `("home", "/")` to the warm list, justified by
"first byte 3997 ms against 388/477/421 ms for /areas, /sources and /ops in the same run". The guard in `tools/deploy.py` stopped a deploy because
of it - which is exactly what it is for, and it also means **the box has never warmed the homepage** (its list has 13 pages, without home).

Then I measured instead of trusting the comment:

    restart → warm cycle finishes (list without home) → first request to / = 7 ms

So the 3,997 ms was not cold start. It was a **cross-region round trip** (the run was made from Nanjing against this Guangzhou host): the other
routes in the same run were 388-477 ms, which is the same story told about the network rather than about the server.

And even if the homepage had been slow: `PAGE_TTL` is **300 s** while the warm timer runs about every 30 minutes, so an entry in that list cannot
keep a page warm between cycles - it refreshes once and the cache expires five minutes later.

Both edits (the one in the tree and the one I was about to write) are therefore **reverted**, and the numbers are recorded here so the next session
does not re-measure the same thing: a latency figure taken from another region is a measurement of the path, and a cache warmer whose period exceeds
the TTL does not warm.

**The transferable part.** An uncommitted fix is not a fix - this programme already says "deploy is part of the round" - but the deeper lesson is
that the *reason* in a comment can be wrong while the code is harmless, and an abandoned edit left in the tree is a claim nobody has checked.

## 2026-12-05 — A receipt that cannot be reconciled is worse than no receipt

Rounds 54–55 tried to let the deployment **prove** its `tests/` belong to its code: the deploy packs a digest, the box recomputes it, equal digests
mean same source, and `check sensitivity` could then answer on the machine that matters instead of deferring to a development checkout. It never
converged, and the way it failed is the lesson.

Every plausible cause was ruled out **by measurement**, not by argument:

| hypothesis | measurement | verdict |
| --- | --- | --- |
| the tests are stale | per-file sha256 identical on both sides; **167 files each, no file present on only one side** | ruled out |
| stale marker | markers were re-read after the fix and matched the release | ruled out |
| 211 `.pyc` travelled in the archive | a real defect, fixed — digest still differed | ruled out |
| path normalisation (`.` vs absolute) | fixed: both forms now give the same value locally — digest still differed on the box | ruled out |
| the tool is inconsistent | rebuilding its own serialisation by hand on the box reproduces its digest **exactly** | ruled out |

So: identical content, identical file set, a self-consistent tool, and two digests that will not meet. The mechanism was **removed** rather than
shipped. The refusal now says a receipt was tried and did not converge (K-22), so the next session starts where this one stopped instead of
rediscovering the same four dead ends.

**The transferable part.** A proof that only ever says "mismatch" teaches everyone to ignore it — and worse, it says *stale tests*, which the
evidence did not support. When three plausible causes have been ruled out and the fourth needs a probe you cannot run this round, the honest
deliverable is the removal plus the measurements. Keeping it would have cost a future session the same three hours and produced the same wrong
conclusion.

## 2026-12-05 — `tar --overwrite` never deletes, so a release quietly accumulates what you removed

The digest work above found this by accident, and it matters far more than the digest did.

`tar -xzf … --overwrite` **overwrites files but never removes** the ones the archive no longer contains. Every deploy therefore left behind whatever
had been deleted from the repository since: stale modules, stale tests, stale fixtures. `deploy_drift` did not see it — it compares the twenty files
it knows about, and a file that no longer exists upstream is not "drifted", it is simply not looked at, **and it is still importable**.

Measured: `tests/` on the box held files the archive did not contain, and the release had been carrying dead code for many rounds while reporting
`0 drifted` every time.

Fix: extract into a scratch directory, then replace each tree whole (`rm -rf` + `mv`), plus carry the root markers (`DEPLOY_SHA`) explicitly because
they live outside every tree. A failed extraction now leaves the running release untouched instead of half-overwritten.

**The transferable part.** "Idempotent sync" is a claim about files that exist. For files that **stopped** existing, `--overwrite` is not sync at all,
and a drift check that enumerates files inherits the same blind spot. Ask of every sync: what removes what is gone?

**Prevention:** 发布解包到暂存目录再整棵替换，并在发布后校验文件清单——`--overwrite` 不会删除已移除的文件。

## 2026-12-05 — A script that overwrites itself mid-run, and a number taken under load

**The deploy script replaced its own file while the shell was reading it.** It extracts a tarball containing a newer copy of itself; a shell reads a
script by offset as it goes, so after the replacement the interpreter read new bytes at old offsets and died with
`Syntax error: Unterminated quoted string` at a line number the file no longer had. `sh -n` passed on the same file, which made it look like a
typo hunt. **Prevention:** the script now copies itself to `/tmp/deploy_release.$$` and re-execs before touching anything. Any self-updating
program has this shape of bug; the guard costs four lines.

**And a 6.2 s latency reading that was mine, not the product's.** The first external request after a deploy measured 6.2 s; the isolated
measurement, taken after the load settled, was **0.069 s** — the first reading was taken while `selfcheck` was still loading the box. The
instrument to prevent this already existed (`latency_sweep --require-quiet`, `--max-load 1.5`) and I did not use it: I typed `curl` instead.
**Prevention:** the deploy now prints the conditions beside the number (`load1=… · verdict=quiet/busy · 首页 首字节=… ms`), so a claim of "0.05 s"
can be checked against what the box was doing when it was taken.

## 2026-12-04 — A baseline is a measurement, so it needs the same conditions as one

`number census` failed with 21 "new" numbers immediately after a deploy. Nothing had changed: the baseline had been written during the deploy
window, when some pages were mid-restart, so it recorded **382** numbers. With every page healthy the same tool counted **401** - and called the
difference new.

**Prevention.** Take a baseline only when the instrument can already see the whole population, and prove it by running the check twice before
accepting. Two identical readings, then accept; one reading is a snapshot of whatever happened to be up.

The same rule decided the round before: the deployed commit id (`现在跑的是 9130613`) looked like an unexplained number on every deploy until it was
classified as an identifier. An instrument that flags its own environment is measuring the environment, not the thing.

# LEARNINGS.md — failures and how they are prevented

Every entry names the mechanism, the evidence, and the change that stops it recurring. If a lesson can be automated, it has a test.

**Round 22 follow-up.** The rule is now enforced by a tool rather than by my memory: `tools/latency_sweep.py` measures every page **together
with `load1` and the warm-up unit's state**, prints the verdict `quiet` or `busy`, and `--require-quiet` exits 1 when the box is not quiet. The
first run of it found a genuine slow page that contention had been hiding: `/area?name=Orthopedic` **2707 ms** server-side on a quiet box.
`/areas` had been in the warm-up list since round 2, the twenty-one pages it links to never were - they now are, and `Cardiovascular` went from
**3399 ms cold to 0.9 ms**.

## 2026-12-04 — The page capped at 10 and the export did not

Round 31 asked the new per-route instrument where the CPU went. Answer, on a quiet box:

    导出(设备)   2090 ms CPU/次
    器械(型号)     95 ms
    everything else  0-5 ms

So one route cost twenty times the rest. The cause was not a slow query: a **name** query resolves up to 25 devices and the device **export** built
per-device detail for **every** one of them (papers ~40 ms, failures ~27 ms each), while the **page** has capped a name query at **10** since round
34. Two surfaces answering the same question with different bounds - and the file was the expensive one.

Fixed by giving the export the page's own rule (`25` for an identifier-shaped query, `10` for a name): **2090 -> 1290 ms CPU per export**, and
measured again in a quiet window with the warm-up unit inactive.

**Two lessons.**

* **A cap the reader cannot see is a silent truncation.** The first version of this change capped at 10 and said nothing; `x-medradar-row-cap: 10`
  and `x-medradar-row-cap-reason: name_query_capped_at_10` exist because the constitution demands the bound travel with the answer.
* **The instrument must refuse to measure a contaminated box.** It reported **13 250 ms** for the same export when run right after a restart,
  because the restart starts the warm-up. It now prints the warm-up state and `--require-quiet` exits 1 - the same rule round 22 gave
  `latency_sweep`.

## 2026-12-04 — A restart is not done when systemd says "stopping"

Measured on 2026-12-04: `systemctl restart medradar-radar-web` while a 1.1 MB `/download?kind=trials` export was in flight left the unit in
`deactivating` for **76 seconds**. The site answered nothing for that whole period and the watchdog never fired, because 2-minute checks with a
limit of three failures give it a **six-minute** blind spot.

Two lessons, both now enforced by the units:

* **a stop must have a ceiling.** `TimeoutStopSec=20` + `KillMode=mixed` turns "hangs until something else happens" into a restart that always
  completes - re-measured with an export in flight: **3 s**;
* **the watchdog's interval is part of its detection time**, not a tuning detail. One minute per check makes the worst case three minutes.

**Prevention.** When adding a checker, write down its detection time as `interval x limit` and compare it with the outage you just had; 76 s of
downtime inside a 6-minute blind spot is invisible by construction.

## 2026-12-04 — Three instruments, three lies, and only the fourth one told the truth

Round 29 set out to explain a CPU percentage. It went wrong three times first:

1. **UTC vs local time.** `journalctl --since` reads the string as host-local time; I formatted `datetime.now(timezone.utc)`. Eight hours off, so
   the window contained no traffic: "0 requests, 40-58% CPU" - which reads as an idle burn.
2. **Permission denied counted as zero.** As user `medradar`, `journalctl` exits 1 with *no output*. Counting lines gave 0 requests again. A count
   that cannot be taken is not the number zero.
3. **A CPU percentage with no denominator.** 56% of a core says nothing until divided by the requests it served.

The honest number, once all three were fixed: **38 requests in 60 s, 760 ms of CPU each, 48% of one core**, and 832 requests an hour of which the
two "scrapers" sent **173** - three a minute. They were never saturating the box; I had been quoting samples taken seconds after my own probe
loops.

**Prevention.** When a measurement has a numerator and a denominator, take both from the same window and prove the tool can see traffic at all
(feed it a window you know contains requests) before believing a zero.

## 2026-12-04 — A phase that records nothing is a phase that hides a second

Round 27 claimed every cost on `/device` had a name. Round 28 put that to the test on the **export** path (`build_view` with `detail_for=None`,
which computes detail for every ref) and found **787 ms recording nothing** out of 1087 ms. The missing block was `field_topics(...)` at the tail
of `build` - the specialty's rising terms, read from the paper corpus.

Two things followed. It is now phased (`topics`), and it turned out to be **954 ms cold once per specialty and 0 ms after**, because
`field_topics` self-caches and round 22's warming of the 21 specialty pages already pays that cost on a running instance. So the honest reading is
not "787 ms of waste" but "a cache that the export path also benefits from".

**Prevention.** When a measurement says "everything is accounted", check it on the *other* call paths into the same function - the page passes
`detail_for=1`, the export passes `None`, and that difference is where the un-instrumented block lived.

## 2026-12-04 — My "clean control instance" was not clean

Round 26 measured a cold `/device` page at 1157 ms on a second instance and I called ~900 ms of it unexplained (K-15). Round 27 phased the last
block (`patents`) and then measured the same pipeline **in-process**:

    build (Arkray USA)  218 ms   papers 73 · failures 36 · patents 22 · resolve 7 · trials 5 · specs 3 · submissions 0.1 · clearances 0
    device_dossier        2.4 ms
    map_page.json snapshot 10-14 ms   (412 KB)
    --------------------------------------------------------------
    ~240 ms, every phase accounted

So there was no missing code path. The second instance I used as a "clean control" **starts a background dataset warm**, and my first request
arrived while it was building - the same instance's *second* request took **8.5 ms**. A control that shares the machine with the thing being
measured is not a control; the previous round's `Zimmer`/`Medtronic` numbers (119/139 ms) were clean because the warm had finished by then.

**Prevention.** When using a second process as a control, wait for its own startup work to finish and prove it with a repeat request; and prefer
in-process measurement with phases when asking "which code path" — it is the only one that cannot be perturbed by a warm-up.

## 2026-12-04 — I overwrote four production rows while "fixing" a scan

Removing the `company_name LIKE` scan needed the four company spellings that `udi_device` had and `udi_company` did not. I wrote an
`INSERT ... ON CONFLICT(labeler_duns) DO UPDATE SET company_name = excluded.company_name` - which **renamed four labelers** in `udi_company`
(`Ebner Medical, LLC` became `EBNER MEDICAL, LLC`) and rewrote their `device_count`.

Recovered by reading the pre-change values out of the verified backup from round 19 (`reference-20261203T231519Z.db`) and updating the four rows
back. Then the real answer appeared: with the canonical names restored, **all but one** of the 12,392 device-table spellings match `udi_company`
case-insensitively (SQLite `LIKE` is case-insensitive for ASCII), and the last one - `Overture Resurfacing Inc` - is a single alternate spelling
covering 102 devices. So the table only ever needed **one** row, not four, and the scan removal is provably zero-loss:
`12,392 spellings - covered 12,392 - uncovered 0`.

**Prevention.** A write that "fills a gap" must never be able to overwrite the thing next to it: `ON CONFLICT DO UPDATE` on a table someone else
maintains is a rename, not an insert. And before deleting a fallback, enumerate what it uniquely returns (here: 1 spelling, 102 devices) rather
than reasoning about counts.

## 2026-12-04 — The idle server was not idle: two scrapers, and a query that scans 4.5 million keys

Round 23 started as "get a clean latency baseline" and could not: every probe came back `busy`. `top` showed **59-60% CPU on the web process
with no real readers**, and the journal showed why - 412 requests in 20 minutes, of which **172 were `/download`** and 92+80 came from just two
IPs (74.7.227.41, 216.73.217.83) walking model names.

Then the cost of one such request:

    /device?query=DCTclock   1421 ms server-side
    query plan               SCAN udi_device USING COVERING INDEX idx_udi_model_nocase
    distinct version_or_model 4,553,483   (out of 5,258,159 rows)

So `version_or_model LIKE '%x%'` has no cheap plan **by construction**: the keys are almost all unique, so any substring search walks ~4.5 M
entries. Deduplicating into a smaller table cannot help here (`brand_name` 339,101 and `company_name` 12,392 could).

**What a throttle can and cannot do.** Added `medradar/radar/expensive.py` - a per-client token bucket on the two endpoints that scan, honest
`429` + `Retry-After`, 12 in a burst then one every 20 s (≈3/min ≈ 5 s CPU/min ≈ a quarter of a core). Measured: burst of 20 → **12 × 200, 8 ×
429**, a second client unaffected. But the scrapers were doing only ~4.6/min, which the old 10/min bucket never touched - **a rate limit is not
the answer when the abusive client is barely above human speed**. The answer is an index that does not scan, and that needs its own window
(estimate 3-6 GB for a trigram FTS over 4.55 M keys against 6.6 GB free). Recorded as P1 in `BACKLOG.md` with the numbers to check first.

**Prevention.** File descriptors, CPU per process, and request mix are as measurable as latency - and any of them can be the reason a page feels
slow. Round 21 taught "record the box's state"; this round adds "and find out what the box is doing".

## 2026-12-04 — The slow page was me measuring while my own warm-up ran

Round 20 left an unexplained 10x gap: `/compare` on a new pair reported `x-response-time-ms: 3000.4` inside the service, while the same
`_company_data` calls cost 0.03-0.31 s in a script. Round 21 added per-phase timings to the response and confirmed the time sat in
`company:X` (1322 / 2097 / 1309 ms) - and then re-measured on a quieter moment:

    warm-up inactive     new pair 75.3 ms · 73.6 ms      cached 7.3 ms
    warm-up running      new pair 2999 ms · 1906 ms

**The gap was the measurement, not the code.** Every one of those "cold" numbers was taken seconds after a restart, which starts the warm-up
unit; on a 2-vCPU box the warm-up took both cores and the reader waited. `_company_data` in a script is 0.17 s cold for a company never touched,
so the queries were never the problem.

**Prevention.** `x-render-phases` now rides on the response, so the next investigation starts inside the request instead of beside it. And a
latency claim must state the box's state: `CPUQuota=50%` on the warm-up unit cut the worst case from 2999 to 2626 ms - real but small, which is
the honest reading that CPU was only part of the contention.

## 2026-12-04 — Every nightly writer was starving on a leak in one page helper

`/company` leaked **~14 file descriptors per request** on the reference database. Measured on the live process: 297 → 338 FDs after three
requests, and it never came down. The cause was `_company_recent_trials`: it opened a reference store when the caller passed `None` and then
returned down any of half a dozen paths without closing it.

**Why it showed up as something else.** In rollback-journal mode a reader blocks a writer, so a few hundred leaked read connections made every
nightly write unreliable: `counts` (`store_stats --refresh`) and `maude scope` (`maude_code_scope --refresh`) both died with
`database is locked` on the night of 2026-12-04, and the ledger recorded one of them with an **empty note** because the cause lived in a temp
log the run deletes.

**How it was found.** Not by reading code: by counting descriptors per route.

    per route, 3 requests   /company +41   /device +33   everything else +0

**After the fix**, same measurement: `/company` 5 requests +3, then flat 16 → 16 → 16 → 16 over twenty requests (the remainder is one
connection per thread-pool thread, not per request). And the step that failed under lock now completes: `maude_code_scope --refresh` **87.9 s**,
12,284 companies.

**Prevention.** A step that fails must carry its reason (the note now falls back to the log's last line). And a long-lived read connection is
not free: the resource cost of a page is a number you can measure, so measure it rather than assume the `finally: store.close()` covers every
path.

## 2026-12-03 — A one-shot that already succeeded cannot be restarted by `PartOf=`

The warm-up unit was `Type=oneshot` with `PartOf=medradar-radar-web.service`. After a restart the journal showed no new warm-up lines and
`/company?q=Medtronic` still took **33.6 s**, because a completed oneshot is **inactive**, and `PartOf=` only propagates a restart to a unit that
is active. The warm-up therefore ran exactly once - at boot - and every later restart left the pages cold.

**Prevention.** `RemainAfterExit=yes` keeps the unit active after success so the restart propagates. Verified: 33.6 s -> 0.16 s on the first
visit after a restart. The general lesson: a dependency edge that looks right on paper (`Wants=` + `PartOf=`) can be a no-op depending on the
unit's *state*, so systemd wiring is verified by reading the journal after a restart, not by reading the unit file.

## 2026-12-03 — CRLF in a shell script, twice in one session

`Path.write_text` translates `\n` to `\r\n` on Windows. The installed watchdog then failed with `unable to execute: No such file or directory`
(a `#!/bin/sh\r` shebang), and a later edit made `sh` answer `set: Illegal option -`.

**Prevention.** `.gitattributes` pins `*.sh text eol=lf`; scripts are installed with `sed -i 's/\r$//'` checked afterwards; the watchdog and the
lock guard are both exercised on the box, not just written.

## 2026-12-03 — `git add -A` swept a runtime artefact into the repo

`medradar/product/activation.json` (a pid and two timestamps) was written by the running app and committed by a broad `add`.

**Prevention.** The licence gate caught it (`tracked data file has no inventory entry`) — the gate stays in the loop; the file is ignored now.
Stage by path when a repo writes runtime state into the source tree.

## 2026-12-03 — A long synchronous build inside a request is an outage, not a slow endpoint

`/api/meta` hung 25 s and the service accepted connections without answering for 30 s on **every** path; a restart cured it. The app runs sync
handlers in a 41-thread pool, so a handful of callers behind one lock looks dead from outside.

**Prevention.** Background warm-up + bounded 503; a 2-minute watchdog that restarts after three failed `/healthz`; restore first, then diagnose.

## 2026-12-03 — My own full self-check wedged the live site

Running `tools/selfcheck.py --record` (36 export audits) against the served process saturated the same thread pool and took the site down.

**Prevention.** Heavy verification runs are throttled or run against a copy; the watchdog bounds the damage; the incident is recorded rather than
attributed to a mystery.

## 2026-12-03 — Two tests were passing for the wrong reason

`test_api_reports_configuration_and_change_feed` fetched `/data-status` (a path that never existed — the SPA catch-all answered it with 200), and
`test_spa_serves_index` asserted a shell that never had data.

**Prevention.** When deleting a catch-all, re-read every test that could have been passing through it. A passing assertion on a wrong URL is worse
than a failing one.

## 2026-12-03 — A guard check caught a break I introduced

Moving `code leaders` earlier put a `$PY` call inside the span `tools/check_nightly_lock.sh` extracts, so the guard became untestable
(`PY: parameter not set`).

**Prevention.** An explicit sentinel now marks the boundary; the check stops there. The lesson generalises: a test that extracts part of a script
must be given an explicit boundary, never an implicit one based on "the next step".

## 2026-12-05 — A cap was set past the limit it was capping

`openfda_maude` had been failing on every attempt since 2026-11-24: **580** consecutive failures, `watermark: null`, `last_success: null`. Round 60's
audit read that as a blocked source and wrote down what it would take to unblock it ("an unblocked live sweep"). The ledger held the answer in one
row: `sync_checkpoint` said `scope=window, cursor=25974`, and `MAX_ROWS_PER_SCOPE` was **40,000**. The guard is `if skip >= max_rows: end the scope,
resume in a later cycle` — placed 15,000 rows past the wall, it could never fire, so every resume re-sent `skip=25974` and openFDA answered
`400 Bad Request: "Skip value must 25000 or less."` (measured on 2026-12-05: `skip=25000` → 200, `skip=25001` → 400). A cap that exceeds the limit
it caps is not a cap, it is a comment.

**Prevention.** Every pagination ceiling is now justified against the API's own limit and measured, never chosen as a round number: 25,000 is the
openFDA wall and the cap is 20,000, so the guard fires while the API still answers. The rule generalises to any guard: **a guard that has never
fired is evidence about the guard, not about the condition** — before trusting that it would fire, show that it can. And the corollary that cost
three months here: "the source is blocked" is a conclusion, so it needs the same evidence as any other, and the checkpoint row was one query away
the whole time.

## 2026-12-05 — A budget that counted heads let the worst entities through

`person_audit` reported 16 of 992 names as organisations — **1.6%**, comfortably inside a 5% budget.
Then the loaded table was ordered by how much evidence each name carries, and the first seven
places were companies:

    Johnson & Johnson Pharmaceutical Research & Development, L.L.C.   24 trials
    Johnson & Johnson Pharmaceutical Research & Development, L.L.C.   13 trials
    Janssen-Ortho Inc. Clinical Trial                                  11 trials
    Ortho Biotech Products, L.P. Clinical Trial                         9 trials

Both numbers are true and they answer different questions. 1.6% counts **names**; 7.8% counts
**rows**; 45% counts **the twenty busiest entities**. A handful of wrong entities carry dozens of
trials each, so they lead every "most active" ordering while the headcount budget reads green.

**Prevention.** The audit now reports all three figures with three budgets — name share, row share,
and share of the busiest twenty — and the row figure is the one that governs. Generalises to any
entity-quality metric: **count what the entities do, not how many of them there are.** A small
number of very active wrong things is exactly the failure mode a headcount is blind to, and it is
the same mistake as counting rows instead of records: both count the wrong noun.

### 2026-12-09 — 一条看起来像错的，是对的

**看到的**：简报里有一条「SYNOPSYS INC 业绩公告」。新思科技是芯片设计软件公司。第一反应是又一个名字撞匹配，像当天的 `BIOTECH` 一样。

**查了什么**：

```
link_entity('SYNOPSYS INC 业绩公告…', names)  → ('SYNOPSYS', '161499579')
SELECT COUNT(*) FROM udi_device WHERE labeler_duns = '161499579'  → 11
  Simpleware ScanIP Medical | Radiological PACS-dedicated management
```

**结论**：新思科技通过 Simpleware ScanIP Medical 有 11 条器械注册——那是影像处理软件（SaMD）。**不是撞匹配，是真注册人。**

**而且模型也已经判对了**：重要性 **1/5**，判断写「属 EDA 厂商财报，非器械情报，参考价值有限」。

**教训**：同一天里两种「看起来不对的公司名」需要不同的结论。`BIOTECH` 是**注册表里的类别词**撞上了另一家的名字，那 17 台器械属于别人；`SYNOPSYS` 是**这家公司自己**有器械注册，那 11 台属于它。

**判据不是「名字像不像器械公司」，是「这个 DUNS 名下有没有器械」。** 前者靠直觉，后者一条 SQL。

**预防**：怀疑一条企业关联时，先按 DUNS 查 `udi_device` 计数，再判断是撞匹配还是真注册人。名字直觉只能提出问题，DUNS 才能回答。

## 2026-12-10 — Reset --hard ate uncommitted work, three times in one night

**发生了什么**（222 / 228 / 231 轮各一次）：改完文件、还没 `git add` 就执行 `git checkout -b … origin/main` 与
`git reset --hard origin/main`，**未提交的改动被清空**。`git status` 显示干净、`git commit` 报 `nothing to commit`；
231 轮那次更隐蔽——文件提交了、PR 合了，但**同一次编辑的 `LEARNINGS.md` 被 reset 吃掉，直到核对 main 才发现**。

**另有一次同源的定位错误**（229 轮）：按「含 ENG-229 注释」定位给 `build()` 加守卫，第一处匹配落在 **dataclass 字段**上，
把 `try:` 插进类体，导入直接 `NameError: _reference_path`。

**为什么危险**：三次都不是逻辑错，而是「看起来成功了」——工作区干净、`ast.parse` 通过（替换其实是 no-op）、
相关测试全绿（改错的那块没被覆盖）。只有 CI 与核对 main 才暴露。

**预防**：

- **改完立刻 `git add && git commit`**，再切分支；`reset --hard` 只用于确认干净状态，绝不夹在编辑与提交之间。
- 提交后**核对 `git log --stat` 里出现了所有预期文件**，不要因为「commit 成功」就认为文件进去了。
- 定位插入点时锚点必须带上**它后面那一行**（本次改成「注释后紧跟 `for number in sorted(submissions):`」才唯一且正确）；
  `anchor_check.py` 只回答「唯一吗」，不回答「是你要的那块」。
- 任何 `replace()` 之后断言**替换次数**，不要用 `ast.parse` 当验收——它对 no-op 也通过。


---

## 2026-12-10 · 一个工具的三行代码，让「已发布」变成「没生效」

`tools/ops/recompute_event_ids.py` 是 Round 171 建的正确工具：重算 `event_id`，`--dry` 只打印计划，
`--apply` 才写，而且明确写了「**Rewrite, never delete-and-rescan**」——因为窗口化的源只回看几天，删了旧行
就永久丢了。

它在生产上跑过一次，此后一直「存在且可用」。

实测这一轮第一次在真库上 `--apply`：

```
事件 2000 条 · 要改写身份 66 条 · 真重复要删 66 条 · 读不出 0 条
sqlite3.IntegrityError: UNIQUE constraint failed: intel_event.event_id
  line 125  connection.execute("UPDATE intel_event SET event_id = ? ...", (new_id, old_id))
```

**`--dry` 通过了。统计是对的（66 / 66）。坏的只有执行顺序：先 `UPDATE` 后 `DELETE`，而一行已经正确的
记录仍然占着那个 id。**

改成先删后改，跑通：`已改写 13 条 · 删除真重复 66 条`，再 `--dry` 显示 `要改写 0 · 真重复 0`。

**教训不是「顺序要小心」，是 `--dry` 通过不等于 `--apply` 能跑。** 一个只在 dry 模式下被验证过的工具，
和一个从未被运行过的工具，在「能否交付」这个问题上是一样的。这类工具的价值全在执行那一半。

**预防**：`tests/test_recomputing_event_ids_frees_the_id_first.py` 四条用例（顺序、dry 不写、最早发现者
胜出、二次运行幂等），都用真 SQLite 而不是 mock——因为 bug 就在 SQLite 的唯一约束里。

---

**Prevention**：把页面上的**每一处「没有」都写成可核对的断言**——先列该页声称缺什么，再用同一把尺（数据库查询 + 页面 grep）证明它真的缺；任何「没有」与同一屏幕上的具体数据冲突时，以数据为准并立刻改写那句话。

## 2026-12-10 · 我自己的折叠统计错了 15 倍，而它差点成为「根因」

上一轮为了修 `/company?q=歸創通橋` 的「6 条」（实际 4 个事件），我按 `type|date|subject` 折叠统计，
得到 **2,000 行里 994 行多余（50%）**，并据此写下「那是系统性的」。

这一轮 `recompute_event_ids.py --dry` 给出的真数字是 **66 条**。

差别在键：我的键是 `type|date|subject`，工具用的是**完整的 identifying parties**（acquirer/target/
owner/supplier/buyer/manufacturer/subject/product）。`subject` 为空时，我的键退化成 `type|date|`，
把 `regulatory_approval|2026-11-10|` 下 **8 个不同产品**的审批折成 1 个。

所以 994 里的大部分不是重复，是**我的规则在制造重复**。上一轮我已经发现并修了「subject 为空不折叠」，
但**没有回头重算那个规模数字**，而是把它写进了 KNOWN_ISSUES 当作结论。

**预防**：改了一条统计规则，就必须重跑那个统计。一个数字在规则被修好之后不会自己变对。

---

**Prevention**：把页面上的**每一处「没有」都写成可核对的断言**——先列该页声称缺什么，再用同一把尺（数据库查询 + 页面 grep）证明它真的缺；任何「没有」与同一屏幕上的具体数据冲突时，以数据为准并立刻改写那句话。

## 2026-12-10 · heredoc 里包代码块，第五次

用 `pwsh -c @"..."@` 写一个含三反引号代码块的 Python 字符串时，here-string 会提前收尾，报
`unterminated triple-quoted string literal`，而 **exit code 是 0 或 1 但文件没改**——这次 `LEARNINGS.md`
的追加就静默失败了，只有输出里那行 `SyntaxError` 说明它没发生。

同一形状已经五次（AGENTS.md 第 4 号陷阱 + `LEARNINGS.md` 的「一个数在对错的题目上」）。
**写超过三行的 Python，就用 write 工具落一个 `.py` 文件，再 `python file.py`。** 不要和 here-string 的引号
规则搏斗。


---

**Prevention**：**不把 Python 源码塞进 PowerShell here-string。** 要写多行脚本，先用 write 落成本地 `.py` 文件再执行；here-string 只用于不含反引号、不含 em dash 的单行命令。写完后必须核对 `git diff --stat` 里出现了目标文件，因为这种失败**退出码可能是 0**。

## 2026-12-10 · 「卡在我们的分段器」对 732 份文件是假话

上一轮把 818 份「+29 解码成功但分段器仍读不出章节」的摘要按原因分了类，实测：

```
370  解码后仍是噪声    原文是 `ä¾ Öî¼7¬Ûê\x90y…` —— 没解开的 PDF 文本流
362  同一类（被长度判据分到别处）
 53  真的是一份摘要，标题不在我们的十九种模式里     ← 只有这些值得加正则
 27  行政变更通知信，本来就没有章节                 ← 返回空是对的
  6  太短，不可能是摘要
```

**所以 818 份里 732 份根本不是「卡在我们的分段器」。** 它们的正文从来没可读过——`K102000` 的原始文本是
`ä¾ Öî¼7¬Ûê\x90y\x86%!nFÀ\x96>ã`，那是二进制，不是带奇怪标题的散文。

那句话把一个**读取失败**说成了一个**我们没做好的事**。它有两个代价：读者去别处找内容（而这里确实没有），
下一个维护者去加标题正则（而正则对二进制无效）。

`GAP_TEXT_UNREADABLE` 现在覆盖这一类，措辞是「正文读出来是二进制噪声，不是文字——是 PDF 的文本流没解开」。

**判据必须是 ASCII 字母占比，不是 `isalpha()`。** 这些噪声里全是 Latin-1 字母（`ä`、`¾`、`Ö`），
Unicode 感知的计数会把二进制读成散文：`K102000` 的 `isalpha` 占比高到能通过 45% 的线，ASCII 占比不能。

**而且不能有下限。** 第一版写的是 `if 0 < letter_share < 0.45`，于是 `ä¾Öî¼` 重复 400 次（ASCII 占比
**恰好 0**）被排除在新分支之外——最坏的情况被条件语句挡在门外。测试
`test_latin1_letters_do_not_count_as_prose` 就是为此而写。

---

**Prevention**：把「我们读不出」拆成三类分别计数：**解码失败 / 解码成功但无文字（扫描件）/ 有文字但分段器没命中章节**。任何「卡在分段器」的说法必须先给出三类各多少份；只有第三类才是分段器的问题。

## 2026-12-10 · PowerShell here-string 吃掉 Python 引号，第六次

`pwsh -c @" ... "@` 里放含三反引号代码块或含 `—` 的 Python 字符串，here-string 会提前收尾：

```
SyntaxError: unterminated string literal (detected at line 5)
  new = '        # No lower bound: a share of **zero** is the worst case, not an excluded one — ä¾Öî¼ ...
```

而**命令的其余部分照常执行**，所以输出里混着「已改」和 SyntaxError，文件其实没改。

前五次分别记在 AGENTS.md 第 4 号陷阱和本文件。**这已经是稳定复现的第六次**，不是偶发。
超过三行的 Python 一定用 write 工具落成 `.py` 文件再 `python` 跑；一次 edit 工具调用能做的事，
不要交给引号规则。


---

**Prevention**：同一机制的第二次发作——**脚本一律走文件**（write → 执行），不在命令行里拼多行 Python。若必须用 here-string，先断言产物长度或 `git diff --stat` 非空，再继续；只看到 SyntaxError 而没有文件变化，就说明这次改动没发生。

## 2026-12-10 · 那 732 份是扫描件，`pdftotext` 也说没有文字

`K102000` 的 sidecar 一直写着 `has_text_layer: true`，`streams_found: 5 · streams_decoded: 5` ——
所有内容流都解开了。所以问题不在解压。

下载那份 PDF 直接看：

```
Creator:   PFU ScanSnap Manager 5.1.51 #S1500
Producer:  Adobe PDF Scan Library 3.2
Pages:     4

pdftotext（独立的另一个实现）→ 4 个字符
```

**是扫描件，没有文字层。** 我们那 854 字符是扫描仪字体的残片（`ä¾ Öî¼7¬Ûê\x90y…`），不是文字。

根因在 `medradar/radar/pdf.py`：

```python
if len(text) < min_chars:
    result.reason = "text_too_short"
    return result
result.has_text_layer = True        ← 长度被当成了「有文字层」的证明
```

854 > 200，于是通过。改成加一道**可读性**判据（ASCII 字母占比 ≥ 45%），不过关时
`reason = "no_readable_text"` 且 `has_text_layer` 保持 False。实测噪声占比 0.152、正常文本 0.824。

**这一层修的是下一次采集**；已经存下的 732 份 sidecar 仍是旧结论。页面在上一轮已经用渲染层的
`GAP_TEXT_UNREADABLE` 兜住了，所以读者今天看到的是对的措辞。两层都要有：渲染层不撒谎，采集层不再产生假数据。

---

**Prevention**：对每一份「读不出文字」的文件落一条 `text_state` 证据（`empty` 必须来自 pdftotext 真的返回空，而不是解析器抛错），并记录页数与字节数；把「扫描件」当作**逐份实测标签**，不是整批推断。

## 2026-12-10 · 扫描件能 OCR，代价是 5.7 小时

`tesseract 5.3.4` 在这台机器上，`pdftoppm` 也在。对 `K102000` 第 2 页 OCR（150 dpi, `--psm 6`, 6.05 秒）：

```
Re: K102000
Trade/Device Name: Imagys
Regulation Number: 21 CFR 892.2050
Regulation Name: Picture archiving and communications system
Regulatory Class: II
Product Code: LLZ
```

**那正是 17 个问题里第 1 个的答案，而且带着 FDA 自己的分类。** 产品名 `Imagys`、厂家 `Keosys S.A.S.`
（法国），之前这一页只有一个 K 号和一句「二进制噪声」。

成本：200 dpi 14 秒/页，150 dpi 6 秒/页。732 份 × 4 页 = 5.7 小时；只跑前 2 页 = 2.8 小时。
一次 `server_exec` 跑不完，必须切成 `--limit N` 分批，或者装成 systemd unit。

**下一轮**：一个 OCR 回填工具（**还没建**，所以这里不写路径——`test_learnings_names_only_real_files`
会检查 LEARNINGS 里提到的工具都真实存在，那是对的，本文件因此不点名一个不存在的文件）。它要对
`status=text` 且 `no_readable_text` 的 sidecar 做 OCR，带 `--limit` 分批、`--dry`、`--pages` 控制页数，
把结果写回 `sections` 并标 `text_source="ocr"`。先跑 20 份验证，再分批推。


---

**Prevention**：OCR 只在**已证明没有文字层**（pdftotext 返回空）且该文件值得时才跑；批量前先跑 3 份算出每页秒数再外推（实测 6.05 秒/页 → 3,282 份约 5.7 小时）。把「要不要跑」变成一次可审的计算，而不是一次通宵。

## 2026-12-10 · 我追了三轮「给分段器加正则」，方向是错的

三轮的路线是：818 份解码后无章节 → 分五类 → 说 53 份是「摘要但标题不认识」→ 想加模式。这一轮把 3,282 份
`has_text_layer=True` 但无章节的也细分了：

```
1,750  通篇可读
1,108  前半可读后半乱码（自定义 CID 字体，不可恢复）
  280  通篇噪声（可 OCR）
  144  太短
```

然后抽查那 1,750 里的 `K212428`（7,021 字符）和 `K202063`（13,209 字符）：

**两份都只有 FDA 覆盖信，没有厂家摘要。**

```
K212428: Dear Diamond Wallace: We have reviewed your Section 510(k) premarket notification…
K202063: Page 2 … controls provisions of the Act. Although this letter refers to your product…
```

`_HEADING_RE` 在 `K212428` 上命中 **0** 个标题——不是模式不够，是**那 7,021 字符里没有任何章节可言**。厂家的
510(k) Summary 压根没在这份 PDF 里（FDA 只把决定信归档了）。

**所以「加正则」解决不了这一批。** 它们缺的是**另一份文件**，不是更好的正则。而 `K202063` 唯一命中的
`Indications for Use` 后面跟的是 `Form Approved: OMB No. 0910-01`，被 `_FORM_SCAFFOLDING` 正常过滤——那也是
对的。

**教训不是「先看原文再改代码」（那已经写在 LEARNINGS 里），是更深一层：我连着两轮把「分类」当成了
「诊断」。** 分类告诉你 53 份长什么样，不告诉你它们为什么那样。真正需要的一句话是「这 7,021 字符里有没有
一个标题」，而我只是 grep 了 `Device Description` 就下了结论——那正好是「一个数在对错的题目上」的第十四例。

**现在的判断**（有证据）：那 3,282 份里，能靠改分段器救回来的接近零。真正的出路只有两条，而且都不是正则：

* **OCR**（631 份扫描件：78 新判据 + 553 旧判据误判）——已验证可行，6 秒/页
* **重新抓取**（那些只有决定信的 filing，如果 FDA 有单独的 Summary 文件，就是另一个 URL）

**在没验证「FDA 有没有那张 Summary」之前，不要再动 `SECTION_PATTERNS`。**

**Prevention**：给解析器加规则之前，先把未被规则覆盖的样本**按可机读特征分层**（有无文字层 / 页数 / 首段是否像标题），用分层结果判断「是规则漏了」还是「原文根本不是那种结构」。连续两轮想加正则而未分层统计，就停下重新分层——三轮的方向错误比一次慢更贵。


---

## 2026-12-10 · 我把 `_brand_fts` 提前，换来四个更糟的结果，然后回滚

上一轮末尾我写「下一轮检查 `resolve()` 里还有没有别的先问型号再问品牌的路径」。找到了一个：`LINQ` 解析到
`Hetaida / Linqing HeTaiDa Medical`（公司名含 `Linq`），而不是 Medtronic 的 `Reveal LINQ`。

于是我把 `_brand_fts`（品牌名 trigram 搜索）从 L574 提到公司名分支之前。部署后实测：

```
LINQ       → WavelinQ (TVA MEDICAL)              ← 还是错，WavelinQ 也含 linq
Medtronic  → Medtronic (brand) · STRYKER         ← 品牌名含 Medtronic 的第三方设备
Abbott     → Audit MicroControls (AALTO)         ← 同样
K263827    → （无结果）                           ← 批文号查不到了
```

**四个查询里三个变错，一个变成查不到。** 立即 `git revert` 并部署回滚版。

回滚后：

```
K263827    （无结果）     ← 仍无结果，所以那不是我的回归，是独立问题
Micra      → Micra™ MEDTRONIC            ✅
Medtronic  → INFINITY™ MEDTRONIC SOFAMOR ✅
LINQ       → Hetaida (Linqing)           ← 回到原来那个已知缺陷
```

**根因**：`_brand_fts` 是**子串**匹配。把它提到前面，等于让「任何品牌名里含这个字符串的设备」抢在所有
更精确的匹配之前——包括批文号。`LINQ` 的子串在 gudid 里有 `WavelinQ`、`Reveal LINQ` 等多个，谁排第一是
FTS 的相关性，不是用户的意图。

**这条线到此停止**（同一问题第二次尝试，第二次失败）。真要做，需要的不是调顺序，而是**按匹配类型分级**：
批文号 > DI/DUNS > 型号精确 > 品牌名精确 > 品牌名前缀 > 品牌名子串 > 公司名 > 型号子串。现在这个函数是
一串 `if not refs:`，天然只能表达「先到先得」，表达不了「先到但更弱的不该压过后来的更强的」。

**那是一次重构，不是一次修补。** 记在这里交下一轮或人类决策。

**`K263827` 查不到是独立缺陷**：回滚后仍无结果，说明 `udi_premarket` 里没有这个批文号，而 `_ref_from_corpus`
也没能构造出 ref。`/device?query=K263827` 之前能显示页面（第 21 轮读过它），所以要么那条路径后来变了，要么
我当时读的是缓存。**下一轮查这个，它比 `LINQ` 严重——一个能查的批文号现在查不到。**


---

**Prevention**：动查询计划之前先定「四次读数」——改动前后各跑相同样本两遍，四组数一致才认；任何一项变差就回滚，不留「先上再观察」。并在同一轮把回滚步骤写进提交说明，否则下一个人只能靠猜。

## 2026-12-10 · 判据 002：安静日的顶部不再是两句「没有」

`/daily` 之前让读者先看到两个负面块：

```
今天没有重要的新事——53 条里 8 条标了 4 分及以上，但都是往期报过的；7 条今天新收的，都不在重要档
⚠ 3 路最近没有新数据…请按天数打折读
```

两句都真，两句都赶人。**一个有 10 分钟的研发总监读完这两行就关标签页了**，而同一页里有
`Medtronic leads $38M investment in heart failure startup Berlin Heals`。

现在中间插一条：

```
今天最值得读的一条（3 分）· regulatory
States are writing their own playbook as federal health AI rules remain murky
```

它取的是**新鲜行**里分数最高的一条（`_imp_fresh == 0` 时才有意义，且 `_best` 从 `not repeat_of` 里选）。
我第一次写的条件是 `max(items)` + `score < 4`，从来不触发——因为那天页面上最高分 4 分是**往期**行，
`max` 取到它，`< 4` 就是 False。**naming a row the reader already saw last week is not what this is for.**

---

**Prevention**：给「安静日长什么样」写一条固定断言（页面上必须出现什么、不能出现什么），放进测试；判据类改动一律先有这条断言再改代码，否则「顶部两句没有」会随实现漂移。

## 2026-12-10 · 上一轮我报的「`K263827` 查不到」不存在

上一轮我写「`K263827` 查不到是独立缺陷，比 `LINQ` 严重」。查完：

```
页面 /device?query=K263827:  FARA DRIVE+™ Steerable Sheath · 有「章节构成」   ✅ 正常

resolve(ref, 'K263827')                          → 0 台
resolve(ref, 'K263827', corpus_root='.../corpus510k') → 1 台  by=cdrh_docs_summary
```

**我测试时少传了 `corpus_root`。** `_ref_from_corpus` 需要它才能从语料构造 ref，而页面调用时传了。

**这是「一个数在对错的题目上」的第三次，在同一段代码里**：第 41 轮我把 `Micra` 的误解析归因成 token 选择
（错），第 42 轮我把子串搜索提前导致三个查询变错（部署后才发现），第 43 轮我把自己的测试代码的缺参当成
产品缺陷并写进了 LEARNINGS。

**共同的形状**：我在**一个不完整的调用**上得出关于产品的结论，而不是在**用户实际走的那条路**上验证。
页面能查到的东西，我的脚本说查不到——那一刻正确答案是「我的脚本错了」，不是「产品坏了」。


---

**Prevention**：报「查不到」之前，用**同一把尺**复核两次：一次 curl 生产页、一次直接调函数看返回值；两次都空才写「查不到」。只凭一次页面结果下结论，会把「没接线」误报成「没数据」——这已经发生过多次。

## 2026-12-10 · 时间轴说「没有一条带日期的证据」，同一屏的卡片上印着「批准 2014-04-17」

`/device?query=K133006` 自相矛盾：

```
§1 卡片：  K133006 · 文本 · 14,838 字符 · 批准 2014-04-17
证据时间轴：没有一条带日期的证据。
            这台设备在注册表里没有发布日期，失效、试验、论文也都没匹配到日期
```

`_device_evidence_timeline` 有四条 lane：`publish_date`（注册）、失效、试验、论文。**没有「批文」这一条**，
而代码注释解释的理由是「clearances (the table stores no FDA decision date)」——**那句话在第 611 轮就不成立了**，
那轮给 `DocumentSummary` 加了 `decision_date`，§1 现在就在渲染它。

所以一个「只有批文日期这一条时间证据」的设备，页面上一半说有时间、一半说没有。

修法：加第五条 lane，从 `timeline.clearances[k].decision_date` 取。

部署后：

```
证据时间轴 — 共 1 条（批文 1）
2014-04-17 · 批文 · FDA 批准 K133006——NEOV DIODE LASER FAMILY
批文用 FDA 的决定日期（§1 卡片上那个）。
```

**修完立刻暴露两处连带问题，都在同一轮解决**：

1. `kinds` 的元组 `("注册", "失效", "试验", "论文")` 不含「批文」，所以计数写成 `共 1 条（）`——括号空着。
2. 那句「批文确实没有日期可放——510(k) 摘要只存「器械描述」与「适应症」两节，没有决定日期」现在是**假话**。

**两个测试也在断言旧文案**（`test_the_device_timeline_formats_dates_and_refuses_degenerate_model_keys`、
`test_the_timeline_no_longer_claims_patents_have_no_date`）。它们不是「测试坏了」，是**测试钉住的那句话被产品超过去了**——
改成钉住新句子，并在测试里写清为什么。**一个测试断言一句会过时的话，它迟早会阻止产品说真话。**

**这一轮的形状**：一个注释里的理由（「表里没有决定日期」）在 40 轮之后失效了，而代码按那个理由建了结构。
注释不参与编译，但它决定后来的人相信什么。

**Prevention**：把页面上的**每一处「没有」都写成可核对的断言**——先列该页声称缺什么，再用同一把尺（数据库查询 + 页面 grep）证明它真的缺；任何「没有」与同一屏幕上的具体数据冲突时，以数据为准并立刻改写那句话。

---

## 改测试夹具改到第三轮才发现：问题在读数方，不在夹具

**形状**：R38 给 source_state 加了一个列（enabled），随后三个测试文件的夹具全部报
Incorrect number of bindings supplied。我连着三轮改夹具：手动补值 → 正则补值 → 又手动补值，
每轮修好一部分、弄坏另一部分（有一次把一行字符串改成了 SyntaxError）。

**真正的问题不是夹具**，是读数方：measure() 只认一种列集。它请求 enabled，列不存在就抛异常，
而当时的 except sqlite3.Error 把异常当成「整张 source_state 都读不到」，于是**所有源瞬间变成未追踪**——
夹具的报错只是把这个真实缺陷放大出来。

**修法**：读数方吃两种形状（有 enabled / 没有 enabled），夹具改用**具名列**插入。两者都做到之后，
三层改动（生产库有列、旧库没列、夹具五花八门）各自能跑。

**Prevention**：给一张表加列时，**先让读它的代码在新旧两种形状下都能跑**，再去改数据与夹具。
否则你会在夹具上花掉一轮，而生产上的老库仍然读不出来——那才是这个缺陷真正的受害面。

## 2026-12-11（第 301–302 轮）· 尺子量错了对象：`event sweeps` 报停摆，其实是「还没到期」

`selfcheck` 的 `event sweeps` 连红，报的是「已停摆（成功过，但超过阈值没再成功）：
`news_mdo`（最后成功 16.2 小时前）、`uspto_patents`（最后成功 16.2 小时前）」。
去查扫描链——没坏；去看账本——两个源确实各跑过一次。

**真正的错在判据**：检查器用同一个 `--max-age-hours 6` 量所有源，而库里写着

```
source_state.cadence_hours  uspto_patents = 24.0
```

16 小时对 24 小时的节奏，**还没到期**。量出来的是**节奏差**，不是故障。`news_mdo` 更极端：
它在 `source_state` 里连行都没有，于是只能被按 6 小时量，永远"停摆"。

**修法**：阈值 = `max(--max-age-hours, 2 × 该源自己的 cadence)`，节奏来源按
「注册表 `EVENT_SOURCES` → 库 `source_state` 覆盖」回退；`news_mdo` 在注册表里显式声明 24 小时。
文案也把尺子写出来：`已停摆: X（最后成功 49.0 小时前，判据 48 小时）`。

同一天还有第二例：`number census` 把 `/ops` 的「近 6 小时 298 份」报成"新的未解释数字"。
它按定义就是**活窗口计数**——每跑一轮就变，任何基线都留不住。按"紧跟时间窗"的形状收，
而不是按数值大小猜（`298` 出现在没有窗口措辞的句子里仍然会被拦）。

**Prevention**：一个"停摆/过期/异常"的判据，先问它拿的是**谁的周期**。
同主机 `data_inventory` 早就是「两倍自己的周期才算过期」，而 `events_status` 用了一把统一的尺子——
两个工具量同一件事却用两种口径，这本身就是缺陷。**凡是阈值，都要能说出它为什么是这个数。**

## 2026-12-14 · `/device` 全线 500：换 `route.endpoint` 不重建 dependant

一条只在**重启之后**才出现的全站故障，症状极具欺骗性：

```
/device?q=K260712   500       ← 任何查询
/device?q=pacemaker 500
/                 200
/ops              200
/research         200
/daily            200
```

只有 `/device` 与 `/lineage` 坏，其余页面全好，看起来像「某一页的问题」。实际是**路由注册方式**：

```python
route.endpoint = guarded    # lineage_display.py / pma_identity.py 都这么写
```

**替换 `endpoint` 不会重建 FastAPI 的 dependant。** 路由仍按**原函数签名**取参数、再调用新 callable，于是
`Query(None, max_length=120)` 这类默认值被当作**普通值**传进来：

```
TypeError: 'Query' object is not iterable          # min(limit, 10)
AttributeError: 'Query' object has no attribute 'strip'
```

**为什么能潜伏这么久**：进程从未重启，加载的是更早的代码。一次 `systemctl restart` 就把它变成全站 500。

**这次绕了远路，记下来**：我先在下游 `device_page_view` 里做类型收敛、又去加重建路由，都不生效——
因为真正的异常在 `lineage_display.guarded` 自己的第 75 行，它没走到下游。**栈顶那两行就是答案，别从下游改起。**
最后一针见血：在 wrapper 里对每个参数做一次 `isinstance` 收敛，`/device` 立刻 200。

**Prevention**：
* 任何「换 callable」的装饰手法，先确认它是 `add_api_route`（重建 dependant）还是 `route.endpoint =`
  （不重建）。后者在参数默认值是 `Query`/`Depends` 时必然出错。
* **重启一次**是发现这类缺陷的最廉价手段：改完代码要真重启并打一次请求，不能只看「服务 active」。
* 只有个别页面 500、其它页面正常时，先看**路由注册**，不要先怀疑那一页的业务逻辑。

## 2026-12-14 · 同一个词在两个入口给出相反答案

创始人实测：「我不靠 AI 调用，直接在里面搜，完全搜不到任何东西。」

```
/device?q=起搏器  →「没有找到「起搏器」」+「「起搏器」不像 K 号、DI、DUNS…」
/search?q=起搏器  → 303 → /answer?q=pacemaker ·「共 56 处命中」
```

别名表一直都在（`CATEGORY_ALIASES`），但只有 `/search` 调用它；`/device` 只试过**公司**别名表。同一句话，
两个入口，一个给结果一个给死胡同——读者只会认为**站内搜索是坏的**。

**修法**：三个搜索入口（首页折叠框、空结果页「再查一次」、中文提示）全部指向 `/search`；词表补 9 条读者
真实会输入的说法（血糖仪/连续血糖/体温计/雾化器/输液器/磁共振/核磁/超声/心电图）。

**Prevention**：**同一件事有多个入口时，入口必须共用同一条判定路径**。凡是「A 页面能查、B 页面不能查」，
先查的不是 B 的代码，而是 B 有没有调用 A 的那条路径。

## 2026-12-13（第 109 轮）· 范围问题与采集问题长得一模一样

一连五轮我都在追同一批「事件底下没有观测」的记录，而每一次的成因都不同：

| 轮次 | 当时的结论 | 下一次测量推翻了什么 |
| --- | --- | --- |
| R122 | 387 条批准事件没有底层观测 | 用子串匹配，155 条是巧合 |
| R123 | 精确匹配只剩 11 条 → 531 条缺失 | PMA 用冒号存补编，144 条只是写法不同 |
| R125 | 314 条上游都有 → **采集缺口** | 抽样取到的是**产品代码**：12/12 都在监控族外 |
| R126 | 314 条是**范围问题** | —— |

**为什么「采集缺口」这个结论看起来那么像**：缺口的两侧都成立——事件层有记录、观测层没有；上游也确实有那条
记录；我们的采集也确实每天只走 13 条。三个真数字指向同一个错结论。

**唯一能分开它们的量**是那条记录的 `product_code` 在不在采集白名单里：

```
事件引用但库里没有 → 查上游 product_code
  ├─ 在监控族内   → 采集问题（改窗口/分页/重试）
  └─ 在族外       → 范围问题（改范围开关，不改采集）
```

`tools/ops/clearance_backlog.py` 现在一次输出两列（`in_scope_missed` / `out_of_scope`），
就是为了让这个判断**不需要重新推理一遍**。

**Prevention**：
* 任何「事件没有底层记录」的结论，先查 `product_code` / 代码族，**再**谈采集；
* 采集类结论的验收必须是「跑一次之后这条**族内**记录进来了」，不是「上游有这条记录」；
* 一个数字能支持两个相反结论时（这里：314 既可以是"漏采"也可以是"范围外"），**先找一个能分开它们的字段**。

## 2026-12-12（第 313–314 轮）· 「部署成功」只证明文件搬过去了

第 313 轮我第一次在部署后**真跑一轮扫描**，才发现站点是 `HTTP 000`、13/14 个扫描器 import 全挂。
在此之前每一轮我都只看两件事：`deploy_release: … 已发布并通过校验`、页面 `HTTP 200`。
这两件事同时成立的那几轮里，**夜间扫描其实一直是哑的**。

链条是这样的：上一版解包脚本把包装进 `medradar/medradar/` → editable finder 找不到
`medradar.product.web` → 服务崩溃重启 → 扫描器全部 `ModuleNotFoundError` →
账本写 `ok: false, found: 0`（与"上游安静"长得一模一样）→ 而 deploy 仍报成功。

**为什么会持续这么久**：三个"看起来正常"叠在一起——
① 部署脚本的成功判据是**文件搬完了**，不是**包能导入**；
② 账本的失败与无料都写 `found=0`；
③ leads 车道当时被节拍闸门压成一天一次，于是"跑一次就炸"每 24 小时才发生一次，且没人看那行。

**Prevention**：
* 部署脚本在**重启服务之前**做 import 冒烟，失败就 `exit 3`（不重启、不写 SHA）；
* 账本里失败必须能读出是**崩溃**还是**无料**（`ok=false` + note 写原因，不是 `found=0`）；
* 凡是"每 N 轮才跑"的闸门，都要问一句：它的失败要多久才暴露一次？
  （这正是我把 `news_mdo=12` 删掉的理由之一。）


## 2026-12-14（EVOLUTION-002 · 第 16–17 轮）· 证据对账从 157 到 213：编号不透明时按 URL 配

`/ops` 的「证据对账」报 342 条安全事件里 157 条能对上观测。按来源拆开，差距全在四类上：

```
bfarm_fsn           24 / 24   ✅
openfda_recall     133 / 133  ✅
openfda_maude        1 / 129  ❌
mhra_fsn             0 / 30   ❌
mhra_alerts          0 / 12   ❌
fda_device_alerts    0 / 11   ❌
health_canada        0 / 3    ❌
```

查 `observation.source_record_id`：MHRA 存 `41397028`、FDA 预警存 UUID、Health Canada 存 `NID:82214`，
而事件那端只有 URL —— **两边没有共同编号**，按编号永远配不上，于是这 56 条被算成「没有底层证据」。

**修法**：编号落空时再按 `source_url` 配一次（去 fragment/query；gov.uk 把锚点写进 source_url）。
**生产实测：213 / 342（+56），未配对降到 129 条。**

**剩下的 129 条（MAUDE 128 + recall 1）是采集缺口，不是键空间问题**：
抽 5 个 MDR 号查 `observation`（`mdr:` / `official_identifier` / LIKE）全是 0 行 —— 从未进过观测表；
但同一批号在 openFDA 上游仍然可取（`tools/ops/maude_backfill_probe.py` 实测 10/10 有）。
所以可补，下一步是补采而非改判定规则。

**Prevention**：
* 「配不上」要拆成三种：范围外、抽取失败、**键空间不同**。第三种只能换一条连接路径，调正则没用。
* 任何配对率数字都要按来源拆开看；一个 46% 的总数会掩盖「某两类是 100%、四类是全 0」。
* 页面不只报「对不上 N 条」，把未配对最多的三个来源也写出来 —— 否则读者无法判断该去修哪一段。

## 2026-12-14（EVOLUTION-002 · 第 25 轮）· 同一页，同一件事，两种语言

`/daily` 的列表行早就用 `KIND_LABEL` 显示中文类别（「监管变化」「并购与交易」），但「今天最值得读的 N 条」
那一行印的是原始 `kind` —— 页面上出现 `· regulatory MHRA：…`。中文页里突然一个英文词，读者会当它是数据字段。

修法：那一行也用 `KIND_LABEL.get(kind, kind)`。生产实测：三行都变成「· 监管变化 …」，页面不再有裸 `regulatory`。

**Prevention**：给一个字段加中文映射时，**先搜它在几个地方被渲染**。同一份数据在一个页面里有两三条渲染路径，
只改新写的那条，旧的那条（或反过来）就会漏。

## 2026-12-14（EVOLUTION-002 · 第 26 轮）· 研究记录是「生成时存下的文本」，改生成器不改旧记录

`/research/P010015` 的「监管依据」写「已归档 FDA 文件（状态 needs_ocr，正文 0 字）」。给 `research.py`
加了 `text_state_label()`、改了生成器里的两处后，**页面没变** —— 因为 `research_report.sections` 是
**生成时存下的 JSON**：旧记录里的文字不会被新生成器重写。

所以渲染层也做一次替换（`research_pages._localise_state`，只替换「状态 <已知值>」这一种写法），
既照顾已有的 402 条，也不改变生成的语义。生产实测：

```
已归档 FDA 文件（状态 需 OCR 识别（needs_ocr），正文 0 字）
```

**Prevention**：凡是「生成后存文本」的页面（研究记录、日报、审计），改文案要**先确认文本是渲染时算的
还是生成时存的**。生成时存的，就必须在渲染层或重跑生成器里补。

## 2026-12-14（EVOLUTION-002 · 第 37/38 轮）· 首页两栏的「载入中」：JS 没跑就是空的

`first_screen()` 的注释写着 "shell is meaningful without JavaScript"，实测服务端 HTML 只有两个「载入中」
和骨架条：禁用 JS / 接口超时 / JS 报错时首页什么都没有。

修法：事件栏读 `intel_event` 最近 5 条、文献栏读 `observation` 最近 1 天 `HIGH_RELEVANCE` 的 publication
（与 JS 查的 `/api/radar/feed?...admission_days=1` 同一口径），把 `<ul class="feed">` 直接写进 slot；
JS 成功时 `render()` 用 innerHTML 整段替换。读不到账本时给说明并指向 `/daily` / `/research` `/search`。
生产实测 `/`：服务端直出 12 个 `<li><span class="t">`（文献 5 + 事件 5 + 其他），`载入中` 出现 0 次。

**Prevention**：注释说「没有 JS 也有意义」的页面，要拿 `requests.get` 看服务端 HTML 说话 ——
浏览器里看着正常不代表 HTML 里有内容。

## 2026-12-14（EVOLUTION-002 · 第 37 轮）· 部署脚本自己把 /tmp 占满：`OSError: [Errno 28]`

官方部署第 33 次起失败在 `write_text(DEPLOYED_SHA)`：`No space left on device`。`df -h /` 100%，
`/tmp` 6.8G —— 37 轮每次部署留下的 `srcNN` 目录（每个 77M）+ 155 个 `rNNNN.tgz`。

清理自己的产物（`/tmp/src*` `/tmp/release*.tgz` `/tmp/r9*.tgz`）后 4.3G 可用，重跑部署成功。
之后每次官方部署收尾 `rm -rf /tmp/srcNN /tmp/releaseNN.tgz`。

**Prevention**：每轮部署后删 `/tmp` 的临时解包目录与 tarball；`df -h /` 在部署前看一眼。

## 2026-12-14（EVOLUTION-002 · 第 40 轮）· 证据对账掉到 338/339：新进来的 MAUDE 事件还没有观测

`/ops` 的「证据对账」从 342/342 变成 `安全事件 339 条 · 能对上 338 条 · 对不上 1 条（openfda_maude 1 条）`——
采集进了新事件，观测还没补。只读探测 `maude_backfill_probe.py` 报 `51243983: yes`（上游可取），
`maude_backfill.py --limit 5` 补了 1 条（records_new 1，failed 0），`mdr:` 观测 34,850 → 34,851。

**页面上 5 分钟没变**：`PAGE_TTL = 300`（pages.py），`/ops` 的证据对账是渲染时算但整页有缓存；
等了 ~290 秒后复验才是 `339 条 · 能对上 339 条 · 对不上 0 条`。

**Prevention**：补完数据先量库确认行进去了，再等 `PAGE_TTL` 过后看页面；别在缓存窗口内把「页面没变」当成补漏失败。

## 2026-12-17 · 目标函数上的那个数（发现延迟）由 SQLite 的扫描顺序决定

`tools/ops/baseline_audit.py` 的 `match()` 在循环里 `return` **第一条**匹配上（收购方, 标的）的事件，
而 `intel_event` 的 `SELECT` 没有 `ORDER BY` —— 行序是 SQLite 的实现细节，不是事实。
同一个 deal 在库里有两行是常态：一份 8-K 的 `2.01` 一条（live），事后从 10-Q 正文回填一条（backfill）。

合成台账实测（2026-12-17，1 条基准 Haemonetics → Vivasure Medical，2 条事件：live 3h 与 backfill 1200h，
同一份数据只换插入顺序）：

    backfill 行先插入，origin/main 的代码   发现延迟 live: 没有 live 样本 · backfill 中位 1200.0 小时
    同一份数据、live 行先插入               发现延迟 live: 中位 3.0 小时
    两个顺序、本分支的代码                  发现延迟 live: 中位 3.0 小时（两次完全一致）

也就是说：**测量披露到发现延迟的那把尺子，报出来的数取决于行怎么插进去的**。

修法：`matches()` 返回全部匹配事件并按 `first_detected_at` 排序（naive 按 UTC，与 `_hours` 同一条规则，
不可解析的排最后、`event_id` 收尾），`match()` 取最早首见的那一条；一条基准对上多条事件时报告里单列
一节写明取了哪一条。规则是「最早看见」，不是「最漂亮的时延」：若最早那条时延 24h、后来的行时延 3h，报 24h。

**Prevention**：任何出现在目标函数上的数，代码里都要有显式的 `ORDER BY` 或显式排序，
并在测试里用**同一份数据换插入顺序**跑两遍，断言输出相同。
持有它的测试是 `tests/test_baseline_audit_picks_the_earliest_discovery_among_duplicate_events.py`；
口径抄在 `docs/radar/BASELINE.md`，读者不必读源码就能复核。
