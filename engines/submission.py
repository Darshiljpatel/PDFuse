"""Submission checker and adaptive byte-limit compression for PDFuse Step 3.

Strictly uses explicit decimal byte units: 2 MB = 2,000,000 bytes (MiB displayed separately).
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import threading
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageStat
from pypdf import PdfReader, PdfWriter
import pypdfium2 as pdfium

from engines.image_cleanup import has_cleanup, normalize_cleanup
from engines.pdf_ops import (
    _build_pdf_writer,
    _check_cancel,
    _emit_progress,
    _image_to_single_page_pdf_bytes,
    render_thumbnail_png,
    sanitize_filename,
    sha256_file,
    verify_exported_pdf,
)

# Bounded adaptive compression profiles (highest quality first)
COMPRESSION_PROFILES: list[dict[str, Any]] = [
    {"id": "lossless", "label": "Lossless stream optimization", "dpi": None, "quality": None, "readable": True},
    {"id": "200_q85", "label": "200 DPI · JPEG 85", "dpi": 200, "quality": 85, "readable": True},
    {"id": "160_q75", "label": "160 DPI · JPEG 75", "dpi": 160, "quality": 75, "readable": True},
    {"id": "130_q65", "label": "130 DPI · JPEG 65", "dpi": 130, "quality": 65, "readable": True},
    {"id": "110_q55", "label": "110 DPI · JPEG 55 (review)", "dpi": 110, "quality": 55, "readable": False},
]


def build_submission_filename(
    course: str = "",
    roll_number: str = "",
    assignment: str = "",
    fallback: str = "pdfuse-submission",
) -> str:
    """Build a portal-safe PDF filename from course, roll number, and assignment fields."""
    parts = [re.sub(r"\s+", "_", p.strip()) for p in (course, roll_number, assignment) if p and p.strip()]
    raw = "_".join(parts) if parts else fallback
    return sanitize_filename(raw, default_stem=fallback, ext=".pdf")


def _is_apparently_blank(pil_img: Image.Image) -> bool:
    gray = pil_img.convert("L")
    stat = ImageStat.Stat(gray)
    # Near-uniform white page
    mean_val = stat.mean[0]
    std_val = stat.stddev[0]
    return mean_val > 250.5 and std_val < 4.0


def check_submission_plan(
    placements: list[dict[str, Any]],
    source_lookup: dict[str, dict[str, Any]],
    max_bytes: int | None = None,
    strict_under_limit: bool = True,
    min_pages: int | None = None,
    max_pages: int | None = None,
    last_export_bytes: int | None = None,
) -> dict[str, Any]:
    """Inspect the active page plan and return actionable submission warnings."""
    warnings: list[dict[str, Any]] = []
    page_count = len(placements)

    if page_count == 0:
        warnings.append({
            "code": "empty_plan",
            "severity": "error",
            "page": None,
            "message": "No pages in the export plan.",
        })

    if min_pages is not None and page_count < min_pages:
        warnings.append({
            "code": "too_few_pages",
            "severity": "warning",
            "page": None,
            "message": f"Plan has {page_count} page(s); rule requires at least {min_pages}.",
        })

    if max_pages is not None and page_count > max_pages:
        warnings.append({
            "code": "too_many_pages",
            "severity": "warning",
            "page": None,
            "message": f"Plan has {page_count} page(s); rule allows at most {max_pages}.",
        })

    if max_bytes is not None and last_export_bytes is not None:
        violates = (last_export_bytes >= max_bytes) if strict_under_limit else (last_export_bytes > max_bytes)
        if violates:
            cmp_word = "strictly under" if strict_under_limit else "at most"
            warnings.append({
                "code": "exceeds_byte_limit",
                "severity": "error",
                "page": None,
                "message": (
                    f"Latest export is {last_export_bytes:,} bytes, which exceeds {cmp_word} "
                    f"{max_bytes:,} bytes ({max_bytes / (1024 * 1024):.2f} MiB)."
                ),
            })

    seen_hashes: dict[str, int] = {}
    for idx, p in enumerate(placements, start=1):
        src = source_lookup.get(p["source_id"])
        if not src:
            continue
        src_path = Path(src["path"])
        rot = int(p.get("rotation", 0)) % 360
        if rot != 0:
            warnings.append({
                "code": "rotated_page",
                "severity": "info",
                "page": idx,
                "message": f"Page {idx} ({src['display_name']}) has {rot}° rotation applied.",
            })

        # Page dimensions check
        try:
            pages_meta = src.get("pages_meta") or []
            p_idx = int(p["source_page_index"])
            if 0 <= p_idx < len(pages_meta):
                w_pt = float(pages_meta[p_idx].get("width_pt", 0))
                h_pt = float(pages_meta[p_idx].get("height_pt", 0))
                if w_pt > 0 and h_pt > 0 and (w_pt < 250 or h_pt < 250):
                    warnings.append({
                        "code": "unusually_small",
                        "severity": "warning",
                        "page": idx,
                        "message": f"Page {idx} dimensions are unusually small ({w_pt:.0f}×{h_pt:.0f} pt).",
                    })
                if not pages_meta[p_idx].get("has_text", False) and src["detected_type"] == "pdf":
                    warnings.append({
                        "code": "no_text",
                        "severity": "info",
                        "page": idx,
                        "message": f"Page {idx} has no extractable text (may be a scan or blank).",
                    })
        except Exception:
            pass

        # Render small thumbnail to detect blank and duplicate pages
        if src_path.is_file():
            try:
                thumb_png = render_thumbnail_png(
                    src_path, src["detected_type"], int(p["source_page_index"]), max_width=140
                )
                digest = hashlib.sha256(thumb_png).hexdigest()
                if digest in seen_hashes:
                    warnings.append({
                        "code": "duplicate_page",
                        "severity": "warning",
                        "page": idx,
                        "message": f"Page {idx} appears visually identical to page {seen_hashes[digest]}.",
                    })
                else:
                    seen_hashes[digest] = idx

                with Image.open(io.BytesIO(thumb_png)) as im:
                    if _is_apparently_blank(im):
                        warnings.append({
                            "code": "apparently_blank",
                            "severity": "warning",
                            "page": idx,
                            "message": f"Page {idx} appears blank or nearly empty.",
                        })
            except Exception:
                pass

    error_count = sum(1 for w in warnings if w["severity"] == "error")
    warn_count = sum(1 for w in warnings if w["severity"] == "warning")
    return {
        "page_count": page_count,
        "max_bytes": max_bytes,
        "strict_under_limit": strict_under_limit,
        "last_export_bytes": last_export_bytes,
        "error_count": error_count,
        "warning_count": warn_count,
        "ok": error_count == 0,
        "warnings": warnings,
    }


def _compress_pdf_bytes_lossless(writer: PdfWriter) -> bytes:
    """Losslessly compress PDF content streams and deduplicate identical objects."""
    for page in writer.pages:
        try:
            page.compress_content_streams()
        except Exception:
            pass
    writer.compress_identical_objects(remove_identicals=True, remove_orphans=True)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _build_recompressed_candidate_bytes(
    placements: list[dict[str, Any]],
    source_lookup: dict[str, dict[str, Any]],
    dpi: int,
    quality: int,
    page_size: str = "a4",
    cancel_event: threading.Event | None = None,
) -> bytes:
    """Recompress image/photo pages to bounded DPI/JPEG quality while keeping digital PDF pages lossless."""
    writer = PdfWriter()
    for p in placements:
        _check_cancel(cancel_event)
        src = source_lookup[p["source_id"]]
        src_path = Path(src["path"])
        src_type = src["detected_type"]
        rot = int(p.get("rotation", 0)) % 360
        crop = p.get("crop")
        cleanup = normalize_cleanup(p.get("cleanup"))

        if src_type != "pdf":
            # Re-encode photo with bounded DPI and JPEG quality
            pdf_bytes = _image_to_single_page_pdf_bytes(
                src_path,
                rotation_cw=rot,
                crop=crop or {"top": 0, "right": 0, "bottom": 0, "left": 0},
                page_size=page_size,
                cleanup=cleanup if has_cleanup(cleanup) else None,
                target_dpi=dpi,
                jpeg_quality=quality,
            )
            writer.add_page(PdfReader(io.BytesIO(pdf_bytes)).pages[0])
            continue

        # Digital PDF page: check if it has native text; preserve vector text losslessly!
        reader = PdfReader(str(src_path), strict=False)
        if reader.is_encrypted:
            reader.decrypt("")
        page_idx = int(p["source_page_index"])
        pg = reader.pages[page_idx]
        extracted = (pg.extract_text() or "").strip()
        if len(extracted) >= 20 and not has_cleanup(cleanup):
            if rot != 0:
                pg.rotate(rot)
            try:
                pg.compress_content_streams()
            except Exception:
                pass
            writer.add_page(pg)
        else:
            # Image-only / scanned PDF page: rasterize at bounded DPI & JPEG quality
            doc = pdfium.PdfDocument(str(src_path))
            try:
                pdfium_page = doc[page_idx]
                try:
                    bitmap = pdfium_page.render(scale=dpi / 72.0)
                    im = bitmap.to_pil().convert("RGB")
                finally:
                    pdfium_page.close()
            finally:
                doc.close()
            if rot != 0:
                im = im.rotate(-rot, expand=True)
            if has_cleanup(cleanup):
                from engines.image_cleanup import apply_photo_cleanup
                im = apply_photo_cleanup(im, cleanup)
            buf_page = io.BytesIO()
            im.save(buf_page, format="PDF", resolution=float(dpi), quality=quality)
            writer.add_page(PdfReader(io.BytesIO(buf_page.getvalue())).pages[0])

    return _compress_pdf_bytes_lossless(writer)


def export_compressed_pdf(
    placements: list[dict[str, Any]],
    source_lookup: dict[str, dict[str, Any]],
    dest_path: Path,
    target_bytes: int = 2_000_000,
    strict_under_limit: bool = True,
    page_size: str = "a4",
    cancel_event: threading.Event | None = None,
    progress_cb: Callable[[int], None] | None = None,
) -> dict[str, Any]:
    """Run adaptive compression targeting an explicit decimal byte limit.

    Returns exact output size, MiB, all tried candidates, and honesty warnings if missed.
    """
    _emit_progress(progress_cb, 10)
    candidates_report: list[dict[str, Any]] = []
    chosen_bytes: bytes | None = None
    chosen_profile: dict[str, Any] | None = None

    def _meets(size: int) -> bool:
        return (size < target_bytes) if strict_under_limit else (size <= target_bytes)

    smallest_bytes: bytes | None = None
    smallest_profile: dict[str, Any] | None = None

    for idx, prof in enumerate(COMPRESSION_PROFILES):
        _check_cancel(cancel_event)
        if prof["id"] == "lossless":
            writer = _build_pdf_writer(
                placements=placements,
                source_lookup=source_lookup,
                page_size=page_size,
                cancel_event=cancel_event,
                progress_cb=None,
            )
            data = _compress_pdf_bytes_lossless(writer)
        else:
            data = _build_recompressed_candidate_bytes(
                placements=placements,
                source_lookup=source_lookup,
                dpi=prof["dpi"],
                quality=prof["quality"],
                page_size=page_size,
                cancel_event=cancel_event,
            )

        size = len(data)
        meets = _meets(size)
        candidates_report.append({
            "profile_id": prof["id"],
            "label": prof["label"],
            "dpi": prof["dpi"],
            "quality": prof["quality"],
            "byte_count": size,
            "mib": round(size / (1024 * 1024), 3),
            "meets_limit": meets,
            "readable": prof["readable"],
        })

        if smallest_bytes is None or size < len(smallest_bytes):
            smallest_bytes = data
            smallest_profile = prof

        if meets and chosen_bytes is None:
            chosen_bytes = data
            chosen_profile = prof
            # Stop early once we find the highest-quality candidate that meets the limit!
            _emit_progress(progress_cb, 85)
            break

        _emit_progress(progress_cb, round(15 + ((idx + 1) / len(COMPRESSION_PROFILES)) * 70))

    warnings: list[str] = []
    if chosen_bytes is None:
        chosen_bytes = smallest_bytes
        chosen_profile = smallest_profile
        cmp_str = "under" if strict_under_limit else "at or under"
        warnings.append(
            f"Could not fit {cmp_str} {target_bytes:,} bytes ({target_bytes / (1024 * 1024):.2f} MiB). "
            f"Selected smallest result ({len(chosen_bytes or b''):,} bytes). Consider splitting into parts."
        )
    elif chosen_profile and not chosen_profile["readable"]:
        warnings.append(
            f"Limit met only with aggressive compression ({chosen_profile['label']}). "
            "Review fine labels and faint pencil lines before submitting."
        )

    assert chosen_bytes is not None and chosen_profile is not None

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(".pdf.tmp")
    try:
        with tmp_path.open("wb") as f:
            f.write(chosen_bytes)
            f.flush()
            os.fsync(f.fileno())
        verification = verify_exported_pdf(tmp_path, expected_pages=len(placements))
        if not verification["ok"]:
            raise RuntimeError(f"Compressed export verification failed: {verification['error']}")
        os.replace(tmp_path, dest_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    _emit_progress(progress_cb, 100)
    final_size = dest_path.stat().st_size
    return {
        "byte_count": final_size,
        "page_count": verification["page_count"],
        "has_searchable_text": verification["has_searchable_text"],
        "verified": True,
        "sha256": sha256_file(dest_path),
        "warnings": warnings,
        "mime_type": "application/pdf",
        "selected_profile": chosen_profile["id"],
        "target_bytes": target_bytes,
        "strict_under_limit": strict_under_limit,
        "meets_limit": _meets(final_size),
        "candidates": candidates_report,
    }
