"""可达性分析：产品代码里有多少行，是运行中的产品**根本走不到**的。

为什么这是"删一半"的正确问法
--------------------------
第 183 轮的普查推翻了我前两轮的假设：

* 「210 处 `<p class="small muted">` 是重复」→ **错**，只有 8 处是统一形态，其余含静态文本或跨行；
  同一个 CSS 类不等于重复逻辑。
* 「12 个 `body = f` 加三引号的分支各拼一遍外壳」→ **错**，外壳早已集中在唯一的 `layout()`（1 个 doctype、1 个 nav）。
  `pages.py` 的 13,325 行是 **192 个不同页面**，删掉就是删页面。

所以「删一半而保留全部功能」只能回答一个更尖锐的问题：
**从真实入口出发，哪些模块是走不到的？** 走不到 = 删了功能不变。

口径（保守 = 少判死）
--------------------
* 入口：web 服务（`medradar/radar/api.py`）、站点生成（`tools/site/build_site.py`）、
  夜间采集（`tools/daily_collect.py`）、扫描链用到的 `tools/ops/*`；
* 边：`import x` / `from x import …`，按模块名解析到仓库内文件；
* 动态导入（`importlib`、字符串模块名）**不展开**，因此它们的目标会被判成"走不到"——
  这就是保守的方向错了，所以输出里单独列出「被字符串提到」的模块，供人工复核。

用法：
    python tools/ops/reachability.py
    python tools/ops/reachability.py --json
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

#: 入口必须来自**线上真实的 ExecStart**，不是我的猜测。第 183 轮第一次跑就漏了 `python -m medradar`（`__main__.py` 884 行，
#: 里面用 importlib 分派子命令），于是 `stats_cmd`（827 行）等被误判成"走不到"——**一个数在对错的题目上**。
ENTRYPOINTS = (
    "medradar/__main__.py",          # systemd: python -m medradar radar watch / backup / project-pma
    "medradar/product/web.py",       # systemd: python -m medradar.product.web --port 8791
    "medradar/data_pipeline/__main__.py",
    "medradar/radar/api.py",
    "tools/site/build_site.py",
    "tools/daily_collect.py",
    "tools/entry_probe.py",
    "tools/selfcheck.py",
)

#: 扫描链与运维脚本：它们也是"真实功能"的入口（两小时扫描、部署、自检）。
ENTRY_GLOBS = ("tools/ops/*.py", "deploy/**/*.py")


def module_name(path: Path) -> str:
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def all_modules() -> dict[str, Path]:
    out: dict[str, Path] = {}
    for path in list((ROOT / "medradar").rglob("*.py")) + list((ROOT / "tools").rglob("*.py")):
        if ".git" in path.parts:
            continue
        out[module_name(path)] = path
    return out


def imports_of(path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return []
    found: list[str] = []
    package = module_name(path).rsplit(".", 1)[0] if not path.name == "__init__.py" else module_name(path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # 相对导入：按包的层级还原
                base = package.split(".")
                base = base[: len(base) - (node.level - 1)] if node.level > 1 else base
                prefix = ".".join(base)
                if node.module:
                    found.append(f"{prefix}.{node.module}")
                else:
                    found.extend(f"{prefix}.{alias.name}" for alias in node.names)
            elif node.module:
                found.extend([node.module] + [f"{node.module}.{alias.name}" for alias in node.names])
    return found


def resolve(name: str, modules: dict[str, Path]) -> list[str]:
    """把一个 import 名解析成仓库内的模块（可能映射到多个：包与子模块）。"""
    if name in modules:
        return [name]
    return [key for key in modules if key.startswith(name + ".") and key.count(".") == name.count(".") + 1]


def scripts_referenced_by_schedulers() -> list[str]:
    """CI 与部署脚本里**按路径调用**的 Python 文件也是入口（`python tools/governance/check_state.py`）。

    第 183 轮实测：不认这一类，`tools/governance/*`（约 3,000 行）会被误判成"走不到"，
    而它们每个工作日都在 CI 里跑。
    """
    import re as _re

    found: list[str] = []
    sources: list[Path] = []
    for pattern in (".github/workflows/*.yml", ".github/workflows/*.yaml", "deploy/**/*.sh", "deploy/**/*.service"):
        sources.extend(p for p in ROOT.glob(pattern) if p.is_file())
    call = _re.compile(r"(?:python[0-9.]*|sh|bash)\s+(?:-m\s+)?([\w./-]+\.py)")
    for path in sources:
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in call.finditer(text):
            candidate = match.group(1).lstrip("./")
            if (ROOT / candidate).is_file():
                found.append(str(ROOT / candidate))
    return sorted(set(found))


def reachable() -> tuple[set[str], dict[str, list[str]]]:
    modules = all_modules()
    queue: deque[str] = deque()
    for entry in ENTRYPOINTS:
        if (ROOT / entry).is_file():
            queue.append(module_name(ROOT / entry))
    for pattern in ENTRY_GLOBS:
        for path in ROOT.glob(pattern):
            if path.is_file():
                queue.append(module_name(path))
    for path in scripts_referenced_by_schedulers():
        queue.append(module_name(Path(path)))

    seen: set[str] = set()
    edges: dict[str, list[str]] = {}
    while queue:
        name = queue.popleft()
        if name in seen or name not in modules:
            continue
        seen.add(name)
        targets: list[str] = []
        for imported in imports_of(modules[name]):
            for target in resolve(imported, modules):
                targets.append(target)
                if target not in seen:
                    queue.append(target)
        edges[name] = sorted(set(targets))
    return seen, edges


def mentioned_in_strings(modules: dict[str, Path], exclude: set[str]) -> list[str]:
    """被 `"…module…"` 这种字符串提到的模块：可能是动态导入，人工复核用。"""
    texts = {name: path.read_text(encoding="utf-8", errors="replace")
             for name, path in modules.items() if name not in exclude}
    hits: set[str] = set()
    for name in exclude:
        pattern = re.compile(re.escape(name.split(".")[-1]))
        for text in texts.values():
            if pattern.search(text):
                hits.add(name)
                break
    return sorted(hits)


def lines_of(path: Path) -> int:
    try:
        return sum(1 for _ in path.open("r", encoding="utf-8", errors="replace"))
    except OSError:
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="reachability")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    modules = all_modules()
    missing = [part for part in (".github", "deploy") if not (ROOT / part).exists()]
    if missing:
        # 第 183 轮实测：同一个提交，在仓库检出上算 15,529 行「走不到」，在发布目录算 18,924 行——
        # 因为发布目录没有 `.github/`，CI 按路径调用的脚本就不再被认作入口。**同一个数配不同的题，比没有数更糟。**
        print(f"  ! 这不是完整检出：缺 {', '.join(missing)}；"
              f"「走不到」会偏大（CI/部署入口算不出来）。结论请在仓库检出上取。")
    seen, _ = reachable()
    unreachable = {name: path for name, path in modules.items() if name not in seen}
    maybe = mentioned_in_strings(modules, set(unreachable))

    total = sum(lines_of(p) for p in modules.values())
    dead = sum(lines_of(p) for name, p in unreachable.items() if name not in maybe)
    soft = sum(lines_of(p) for name, p in unreachable.items() if name in maybe)

    report = {
        "runner_root": str(ROOT),
        "complete_checkout": not missing,
        "missing_parts": missing,
        "entrypoints": list(ENTRYPOINTS),
        "scheduler_referenced": [Path(p).name for p in scripts_referenced_by_schedulers()],
        "modules": len(modules),
        "total_lines": total,
        "reachable_modules": len(seen),
        "reachable_lines": total - dead - soft,
        "unreachable_hard": {"modules": len(unreachable) - len(maybe), "lines": dead},
        "unreachable_soft": {"modules": len(maybe), "lines": soft,
                             "note": "名字在别处被字符串提到：可能是动态导入，删之前逐个人工确认"},
        "hard_list": sorted(
            ({"module": n, "path": str(p.relative_to(ROOT)), "lines": lines_of(p)}
             for n, p in unreachable.items() if n not in maybe),
            key=lambda item: -item["lines"])[:25],
        "soft_list": sorted(
            ({"module": n, "path": str(modules[n].relative_to(ROOT)), "lines": lines_of(modules[n])}
             for n in maybe), key=lambda item: -item["lines"])[:25],
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print(f"  模块 {report['modules']} 个 · 共 {total} 行")
    print(f"  从真实入口可达: {report['reachable_lines']} 行（{len(seen)} 个模块）")
    print(f"  走不到（硬）:   {dead} 行（{report['unreachable_hard']['modules']} 个）")
    print(f"  走不到（软，名字被字符串提到）: {soft} 行（{report['unreachable_soft']['modules']} 个）")
    print("  --- 硬：走不到且没被任何字符串提到 ---")
    for item in report["hard_list"]:
        print(f"    {item['lines']:>6} 行  {item['path']}")
    print("  --- 软：走不到但名字出现在别处（人工复核）---")
    for item in report["soft_list"]:
        print(f"    {item['lines']:>6} 行  {item['path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
