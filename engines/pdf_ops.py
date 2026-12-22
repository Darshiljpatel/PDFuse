"""Local PDF and image inspection, thumbnail rendering, assembly, split, image export, N-up layout, and verification.

Uses only free, permissive, offline-capable libraries:
- pypdf (BSD-3-Clause): lossless native PDF page copying, cropbox, rotation, N-up transform, verification
- pypdfium2 (Apache-2.0 / BSD-3-Clause): local PDF page rasterization for thumbnails & image exports
- Pillow (HPND): EXIF-aware image decoding, crop, rotation, RGB conversion, JPG/PNG/PDF encoding
- reportlab (BSD-3-Clause): crisp vector page-number overlays, blank pages, and N-up note margins
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import threading
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from pypdf.errors import PdfReadError
from pypdf.generic import RectangleObject
import pypdfium2 as pdfium
from reportlab.pdfgen import canvas as rl_canvas

from engines.image_cleanup import apply_photo_cleanup, has_cleanup, normalize_cleanup
from engines.ranges import NamedRangeSection

# Safety caps per specification section 08
MAX_FILE_BYTES = 100 * 1024 * 1024  # 100 MB per uploaded source
MAX_PDF_PAGES = 500
MAX_IMAGE_PIXELS = 60_000_000
A4_WIDTH_PT = 595.28
A4_HEIGHT_PT = 841.89
A4_MARGIN_PT = 18.0

# PDFium is not strictly thread-safe across concurrent document renders
_PDFIUM_LOCK = threading.Lock()

Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

EXT_FOR_TYPE = {"pdf": ".pdf", "jpeg": ".jpg", "png": ".png", "webp": ".webp"}
MIME_FOR_TYPE = {
    "pdf": "application/pdf",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}

_INVALID_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


class JobCancelledError(RuntimeError):
    """Raised when a running job receives a cooperative cancellation signal."""


@dataclass
class PageInfo:
    index: int  # 0-based
    width_pt: float
    height_pt: float
    rotation: int = 0
    has_text: bool = False


@dataclass
class InspectionResult:
    detected_type: str  # "pdf", "jpeg", "png", "webp"
    mime_type: str
    byte_count: int
    sha256: str
    page_count: int
    encrypted: bool = False
    has_text: bool = False
    pages: list[PageInfo] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class SourceInspectionError(ValueError):
    """Raised when an uploaded file cannot be safely parsed."""


def _check_cancel(cancel_event: threading.Event | None) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise JobCancelledError("Job cancelled by user.")


def _emit_progress(progress_cb: Callable[[int], None] | None, pct: int) -> None:
    if progress_cb is not None:
        progress_cb(max(0, min(100, int(pct))))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sniff_file_type(data: bytes) -> str | None:
    """Detect file type from magic bytes instead of trusting filename extensions."""
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def sanitize_filename(raw_name: str, default_stem: str = "pdfuse-export", ext: str = ".pdf") -> str:
    """Return a Windows-safe filename ending in the given extension."""
    raw = (raw_name or "").strip()
    lower_ext = ext.lower()
    if raw.lower().endswith(lower_ext):
        raw = raw[: -len(lower_ext)]
    elif raw.lower().endswith(".pdf") and lower_ext != ".pdf":
        raw = raw[:-4]
    stem = _INVALID_FILENAME_RE.sub("-", raw).replace("..", "")
    stem = re.sub(r"\s+", " ", stem).strip(" .-")
    if not stem:
        stem = default_stem
    stem = stem[:120].rstrip(" .")
    return f"{stem}{lower_ext}"


def sanitize_display_name(raw_name: str) -> str:
    """Sanitize display filename without altering extension."""
    cleaned = Path(raw_name or "file").name.replace("\x00", "").strip()
    return (cleaned[:180] or "file")


def normalize_rotation(value: int) -> int:
    """Normalize arbitrary angle to clockwise multiple of 90 in {0, 90, 180, 270}."""
    if value % 90 != 0:
        raise ValueError(f"Rotation must be a multiple of 90 degrees, got {value}")
    return value % 360


def normalize_crop(crop: dict[str, Any] | None) -> dict[str, float]:
    """Clamp crop fractions to safe visible margin ranges [0.0, 0.45]."""
    if not crop:
        return {"top": 0.0, "right": 0.0, "bottom": 0.0, "left": 0.0}
    top = max(0.0, min(0.45, float(crop.get("top", 0.0))))
    right = max(0.0, min(0.45, float(crop.get("right", 0.0))))
    bottom = max(0.0, min(0.45, float(crop.get("bottom", 0.0))))
    left = max(0.0, min(0.45, float(crop.get("left", 0.0))))
    if top + bottom >= 0.9:
        scale = 0.85 / (top + bottom)
        top *= scale
        bottom *= scale
    if left + right >= 0.9:
        scale = 0.85 / (left + right)
        left *= scale
        right *= scale
    return {
        "top": round(top, 4),
        "right": round(right, 4),
        "bottom": round(bottom, 4),
        "left": round(left, 4),
    }


def _has_crop(crop: dict[str, float]) -> bool:
    return any(crop[k] > 0.0005 for k in ("top", "right", "bottom", "left"))


def _map_visible_crop_to_unrotated(
    crop: dict[str, float], total_rotation_cw: int
) -> tuple[float, float, float, float]:
    """Map visible (top, right, bottom, left) margins back onto unrotated PDF edges."""
    t, r, b, l = crop["top"], crop["right"], crop["bottom"], crop["left"]
    rot = total_rotation_cw % 360
    if rot == 90:
        return r, b, l, t  # (u_top, u_right, u_bottom, u_left)
    if rot == 180:
        return b, l, t, r
    if rot == 270:
        return l, t, r, b
    return t, r, b, l


def _to_rgb_white_bg(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def generate_blank_a4_pdf_bytes() -> bytes:
    """Create a clean single-page blank A4 PDF for inserting into a workspace plan."""
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(A4_WIDTH_PT, A4_HEIGHT_PT))
    c.showPage()
    c.save()
    return buf.getvalue()


def inspect_source_bytes(data: bytes, display_name: str) -> InspectionResult:
    """Validate and inspect uploaded bytes before storing them as an immutable source."""
    if not data:
        raise SourceInspectionError(f"{display_name}: file is empty.")
    if len(data) > MAX_FILE_BYTES:
        raise SourceInspectionError(
            f"{display_name}: exceeds {MAX_FILE_BYTES // (1024 * 1024)} MB per-file limit."
        )

    detected = sniff_file_type(data[:64])
    if detected is None:
        raise SourceInspectionError(
            f"{display_name}: unsupported or corrupted file. Allowed types: PDF, JPG, PNG, WebP."
        )

    digest = hashlib.sha256(data).hexdigest()
    warnings: list[str] = []

    if detected == "pdf":
        try:
            reader = PdfReader(io.BytesIO(data), strict=False)
        except (PdfReadError, Exception) as exc:
            raise SourceInspectionError(f"{display_name}: unreadable PDF ({type(exc).__name__}).") from exc

        if reader.is_encrypted:
            try:
                unlocked = reader.decrypt("")
            except Exception:
                unlocked = 0
            if not unlocked:
                raise SourceInspectionError(
                    f"{display_name}: password-protected PDFs are not yet supported."
                )
            warnings.append("empty_password_unlocked")

        page_count = len(reader.pages)
        if page_count == 0:
            raise SourceInspectionError(f"{display_name}: PDF contains zero pages.")
        if page_count > MAX_PDF_PAGES:
            raise SourceInspectionError(
                f"{display_name}: exceeds {MAX_PDF_PAGES}-page safety cap ({page_count} pages)."
            )

        pages: list[PageInfo] = []
        any_text = False
        for idx, page in enumerate(reader.pages):
            box = page.mediabox
            width = float(box.width)
            height = float(box.height)
            rot = int(page.get("/Rotate") or 0) % 360
            try:
                extracted = (page.extract_text() or "").strip()
            except Exception:
                extracted = ""
            page_has_text = len(extracted) > 0
            if page_has_text:
                any_text = True
            pages.append(
                PageInfo(
                    index=idx,
                    width_pt=round(width, 2),
                    height_pt=round(height, 2),
                    rotation=rot,
                    has_text=page_has_text,
                )
            )
            if rot != 0:
                warnings.append(f"page_{idx + 1}_rotated_{rot}")

        if not any_text:
            warnings.append("no_extractable_text")

        return InspectionResult(
            detected_type="pdf",
            mime_type=MIME_FOR_TYPE["pdf"],
            byte_count=len(data),
            sha256=digest,
            page_count=page_count,
            encrypted=bool(reader.is_encrypted),
            has_text=any_text,
            pages=pages,
            warnings=warnings,
        )

    # Image inspection (JPEG / PNG / WebP)
    try:
        with Image.open(io.BytesIO(data)) as raw_img:
            exif_orientation = raw_img.getexif().get(274, 1)
            if exif_orientation and exif_orientation != 1:
                warnings.append(f"exif_orientation_{exif_orientation}_applied")
            img = ImageOps.exif_transpose(raw_img)
            width_px, height_px = img.size
            if width_px <= 0 or height_px <= 0:
                raise SourceInspectionError(f"{display_name}: invalid image dimensions.")
            if width_px * height_px > MAX_IMAGE_PIXELS:
                raise SourceInspectionError(
                    f"{display_name}: image exceeds {MAX_IMAGE_PIXELS:,} pixel safety limit."
                )
    except SourceInspectionError:
        raise
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError) as exc:
        raise SourceInspectionError(f"{display_name}: unreadable image ({type(exc).__name__}).") from exc

    width_pt = round(width_px * 72.0 / 150.0, 2)
    height_pt = round(height_px * 72.0 / 150.0, 2)
    return InspectionResult(
        detected_type=detected,
        mime_type=MIME_FOR_TYPE[detected],
        byte_count=len(data),
        sha256=digest,
        page_count=1,
        encrypted=False,
        has_text=False,
        pages=[PageInfo(index=0, width_pt=width_pt, height_pt=height_pt, rotation=0, has_text=False)],
        warnings=warnings,
    )


def render_thumbnail_png(
    source_path: Path,
    detected_type: str,
    page_index: int,
    max_width: int = 280,
    cleanup: dict[str, Any] | None = None,
) -> bytes:
    """Render a PNG thumbnail for a 0-based page of a PDF or image source."""
    max_width = max(64, min(max_width, 900))

    if detected_type == "pdf":
        with _PDFIUM_LOCK:
            doc = pdfium.PdfDocument(str(source_path))
            try:
                if page_index < 0 or page_index >= len(doc):
                    raise IndexError(f"Page index {page_index} out of range (0..{len(doc) - 1})")
                page = doc[page_index]
                try:
                    w_pt, _h_pt = page.get_size()
                    scale = max(0.15, min(2.5, max_width / max(w_pt, 1.0)))
                    bitmap = page.render(scale=scale)
                    pil_img = bitmap.to_pil()
                finally:
                    page.close()
            finally:
                doc.close()
        pil_img = _to_rgb_white_bg(pil_img)
        if pil_img.width > max_width:
            ratio = max_width / pil_img.width
            pil_img = pil_img.resize(
                (max_width, max(1, int(pil_img.height * ratio))),
                Image.Resampling.LANCZOS,
            )
    else:
        if page_index != 0:
            raise IndexError(f"Image source only has page 0, requested {page_index}")
        with Image.open(source_path) as raw_img:
            pil_img = ImageOps.exif_transpose(raw_img)
            pil_img = _to_rgb_white_bg(pil_img)
            pil_img.thumbnail((max_width, max_width * 2), Image.Resampling.LANCZOS)

    if has_cleanup(cleanup):
        pil_img = apply_photo_cleanup(pil_img, cleanup)

    out = io.BytesIO()
    pil_img.save(out, format="PNG", optimize=True)
    return out.getvalue()


def _apply_image_crop(img: Image.Image, crop: dict[str, float]) -> Image.Image:
    if not _has_crop(crop):
        return img
    w, h = img.size
    left = int(round(w * crop["left"]))
    top = int(round(h * crop["top"]))
    right = int(round(w * (1.0 - crop["right"])))
    bottom = int(round(h * (1.0 - crop["bottom"])))
    right = max(left + 1, min(w, right))
    bottom = max(top + 1, min(h, bottom))
    return img.crop((left, top, right, bottom))


def _image_to_single_page_pdf_bytes(
    image_path: Path,
    rotation_cw: int,
    crop: dict[str, float],
    page_size: str = "a4",
    cleanup: dict[str, Any] | None = None,
    target_dpi: int = 150,
    jpeg_quality: int = 85,
) -> bytes:
    """Convert an image into a single-page PDF with EXIF orientation, CW rotation, crop, and cleanup applied."""
    with Image.open(image_path) as raw_img:
        img = ImageOps.exif_transpose(raw_img)
        img = _to_rgb_white_bg(img)
        rot = normalize_rotation(rotation_cw)
        if rot != 0:
            img = img.rotate(-rot, expand=True)
        img = _apply_image_crop(img, crop)
        if has_cleanup(cleanup):
            img = apply_photo_cleanup(img, cleanup)

        dpi = float(max(72, min(300, int(target_dpi))))
        quality = max(40, min(95, int(jpeg_quality)))

        if page_size == "a4":
            is_landscape = img.width > img.height
            target_w_pt = A4_HEIGHT_PT if is_landscape else A4_WIDTH_PT
            target_h_pt = A4_WIDTH_PT if is_landscape else A4_HEIGHT_PT
            canvas_w = round(target_w_pt * dpi / 72.0)
            canvas_h = round(target_h_pt * dpi / 72.0)
            margin_px = round(A4_MARGIN_PT * dpi / 72.0)
            max_inner_w = max(1, canvas_w - 2 * margin_px)
            max_inner_h = max(1, canvas_h - 2 * margin_px)

            scale = min(max_inner_w / img.width, max_inner_h / img.height)
            fit_w = max(1, round(img.width * scale))
            fit_h = max(1, round(img.height * scale))
            resized = img.resize((fit_w, fit_h), Image.Resampling.LANCZOS)

            canvas = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
            offset_x = (canvas_w - fit_w) // 2
            offset_y = (canvas_h - fit_h) // 2
            canvas.paste(resized, (offset_x, offset_y))

            buf = io.BytesIO()
            canvas.save(buf, format="PDF", resolution=dpi, quality=quality)
            return buf.getvalue()

        buf = io.BytesIO()
        img.save(buf, format="PDF", resolution=dpi, quality=quality)
        return buf.getvalue()


def _create_page_number_overlay(
    width_pt: float,
    height_pt: float,
    label: str,
    position: str = "bottom-center",
) -> PageObject:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(width_pt, height_pt))
    c.setFont("Helvetica", 9.5)
    c.setFillColorRGB(0.28, 0.28, 0.28)
    y = 18.0
    if position == "bottom-left":
        c.drawString(24.0, y, label)
    elif position == "bottom-right":
        c.drawRightString(width_pt - 24.0, y, label)
    else:
        c.drawCentredString(width_pt / 2.0, y, label)
    c.showPage()
    c.save()
    buf.seek(0)
    return PdfReader(buf).pages[0]


def _format_page_label(index_1based: int, total: int, fmt: str, start_number: int) -> str:
    num = index_1based - 1 + start_number
    last = total - 1 + start_number
    if fmt == "page_of_total":
        return f"{num} / {last}"
    if fmt == "page_label":
        return f"Page {num} of {last}"
    return str(num)


def _apply_page_numbers(writer: PdfWriter, opts: dict[str, Any] | None) -> None:
    if not opts or not opts.get("enabled"):
        return
    position = opts.get("position", "bottom-center")
    fmt = opts.get("format", "page_of_total")
    start_number = max(1, int(opts.get("start_number", 1)))
    skip_first = bool(opts.get("skip_first", False))

    total = len(writer.pages)
    for idx, page in enumerate(writer.pages, start=1):
        if skip_first and idx == 1:
            continue
        box = page.cropbox or page.mediabox
        rot = int(page.get("/Rotate") or 0) % 360
        raw_w = float(box.width)
        raw_h = float(box.height)
        vis_w, vis_h = (raw_h, raw_w) if rot in (90, 270) else (raw_w, raw_h)
        label = _format_page_label(idx, total, fmt, start_number)
        overlay = _create_page_number_overlay(vis_w, vis_h, label, position=position)
        # Bake page rotation into a normalized wrapper so numbers always stay upright
        if rot != 0:
            wrapper = PageObject.create_blank_page(width=vis_w, height=vis_h)
            wrapper.merge_transformed_page(
                page, Transformation().rotate(-rot).translate(0, 0)
            )
            page.merge_page(overlay)
        else:
            page.merge_page(overlay)


def _build_pdf_writer(
    placements: list[dict[str, Any]],
    source_lookup: dict[str, dict[str, Any]],
    page_size: str = "a4",
    cancel_event: threading.Event | None = None,
    progress_cb: Callable[[int], None] | None = None,
    progress_range: tuple[int, int] = (10, 80),
) -> PdfWriter:
    if not placements:
        raise ValueError("Cannot export an empty page plan.")

    writer = PdfWriter()
    total = len(placements)
    start_pct, end_pct = progress_range

    for i, p in enumerate(placements):
        _check_cancel(cancel_event)
        source = source_lookup.get(p["source_id"])
        if source is None:
            raise ValueError(f"Missing source record for placement {p['instance_id']}")
        src_path = Path(source["path"])
        if not src_path.is_file():
            raise FileNotFoundError(f"Source file missing on disk: {source['display_name']}")

        src_type = source["detected_type"]
        page_idx = int(p["source_page_index"])
        rotation_cw = normalize_rotation(int(p.get("rotation", 0)))
        crop = normalize_crop(p.get("crop"))

        if src_type == "pdf":
            fresh_reader = PdfReader(str(src_path), strict=False)
            if fresh_reader.is_encrypted:
                fresh_reader.decrypt("")
            if page_idx < 0 or page_idx >= len(fresh_reader.pages):
                raise IndexError(
                    f"Page {page_idx + 1} out of range for {source['display_name']}"
                )
            page_obj = fresh_reader.pages[page_idx]
            intrinsic_rot = int(page_obj.get("/Rotate") or 0) % 360
            total_rot = (intrinsic_rot + rotation_cw) % 360

            if _has_crop(crop):
                mb = page_obj.mediabox
                llx, lly, urx, ury = float(mb.left), float(mb.bottom), float(mb.right), float(mb.top)
                w, h = urx - llx, ury - lly
                ut, ur, ub, ul = _map_visible_crop_to_unrotated(crop, total_rot)
                page_obj.cropbox = RectangleObject(
                    [llx + w * ul, lly + h * ub, urx - w * ur, ury - h * ut]
                )

            if rotation_cw != 0:
                page_obj.rotate(rotation_cw)
            writer.add_page(page_obj)
        else:
            if page_idx != 0:
                raise IndexError(f"Image source {source['display_name']} only has page 1.")
            cleanup = normalize_cleanup(p.get("cleanup"))
            pdf_bytes = _image_to_single_page_pdf_bytes(
                src_path,
                rotation_cw,
                crop=crop,
                page_size=page_size,
                cleanup=cleanup if has_cleanup(cleanup) else None,
            )
            img_reader = PdfReader(io.BytesIO(pdf_bytes))
            writer.add_page(img_reader.pages[0])

        frac = (i + 1) / total
        _emit_progress(progress_cb, round(start_pct + frac * (end_pct - start_pct)))

    return writer


def _make_nup_sheet_background(
    sheet_w: float,
    sheet_h: float,
    cell_rects: list[tuple[float, float, float, float]],
    notes_area: tuple[float, float, float, float] | None = None,
) -> PageObject:
    """Draw subtle slide cell outlines and optional ruled note lines on an A4 sheet."""
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(sheet_w, sheet_h))
    c.setStrokeColorRGB(0.84, 0.83, 0.82)
    c.setLineWidth(0.6)
    for x, y, w, h in cell_rects:
        c.rect(x, y, w, h, stroke=1, fill=0)

    if notes_area is not None:
        nx, ny, nw, nh = notes_area
        c.setFont("Helvetica-Bold", 8.5)
        c.setFillColorRGB(0.45, 0.45, 0.45)
        c.drawString(nx + 4, ny + nh - 12, "Notes")
        c.setStrokeColorRGB(0.86, 0.85, 0.84)
        c.setLineWidth(0.5)
        line_y = ny + nh - 28
        while line_y > ny + 10:
            c.line(nx + 4, line_y, nx + nw - 4, line_y)
            line_y -= 18

    c.showPage()
    c.save()
    buf.seek(0)
    return PdfReader(buf).pages[0]


def _apply_nup_layout(
    src_writer: PdfWriter,
    per_sheet: int,
    notes_margin: bool = False,
    cancel_event: threading.Event | None = None,
) -> PdfWriter:
    """Arrange pages onto A4 sheets (2, 4, or 6 per sheet) preserving vector content."""
    if per_sheet not in (2, 4, 6):
        return src_writer

    # Serialize assembled pages once so merge_transformed_page gets clean immutable pages
    assembled_buf = io.BytesIO()
    src_writer.write(assembled_buf)
    assembled_buf.seek(0)
    src_reader = PdfReader(assembled_buf)
    src_pages = list(src_reader.pages)

    if per_sheet == 2:
        cols, rows = 1, 2
        sheet_w, sheet_h = A4_WIDTH_PT, A4_HEIGHT_PT
    elif per_sheet == 4:
        cols, rows = 2, 2
        sheet_w, sheet_h = A4_HEIGHT_PT, A4_WIDTH_PT  # landscape A4
    else:  # 6
        cols, rows = 3, 2
        sheet_w, sheet_h = A4_HEIGHT_PT, A4_WIDTH_PT  # landscape A4

    pad = 22.0
    gap = 12.0
    notes_w = 135.0 if notes_margin else 0.0
    content_w = sheet_w - 2 * pad - (notes_w + gap if notes_margin else 0.0)
    content_h = sheet_h - 2 * pad
    cell_w = (content_w - (cols - 1) * gap) / cols
    cell_h = (content_h - (rows - 1) * gap) / rows

    out_writer = PdfWriter()
    for start in range(0, len(src_pages), per_sheet):
        _check_cancel(cancel_event)
        chunk = src_pages[start : start + per_sheet]
        cell_rects: list[tuple[float, float, float, float]] = []
        for slot in range(len(chunk)):
            r = slot // cols
            c_idx = slot % cols
            cx = pad + c_idx * (cell_w + gap)
            cy = sheet_h - pad - (r + 1) * cell_h - r * gap
            cell_rects.append((cx, cy, cell_w, cell_h))

        notes_area = (
            (pad + content_w + gap, pad, notes_w, content_h) if notes_margin else None
        )
        sheet = _make_nup_sheet_background(sheet_w, sheet_h, cell_rects, notes_area)

        for slot, pg in enumerate(chunk):
            cx, cy, cw, ch = cell_rects[slot]
            box = pg.cropbox or pg.mediabox
            llx, lly = float(box.left), float(box.bottom)
            pw, ph = float(box.width), float(box.height)
            rot = int(pg.get("/Rotate") or 0) % 360

            vis_w, vis_h = (ph, pw) if rot in (90, 270) else (pw, ph)
            inner_pad = 6.0
            scale = min((cw - 2 * inner_pad) / max(vis_w, 1.0), (ch - 2 * inner_pad) / max(vis_h, 1.0))
            draw_w = vis_w * scale
            draw_h = vis_h * scale
            tx = cx + (cw - draw_w) / 2.0
            ty = cy + (ch - draw_h) / 2.0

            # Transform source page into upright target slot (handles /Rotate cleanly)
            tr = Transformation().translate(-llx, -lly)
            if rot == 90:
                tr = tr.rotate(-90).translate(0, pw)
            elif rot == 180:
                tr = tr.rotate(180).translate(pw, ph)
            elif rot == 270:
                tr = tr.rotate(90).translate(ph, 0)
            tr = tr.scale(scale, scale).translate(tx, ty)

            pg_copy = pg
            sheet.merge_transformed_page(pg_copy, tr)

        out_writer.add_page(sheet)

    return out_writer


def export_assembled_pdf(
    placements: list[dict[str, Any]],
    source_lookup: dict[str, dict[str, Any]],
    dest_path: Path,
    page_size: str = "a4",
    page_numbers: dict[str, Any] | None = None,
    pages_per_sheet: int = 1,
    notes_margin: bool = False,
    cancel_event: threading.Event | None = None,
    progress_cb: Callable[[int], None] | None = None,
) -> dict[str, Any]:
    """Assemble placed pages into a new PDF atomically and verify it by reopening."""
    _emit_progress(progress_cb, 10)
    writer = _build_pdf_writer(
        placements=placements,
        source_lookup=source_lookup,
        page_size=page_size,
        cancel_event=cancel_event,
        progress_cb=progress_cb,
        progress_range=(10, 72),
    )

    _check_cancel(cancel_event)
    warnings: list[str] = []

    if pages_per_sheet in (2, 4, 6):
        writer = _apply_nup_layout(
            writer,
            per_sheet=pages_per_sheet,
            notes_margin=notes_margin,
            cancel_event=cancel_event,
        )
        _emit_progress(progress_cb, 82)

    if page_numbers and page_numbers.get("enabled"):
        _apply_page_numbers(writer, page_numbers)
        _emit_progress(progress_cb, 88)

    expected_pages = len(writer.pages)

    # Atomic write: write to temp file in same directory, verify, then os.replace()
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(".pdf.tmp")
    try:
        _check_cancel(cancel_event)
        with tmp_path.open("wb") as f:
            writer.write(f)
            f.flush()
            os.fsync(f.fileno())

        verification = verify_exported_pdf(tmp_path, expected_pages=expected_pages)
        if not verification["ok"]:
            raise RuntimeError(f"Export verification failed: {verification['error']}")

        _check_cancel(cancel_event)
        os.replace(tmp_path, dest_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

    _emit_progress(progress_cb, 100)
    exact_bytes = dest_path.stat().st_size
    return {
        "byte_count": exact_bytes,
        "page_count": verification["page_count"],
        "has_searchable_text": verification["has_searchable_text"],
        "verified": True,
        "sha256": sha256_file(dest_path),
        "warnings": warnings,
        "mime_type": "application/pdf",
    }


def export_split_zip(
    placements: list[dict[str, Any]],
    source_lookup: dict[str, dict[str, Any]],
    sections: list[NamedRangeSection],
    dest_path: Path,
    page_size: str = "a4",
    page_numbers: dict[str, Any] | None = None,
    cancel_event: threading.Event | None = None,
    progress_cb: Callable[[int], None] | None = None,
) -> dict[str, Any]:
    """Split placed pages into named section PDFs + manifest.json inside a verified ZIP."""
    if not sections:
        raise ValueError("Provide at least one split section.")

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(".zip.tmp")
    used_names: set[str] = set()
    manifest_sections: list[dict[str, Any]] = []
    total_output_pages = 0
    any_text = False

    try:
        with zipfile.ZipFile(tmp_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for s_idx, sec in enumerate(sections):
                _check_cancel(cancel_event)
                sub_placements = [placements[i] for i in sec.pages_zero_based]
                writer = _build_pdf_writer(
                    placements=sub_placements,
                    source_lookup=source_lookup,
                    page_size=page_size,
                    cancel_event=cancel_event,
                    progress_cb=None,
                )
                if page_numbers and page_numbers.get("enabled"):
                    _apply_page_numbers(writer, page_numbers)

                buf = io.BytesIO()
                writer.write(buf)
                pdf_bytes = buf.getvalue()

                # Verify section PDF in a fresh reader
                reader = PdfReader(io.BytesIO(pdf_bytes))
                actual_pages = len(reader.pages)
                if actual_pages != len(sub_placements):
                    raise RuntimeError(
                        f"Split section '{sec.name}' expected {len(sub_placements)} pages, got {actual_pages}"
                    )
                for p in reader.pages:
                    if (p.extract_text() or "").strip():
                        any_text = True
                        break

                base_name = sanitize_filename(sec.name, default_stem=f"section-{s_idx + 1}", ext=".pdf")
                fname = base_name
                counter = 2
                while fname.lower() in used_names:
                    stem = base_name[:-4]
                    fname = f"{stem}-{counter}.pdf"
                    counter += 1
                used_names.add(fname.lower())

                zf.writestr(fname, pdf_bytes)
                total_output_pages += actual_pages
                manifest_sections.append(
                    {
                        "filename": fname,
                        "section_name": sec.name,
                        "byte_count": len(pdf_bytes),
                        "page_count": actual_pages,
                        "pages": [
                            {
                                "output_page": out_idx,
                                "plan_page": src_plan_idx + 1,
                                "instance_id": placements[src_plan_idx]["instance_id"],
                                "source_id": placements[src_plan_idx]["source_id"],
                                "source_display_name": source_lookup[placements[src_plan_idx]["source_id"]]["display_name"],
                                "source_page": int(placements[src_plan_idx]["source_page_index"]) + 1,
                                "rotation": int(placements[src_plan_idx].get("rotation", 0)),
                            }
                            for out_idx, src_plan_idx in enumerate(sec.pages_zero_based, start=1)
                        ],
                    }
                )
                _emit_progress(progress_cb, round(10 + ((s_idx + 1) / len(sections)) * 82))

            manifest = {
                "format": "pdfuse-split-manifest-v1",
                "section_count": len(manifest_sections),
                "total_output_pages": total_output_pages,
                "sections": manifest_sections,
            }
            zf.writestr("manifest.json", json.dumps(manifest, indent=2))

        _check_cancel(cancel_event)
        with zipfile.ZipFile(tmp_path, "r") as check_zf:
            bad = check_zf.testzip()
            if bad is not None:
                raise RuntimeError(f"ZIP integrity check failed on {bad}")

        os.replace(tmp_path, dest_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

    _emit_progress(progress_cb, 100)
    return {
        "byte_count": dest_path.stat().st_size,
        "page_count": total_output_pages,
        "has_searchable_text": any_text,
        "verified": True,
        "sha256": sha256_file(dest_path),
        "warnings": [],
        "mime_type": "application/zip",
    }


def export_images_zip(
    placements: list[dict[str, Any]],
    source_lookup: dict[str, dict[str, Any]],
    selected_indices_zero_based: list[int],
    dest_path: Path,
    image_format: str = "png",
    dpi: int = 150,
    cancel_event: threading.Event | None = None,
    progress_cb: Callable[[int], None] | None = None,
) -> dict[str, Any]:
    """Render selected assembled pages to ordered PNG or JPG files + manifest.json inside a ZIP."""
    fmt = image_format.lower()
    if fmt not in ("png", "jpg", "jpeg"):
        raise ValueError(f"Unsupported image format: {image_format}")
    is_jpeg = fmt in ("jpg", "jpeg")
    ext = ".jpg" if is_jpeg else ".png"
    dpi = max(72, min(300, int(dpi)))

    if not selected_indices_zero_based:
        raise ValueError("Select at least one page to render as images.")

    # Render using assembled normalized PDF so PDFs and photos share exact crop/rotation
    sub_placements = [placements[i] for i in selected_indices_zero_based]
    writer = _build_pdf_writer(
        placements=sub_placements,
        source_lookup=source_lookup,
        page_size="preserve",
        cancel_event=cancel_event,
        progress_cb=progress_cb,
        progress_range=(8, 40),
    )
    pdf_buf = io.BytesIO()
    writer.write(pdf_buf)
    pdf_bytes = pdf_buf.getvalue()

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(".zip.tmp")
    manifest_pages: list[dict[str, Any]] = []

    try:
        with zipfile.ZipFile(tmp_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            with _PDFIUM_LOCK:
                doc = pdfium.PdfDocument(pdf_bytes)
                try:
                    total = len(doc)
                    scale = dpi / 72.0
                    for idx in range(total):
                        _check_cancel(cancel_event)
                        page = doc[idx]
                        try:
                            bitmap = page.render(scale=scale)
                            pil_img = bitmap.to_pil()
                        finally:
                            page.close()
                        pil_img = _to_rgb_white_bg(pil_img)

                        img_buf = io.BytesIO()
                        if is_jpeg:
                            pil_img.save(img_buf, format="JPEG", quality=88, optimize=True)
                        else:
                            pil_img.save(img_buf, format="PNG", optimize=True)
                        img_bytes = img_buf.getvalue()

                        fname = f"page_{idx + 1:03d}{ext}"
                        zf.writestr(fname, img_bytes)
                        plan_idx = selected_indices_zero_based[idx]
                        manifest_pages.append(
                            {
                                "filename": fname,
                                "plan_page": plan_idx + 1,
                                "width_px": pil_img.width,
                                "height_px": pil_img.height,
                                "dpi": dpi,
                                "byte_count": len(img_bytes),
                            }
                        )
                        _emit_progress(progress_cb, round(40 + ((idx + 1) / max(total, 1)) * 52))
                finally:
                    doc.close()

            manifest = {
                "format": "pdfuse-images-manifest-v1",
                "image_format": "jpeg" if is_jpeg else "png",
                "dpi": dpi,
                "page_count": len(manifest_pages),
                "pages": manifest_pages,
            }
            zf.writestr("manifest.json", json.dumps(manifest, indent=2))

        _check_cancel(cancel_event)
        with zipfile.ZipFile(tmp_path, "r") as check_zf:
            bad = check_zf.testzip()
            if bad is not None:
                raise RuntimeError(f"ZIP integrity check failed on {bad}")

        os.replace(tmp_path, dest_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

    _emit_progress(progress_cb, 100)
    return {
        "byte_count": dest_path.stat().st_size,
        "page_count": len(manifest_pages),
        "has_searchable_text": False,
        "verified": True,
        "sha256": sha256_file(dest_path),
        "warnings": [],
        "mime_type": "application/zip",
    }


def verify_exported_pdf(pdf_path: Path, expected_pages: int) -> dict[str, Any]:
    """Reopen an exported PDF in a fresh reader to confirm integrity, count, and text."""
    try:
        reader = PdfReader(str(pdf_path), strict=False)
        actual_pages = len(reader.pages)
        if actual_pages != expected_pages:
            return {
                "ok": False,
                "page_count": actual_pages,
                "has_searchable_text": False,
                "error": f"Expected {expected_pages} pages, found {actual_pages}.",
            }
        has_text = False
        for page in reader.pages:
            try:
                if (page.extract_text() or "").strip():
                    has_text = True
                    break
            except Exception:
                continue
        return {
            "ok": True,
            "page_count": actual_pages,
            "has_searchable_text": has_text,
            "error": None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "page_count": 0,
            "has_searchable_text": False,
            "error": f"Could not reopen exported PDF: {type(exc).__name__}",
        }
