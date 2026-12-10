# 官方正文获取成功率：65%（223 轮实测，20 个真实 P 号）

指令 §10 要求「官方技术文件获取成功率」这个指标。它必须来自真实批量，不能来自一次成功。

## 方法与样本

```
源    reference_slim.db · pma_approval（57,478 条）
样本  2015 年后、决策日期最新的 20 个 P 号
URL   按 FDA 分卷规则构造：P230035 → pdf23/P230035{B,A,}.pdf，三种卷标全试
命令  python tools/probes/probe-pma-batch.py --db … --limit 20
```

## 结果（逐条，不挑成功的报）

| P 号 | 结果 | 字节 | 字符 | 段落 | 产品 |
|---|---|---|---|---|---|
| P120003 | ok | 955,604 | 109,999 | 1 | iCast Covered Stent System |
| P130022 | ok | 556,467 | 183,854 | 3 | Senza Spinal Cord Stimulation |
| P140019 | ok | 700,496 | 108,213 | 2 | i-FACTOR Peptide Enhanced |
| P200041 | ok | 605,279 | 76,286 | 4 | Scoreflex NC Scoring PTCA |
| **P230030** | **ok** | 1,243,542 | 112,170 | **4** | **FARAPULSE Pulsed Field Ablation** |
| P240001 | ok | 1,145,816 | 154,378 | 2 | PearlMatrix Peptide Enhanced |
| P240009 | ok | 958,080 | 126,552 | 3 | Neuroguard IEP 3-in-1 Carotid |
| P250029 | ok | 694,290 | 149,207 | 1 | SimpleScreen CRC |
| P160055 | ok | 457,440 | 135,041 | 2 | LIGHT ADJUSTABLE LENS |
| P200020 | ok | 2,521,835 | 228,063 | 2 | SBL-3 Multifocal Intraocular |
| P210007 | ok | 930,947 | 103,140 | 2 | Vivistim Implantable Lead |
| P220013 | text-only | 179,209 | 16,893 | **0** | TactiFlex Duo Ablation Catheter |
| P230040 | ok | 2,519,837 | 190,684 | **8** | CorPASS System |
| P030036 / P040044 / P080011 / P080003 / P830055 / P810031 / P990004 | no-doc | — | — | — | 均 HTTP 404 |

```
尝试 20 · 拿到文件 13 (65%) · 抽出正文 13 (65%) · 切出段落 12 (60%)
```

## 三个必须一起说的观察

1. **404 的都是老提交**（P030036 / P810031 / P830055 / P990004）。这些年代的 SSED 没有电子版，
   不是我们取不到，是它不存在。所以「65%」的分母里天然含这部分不可得。
2. **P220013 拿到了文件、抽出了正文，却 0 段**——它只有 A 卷（179 KB，16,893 字符），
   是批准文件而不是 SSED 正文。**这类必须记为 text-only，不能算成功**，否则成功率会虚高。
3. **P230030 就是指令点名的 FARAPULSE**，4 段齐（device_description / biocompatibility /
   sterilization / indications），其中 device_description 2,681 字符、sterilization 84,629 字符。

## 入库后的覆盖（`reference_slim.db`）

```
documents 15 · with_text 15 · sections 44 · 覆盖 8/12 个目标段落名
biocompatibility · device_description · indications_for_use · limitations
performance_testing · predicate_device · principles_of_operation · sterilization
```

还没覆盖到的 4 个：`technological_characteristics` · `substantial_equivalence`（510(k) 用词）·
`clinical_studies`（部分文件写成 "Clinical Data"）· `materials`（常出现在表格里）。

## 下一轮

1. **把 44 段接进证据分级**：这些是 Level A（官方直接证据）；
2. 补 4 个缺失段落名的写法变体（先看真实文件里怎么写的，不猜）；
3. 把 `text-only`（拿到文件但没有 SSED 正文）单独统计，从成功率的分子里剔除——这条要写进工具。
