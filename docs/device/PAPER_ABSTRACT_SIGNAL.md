# 摘要级信噪比实测：比标题级宽 2–8 倍，但**不足以升为 Level B**（236 轮）

上一轮把 105 条**标题级**关系入库。本轮先给脚本内建节流，再量「摘要级」——**量过才允许加 `match_level='abstract'`**。

## 一、节流修好了（修前/修后）

```
修前（235）：14 台连查，第 4 台起 HTTPError，4 台失败
修后（236）：每台间隔 5s + 每次检索重试三次（1s/3s/7s）→ 12 台成功，2 台失败（VIVID / EPIQ）
```

`THROTTLE = 5.0` 写进脚本，不再靠临时脚本补。

## 二、摘要级 vs 标题级（实测，`resultType=core`，每台取回 100 条）

```
器械            返回   标题级   仅摘要级   倍数
MICRA           100     18       31      1.7×
LINQ            100      3       25      8.3×
MITRACLIP       100     14       36      2.6×
AMPLATZER       100     11       33      3.0×
FREESTYLE LIBRE 100     16       35      2.2×
CARESCAPE       100      0        9        —
AZURION         100      1        9      9.0×
INTELLIVUE      100      0       13        —
VIVID            —       —        —       限流失败
EPIQ             —       —        —       限流失败
```

## 三、关键判断：**不加 `match_level='abstract'`**

抽样看「仅摘要级」命中的原文，问题很清楚：

```
MICRA      「Leadless pacemakers represent a major advance in cardiac rhythm management. The Micra …」
LINQ       「Insertable cardiac monitors (ICMs) provide fine-grained, continuous data …」
MITRACLIP  「The PASCAL (PASCAL Precision, Edwards Lifesciences) device for mitral valve …」
CARESCAPE  「Postoperative pain is common in children during early recovering from general anesthesia …」
```

这些是**泛称提及**：摘要先讲品类（无导线起搏器、植入式心电监测器、二尖瓣 TEER），器械名只是其中一个例子；
`CARESCAPE` 那 9 条更是与器械无关的麻醉研究。**摘要级命中里「以它为主角」的比例远低于标题级**。

所以本轮的结论是**不做**：摘要级暂时不入库，只留这份测量记录。理由与 232/233 轮同一条——
**命中数越大、噪声越多，指标方向是反的**。若要放宽到摘要，必须先设计并验证
「器械名 + 厂商名同现 + 动词短语（evaluated/compared/implanted）」这类上下文判据，而不是直接看字符串出现。

## 四、这个决定对产品的影响

```
Level B 目前只有 title 级，105 条，中位数约 11 条/台
页面必须写「标题级直接研究」，不能写「相关研究 N 篇」
```

**宁可少，不可虚。** 45 万条的「相关研究」看着漂亮，但里面 96% 是品类提及，那正是指令 §10 禁止的。

## 五、下一轮

1. 把 title 级 105 条接进 `paper_history`，页面按级别显示（`title` 一档，绝不合并）；
2. 若要把摘要级加进来，先做一个**小样本人工标注**（20 条摘要，标注「是否以该器械为主角」），
   用标注结果决定判据，而不是先写代码再找理由。
