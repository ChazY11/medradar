"""Verify device reading order using current production HTML and worktree CSS.

Run: `MEDRADAR_AUDIT_DIR=/tmp/medradar-v6 python3 verifier/v6/browser.py`.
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

OUT = Path(os.environ.get("MEDRADAR_AUDIT_DIR", "/tmp/medradar-v6"))
OUT.mkdir(parents=True, exist_ok=True)
PAGES = {}
EXPECTED_TEXT = {}
for subject in ("K213799", "K263007"):
    url = f"https://medradar.icu/device?query={subject}&from=search"
    response = requests.get(url, timeout=45)
    response.raise_for_status()
    PAGES[f"/device/{subject}"] = response.text
    EXPECTED_TEXT[subject] = " ".join(BeautifulSoup(response.text, "html.parser").find("main").get_text().split())


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in PAGES:
            data, kind = PAGES[path].encode(), "text/html; charset=utf-8"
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
            for route in PAGES:
                subject = route.rsplit("/", 1)[-1]
                for mode, width, height in (("desktop", 1440, 1000), ("mobile", 390, 844)):
                    if subject != "K213799" and mode == "mobile":
                        continue
                    page = browser.new_page(viewport={"width": width, "height": height})
                    errors, bad = [], []
                    page.on("console", lambda message, target=errors: target.append(message.text)
                            if message.type == "error" else None)
                    page.on("response", lambda response, target=bad: target.append((response.status, response.url))
                            if response.status >= 400 else None)
                    page.goto(f"http://127.0.0.1:{port}{route}", wait_until="networkidle")
                    if not page.locator("main").count():
                        raise AssertionError({"url": page.url, "title": page.title(), "body": page.locator("body").inner_text()[:300]})
                    data = page.evaluate("""() => {
                      const cards = [...document.querySelectorAll('main > .card')];
                      const review = document.querySelector('main > .card:has(a[href="#s1"])');
                      const timeline = cards.find(card => card.querySelector('tbody') && card !== review);
                      const spec = document.querySelector('#s1');
                      const reviewRect = review?.getBoundingClientRect();
                      return {reviewMatches: review ? 1 : 0,
                        reviewTop: reviewRect ? Math.round(reviewRect.top + scrollY) : null,
                        reviewHeight: reviewRect ? Math.round(reviewRect.height) : null,
                        timelineTop: timeline ? Math.round(timeline.getBoundingClientRect().top + scrollY) : null,
                        specTop: spec ? Math.round(spec.getBoundingClientRect().top + scrollY) : null,
                        specBeforeReview: spec && review ? spec.getBoundingClientRect().top < review.getBoundingClientRect().top : false,
                        reviewIsLast: review ? review === document.querySelector('main').lastElementChild : false,
                        lastOtherBottom: review ? Math.max(...[...document.querySelector('main').children]
                          .filter(el => el !== review).map(el => el.getBoundingClientRect().bottom + scrollY)) : null,
                        overflow: document.documentElement.scrollWidth-document.documentElement.clientWidth,
                        mainText: document.querySelector('main').textContent,
                        cards: cards.length};
                    }""")
                    reference = browser.new_page()
                    reference.set_content(PAGES[route], wait_until="domcontentloaded")
                    expected_text = reference.locator("main").text_content() or ""
                    reference.close()
                    text_matches = " ".join(data["mainText"].split()) == " ".join(expected_text.split())
                    record = {"subject": subject, "mode": mode, "errors": errors, "http_errors": bad,
                              "text_matches_production": text_matches,
                              **{key: value for key, value in data.items() if key != "mainText"}}
                    shot = OUT / f"device-{subject}-{mode}-after-v6.png"
                    page.screenshot(path=str(shot), full_page=False)
                    record["screenshot"] = str(shot)
                    records.append(record)
                    print("MEASURED", json.dumps(record, ensure_ascii=False), flush=True)
                    (OUT / "device-v6-browser.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
                    assert text_matches and data["reviewMatches"] == 1 and data["specBeforeReview"]
                    assert data["reviewTop"] >= data["lastOtherBottom"] and data["overflow"] == 0 and not errors and not bad
                    assert data["timelineTop"] < data["reviewTop"]
                    page.close()
            browser.close()
    finally:
        server.shutdown()
    (OUT / "device-v6-browser.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
    print(json.dumps(records, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
