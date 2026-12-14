#!/usr/bin/env python3
"""Real Chromium checks for the integrated frontend; production HTML is read only for CSS-only slices."""
from __future__ import annotations

import datetime as dt
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import sys
import traceback
from threading import Thread

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from medradar.radar.front import first_screen  # noqa: E402
from medradar.radar.pages import layout  # noqa: E402
from medradar.radar.research_experience import render_index, render_report  # noqa: E402
from medradar.radar.theme import CSS  # noqa: E402

OUT = Path(os.environ.get("MEDRADAR_AUDIT_DIR", "/tmp/medradar-v11"))
OUT.mkdir(parents=True, exist_ok=True)
ROUTES: dict[str, str] = {}


def fetch(route: str, url: str) -> None:
    response = requests.get(url, timeout=45)
    response.raise_for_status()
    ROUTES[route] = response.text


def local_pages() -> None:
    ROUTES["/"] = first_screen()
    rows = [
        {"subject": "P200029", "title": "TheraSphere Y-90 Glass Microspheres System",
         "generated_at": "2026-12-14", "facts_count": 7, "gaps_count": 4, "evidence_count": 5},
        {"subject": "K213799", "title": "N Series Patient Monitors",
         "generated_at": "2026-12-13", "facts_count": 3, "gaps_count": 0, "evidence_count": 2},
        {"subject": "K1", "title": "Empty record", "generated_at": "2026-12-12",
         "facts_count": 0, "gaps_count": 1, "evidence_count": 0},
    ]
    ROUTES["/research"] = layout(title="研究记录", active="research",
                                  body=render_index(rows, total=402, limit=50))
    payload = {"subject": "P200029", "title": "TheraSphere Y-90 Glass Microspheres System",
               "generated_at": "2026-12-14", "facts_count": 1, "gaps_count": 1, "evidence_count": 1,
               "sections": [{"id": "regulatory_basis", "title": "监管依据", "status": "present",
                             "facts": ["FDA 原件可追溯"], "evidence": [{
                                 "table": "fda_document", "key": "P200029", "document_id": "P200029B",
                                 "source_url": "https://www.accessdata.fda.gov/cdrh_docs/pdf20/P200029B.pdf",
                                 "section_name": "V. Device Description", "parameter": "粒径",
                                 "value": "15–35", "unit": "μm", "sentence": "The microspheres are 15–35 μm."}]},
                            {"id": "papers", "title": "论文", "status": "unknown", "facts": [],
                             "evidence": [], "gap": "尚未建立可确认的产品级关联"}]}
    ROUTES["/research/P200029"] = layout(title="TheraSphere", active="research", body=render_report(payload))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ROUTES:
            data, kind = ROUTES[path].encode(), "text/html; charset=utf-8"
        elif path == "/static/app.css":
            data, kind = CSS.encode(), "text/css; charset=utf-8"
        elif path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def text_of(source: str) -> str:
    return " ".join(BeautifulSoup(source, "html.parser").find("main").get_text().split())


def run() -> list[dict]:
    fetch("/daily", "https://medradar.icu/daily")
    fetch("/device/K213799", "https://medradar.icu/device?query=K213799&from=search")
    local_pages()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    records: list[dict] = []
    try:
        with sync_playwright() as playwright:
            kwargs = {"headless": True}
            if shutil.which("chromium"):
                kwargs["executable_path"] = shutil.which("chromium")
            browser = playwright.chromium.launch(**kwargs)
            for route, width, height in (("/", 1440, 1000), ("/", 390, 844),
                                         ("/research", 390, 844), ("/research/P200029", 390, 844),
                                         ("/daily", 390, 844), ("/device/K213799", 390, 844)):
                page = browser.new_page(viewport={"width": width, "height": height},
                                        java_script_enabled=route not in {"/daily", "/device/K213799"})
                errors, bad = [], []
                page.on("console", lambda message, target=errors: target.append(message.text)
                        if message.type == "error" else None)
                page.on("response", lambda response, target=bad: target.append((response.status, response.url))
                        if response.status >= 400 else None)
                if route == "/":
                    events = {"total": 2, "by_type": {"patent": 1, "product_launch": 1}, "items": [
                        {"event_type": "patent", "label": "专利", "title": "Old patent",
                         "url": "https://patents.google.com/patent/US11457905B2", "importance": 0.6,
                         "detected_at": "2026-12-14T08:00:00Z", "date": "2022-10-04"},
                        {"event_type": "product_launch", "label": "产品动态", "title": "Stryker clearance",
                         "url": "https://example.org/product", "importance": 0.35,
                         "detected_at": "2026-12-14T07:00:00Z", "date": "2026-12-13",
                         "source_published_at": "2026-12-14"}]}
                    page.route("**/api/radar/events?*", lambda r: r.fulfill(json=events))
                    page.route("**/api/radar/feed?*", lambda r: r.fulfill(json={"total": 0, "items": []}))
                page.goto(f"http://127.0.0.1:{port}{route}", wait_until="networkidle")
                data = page.evaluate("""() => ({
                  overflow: document.documentElement.scrollWidth-document.documentElement.clientWidth,
                  text: document.querySelector('main')?.textContent || '',
                  title: document.title})""")
                record = {"route": route, "viewport": [width, height], "overflow": data["overflow"],
                          "errors": errors, "http_errors": bad}
                assert data["overflow"] == 0 and not errors and not bad, record
                if route == "/":
                    lead = page.locator("[data-front-lead]").inner_text()
                    assert "Stryker clearance" in lead and "Old patent" not in lead
                    assert "发布 2026-12-14" in lead and "首次发现" in lead
                    record["lead"] = lead
                elif route == "/research":
                    assert "共有 402 份研究记录" in page.locator("main").inner_text()
                    page.locator("#research-index-query").fill("P200029")
                    assert page.locator(".research-index-row:visible").count() == 1
                    page.locator("#research-index-query").fill("NO-SUCH-RECORD")
                    assert page.locator(".research-index-row:visible").count() == 0
                    assert page.locator(".research-index-no-result").is_visible()
                    page.locator("#research-index-query").fill("")
                    assert page.locator(".research-index-row:visible").count() == 3
                    page.locator('[data-mode="evidence"]').click()
                    assert page.locator(".research-index-row:visible").count() == 2
                    record["filters"] = "search, empty, clear and evidence mode passed"
                elif route == "/research/P200029":
                    assert page.locator(".research-source-link").count() == 1
                    assert "15–35" in data["text"] and "尚未建立可确认的产品级关联" in data["text"]
                    record["chapters"] = page.locator(".research-section").count()
                elif route == "/daily":
                    assert " ".join(data["text"].split()) == text_of(ROUTES[route])
                    first = page.locator("ol.daily-list > li").first.bounding_box()
                    assert first and round(first["y"]) <= 760, first
                    assert page.locator("ol.daily-list > li").count() > 0
                    record["first_item_y"] = round(first["y"])
                    page.locator(".nav-more > summary").click()
                    record["mobile_nav_links"] = page.locator(".nav-more-list a:visible").count()
                    expected_nav = len(BeautifulSoup(ROUTES[route], "html.parser").select(".nav-more-list a"))
                    assert expected_nav > 0 and record["mobile_nav_links"] == expected_nav
                    record["expected_nav_links"] = expected_nav
                elif route == "/device/K213799":
                    actual_text = " ".join(data["text"].split())
                    # Compare after the same HTML parser recovery on both sides. This production page contains
                    # malformed table markup; BeautifulSoup and Chromium order those text nodes differently.
                    reference = browser.new_page(java_script_enabled=False)
                    reference.set_content(ROUTES[route], wait_until="domcontentloaded")
                    expected_text = " ".join((reference.locator("main").text_content() or "").split())
                    reference.close()
                    if actual_text != expected_text:
                        first_difference = next((i for i, pair in enumerate(zip(actual_text, expected_text))
                                                 if pair[0] != pair[1]), min(len(actual_text), len(expected_text)))
                        raise AssertionError({"first_difference": first_difference,
                                              "actual": actual_text[max(0, first_difference - 80):first_difference + 160],
                                              "expected": expected_text[max(0, first_difference - 80):first_difference + 160],
                                              "actual_length": len(actual_text), "expected_length": len(expected_text)})
                    positions = page.evaluate("""() => {
                      const review = document.querySelector('main > .card:has(a[href="#s1"])');
                      const others = [...document.querySelector('main').children].filter(el => el !== review);
                      return {reviews: review ? 1 : 0,
                        reviewTop: review.getBoundingClientRect().top + scrollY,
                        lastOtherBottom: Math.max(...others.map(el => el.getBoundingClientRect().bottom + scrollY))};
                    }""")
                    assert positions["reviews"] == 1
                    assert positions["reviewTop"] >= positions["lastOtherBottom"]
                    record.update(positions)
                name = route.strip("/").replace("/", "-") or "home"
                page.screenshot(path=str(OUT / f"{name}-{width}.png"), full_page=False)
                records.append(record)
                page.close()
            browser.close()
    finally:
        server.shutdown()
    return records


def main() -> int:
    code = 0
    try:
        values: object = run()
    except Exception as error:
        code = 1
        values = {"error": f"{type(error).__name__}: {error}", "traceback": traceback.format_exc()}
    record = {"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
              "command": [sys.executable, *sys.argv], "exit_code": code, "values": values}
    destination = ROOT / "verifier" / "runs" / "total-asset-integration-browser-v11.log"
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
