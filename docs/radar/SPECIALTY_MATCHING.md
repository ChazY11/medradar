# 研发方向匹配：词表、精度、以及一次实测修正

**轮次**：EVOLUTION-002 R11（2026-12-11 05:5x CST）
**代码**：`medradar/radar/specialties.py` · `radar specialty-digest`
**窗口**：30 天（2026-11-11 → 12-11），扫描 `intel_event` 319 条

## 一、为什么不用标签

生产实测：`intel_event` 1,938 行，**带 `technology_tags` 的 0 行**。标签层从未被填充，所以「按方向订阅」
不能建在标签上，只能建在一个**写在代码里、随结果一起公布的词表**上。

## 二、第一版（朴素词表）的实际精度

| 方向 | 命中 | 逐条人工判读 | 精度 |
| --- | ---: | --- | ---: |
| 患者监护 | 5 | BodyGuardian R（监护）· Masimo Smart SedLine（监护）· Eversense CGM（**IVD**）· TRUE METRIX 血糖自测（**IVD**）· Sine Monitoring 特发性震颤手机（**消费级**） | **2/5 = 40 %** |
| 呼吸与麻醉 | 2 | 两台 mesh nebulizer（呼吸治疗，但不是通气算法/气路） | **0–2/2（口径待定）** |
| 心血管介入 | 8 | PFA 导管 · Resolute Onyx 支架 · Volt PFA 导管 · EluNIR 支架 · Neuroguard 颈动脉支架 · iCast 覆膜支架 · Surface 通路导管（以上在范围内）· ButterflyBVM 球囊面罩（**气道器械，被 "Valve" 误命中**） | **7/8 = 87.5 %** |

## 三、两类系统性错误（不是随机噪声）

1. **`monitoring` 这个词血糖仪也在用**。方向指的是院内患者监护（telemetry / SpO2 / ECG / 中央站），
   所以 `glucose`、`CGM`、`HbA1c`、`self monitoring`、`blood glucose`、`glucometer`、`tremor`、`smartphone`
   必须是**排除项**，而不是脚注。
2. **裸 `valve` 同时指心脏瓣膜和球囊面罩**。词表改为只收心脏瓣膜的说法
   （`heart valve` / `valve replacement` / `valve-in-valve` / `TAVR` / `TMVR`），并排除
   `bag-valve-mask` / `BVM` / `resuscitator`。

## 四、修正后（同一窗口、同一份数据）

| 方向 | 命中 | 判读 | 精度 |
| --- | ---: | --- | ---: |
| 患者监护 | **2** | BodyGuardian R · Masimo Smart SedLine —— 全部在范围内 | **2/2 = 100 %** |
| 呼吸与麻醉 | 2 | 两台 nebulizer（**口径问题，未改**） | 待定 |
| 心血管介入 | **10** | 新增 Scoreflex PTCA 导管 · SelectSecure 起搏导线 · FARAPULSE 脉冲场消融；BVM 误命中消失 | **10/10 = 100 %** |

**注意心血管从 8 涨到 10**：修正不是只做减法——去掉误命中（BVM）的同时，`valve` 换成
`heart valve / valve replacement` 之后，`Cardiac Rhythm`、`Scoreflex PTCA Catheter`、`FARAPULSE Ablation`
这些标题重新进入了匹配。**降噪和提高召回是同一件事的两面，必须一起量。**

## 五、没有修的那一条，以及为什么

**nebulizer 属于呼吸治疗，但不是「通气算法 / 气路设计」。** 这是**方向口径**的问题，不是匹配器的 bug：

* 如果方向要的是「呼吸与麻醉研发」，雾化器在范围内（气溶胶给药是呼吸治疗的一部分）；
* 如果方向要的是「呼吸机算法与气路」，雾化器就不该进来。

这不是我该单方面改的词——它改变的是「这个方向对谁有用」。所以它留在文档里，等 Founder 或领域读者裁决。

## 六、这一层能做到什么、不能做到什么

**能**：把一个方向的变化从 319 条事件里挑出来，给出日期、来源、命中词。
**不能**：判断这条变化对该方向**是否重要**。输出里**不评分、不排序成「重要」**——排序只用事件自身的
`importance` 与日期，那是事件层属性，不是我们对研发价值的判断。

## 七、下一步（R12/R13）

1. 把三个方向落成**真实 watchlist 行**（`human.db.watchlist` 现在 0 行），页面 `/watch/<key>` 能看；
2. 30 天窗口太窄：把窗口拉到 90 天再量一次精度，看词表在更长尾部分布上是否还站得住；
3. 用「新清关 + 该方向」交叉出**第一份分领域简报**，并明确写「本周期没有重要变化」的那种空态。
