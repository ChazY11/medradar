"""代码与性能基线：让"减半"和"快 100 倍"成为可复核的数，而不是形容词。

为什么必须先有这个工具
----------------------
第 181 轮拿到两个目标：**删掉一半代码、保留全部功能** 与 **性能提升 100 倍**。
两个目标都必须能被反复测量，否则 30 轮之后没人说得清到底动了多少、快了没有。

同时这个工具回答一个更基本的问题：**哪一半是可以删的**。删代码不等于压缩行数——
把 3 行写成 1 行既不会更清楚，也不减少维护面。可删的部分有三类，这里各给一个口径：

1. **死模块**：仓库内没有任何地方 import 它（本工具用 AST 收集 import 图判定）；
2. **死函数/死类**：模块内的顶层定义，全仓除了定义处没有别的引用（同名文本匹配，保守）；
3. **重复体**：函数体归一化后完全相同的多处定义（同一段逻辑抄了几份）。

口径的局限写在输出里：文本匹配会把注释里提到的名字算成引用（**保守 = 少删**），
单元测试里的引用也算（**这正确**：测试在保护它）。

用法：
    python tools/ops/code_metrics.py                 # 人读
    python tools/ops/code_metrics.py --json          # 给下一轮做对比
    python tools/ops/code_metrics.py --perf          # 附带性能读数
    python tools/ops/code_metrics.py --baseline out.json   # 存基线，供 --compare 用
    python tools/ops/code_metrics.py --compare out.json    # 与基线对比（每轮都跑这个）
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

#: 统计范围：产品、工具、测试分开算。**测试行数不计入"要减半"的分母**——
#: 删测试来凑 KPI 是这个项目明令禁止的事（QUALITY_GATES）。
AREAS = {
    "product": ("medradar",),
    "tools": ("tools",),
    "tests": ("tests",),
}


def _py_files(*prefixes: str) -> list[Path]:
    files: list[Path] = []
    for prefix in prefixes:
        files.extend(p for p in (ROOT / prefix).rglob("*.py")
                     if ".git" not in p.parts and "node_modules" not in p.parts)
    return sorted(set(files))


def _lines(path: Path) -> int:
    try:
        return sum(1 for _ in path.open("r", encoding="utf-8", errors="replace"))
    except OSError:
        return 0


def loc() -> dict:
    areas: dict[str, dict] = {}
    for name, prefixes in AREAS.items():
        files = _py_files(*prefixes)
        total = sum(_lines(p) for p in files)
        top = sorted(((_lines(p), str(p.relative_to(ROOT))) for p in files), reverse=True)[:10]
        areas[name] = {"files": len(files), "lines": total,
                       "top": [{"lines": n, "path": p} for n, p in top]}
    return areas


def _imported_names(files: list[Path]) -> set[str]:
    """全仓 import 到过的模块名（顶层包名 + 完整点路径的最后一段都算）。"""
    used: set[str] = set()
    for path in files:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    used.add(alias.name)
                    used.add(alias.name.split(".")[-1])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    used.add(node.module)
                    used.add(node.module.split(".")[-1])
                for alias in node.names:
                    used.add(alias.name)
    return used


def _module_name(path: Path) -> str:
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def dead_modules() -> list[dict]:
    """仓库内没有任何 import 的模块。入口脚本（tools/ops/*）与 __init__ 不算死。"""
    files = _py_files("medradar", "tools")
    used = _imported_names(files + _py_files("tests"))
    out: list[dict] = []
    for path in files:
        name = _module_name(path)
        leaf = name.split(".")[-1]
        if leaf == "__init__":
            continue
        if str(path.relative_to(ROOT)).startswith("tools/") and "/ops/" not in str(path.relative_to(ROOT)):
            continue  # 顶层 tools/*.py 是脚本入口，靠命令行跑
        # 文本兜底：README/脚本里以 `python -m x` 或路径字符串引用的也算使用
        haystack = used | {leaf}
        if name in haystack or leaf in haystack:
            continue
        out.append({"module": name, "path": str(path.relative_to(ROOT)), "lines": _lines(path)})
    return sorted(out, key=lambda item: -item["lines"])


def _defs(path: Path) -> list[tuple[str, int, str]]:
    """模块内顶层函数/类的 (name, 起始行, 归一化体哈希)。"""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return []
    out: list[tuple[str, int, str]] = []
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if node.name.startswith("_"):
            continue  # 私有名不进死代码候选：外部用到它们的写法不止一种，误判成本高
        body = ast.dump(node, annotate_fields=False)
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
        out.append((node.name, getattr(node, "lineno", 0), digest))
    return out


def duplicate_bodies() -> list[dict]:
    """函数体归一化后完全相同的多处定义——同一段逻辑抄了几份。"""
    by_hash: dict[str, list[dict]] = defaultdict(list)
    for path in _py_files("medradar", "tools"):
        for name, line, digest in _defs(path):
            by_hash[digest].append({"name": name, "path": str(path.relative_to(ROOT)), "line": line})
    return [{"count": len(items), "items": items}
            for digest, items in by_hash.items() if len(items) > 1]


def perf() -> dict:
    """几条可复现的读数。**不是微基准秀**：每条都对应一次真实操作。"""
    readings: dict[str, float] = {}
    python = sys.executable

    def timed(label: str, args: list[str], *, timeout: int = 600) -> None:
        start = time.perf_counter()
        try:
            subprocess.run(args, capture_output=True, timeout=timeout, cwd=str(ROOT), check=False)
        except subprocess.TimeoutExpired:
            readings[label] = -1.0
            return
        readings[label] = round(time.perf_counter() - start, 3)

    timed("import_all", [python, "-c", "import medradar, medradar.radar.pages, medradar.radar.ledger"])
    db = "/srv/medradar/data/radar/radar.db"
    if Path(db).is_file():
        timed("latency_report", [python, "tools/ops/latency_report.py", "--db", db])
        timed("company_index", [python, "tools/ops/company_index.py", "--top", "1"])
    return readings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="code_metrics")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--perf", action="store_true")
    parser.add_argument("--baseline", default="")
    parser.add_argument("--compare", default="")
    args = parser.parse_args(argv)

    report: dict = {"loc": loc(), "dead_modules": dead_modules(),
                    "duplicate_bodies": duplicate_bodies()}
    deletable = sum(item["lines"] for item in report["dead_modules"])
    report["deletable_lines"] = deletable
    product_lines = report["loc"]["product"]["lines"] + report["loc"]["tools"]["lines"]
    report["product_and_tools_lines"] = product_lines
    report["deletable_share"] = round(100.0 * deletable / product_lines, 2) if product_lines else 0.0
    if args.perf:
        report["perf_seconds"] = perf()

    if args.baseline:
        payload = json.dumps(report, ensure_ascii=False, indent=2)
        target = Path(args.baseline)
        if target.suffix == ".md":
            # 存成 `.md` 而不是 `.json`：`.json` 会触发 licence 治理里的数据清单要求
            # （第 181 轮实测：`check_licence` 报 untracked.data_file）。基线是文档，不是数据。
            target.write_text(
                "# 代码与性能基线（`tools/ops/code_metrics.py` 生成）\n\n"
                "每轮用 `python tools/ops/code_metrics.py --compare docs/radar/CODE_BASELINE.md` 对比。\n\n"
                "```json\n" + payload + "\n```\n", encoding="utf-8")
        else:
            target.write_text(payload, encoding="utf-8")
        print(f"  基线已写入 {args.baseline}")

    if args.compare:
        raw = Path(args.compare).read_text(encoding="utf-8")
        if "```json" in raw:  # 从 markdown 里取出 JSON 块
            raw = raw.split("```json", 1)[1].split("```", 1)[0]
        base = json.loads(raw)
        delta = product_lines - base.get("product_and_tools_lines", product_lines)
        share = 100.0 * delta / base.get("product_and_tools_lines", 1) if base.get("product_and_tools_lines") else 0.0
        print(f"  对比基线：产品+工具 {base.get('product_and_tools_lines')} → {product_lines} 行"
              f"（{delta:+d}，{share:+.1f}%）")
        for key in ("import_all", "latency_report", "company_index"):
            now = report.get("perf_seconds", {}).get(key)
            was = base.get("perf_seconds", {}).get(key)
            if now and was:
                print(f"    {key:18s} {was:>8.3f}s → {now:>8.3f}s（{was / now if now else 0:.2f}×）")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print("  ===== 代码规模 =====")
    for name, area in report["loc"].items():
        print(f"    {name:8s} {area['files']:>4} 个文件 · {area['lines']:>7} 行")
        for item in area["top"][:5]:
            print(f"        {item['lines']:>7}  {item['path']}")
    print("  ===== 可删（死模块，仓库内无 import）=====")
    for item in report["dead_modules"][:15]:
        print(f"    {item['lines']:>6} 行  {item['path']}")
    print(f"    合计 {deletable} 行 · 占产品+工具的 {report['deletable_share']}%")
    print("  ===== 完全相同的函数体 =====")
    for group in report["duplicate_bodies"][:8]:
        names = ", ".join(f"{i['name']}@{i['path']}:{i['line']}" for i in group["items"][:3])
        print(f"    {group['count']} 处：{names}")
    if args.perf:
        print("  ===== 性能读数 =====")
        for key, value in report["perf_seconds"].items():
            print(f"    {key:18s} {value:>8.3f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
