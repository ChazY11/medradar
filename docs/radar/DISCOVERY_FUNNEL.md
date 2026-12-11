# 发现漏斗的两条路径：一次测量，以及它推翻的第一个假设

**轮次**：EVOLUTION-002 R19（2026-12-11 07:2x CST）
**工具**：`tools/ops/discovery_funnel.py`（只读）
**窗口**：30 天

## 一、第一版的错误

第一版把三层摆成一条链，算 `reach = events / observations`：

```
observations → admitted（HIGH_RELEVANCE）→ events
```

数出来了，而且每一格都能自圆其说——直到把几行并排看：

```
openfda_maude      33,643 obs   33,643 放行    83 事件
openfda_device     13,883 obs   13,883 放行     0 事件
uspto_patents       1,660 obs        0 放行   401 事件   ← 全部被排除，产出最多事件
usaspending           608 obs        0 放行   304 事件   ← 同上
```

**放行 0 条的来源出了最多事件。** 一条链上不可能出现这个。它们不是一条链：`observation_admission`
决定的是**观测流**（`/radar` 的 feed）；`intel_event` 由另一条抽取路径产出，两者互不依赖。

所以第一版的 `reach` 是**两个不相干管道的商**——一个在错题上正确的数。工具现在分列两条路径，
并且明确禁止相除。

## 二、实测（30 天，生产）

| 来源 | A: 观测 | A: 放行 | A: 排除 | B: 事件 |
| --- | ---: | ---: | ---: | ---: |
| openfda_maude | 33,643 | 33,643 | 0 | 83 |
| crossref | 16,616 | 887 | 14,282 | 0 |
| openfda_device | 13,883 | 13,883 | 0 | 0 |
| openalex | 10,050 | 283 | 9,500 | 0 |
| openfda_recall | 6,996 | 1,396 | 5,451 | **106** |
| nih_reporter | 5,463 | 0 | 5,463 | **183** |
| uspto_patents | 1,660 | 0 | 1,660 | **401** |
| openfda_pma | 999 | 49 | 950 | **221** |
| usaspending | 608 | 0 | 608 | **304** |
| 其余 13 个来源 | … | … | … | … |
| **合计** | **93,599** | **50,264** | — | **1,400** |

## 三、真正与读者有关的那一半

同一个 30 天窗口里，两个页面的内容构成完全不同：

```
/api/radar/feed（默认 scope）  total 321，前 30 条：crossref 26 · preprints 3 · openalex 1   ≈87% 文献
事件页（30 天）                专利 401 · 510(k) 310 · usaspending 304 · PMA 221 · SEC 192 · 召回 106
```

**读者落地的默认流几乎全是论文；产品说要做的器械情报在事件页。两个世界，互不可见。**

这不是 bug，是两条路径各写各的。哪一条才是「产品」，是 Founder 的判断；本轮只把它量出来，
并把「不要相除」写进工具里，防止下一个人再算一遍。

## 四、准入规则对不对：看样本，不看比例

召回被排除 5,451 条（78%）。抽样看，规则在**按设计工作**：

```
[LOW_RELEVANCE] MOISTURE BARRIER POUCH 5 PK; …
                ["not a monitoring device: the product code is not a monitored family"]
[LOW_RELEVANCE] GLP Centrifuge Module For use with GLP systems Track …
                ["not a monitoring device: the product code is not a monitored family"]
```

湿巾袋、离心模块确实不在监护/心血管/呼吸的范围内。**所以 78% 不是漏报**——至少在这个样本上不是。
这条结论只对抽样负责；要给出漏报率，得有人工标注集（R20 的漏报基准）。

## 五、下一轮

1. **R20 漏报基准 v0**：10 条真实历史事件（波科两笔 + 8 条），只量「发现 / 未发现」，不量准确率。
2. **~~R21 默认流该是什么~~ —— 已定**：Founder 2026-12-11 决定**第一屏两栏并列**，已上线
   （medradar/radar/front.py + GET /api/radar/events，https://medradar.icu/）。
   两栏各自取数、各自失败；空态写「这段时间没有」而不是「没有变化」。
3. **R22 主节点同步 PMA 全文**：`fda_document_section.snippet` 1,200 字截断是 PMA 参数提取的唯一瓶颈（R15 实测 17 条 / 11 台）。
