# FLAGSHIP-001-06 · Philips IntelliVue MX850 床旁患者监护仪

> 证据升级：2026-12-23。当前研究分支有 16 条来源、20 项关键参数。线上页面和生产 PDF 仍是此前版本；本目录更新不代表已部署。

## 精确身份

- 制造商：Philips Medizin Systeme Böblingen GmbH。
- 型号：IntelliVue Patient Monitor MX850；FDA 型号 **866470**。
- UDI-DI：**00884838070790**；Product Code **MHX**；Class II。
- FDA 510(k)：K210906、K221348、K231671、K251702。
- UDI 属性：MR Unsafe；非无菌；非一次性；处方设备。

## 核心规格

| 参数 | 已核实公开值 | 原件定位 |
|---|---|---|
| 显示 | 22 英寸／547 mm，1920×1080 Full HD，pCAP | UDI X01；IFU X13 p525 |
| 有效显示区域 | 476.6×268.1 mm；像素 0.248×0.248 mm | X13 p525 |
| 波形 | 最多 16 条 | Philips 产品页 X03；TDS X14 |
| 尺寸与重量 | 最大 11 kg；544×388×217 mm，含线缆管理 | X13 p508；X14 p11 |
| 电源 | 平均 <200 W；100–240 V；1.9–0.9 A；50/60 Hz | X13 p515 |
| 工作条件 | 0–40°C；安装 iPC 时 0–35°C；15–95%RH 无凝露；IP21 | X13 p510 |
| 模块扩展 | 2 个 MSL，最多 2 个 FMX-4、8 个插件槽 | X01；X13 p521 |
| 主机网络 | 10Base-T/100Base-TX，RJ45，自协商，全/半双工 | X13 p520 |
| 主机 USB | USB 2.0 full-speed；所有端口合计最大 500 mA；无隔离 | X13 p520 |
| 可选 iPC USB | 另设 6 个：2×USB 2.0、4×USB 3.0 | X13 p524 |
| NFC | 13.56 MHz；多项协议；106–848 kbit/s | X13 p521 |
| XDS Database | X40 选件；仅数值、无波形；2 秒至 1 小时间隔 | X16 p9 |

## 技术演进

- **K210906**：相对 MX800/FMS-4 的新电子元件、GUI、Electronic Strip Recording、Remote Applications HTML5/PDF；预期用途与基础技术不变。
- **K221348**：新增 867184/867185/867186 隔离数字接口，接入 Masimo O3、IRMA/ISA CO2、SedLine；主机硬件和测量性能不变。
- **K231671**：P.01；Philips 2021 报警音、Visual Patient、报警授权、Global Alarm Off 视觉增强；无新硬件。
- **K251702**：R.00.01；新增 FloTrac 867409；增强报警日志、中央站报警限值、扬声器故障提示等；同时停止支持 M1019A/M1013A/M1014A。

K251702 对院内转运有同一文件内部冲突：物理页 5 表示增加院内转运用途，物理页 9 又写不用于转运。未获厂商澄清前保留 conflict。

## 风险与临床证据边界

- Z-0870-2026：未报警风险，Use error，全部序列号，1,913,441 台为受影响单位数，不是伤害数或发生率。
- FSN 2026-069533：AD75/AD85 + R.00.01/R.00.02 的 OCSP 延迟／无 DNS 可触发连续重启；R.00.03+ 实际修复验证仍缺。
- MAUDE 23 条为品牌级报告数，不与召回数量相除。
- PMC11096657 测的是 **MX430／M.04.00-149**，43/57（75%）和 304/205 患者小时只属于该受试配置，不是 MX850 结果。
- 当前未识别 MX850 型号级独立算法验证；四次 510(k) 的实质等同均不等于临床优效。

## 阅读与机器数据

- [20 分钟深读](deep-read-20min.md)
- [中文专业出版稿](publication-v1-zh.md)
- [产品主档](../../data/flagship/06-INTELLIVUE-MX850.json)
- [页级研究包](../../data/flagship/06-INTELLIVUE-MX850.research-package-v1.json)
- [PMC11096657 六设备结构化数据](../../../research/phase-ii-agent02/pmc11096657-monitor-benchmark-v1.json)
- [本轮研究与复现说明](../../../research/phase-ii-agent02/README.md)

## 下一步

英文最新版 IFU、地区配置、R.00.03+ 修复验证、MX850 直接算法研究、产品级专利、完整 BOM 与厂商对转运冲突的澄清仍待补。原始图片和新增文件候选交工程／素材角色统一处理，不伪造下载链接。
