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

