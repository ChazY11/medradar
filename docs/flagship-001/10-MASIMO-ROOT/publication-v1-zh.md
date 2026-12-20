# Masimo Root 多参数患者监护平台 · 专业出版稿 v1

> FLAGSHIP-002 第9轮 · 2026-12-19。研究包：[research-package-v1.json](../../data/flagship/10-MASIMO-ROOT.research-package-v1.json)；媒体索引：[media-index.json](../../data/flagship/10-MASIMO-ROOT.media-index.json)。

## 30秒管理层摘要
Masimo Root 是模块化患者监护与连接平台（Product Code MWI；K151644/K142394）。K151644（2016-02-12）相对主 predicate K142394（2014-11-25）新增内部 NIBP 与温度模块；Root 本体是用户界面、模块控制和网络 pass-through。K151644 p13 明确 Root 本体没有临床性能测试。MAUDE 245 条为品牌/制造者层；openFDA 召回查询无匹配。

## 5分钟技术概览
Root 可连接并显示来自内部和外部模块的监护信息；K151644 p7 列出的参数包括 SpO2、脉率、SpCO、SpMet、SpHb、RRa、麻醉/呼吸气体、脑状态等；K151644 p3–5 列出 ISA CO2/AX+/OR+ 旁流气体模块、NIBP 模块适用人群（新生儿至成人）等。
K151644 p11 明确 Root 是已连接模块的用户界面/显示/控制，并可作为连接设备与网络系统之间的 pass-through。可选模块包括 Radical-7 Pulse CO-Oximeter、Radius-7 Wearable Pulse Oximeter、ISA 旁流气体模块，以及通过 Masimo Open Connect (MOC-9) 端口扩展的模块。

## 20分钟以上深入研究
### 1. 监管与predicate
- K142394（2014-11-25）：Root Monitoring System and Accessories 原始清关。
- K151644（2016-02-12；dated 2016-01-13；received 2016-01-15）：Masimo Root Vital Signs Monitoring System and Accessories；21 CFR 870.2300 Cardiac Monitor；Class II；Product Codes MWI、DXN、DQA、FLL。
- K151644 p8/p12：与主 predicate K142394 相同，但新增内部温度模块与内部 NIBP 模块，并连接相应患者应用部分。
- K151644 p9 规格：尺寸11×10.5×5.5 in（27.9×26.7×14 cm）；重量3.37 kg；工作温度0–50°C；储存-40至70°C；湿度10–95%非冷凝；连续运行。
- UDI 多配置：9515（Root™；UDI 00843997008280/00843997013642）、9695（NIBP+Temp；00843997011907/00843997013666）、9904（UHS Root NIBP, Temp, ISA NomoLine Capnography Kit；00843997014151）、9905（UHS Root NIBP, Temp Kit；00843997014168）；配件 ISA AX+Root 4376（00843997012904）。

### 2. 验证与临床证据边界
- K151644 p13：alarm testing IEC 60601-1-8；usability testing per FDA Human Factors draft guidance；software verification per FDA Software guidance；**Clinical Testing Not applicable**——Root 本体没有临床性能测试。
- 因此 Root 平台的价值与证据主要是模块/接口/报警/软件/可用性及 predicate 实质等同，不是 Root 整机临床终点。各模块（NIBP、Temp、SpO2、CO2等）有各自清关资料，需独立核对。

### 3. 上市后
- MAUDE 品牌/制造者 Root + Masimo：245条（Death 2 / Injury 2 / Malfunction 241）；抽样100条：Malfunction98/Injury1/Death1，型号9695 64、9515 18、25062 3、26224 3等；为品牌/制造者层，混合配置，报告数不是发生率；Death非裁定因果。
- openFDA 对 Masimo Root 召回查询无匹配；仅是已执行查询阴性，不证明不存在召回。

### 4. 研发问题
1. **Root本体有临床性能证据吗？** 没有；K151644 p13 说明无Root临床性能测试；SE依靠predicate K142394、模块/报警/可用性/软件测试。不能把模块性能写成Root整机临床结果。
2. **K151644相对K142394新增什么？** 内部温度与内部NIBP模块；Root本体作为用户界面与网络pass-through；外部ISA/Radical-7/Radius-7/MOC-9模块扩展。竞争/研发对比需把平台连接能力与具体参数模块分开。
3. **MAUDE 245/召回阴性怎么解读？** 品牌层混合多配置与模块；不能定位9515/9695某型号；报告非发生率；召回查询阴性非不存在。先选定目标配置再建立证据。

### 5. 未知与缺口
单一目标配置/地区；全部模块清单/兼容性；各模块独立临床/工程验证与软件版本；Root-specific临床证据（无）；专利与竞品同口径矩阵；MAUDE UDI/配置级逐条审计；完整IFU/技术手册。

## 2026-12-20 官方 IFU/宣传册核验
- Masimo Root Operator's Manual lab-9274g（172页）p11–12 预期用途/兼容模块（Radical-7、ISA、Radius-7、SedLine）；p136 接口（Ethernet×1、Nurse Call×1、MOC-9×3、USB2.0×2、Iris×4、NIBP×1、Temperature×1）；p138 电源（100–240VAC 47–63Hz 180VA max、10.8V Li-ion、4h、工作温度10–40°C）；p139 显示（10.1in、1280×800、TFT LCD、多点触控P-Cap）与Wi-Fi/蓝牙/加密。
- 官方宣传册 plm-11662d p8：尺寸27.94×26.67×13.97cm、重量<8lb(3.63kg)、功耗65W max；与IFU 180VA/10–40°C存在版本/口径差异，保留冲突。
- Root-specific 临床证据仍无；模块数据不外推。


## PubMed 检索复核（2026-12-20）
- Masimo Root 查询被 PubMed 翻译为 masimo AND plant roots；Masimo AND Root AND monitoring 36 条主要为 Masimo 脉搏血氧/可穿戴研究。
- 未识别 Root 平台产品级临床验证；模块数据不等于 Root 整机临床结局。


---

## 来源与可追溯性

- 本文所依据的完整来源表见 [产品主档 sources](../../data/flagship/10-MASIMO-ROOT.json)（8 条，含 A–E 证据等级与链接）；研究包见 [research-package](../../data/flagship/10-MASIMO-ROOT.research-package-v1.json)；媒体索引见 [media-index](../../data/flagship/10-MASIMO-ROOT.media-index.json)。
- 本文的数字、证据类型与适用边界以 research-package 与主档来源为准；本文不替代医学、法律或投资判断。

- 20 分钟深读：[deep-read-20min.md](deep-read-20min.md)
