"""第 185 轮：把一个工具的墙钟拆成「启动 / 导入 / 干活」三段，再只改得动的那段。

实测（tc，2026-12-09）

    python -c pass                          42 ms      ← 解释器地板，改不了
    import medradar.intelligence.events.store  92 ms   ← latency_report 只为两个常量也照拖
    latency_report 总墙钟               145–180 ms
    工具真正干活                            8 ms      ← 取 1347 行事件 7.5 ms + 遍历 0.4 ms

结论：**「126 ms」里九成以上不是算法。** 先让不干活的依赖别被导入：

    import window（判据模块，零依赖）     37–39 ms（其中绝大部分是解释器地板）
    latency_report 修后                 83–89 ms   ← 约 1.9 倍

**为什么不是 100 倍**：地板 42 ms + sqlite 打开 + 8 ms 干活 ≈ 60 ms，再怎么优化也下不去。
「100 倍」只存在于**干活那一段**（8 ms 可再降到亚毫秒），而不是墙钟——
这条边界必须写在数字旁边，否则下一轮就有人拿墙钟去追一个不存在的倍数。
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_phase_rule_lives_without_the_event_stack():
    """判据只有「48 小时 + 一个纯函数」，不该为它导入数据库层与 HTTP 栈。"""
    window = (ROOT / "medradar" / "intelligence" / "events" / "window.py").read_text(encoding="utf-8")

    assert "LIVE_WINDOW_HOURS = 48" in window
    assert "def phase_of_hours(" in window
    # 约束：这个模块不 import 任何仓库内部模块，否则依赖图会连回去
    code = [line for line in window.splitlines()
            if line.startswith(("import ", "from ")) and not line.startswith("from __future__")]
    assert not code, f"window.py 不得有仓库内导入：{code}"


def test_the_old_path_still_works_for_callers():
    """`store` 仍然再导出这两个名字——既有调用方一行都不用改。"""
    import sys

    sys.path.insert(0, str(ROOT))
    from medradar.intelligence.events import store, window

    assert store.LIVE_WINDOW_HOURS == window.LIVE_WINDOW_HOURS == 48
    assert store.phase_of_hours(48.1) == "backfill"
    assert store.phase_of_hours(47.9) == "live"


def test_the_report_does_not_import_the_event_stack():
    """报告工具只为两个常量导入 `store`（92 ms），改成从判据模块取。"""
    report = (ROOT / "tools" / "ops" / "latency_report.py").read_text(encoding="utf-8")

    assert "from medradar.intelligence.events.window import" in report
    # `EventStore` 只在 `--fix-phases` 时才需要，按需导入是对的；**顶层导入**不得拉事件栈。
    top_level = [line for line in report.splitlines()
                 if line.startswith(("import ", "from ")) and "events.store" in line]
    assert not top_level, f"顶层不得导入 events.store：{top_level}"
    assert "    from medradar.intelligence.events.store import EventStore" in report, "按需导入应当保留"
