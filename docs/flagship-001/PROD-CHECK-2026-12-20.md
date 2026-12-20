# FLAGSHIP-002 生产旗舰中心只读检查（2026-12-20）

## 检查对象

- https://medradar.icu/flagship（HTTP 200）
- /flagship/farawave-31mm
- 尝试 /flagship/voluson-signature-20、/flagship/intellivue-mx850、/flagship/evita-v800（均 HTTP 404）

## 生产页面当前状态

- 仅 **FARAWAVE 1.0 31 mm** 为“旗舰完整档案”，链接到 /flagship/farawave-31mm；页面显示来源 29 条、研究维度 18/18。
- 其余 9 款均显示“资料准备中 / 尚未发布公开产品页”。
- 生产页显示的是旧组合快照计数（与 2026-12-19 PORTFOLIO 旧值一致）：
  - Micra AV2：来源 15 · 维度 3/18
  - TriClip G4：来源 6 · 维度 4/18
  - EVOQUE：来源 7 · 维度 5/18
  - Voluson Signature 20：来源 6 · 维度 4/18
  - IntelliVue MX850：来源 5 · 维度 4/18
  - Evita V800：来源 8 · 维度 4/18
  - Hugo RAS：来源 9 · 维度 2/18
  - HARMONIC 1100：来源 7 · 维度 1/18
  - Masimo Root：来源 4 · 维度 3/18
- 与最新 main 主档计数（17/12/9/9/9/12/12/8/8）不一致；说明本轮 PORTFOLIO 刷新尚未部署到生产。

## 结论与 ROLE03 交接

1. 当前公开面仍只有 FARAWAVE；生产 9 款“资料准备中”状态与旧计数未变。
2. main 已合入刷新后的 PORTFOLIO/PORTFOLIO-INDEX/SCHEMA-AUDIT 与 9 份深读稿；ROLE03 部署/重建后，生产计数应更新为最新来源数（17/12/9/9/9/12/12/8/8），但页面是否展示深读稿/研究包内容仍由 ROLE03 的页面实现决定。
3. 9 款尚未有公开产品页，优先产品路由当前 404 属预期；不代表研究数据缺失（研究包、媒体索引、README、中英文稿、深读稿均在 main）。
4. 发布前仍需 ROLE03 做最终内容/证据复核与页面验收；本检查仅只读 HTTP，不写生产数据。

## 边界

- 本检查只验证生产公开页面的可见文本与路由状态，不验证生产部署版本 SHA 或页面内部实现。
- 生产计数滞后不等于研究内容滞后；main 中证据门为 0 fail / 20 warn（结构类余留）。


## 第 81 轮复检（2026-12-20，部署后）

- `/flagship` HTTP 200；生产页面来源计数已更新为最新 main 值：
  - Micra AV2 17、TriClip G4 12、EVOQUE 9、Voluson 9、IntelliVue 9、Evita 12、Hugo 12、HARMONIC 8、Masimo Root 8（FARAWAVE 29 不变）。
- 此前“旧计数 15/6/7/6/5/8/9/7/4”已不再适用；说明 PORTFOLIO 刷新已部署到生产。
- 但公开可进入的完整产品页仍只有 `/flagship/farawave-31mm`：其余 9 款仍显示“资料准备中 / 尚未发布公开产品页”，来源数虽更新但未发布页面。
- 优先产品路由复检：/flagship/voluson-signature-20、/flagship/intellivue-mx850、/flagship/evita-v800 均为 404（预期，未发布）。
- 研究维度显示仍为旧机械列表值（Micra 3/18、TriClip 4/18、EVOQUE 5/18、Voluson 4/18、IntelliVue 4/18、Evita 4/18、Hugo 2/18、HARMONIC 1/18、Root 3/18）；与 PORTFOLIO 保留的 presence 列表一致。
- 结论：数据部署已同步来源计数；剩余为 ROLE03 的内容页面接入/发布决策；本轮仅只读验证，不写生产。

## 第 97 轮复检（2026-12-20）

- `/flagship` 仍仅暴露 `/flagship/farawave-31mm` 一个完整产品页；其余 9 款仍为“资料准备中 / 尚未发布公开产品页”。
- 9 个其他产品路由（voluson-signature-20、intellivue-mx850、evita-v800、micra-av2、triclip-g4、evoque、hugo-ras、harmonic-1100、masimo-root）均 HTTP 404。
- 生产来源计数保持最新 main 值（如 Micra 17、Voluson 9、Evita 12）；无新增公开内容。

## 第 96 轮复检（2026-12-20）

- `/flagship` HTTP 200；仍仅 `/flagship/farawave-31mm` 一个公开产品页；其余 9 款显示资料准备中。
- 9 个其他产品路由均 HTTP 404（未发布，状态与第 97/81 轮一致）。
- 未发现新发布页面；生产计数仍保持最新 main 值。

## 第 98 轮复检（2026-12-20）

- `/flagship` 仍仅链接 `/flagship/farawave-31mm`；其余 9 款显示资料准备中（Micra 来源 17 条等，计数为最新值）。
- 9 个其他产品路由均 HTTP 404。
- 未发现新发布/内容漂移；生产未改。
