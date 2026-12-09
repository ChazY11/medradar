"""第 196 轮：按节奏跑——先把判定做成可观测的模块，验证过再接进扫描车道。

第 195 轮的教训：我直接把它塞进 `collect()`，连中两个运行期错误（`NameError: Path`、局部名 `seen`
撞上 `take` 闭包里的 `seen`），四轮实测数字自相矛盾（4.2 / 13.5 / 7.8 / 11.3 s），**那一版没有进 main**。

这一轮先做独立模块（\`medradar/intelligence/events/cadence.py\`），在服务器上单跑验证：
7 次检查得到 skip, skip, run, skip, skip, run, skip。接进车道后四轮实测：

    第 1 轮 3060 ms · 跳过
    第 2 轮 2119 ms · 跳过
    第 3 轮 8910 ms · **跑**
    第 4 轮 4506 ms · 跳过
    事件数 60 / 61 / 61 / 60 —— 与第 194 轮的测量一致（这个窗口公司名单几乎没有净增）
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import medradar.intelligence.events.cadence as cadence


def test_every_three_means_third_sixth_ninth():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "cadence.json"
        decisions = [cadence.should_run("x", every=3, path=path)[0] for _ in range(7)]
    assert decisions == [False, False, True, False, False, True, False]


def test_the_counter_persists_and_is_visible():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "cadence.json"
        cadence.should_run("cninfo_companies", every=3, path=path)
        cadence.should_run("cninfo_companies", every=3, path=path)
        state = cadence.load(path)
    assert state["cninfo_companies"]["round"] == 2
    assert state["cninfo_companies"]["last_decision"] == "skip"


def test_every_one_never_skips_and_says_so():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "cadence.json"
        run, note = cadence.should_run("always", every=1, path=path)
    assert run is True
    assert "每轮都跑" in note


def test_a_skip_is_never_silent():
    """跳过必须有一句话说明——静默跳过等于偷偷少采。"""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "cadence.json"
        run, note = cadence.should_run("x", every=3, path=path)
    assert run is False
    assert "跳过" in note and "第 1 轮" in note


def test_the_module_imports_nothing_from_this_repository():
    """它会被多条车道复用，必须只用标准库，否则依赖图会连回去。"""
    text = (Path(__file__).resolve().parents[1] / "medradar" / "intelligence" / "events"
            / "cadence.py").read_text(encoding="utf-8")
    internal = [line for line in text.splitlines()
                if line.startswith(("import ", "from ")) and "medradar" in line]
    assert not internal, f"不得有仓库内导入：{internal}"
