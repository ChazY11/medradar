# FLAGSHIP-001-09 · Ethicon HARMONIC 1100 超声剪初始档案（v0.1）

## 1. 精确身份（A 级）
- 制造商：Ethicon Endo-Surgery, LLC（Johnson & Johnson MedTech）。
- 型号：**HAR1120**（20 cm 轴长）、**HAR1136**（36 cm 轴长）。
- FDA 510(k)：**K254196**，决定日期 2026-09-17；Device Name: HARMONIC 1100 Shears (HAR1120); HARMONIC 1100 Shears (HAR1136)；Product Code **GEI**；Advisory Committee General, Plastic Surgery；Summary。
- UDI 记录：
  - HAR1120：20705036026171 / 10705036026174；public version 2026-04-07；Ethicon；single use；sterile；LFL；无 MRI Safety 信息。
  - HAR1136：20705036026164 / 10705036026167；同样属性。
- **必须区分再处理产品**：HAR1120/HAR1136 也出现在 STRYKER SUSTAINABILITY SOLUTIONS 的再处理记录中（不同 UDI、product code NLQ+LFL）；本档案仅指 Ethicon 原始单次使用产品。

## 2. 官方规格片段（J&J MedTech/Ethicon 页面，C 级）
| 参数 | 数值 |
|---|---|
| 轴径 | 5 mm |
| 轴长 | 20 cm（HAR1120）/ 36 cm（HAR1136） |
| 钳头/尖端 | Curved（弯型） |
| 钳长 | 18.87 mm |
| 钳宽 | 2.78 mm |
| 钳开口 | 15.32 mm |
| 手柄 | Gun design（手枪式） |
| 旋转/关节角度 | **360º**（Degrees of Articulation；2026-12-20 多语言官方 J&J MedTech 页面一致，旧的 36 为截断误读） |

## 3. 适应证与禁忌证（IFU 片段，C 级）
- 适应证：在需要止血与最小热损伤时进行软组织切割；作为电外科、激光和钢制手术刀的辅助或替代，用于普通外科、儿科、妇科、泌尿科、胸外科，以及淋巴管闭合与离断。
- 禁忌证：不用于切割骨质；不用于避孕性输卵管阻塞。
- 血管闭合能力：IFU 片段提到 Advanced Hemostasis 按钮可用于直径至 **7 mm** 的血管；但 Stryker 再处理版 IFU 片段称 Energy 按钮用于至 **5 mm** 血管，且切割速度最快；两者按钮/版本/产品属性可能不同，需以 Ethicon 原始 IFU 全文核对，不混用。

## 4. 待办
- 取得 Ethicon 原始 IFU 完整 PDF 与页码，确认按钮血管上限、端口/发生器兼容性与旋转/关节参数；
- MAUDE/召回（注意区分 Ethicon 原始与 Stryker 再处理）；
- 专利、竞品、临床/工程验证、商业战略。

## 5. 证据边界
- 所有规格与适应证目前来自官方/监管 PDF 的公开搜索片段，标为 C 级；已取得 A 级 UDI/510(k) 监管锚点；完整 IFU 未下载。

## 6. 上市后（2026-12-19 更新）
- MAUDE HARMONIC 1100 total 1,887：Death 2 / Injury 46 / Malfunction 1,839；不是故障率/因果。
- openFDA 召回查询暂无匹配（不是不存在证明）；详见 postmarket-maude-recall.md。


## FLAGSHIP-002 第8轮前端交付（2026-12-19）
- [research-package-v1.json](../../data/flagship/09-HARMONIC-1100.research-package-v1.json)、[media-index.json](../../data/flagship/09-HARMONIC-1100.media-index.json)、[publication-v1-zh.md](publication-v1-zh.md)、[publication-v1-en-summary.md](publication-v1-en-summary.md)。

## 6.1 20 分钟深读
- 完整深读稿：[deep-read-20min.md](deep-read-20min.md)（K254196 ENT 扩展、360º/7mm、原厂 vs Stryker 再处理、MAUDE/召回边界、研发问题与未知项）。

## 7. 2026-12-20 旋转/血管闭合参数核验
- 多语言官方 J&J MedTech 产品页（EMEA、希腊、荷兰、法国-比利时）一致显示 **Degrees of Articulation = 360º**；此前 36 为截断误读，冲突解决。
- Ethicon IFU 索引摘要（越南 MOH 镜像；ETHICON 501477414 Rev A）确认：Energy button with Advanced Hemostasis 用于至多 7 mm（含）血管；轴可通过 rotation knob 连续旋转；完整 PDF 仍 403，证据等级 C（摘要片段）。
- Stryker 再处理版 IFU 是不同产品/不同 UDI，不能与 Ethicon 原厂 7 mm 口径混用。

## 7.1 PubMed 检索复核（2026-12-20）
- HARMONIC 1100 查询 110 条，多为物理谐波文献（非器械）；HAR1120/HAR1136 精确查询 0 条。
- 未识别 HARMONIC 1100 产品级独立临床验证；K254196 为家族级 Premier 回顾 + SLR + 临床前证据，不是新 RCT。
