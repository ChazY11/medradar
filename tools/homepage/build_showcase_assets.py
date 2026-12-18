#!/usr/bin/env python3
"""Build the deterministic SHOWCASE-001 vector assets (stdlib only).

The artwork is original, contains no third-party marks and makes no numerical
claims. Run with --check to detect stale committed assets.
"""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BRAND = ROOT / "docs" / "assets" / "brand"
ARCH = ROOT / "docs" / "assets" / "architecture"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"


def radar(x: int, y: int, color: str) -> str:
    return f'''<g transform="translate({x} {y})" fill="none" stroke="{color}" stroke-linecap="round">
<circle r="174" stroke-opacity=".08"/><circle r="126" stroke-opacity=".12"/><circle r="78" stroke-opacity=".18"/>
<path d="M0-126A126 126 0 0 1 126 0M0-78A78 78 0 0 0-78 0" stroke-opacity=".55"/>
<path d="M0 0L145-87" stroke-opacity=".65"/><path d="M0 0L174 0A174 174 0 0 0 145-87Z" fill="{color}" fill-opacity=".045" stroke="none"/>
<circle r="7" fill="{color}" stroke="none"/><circle cx="72" cy="-52" r="5" fill="{color}" stroke="none"/>
<circle cx="-93" cy="44" r="4" fill="{color}" fill-opacity=".7" stroke="none"/><circle cx="41" cy="104" r="3" fill="{color}" fill-opacity=".55" stroke="none"/>
</g>'''


def banner(dark: bool) -> str:
    bg = "#071426" if dark else "#F4F8FC"
    ink = "#F3F7FC" if dark else "#0A1B30"
    muted = "#A9BDD2" if dark else "#4E647C"
    line = "#29445F" if dark else "#D5E1EC"
    blue = "#75BDFF" if dark else "#1673C5"
    label = "MEDICAL DEVICE INTELLIGENCE"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="520" viewBox="0 0 1600 520" role="img" aria-labelledby="title desc">
<title id="title">MedRadar — Medical Device Intelligence</title>
<desc id="desc">Original MedRadar banner: proactive, evidence-linked intelligence for medical-device R&amp;D, product and strategy teams.</desc>
<rect width="1600" height="520" fill="{bg}"/>
<path d="M0 439H1600M1040 0V520" stroke="{line}" stroke-opacity=".55"/>
<g transform="translate(112 82)">{radar(0, 0, blue)}</g>
<text x="112" y="112" fill="{blue}" font-family="{MONO}" font-size="17" letter-spacing="3.2">{label}</text>
<text x="108" y="244" fill="{ink}" font-family="{FONT}" font-size="94" font-weight="720" letter-spacing="-3">MedRadar</text>
<text x="112" y="313" fill="{ink}" font-family="{FONT}" font-size="34" font-weight="560">See what is changing. Trace why it matters.</text>
<text x="112" y="374" fill="{muted}" font-family="{FONT}" font-size="23">Proactive technology intelligence for medical-device R&amp;D, product and strategy teams.</text>
<text x="112" y="478" fill="{muted}" font-family="{MONO}" font-size="16">REGULATORY EVIDENCE  /  PRODUCT EVOLUTION  /  DEEP RESEARCH</text>
<g transform="translate(1310 259)">{radar(0, 0, blue)}</g>
<g fill="{blue}"><circle cx="1138" cy="141" r="4"/><circle cx="1452" cy="366" r="4"/><circle cx="1190" cy="394" r="3"/></g>
<path d="M1138 141L1241 201M1452 366L1377 320M1190 394L1244 323" stroke="{blue}" stroke-opacity=".3"/>
</svg>
'''


def social() -> str:
    return (
        banner(True)
        .replace(
            'width="1600" height="520" viewBox="0 0 1600 520"',
            'width="1280" height="640" viewBox="0 -140 1600 800"',
        )
        .replace(
            '<rect width="1600" height="520" fill="#071426"/>',
            '<rect x="0" y="-140" width="1600" height="800" fill="#071426"/>',
        )
    )


def architecture() -> str:
    columns = [
        ("01", "PUBLIC EVIDENCE", ["FDA regulatory records", "Trials &amp; corporate filings", "Papers &amp; patent publications"]),
        ("02", "EVIDENCE LAYER", ["Product &amp; company identity", "Dates, provenance &amp; limitations", "Cross-source associations"]),
        ("03", "INTELLIGENCE", ["Daily change discovery", "Device &amp; company research", "Technology evolution"]),
        ("04", "DECISION SURFACES", ["Live product", "Research Center", "Exports &amp; read-only APIs"]),
    ]
    parts = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="560" viewBox="0 0 1400 560" role="img" aria-labelledby="title desc">
<title id="title">MedRadar product architecture</title>
<desc id="desc">Illustration of the implemented flow from public evidence through identity and provenance to intelligence and decision surfaces.</desc>
<rect width="1400" height="560" fill="#F7FAFD"/>
<text x="60" y="66" font-family="{MONO}" font-size="16" letter-spacing="2.5" fill="#1673C5">IMPLEMENTED PRODUCT FLOW · ILLUSTRATION</text>
<text x="60" y="116" font-family="{FONT}" font-size="34" font-weight="650" fill="#0A1B30">Evidence stays attached to every research path.</text>''']
    for i, (number, title, lines) in enumerate(columns):
        x = 60 + i * 330
        parts.append(f'''<g>
<rect x="{x}" y="164" width="290" height="310" rx="12" fill="#FFFFFF" stroke="#D5E1EC"/>
<text x="{x+24}" y="207" font-family="{MONO}" font-size="15" fill="#1673C5">{number}</text>
<text x="{x+24}" y="247" font-family="{MONO}" font-size="15" font-weight="600" fill="#0A1B30">{title}</text>
<path d="M{x+24} 272H{x+266}" stroke="#D5E1EC"/>''')
        for j, line in enumerate(lines):
            parts.append(f'<text x="{x+24}" y="{316+j*48}" font-family="{FONT}" font-size="18" fill="#4E647C">{line}</text>')
        parts.append('</g>')
        if i < 3:
            parts.append(f'<path d="M{x+298} 319H{x+322}" stroke="#1673C5" stroke-width="2"/><path d="M{x+316} 313L{x+322} 319L{x+316} 325" fill="none" stroke="#1673C5" stroke-width="2"/>')
    parts.append(f'<text x="60" y="522" font-family="{FONT}" font-size="16" fill="#4E647C">Coverage and validation vary by source. Unavailable evidence and known gaps remain visible.</text></svg>')
    return "\n".join(parts) + "\n"


def outputs() -> dict[Path, str]:
    return {
        BRAND / "showcase-banner-dark.svg": banner(True),
        BRAND / "showcase-banner-light.svg": banner(False),
        BRAND / "social-preview.svg": social(),
        ARCH / "product-flow.svg": architecture(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stale = []
    for path, content in outputs().items():
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stale.append(str(path.relative_to(ROOT)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
            print(f"wrote {path.relative_to(ROOT)}")
    if stale:
        print("stale assets: " + ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
