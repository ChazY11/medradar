# 主动情报第 1 轮：资产审计 + 新机能力实测 + 安全通道验证

对应 FOUNDER DIRECTIVE **PROACTIVE INTELLIGENCE-001** 的 10 轮验收窗口第 1–2 轮。
本文只写**实测到的事实**与据此定下的分工；没有实测的部分一律标「未验证」。

## 一、现有资产审计（复用对象，全部在生产库实测）

### 台账与事件（`radar.db`）

```
observation           82,426
observation_change   626,629
intel_event            1,938      事件最新日期 2027-01-01（未来日期，见第五节）
processing_queue      82,371      PENDING **0**（第 255 轮还原后为空）
```

事件类型分布：

```
regulatory_approval 590 · patent 401 · procurement_award 304
safety_event 204 · investment 200 · corporate_change 140
```

事件来源前 6：

```
uspto_patents 401 · openfda_510k 310 · usaspending_procurement 304
openfda_pma 221 · sec_edgar 192 · nih_reporter 183
```

### 器械与研究语料（`reference_slim.db`）

```
udi_device            5,258,159
maude_failure_index     348,742
pma_approval             57,478
udi_premarket            20,112
fda_document                 15       ← Level A 官方文件（39 段）
paper_device_link           105       ← Level B 标题级论文（仅 title）
paper_brand_link             37       ← 品牌口径映射（首词精确）
```

**结论**：DISCOVER 与台账、器械档案、Level A/B 证据链都在，可以复用；缺的是 TRIAGE → RESEARCH → VERIFY → PUBLISH
这条**主动**链，以及研究结果回写档案的通道。

## 二、新计算节点能力实测（不是按规格推断）

```
CPU    12 核 · Intel Core 5 210H
内存   7,736 MB 总 / 7,084 MB 可用
磁盘   1,007 G 总 / 952 G 可用
GPU    **无**（CPU 推理）
负载   0.00 0.00 0.00
工具   Python 3.14.4 · poppler 26.01.0 · node · git · rsync
吞吐   6 份 FDA SSED 并发抓取+抽文本 **1.881 秒**（8.1 MB → 847 KB 文本）
推理   transformers / torch / onnxruntime **均未安装**，HF 缓存为空
```

网络（从新机侧实测）：

```
medradar.icu   200 · 1.10 s
openFDA        200 · 0.92 s
Europe PMC     200 · 0.12 s
tc:8791        000 · 15 s 超时      ← 正常：8791 只绑 127.0.0.1
```

**结论**：这台适合做**文档解析、OCR、抓取、跑批**；**不适合**在没有授权的情况下做本模型推理
（无 GPU、无运行时、无模型，且指令禁止擅自下载大型模型）。

## 三、安全通信：已验证的通道

控制节点 tc 的暴露面（实测）：

```
公网监听   0.0.0.0:22   *:80   *:443   *:9787  *:9788   0.0.0.0:8899
内部端口   127.0.0.1:8791（radar web）· 127.0.0.1:8787 · 127.0.0.1:18787  ← 都不在公网
tc 上       未安装 tailscale；到新机 tailscale IP 不通（新机在家用 NAT 后）
```

因此采用**研究节点主动外连 + SSH 本地转发**，不开放任何入站：

```
新机（研究） --ssh(专用密钥 medradar-research-node)--> tc:22
            --ssh -L 127.0.0.1:18791:127.0.0.1:8791-->
实测：/ 200 · 523 ms ｜ /sources 200 · 2.21 s ｜ /ops 200 · 1.77 s
```

**这就是「受控任务分发与结果回传」的底座**：新机通过这条加密隧道读控制节点 API，
控制节点不需要能反向访问新机，SQLite 也没有被任何网络文件系统共享。

## 四、tc 的降级执行（与指令的对齐修正）

上一轮按「tc 降级为前端」把采集全停了；本指令要求**新机离线不得影响基本情报监测**，
所以本轮恢复了轻量监测、保留重活待迁移：

```
仍在 tc 跑（轻量）   medradar-events（实测 9/9 源 ok · 22.5 s CPU）
                    medradar-data-update（监管增量检查）
                    web / radar-web / 两条隧道 / radar-health
已停（重活，待迁到研究节点）
                    intel-pipeline（510(k) 语料爬取 → OCR → MAUDE 扫描）
                    ocr-summary · patent-epo · patent-window · preprint
                    backfill-statements · daily
```

停服务时踩到的坑（已记）：`intel-pipeline` 停掉后它拉起的 `ocr_scanned_summaries.py`（PPID=1）
与 `tesseract` 仍在 100% CPU，必须连带清理；且这些单元缺 `KillMode=control-group`。

## 五、本轮发现的问题（必须在主动研究里修掉）

1. **事件里有未来日期**：`MAX(event_date) = 2027-01-01`（`usaspending` 的奖项日期）。
   「披露至发现的延迟」若直接拿这个算，会得到负数——指标口径必须先定义再测量。
2. **`intel_event` 只有 1,938 条、来源高度集中**：专利与 510(k) 占 711 条，
   D 网络（论文/临床）几乎不进 C 网络的事件表。
3. **新机没有本地推理能力**：RESEARCH 阶段的"自动分析"要么纯规则/结构化抽取，
   要么走已授权的外部 API（当前未授权，需 Founder 明确）。
4. **newhost 的 MCP 配置指向已失效的 Tailscale IP（100.72.235.55）**，
   当前靠局域网 `192.168.1.134` 驱动；建议改配置，否则下次会话会卡住。
5. **tc 磁盘 87%（剩 7.5 G）**：清理方案已列（可回收约 5.8 G），等确认后执行。

## 六、据此定下的节点分工（与指令一致）

| 节点 | 职责 | 依据 |
|---|---|---|
| tc（控制与交付） | 网站/API/MCP、核心台账、任务调度、成果发布、轻量监测 | 2 核 3.7 G，跑得动服务跑不动批量解析 |
| 新机（研究计算） | 文档解析、OCR、论文/专利检索、产品技术研究、经授权的推理 | 12 核 · 952 G · 6 份 SSED 1.88 s |
| tc2（外网哨兵） | 公网侧可用性 + 监管增量摘要（每 15 分钟） | Python 3.6 跑不了仓库码，但出网正常 |

## 七、第 2 轮（下一轮）要交付的实测

1. **任务队列最小扩展**（复用 `processing_queue`，新增 `research_task` 视图或轻量表）：
   优先级、租约（lease）、心跳、去重、超时、失败重试、人工暂停；
   **硬约束来自历史事故：没有可用研究节点时不得积压**（AI_PENDING 81,991 / AI_DONE 0 的教训）。
2. **研究节点领取任务的最小闭环**：新机经隧道 `POST /research/claim` 领一条 → 执行 → `POST /research/report` 回传；
   控制节点只做一次写库（统一生产写入入口）。
3. 用 **FARADRIVE+ 历史回放**跑通这条链，并在输出里**明确标注为回放**（不得冒充实时发现）。
