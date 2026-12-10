"""下载一份真实 FDA 文件，提取文本，找技术段落。

只读测量。目标：给出「技术参数提取」这条路的第一组真实读数——
PDF 里的 Technological Characteristics / Principles of Operation 到底在不在，能不能抽出来。
"""

import hashlib
import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (compatible; MedRadar-device-intel/0.1)"

#: PMA 的 SSED 与 510(k) Summary 都在同一套 cdrh_docs 目录下
CASES = [
    ("P230035 (AGENT DCB, PMA)", "https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230035B.pdf"),
    ("K263827 (FARADRIVE+, 510k)", "https://www.accessdata.fda.gov/cdrh_docs/pdf26/K263827.pdf"),
]

#: 指令 §4 点名要的段落
WANTED = (
    "Technological Characteristics",
    "Principles of Operation",
    "Device Description",
    "Substantial Equivalence",
    "Performance Testing",
    "Bench Testing",
    "Biocompatibility",
    "Sterilization",
    "Clinical Studies",
    "Materials",
    "Predicate Device",
    "Indications for Use",
)

out = Path(tempfile.mkdtemp(prefix="fda-probe-"))
print(f"  工作目录: {out}")
print()

for label, url in CASES:
    print(f"  === {label} ===")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        body = r.read()
    pdf = out / (url.rsplit("/", 1)[-1])
    pdf.write_bytes(body)
    digest = hashlib.sha256(body).hexdigest()
    print(f"      {len(body):,} B  sha256={digest[:16]}…")

    txt = out / (pdf.stem + ".txt")
    # -dQUIET 抑制版权横幅；txtwrite 保留按行输出
    proc = subprocess.run(
        ["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=txtwrite",
         f"-sOutputFile={txt}", str(pdf)],
        capture_output=True, text=True, timeout=300,
    )
    if proc.returncode != 0:
        print(f"      gs 失败 rc={proc.returncode}: {proc.stderr[:200]}")
        print()
        continue

    text = txt.read_text(encoding="utf-8", errors="replace")
    print(f"      提取 {len(text):,} 字符 · {len(text.splitlines()):,} 行")

    # 表单域残留的括号很难看，但不影响搜索
    hits = []
    for phrase in WANTED:
        n = len(re.findall(re.escape(phrase), text, re.I))
        if n:
            hits.append((phrase, n))
    print(f"      命中的技术段落 {len(hits)}/{len(WANTED)}:")
    for phrase, n in hits:
        print(f"        {phrase:<32} {n} 次")

    # 抽一句真实内容，证明抽出来的是可读的东西而不是乱码
    m = re.search(r"(Principles? of Operation.{0,400})", text, re.I | re.S)
    if m:
        snippet = re.sub(r"\s+", " ", m.group(1))[:300]
        print(f"      样例: {snippet}")
    else:
        # 退而求其次：找任何含 "device" 的完整句子
        m2 = re.search(r"([A-Z][^.]{40,200}device[^.]{0,160}\.)", text)
        if m2:
            print(f"      样例: {re.sub(r'\s+', ' ', m2.group(1))[:300]}")
    print()
