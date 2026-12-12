"""Verify daily mobile reading against current production HTML and the worktree CSS.

Run: `MEDRADAR_AUDIT_DIR=/tmp/medradar-v5 python3 verifier/v5/browser.py`.
No content fixture is used. Network access is required only to read the current public production brief.
"""
from __future__ import annotations

from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from threading import Thread
import json
import os
import sys

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

ROOT = Path(os.environ.get("MEDRADAR_ROOT", str(Path(__file__).resolve().parents[2])))
sys.path.insert(0, str(ROOT))
from medradar.radar.theme import CSS  # noqa: E402

OUT = Path(os.environ.get("MEDRADAR_AUDIT_DIR", "/tmp/medradar-v5"))
OUT.mkdir(parents=True, exist_ok=True)
response = requests.get("https://medradar.icu/daily", timeout=45)
response.raise_for_status()
source = response.text
production_text = " ".join(BeautifulSoup(source, "html.parser").find("main").get_text().split())


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/daily":
            data, kind = source.encode(), "text/html; charset=utf-8"
        elif path == "/static/app.css":
            data, kind = CSS.encode(), "text/css"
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


def main() -> int:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    records = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            for mode, width, height in (("desktop", 1440, 1000), ("mobile", 390, 844)):
                page = browser.new_page(viewport={"width": width, "height": height})
                errors, bad = [], []
                page.on("console", lambda message, target=errors: target.append(message.text)
                        if message.type == "error" else None)
                page.on("response", lambda response, target=bad: target.append((response.status, response.url))
                        if response.status >= 400 else None)
                page.goto(f"http://127.0.0.1:{port}/daily", wait_until="networkidle")
                data = page.evaluate("""() => {
                  const first = document.querySelector('ol.daily-list > li');
                  return {firstContent: Math.round(first.getBoundingClientRect().top),
                    viewport: innerHeight,
                    overflow: document.documentElement.scrollWidth-document.documentElement.clientWidth,
                    mainText: document.querySelector('main').textContent,
                    listItems: document.querySelectorAll('ol.daily-list > li').length};
                }""")
                text_matches = " ".join(data["mainText"].split()) == production_text
                shot = OUT / f"daily-{mode}-after-v5.png"
                page.screenshot(path=str(shot), full_page=False)
                record = {"mode": mode, "errors": errors, "http_errors": bad, "screenshot": str(shot),
                          "text_matches_production": text_matches, **{key: value for key, value in data.items()
                          if key != "mainText"}}
                records.append(record)
                assert text_matches and not errors and not bad and data["overflow"] == 0
                assert data["listItems"] > 0
                if mode == "mobile":
                    assert data["firstContent"] <= 760, data["firstContent"]
                    page.locator(".daily-filter button").nth(2).click()
                    visible = page.locator("ol.daily-list > li:visible").count()
                    records.append({"mode": "filter", "visible": visible,
                                    "pressed": page.locator(".daily-filter button").nth(2).get_attribute("aria-pressed")})
                    assert visible > 0
                    page.locator(".nav-more > summary").click()
                    links = page.locator(".nav-more-list a:visible").count()
                    overflow = page.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
                    records.append({"mode": "mobile-menu", "open": True, "visibleLinks": links, "overflow": overflow})
                    assert links == 9 and overflow == 0
                page.close()
            browser.close()
    finally:
        server.shutdown()
    (OUT / "daily-v5-browser.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
    print(json.dumps(records, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
