# 独立验收：FDA 文件正文这条路走得通，但还没进产品（220 轮实测）

上一轮 main 上出现了并行会话的两个提交，声称「FDA metadata + PDF + text extraction measured end to end」。
本轮我**不用它的结论**，自己把探针跑了一遍（指令第十条：不得把系统自己的输出当唯一答案）。

## 一、我复跑的命令与结果（`tc`，2026-12-10）

```
$ python tools/probes/probe-pdf-text.py

=== P230035 (AGENT DCB, PMA / SSED) ===
    1,321,693 B  sha256=6fc3159d8d9080f1…
    提取 251,066 字符 · 2,486 行
    命中技术段落 7/12：Device Description · Bench Testing(3) · Biocompatibility(9)
                     Sterilization(10) · Clinical Studies(2) · Materials(1) · Indications for Use(2)

=== K263827 (FARADRIVE+, 510(k) Summary) ===
    1,294,374 B  sha256=f8a6fe540384ffd1…
    提取 22,329 字符 · 268 行
    命中技术段落 8/12：Principles of Operation · Substantial Equivalence(2) · Performance Testing(2)
                     Biocompatibility(1) · Sterilization(6) · Materials(3) · Predicate Device(16) · Indications for Use(3)
```

**结论：这条路是真的。** 指令 §4 点名要的 `Principles of Operation`、`Device Description`、`Performance Testing`、
`Substantial Equivalence`、`Bench Testing`、`Biocompatibility`、`Sterilization`、`Predicate Device`，在真实官方文件里
**确实存在，且能以纯文本抽出来**——两份文件合计覆盖 11/12 个目标段落。

## 二、但「端到端」这个词要打折扣

那个提交改动的全部是：

```
docs/radar/AUDIT_DEVICE_INTEL.md       +73
tools/probes/probe-fda-metadata.py     +61
tools/probes/probe-fda-pdf.py          +45
tools/probes/probe-pdf-text.py         +87
tools/probes/README.md                 +39
tools/README.md / tests/…             ±
```

**没有建表、没有入库、没有接页面。** 用词是「measured end to end」——测的是**可行性**（能不能下载、能不能抽取），
不是**产品能力**（用户能不能查到）。

所以准确表述是：**可行性已证，产品化未开始。**

## 三、这段测量对产品意味着什么

现在系统能说「K263827 是 Boston Scientific 的 FARADRIVE+，2026 年批准，产品码 QIM」，
但用户问「它怎么工作」时，我们的库里**没有任何一句话**可以回答——而这句话就在我们刚刚测到的 PDF 第 3 页。

差距不是数据可得性，是**我们没有把已经能拿到的正文变成产品结构**。

## 四、下一轮的退出条件（R2）

1. 建 `fda_document`（文件哈希、来源 URL、页数、获取时间）与 `fda_document_section`（段落名、页码、原文片段、
   字符区间）两张表——**落在现有 `reference_slim.db`，不新建库**；
2. 用上面两份文件做种子，把 11/12 个段落写进去，并能按「产品 → 文件 → 段落 → 原文」四层查回来；
3. 验收：随机抽 5 个段落，人工核对原文位置与文件名一致；不一致即退出条件不满足。

## 五、本轮不改代码的理由

本轮是**验收轮**：上一轮 main 的 P0 已由并行会话修复（`test_radar_intelligence.py` 27 项全过），
我若同时改代码会与并行分支冲突。先把「什么是真的」钉住，下一轮再动手建表。
