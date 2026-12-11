# 产出速率：哪个源还在供货，哪个已经不出声

**轮次**：EVOLUTION-002 R35（2026-12-11 11:2x CST）
**工具**：`tools/ops/source_throughput.py`（只读）

## 一、为什么不能按事件数算

事件表只有七天历史（全部事件都是 12-06 之后首次发现的），按事件算「每天多少」对每个源都等于「它的全部」：

```
openfda_510k  326 条 · 7 天内 326 · 0 天前      ← 对所有源都是这种形状，没有信息量
```

真正的信号在 `observation` 表：**每次抓取看到新记录**留下的痕迹，82,839 行、跨源跨月。

## 二、实测（2026-12-11，22 个源）

```
source                     observations  48h  silent(d)  cadence(d)  limit(d)  verdict
draeger_official                     31    0       24.1        7.0*      21.0  SILENT
philips_official                     10    0       10.5         2.0       6.0  SILENT
openfda_recall                    6,795    0        6.2         8.0      24.0  SLOW
openfda_pma                         999    0        6.1        7.0*      21.0  SLOW
openfda_device                    6,945    0        3.1         6.0      18.0  SNAPSHOT
nih_reporter                      5,402    0        2.7         7.0      21.0  SLOW
openfda_maude                    33,643 6722        0.6         8.0      24.0  SUPPLYING
crossref                         15,487 1066        0.1         1.0       3.0  SUPPLYING
openalex                         10,002 6880        0.1         2.0       6.0  SUPPLYING
```

**两个源静默**：`draeger_official`（24.1 天）与 `philips_official`（10.5 天）——与 `KNOWN_ISSUES` 里
「厂商站连续 403」的记录一致，这次是**从产出侧**确认的。

**`openfda_recall` 安静 6.2 天不是故障**：它的节奏是 8 天一次批量刷新（cadence 8.0），限值 24 天。
用「48 小时没动就报警」的写法，它会被判成失败——**一个每周喊两次狼的指标，最后没人看**。

## 三、判据：按源自己的节奏

```
expected_gap = 最近 30 天里，该源「有新增的那些天」之间间隔的中位数
静默         = 距上次新增 > max(2 天, 3 × expected_gap)
```

## 四、第一版把一件事搞反了（已修，有测试钉住）

节奏量不出来时（只做过一次批量装载、新增天数太少），第一版给 `silent_after = None`，于是**该源永远不可能
被判成 SILENT**——**我们对一个源知道得越少，它看起来越安全**。实测后果：`draeger_official` 已经安静
24.1 天，却只报 `SLOW`。

改成：没有节奏证据时用**保守的默认一周**（限值 21 天），并在输出里标 `*` 说明「这个限值是默认的，不是量出来的」。
修后 `draeger_official` 立刻变成 `SILENT`。

## 五、下一步

1. 接进 `radar_health`：静默源作为 `MAJOR`（理由同 R34 的 `upstream_lag`——「看不见已发布的东西」是产品在失败）。
2. 给 `openfda_recall` / `openfda_pma` 这类批量刷新的源确认真实节奏（现在 8 天/7 天是量出来的，但样本只一个月）。
3. 厂商站（Dräger / Philips）需要人类决定：修抓取，还是从源清单里下线并写清原因——**静默 24 天的源留在名单里，
   等于每天向读者承诺一个不存在的信号**。

## 六、R36 更正：Philips 不是「被封」，是「上游没发东西」

R35 的结论把两家厂商站并列成「静默」，理由是「同样 403」。**实测推翻了其中一半**：

```
source_state.draeger_official   BLOCKED  · 连续失败 567 · 最近成功 2026-11-19 · 今天请求 403   -> 真被封
source_state.philips_official   ENABLED  · 连续失败   0 · 最近成功 2026-12-10 · 请求 301→200     -> 抓取正常
```

Philips 安静 10.6 天的原因是它自己的新闻归档最新一篇就是 2026-11-30（不定期更新），**不是被挡**。
所以：

1. **声明表里删掉 Philips**——不是放宽标准，而是把一条没有证据的声明撤回；
2. 判据增加第六种状态 **`UPSTREAM-QUIET`**：距上次新增超过节奏，但 `source_state` 显示抓取最近成功过、
   连续失败为 0 → **发布方安静，不是管线坏了**；
3. 健康检查据此区分三态：未声明的 `SILENT` → **FAIL**；已声明的 `SILENT` → **WARN**（附原因）；
   `UPSTREAM-QUIET` → 不算失败。

实测（2026-12-11 11:3x）：

```
draeger_official   SILENT           （已声明：403 / BLOCKED 567 次）
philips_official   UPSTREAM-QUIET   （抓取正常，站点无新内容）
health: source_throughput WARN — 22 个源，1 个静默且已声明
```

**已知局限（写下来而不是糊过去）**：站点结构改版时，抓取会「成功」但解析不出东西，看起来正是 `UPSTREAM-QUIET`。
`upstream_lag`（R34）覆盖了四个 FDA 端点这种情况；其余源上，**安静 + 抓取正常** 值得看一眼，不值得拉警报。

## 七、两套架构：谁有变更历史，谁没有（R39）

实测 2026-12-11：

`
台账侧（observation）   85,911 行 observation_version · 85,942 行 observation_change
事件侧（intel_event）          0 行版本        ·        0 行变更
`

19 个产出事件的源里有 **7 个只写 intel_event**：510(k)、PMA、召回、MAUDE、SEC 8-K、披露易、A 股公告。
对它们，「这条记录后来改了什么」**没有答案**——一行历史都没有。

**这多数是正确的，不是缺失**：一条批文是终局决定、一次召回以 recall_number 为键、一份 8-K 以 accession 为键，
**新事实是新记录，不是对旧记录的修改**。给它们存版本等于把同样的字节存两遍，然后管它叫历史。

所以 IMMUTABLE_FACT_SOURCES 是一张**带理由的表**，不是豁免名单：

| 源 | 理由 |
| --- | --- |
| openfda_510k | 一条 k_number 是终局决定，不会被编辑成另一条 |
| openfda_pma | PMA 批件以 P-number 为键，批准即终局 |
| openfda_recall | 召回以 recall_number 与批次为键，发布后不再改写 |
| openfda_maude | MDR 以 mdr_report_key 为键，补充报告是新 key |
| sec_edgar | 8-K 以 accession 为键，更正走新文件 |
| hkex_news / cninfo_announcements | 公告以公告编号为键，发布即定稿 |

**落在表外的 EVENTS-ONLY 仍然是告警**（「没人解释过的事件源」），因为那才可能是 bug。

**这张表是可证伪的**：如果某个源的记录其实会被上游改写（例如 510(k) 的 decision_date 被更正），我们就看不见——
届时该源必须移出这张表，并接受它的 EVENTS-ONLY 重新变成告警。
