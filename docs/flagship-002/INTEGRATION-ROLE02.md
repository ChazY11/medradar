# FLAGSHIP-002 · ROLE 02 生产数据接入说明（FARAWAVE 首批）

## 1. 问题根因（已实测）
- 生产当前部署 SHA 为 `7af90a34`，页面仍由旧 `device_view` 的 UDI/510(k) 索引生成，未读取 `docs/data/flagship/*.json`。
- 仓库 main 已存在旗舰结构化档案（FARAWAVE 29 来源、15 规格、P230030、Z-2278-2025、ADVENT、21 条 UDI 精确 MAUDE、专利/工程验证等），但 `medradar/radar/device_view.py` / `pages.py` / API 没有旗舰读取路径，因此 `/device?query=00191506043148` 仍显示 0 条批文/规格、855 条公司级试验等旧索引结果。
- 最新 main 已合并 #1462（`flagship_pages.py`：`/flagship`、`/flagship/farawave-31mm`）与 #1425（机器证据门禁）；本 PR 保留这些页面/钩子，并补齐：统一证据服务与只读 API、/device 上对未被重定向的查询（如 P230030、其他 9 款 UDI/品牌）的旗舰证据展示、产品 API `flagship_evidence`。
- 旧 PR #1418 为独立引擎分支，基于旧 main 且 dirty，不包含接入层；本 PR 不依赖 #1418。

## 2. 本 PR 交付（只读，不写 DB）
- 新服务 `medradar/radar/flagship_evidence.py`：
  - 读取 `docs/data/flagship/*.json`（自动定位 repo/app 目录，也可用 `MEDRADAR_FLAGSHIP_DIR` 覆盖）；
  - 统一身份解析：精确 UDI-DI > REF > device_page ref > PMA/510(k) 系统锚点 > 精确别名 > 部分名称；品牌多候选返回 `ambiguous`，不默认错误型号；`FARAWAVE NAV / 35mm / FARASTAR / FARADRIVE` 被显式排除；
  - 每条证据保留 `source_id / source_url / page_or_section / subject_id / match_method / evidence_grade / verification_status / scope / observed_at`；
  - 分开输出 FARAWAVE 四层 MAUDE 口径（UDI 精确 21、31MM 品牌串 862、宽口径 5665、any-UDI 28），不相加；系统级 PMA/ADVENT 明确标注适用范围。
- 接入点：
  - `DeviceTimeline.flagship` + `to_dict()`（雷达 API 自动返回旗舰证据）；
  - `/device` SSR：命中旗舰时在顶部显示“FLAGSHIP 深度研究证据”摘要+完整证据区块，替换旧的“0 条批文/0 条规格”一句话，隐藏旧问答/缺口并把旧 510(k)/UDI 段落标注为旧索引；品牌多候选页附旗舰候选卡片；
  - 雷达 API：`GET /api/radar/flagship?query=...`、`GET /api/radar/flagship/products`；`/api/radar/device?...` 含 `flagship`；`/device/view` 渲染旗舰区块；
  - 产品 API：`GET /api/devices/{id}` 自动附 `flagship_evidence`；`GET /api/flagship/resolve?query=...`、`GET /api/flagship/products`。
- 别名：服务内置 FARAWAVE 中英文别名与负向变体约束（DEFAULT_ALIASES；可用 MEDRADAR_FLAGSHIP_DIR 同目录 config 覆盖），不新增/修改数据文件、不修改库存。
- 测试：`tests/test_flagship_evidence.py`（Founder 全部查询、NAV/35mm 排除、provenance、MAUDE 口径、K 号、payload 解析）。

## 3. 已验证（本地）
- 查询 00191506043148 / M004PF41M401 / P230030 / FARAWAVE / FARAWAVE 31mm / FARAWAVE 1.0 / Boston Scientific FARAWAVE / 波士顿科学 脉冲电场消融导管 全部解析 FARAWAVE-01 31 mm；
- FARAWAVE NAV / FARAWAVE 35mm 返回 variant_excluded，不落入 31mm；
- FARAWAVE 证据计数：15 规格、6 组件、15 FDA 文档/9 PDF、3 台架/工程验证、2 临床试验、1 论文、2 候选专利、1 召回、4 MAUDE 口径、2 竞品、29 来源；
- 另外 9 款 JSON 均能加载/解析/渲染；K233692 等 K 号可解析；
- `pytest tests/test_flagship_evidence.py`：5 passed（本地自审；CI 待跑）。

## 4. ROLE03 最短集成路径
1. 合并本 PR（基于最新 main，无 DB/迁移变更）；
2. 按现有部署流程发布（确保发布包包含 `docs/data/flagship/` 与 `config/flagship/aliases.json`；生产 app 目录已有 docs/ 与 config/）；
3. 发布后验证：
   - main 上 `/device?query=00191506043148`（以及 M004PF41M401）会 303 重定向到 `/flagship/farawave-31mm`；检查 `curl -sL 'https://medradar.icu/device?query=00191506043148' | grep -E 'FARAWAVE|M004PF41M401|P230030|Z-2278-2025|862'` 以及 `curl -sI 'https://medradar.icu/device?query=00191506043148' | head`
   - 检查 `/device?query=P230030` 出现“FLAGSHIP 深度研究证据”区块；`/api/radar/flagship?query=00191506043148` 返回结构化 payload
   - `curl -s 'https://medradar.icu/api/radar/flagship?query=00191506043148' | python -m json.tool | head`
   - 检查 `/device?query=M004PF41M401`、`/device?query=FARAWAVE`、`/device?query=P230030`；
   - 原设备页旧 510(k) 索引行为保持不变（旗舰未命中时无新增区块）。
4. 回滚：回退本 PR / 恢复上一发布 SHA；无数据库写入，无数据迁移，无生产 DB 变更。

## 5. 真实局限（不隐藏）
- 本 PR 只做只读展示与 API 接入，未修改生产数据库，也未由 ROLE02 部署；
- 02–10 产品按各自 JSON 现有内容展示（部分款仅身份/召回/少量规格），不伪造完整 20 维；
- ROLE01 #1463 的 `research-package-v1.json` / media-index 尚未并入本服务读取层（下一步可保留原始研究包并映射到同一 payload）；
- 服务读取的是已提交 JSON（非实时外部采集）；增量更新通过更新 JSON + 部署生效；
- 本轮为 ROLE02 自审，独立评审/合并/发布由 ROLE03 执行。
