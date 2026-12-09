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
            if not re.search(rf"\b{name}\(", text):
                continue
            if re.search(import_pattern, text):
                continue
            try:
                ast.parse(text)
            except SyntaxError:
                continue  # 语法坏掉的文件由别的测试负责
            offenders.append(f"{path.relative_to(ROOT)} 用了 {name} 但没导入")
    assert not offenders, "；".join(offenders)
