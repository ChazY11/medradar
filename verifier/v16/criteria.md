# SHOWCASE-001 独立产品验收 — v16（PR 内嵌可视证据）

创建时间：2026-12-19（Asia/Shanghai）。

## 与 v15 的关系

v15 验收包含独立 PNG 文件的完整工作树；v16 验收 GitHub PR 的文本可提交形态。由于当前环境不能直接推送二进制文件，PR 使用 `visual-index.html` 内嵌真实 Playwright PNG 的原始字节。完整 280 张 PNG 仍保留在独立证据包，不把缺失二进制附件伪称为已上传。

## 验收要求

1. 继承 v15 全部报告、搜索、宽度、证据分类、Issue 查重、非侵入边界和六个最终问题要求。
2. `docs/showcase-001/evidence/browser-results.json` 保存全部机器结果与人工复核差异。
3. `docs/showcase-001/evidence/visual-index.html` 至少包含 12 个不同实际缺陷/修复画面的 base64 PNG，且每个 data URI 解码后以 PNG 签名开头；不得以重绘、占位图或外部链接代替真实截图。
4. 若 PR 环境具备二进制推送能力，也可直接使用 v15 的 PNG 验收，不要求重复提交。
5. 每次运行追加到 `verifier/runs/showcase-001-independent-v16.log`，包括失败运行。
