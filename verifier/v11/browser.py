#!/usr/bin/env python3
"""Browser acceptance against a freshly started local app; append every outcome to v11 runs."""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
import sys
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8765")
    args = parser.parse_args()
    values: dict = {"version": "v11", "check": "cold-start-real-http-browser", "checks": {}, "metrics": {}}
    errors: list[str] = []
    try:
        for _ in range(50):
            try:
                with urllib.request.urlopen(args.base + "/device?query=ETHICON%204000", timeout=2) as response:
                    if response.status == 200:
                        break
            except Exception:
                pass
        else:
            raise RuntimeError("server did not become ready")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path="/usr/bin/chromium", headless=True,
                                                args=["--no-sandbox"])
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.on("console", lambda message: errors.append(
                "console:" + message.text + " @" + str(message.location.get("url", "")))
                    if message.type == "error" else None)
            page.on("pageerror", lambda error: errors.append("page:" + str(error)))
            page.on("response", lambda response: errors.append(
                f"http:{response.status}:{response.url}") if response.status >= 400 else None)
            page.goto(args.base + "/device?" + urllib.parse.urlencode({"query": "强生 45mm 电动吻合器"}),
                      wait_until="networkidle")
            checks = values["checks"]
            checks["composite_candidate"] = (page.locator("article.card").count() == 1
                                              and page.get_by_text("查询理解", exact=True).is_visible())
            checks["three_45mm_models"] = all(page.get_by_text(model, exact=True).count()
                                               for model in ("EC3DT45C", "EC3DT45S", "EC3DT45L"))
            values["metrics"]["desktop_overflow"] = page.evaluate(
                "document.documentElement.scrollWidth-document.documentElement.clientWidth")
            values["metrics"]["desktop_resources"] = page.evaluate(
                "performance.getEntriesByType('resource').length")
            page.screenshot(path=str(ROOT / "verifier/runs/product-identity-v11-desktop.png"), full_page=True)
            page.locator("a", has_text="EC3DT45L").first.click()
            page.wait_for_load_state("networkidle")
            checks["exact_model_click"] = ("EC3DT45L" in page.url and "K252739" in page.content()
                                            and "没有找到" not in page.content())
            page.goto(args.base + "/device?query=P230035S008", wait_until="networkidle")
            checks["supplement_source"] = page.locator('a[href*="id=P230035S008"]').count() == 1
            checks["supplement_timeline"] = ("FDA 补充批准" in page.content()
                                              and "进入 UDI 注册表" not in page.content())
            checks["supplement_source_near_title"] = page.evaluate(
                "document.querySelector('h1').nextElementSibling.textContent.includes('FDA 本次审批')")
            page.screenshot(path=str(ROOT / "verifier/runs/product-identity-v11-supplement.png"), full_page=True)
            mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
            mobile.on("console", lambda message: errors.append("mobile-console:" + message.text)
                      if message.type == "error" else None)
            mobile.on("pageerror", lambda error: errors.append("mobile-page:" + str(error)))
            mobile.goto(args.base + "/device?query=ETHICON%204000", wait_until="networkidle")
            checks["family_two_candidates"] = mobile.locator("article.card").count() == 2
            values["metrics"]["mobile_overflow"] = mobile.evaluate(
                "document.documentElement.scrollWidth-document.documentElement.clientWidth")
            checks["mobile_no_overflow"] = values["metrics"]["mobile_overflow"] <= 1
            mobile.screenshot(path=str(ROOT / "verifier/runs/product-identity-v11-mobile.png"), full_page=True)
            browser.close()
        values["checks"]["zero_console_or_http_errors"] = not errors
        values["errors"] = errors
        values["passed"] = all(values["checks"].values())
    except Exception as error:
        values["passed"] = False
        values["errors"] = errors + [f"{type(error).__name__}: {error}"]
    record = {"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
              "command": [sys.executable, *sys.argv], "exit_code": 0 if values["passed"] else 1,
              "values": values}
    with (ROOT / "verifier/runs/product-identity-breakthrough-v11.txt").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
