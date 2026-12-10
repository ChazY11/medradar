# 复核：DEVICE INTELLIGENCE 官方文件通路（220 轮记录已被后续轮次推翻，此处更正）

> **本文件取代 `VERIFY_DEVICE_INTEL_220.md` 的结论部分。**
> 220 轮写下「没有建表、没有入库」时那是对的；到 231 轮，这句话已经不成立。
> 保留旧文件是为了留下证据链，但**读者应以本文件为准**。

## 一、220 轮当时的结论与现在的事实

| 220 轮的结论 | 现在（231 轮）的事实 | 依据 |
|---|---|---|
| 「没有建表、没有入库」 | **已建表入库**：`fda_document` + `fda_document_section`，15 份文件 / 44 个段落 | `6f6929b`、`09625d4`、`c2183ec` |
| 「可行性已证，产品化未开始」 | **产品化已开始**：`build()` 调用点 0→2，`render()` 已印出 | `b7e10575`、`b4d8163e` |
| 「没有接页面」 | Level A 段落已进 `DeviceTimeline` 并被 `render()` 渲染 | 同上 |
| 「专利通道坏（Google Patents 297 次 503）」 | 仍未解决 | — |
| 「组件/材料/技术参数等产品级实体不存在」 | 仍不存在（`specs.py` 只抽参数句子，不建实体） | — |

## 二、现在这条链长什么样（可复核）

```
产品标识 P230030
  → 文件  https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230030B.pdf
           sha256 6fc3159d8d9080f1… · 49 页 · 159,485 字符
  → 段落  principles_of_operation [5618-17311]
           biocompatibility [17311-32868] · sterilization [32868-159485] …
  → 原文  「AGENT DCB provides mechanical expansion of a diseased vessel (primary mode of action) …」
  → 等级  A · 「FDA Summary of Safety and Effectiveness Data 原文」
```

`render()` 的实际输出（部署版 b4d8163e，真实库）：

```
官方文件段落（Level A · 厂商写在 FDA 文件里的话，不是我们的总结）
  P230030  4 段
      [A] device_description      [6197-14878]   The Sphere-9 Catheter and Affera Ablation System are used in conjunction with the…
      [A] biocompatibility        [14878-22534]  Biocompatibility testing was conducted in accordance with ISO 10993-1 "Biologica…
      [A] sterilization           [22534-107163] PMA P240030: FDA Summary of Safety and Effectiveness Data 8 of 40 FARAWAVE cath…
      [A] indications_for_use     [107163-112170] XIII. CDRH DECISION CDRH issued an approval order on January 30, 2024. The fin…
```

## 三、这轮暴露并修掉的一个真错误（值得单独记）

接 `build()` 时，我把 `official_documents()`「无数据库路径必须抛错」的逻辑直接搬进 build，
**CI 立刻打红 8 个既有用例**——因为 `build()` 在测试里常用「轻量 reference 句柄」（没有库路径）。

分层修法：

```
build()              有路径才查，没有整块跳过——其它板块不受影响
official_documents() 单独调用时仍抛错（无路径是调用方的错，不能静默）
```

**这就是 CI 的价值**：本机的 18 条相关测试全绿，只有全量 + 真实调用形态才暴露。

## 四、仍然真实的缺口（不粉饰）

1. **Level B/C/D 没有载体**：论文→产品的「直接研究」关联、专利→产品的「技术关联」都还没有数据结构；
2. **产品级技术实体不存在**：Component / Material / Specification / Technology 只有零散句子（`specs.py`），没有实体表；
3. **`render()` 只渲染前 `section_chars` 字符**：sterilization 段 8.4 万字符时读者只看到开头；
4. **专利通道仍未换代**（PatentsView 在新机器上可解析，但尚未接入）；
5. 段落只存前 1,200 字符（`SNIPPET_LIMIT`）：够核对，不够全文检索。
