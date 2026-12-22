"""Step 6 local document utilities: watermarks, metadata removal, password protect/unlock,
best-effort repair, text comparison, and optional LibreOffice conversion adapter.

Uses only free, local, permissive libraries (pypdf BSD-3-Clause, reportlab BSD-3-Clause, stdlib).
Passwords are never logged or persisted.
"""

from __future__ import annotations

import difflib
import io
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas as rl_canvas


def _make_watermark_overlay(
    width_pt: float,
    height_pt: float,
    text: str,
    opacity: float = 0.2,
    angle: float = 35.0,
):
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(width_pt, height_pt))
    c.saveState()
    c.translate(width_pt / 2.0, height_pt / 2.0)
    c.rotate(angle)
    c.setFillColorRGB(0.35, 0.35, 0.35, alpha=max(0.05, min(0.8, opacity)))
    font_size = max(20, min(64, int(min(width_pt, height_pt) / 11)))
    c.setFont("Helvetica-Bold", font_size)
    c.drawCentredString(0, -font_size / 3.0, text[:60])
    c.restoreState()
    c.showPage()
    c.save()
    buf.seek(0)
    return PdfReader(buf).pages[0]


def apply_watermark_to_writer(
    writer: PdfWriter,
    text: str,
    opacity: float = 0.2,
    angle: float = 35.0,
) -> PdfWriter:
    label = (text or "").strip()
    if not label:
        raise ValueError("Watermark text cannot be empty.")
    for page in writer.pages:
        box = page.cropbox or page.mediabox
        w = float(box.width)
        h = float(box.height)
        overlay = _make_watermark_overlay(w, h, label, opacity=opacity, angle=angle)
        page.merge_page(overlay)
    return writer


def strip_metadata_from_writer(writer: PdfWriter) -> PdfWriter:
    """Remove document Info dictionary and XMP Metadata stream from exported copy."""
    writer.metadata = {}
    root = writer.root_object
    if "/Metadata" in root:
        del root["/Metadata"]
    return writer


def encrypt_writer_to_bytes(writer: PdfWriter, user_password: str) -> bytes:
    """Encrypt a PDF writer into bytes using a user-supplied password (never logged/saved)."""
    pw = user_password or ""
    if len(pw) < 1:
        raise ValueError("Enter a non-empty password to protect the PDF.")
    writer.encrypt(user_password=pw, owner_password=pw, algorithm="AES-128")
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def repair_pdf_bytes(data: bytes) -> tuple[bytes, dict[str, Any]]:
    """Best-effort recovery of readable pages from a damaged PDF into a fresh output."""
    reader = PdfReader(io.BytesIO(data), strict=False)
    total = len(reader.pages)
    writer = PdfWriter()
    recovered = 0
    failed_pages: list[int] = []
    for idx in range(total):
        try:
            page = reader.pages[idx]
            writer.add_page(page)
            recovered += 1
        except Exception:
            failed_pages.append(idx + 1)

    if recovered == 0:
        raise ValueError("Could not recover any readable pages from this file.")

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue(), {
        "input_pages": total,
        "recovered_pages": recovered,
        "unreadable_pages": failed_pages,
    }


def compare_pdf_bytes(left_bytes: bytes, right_bytes: bytes) -> dict[str, Any]:
    """Compare two PDFs page by page by extracted text and report structured diffs."""
    left_reader = PdfReader(io.BytesIO(left_bytes), strict=False)
    right_reader = PdfReader(io.BytesIO(right_bytes), strict=False)

    left_count = len(left_reader.pages)
    right_count = len(right_reader.pages)
    max_pages = max(left_count, right_count)

    pages: list[dict[str, Any]] = []
    changed_count = 0

    for idx in range(max_pages):
        l_txt = (left_reader.pages[idx].extract_text() or "").strip() if idx < left_count else ""
        r_txt = (right_reader.pages[idx].extract_text() or "").strip() if idx < right_count else ""

        if idx >= left_count:
            status = "added"
        elif idx >= right_count:
            status = "removed"
        elif l_txt == r_txt:
            status = "unchanged"
        else:
            status = "modified"

        diff_lines: list[str] = []
        if status != "unchanged":
            changed_count += 1
            diff_lines = list(
                difflib.unified_diff(
                    l_txt.splitlines(),
                    r_txt.splitlines(),
                    fromfile=f"left_p{idx + 1}",
                    tofile=f"right_p{idx + 1}",
                    lineterm="",
                )
            )[:80]

        pages.append({
            "page": idx + 1,
            "status": status,
            "diff": diff_lines,
        })

    return {
        "left_page_count": left_count,
        "right_page_count": right_count,
        "changed_pages": changed_count,
        "pages": pages,
    }


def find_libreoffice_binary() -> str | None:
    found = shutil.which("soffice")
    if found:
        return found
    win = Path(r"C:\Program Files\LibreOffice\program\soffice.exe")
    return str(win) if win.is_file() else None


def convert_office_with_libreoffice(input_path: Path, output_dir: Path) -> Path:
    """Convert DOCX/PPTX/XLSX to PDF using headless LibreOffice in an isolated profile."""
    soffice = find_libreoffice_binary()
    if not soffice:
        raise RuntimeError(
            "LibreOffice is not installed locally. Install LibreOffice to enable Office-to-PDF conversions."
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pdfuse_lo_") as profile_dir:
        profile_uri = Path(profile_dir).as_uri()
        cmd = [
            soffice,
            f"-env:UserInstallation={profile_uri}",
            "--headless",
            "--norestore",
            "--convert-to",
            "pdf",
            "--outdir",
            str(output_dir),
            str(input_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"LibreOffice conversion failed: {(proc.stderr or '').strip()[:200]}")

    expected = output_dir / f"{input_path.stem}.pdf"
    if not expected.is_file():
        raise RuntimeError("LibreOffice finished without producing an output PDF.")
    return expected
