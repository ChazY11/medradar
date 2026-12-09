"""第 186 轮：`data_pipeline/__init__` 的三行急切导入，让打开一本账要 188 ms。

实测（tc，2026-12-09）

    import medradar.data_pipeline.lock            154 ms → 10 ms     （15×）
    import medradar.data_pipeline                 163 ms →  0 ms
    import medradar.intelligence.events.store      92 ms →  4 ms     （23×）
    import medradar.radar.ledger                  188 ms → 66 ms     （2.8×）

原因：`__init__.py` 里 `from .pipeline import Pipeline` 把 `.pipeline` → `collector` → `openfda`
→ `urllib.request` 整条采集栈拖进来，**只为在没有写锁的工具里也不得不付这笔钱**。

同一轮核对了调用面：全仓没有任何地方写 `from medradar.data_pipeline import <名字>`，
所以那六个导出在导入时纯属开销。改成 PEP 562 惰性解析——名字照旧可用，取用时才导入。
"""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def test_importing_the_package_does_not_pull_the_collection_stack():
    """导入包本身不得拉起 urllib —— 那是采集栈的标志。"""
    script = (
        "import sys\n"
        "import medradar.data_pipeline\n"
        "heavy = [m for m in ('urllib.request', 'http.client', 'medradar.data_pipeline.openfda')\n"
        "         if m in sys.modules]\n"
        "print(','.join(heavy))\n"
    )
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                            timeout=120, cwd=str(ROOT))
    assert result.returncode == 0, result.stderr[-400:]
    assert result.stdout.strip() == "", f"导入包时被拉进来了：{result.stdout.strip()}"


def test_the_public_names_still_resolve():
    """惰性不等于改名：六个导出必须照旧可用，未知属性必须报 AttributeError。"""
    sys.path.insert(0, str(ROOT))
    import medradar.data_pipeline as package

    assert package.PIPELINE_VERSION
    assert package.Pipeline.__name__ == "Pipeline"
    from medradar.data_pipeline import Settings

    assert Settings.__name__ == "Settings"
    try:
        package.definitely_not_a_name
    except AttributeError:
        pass
    else:  # pragma: no cover - 只有在实现坏掉时才走到
        raise AssertionError("未知属性必须报 AttributeError")


def test_every_export_is_registered_for_lazy_loading():
    """`__all__` 与惰性表必须一致——否则新增导出悄悄变成 AttributeError。"""
    sys.path.insert(0, str(ROOT))
    from medradar.data_pipeline import _LAZY, __all__ as exported

    assert set(exported) == set(_LAZY), f"差异：{set(exported) ^ set(_LAZY)}"
