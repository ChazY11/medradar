# MedRadar 医疗器械视觉资料与原始文档库

本轮基线：2026-12-23，基于 `main` 提交 `6980da1783980ee23e009eae670bcba9dc009f38`。本目录是增量研究层，不覆盖其他 Agent 的旗舰原始档案，不改动 `main` 前端，也不声称已经部署或同步到 Newhost。

## 本轮结果

- 合并盘点 `original_10` 与 `fleet_200`，共 **210 条目录记录**。这是目录记录数，不是跨目录去重后的唯一物理器械数。
- 形成 `completeness-inventory.json` 与同内容 CSV，逐款保留产品身份、页面、主图、其他图片、IFU、技术手册、规格书、监管文件、附件、缺口、错误和核验时间。
- 为 MX850、Evita V800、FARAWAVE 建立三款独立清单：**24 条视觉资料、26 条原始文档记录**。
- 新增本地厂商图片 **0**，新增原始 PDF **0**。权限不明的资产只保存官方入口、页码、元数据与探测记录。
- 发现 **2 条确定的 MX850 主图型号错误**：两条现有图片都实际显示 MX750。正确替代入口是飞利浦官方宣传册物理第 3 页右下、图注明确标注 22 英寸 MX850 的产品图。
- 找到 Evita V800 旧 404 技术资料的新官方替代入口，并登记第 1 页整机图、第 5 页尺寸重量图、第 6 页相关附件与官方附件清单。

## 统计口径

| 指标 | 数量 | 边界 |
|---|---:|---|
| 目录记录 | 210 | 原始十款 + fleet 200 |
| 有身份可用主图的产品 | 34 | 只表示型号身份与来源可用，不表示再分发授权完成；MX850 错图已扣除 |
| 有官方／监管图片入口的产品 | 49 | 包含 14 款 `needs_review`，不等于可直接展示 |
| 有多图资料且身份可用的产品 | 7 | 多图不必然是多视角；软件界面和配件也可构成研究图 |
| 原始十款中完整 IFU 下限 | 6 | fleet 200 款 IFU 尚未逐款审计，不能写成全目录只有 6 款 |
| 原始十款中规格书下限 | 8 | 同上 |
| 原始十款中监管原始文件下限 | 10 | fleet 仅有 K 号记录时不自动计为已取得原始 PDF |
| 确定图片身份错误 | 2 | 均为 MX750 被登记为 MX850 |
| 既有审计确认死链 | 2 | Evita E03、Masimo Root R05；本轮 FDA 直连 404 但 Web 可读不计为死链 |
| fleet 待复核 | 14 | 型号、配置、附件性质或分辨率等问题 |
| fleet 无官方主图 | 161 | 是当前采集结果，不是永久不存在 |
| 本地图片权利复核下限 | 62 | fleet 47 + 原登记表 14 + 前端额外 FARAWAVE callout 1；不是侵权判定 |

“公开可读取”“已下载”“已接入前端”“型号正确”“允许本地再分发”是五个不同状态。创始人在备注中写“许可非商业使用”不能代替权利人的授权。

## 文件导览

- `baseline-summary.json`：上述统计及口径。
- `completeness-inventory.json` / `.csv`：由生成器和验收脚本重建的 210 条完整基线；属于大派生文件，不直接提交，完整 CSV 另作本轮独立交付。
- `products/intellivue-mx850.json`：错误主图证据、正确 MX850 替代入口、界面图、Quick Guide、监管与安全文件。
- `products/evita-v800.json`：新官方产品资料、尺寸图、附件、IFU 与版本边界。
- `products/farawave-31mm.json`：31 mm 主图、系统组件、IFU Figure 1、SSED Table 1 与原始文件。
- `tools/build_inventory.py`：从仓库现有 roll-up 重建基线；未知字段保持 `null`。
- `tools/build_priority_manifests.py`：以三份可编辑 JSON 为源数据，校验并规范化格式与统计，不重复保存产品字段，不下载或生成产品图片。
- `INTEGRATION.md`：工程接入契约与回退规则。

## 复现

在仓库根目录运行：

```bash
python3 docs/visual-document-library/tools/build_inventory.py
python3 docs/visual-document-library/tools/build_priority_manifests.py
python3 verifier/vdl-v18/verify.py
```

每次验收结果追加到 `verifier/runs/visual-document-library-v18.log`。本轮为自审，不冒充独立验收。
