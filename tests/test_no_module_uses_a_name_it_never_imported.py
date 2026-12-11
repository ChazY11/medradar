"""第 195 轮：一个模块用了 `Path` 却没导入它——这是我第三次犯同一个错。

三次记录：

| 轮次 | 文件 | 症状 |
|---|---|---|
| 193 | rss_media.py | `NameError: Path`，异常被 per-feed 的 except 吞掉，**读到了一个假的 119 ms** |
| 195 | cninfo.py | `NameError: Path`，扫描器直接崩 |
| 更早 | 多个 | 同类 |

共同点：`ast.parse` 通过（语法对），只有**实跑**才炸。这条测试把「用了但没导入」变成静态检查，
覆盖全仓——不指望下一次靠记性。
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: 只检查这类"一眼能判"的模块级名字。不做通用未定义名分析（那需要完整符号解析，误报率高）。
#: 判据是「文件里**任何位置**（含函数内）导入过这个名字」。函数内推迟导入是常见且正确的写法
#: （`from concurrent.futures import ThreadPoolExecutor` 写在 collect 里就是为了不在模块加载时付线程池的钱），
#: 所以不能只看模块级。
GUARDED = {
    "Path": r"from pathlib import Path\b|import pathlib\b",
    "pickle": r"import pickle\b",
    "ThreadPoolExecutor": r"import .*ThreadPoolExecutor",
    # 第 217 轮补：`os` 是第五个被漏掉的名字（source_registry 里用 os.environ 却没导入）。
    # 只查「用到就一定要导入」的那几个——不追求通用未定义名分析（误报率高）。
    "os": r"^import os\b|^import os,",
    "json": r"^import json\b|import json,",
    "statistics": r"^import statistics\b|from statistics import",
}


def _python_files() -> list[Path]:
    files: list[Path] = []
    for prefix in ("medradar", "tools"):
        files.extend(p for p in (ROOT / prefix).rglob("*.py") if ".git" not in p.parts)
    return files


def test_no_module_uses_path_without_importing_it():
    offenders: list[str] = []
    for path in _python_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        for name, import_pattern in GUARDED.items():
            # 只认**裸名字**调用：`snapshot.statistics(...)` 是对象方法，不是模块
            # （第 217 轮实测：memory_probe.py 就这么被误报）。
            #
            # 定义一个同名函数不是「使用」：`def statistics(` 里也含 `statistics(`。
            # 第 739 轮实测：research_tasks.py 定义了 `def statistics(...)` 作为自己的公开函数，
            # 于是这一条在每个 Python 版本上都报「用了 statistics 但没导入」——CI 三个 job 全红。
            # 判据补上 `def ` 前缀，而不是要求业务代码为了测试改函数名。
            if not re.search(rf"(?<![.\w])(?<!def ){name}\(", text):
                continue
            # 必须带 re.M：`^import json` 只在文件首行匹配，否则每个文件都会误报
            # （第 217 轮实测：admin.py 与 memory_probe.py 明明导入了，却被告发）。
            if re.search(import_pattern, text, re.M):
                continue
            try:
                ast.parse(text)
            except SyntaxError:
                continue  # 语法坏掉的文件由别的测试负责
            offenders.append(f"{path.relative_to(ROOT)} 用了 {name} 但没导入")
    assert not offenders, "；".join(offenders)


def test_defining_a_function_is_not_using_the_module_of_the_same_name():
    """The predicate above, on the smallest example - so this false positive cannot come back."""
    import re as _re

    text = "def statistics(rows):\n    return len(rows)\n"
    assert not _re.search(r"(?<![.\w])(?<!def )statistics\(", text), "a definition must not count as a use"
    assert _re.search(r"(?<![.\w])(?<!def )statistics\(", "x = statistics(rows)"), "a real call must still count"
