#!/usr/bin/env python3
"""SHOWCASE-001 read-only production browser regression audit.

Optional dependency: Python Playwright and Chromium. No writes are sent to the product.
The script records observations even when checks fail; exit 1 means product gaps remain.

Run from the repository root:
  python3 tests/showcase001/browser_regression.py --suite all
  MEDRADAR_BASE_URL=https://medradar.icu python3 tests/showcase001/browser_regression.py --suite search
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any
from urllib.parse import quote, urljoin, urlparse

try:
    from playwright.async_api import async_playwright
except ImportError:  # documented optional browser dependency
    async_playwright = None

ROOT = Path(__file__).resolve().parents[2]
BASE = os.environ.get("MEDRADAR_BASE_URL", "https://medradar.icu").rstrip("/")
PAGES = os.environ.get("MEDRADAR_PAGES_URL", "https://chazy11.github.io/medradar/").rstrip("/")
REPO = "https://github.com/ChazY11/medradar"
FOUNDER = "https://github.com/ChazY11"
ACTUAL = "已实际复现"
LIMITED = "工具环境受限"
WIDTHS = [320, 375, 390, 393, 430, 768, 1440]
QUERIES = [
    "美敦力", "美敦力 吻合器", "美敦力 超声刀", "强生 吻合器", "强生 超声刀",
    "迈瑞 监护仪", "飞利浦 监护仪", "GE 超声", "Medtronic", "Johnson & Johnson",
    "Ethicon", "Harmonic", "LigaSure", "Voluson", "Infinity", "K213799", "P200029",
]
EXPECTATIONS: dict[str, list[list[str]]] = {
    "美敦力": [["medtronic", "美敦力"]],
    "美敦力 吻合器": [["medtronic", "美敦力"], ["吻合", "stap", "signia"]],
    "美敦力 超声刀": [["medtronic", "美敦力"], ["超声", "ultrasonic", "sonicision", "ligasure", "harmonic"]],
    "强生 吻合器": [["强生", "johnson", "ethicon"], ["吻合", "stap", "echelon"]],
    "强生 超声刀": [["强生", "johnson", "ethicon"], ["超声", "ultrasonic", "harmonic"]],
    "迈瑞 监护仪": [["迈瑞", "mindray"], ["监护", "monitor", "benevision"]],
    "飞利浦 监护仪": [["飞利浦", "philips"], ["监护", "monitor", "intellivue"]],
    "GE 超声": [["ge ", "ge医疗", "ge health", "通用电气"], ["超声", "ultrasound", "voluson", "logiq"]],
    "Medtronic": [["medtronic"]], "Johnson & Johnson": [["johnson"]],
    "Ethicon": [["ethicon"]], "Harmonic": [["harmonic"]], "LigaSure": [["ligasure"]],
    "Voluson": [["voluson"]], "Infinity": [["infinity"]],
    "K213799": [["k213799"]], "P200029": [["p200029"]],
}
CORE_PAGES = [
    ("home", "/"), ("daily", "/daily"), ("intel", "/intel"),
    ("research", "/research"), ("research_devices", "/research?kind=device"),
    ("library", "/library"), ("direct_report", "/library/D01"),
    ("device_K213799", "/device?query=K213799"),
    ("device_P200029", "/device?query=P200029"),
    ("company_Medtronic", "/company?q=Medtronic"),
    ("map", "/map"), ("lineage_K213799", "/lineage?q=K213799"),
    ("compare", "/compare?q=Medtronic&q=Philips"),
    ("trials", "/trials"), ("papers", "/paper"),
    ("sources", "/sources"), ("ops", "/ops"), ("radar", "/radar"),
    ("areas", "/areas"), ("directory", "/directory"),
    ("discover_stapler", "/discover?q=" + quote("美敦力 吻合器")),
    ("research_P200029", "/research/P200029"),
    ("patents_answer", "/answer?q=Medtronic"),
]
MOBILE_PAGES = [
    ("home", "/"), ("daily", "/daily"), ("library", "/library"),
    ("report", "/library/D01"), ("device", "/device?query=K213799"),
    ("search", "/search?q=Medtronic"),
]


def safe(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", value).strip("-")


def excerpt(value: str, limit: int = 700) -> str:
    return re.sub(r"\s+", " ", value).strip()[:limit]


class Audit:
    def __init__(self, output: Path, suite: str, prefix: str = "") -> None:
        self.output = output
        self.suite = suite
        self.prefix = prefix
        self.output.mkdir(parents=True, exist_ok=True)
        self.data: dict[str, Any] = {
            "schema": "medradar.showcase-001.browser-audit.v1",
            "started_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "base_url": BASE,
            "pages_url": PAGES,
            "suite": suite,
            "environment": {"browser": "Chromium via Python Playwright", "headless": True},
            "business_files_modified": [],
            "pages": [], "queries": [], "mobile": [], "navigation": [],
            "entries": [], "downloads": [], "limitations": [],
        }
        self.browser: Any = None
        self.context: Any = None

    def persist(self) -> None:
        self.data["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        self.data["counts"] = {
            key: len(self.data[key]) for key in
            ["pages", "queries", "mobile", "navigation", "entries", "downloads", "limitations"]
        }
        (self.output / "browser-results.json").write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")

    async def new_page(self, width: int = 1440, height: int = 900) -> Any:
        if self.context is not None:
            await self.context.close()
        self.context = await self.browser.new_context(
            viewport={"width": width, "height": height},
            is_mobile=width < 768,
            has_touch=width < 768,
            locale="zh-CN",
            ignore_https_errors=False,
        )
        return await self.context.new_page()

    async def capture(self, page: Any, name: str) -> str:
        filename = self.prefix + safe(name) + ".png"
        try:
            await page.screenshot(path=str(self.output / filename), full_page=False)
            return filename
        except Exception as exc:
            self.data["limitations"].append({"kind": "screenshot", "name": name, "error": str(exc)})
            return ""

    async def metrics(self, page: Any) -> dict[str, Any]:
        return await page.evaluate("""() => {
          const visible = el => {
            const r = el.getBoundingClientRect(), s = getComputedStyle(el);
            return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
          };
          const controls = [...document.querySelectorAll('button,input,select,textarea,[role="button"]')]
            .filter(visible).map(el => {
              const r = el.getBoundingClientRect();
              return {name: el.getAttribute('aria-label') || el.innerText || el.value || el.tagName,
                      width: Math.round(r.width), height: Math.round(r.height)};
            });
          const images = [...document.images].map(img => ({src: img.currentSrc || img.src,
            complete: img.complete, naturalWidth: img.naturalWidth, naturalHeight: img.naturalHeight}));
          const links = [...document.querySelectorAll('a[href]')].filter(visible).slice(0, 500).map(a => ({
            text: (a.innerText || a.getAttribute('aria-label') || '').trim().slice(0, 240), href: a.href}));
          return {
            viewportWidth: document.documentElement.clientWidth,
            documentScrollWidth: document.documentElement.scrollWidth,
            bodyScrollWidth: document.body ? document.body.scrollWidth : 0,
            horizontalOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
            controls, smallControls: controls.filter(x => x.width < 24 || x.height < 24),
            images, brokenImages: images.filter(x => x.complete && x.naturalWidth === 0),
            links,
            svgCount: document.querySelectorAll('svg').length,
            tableCount: document.querySelectorAll('table').length,
            pdfLinks: links.filter(x => /\\.pdf(?:$|[?#])/i.test(x.href) || /\\/pdf\\//i.test(x.href)),
            tocLinks: links.filter(x => /#/.test(x.href)).length,
            h1: [...document.querySelectorAll('h1')].map(x => x.innerText),
          };
        }""")

    async def visit(self, name: str, url: str, group: str = "pages", width: int = 1440,
                    expected_tokens: list[str] | None = None) -> dict[str, Any]:
        row: dict[str, Any] = {"name": name, "url": url, "width": width,
                               "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                               "status": "NOT_TESTED", "observed": "", "evidence_class": ACTUAL}
        page = await self.new_page(width)
        console_errors: list[str] = []
        bad_responses: list[dict[str, Any]] = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: console_errors.append(str(exc)))
        page.on("response", lambda response: bad_responses.append({"url": response.url, "status": response.status})
                if response.status >= 400 and response.url.startswith(BASE) else None)
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(2500)
            row["http_status"] = response.status if response else None
            row["final_url"] = page.url
            row["title"] = await page.title()
            body = await page.locator("body").inner_text(timeout=10000)
            row["text_sha256"] = hashlib.sha256(body.encode()).hexdigest()
            build = re.search(r"版本\s+([0-9a-f]{7,40})", body)
            row["deployed_sha"] = build.group(1) if build else ""
            row["text_excerpt"] = excerpt(body)
            row["metrics"] = await self.metrics(page)
            failures: list[str] = []
            warnings: list[str] = []
            if response and response.status >= 400:
                failures.append(f"HTTP {response.status}")
            if len(body.strip()) < 80:
                failures.append("正文少于 80 字符，疑似空白页")
            if "正在读取" in body:
                failures.append("等待 2.5 秒后仍显示‘正在读取’")
            if row["metrics"]["horizontalOverflow"]:
                failures.append(f"页面横向溢出 {row['metrics']['documentScrollWidth']} > {row['metrics']['viewportWidth']}")
            if row["metrics"]["brokenImages"]:
                failures.append(f"{len(row['metrics']['brokenImages'])} 张图片加载失败")
            if row["metrics"]["smallControls"]:
                warnings.append(f"{len(row['metrics']['smallControls'])} 个表单/按钮触控尺寸小于 24px")
            if expected_tokens:
                low = body.casefold()
                missing = [token for token in expected_tokens if token.casefold() not in low]
                if missing:
                    failures.append("缺少预期内容：" + ", ".join(missing))
            if name == "home":
                noise = [term for term in ["AssureFaceMatch", "Account Takeover", "Noble Grief", "Shokarya"] if term in body]
                if noise:
                    failures.append("首页出现非医疗器械情报：" + ", ".join(noise))
            row["status"] = "FAIL" if failures else ("WARN" if warnings else "PASS")
            row["observed"] = "；".join(failures + warnings) or "页面可读，自动结构检查未发现异常；不等于内容准确性通过"
            row["console_errors"] = console_errors
            row["bad_responses"] = bad_responses[:30]
            row["screenshot"] = await self.capture(page, f"{group}-{name}-{width}")
        except Exception as exc:
            row["status"] = "FAIL"
            row["observed"] = "浏览器导航或渲染失败：" + str(exc)
            row["error"] = str(exc)
            row["screenshot"] = await self.capture(page, f"{group}-{name}-{width}-error")
        self.data[group].append(row)
        self.persist()
        return row

    async def run_core(self) -> None:
        for name, path in CORE_PAGES:
            await self.visit(name, BASE + path, "pages")

    async def submit_search(self, query: str, index: int) -> dict[str, Any]:
        row: dict[str, Any] = {"query": query, "url": BASE + "/",
                               "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                               "status": "NOT_TESTED", "observed": "", "evidence_class": ACTUAL}
        page = await self.new_page(1440)
        try:
            response = await page.goto(BASE + "/", wait_until="domcontentloaded", timeout=45000)
            row["http_status"] = response.status if response else None
            field = page.locator('form[role="search"] input[name="q"]').first
            await field.fill(query, timeout=10000)
            await field.press("Enter")
            await page.wait_for_load_state("domcontentloaded", timeout=45000)
            await page.wait_for_timeout(1500)
            row["final_url"] = page.url
            row["title"] = await page.title()
            body = await page.locator("body").inner_text(timeout=10000)
            build = re.search(r"版本\s+([0-9a-f]{7,40})", body)
            row["deployed_sha"] = build.group(1) if build else ""
            low = body.casefold()
            metrics = await self.metrics(page)
            row["candidate_links"] = [link for link in metrics["links"]
                if any(part in link["href"] for part in ["/device", "/company", "/research", "/answer", "/library"])][:20]
            row["text_excerpt"] = excerpt(body, 1100)
            groups = EXPECTATIONS[query]
            missing = ["/".join(group) for group in groups if not any(token.casefold() in low for token in group)]
            no_answer_phrases = ["没有找到匹配", "未找到匹配", "没有找到相关", "无搜索结果", "找不到相关", "无法识别该"]
            no_answer = any(term in body for term in no_answer_phrases)
            final_path = urlparse(page.url).path
            informative = len(body.strip()) > 400 and (final_path != "/search" or bool(row["candidate_links"]))
            failures: list[str] = []
            if no_answer:
                failures.append("页面明确表示未找到有效答案")
            if missing:
                failures.append("相关性组缺失：" + "；".join(missing))
            if not informative:
                failures.append("正文或候选结果不足，不能视为有效答案")
            if final_path == "/" and query not in ["美敦力"]:
                failures.append("提交后返回首页，未形成结果页")
            row["status"] = "FAIL" if failures else "PASS"
            row["observed"] = "；".join(failures) or "自动相关性初筛通过；仍需人工核对身份、完整性和证据"
            row["missing_relevance_groups"] = missing
            row["screenshot"] = await self.capture(page, f"query-{index:02d}-{safe(query)}")
        except Exception as exc:
            row["status"] = "FAIL"
            row["observed"] = "搜索操作或结果渲染失败：" + str(exc)
            row["error"] = str(exc)
            row["screenshot"] = await self.capture(page, f"query-{index:02d}-error")
        self.data["queries"].append(row)
        self.persist()
        return row

    async def run_search(self) -> None:
        for index, query in enumerate(QUERIES, 1):
            await self.submit_search(query, index)

    async def run_mobile(self) -> None:
        for width in WIDTHS:
            for name, path in MOBILE_PAGES:
                await self.visit(name, BASE + path, "mobile", width=width)

    async def run_navigation(self) -> None:
        search = await self.submit_search("K213799", 90)
        shared_url = search.get("final_url", BASE + "/device?query=K213799")
        page = await self.new_page(390)
        row: dict[str, Any] = {"name": "device_back_reload_share", "url": shared_url,
                               "status": "NOT_TESTED", "observed": "", "evidence_class": ACTUAL}
        try:
            await page.goto(BASE + "/", wait_until="domcontentloaded", timeout=45000)
            await page.goto(shared_url, wait_until="domcontentloaded", timeout=45000)
            original = excerpt(await page.locator("body").inner_text(), 3000)
            await page.reload(wait_until="domcontentloaded", timeout=45000)
            reloaded = excerpt(await page.locator("body").inner_text(), 3000)
            await page.go_back(wait_until="domcontentloaded", timeout=45000)
            back_url = page.url
            shared = await self.new_page(390)
            await shared.goto(shared_url, wait_until="domcontentloaded", timeout=45000)
            reopened = excerpt(await shared.locator("body").inner_text(), 3000)
            failures = []
            if "K213799" not in reloaded:
                failures.append("刷新后丢失器械身份")
            if "K213799" not in reopened:
                failures.append("分享链接重新打开后丢失器械身份")
            if back_url.rstrip("/") != BASE:
                failures.append("返回上一页未回首页：" + back_url)
            row.update(status="FAIL" if failures else "PASS",
                       observed="；".join(failures) or "器械页刷新、返回和分享重开通过",
                       back_url=back_url, reload_same=original == reloaded,
                       share_same=original == reopened,
                       screenshot=await self.capture(shared, "navigation-device-share-390"))
        except Exception as exc:
            row.update(status="FAIL", observed="导航链路失败：" + str(exc), error=str(exc))
        self.data["navigation"].append(row)
        self.persist()

        report_url = BASE + "/library/D01"
        page = await self.new_page(390)
        row = {"name": "library_back_reload_share_pdf", "url": report_url,
               "status": "NOT_TESTED", "observed": "", "evidence_class": ACTUAL}
        try:
            await page.goto(BASE + "/library", wait_until="domcontentloaded", timeout=45000)
            await page.goto(report_url, wait_until="domcontentloaded", timeout=45000)
            body = await page.locator("body").inner_text()
            metrics = await self.metrics(page)
            await page.reload(wait_until="domcontentloaded", timeout=45000)
            reload_body = await page.locator("body").inner_text()
            await page.go_back(wait_until="domcontentloaded", timeout=45000)
            back_url = page.url
            shared = await self.new_page(390)
            response = await shared.goto(report_url, wait_until="domcontentloaded", timeout=45000)
            share_body = await shared.locator("body").inner_text()
            failures = []
            if not metrics["pdfLinks"]:
                failures.append("报告页没有可发现的 PDF 链接")
            if "D01" not in reload_body and "Voluson" not in reload_body:
                failures.append("报告刷新后内容改变或身份丢失")
            if "D01" not in share_body and "Voluson" not in share_body:
                failures.append("报告分享重开后内容改变或身份丢失")
            if not back_url.startswith(BASE + "/library"):
                failures.append("报告返回未回研究中心：" + back_url)
            row.update(status="FAIL" if failures else "PASS",
                       observed="；".join(failures) or "研究中心报告刷新、返回、分享重开及 PDF 入口通过",
                       back_url=back_url, http_status=response.status if response else None,
                       pdf_links=metrics["pdfLinks"], toc_links=metrics["tocLinks"],
                       screenshot=await self.capture(shared, "navigation-library-share-390"))
            for link in metrics["pdfLinks"][:1]:
                await self.check_pdf(link["href"])
        except Exception as exc:
            row.update(status="FAIL", observed="研究中心导航链路失败：" + str(exc), error=str(exc))
        self.data["navigation"].append(row)
        self.persist()

    async def check_pdf(self, url: str) -> None:
        row: dict[str, Any] = {"name": "library_pdf", "url": url, "status": "NOT_TESTED",
                               "observed": "", "evidence_class": ACTUAL}
        try:
            response = await self.context.request.get(url, timeout=60000)
            content = await response.body()
            row.update(http_status=response.status, content_type=response.headers.get("content-type", ""),
                       bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
            if response.status != 200 or not content.startswith(b"%PDF"):
                row.update(status="FAIL", observed="PDF 未返回 200 或文件头不是 %PDF")
            else:
                row.update(status="PASS", observed=f"PDF 可下载，{len(content)} 字节，文件头有效")
        except Exception as exc:
            row.update(status="FAIL", observed="PDF 下载失败：" + str(exc), error=str(exc))
        self.data["downloads"].append(row)
        self.persist()

    async def run_entries(self) -> None:
        for name, url in [
            ("founder_profile", FOUNDER), ("repository", REPO),
            ("readme", REPO + "/blob/main/README.md"),
            ("github_pages", PAGES + "/"), ("production", BASE + "/"),
            ("library", BASE + "/library"), ("direct_report", BASE + "/library/D01"),
        ]:
            row = await self.visit(name, url, "entries")
            if name == "github_pages":
                links = row.get("metrics", {}).get("links", [])
                production_links = [x for x in links if "medradar.icu" in x["href"]]
                row["production_links"] = production_links
                if not production_links:
                    row["status"] = "FAIL"
                    row["observed"] += "；GitHub Pages 没有通往正式产品 medradar.icu 的链接"
                    self.persist()

    async def run(self) -> None:
        if async_playwright is None:
            self.data["limitations"].append({"kind": "dependency", "error": "Python Playwright 未安装",
                                             "evidence_class": LIMITED})
            self.persist()
            raise RuntimeError("Install Python Playwright and Chromium to run this audit")
        async with async_playwright() as pw:
            self.browser = await pw.chromium.launch(headless=True)
            try:
                if self.suite in ("all", "core"):
                    await self.run_core()
                if self.suite in ("all", "search"):
                    await self.run_search()
                if self.suite in ("all", "mobile"):
                    await self.run_mobile()
                if self.suite in ("all", "navigation"):
                    await self.run_navigation()
                if self.suite in ("all", "entries"):
                    await self.run_entries()
            finally:
                if self.context is not None:
                    await self.context.close()
                await self.browser.close()
        self.persist()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["all", "core", "search", "mobile", "navigation", "entries"], default="all")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/showcase-001/evidence")
    parser.add_argument("--prefix", default="", help="Screenshot filename prefix, used to preserve separate production baselines")
    args = parser.parse_args()
    audit = Audit(args.output, args.suite, args.prefix)
    try:
        asyncio.run(audit.run())
    except Exception as exc:
        audit.data["limitations"].append({"kind": "runner", "error": str(exc), "evidence_class": LIMITED})
        audit.persist()
        print(f"AUDIT RUNNER ERROR: {exc}", file=sys.stderr)
        return 2
    rows = [row for key in ["pages", "queries", "mobile", "navigation", "entries", "downloads"]
            for row in audit.data[key]]
    failures = sum(row.get("status") == "FAIL" for row in rows)
    warnings = sum(row.get("status") == "WARN" for row in rows)
    print(json.dumps({"result_file": str(args.output / "browser-results.json"),
                      "checks": len(rows), "failures": failures, "warnings": warnings}, ensure_ascii=False))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
