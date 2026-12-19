# FLAGSHIP-001-10 · Masimo Root 初始身份档案（v0.1）

## 1. 核心身份（A 级）
- 制造商：Masimo Corporation。
- 平台：Masimo Root 患者监护系统；Product Code **MWI**；非无菌、非 single-use、Rx；标签无 MRI Safety 信息。
- FDA 510(k)：**K151644**（2016-02-12，Masimo Root Vital Signs Monitoring System and Accessories）；**K142394**（2014-11-25，Masimo Root Monitoring System and Accessories）；Advisory Committee Cardiovascular。

## 2. 已锁定型号与 UDI
| 型号 | 品牌/描述 | UDI-DI | 公开版本 |
|---|---|---|---|
| 9515 | Root™（基础配置） | 00843997008280 / 00843997013642 | 2021-11-10 |
| 9695 | Root™ with noninvasive blood pressure and temperature | 00843997011907 / 00843997013666 | 2021-11-10 |
| 9904 | Root（UHS Root NIBP, Temp, ISA NomoLine Capnography Kit） | 00843997014151 | 2021-11-10 |
| 9905 | Root（UHS Root NIBP, Temp Kit） | 00843997014168 | 2021-11-10 |
| 4376 | ISA AX + Root（配件/安装支架套件） | 00843997012904 | 2020-07-13 |

注：Root 存在多个硬件/套件配置；当前未选定单一目标配置，本档案将所有已锁定型号列出，下一轮与工程团队确定演示/研究配置。

## 3. 已有 MedRadar 研究背景
- SHOWCASE A04 曾对 Masimo Root/rainbow/Radius 做过来源抽查（见 docs/showcase-001/CLAIM-SPOTCHECK-A04-2026-12-19.md）；该报告仅作背景，不能替代本旗舰档案的当前型号/配置核验。

## 4. 待办
- 选定目标型号/配置，获取 IFU/技术规格；
- MAUDE/召回、专利/竞品、临床/工程验证、商业战略。

## 5. 上市后（2026-12-19 更新）
- MAUDE Masimo Root total 245：Death 2 / Injury 2 / Malfunction 241；不是故障率/因果。
- openFDA 召回查询暂无 Masimo Root 匹配（不是不存在证明）；详见 postmarket-maude-recall.md。


## FLAGSHIP-002 第9轮前端交付（2026-12-19）
- [research-package-v1.json](../../data/flagship/10-MASIMO-ROOT.research-package-v1.json)、[media-index.json](../../data/flagship/10-MASIMO-ROOT.media-index.json)、[publication-v1-zh.md](publication-v1-zh.md)、[publication-v1-en-summary.md](publication-v1-en-summary.md)。

## 5.1 20 分钟深读
- 完整深读稿：[deep-read-20min.md](deep-read-20min.md)（IFU 页级规格、K142394→K151644、Root 无独立临床、MAUDE/召回边界、研发问题与未知项）。

## 6. 2026-12-20 官方 IFU 与宣传册核验
- 下载并提取 **Masimo Root Operator's Manual lab-9274g**（172 页，10,832,828 bytes）：
  - p11–12：Root 是患者监测与连接平台；供医护人员监测多项生理参数，可传输远程查看/报警；可配合 Radical-7、ISA 产品族、Radius-7、SedLine 及兼容 Root 接口的测量模块；ISA 不用于道路救护车。
  - p136：Ethernet 10/100 ×1、Nurse Call ×1、MOC-9 ×3、USB 2.0 ×2、Iris RS-232/RJ-45 ×4、NIBP ×1、Temperature ×1；报警优先级与护士呼叫规格。
  - p138：AC 100–240 VAC 47–63 Hz 180 VA (Max)；2×2A 保险丝；10.8V Lithium Ion 电池，约4小时续航/最长充电4小时；工作温度 10–40°C；储运 -20–50°C。
  - p139：10.1 in（25.65 cm）对角线，背光 Active Matrix TFT LCD，1280×800，24-bit RGB，多点触控 P-Cap；Wi-Fi 802.11 a/b/g；蓝牙 2402–2480 MHz max 1.3 dBm；WEP/WPA/WPA2/802.1X 系列加密认证。
- 下载并提取官方宣传册 **plm-11662d**（8 页，11,993,756 bytes）p8：Root 尺寸 11×10.5×5.5 in（27.94×26.67×13.97 cm）、重量 <8 lb（3.63 kg）、标称功耗 65 W max、电池 10.8V/4h；与 IFU 的 180 VA max、10–40°C 存在版本/口径差异，保留 conflict；德国产品信息片段报 3.37kg 亦记录。
- Root-specific 临床证据仍未建立；IFU 平台/模块数据不外推为 Root 临床结局。

## 6.1 PubMed 检索复核（2026-12-20）
- Masimo Root 查询 48 条被 PubMed 翻译为 masimo AND plant roots；Masimo AND Root AND monitoring 36 条主要为 Masimo 脉搏血氧/可穿戴研究。
- 未识别 Root 平台产品级临床验证；模块/连接设备数据不等于 Root 整机临床结局。
