#!/usr/bin/env python3
"""Reproducible static acceptance for SHOWCASE-001 Research Center."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "medradar/radar/library_data"
EXPECTED_TREE = "498ad54b456ee4bd37d874060ccd35da0b51907a1087c36adb5a85319fe848b7"
LOG = ROOT / "verifier/runs/research-center-v15.log"


def tree_hash() -> tuple[int, str]:
    files = sorted(p for p in DATA.rglob("*") if p.is_file())
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.relative_to(DATA).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return len(files), digest.hexdigest()


def main() -> int:
    sys.path.insert(0, str(ROOT))
    from medradar.radar import library_pages as lp

    checks: list[tuple[str, bool, str]] = []
    def check(name: str, ok: bool, value: str = "") -> None:
        checks.append((name, bool(ok), value))

    count, digest = tree_hash()
    check("frozen corpus", (count, digest) == (178, EXPECTED_TREE), f"files={count} sha256={digest}")
    manifest = lp.load_manifest()
    reports = manifest.get("reports", [])
    tracks = {key: sum(r.get("track") == key for r in reports) for key in "ABCDE"}
    check("36 published reports", len(reports) == 36 and tracks == {"A": 6, "B": 10, "C": 0, "D": 10, "E": 10}, f"count={len(reports)} tracks={tracks}")

    index = lp.index_body()
    for label, needle in [
        ("scoped index", 'class="mr-library'), ("flagship feature", "旗舰研究"),
        ("recent releases", "近期发布"), ("research method", "研究方法"),
        ("keyword search", 'type="search"'), ("company discovery", "企业筛选"),
    ]:
        check(label, needle in index, needle)
    item_count = index.count('class="report-item"')
    check("grouped complete directory", item_count == 36 and 'data-track-group="A"' in index and 'data-track-group="E"' in index, f"items={item_count}")

    missing_html: list[str] = []
    missing_pdf: list[str] = []
    bad_toc: list[str] = []
    missing_assets: list[str] = []
    render_failures: list[str] = []
    for report in reports:
        rid = str(report.get("id"))
        html_path = DATA / str(report.get("html") or "")
        pdf_path = DATA / str(report.get("pdf") or "")
        if not html_path.is_file() or not html_path.read_text(encoding="utf-8").strip():
            missing_html.append(rid)
        if not pdf_path.is_file() or not pdf_path.read_bytes().startswith(b"%PDF"):
            missing_pdf.append(rid)
        fragment = html_path.read_text(encoding="utf-8") if html_path.is_file() else ""
        for target in re.findall(r'href="#([^"]+)"', fragment):
            if f'id="{target}"' not in fragment:
                bad_toc.append(f"{rid}#{target}")
        for target in re.findall(r'<img[^>]+src="([^"]+)"', fragment):
            if target.startswith("/library/assets/") and not (DATA / target.removeprefix("/library/assets/")).is_file():
                missing_assets.append(f"{rid}:{target}")
        body = lp.report_body(report_id=rid)
        if body is None or str(report.get("title") or rid) not in body:
            render_failures.append(rid)
    check("all HTML readable", not missing_html, ",".join(missing_html))
    check("all PDFs correspond", not missing_pdf, ",".join(missing_pdf))
    check("all report anchors resolve", not bad_toc, ",".join(bad_toc[:8]))
    check("all local figures resolve", not missing_assets, ",".join(missing_assets[:8]))
    check("all report pages render", not render_failures, ",".join(render_failures))

    d01 = lp.report_body(report_id="D01") or ""
    a01 = lp.report_body(report_id="A01") or ""
    b10 = lp.report_body(report_id="B10") or ""
    for label, needle in [
        ("scoped report", 'class="mr-library'), ("publication date", "发布时间"),
        ("revision date", "修订时间"), ("evidence cutoff", "证据截止"),
        ("reading time", "分钟"), ("mobile toc", "mr-library__mobile-toc"),
        ("reading progress", "mr-library__progress"), ("copy link", "data-copy-link"),
        ("back to top", "返回顶部"), ("limitations", 'id="limitations"'),
        ("sources", 'id="evidence"'), ("pdf download", "下载 PDF"),
    ]:
        check(label, needle in d01, needle)
    check("real contributor identity", "Kimi Agent 001-D" in d01 and "HERMES 补研" in a01, "D01/A01 provenance")
    check("quality truth", "证据待核验" in d01 and "已独立证据核验" not in d01 and "全面同行评审" not in d01, "D01 qc")
    check("missing method retained", "missing_method" in b10 and "方法" in b10, "B10 qc flags")
    check("no external frontend dependency", "https://" not in (ROOT / "medradar/radar/library_experience.py").read_text(encoding="utf-8") if (ROOT / "medradar/radar/library_experience.py").is_file() else False, "local CSS/JS only")

    failed = [name for name, ok, _ in checks if not ok]
    lines = [
        "", f"timestamp={datetime.now(timezone.utc).isoformat()}",
        f"command={' '.join([sys.executable] + sys.argv)}", f"exit_code={1 if failed else 0}",
        f"values=checks={len(checks)} passed={len(checks)-len(failed)} failed={len(failed)} reports={len(reports)} items={item_count}",
    ]
    for name, ok, value in checks:
        lines.append(f"{'PASS' if ok else 'FAIL'} | {name} | {value}")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    print("\n".join(lines[1:]))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
