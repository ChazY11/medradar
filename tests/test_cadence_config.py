"""第 199 轮：节奏写进配置，并且能**预览**（不推进计数）。

配置 `deploy/intel/cadence.toml` 只放数字，判定仍在 `cadence.py`：

    cninfo_companies : 3    （第 194 轮实测：60 天窗口里公司名单几乎无净增）
    uspto_patents    : 24   （第 198 轮实测：91 天没有新数据）
    nih_grants       : 24   （83 天）
    news_mdo         : 已删除（原 12；RSS 三路若降频会直接抬高发现延迟）

`hkex / cninfo / sec_edgar` **不降频**——它们每周都有新增，降频会直接抬高发现延迟，
而延迟是这个产品唯一的目标函数。

预览必须不推进计数，否则"看一眼"就把节奏打乱。
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import medradar.intelligence.events.cadence as cadence

ROOT = Path(__file__).resolve().parents[1]


def read_config() -> dict:
    """与 tools/ops/source_cadence.py 同一套极简解析：`name = int` + # 注释。"""
    config = {}
    text = (ROOT / "deploy" / "intel" / "cadence.toml").read_text(encoding="utf-8")
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        config[key.strip()] = int(value.strip())
    return config


def test_peek_does_not_advance_the_counter():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "cadence.json"
        first, _ = cadence.peek("x", every=3, path=path)
        cadence.peek("x", every=3, path=path)
        cadence.peek("x", every=3, path=path)
        state = cadence.load(path)
        # 三次 peek 之后仍然没有状态；推进一次才是第 1 轮
        _, note = cadence.should_run("x", every=3, path=path)
    assert first is False
    assert state == {}, f"peek 不能写状态：{state}"
    assert "第 1 轮" in note


def test_the_config_names_only_sources_whose_rate_was_measured():
    config = read_config()
    measured = {"cninfo_companies", "uspto_patents", "nih_grants"}
    named = set(config)
    assert named == measured, f"配置里的源必须都有实测依据，多了：{named - measured}"
    for name, every in config.items():
        assert isinstance(every, int) and every >= 1, f"{name} 的节奏必须是正整数"


def test_the_sources_that_still_produce_are_not_slowed_down():
    """hkex / cninfo 检索 / sec_edgar 每周都有新增——降频会直接抬高发现延迟，不能进配置。"""
    config = read_config()
    for fast in ("hkex_news", "cninfo", "sec_edgar", "openfda"):
        assert fast not in config, f"{fast} 不该降频"
