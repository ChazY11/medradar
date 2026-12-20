# MedRadar 十大旗舰图片与许可边界审计（2026-12-20）

## 范围
- 10/10 产品图片覆盖、文件路径、原始出处、型号、图片说明、版权归属与使用边界。
- 已本地可用图片：8/10 产品；缺图：Evita V800、HARMONIC 1100。
- 新增：TriClip G4 SSED P230007B 第2页 Figure 1；Masimo Root 操作手册 lab-9274g 封面实拍图。

## 权限口径（重要）
- 现有厂商官网/宣传册图片：版权归原厂商；此前媒体索引明确写有 link-only unless permission confirmed，但仓库已有本地镜像与前端渲染。本轮在审计中记录为：未确认书面再分发许可，仅作有出处的研发研究/评论性引用，不暗示厂商背书；商业发布/再分发前须确认使用权。工程发布前应由负责人确认或替换为明确许可素材。
- 新增 TriClip 图：FDA SSED 监管文件图示（带标注，非无标注产品照片）；版权归原厂商/文件汇编者；按监管公开文件引用并注明来源。
- 新增 Masimo 图：官方操作手册封面实拍图；版权归 Masimo；按有出处引用并注明来源。
- 不使用 AI 生成图、无关产品图、以专利线图冒充产品实物。

## 缺图与后续
- Evita V800：Dräger 官方 datasheet/IFU/官网在本次环境返回 403/超时；K253647 无产品外观图；保留待补，不用旧研究图或生成图。
- HARMONIC 1100：J&J 官方页 403、IFU 镜像不可达；K254196 无可用的产品外观图；保留待补。

## 工程交付
- 机器可读清单：docs/data/flagship/EVIDENCE-IMAGE-AUDIT-2026-12-20.json。
- 新增图片文件：docs/flagship-001/03-TRICLIP-G4/assets/triclip-g4-ssed-figure1.png、docs/flagship-001/10-MASIMO-ROOT/assets/masimo-root-manual-cover.png。
- 前端尚未修改；工程 Agent 需在获得图片许可结论后，按 allowlist 与 _OFFICIAL_CARD_IMAGES 接线，并为 missing 产品保留图片待补提示。