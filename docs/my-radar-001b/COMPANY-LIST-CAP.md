# MY-RADAR-001B · 企业关注列表显示全部目录（上限 120→200 + 超限提示）

- 背景：`companyRowsHtml()` 固定 `shown.slice(0,120)` 渲染企业列表；本地目录 `DATA.companies` 共 **129** 家，导致无搜索时后 9 家不显示且无任何提示，只能靠搜索才能发现/勾选。
- 改进：
  - 渲染上限提高到 200（`shown.slice(0,200)`）；
  - 若匹配数量 >200，在列表末尾显示 `<p class="mr-hint" id="mr-co-limit">匹配较多，仅显示前 200 家；请继续输入缩小范围。</p>`；
  - 搜索/领域过滤/最近企业排序/选择状态逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **112 passed**（新增 `test_company_list_limit_raised_to_200_with_hint`）。
  - Chrome CDP 企业列表专项 **2/2 通过**（本地目录 129 家）：
    - 打开设置后 `input[data-co]` 数量 = 129 = DATA.companies.length（全部渲染）；无 `#mr-co-limit` 提示；
    - 最后一家（duns:088013219）滚动到可见、focus+click 后 checked=true，重渲染后 `input[data-co=duns:088013219]` 仍存在且 checked=true、焦点保持。
  - 回归：每日 29/29、focus 3/3、面板焦点 keys 4/4、上限 UI 4/4 通过。
  - 说明：测试脚本首次因断言写成 `a.companies===a.inputs.length`（inputs 为数字）误报，已修正为 `a.companies===a.inputs`。
  - 生产部署待 ROLE03。
