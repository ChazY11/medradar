#!/usr/bin/env python3
"""OCR the scanned 510(k) summaries whose PDFs carry no text layer.

Round 632. Why this exists
--------------------------
Rounds 24–27 established the shape of this corpus, all with measurements:

* 78 sidecars say `has_text_layer: false` — a **scan**, produced by `ScanSnap` / `Adobe PDF Scan Library`;
* another 553 were mislabelled `true` by the old length-only check, and their text is binary noise
  (`ä¾ Öî¼7¬Ûê…`);
* `pdftotext` independently returns 4 characters for `K102000.pdf`, so there genuinely is no text layer;
* **`tesseract 5.3.4` is on this box**, and six seconds on page 2 of that file returns
  `Trade/Device Name: Imagys`, `Regulation Number: 21 CFR 892.2050`, `Product Code: LLZ`.

That is the answer to 「这个产品是什么，怎么工作的」 for documents that currently show nothing but
「正文读出来是二进制噪声」. The page sentence is honest, but it is not content.

**What OCR is, evidentially.** It is not the manufacturer's text and not FDA's text: it is a machine reading
of a picture of the page. `text_source` is therefore set to `"ocr"` and the record keeps the page count and
DPI, so the page can label it. Per the founder's evidence rules this belongs at the weaker end — an OCR'd
sentence with a wrong digit is worse than no sentence, and a reader must be able to tell which they have.

What it does
------------
For each sidecar that `status == "text"`, has no `sections`, and whose PDF has no usable text layer:

1. download the PDF from its recorded `url` (cached under `--cache`);
2. `pdftoppm` the first `--pages` pages to PNG at `--dpi`;
3. `tesseract --psm 6` each page;
4. `split_sections` the reading;
5. write `sections`, `text_source="ocr"`, `sections_parser_version`, `ocr_pages`, `ocr_dpi` back, with
   `.bak-before-632`.

`--dry` changes nothing, `--limit` bounds one run (a full sweep is ~5.7 hours at 6 s/page), and a sidecar that
already has sections is skipped so a re-run is a no-op.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
except (AttributeError, ValueError):  # pragma: no cover
    pass

from medradar.radar.documents import SECTION_PARSER_VERSION, split_sections  # noqa: E402

BACKUP_SUFFIX = ".bak-before-632"
USER_AGENT = "medradar-ocr/1 (+https://medradar.icu)"
PDFTOPPM = "/usr/bin/pdftoppm"
TESSERACT = "/usr/bin/tesseract"


def _needs_ocr(payload: dict, text_path: Path | None = None) -> bool:
    """True when the stored text cannot be read as prose, whatever `has_text_layer` claims.

    Round 635. The first version trusted `pdf.has_text_layer`, and that flag was wrong for **553** documents:
    the old length-only check in `pdf.py` called 433 bytes of `\\x14\\xc3\\x93!\\xc3\\x87…` a text layer.
    Measured 2026-12-10 on `K100011` (`Creator: ScandAll PRO`, five pages, `pdftotext` returns 5 characters),
    whose page currently shows 「二进制噪声」. So the decision is made from the text itself.
    """
    if payload.get("sections") and payload.get("text_source") != "ocr":
        return False
    if payload.get("status") != "text":
        return False
    # A PDF-portfolio notice is a container we cannot OCR into a summary; skip it.
    if text_path is not None:
        try:
            sample = text_path.read_text(encoding="utf-8", errors="replace")[:4000]
        except OSError:
            sample = ""
        if sample and len(sample) <= 1000 and "pdf portfolio" in sample.lower():
            return False
    if payload.get("text_source") == "ocr":
        # A previous run *claimed* to read it. Round 638: **that claim can be false.** Measured 2026-12-10 on
        # `K183332`, whose `.txt` is the 90-byte PDF-portfolio notice and whose sidecar says
        # `text_source: "ocr"` — an earlier version of this tool set the field before it had any text to write.
        # Trusting the label skips that file forever. So the label is checked against what was actually stored:
        # under 200 bytes is not a reading of anything.
        if text_path is not None:
            try:
                size = text_path.stat().st_size
            except OSError:
                return False
            # A real OCR write carries ocr_pages/ocr_dpi provenance; a short OCR text (e.g.
            # K161679, 94 chars) is already read and must not be retried every run. An old
            # bare text_source=ocr claim (<200 bytes, no provenance) keeps the old retry rule.
            if (payload.get("ocr_pages") and size > 0) or size >= 200:
                return False
        else:
            return False
    if not (payload.get("pdf") or {}).get("has_text_layer"):
        return True
    # Claimed a text layer: check whether the text is actually readable, using the same ASCII rule as
    # `device_view`.
    if text_path is None:
        return False
    try:
        sample = text_path.read_text(encoding="utf-8", errors="replace")[:4000]
    except OSError:
        return False
    if len(sample) < 200:
        return True
    letters = sum(1 for ch in sample if ch.isascii() and ch.isalpha())
    return (letters / len(sample)) < 0.45


def _cached_pdf(url: str, cache: Path) -> Path | None:
    """Download once. The name is the URL's last segment, which is the K number's PDF."""
    if not url:
        return None
    target = cache / url.rsplit("/", 1)[-1]
    if target.is_file() and target.stat().st_size > 1000:
        return target
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            body = response.read()
    except Exception:  # noqa: BLE001 - a missing PDF is a fact to report, not a crash
        return None
    if len(body) < 1000:
        return None
    target.write_bytes(body)
    return target


def _ocr_pdf(pdf: Path, *, pages: int, dpi: int, workdir: Path) -> str:
    if not Path(PDFTOPPM).is_file() or not Path(TESSERACT).is_file():
        return ""
    prefix = workdir / "page"
    try:
        subprocess.run([PDFTOPPM, "-f", "1", "-l", str(pages), "-r", str(dpi), "-png",
                        str(pdf), str(prefix)],
                       capture_output=True, timeout=300, check=False)
    except subprocess.SubprocessError:
        return ""
    pieces = []
    for image in sorted(workdir.glob("page*.png")):
        try:
            result = subprocess.run([TESSERACT, str(image), "-", "--psm", "6"],
                                    capture_output=True, timeout=180, check=False)
        except subprocess.SubprocessError:
            continue
        pieces.append(result.stdout.decode("utf-8", "replace"))
    return "\n".join(piece for piece in pieces if piece.strip())


def ocr_one(sidecar: Path, *, cache: Path, pages: int, dpi: int, dry: bool) -> str:
    try:
        payload = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "skipped"
    if not _needs_ocr(payload, sidecar.with_suffix(".txt")):
        return "skipped"

    pdf = _cached_pdf(str(payload.get("url") or ""), cache)
    if pdf is None:
        return "no_pdf"

    workdir = Path(tempfile.mkdtemp(prefix="medradar-ocr-"))
    try:
        text = _ocr_pdf(pdf, pages=pages, dpi=dpi, workdir=workdir)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    if not text.strip():
        return "empty_ocr"

    sections = split_sections(text)

    if not dry:
        backup = sidecar.with_suffix(sidecar.suffix + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(sidecar, backup)
        payload["sections"] = sections
        # **`ocr`, not `text`**: this is a machine reading of a picture, not the manufacturer's characters.
        payload["text_source"] = "ocr"
        payload["sections_parser_version"] = SECTION_PARSER_VERSION
        payload["ocr_pages"] = pages
        payload["ocr_dpi"] = dpi
        payload["text_chars"] = len(text)
        sidecar.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        # Round 635. **The reading has to become the `.txt`, not only the stored `sections`.**
        #
        # Round 634 found this for the Portfolio extractor: the page's version recompute reads the `.txt`, so a
        # result that lands only in `sections` never reaches the reader. Measured 2026-12-10 on `K100011`: a
        # `ScandAll PRO` scan whose `.txt` held 433 bytes of `\\x14\\xc3\\x93!\\xc3\\x87…`; OCR of page 1 gives
        # `510(k) Summary / 510(k) Owner: Fisher & Paykel Healthcare Ltd / 15 Maurice Paykel Place, East Tamaki,
        # Auckland 2013, New Zealand.` Writing that to `.txt` is what makes it usable.
        text_path = sidecar.with_suffix(".txt")
        text_backup = text_path.with_suffix(text_path.suffix + BACKUP_SUFFIX)
        if text_path.is_file() and not text_backup.exists():
            shutil.copy2(text_path, text_backup)
        text_path.write_text(text, encoding="utf-8")
    # A readable OCR reading with no recognised section heading is still evidence: keep
    # the .txt and provenance instead of discarding the minutes of OCR work (measured
    # 2026-12-17: K103626 has 3,066 readable chars but headings outside the table).
    return "ocred" if sections else "ocred_no_sections"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ocr_scanned_summaries")
    parser.add_argument("--corpus", default="/srv/medradar/intel/corpus510k")
    parser.add_argument("--cache", default="/srv/medradar/intel/pdf_cache")
    parser.add_argument("--pages", type=int, default=3)
    parser.add_argument("--dpi", type=int, default=150)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--only", default="")
    args = parser.parse_args(argv)

    corpus = Path(args.corpus)
    cache = Path(args.cache)
    if not corpus.is_dir():
        print(f"  语料目录不存在: {corpus}")
        return 1
    cache.mkdir(parents=True, exist_ok=True)

    candidates = []
    for sidecar in sorted(corpus.glob("510k_summary_*.json")):
        if args.only and sidecar.stem.replace("510k_summary_", "") != args.only:
            continue
        try:
            payload = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if _needs_ocr(payload, sidecar.with_suffix(".txt")):
            candidates.append(sidecar)
    if not candidates:
        print("  没有需要 OCR 的文件")
        return 0

    batch = candidates[: args.limit] if args.limit else candidates
    print(f"  需要 OCR 的共 {len(candidates):,} 份 · 本次处理 {len(batch)}")

    counts: dict[str, int] = {}
    ocred: list[str] = []
    for sidecar in batch:
        outcome = ocr_one(sidecar, cache=cache, pages=args.pages, dpi=args.dpi, dry=args.dry)
        counts[outcome] = counts.get(outcome, 0) + 1
        if outcome in ("ocred", "ocred_no_sections"):
            ocred.append(sidecar.stem.replace("510k_summary_", ""))

    for key in ("ocred", "ocred_no_sections", "no_sections", "empty_ocr", "no_pdf", "skipped"):
        if counts.get(key):
            print(f"    {key:12} {counts[key]:,}")
    if ocred:
        print(f"  OCR 成功: {', '.join(ocred[:10])}" + (" …" if len(ocred) > 10 else ""))
    if args.dry:
        print("  --dry：没有写回任何 sidecar")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
