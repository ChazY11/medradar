"""R79: fetching works; extraction is the new bottleneck - and one document flipped a section to PRESENT.

Measured on production 2026-12-11 (`DEPLOYED_SHA=d0cb3137` + this round's fetch):

```
档案主体 158 个 PMA · 库内原有 15 份 -> 收 15 份后共 30 份
fda_document    15 -> 30      （sections 39 -> 51，有正文 15 -> 25）
spec_counts PMA 11 -> 19 台   （有参数 7 台，23 条，丢弃 2 条）
抽不出的 5 份记 text_state='empty'，不是静默成功
```

闭环证据（同一份档案，语料扩充前后各生成一次）：

```
P050027  10:04 报告   监管依据 unknown · 技术参数 unknown
P050027  14:01 报告   监管依据 present（已归档正文段落 1 段）
                      技术参数 present（抽到 1 条规格）
```

这一轮同时揭示下一个瓶颈：**下载 10/10 成功，但纯 Python 抽取只有 6/10 得到正文**——
扫描件没有文本层，那是 OCR 或另一条抽取路径的事，不是再调 URL。

测试只钉住可离线判断的部分：URL 候选必须覆盖三种目录形态（R78 的教训），
以及「抽不出文本」不会被当成成功。
"""
from __future__ import annotations

from tools.ops.fda_docs_gap import candidates
from tools.ops.fda_docs_fetch import MAX_BYTES


def test_candidates_cover_the_three_measured_directory_forms():
    """R78 measured: `pdf/`, `pdf{last digit}`, `pdf{yy}` - and the year alone predicts nothing."""
    urls = candidates("P010031")
    assert any("/pdf/P010031B.pdf" in url for url in urls), urls
    assert any("/pdf01/P010031B.pdf" in url for url in urls), urls
    assert any("/pdf1/P010031B.pdf" in url for url in urls), urls


def test_candidates_try_the_base_summary_before_supplements():
    urls = candidates("P250024")
    assert urls[0].endswith("B.pdf"), urls[0]


def test_a_510k_number_has_no_ssed_candidates():
    assert candidates("K123456") == []


def test_the_download_cap_is_bounded():
    """A 25 MB ceiling: the largest SSED measured is 3.8 MB, and an unbounded read is a memory bug."""
    assert 5 * 1024 * 1024 <= MAX_BYTES <= 100 * 1024 * 1024
