"""第 205 轮：快照必须记录「抓取时数据长什么样」，否则差异无法解释。

第 204 轮实测：部署后用 20 分钟前的快照对比，得到「3 页不同」——不是回归，而是这 20 分钟里
扫描链插入了新事件。**没有数据指纹，"0 页不同" 与 "N 页不同" 都无法解释**：你分不清是代码改了
还是数据长了。护栏一旦会误报，就会被当成噪声忽略掉，等于没有。
"""
from pathlib import Path
import importlib.util
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def _module():
    spec = importlib.util.spec_from_file_location("page_snapshot", ROOT / "tools" / "ops" / "page_snapshot.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_missing_database_yields_an_explicit_unknown():
    module = _module()
    fingerprint = module.data_fingerprint(str(Path(tempfile.gettempdir()) / "definitely-not-here.db"))
    assert fingerprint == {"events": -1, "newest_detected": ""}, "读不到时要给 -1，而不是假装 0"


def test_the_snapshot_records_its_data_state():
    module = _module()
    assert "db" in module.collect.__code__.co_varnames, "collect 必须能接收 db"
    text = (ROOT / "tools" / "ops" / "page_snapshot.py").read_text(encoding="utf-8")
    assert "数据在这段时间变了" in text, "对比时必须能解释「差异属预期」"
    assert "__data__" in text, "指纹要随快照一起存"


def test_the_fingerprint_survives_a_write_and_read_round_trip():
    """第 206 轮：指纹写进文件必须读得回来。

    第 205 轮存了但读不回来——`read_markdown` 的返回把 `__` 开头的键过滤掉了，
    「存了等于没存」。这条测试钉住往返：写 → 读 → 指纹仍在，且页面集合不受影响。
    """
    from pathlib import Path
    import tempfile

    module = _module()
    shots = {
        "/": {"status": 200, "bytes": 10, "chars": 9, "sha256": "abc", "text": "hello"},
        "__data__": {"fingerprint": {"events": 1362, "newest_detected": "2026-12-09T12:00:00Z"}},
    }
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "snap.md"
        module.write_markdown(shots, path)
        text = path.read_text(encoding="utf-8")
        back = module.read_markdown(path)
    assert "data-events=1362" in text, "指纹必须写进文件"
    assert back["__data__"]["fingerprint"]["events"] == 1362, "读回来必须是同一个数"
    assert [key for key in back if not key.startswith("__")] == ["/"], "页面集合不受内部键影响"
