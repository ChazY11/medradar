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

