# MY-RADAR-001B · Toast 被新 Toast 替换时保持焦点

- 背景：toast 函数开头 `var old=document.querySelector('.mr-toast');if(old)old.remove();`；若用户焦点已在旧 toast 的「撤销」按钮上，而新操作触发另一条 toast（旧 toast 被移除），焦点丢失到 body。
- 改进：
  - 移除旧 toast 前记录 `_oldFocus = !!(old && old.contains(document.activeElement))`；
  - 创建新 toast 并绑定计时/焦点暂停监听后，若 `_oldFocus`：新 toast 有按钮（撤销）→ focus 新撤销按钮（focusin 自动暂停新 toast 计时）；否则 focus 当前选中 `#mr-tabs` tab；
  - toast 自动消失暂停计时、撤销点击、旧 toast 移除等既有逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **92 passed**（新增 `test_toast_replacement_preserves_focus`）。
  - Chrome CDP toast 替换焦点专项 **2/2 通过**：
    - 无筛选 My 模式（50 行）下忽略首行 → toast 撤销获焦（id=old-undo）；再忽略新的首行 → 旧撤销按钮已断开、新 toast 有撤销、activeElement=新撤销按钮、非 body；
    - 焦点保持在新撤销按钮时点击收藏 → 新 toast「已收藏本条」无按钮、activeElement=选中 my tab、非 body。
  - 回归：每日 29/29、toast 撤销焦点 2/2、toast 计时暂停 2/2 通过。
  - 生产部署待 ROLE03。
