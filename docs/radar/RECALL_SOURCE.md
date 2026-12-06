# 召回（recall）— 一条我们没有的源

> 测量：2026-12-05。每条都跟着命令。
>
> 状态：**已量清，未采集。** 这份文件是采集任务的规格，不是已经做完的事。

## 一、这条线存在，而且很厚

`https://api.fda.gov/device/recall.json` — openFDA 的设备召回端点。

```
全部（不限公司）        59,937
史赛克                   2,155
捷迈邦美                 2,159
西门子医疗               2,069
美敦力                   1,938
波士顿科学               1,466
雅培                       916
GE 医疗                    915
百特                       822
碧迪                       645
```

十家合计约 **14,000 条**（含同一法人的多个写法，去重后更少）。

命令：

```bash
curl -sS "https://api.fda.gov/device/recall.json?search=recalling_firm:MEDTRONIC&limit=1" \
  | python3 -c "import json,sys;print(json.load(sys.stdin)['meta']['results']['total'])"
```

## 二、它比 MAUDE 强在哪

MAUDE 是**有人上报了一次事件**：自愿、自由文本、不能当比率，这一点第 293 轮已经写在页面上。

召回是**监管机构记录在案的一次纠正行动**：有原因、有根因、有状态、有日期，而且**能回到批准它的那份文件**。

一条真实记录的全部字段（美敦力，2011）：

```
product_res_number      Z-0001-2012                     ← FDA 自己的召回编号
res_event_number        57858
k_numbers               ["K990214"]                     ← 召回 → 510(k)
pma_numbers             []                              ← 或 → PMA
product_code            HAW
reason_for_recall       Distal end of tactile probe may break off during use.
root_cause_description  Labeling design
recall_status           Terminated
event_date_initiated    2011-01-20
event_date_posted       2011-10-03
recalling_firm          Medtronic Navigation, Inc
product_description     Probe, Tactile, Left, ASM, Long…
openfda.device_class    2
openfda.k_number        ["K141559","K212194",…]          ← 一份召回可能覆盖多个批文
```

**`k_numbers` / `pma_numbers` 是这条线最值钱的字段**：它把「出过什么事」和「凭什么上市」接在同一行上，而这两件事现在是页面上两块互不相干的内容。

## 三、它不带什么（量过的，不是猜的）

**召回分级（Class I / II / III）不在这个端点里。** 五条记录出现过的 26 个字段里没有 `classification`、`recall_class`、`res_classification`、`health_hazard_evaluation`，而 `search=classification:"Class I"` 返回 `NOT_FOUND`。

所以：**不能**按严重程度筛选，也**不能**说「这家有 N 起一级召回」。

分级在 FDA 自己的执法报告里，键是 `product_res_number`（`Z-0001-2012` 这种）。**那条 URL 的形状我没验到** —— `accessdata.fda.gov` 对这个 IP 返回 400 + 反爬倒计时，和 510(k)/PMA 一样的处境。**所以链接不发，先记录。**

## 四、接上之后，页面上会多三样东西

1. **集团页的「失效与召回」并列** —— 一个是上报，一个是官方行动，口径不同必须分开写，不能相加。
2. **设备页的「它被收回过吗」** —— 按 `k_numbers` 或 `product_code` 匹配。
3. **一条第一手链**：召回 → `product_res_number` → 它引用的 510(k)/PMA → 那份批文的原文。**这正是「几下能到原始文件」缺的那一跳。**

## 五、采集规格

需要落库的字段（其余丢弃）：

```
product_res_number   TEXT    主键的一部分
res_event_number     TEXT
recalling_firm       TEXT    要归一化，和 udi_company.company_name 对齐
product_code         TEXT    和 product_code_class 对齐
k_numbers            JSON    数组
pma_numbers          JSON    数组
reason_for_recall    TEXT
root_cause_description TEXT
recall_status        TEXT
event_date_initiated TEXT    ISO 日期
event_date_posted    TEXT
product_description  TEXT
device_class         INTEGER openfda.device_class
fetched_at           TEXT
```

**去重键**：`product_res_number` + `res_event_number`（同一份召回会有多条产品行）。

**分片**：按 `event_date_initiated` 的年份分片，绕开单次查询上限——PMA 那次（57,478 行）就是这么做的。

## 六、边界

- **tc2 只做采集与观测。** 这份规格是给它照着做的，不是让它改产品代码。
- **采集完先量再上页面**：条数、去重后条数、十家各自的匹配数、`k_numbers` 非空的比例。四个数都出来之后才谈渲染。
- **不能和 MAUDE 相加**，也不能和批文数相加。三个数三种口径，第 293、295 轮已经各写了一条这样的注。
