#!/usr/bin/env python3
"""SHOWCASE-001 v15 acceptance runner; appends every invocation to verifier/runs/."""
from __future__ import annotations
import argparse
import base64
import datetime as dt
from html.parser import HTMLParser
import io
from pathlib import Path
import re
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "verifier/runs"
RESULTS = []

def check(name, condition, detail=""):
    RESULTS.append((bool(condition), name, detail))

def run(name, command):
    proc = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=180)
    detail = (proc.stdout + proc.stderr).strip().splitlines()
    check(name, proc.returncode == 0, f"exit={proc.returncode}; " + " | ".join(detail[-3:]))

class Refs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for key in ("href", "src", "srcset"):
            if values.get(key):
                self.refs.append(values[key].split(",")[0].strip().split(" ")[0])

def local_target(readme, raw):
    raw = raw.strip().strip("<>")
    if not raw or raw.startswith(("#", "http://", "https://", "mailto:", "data:")):
        return None
    target = raw.split("#", 1)[0].split("?", 1)[0]
    return (readme.parent / target).resolve() if target else None

def readme_checks():
    for path in (ROOT / "README.md", ROOT / "README.zh-CN.md", ROOT / "README.tr.md"):
        text = path.read_text(encoding="utf-8")
        check(f"{path.name}: positioning", "Medical Device Intelligence" in text)
        check(f"{path.name}: live product", "https://medradar.icu/" in text)
        check(f"{path.name}: Research Center", "https://medradar.icu/library" in text)
        check(f"{path.name}: current banner", "showcase-banner-light.svg" in text and "showcase-banner-dark.svg" in text)
        check(f"{path.name}: no legacy hero", all(x not in text for x in ("docs/assets/brand/banner-dark.png", "RADAR-001", "PRODUCT-001", "+19.2%")))
        check(f"{path.name}: real preview", "product-library-desktop.svg" in text and "showcase-capture-manifest.json" in text)
        check(f"{path.name}: limitations and licence", "KNOWN_LIMITATIONS.md" in text and "PHASE0_REPORT.md" in text and "LICENSE" in text)
        parser = Refs(); parser.feed(text)
        missing = []
        for raw in parser.refs + re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
            target = local_target(path, raw)
            if target is not None and not target.exists():
                missing.append(raw)
        check(f"{path.name}: local links", not missing, ", ".join(missing[:8]))
    english = (ROOT / "README.md").read_text(encoding="utf-8")
    for heading in ("## Live Product", "## Research Center", "## Documentation", "## Product Preview", "## Core Capabilities", "## Real Research Cases", "## Evidence and Methodology", "## Architecture", "## Quick Start", "## Data Sources", "## Contribution", "## Licence", "## Founder"):
        check(f"section {heading}", heading in english)
    for name in ("README.md", "README.zh-CN.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        check(f"{name}: generated status", text.count("BEGIN GENERATED: status") == 1 and text.count("END GENERATED: status") == 1)

def asset_checks():
    from PIL import Image, ImageStat
    for path in (ROOT / "docs/assets/brand/showcase-banner-dark.svg", ROOT / "docs/assets/brand/showcase-banner-light.svg", ROOT / "docs/assets/brand/social-preview.svg", ROOT / "docs/assets/architecture/product-flow.svg"):
        try:
            root = ET.parse(path).getroot()
            check(f"{path.name}: accessible XML", root.find("{http://www.w3.org/2000/svg}title") is not None and root.find("{http://www.w3.org/2000/svg}desc") is not None)
        except Exception as exc:
            check(f"{path.name}: accessible XML", False, str(exc))
    check("architecture Illustration", "Illustration" in (ROOT / "docs/assets/architecture/product-flow.svg").read_text())
    path = ROOT / "docs/assets/screenshots/product-library-desktop.svg"
    try:
        root = ET.parse(path).getroot()
        node = root.find("{http://www.w3.org/2000/svg}image")
        raw = base64.b64decode(node.attrib["href"].split("base64,", 1)[1], validate=True)
        with Image.open(io.BytesIO(raw)) as image:
            check("production preview dimensions", image.size == (1000, 694), str(image.size))
            check("production preview non-blank", max(ImageStat.Stat(image.convert("RGB")).var) > 20)
        check("preview processing disclosed", "resized and JPEG-compressed" in path.read_text(encoding="utf-8"))
    except Exception as exc:
        check("production preview readable", False, str(exc))
    social = ET.parse(ROOT / "docs/assets/brand/social-preview.svg").getroot()
    check("social dimensions", social.attrib.get("width") == "1280" and social.attrib.get("height") == "640")

def pages_checks():
    index = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    check("immediate product redirect", '<meta http-equiv="refresh" content="0; url=https://medradar.icu/">' in index)
    check("Research Center fallback", 'href="https://medradar.icu/library"' in index)
    for rel in ("research/index.html", "platform/index.html", "explore/index.html", "documentation/index.html", "dashboard.html", "report.html", "metrics.json"):
        check(f"stable path {rel}", (ROOT / "docs" / rel).is_file() and f'href="{rel}"' in index)
    check("no legacy portfolio hero", "+19.2%" not in index and "375,378 events" not in index)
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    check("current package homepage", 'Homepage = "https://medradar.icu/"' in pyproject)
    check("old package homepage removed", 'Homepage = "https://chazy11.github.io/medradar/"' not in pyproject)

def external_checks():
    urls = ("https://medradar.icu/", "https://medradar.icu/library", "https://medradar.icu/sources", "https://medradar.icu/library/B01", "https://medradar.icu/library/A01", "https://medradar.icu/library/D01", "https://medradar.icu/library/E01", "https://chazy11.github.io/medradar/research/", "https://chazy11.github.io/medradar/explore/", "https://github.com/ChazY11", "https://github.com/ChazY11/medradar")
    for url in urls:
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "MedRadar-SHOWCASE-001-Verifier"})
            with urllib.request.urlopen(request, timeout=45) as response:
                check(f"external {url}", 200 <= response.status < 400, f"HTTP {response.status}")
        except Exception as exc:
            check(f"external {url}", False, str(exc))

def write_run(command, exit_code, started):
    RUNS.mkdir(parents=True, exist_ok=True)
    passed = sum(ok for ok, _, _ in RESULTS); failed = len(RESULTS) - passed
    with (RUNS / "showcase-001-v15.log").open("a", encoding="utf-8") as handle:
        handle.write(f"\n[{started}] command={command}\n")
        for ok, name, detail in RESULTS:
            handle.write(f"{'PASS' if ok else 'FAIL'} | {name}" + (f" | {detail}" if detail else "") + "\n")
        handle.write(f"SUMMARY passed={passed} failed={failed} exit_code={exit_code}\n")

def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--external", action="store_true"); args = parser.parse_args()
    started = dt.datetime.now(dt.timezone.utc).isoformat(); command = "python3 verifier/v15/verify.py" + (" --external" if args.external else ""); exit_code = 1
    try:
        readme_checks(); asset_checks(); pages_checks()
        run("site freshness", [sys.executable, "tools/site/build_site.py", "--check"])
        run("asset freshness", [sys.executable, "tools/homepage/build_showcase_assets.py", "--check"])
        run("governance freshness", [sys.executable, "tools/governance/gen_views.py", "--check"])
        run("tool index freshness", [sys.executable, "tools/governance/gen_tool_index.py", "--check"])
        run("brand regressions", [sys.executable, "-m", "unittest", "tests.test_showcase_brand", "tests.test_site", "tests.test_release", "tests.governance.test_zh_readme_is_generated"])
        if args.external:
            external_checks()
        exit_code = 0 if all(ok for ok, _, _ in RESULTS) else 1
    except Exception as exc:
        check("unhandled exception", False, repr(exc))
    finally:
        write_run(command, exit_code, started)
    passed = sum(ok for ok, _, _ in RESULTS); failed = len(RESULTS) - passed
    for ok, name, detail in RESULTS:
        if not ok:
            print(f"FAIL {name}: {detail}")
    print(f"SHOWCASE-001 v15: {passed} passed, {failed} failed")
    return exit_code

if __name__ == "__main__":
    raise SystemExit(main())
