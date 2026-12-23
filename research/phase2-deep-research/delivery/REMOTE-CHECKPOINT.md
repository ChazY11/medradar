# R13 Remote Checkpoint — 2026-12-23

本文件只是远程接续检查点，不表示 R13 报告及二进制资产已经上传 GitHub。

- 目标分支：`kimi/deep-research-publications`
- 基线：`6980da1783980ee23e009eae670bcba9dc009f38`
- 本地研究提交：`f1d7b83b242d6028a5f6cef5354d73cb2dea9692`
- 后续本地检查点：`72c181a`、`fefbc9cf929f7a00483e4796ccadaba9f86478a2`
- R13 验收：v18 82/82；11 项 focused tests；12 页 PDF 全页视觉 QA；320/390/768/1440px 浏览器 QA 通过。
- 研究中心：本地分支 manifest 42 份，R13 已接入；未合并 main、未写生产数据库、未部署。
- 直接推送：HTTPS 通道无写凭据；文本文件接口不能安全承载 PDF/PNG 二进制。
- 降级交付：完整 binary patch 与 75 文件 ZIP。ZIP SHA-256：`b5d5ea3d162a456859d40e803c30aa4b1520cea98cff69a7095a18a335343158`。
- 补丁应用边界：需要 `git am --keep-cr`；沙箱随后发生 I/O／Bus error，未宣称干净基线应用通过。

具备写权限的环境应从完整交付包取得 `R13-full-binary.patch` 和 `R13-handoff-update.patch`，复核哈希后接续。公开 QC 仍为 `evidence_verified=false`，外部独立复核待完成。
