# MY-RADAR-001B · 推荐原因点击：正确设置分区 + 面板精确定位

- 原行为：点击推荐原因仅按粗正则选分区，且设置模式一次渲染全部分区；打开后没有稳定的分区定位；产品族/产品原因落入关键词区、岗位模板原因落入技术区、企业原因因文本仅“你关注了XXX。”落入默认技术区。
- 新行为：`reasonSection(text)` 明确映射：
  - 岗位模板/模板建议 → events（模板与重要性）
  - 产品族 / 你关注了产品 / 本次筛选产品 → products（含产品族 checkbox）
  - 技术方向（含 001A）/ 领域 / 关键词 / 型号 → domains（技术方向与关键词区）
  - 事件 / 重要 → events
  - 企业 / 筛选 / 以「你关注了」开头且非产品/技术/关键词/模板 → companies
  - 其余默认 domains。
- openPanel(settings, section) 渲染完成后，60ms 计算目标分区相对 `#mr-panel-body` 视口的 rect 差值并直接设置 `body.scrollTop`（不用依赖不稳定的 scrollIntoView），确保分区滚到面板顶部；聚焦关闭按钮与焦点逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **40 passed**（新增 reasonSection、openPanel(reasonSection)、分区映射与滚动 token 测试）。
  - Chrome CDP 专项 **2/2 通过**：
    - 点击产品族原因 → 设置面板打开，`#mr-sec-products` 在面板视口内且设置面板保持可见；
    - 点击企业原因 → 面板 `scrollTop` 从 0 滚到约 **4688**，`#mr-sec-companies` 在面板视口内可见；无横向溢出。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
