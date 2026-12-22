"""Step 4 local OCR pipeline: page classification, TSV confidence parsing, CER metric, TXT export, and optional Tesseract/OCRmyPDF runner.

100% free, local, offline-capable (Tesseract Apache-2.0, OCRmyPDF MPL-2.0).
Never fabricates OCR text when engines are missing.
"""

from __future__ import annotations

import csv
import io
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Callable

from pypdf import PdfReader

from engines.pdf_ops import _check_cancel, _emit_progress, sha256_file, verify_exported_pdf


def classify_page(word_count: int, image_coverage_ratio: float) -> str:
    """Classify a page without letting a lone page number skip a full scan.

    Returns one of: 'digital_text', 'image_only_scan', 'mixed', 'blank'.
    """
    cov = max(0.0, min(1.0, float(image_coverage_ratio)))
    if word_count == 0 and cov < 0.05:
        return "blank"
    if cov >= 0.45 and word_count < 15:
        # Full scanned page with only a page number / header still gets OCR!
        return "image_only_scan"
    if cov >= 0.25 and word_count >= 15:
        return "mixed"
    if word_count >= 1:
        return "digital_text"
    return "image_only_scan"


def classify_project_pages(
    placements: list[dict[str, Any]],
    source_lookup: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Classify every placed page in a project for OCR review."""
    results: list[dict[str, Any]] = []
    for idx, p in enumerate(placements, start=1):
        src = source_lookup.get(p["source_id"])
        if not src:
            continue
        if src["detected_type"] != "pdf":
            results.append({
                "page_number": idx,
                "instance_id": p["instance_id"],
                "source_display_name": src["display_name"],
                "classification": "image_only_scan",
                "word_count": 0,
                "image_coverage": 1.0,
                "needs_ocr": True,
            })
            continue

        src_path = Path(src["path"])
        p_idx = int(p["source_page_index"])
        word_count = 0
        image_coverage = 0.0
        try:
            reader = PdfReader(str(src_path), strict=False)
            if reader.is_encrypted:
                reader.decrypt("")
            if 0 <= p_idx < len(reader.pages):
                pg = reader.pages[p_idx]
                txt = (pg.extract_text() or "").strip()
                word_count = len(txt.split())
                img_count = len(getattr(pg, "images", []) or [])
                image_coverage = min(1.0, img_count * 0.5) if img_count > 0 else 0.0
        except Exception:
            pass

        label = classify_page(word_count, image_coverage)
        results.append({
            "page_number": idx,
            "instance_id": p["instance_id"],
            "source_display_name": src["display_name"],
            "classification": label,
            "word_count": word_count,
            "image_coverage": round(image_coverage, 2),
            "needs_ocr": label in ("image_only_scan", "mixed"),
        })
    return results


def parse_tesseract_tsv(tsv_text: str, uncertain_threshold: float = 70.0) -> dict[str, Any]:
    """Parse Tesseract TSV word boxes & confidences into structured words + uncertain highlights."""
    words: list[dict[str, Any]] = []
    uncertain: list[dict[str, Any]] = []
    reader = csv.DictReader(io.StringIO(tsv_text), delimiter="\t")
    for row in reader:
        text = (row.get("text") or "").strip()
        if not text:
            continue
        try:
            conf = float(row.get("conf", -1))
        except (TypeError, ValueError):
            conf = -1.0
        if conf < 0:
            continue
        entry = {
            "text": text,
            "confidence": round(conf, 1),
            "left": int(row.get("left") or 0),
            "top": int(row.get("top") or 0),
            "width": int(row.get("width") or 0),
            "height": int(row.get("height") or 0),
            "line_num": int(row.get("line_num") or 0),
            "block_num": int(row.get("block_num") or 0),
        }
        words.append(entry)
        if conf < uncertain_threshold:
            uncertain.append(entry)
    return {
        "word_count": len(words),
        "uncertain_count": len(uncertain),
        "uncertain_threshold": uncertain_threshold,
        "words": words,
        "uncertain_words": uncertain,
    }


def compute_cer(reference: str, hypothesis: str) -> float:
    """Compute Character Error Rate = (insertions + deletions + substitutions) / len(reference)."""
    ref = reference or ""
    hyp = hypothesis or ""
    if not ref:
        return 0.0 if not hyp else 1.0

    m, n = len(ref), len(hyp)
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        curr = [i] + [0] * n
        rc = ref[i - 1]
        for j in range(1, n + 1):
            cost = 0 if rc == hyp[j - 1] else 1
            curr[j] = min(
                prev[j] + 1,      # deletion
                curr[j - 1] + 1,  # insertion
                prev[j - 1] + cost,  # substitution
            )
        prev = curr
    return round(prev[n] / m, 4)


def build_page_delimited_txt(pages_text: list[str]) -> str:
    """Build a clean page-delimited TXT transcript from native and/or OCR text."""
    blocks = []
    for idx, text in enumerate(pages_text, start=1):
        cleaned = (text or "").strip()
        blocks.append(f"=== Page {idx} ===\n{cleaned}")
    return "\n\n".join(blocks).rstrip() + "\n"


def extract_project_pages_text(
    placements: list[dict[str, Any]],
    source_lookup: dict[str, dict[str, Any]],
) -> list[str]:
    """Extract existing native text for every page in the workspace plan."""
    texts: list[str] = []
    for p in placements:
        src = source_lookup.get(p["source_id"])
        if not src or src["detected_type"] != "pdf":
            texts.append("")
            continue
        src_path = Path(src["path"])
        p_idx = int(p["source_page_index"])
        try:
            reader = PdfReader(str(src_path), strict=False)
            if reader.is_encrypted:
                reader.decrypt("")
            if 0 <= p_idx < len(reader.pages):
                texts.append((reader.pages[p_idx].extract_text() or "").strip())
            else:
                texts.append("")
        except Exception:
            texts.append("")
    return texts


def search_project_text(
    placements: list[dict[str, Any]],
    source_lookup: dict[str, dict[str, Any]],
    query: str,
) -> dict[str, Any]:
    """Case-insensitive local search across all pages in the workspace plan."""
    q = (query or "").strip()
    if not q:
        return {"query": q, "match_count": 0, "matches": []}

    q_lower = q.lower()
    texts = extract_project_pages_text(placements, source_lookup)
    matches: list[dict[str, Any]] = []

    for idx, (p, txt) in enumerate(zip(placements, texts), start=1):
        if not txt:
            continue
        low = txt.lower()
        pos = low.find(q_lower)
        if pos >= 0:
            start = max(0, pos - 45)
            end = min(len(txt), pos + len(q) + 55)
            snippet = txt[start:end].replace("\n", " ").strip()
            src = source_lookup.get(p["source_id"])
            matches.append({
                "page_number": idx,
                "instance_id": p["instance_id"],
                "source_display_name": src["display_name"] if src else "Unknown",
                "source_page": int(p["source_page_index"]) + 1,
                "snippet": snippet,
            })

    return {"query": q, "match_count": len(matches), "matches": matches}


def find_ocr_binaries() -> tuple[str | None, str | None]:
    venv_dir = Path(sys.executable).parent
    tesseract = shutil.which("tesseract") or (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        if Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe").is_file()
        else None
    )
    ocrmypdf = shutil.which("ocrmypdf")
    if not ocrmypdf:
        for suffix in (".exe", ""):
            cand = venv_dir / f"ocrmypdf{suffix}"
            if cand.is_file():
                ocrmypdf = str(cand)
                break
    return tesseract, ocrmypdf


def run_ocrmypdf_job(
    input_pdf_path: Path,
    dest_path: Path,
    languages: list[str] | None = None,
    deskew: bool = True,
    cancel_event: threading.Event | None = None,
    progress_cb: Callable[[int], None] | None = None,
) -> dict[str, Any]:
    """Run local OCRmyPDF with argument arrays, isolated temp directory, and timeout.

    Raises RuntimeError with honest setup instructions when Tesseract/OCRmyPDF are missing.
    """
    tesseract, ocrmypdf = find_ocr_binaries()
    if not tesseract or not ocrmypdf:
        raise RuntimeError(
            "OCR engines not installed locally. Install Tesseract (winget install UB-Mannheim.TesseractOCR) "
            "and OCRmyPDF (pip install ocrmypdf), or use WSL2 with tesseract-ocr + ocrmypdf."
        )

    lang_arg = "+".join([l.strip() for l in (languages or ["eng"]) if l.strip()]) or "eng"
    _check_cancel(cancel_event)
    _emit_progress(progress_cb, 20)

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(".pdf.tmp")
    with tempfile.TemporaryDirectory(prefix="pdfuse_ocr_") as work_dir:
        cmd = [
            ocrmypdf,
            "--skip-text",
            "--language",
            lang_arg,
            "--output-type",
            "pdf",
        ]
        if deskew:
            cmd.append("--deskew")
        cmd.extend([str(input_pdf_path), str(tmp_path)])

        try:
            proc = subprocess.Popen(
                cmd,
                cwd=work_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            while proc.poll() is None:
                if cancel_event is not None and cancel_event.is_set():
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    raise RuntimeError("Job cancelled by user.")
                threading.Event().wait(0.2)
            if proc.returncode != 0:
                err_tail = (proc.stderr.read() if proc.stderr else "").strip()[:240]
                raise RuntimeError(f"OCRmyPDF failed (code {proc.returncode}): {err_tail}")
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

    reader = PdfReader(str(tmp_path), strict=False)
    ver = verify_exported_pdf(tmp_path, expected_pages=len(reader.pages))
    if not ver["ok"]:
        tmp_path.unlink(missing_ok=True)
        raise RuntimeError(f"OCR output verification failed: {ver['error']}")

    tmp_path.replace(dest_path)
    _emit_progress(progress_cb, 100)
    return {
        "byte_count": dest_path.stat().st_size,
        "page_count": ver["page_count"],
        "has_searchable_text": ver["has_searchable_text"],
        "verified": True,
        "sha256": sha256_file(dest_path),
        "warnings": [],
        "mime_type": "application/pdf",
    }
