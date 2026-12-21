# GenesisX RMN — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
GenesisX RMN 是一种介入工作站，通过计算机控制的永磁体产生磁场，对磁适配器械（如导管或导丝）的尖端进行定向或操控，以在血管内导航至目标部位。本次 K262744 提交在 K251792 已批准版本基础上增加了被动机械限位装置，用于限制透视系统的角度，并同步更新了用户界面。

## 预期用途
GenesisX RMN 用于通过将器械尖端定向至所需方向，在心脏腔室及动脉和静脉血管系统中导航兼容的磁性器械。

## 技术说明
使用计算机控制的永磁体产生磁场，以定向或操控磁性器械尖端；软件根据医师与用户界面设备的交互确定磁场施加方向；与 Cardiodrive 配合推进和回撤兼容的消融和标测导管。本次修改增加被动机械限位装置，在系统使用时限制透视系统角度，并触发透视系统内置的碰撞避免传感器。

## 关键参数
- 当前公开 510(k) Summary 未提供可逐字核验的数值参数。

## 组成部分
- 被动机械限位装置：在 GenesisX RMN 系统使用时限制透视系统角度，并激活透视系统内置的碰撞避免传感器。
- 用户界面：同步更新，以确保用户在将 RMN 系统移至活动位置前知晓并确认透视系统位置适当。
- Cardiodrive：与 GenesisX RMN 配合推进和回撤兼容的消融和标测导管。

## 原始依据
- [K262744 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k262744.pdf)（C）
- [openFDA 510(k) K262744 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K262744%22&limit=1)（C）
- [openFDA UDI 查询 GenesisX RMN](https://api.fda.gov/device/udi.json?search=GenesisX+RMN)（C）
- [openFDA 召回查询层（K262744）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K262744%22&limit=5)（C）
- [openFDA MAUDE查询层（K262744）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K262744%22&limit=3)（C）

## 未知与边界
- 文本未提供具体性能测试项目、测试方法或量化结果。
- 文本未提供临床研究数据。
- 文本未列出器械的具体物理规格、尺寸或磁场参数。
- 文本未提供限位装置的具体设计细节或材料信息。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
