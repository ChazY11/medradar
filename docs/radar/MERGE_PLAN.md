# 合并清单 — feat/outside-and-map → feat/intel-v2

**这是给执行合并那个人看的操作单，不是状态文件。** 合并前请重新取一遍数字：`git rev-list --count feat/intel-v2..HEAD --no-merges`、`git diff --name-only feat/intel-v2...HEAD | wc -l`、`KNOWN_ISSUES.md`。这份文件里的每个计数都会在下一次提交后失效，而它不会自己报错——下面那条警告就是这么来的。

状态在 `PROJECT_STATE.yaml`；今天坏在哪在 `KNOWN_ISSUES.md`；为什么这样在 `DECISIONS.md`。

**这组数不要手抄。跑 \python tools/merge_plan_counts.py\ 会直接打印当前值。**

它手抄过一次、两次、三次：48 个 commit / 49 个文件 → 34 → 80 / 66 → 而 2026-12-05 第 282 轮实测是
**126 个 commit / 100 个文件**，上游从落后 3 个变成落后 18 个，而且 **merge-tree 现在有冲突**（文件下面
那句「无冲突」也已经过期）。一个数字写在文档里，只能靠人在合并前那一眼去改；而人只在要合并时才读这份
文档。所以从这一版起，文件不再抄它们。

> 这一行原来写「48 个 commit，49 个文件」。数字会随着每一轮往前走，而这句话不会自己更新——所以它给的从来不是「当前值」，是「写它那天的值」。下面块里的数字是同一时刻取的，但仍然会在下一次提交后失效：合并前用 `git rev-list --count feat/intel-v2..HEAD --no-merges` 和 `git diff --name-only feat/intel-v2...HEAD | wc -l` 重新取一次。

```
基线            2bea38f1
上游            feat/intel-v2 —— 落后多少、有没有冲突，跑 tools/merge_plan_counts.py 现取
本分支独有      （同上，现取；第 282 轮实测 126）
改动文件        （同上，现取；第 282 轮实测 100）
全量测试        exit 0 —— 合并前后各跑一次，见下
licence 门禁    PASS (20 checks, 0 failures, 1 warning)
部署前提        用户/权限/10 条命令 全部在机器上验过
部署顺序        代码先于数据不 500（test_deploy_order_safety.py 钉住）
数据可重建      officials 2,709 行 / pma 57,478 行，两份 JSONL 都在 /srv/medradar/backfill/
冲突            有 —— 见下面「两条线各修了什么」
```

## 两条线各修了什么（第 284 轮实测）

这个分支和部署那条线**不是新旧关系，是同一个 merge base 上分岔的两条线**：

```
merge-base(本分支, 部署的 067305ea) = 446cf060
本分支     128 个提交（十组、四种第一手形状）
部署那条   12 个提交，之后经 PR #153 合进 main
```

**那 12 个提交里有五个是本分支自己在第 256-275 轮独立重做过的**，因为当时不知道它们存在：

| 那边的提交 | 做的事 | 本分支重做于 |
| --- | --- | --- |
| `86bd23a8` | 集团总数取并集，不是逐项相加 | 第 262-263 轮 |
| `23662032` | 按法人名数，不按 DUNS 行数 | 第 267-268 轮 |
| `8d65dac7` | 逐年时间线，且不拿未发生的一年当头条 | 第 256-257 轮 |
| `0055829e` | 专利带源上分母 | 第 271 轮 |
| `805aab8e` | 批文与失效上集团页；57 秒换成 0.10 秒 | 第 267-268 轮 |

所以合并**不能一边倒**。下面这张表是逐个文件的处置。

### 直接取那边（本分支一行没动）

```
medradar/radar/export.py         base 1434 / 那边 1457 / 本分支 1434   <- 未改
medradar/radar/patent_status.py  未改
tools/google_patents.py          未改
docs/radar/AUDIT_70.md           本分支没有这个文件
tools/basis_check.py             本分支没有这个文件
```

### 必须两边都留（本分支有那边没有的工作）

```
medradar/radar/pages.py          本分支 11,600+ 行；那边 9,838 行
                                 本分支有：十组页、四种第一手形状、PMA 拆分、失效大小写、
                                           时间线、IR 链接、首页索引、兄弟导航
                                 那边有：/compare 按集团口径（basis / group_basis，
                                           本分支 grep 为 0）
                                 -> 逐块合，不要整文件取一边
```

### 取本分支（那边是同一件事的更早一版）

```
medradar/radar/groups.py         那边 3 组 / 本分支 10 组
KNOWN_ISSUES.md                  那边 25 条 / 本分支 35 条，且包含那边每一条
```

### 需要看一眼

```
tools/selfcheck.py               两边都加过检查
medradar/radar/checklist_review.py
docs/radar/OPS.md                生成物，改完重跑生成器
tests/test_radar_intel_sources.py
```

**合并后必须重跑**：

```
python -m pytest -q                                  全量
python tools/governance/check_licence.py             licence 门禁
python tools/merge_plan_counts.py                    这份清单里那组数
python tools/group_regression.py --db <store>        <<< 十组页的两个判据
```

最后一条是第 291 轮做的：渲染十组页，然后跑 `basis_check`（页面 vs 库，54 项）和 `first_party_audit`
（裸标识符，10 页）。合并前实测 **54 项 0 分歧、10 页 0 个裸标识符**——合并正好是会把它们弄回去的那个
事件，所以它必须是一条命令，而不是两条手工步骤。它抓不到的是**路由**本身（`/company?q=` 有没有接上），
那由 `test_company_page_reaches_its_group` 守。

> **这份计划会过期，而且过期时不会报错。** 2026-12-05 复核：文件写着 34 个 commit，分支上是 80；「仍未闭环」六项里两项（K-26、K-24）已被第 74/75 轮查清，一项（告警推送）已经做到六层通、只差人来选渠道。合并前先跑 git rev-list --count feat/intel-v2..HEAD --no-merges 和 KNOWN_ISSUES.md 对照，不要按这里的行数执行。

## 合并前后的两次运行（真因果，不是推测）

```
合并前 f8a89cb2   python -m pytest tests -q   → 6 FAILED
  test_an_unknown_field_name_answers_with_a_page_not_a_server_error
  test_a_miss_offers_the_registers_own_spellings
  test_a_company_miss_offers_registered_company_names
  test_one_search_box_routes_by_what_was_typed
  test_a_search_that_lands_on_a_miss_says_how_it_got_there
  test_a_chinese_company_name_is_translated_by_the_search_box_not_by_the_reader

合并后 7d734d98   python -m pytest tests -q   → exit 0
```

这六个由上游 `5503d5f1 fix(company): 「美敦力」「强生」「波士顿科学」 now resolve` 修复。**两次运行都在手边**，与第 49 轮 K-27 那次不同——那次只有"合并后消失"，没有"合并前仍在"，所以只能说是巧合。

## 七组（第 282 轮实测 126 个 commit，分组是当时那 80 个的；新commit 见 git log）

> 这个标题原来写死一个数字，第 282 轮实测已经差 46 个。下面的分组是按第 93 轮那 80 个 commit 归的，仍然是读这份清单的唯一顺序说明——但「一共多少」要去跑工具，不看标题。

### A. 三个死源，三种结论（6）

| commit | 结论 |
|---|---|
| `6abca3cf` `ab1b01cb` | **我们的 bug**：MAUDE 上限设在墙外 15,000 行。已修 + 双向测试 |
| `a9cee6a2` | 第三个搁浅游标（openfda），在搁浅前抓到 |
| `0d5d928f` | **不是 bug**：draeger 403。改的是标签（FAILED → BLOCKED） |
| `f8c700fa` | **机制误解**：openalex 只封锁深分页，第一页免费。K-25 |

**冻结**：三者被文档写成"源不可用"，只有一个是。

### B. 负责人层（6）

`6f048d50` 采集（tc2，零依赖）· `b62ff5a6` 入库 → `trial_official` 2,709 行 ·
`d13b1fac` `/company` 的 `3b` · `92cef952` `bdf0d8fc` `3b9e03f3` 三版审计 ·
`6c42dfdb` **机构名过滤**（`people.py`，165 行 / 5.1%）

### C. 高风险器械 PMA（6）

`1d075181` 采集 57,478 行（按年分片，绕开 25,000 上限）· `01151736` `/company` 的 `1b` ·
`83fc3fcb` 第 13 个源 `PmaAdapter` · `e2087f56` `project.py` 投影 + CP1252 共享修复 ·
`cb8da756` 两条写入路径文档化 · `e6022518` `radar project-pma` + 两个单元

### D. 页面与图形（4）

`6c8fcc09` 科技地图 SVG · `4a46de74` 首页 verdict（`verdict_sweep` 15/16 → 16/16）·
`5ffddcef` **`/person` 专家页**（NCT 标签 + 可点 + 机构过滤）· `5734dd3b` `/person` 进 gate 白名单

### E. 性能与资源（4）

`c9743a21` 快照缓存 TTL 20 → 600 s · `631aa5df` 资源守卫说真话（4,950 MB vs 3,724 MB）·
`9df67cc6` 科技地图进预热 + 每页预算 + warm timer 30min → 5min ·
`5c8d62cc` **polkit 规则**（web 重启时拉起 warm 一直被拒，第 4 轮起没生效过）

### F. 可观测（2）

`f9e04745` 站外信标（`/api/outside-beacon` + `/ops` 显示）· `1c1a1cf5` 部署顺序不变量

### G. 受限生成与文档（6）

`c6f1b05a` **数字闸门**（`voice.py`）· `a8c33c24`+`9b748798` 首页预热（**已撤回**）·
`99172c26` `0931b19f` LEARNINGS 4 条 · `7dfda88c` K-26

## 两边都动的十个文件，逐个怎么合（第 325 轮实测）

`git merge-base` 是 `446cf060`。按文件量churn：

```
file                                  mine(+/-)     theirs(+/-)   怎么合
medradar/radar/pages.py                2389/139        385/35      手工，见下
medradar/radar/groups.py                757/21        223/5       **取我的**，见下
tools/basis_check.py                    999/0         972/0       见下——互补，不是冲突
tests/test_radar_intel_sources.py       PLACEHOLDER/204   926/1       取他们的**但保留我改的四处**，见下
LEARNINGS.md                            477/0          22/0       取我的，末尾补他们的条目
KNOWN_ISSUES.md                          128/10           2/0       取我的（14 行删除是我的修正）
tools/selfcheck.py                       83/6            7/0       手工，两处都小
medradar/radar/export.py                 32/5           27/4       取他们的（27>15）
docs/radar/OPS.md                        14/1            1/0       取我的
medradar/radar/checklist_review.py         18/1            3/1       取我的，补他们 1 行
```

### `basis_check.py` 是互补的，两个都要留

两边结构已经分家——**我有 `PROBES` 表，他们有 `audit()` 函数**——但功能是互补的：

```
只有他们有:  _cache_path  _cache_load  _cache_save  _database_fingerprint  warm
             → 缓存，重复跑不再每次全扫

只有我有:    _ensure_import_path  _page_years  _store_years
             _page_coverage  _store_coverage  _page_numbers  _patterns_digest
             → 逐年时间线与覆盖率数字，116 项检查

共有:        _fetch  _num  _plain  _store_numbers  audit  main
```

**所以正确做法是：我的检查集 + 他们的缓存。** 取任一边都丢掉一半：

- 取他们的 790 行 → 丢掉逐年检查（那是我第 296/298 轮加的，逐年时间线是「8 年每年都对」的前提）
- 取我的 416 行 → 丢掉缓存，`basis_check` 每次全扫

**这是我第 288 轮重写他们的那个文件留下的账**——当时是对的（那时他们没有逐年检查），现在两边都长了，
**它不再是谁替代谁，而是两份互补的实现。**

### `groups.py`：取我的，三条理由都是数

两边同一批函数各写了一遍（第 284 轮那个发现的函数级证据）：

```
共有    for_entity  clearance_coverage  _failures  _timeline  _patents  _union_totals
我有     _pma  _clearance_sample  TIMELINE_YEARS
```

**函数名一样不代表算得一样。** 三处实质差异：

**1. 他们没有 PMA 数字。** 他们 `groups.py` 里 `_pma` 出现 0 次、`"pma"` 出现 0 次；我的 `summary()` 返回

```
pma: {'numbers': 102, 'latest': [P030036 / P840001 / P960009], 'available': True}
```

**集团页上的 PMA 一栏和它到 `cfPMA` 原文的链接，都建立在这个键上。** 取他们的，那一栏就没了——
而用户的第二条要求明写 510(k) **和 PMA** 都要能点到原文。

**2. 时间线 6 年 vs 8 年。** 他们 `years: int = 6` 硬写；我是 `TIMELINE_YEARS = 8`，
`basis_check` 的逐年检查也是 8 年——取他们的，那些逐年检查有两年没有数据可对。

**3. `_failures` 的匹配方式，这一条最要紧。** 他们按实体的**显示名**精确匹配，我按大写匹配：

```
美敦力，实测 2026-12-05
  精确匹配   196,188     <- 他们那条线会印这个
  大写匹配   277,123     <- 我这条线印这个
  差额        80,935    (29%)
  大写命中的行数  14
```

**原因在注册表自己把同一个法人拼成两种大小写**（`Covidien LP` vs `COVIDIEN LP`），
精确匹配漏掉的 80,935 里有 78,101 来自 Covidien 一家。

**这一条是第 269 轮修的，而它正是这个项目反复在防的那个形状：一个看起来对、实际短了 29% 的数。**
取他们的 `groups.py` 就是把那个数放回去。

**合并后必须重跑**：

```bash
python tools/basis_check.py --db /srv/medradar/reference_slim.db
#   美敦力的 failures 应当是 277,123 而不是 196,188
```

### `test_radar_intel_sources.py`：不能整份取他们的

我改的四处里有三处是**修正现在不成立的断言**，整份取他们的会把这四处丢掉：

```
我改的                                         旧断言现在成立吗
"/search","/radar","/map","/answer","/code"    加了 "/person", "/groups" —— 不取就丢两个页面的门禁
  -> +"/person","/groups"
assert "OnUnitActiveSec=30min" in timer        看下一节——这是个真缺陷
  -> 读出分钟数，断言 < 快照缓存 TTL
assert "root cause not established" in issues  **不成立**：那句话在 KNOWN_ISSUES.md 里已经没有了
  -> 改成「打开参考库失败后重试一次」
groups 里的 SELECT 断言                          -> 换成两个基数的注释与断言
```

**实测**：把他们的 926 行整份换上，立刻红一条：

```
assert "OnUnitActiveSec=30min" in timer
E   AssertionError: ... OnBootSec=10min ...
FAILED tests/test_radar_intel_sources.py::test_the_warm_up_re_runs_on_restart_and_on_a_timer
```

**但那不是他们的错**——他们的分支确实把 `deploy/ops/medradar-warm.timer` 改成了 30min（27/5 行）。

**真正的问题在下一节。**

### 那个 30min 是第 37 轮修过的缺陷，他们那条线又有了

```
medradar/radar/query.py:47   SNAPSHOT_CACHE_TTL_SECONDS = 600.0

HEAD           OnUnitActiveSec=5min    300s   PASS
feat/intel-v2  OnUnitActiveSec=30min  1800s   FAIL —— 读者付冷构建
```

**我这条线第 37 轮把 30min 改成 5min，理由写在测试的注释里**：快照缓存 600 秒，30 分钟的定时器留了二十分钟
**第一个到达的读者付 10.0 秒重建**，而重建在单 worker 上把所有人堵在后面。

**他们那条线没有这个修复。** 所以合并时 **`deploy/ops/medradar-warm.timer` 取我的（5min）**，不是取他们的，
也不是「两边都行」——**是有一个会被测试判定的对错。**

**顺带修了我自己的一个毛病**：那条断言原来把 `600` 手写在测试里，而定义在 `query.py`。
现在从模块读（第 262 轮的规矩，这次犯在自己写的测试上）。

### `pages.py` 是唯一真正难合的

1,376 行 vs 420 行。他们的改动集中在各页面的第一手链接（`a trail back`），我的集中在集团页、图表、
第一手形状与审计工具。**两边改的常常是同一个函数的不同位置**，所以按 hunk 合而不是按文件取。

**判据**：合完之后 `python tools/trail_gate.py --base http://127.0.0.1:8791` 必须 exit 0，
`python tools/group_regression.py` 必须 PASS。**那两条不成立，就不是合完了。**

## 专利采集：`--prefer-groups` 该不该进定时器（第 337 轮实测）

**现在的定时器跑的是这条：**

```
/srv/medradar/intel/patent_window.sh
  "$PY" "$REL/tools/google_patents.py" --top-companies "$1" --pages "$2" --max-requests "$3" \
    --budget-report --skip-covered --stop-after-failures 1
```

**第 5 轮量出：不带 `--prefer-groups` 时，前十里有七家从没进过队列。** 带上的效果实测（零请求预算，只读）：

```
带 --prefer-groups:   skipped 5 covered companies · skipped 4 companies in cooldown
                     attempted 1 · budget_hit true · wall 0.59s
不带:                 skipped 12 companies in cooldown
                     attempted 0 · budget_hit false · wall 0.55s
```

**成本几乎为零（0.59 s vs 0.55 s），覆盖 3/10 → 10/10。但有一个必须一起说的代价：**

**`skipped 12 cooldown` 变成 `skipped 4 cooldown`**——轮转让 25 个名额全被十家占满，**脊柱那批公司（Biomet / Globex / Orthofix / Life Spine…）在自己的窗口里一分钟都轮不到。**

**所以这个 flag 不是纯改进，是把采集重心从「脊柱样本」移到「十家」。**

**判断留给部署的人，但前提写清楚**：产品的第二条要求是十家一家一页、每页可核查；**而专利那一栏对七家永远填不上，就不是可核查。**

**要加的话，改的是一行：**

```sh
"$PY" "$REL/tools/google_patents.py" --top-companies "$1" --pages "$2" --max-requests "$3" \
  --budget-report --skip-covered --stop-after-failures 1 --prefer-groups
```

**这一改在机器上，不在仓库里**（`/srv/medradar/intel/patent_window.sh`）。**本会话不改它**——那是运维动作，
而且要等这边的分支先合并、部署，`--prefer-groups` 才存在于 `$REL` 里。

**顺序是：合并 → 部署 → 改 `patent_window.sh` 那一行 → 观察一次 `patent_window.jsonl` 的 `mode` 与 `attempted`。**
反过来做，flag 不存在，`google_patents.py` 会以非零退出，而 `slice()` 会把那只记成一次 `blocked`。

## 合并前必须确认的一条：`governance` 变绿（第 356 轮实测）

**这条不是建议，是这个分支上唯一一个还没闭环的 P0。**

`.github/workflows/governance.yml` 的第 158 行有一个未加引号的 `: `：

```yaml
- name: Check out the repository (full history: drift resolves origin/main)
```

**YAML 不接受普通标量里的 `: `。** 第 38 行是同一句话，带引号。有人把「the gate」改成「drift」时把引号丢了。

**证据（2026-12-06）**：

```
gh run list --limit 6
  ".github/workflows/governance.yml"   conclusion: failure   ← 连续六次 push 全红
  "ci"                                 conclusion: success

gh run view 47588515563 --json jobs
  conclusion: failure
  jobs: 0                          ← GitHub 连加载都没做到
```

**`jobs: 0` 是唯一的签名。** 而运行名显示成文件路径而不是 `governance`——那是 `name:` 从未被读到的表现。
`git show HEAD~10:.github/workflows/governance.yml` 也解析失败，所以至少十个 commit 如此。

**所以 `state`、`views`、`frozen`、`licence`、`links`、`rule-audit`、`kernel` 一直没在 CI 跑过。**
第 352 轮加的 `tool-index` 也进了这个死文件。

**分支上已修（b68df774）**，五个 workflow 现在全部解析通过，`governance.yml` 报 8 个 job。
**但 GitHub 上仍然是红的，因为本分支从未 push。**

### 合并时的闭环读数

```bash
gh run list --workflow=.github/workflows/governance.yml --limit 1
#   要看到 conclusion: success
gh run view <那次运行的 id> --json jobs
#   要看到 8 个 job，不是 0
gh run list --limit 6
#   不要再出现 ".github/workflows/governance.yml ... failure"
```

**三条都满足，K-37 才算闭环。** 只要 `jobs: 0` 还在，`QUALITY_GATES.md` 的 gate 3（「CI on GitHub · 7/7 jobs
green」）说的是 `ci` 那一条，不覆盖 governance——**一个绿和一个红同时存在时，只引用绿的那个是半真话。**

**防回归**：`tests/test_every_workflow_parses.py` 解析全部五个 workflow，并拒绝任何含 `: ` 的未加引号 `name:`。

## 部署顺序

```bash
# 0) 门禁
python tools/deploy.py --check
python tools/governance/check_licence.py          # 期望 PASS 20 checks

# 1) 表（先于页面；两份回填文件都已就位且验证过可重建整表）
python tools/import_officials.py --db /srv/medradar/reference_slim.db \
                                 --source /srv/medradar/backfill/officials.jsonl   # 2,709 行
python tools/import_pma.py     --db /srv/medradar/reference_slim.db \
                               --source /srv/medradar/backfill/pma.jsonl         # 57,478 行

# 2) 科技地图快照（先于 web 重启；不重生成则 /map 没有图，但不 500）
MEDRADAR_CONFIG_DIR=<new release>/config \
  python tools/build_map.py --out /srv/medradar/data/radar/map_page.json

# 3) 单元与 polkit
cp deploy/ops/medradar-pma-project.{service,timer} /etc/systemd/system/
cp deploy/ops/medradar-warm.timer /etc/systemd/system/          # 30min -> 5min
install -m 644 deploy/ops/50-medradar-warm.rules \
        /etc/polkit-1/rules.d/50-medradar-warm.rules            # 否则重启后预热仍被拒
systemctl daemon-reload
systemctl restart polkit

# 4) 凭据（信标端点未配 token 时拒绝，不是接受）
install -m 640 -o root -g medradar /path/to/beacon.token /etc/medradar/beacon.token
printf 'MEDRADAR_BEACON_TOKEN=%s\n' "$(cat /etc/medradar/beacon.token)" > /etc/medradar/beacon.env
chmod 640 /etc/medradar/beacon.env && chown root:medradar /etc/medradar/beacon.env
# drop-in 70-beacon.conf 用 EnvironmentFile 引入

# 5) 重启
systemctl restart medradar-radar-web
systemctl restart medradar-radar-scheduler
systemctl enable --now medradar-pma-project.timer
systemctl restart medradar-warm.timer

# 6) 验收
curl -s http://127.0.0.1:8791/map | grep -c 'class="tech-map"'                                # 1
curl -s 'http://127.0.0.1:8791/company?q=Zimmer' | grep -c '1b · 高风险批准'                    # 1
curl -s 'http://127.0.0.1:8791/person?q=Shay%20Bess%2C%20MD' | grep -c 'class="person-graph"'   # 1
python tools/verdict_sweep.py | tail -1                                                        # 16/16
python tools/selfcheck.py --record                                                             # 全绿或明确 unknown

# 6.1) 第一手链接：三条命令，三个问题（第 318-320 轮）
#   判死：现在通了吗？      0 = 通，1 = 还有裸的并点名，3 = 说不出（服务没答）
python tools/trail_gate.py --base http://127.0.0.1:8791
#   期望：TRAIL LIVE，exit 0。合并前是 116 个未链在 17 个页面上，exit 1。
#
#   对比：合并到底修了多少？
python tools/branch_trail.py --db /srv/medradar/reference_slim.db
#   期望：18 个可渲染页面合计 0；5 个页面报 cannot say（需要服务端 payload）。
#   合并前投影是：deployed 116 → branch 0，归零 16 页，仍裸 0 页。
#
#   数值：十家页的数和库对得上吗？
python tools/group_regression.py --db /srv/medradar/reference_slim.db
#   期望：basis_check 116 项 0 分歧 · 20 页裸标识符 0 · PASS
#
#   **这三条失败的含义不同，不要混读**：
#     trail_gate 1  → 有页面还没接上第一手来源，逐页点名了，按名单查
#     trail_gate 3  → 服务没应答。这不是链接的证据，先把服务拉起来
#     branch_trail cannot say → 那一页需要快照/配置，不是缺陷，是投影不了
#     group_regression FAIL   → 页面的数和库不一致，那是数值问题，不是链接问题

# 6.2) 合并后唯一还要重新量的一页
#   `/preprints` 是五个「投影不了」里唯一部署侧非零的（2 个）。合并后单独量它：
python tools/first_party_audit.py --base http://127.0.0.1:8791 --url "/preprints"              # 期望 bare 0

# 7) 重启后预热必须真的被拉起（本轮修的就是这条）
journalctl -u medradar-radar-web --since "-5 min" | grep -c "Failed to start medradar-warm"    # 0
systemctl status medradar-warm --no-pager | head -3                                            # activating/active

# 8) 站外信标：前提已验过（2026-12-05），部署后只需确认链路
#    MEDRADAR_RADAR_DIR=/srv/medradar/data/radar   已在 unit 文件里，进程环境可见
#    MEDRADAR_BEACON_TOKEN=<36 字符>               在 /etc/medradar/beacon.env，drop-in 70-beacon.conf 已装
#    outside_probe.json                            部署前不存在（tc2 的 POST 会 404），部署后由信标写入
curl -s http://127.0.0.1:8791/api/outside-beacon | python3 -m json.tool | head -8
#    首次返回 state=unmeasured（还没有读数）；信标推一次后变成 answering
#    state=stale 表示观测点停了，不等于站点挂了——这个区别是端点存在的理由

# 9) 新源第一次调度
journalctl -u medradar-radar-scheduler --since "-15 min" | grep -i openfda_pma
sqlite3 /srv/medradar/data/radar/radar.db \
  "SELECT source_id,last_success,consecutive_failures,access_state FROM source_state WHERE source_id='openfda_pma'"
```

## 回滚

```bash
git revert --no-edit 5c8d62cc 9df67cc6 c9743a21                         # 性能与运维
git revert --no-edit 5734dd3b 5ffddcef 6c8fcc09 4a46de74                # 页面与图形
git revert --no-edit e6022518 e2087f56 83fc3fcb 01151736 1d075181       # PMA
git revert --no-edit 6c42dfdb d13b1fac b62ff5a6                         # 负责人层
git revert --no-edit 0d5d928f 6abca3cf                                  # MAUDE / 拒绝语义
git revert --no-edit f9e04745 c6f1b05a                                  # 信标与闸门
```

```sql
DROP TABLE IF EXISTS trial_official;   -- 2,709，从 backfill/officials.jsonl 重建
DROP TABLE IF EXISTS pma_approval;     -- 57,478，从 backfill/pma.jsonl 重建
```

```bash
rm /etc/polkit-1/rules.d/50-medradar-warm.rules && systemctl restart polkit
systemctl disable --now medradar-pma-project.timer
rm /etc/systemd/system/medradar-pma-project.{service,timer}
```

## 既有的、不是本分支引入的

**这一个已经不是问题**：全量测试 exit 0。上面那六个在合并前失败、合并后通过，修复来自上游。

**仍然存在的是 K-27**（第 49 轮记录）：四个 product 测试不能单跑，全量通过靠顺序。

```
python -m pytest tests/product/test_api.py::test_events_page_size_bounds -q   → FAILED 503 == 400
python -m pytest tests/product -q -k 'test_api or test_brief'                 → 41 passed
```

修法写在 K-27 里：一个 session fixture 在第一次请求前等 holder 就绪。那是改 product 测试，不在本分支。

## 合并后仍未闭环的

| 项 | 状态 |
|---|---|
| **告警推送渠道** | `/ops` 已显示站外读数；`ALERT` 文件仍在。渠道是决策（GitHub issue / 邮件 / 只留页面） |
| **AI lane** | 仍 `--no-ai`。实测 ≤800 MB 模型能过守卫；闸门已就位。下哪个模型是决策 |
| **K-26** 站外 p95 4.6 s | **已查明（第 74 轮）**：不是 CDN，也不是广域路径。`graph.db` 122.7 分钟没写，快照缓存因此一直有效，复测 20 次 median 0.017 s / p95 0.038 s / 0 次超 1 s。4.6 s 只在写入之后出现一次，和 K-24 是同一机制 |
| **K-25** openalex 分页 | 两条路（免费 key / 日期过滤）都没实现 |
| **`technology_map` 25 万次 JSON 解码** | 预热已让读者不付成本；重写投影要有自己的测量 |
| **`/ops` 4–14 s（K-24）** | **机制已确认同 K-26**：一次 graph 写入让预计算表失效，下一个到达的人付重建。安静时 3.1 s，写入后 4.7 s；`warm_pages` 已把 `/ops` 放进预热集 |
