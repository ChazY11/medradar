# Showcase & SCALE-001 最终交接索引（2026-12-22）

## 当前口径（Round 193）
- 目标清单：200（docs/data/scale-001/target-products-200.json）。
- P1：20/20 建卡；多项 C→B（Alaris 8015、HeartStart XL+、ENSEAL X1、Voluson E10/E8、Corometrics 250cx/259cx、MX700、LigaSure Maryland 等）；仍有 C 项待补。
- P2：覆盖 170/170；**B 112 / C 58**（109 官方 PDF/官方页/手册升级 + N17、Hamilton C6、Avalon FM30 3 个盲测升级）。
- 生产：本阶段未写入，默认只读；仅 GitHub 文档/数据变更经 PR+CI 合并，及 Newhost 交接目录同步。

## 关键交付文件
- 三核产品：docs/showcase-001/THREE-CORE-PRODUCTS-ONEPAGER-2026-12-22.md（对外清洁）。
- 会议 QA：docs/showcase-001/MEETING-QA-HONEST-LIMITS-2026-12-22.md（对外清洁）。
- 证据可靠性：docs/showcase-001/EVIDENCE-RELIABILITY-2026-12-22.md（对外清洁）。
- P2 看板：docs/scale-001/P2-ENRICHMENT-PROGRESS-2026-12-22.md（最新 112 B / 58 C）。
- 冻结清单：docs/scale-001/FINAL-FREEZE-READINESS-2026-12-22.md。
- 剩余 C 缺口清单：docs/scale-001/P2-REMAINING-C-GAP-LIST-2026-12-22.md（58 项明细）。
- P2 分批复核：docs/data/scale-001/P2-BATCH-01..17-RESEARCH-2026-12-22.json + P2-BENEVISION-N17-RESEARCH-2026-12-22.json（170 唯一 ID）。
- 盲测计划/预检/抽取：docs/scale-001/BLIND-TEST-5-*、docs/data/scale-001/blind-test-5-*。

## 证据边界与未应用资料
- 不把家族/基础型号许可当具体型号性能；不把配件UDI当主机；不把乱码/OCR不确定内容当已验证。
- 错配/未采信：P050023B SSED 是旧 Tupos/Kronos CRT-D 非 Ilesto 7 DR-T；P160017B SSED 是 MiniMed 670G 非 780G；Nonin H500 手册/AVANT 4000 许可非 CO-Pilot 4000；Aveir 日文 IFU 是 VR LSP112V 非 DR；CosyCot/Babytherm 旧 PDF 404；K971198/K971695 等 404；HARMONIC ACE+7 仅采用 Ethicon 官方页专属证据。
- 目前仍 C 的典型：AVER AR、Ilesto 7 DR-T、CO-Pilot 4000、MiniMed 780G/770G、Avalon CM、Oxylog VE300、Infinity V500、V60 Plus、SV300、WATO EX-65、R9s（Recho 缺口）、Resona A19、CosyCot、Babytherm 8004、Isolette 8000、Photo-Therapy 4000 等（完整清单见 P2 看板/批次文件）。

## Newhost 交接状态（Round 181 复核，截至 Round 193 未变）
- C:\evo\work\showcase-scale-001：57 个文件（Round 196）；含最新 P2 看板、冻结清单、P2 缺口清单、18 个 P2 数据 JSON 与最终交接索引。
- C:\evo\repo：仍为 a7e453e1（2026-12-15）；无 scale-001 自动盲测流水线脚本/产物。
- 自动盲测对照需工程侧在 Newhost 解决；当前仅有盲测计划/预检/抽取文档。

## 回滚/追溯
- 所有仓库变更均为 PR squash merge；可用 git revert 对应 commit 回滚。
- 生产未修改，无需生产回滚。
