#!/usr/bin/env python3
"""Extract the 510(k) Summary that FDA ships *inside* a PDF Portfolio, and read its sections.

Round 633. Why this exists
--------------------------
Round 632 found that **76 of the 78** sidecars with no text layer hold the same 90-character notice:

    For the best experience, open this PDF portfolio in
    Acrobat X or Adobe Reader X, or later.

`pdftoppm` renders only that page, so OCR returned the notice and nothing else. The summary was never
missing — it is a different PDF inside the container. Measured on `K183524.pdf`:

    $ pdfdetach -list K183524.pdf
    3 embedded files
    1: K183524.510kSummary.Final_Sent001.pdf
    2: K183524.IFU.FINAL_Sent001.pdf
    3: K183524.Letter.SE.FINAL_Sent001.pdf

Extracting #1 and running `pdftotext` gives 3,839 readable characters — two pages that begin:

    VITEK® 2 AST-GN Delafloxacin
    Traditional 510(k) Submission
    510(k) SUMMARY
    Submitter's Name: bioMérieux, Inc.

That is the answer to 「这个产品是什么，谁做的」 for a filing whose page currently says nothing but
「我们没有往容器里再走一层」.

**Which attachment.** Name matching, not index: the container's order is not guaranteed, and the names are
explicit (`510kSummary` vs `Letter.SE` vs `IFU`). The summary is preferred; the IFU is a documented fallback
because it also describes the device, but its sections are a *manual*, not a 510(k) summary, so `text_source`
records which one was read.

**This is still FDA's document**, not a machine reading of a picture — so `text_source` is `"portfolio_pdf"`
rather than `"ocr"`. The distinction matters: OCR can misread a digit, extraction cannot.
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

BACKUP_SUFFIX = ".bak-before-633"
USER_AGENT = "medradar-portfolio/1 (+https://medradar.icu)"
PDFDETACH = "/usr/bin/pdfdetach"
PDFTOTEXT = "/usr/bin/pdftotext"

#: Attachment names in preference order. `510kSummary` is the document this corpus is named after; `IFU` is a
#: documented fallback that also describes the device, and its provenance is recorded separately.
PREFERRED = ("510ksummary", "summary", "ifu")


def _is_portfolio(payload: dict) -> bool:
    """The container announces itself in the text it does have."""
    text_chars = int(payload.get("text_chars") or 0)
    if payload.get("status") != "text":
        return False
    # A container announces itself by its short text, whether or not a previous run already stored sections
    # from an attachment (round 634: those runs left the .txt holding the notice).
    if payload.get("text_source") == "portfolio_pdf":
        return True
    # A container's text is short whatever label a previous tool gave it: K183332 says ocr and holds the
    # 90-byte notice.
    return text_chars <= 200 and not payload.get("sections")


def _cached_pdf(url: str, cache: Path) -> Path | None:
    if not url:
        return None
    target = cache / url.rsplit("/", 1)[-1]
    if target.is_file() and target.stat().st_size > 1000:
        return target
    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=120) as response:
            body = response.read()
    except Exception:  # noqa: BLE001 - a missing PDF is a fact to report
        return None
    if len(body) < 1000:
        return None
    target.write_bytes(body)
    return target


def _list_attachments(pdf: Path) -> list[str]:
    try:
        result = subprocess.run([PDFDETACH, "-list", str(pdf)],
                                capture_output=True, timeout=120, check=False)
    except subprocess.SubprocessError:
        return []
    names = []
    for line in result.stdout.decode("utf-8", "replace").splitlines():
        _, _, name = line.partition(": ")
        if name.strip().lower().endswith(".pdf"):
            names.append(name.strip())
    return names


def _extract(pdf: Path, index: int, target: Path) -> bool:
    if target.is_file() and target.stat().st_size > 1000:
        return True
    try:
        subprocess.run([PDFDETACH, "-save", str(index), "-o", str(target), str(pdf)],
                       capture_output=True, timeout=180, check=False)
    except subprocess.SubprocessError:
        return False
    return target.is_file() and target.stat().st_size > 1000


def _text_of(pdf: Path) -> str:
    if not Path(PDFTOTEXT).is_file():
        return ""
    try:
        result = subprocess.run([PDFTOTEXT, "-q", str(pdf), "-"],
                                capture_output=True, timeout=180, check=False)
    except subprocess.SubprocessError:
        return ""
    return result.stdout.decode("utf-8", "replace")


def extract_one(sidecar: Path, *, cache: Path, dry: bool) -> str:
    """`'skipped' | 'no_pdf' | 'not_portfolio' | 'no_attachment' | 'empty' | 'extracted'`."""
    try:
        payload = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "skipped"
    if payload.get("sections") and payload.get("text_source") != "portfolio_pdf":
        return "skipped"
    # Round 638. A sidecar marked 	ext_source: "ocr" whose .txt is the 90-byte portfolio notice was
    # written by an OCR run that read the container's cover page and nothing else (K183332). The label is not
    # evidence; _is_portfolio decides from the text.
    # Round 638. A sidecar marked with an `ocr` text source whose `.txt` is the 90-byte portfolio notice was
    # written by an OCR run that read the container's cover page and nothing else (K183332). The label is not
    # evidence; `_is_portfolio` decides from the text.
    if not _is_portfolio(payload):
        return "not_portfolio"

    pdf = _cached_pdf(str(payload.get("url") or ""), cache)
    if pdf is None:
        return "no_pdf"
    names = _list_attachments(pdf)
    if not names:
        return "no_attachment"

    chosen, chosen_name = None, ""
    for want in PREFERRED:
        for index, name in enumerate(names, start=1):
            if want in name.lower():
                chosen, chosen_name = index, name
                break
        if chosen:
            break
    if chosen is None:
        return "no_attachment"

    k_number = sidecar.stem.replace("510k_summary_", "")
    workdir = Path(tempfile.mkdtemp(prefix="medradar-folio-"))
    try:
        inner = workdir / f"{k_number}.pdf"
        if not _extract(pdf, chosen, inner):
            return "no_attachment"
        text = _text_of(inner)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    if len(text.strip()) < 200:
        return "empty"
    sections = split_sections(text)
    if not sections:
        return "no_sections"

    if not dry:
        backup = sidecar.with_suffix(sidecar.suffix + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(sidecar, backup)
        payload["sections"] = sections
        # **`portfolio_pdf`, not `ocr`**: this is FDA's own PDF, extracted intact. The distinction matters —
        # OCR can misread a digit, extraction cannot.
        payload["text_source"] = "portfolio_pdf"
        payload["portfolio_attachment"] = chosen_name
        payload["text_chars"] = len(text)
        payload["sections_parser_version"] = SECTION_PARSER_VERSION
        sidecar.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        # Round 634. **The extracted text has to become the `.txt`, not only the stored `sections`.**
        #
        # Measured 2026-12-10: round 633 wrote the 3,839-character summary into `sections` and left
        # `510k_summary_K183524.txt` holding the Acrobat notice. The page's version-3 recompute reads the
        # `.txt`, found the notice, got nothing, and kept the old single block — so the new patterns never
        # reached that page. Two stores, one of them stale, and the reader sees the stale one.
        text_path = sidecar.with_suffix(".txt")
        text_backup = text_path.with_suffix(text_path.suffix + BACKUP_SUFFIX)
        if text_path.is_file() and not text_backup.exists():
            shutil.copy2(text_path, text_backup)
        text_path.write_text(text, encoding="utf-8")
    return "extracted"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="extract_portfolio_summaries")
    parser.add_argument("--corpus", default="/srv/medradar/intel/corpus510k")
    parser.add_argument("--cache", default="/srv/medradar/intel/pdf_cache")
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
        if _is_portfolio(payload):
            candidates.append(sidecar)
    if not candidates:
        print("  没有 Portfolio 待处理")
        return 0

    batch = candidates[: args.limit] if args.limit else candidates
    print(f"  疑似 Portfolio 共 {len(candidates):,} 份 · 本次处理 {len(batch)}")

    counts: dict[str, int] = {}
    done: list[str] = []
    for sidecar in batch:
        outcome = extract_one(sidecar, cache=cache, dry=args.dry)
        counts[outcome] = counts.get(outcome, 0) + 1
        if outcome == "extracted":
            done.append(sidecar.stem.replace("510k_summary_", ""))

    for key in ("extracted", "no_sections", "empty", "no_attachment", "no_pdf", "not_portfolio", "skipped"):
        if counts.get(key):
            print(f"    {key:14} {counts[key]:,}")
    if done:
        print(f"  提取成功: {', '.join(done[:10])}" + (" …" if len(done) > 10 else ""))
    if args.dry:
        print("  --dry：没有写回任何 sidecar")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
