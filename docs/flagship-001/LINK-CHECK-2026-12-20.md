# 来源链接健康检查（2026-12-20，优先三款）

范围：Voluson Signature 20、IntelliVue MX850、Evita V800 主档 sources 的全部 URL；只读 GET，跟随重定向，超时 8 秒，单一快照。

## 结果摘要

- **IntelliVue MX850**：9/9 来源 URL 返回 HTTP 200。
- **Voluson Signature 20**：G06/G07/G08/G09 HTTP 200；G05 HTTP 404（openFDA 精确品牌零匹配的正常响应，不是失效链接）；G01/G02 fetch TypeError、G03 TypeError、G04 超时（网络/受限，不能据此判定链接失效；G01/G02 API 此前轮次成功返回数据）。
- **Evita V800**：V01/V02/V05/V06/V07/V11/V12 HTTP 200；**V04 HTTP 404（官方中文 IFU 当前链接失效）**；V03 fetch TypeError、V08/V10 超时/网络错误（非失效证明；V08 此前已下载镜像）；V09 HTTP 403。

## 解释规则

- openFDA 查询无匹配时返回 HTTP 404（如 Voluson G05）；这是阴性结果，不是 URL 失效。
- HTTP 403/超时/TypeError 只说明本次请求被阻止/网络失败；不等于链接永久失效，已在主档 note 中保留原限制说明。
- 唯一本次确认的 404 死链是 Evita V04 官方中文 IFU；其内容仍只作为搜索索引片段证据（C 级），未作为完整原文证据。
- 本检查只做 HTTP 可达性，不判断内容真实性、页面版本或 PDF 完整性。

## 主档备注更新

- Voluson G01/G02/G05/G08 note 增加探测器观察与解释；未删除/改动任何 URL。
- Evita V03/V04/V05/V08/V09/V10 note 增加探测状态；V04 明确 2026-12-20 HTTP 404；V05 200。
- IntelliVue 全部 200，无需改动。


## 其余七款来源探测（2026-12-20，同方法）

- **Micra AV2**：17/17 HTTP 200。
- **TriClip G4**：T01–T08 等 8 条 HTTP 200；T09–T12（PubMed）HTTP 203（可达，非死链）。
- **EVOQUE**：9/9 HTTP 200。
- **Hugo RAS**：9 条 200；U04 openFDA 召回查询 HTTP 404（零匹配正常响应，不证明无召回）；U06 Medtronic 新闻页 403（防抓取）；U07 PubMed 203（可达）。
- **HARMONIC 1100**：5 条 200；H03 J&J 产品页 403（防抓取）；H04 越南 MOH 镜像 TypeError（受限/网络，既有 403 记录）；H07 openFDA 召回查询 404（零匹配，不证明无召回）。
- **Masimo Root**：6 条 200；R04 openFDA 召回查询 404（零匹配，不证明无召回）；R06 Masimo 产品页 403（防抓取）。
- **FARAWAVE-01**：22 条 200；S02 AccessGUDID 202；S09/S23 PubMed 203；S25 OUP 403（防抓取）；S10/S29 Google Patents 超时（AbortError，网络/反爬，不判定死链）；S12 为 internal:/// 内部数据引用（非网页链接，预计 non-HTTP）。
- 解释：本检查只确认 HTTP 可达性；404 需区分 openFDA 零匹配与真实死链；403/超时/TypeError/203 均不直接判为失效。

## 主档备注更新（其余七款）

- Hugo U04、HARMONIC H07、Masimo Root R04：注明 openFDA 404 为零匹配、非死链/非无召回证明。
- FARAWAVE S12：注明为内部数据引用，非外部链接。
- 其余 200/203/403/超时来源未改动 URL 或证据等级。

## 第 92 轮手册获取尝试（2026-12-20）

- Voluson Signature 18/20 Instructions For Use（IMDA Vietnam 镜像，带 `?version=1.0&fileId=52376208`）：curl GET 返回 **HTTP 403**（153 字节错误页），未取得完整 PDF。
- IntelliVue MX850/750 手册公开副本（丹麦 Region Syddanmark 医院域名）：连接超时（curl 28，无法建立 443 连接）。
- 结论：均不能作为已取得全文来源；未新增 source/source_id，Voluson 完整 IFU 与 IntelliVue 产品手册缺口仍保持开放。403/超时不等于链接永久失效，但本轮不纳入证据。
- 未下载/未写入任何新 PDF；不改变既有证据等级与边界。

## 第 93 轮 PMDA IntelliVue 附件获取尝试（2026-12-20）

- URL：`https://www.pmda.go.jp/PmdaSearch/kikiDetail/ResultDataSetPDF/670277_30200BZX00248000_A_01_01`。
- curl 返回 HTTP 200，但 `content_type=text/html; charset=UTF-8`，文件 4,958 字节，页面标题「エラー | 独立行政法人 医薬品医療機器総合機構」；不是 PDF。
- 结论：未取得 PMDA 附件原文，不作为新来源；IntelliVue MX850 产品手册/PMDA 附件缺口保持开放；未新增 source/source_id。
