"""阶段一审计：摸清指令点名的模块在仓库里的真实位置与规模。

只读。输出每个模块的文件、行数、关键函数数。
"""

import io
import pathlib
import re

ROOT = pathlib.Path(".")
SKIP = ("__pycache__", ".git", "node_modules", "worktrees")

#: 指令 §3 点名的能力，映射到文件名里应当出现的词
TARGETS = {
    "device_view": ("device_view",),
    "device_dossier": ("dossier",),
    "reference.py": ("reference.py",),
    "papers_index": ("papers_index",),
    "patents_bulk": ("patents_bulk",),
    "FDA 510(k) 采集解析": ("clearance", "510k", "openfda"),
    "PMA 采集": ("pma",),
    "UDI / GUDID": ("gudid", "udi"),
    "ClinicalTrials": ("trial",),
    "专利数据": ("patent",),
    "论文全文索引": ("papers", "fulltext"),
    "企业/集团实体": ("group", "company", "entity"),
    "产品分类": ("taxonomy", "code", "product_code"),
    "事件与观察": ("observation", "event", "ledger"),
    "API": ("api",),
    "导出": ("export",),
}

files = []
for path in ROOT.rglob("*.py"):
    parts = set(path.parts)
    if parts & set(SKIP):
        continue
    files.append(path)

print(f"  Python 文件总数（排除缓存/worktree）: {len(files)}")
print()

seen: dict[str, list[tuple[str, int, int]]] = {}
for label, needles in TARGETS.items():
    hits = []
    for path in files:
        low = path.name.lower()
        rel = str(path)
        if any(n in low or n in rel.lower() for n in needles):
            text = path.read_text(encoding="utf-8", errors="ignore")
            defs = len(re.findall(r"^def |^    def ", text, re.M))
            hits.append((rel, text.count("\n") + 1, defs))
    seen[label] = sorted(hits, key=lambda x: -x[1])[:4]

for label, hits in seen.items():
    print(f"  === {label} ===")
    if not hits:
        print("      （无匹配 —— 这项能力在代码里不存在）")
    for rel, lines, defs in hits:
        print(f"      {rel:<56} {lines:>6} 行  {defs:>4} 个函数")
    print()
