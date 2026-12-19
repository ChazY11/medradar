# MY-RADAR 生产 `/daily` 只读验证（2026-12-20）

> 验证方式：对生产公开页面 `https://medradar.icu/daily/2026-12-19` 做只读 HTTP 请求与 Chrome headless 渲染；未登录、未写入任何偏好、未修改生产数据。时间：2026-12-20 Asia/Shanghai。

## 1. 页面与 payload

- HTTP 状态：**200**
- 页面内嵌 payload：schema `medradar.myradar.data.v1`
- 企业（companies）：**128**
  - curated 109（即 001A 当前 canonical 企业主表：109 家中含 `edwards`、`fresenius` 两个 001B legacy ID）
  - daily 19（当日公司名/DUNS 动态实体，包含大学、医院、研究机构等；例如 Technion、Yale University、Brainlab SE、PATHWAY、Endospan 等）
- 技术域（domains）：**19**（11 个原有 + 8 个第 28 轮扩展）
- 事件类型（event_types）：**31**（001A canonical 事件 ID）
- 模板（templates）：**20**
- 当日 items：**50**（页面口径：当日采集 51 条，1 条无正文 8-K 折叠，50 条可筛选）；页面统计展示 51/50 的差异说明
- 企业核对：001A 109 家 canonical ID 全部出现在生产 curated 企业目录中；生产使用 legacy ID `edwards`、`fresenius` 对应 001A 的 `edwards_lifesciences`、`fresenius_medical_care`（兼容层已处理）

## 2. 浏览器渲染验证

使用 Chrome headless 打开生产页面并导出渲染后 DOM：

- `#my-radar-root` 存在且已初始化（`data-mode="all"`）
- 视图标签：`我的情报` / `全部情报` / `雷达发现`
- 设置入口：`我的关注 / 重要性设置`（`#mr-open`）
- 首屏引导横幅：设置关注企业和技术，偏好仅保存在当前浏览器
- 统计区域：`今日行业情报 51 条（本页可筛 50 条）`
- 快捷筛选按钮：企业 / 产品型号 / 技术方向 / 事件类型 等
- 页面脚本与数据均存在，DOM 初始化成功；未见可见的错误横幅（`.mr-error` 只存在于脚本错误模板中，未作为可见节点渲染）

## 3. 验证边界

- 本次为只读首屏验证；未执行完整交互流程（登录、浏览器 localStorage 持久化写入、跨刷新恢复、移动端触摸交互），也未做跨浏览器/跨设备验证。
- 生产 128 家包含 19 家当日动态实体，不代表 001A 企业主表扩到了 128 家 canonical；curated 仍为 109 家。
- 生产页面当前部署内容可能包含工程侧后续提交；本次只记录抓取时状态。
- 未写生产数据库，未改生产站点，未触发任何生产配置或偏好写入。

## 4. 复现命令

```bash
python - <<'PY'
import re, json, urllib.request
h = urllib.request.urlopen('https://medradar.icu/daily/2026-12-19').read().decode('utf-8')
m = re.search(r'<script type="application/json" id="my-radar-data">(.*?)</script>', h, re.S)
d = json.loads(m.group(1))
print(d['schema'], len(d['companies']), len(d['domains']), len(d['event_types']), len(d['templates']), len(d['items']))
PY
```

Chrome headless 渲染：

```bash
chrome --headless=new --disable-gpu --virtual-time-budget=12000 --dump-dom https://medradar.icu/daily/2026-12-19 > daily.html
```


## 5. CDP 交互 E2E（第 33 轮，2026-12-20）

使用 Chrome DevTools Protocol 在独立 D 盘临时 profile 中执行（只读服务器；仅浏览器本地 localStorage，测试后清除）：

1. 首次打开：`#my-radar-root` mode=all；50 条可筛；三标签可见；0 个可见错误。
2. 点击 `#mr-open`：设置面板 `我的雷达设置` 打开；渲染 120 个企业复选项（UI 只显示前 120 家）与 19 个技术域复选项；Philips、patient_monitoring 可选中。
3. 选择 Philips + patient_monitoring + 事件 `product_recall=必须关注`，点击“保存设置”：
   - localStorage `medradar.myradar.v1` 写入 `selected_company_ids:['philips']`、`selected_domains:['patient_monitoring']`、`priority_rules:{product_recall:'must'}`、`onboarded:true`；
   - 当前页切到 My 模式；当日该组合命中 0 条（诚实空结果）。
4. 刷新页面：localStorage 偏好完整保留；雷达发现显示 3 条；全部视图仍显示 50 条。
5. **发现 bug**：保存后 `default_view` 仍为 `all`，刷新后页面回到“全部”而非“我的情报”。根因：保存处理先调用 `savePrefs(prefs)`，随后才设置 `prefs.default_view='my'`。
6. 修复（`my_radar_assets.py`）：在 `savePrefs(prefs)` 之前设置 `prefs.default_view='my'`。新增静态回归断言；001B 测试 13 项通过。

> 修复代码已合并/待部署时以实际部署为准；本轮 E2E 是在修复前生产页面执行的证据。未写服务器数据库或用户账号偏好。


## 6. 部署后复测：default_view 修复生效（2026-12-20）

生产已部署 `prefs.default_view='my'` 写入顺序修复；复跑同一 CDP E2E：

- 线上脚本确认：`prefs.default_view='my';if(!savePrefs(prefs))`（修复顺序已生效）。
- 保存 Philips + patient_monitoring + product_recall=必须关注：localStorage 写入 `default_view:'my'`、`selected_company_ids:['philips']`、`selected_domains:['patient_monitoring']`、`priority_rules:{product_recall:'must'}`。
- 保存后当前页进入 `my` 模式；刷新页面后仍为 `my` 模式（修复前为 `all`），偏好完整保留。
- 当日组合命中 0 条（真实空结果）；雷达发现显示 3 条；全部视图 50 条；可见错误 0 个。
- 测试后已清除浏览器 localStorage；使用独立 D 盘临时 profile；未写服务器。
- 说明：验证时生产 curated 企业为 109；本轮随后把 `yuwell`（鱼跃医疗）同步进 001B 代码目录（110 家），需下次部署后在页面复核。

## 7. 最新生产状态（2026-12-20，产品家族 UI 部署后）

- 生产 `/daily/2026-12-19` HTTP 200；曾短暂 502，随后恢复；页面内嵌 payload schema `medradar.myradar.data.v1`。
- 企业：**162 家 = curated 154 + daily 8**（第 41 轮企业主表扩充已部署；鱼跃在 curated 中）；技术域 19、canonical 事件 31、模板 20、items 50。
- **产品家族 UI 已部署**：Chrome headless 渲染文本含 `产品码：` / `产品族：` / `产品族未细分`；Brainlab 条目的卡片实际显示 `产品码：HAW · 产品族：神经调控与神经外科`。
- 当日 16 个 item 带 product_codes；其中 1 个未解析产品家族（SDZ，显示“产品族未细分（仅产品码）”）；其余 15 个解析成功。
- `default_view` 持久化修复已在生产生效（第 6 节 CDP 复测）。
- 服务端 NMPA 分类修复（#1588）无法仅靠前端 HTML 直接确认；需后续抽样接口/页面数据或部署记录确认。
- 说明：本轮为只读 HTTP/Chrome headless 检查，未写生产数据；产品家族 UI 已消费我们第 38 轮加入的 `product_codes / product_family_ids / product_family_matches` 字段。

## 8. NMPA 服务端修复生产确认（2026-12-20）

- 通过历史日报 `/daily/2026-12-10` 的 My Radar payload 检查：
  - 阳普医疗（300030）：《关于全资子公司医疗器械产品完成延续注册的公告》→ `event_type=regulatory_change_other`（tags: regulatory_change_other, financial_report）
  - 九强生物 / 凯普生物 / 透景生命 / 普门科技：“取得医疗器械注册证书/注册证” → `event_type=regulatory_clearance_other`
  - 说明服务端 #1588 的 NMPA 获批 vs 变更/延续分类修复已部署生效。
- 该历史页面企业 165 家 = curated 154 + daily 11；与最新生产 curated 154 一致。`
- 注：普门科技取得注册证条目还带有 `acquisition`、`financial_report` 辅助 tags（推测来自摘要中的其他措辞），但主事件类型正确为 `regulatory_clearance_other`；辅助 tags 的宽严可后续再收紧。
- 本轮仍为只读 HTTP 检查，未写生产数据。
