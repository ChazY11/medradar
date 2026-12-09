"""第 180 轮：两套词表各自半盲，加起来等于九成数据看不见。

实测（`tc`，2026-12-09）

    observation_status   ACTIVE 66,636 · active 799 · removed 399
    processing_state     AI_PENDING 53,684 · PUBLISHED 12,973 · RAW 379 · processed 799

老流水线写大写与 `PUBLISHED`；我这两轮新写的扫描器写 `active` 与 `processed`。
而 `medradar/radar/engine.py` 对外只查：

    processing_state='PUBLISHED' AND observation_status='ACTIVE'

于是 cninfo（61）、mhra（11）、health_canada（3）、mpo/odt（20）、patents（400）这些观测
**进库了、事件也进库了，产品面上看不到**。反过来，任何按小写过滤的查询又看不见老的 66,636 行。

这两条测试钉的是根因：**写状态必须用仓库常量，不能写字面量**。字面量一旦与常量的拼写或大小写不同，
既不报错也不告警，只是安静地让一整个源从产品面上消失。
"""

from pathlib import Path

SCANNERS = (
    "scan_cninfo.py",
    "scan_mhra.py",
    "scan_health_canada.py",
    "scan_patents.py",
    "scan_procurement.py",
    "scan_rss_media.py",
)


def test_scanners_write_the_repository_constants_not_literals():
    root = Path(__file__).resolve().parents[1]
    for name in SCANNERS:
        text = (root / "tools" / "ops" / name).read_text(encoding="utf-8")
        code = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
        joined = "\n".join(code)
        assert "'active'" not in joined, f"{name} 不得写小写 active（引擎只认 ACTIVE）"
        assert "'processed'" not in joined, f"{name} 不得写 processed（引擎只认 PROCESSING_STATES）"
        assert "PROC_PUBLISHED" in joined, f"{name} 要用仓库常量 PROC_PUBLISHED"
        assert "'ACTIVE'" in joined or "STATUS_ACTIVE" in joined, f"{name} 要写 ACTIVE"


def test_the_two_normalisers_exist_and_know_the_illegal_values():
    root = Path(__file__).resolve().parents[1] / "tools" / "ops"
    status = (root / "normalise_observation_status.py").read_text(encoding="utf-8")
    state = (root / "normalise_observation_state.py").read_text(encoding="utf-8")

    assert "ACTIVE" in status and "--apply" in status, "状态归一要能 dry 后 apply"
    # 处理态归一是拿仓库的合法集合去判非法值，而不是硬编码一张表
    assert "PROCESSING_STATES" in state
    assert "PROC_PUBLISHED" in state
    assert '"processed"' in state, "要把 processed 这个非法值映射掉"
