#!/usr/bin/env python3
"""Capture genuine MedRadar production previews and rasterise the social asset.

Only public browser reads are made. No content, CSS, data or server state changes.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

import cairosvg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/assets/screenshots"
SOCIAL_SVG = ROOT / "docs/assets/brand/social-preview.svg"
SOCIAL_PNG = ROOT / "docs/assets/brand/social-preview.png"
MANIFEST = OUT / "showcase-capture-manifest.json"
CAPTURES = (
    ("https://medradar.icu/library", 1440, 1000, "product-library-desktop.png"),
    ("https://medradar.icu/", 1440, 1000, "product-home-desktop.png"),
    ("https://medradar.icu/", 390, 844, "product-home-mobile.png"),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    captured_at = dt.datetime.now(dt.timezone.utc).isoformat()
    records = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            for url, width, height, name in CAPTURES:
                page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
                try:
                    response = page.goto(url, wait_until="networkidle", timeout=90_000)
                    if response is None or not response.ok:
                        raise RuntimeError(f"capture refused: {url} returned {response.status if response else 'no response'}")
                    if page.url.rstrip("/") != url.rstrip("/"):
                        raise RuntimeError(f"unexpected redirect: {url} -> {page.url}")
                    target = OUT / name
                    page.screenshot(path=str(target), full_page=False, animations="disabled")
                    records.append({"file": target.relative_to(ROOT).as_posix(), "source_url": url, "final_url": page.url, "viewport": {"width": width, "height": height}, "sha256": sha256(target)})
                finally:
                    page.close()
        finally:
            browser.close()
    cairosvg.svg2png(url=str(SOCIAL_SVG), write_to=str(SOCIAL_PNG), output_width=1280, output_height=640)
    manifest = {"schema": "medradar.showcase.capture.v1", "captured_at": captured_at, "method": "Playwright Chromium viewport screenshots; no injected CSS, data or compositing", "captures": records, "social_preview": {"file": SOCIAL_PNG.relative_to(ROOT).as_posix(), "source_svg": SOCIAL_SVG.relative_to(ROOT).as_posix(), "width": 1280, "height": 640, "sha256": sha256(SOCIAL_PNG)}}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
