"""Generate deterministic synthetic fixtures for PDFuse Step 1 tests (no real student data)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def generate_all(out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Three-page searchable report PDF with distinct markers per page
    report_path = out_dir / "report_3page.pdf"
    c = canvas.Canvas(str(report_path), pagesize=A4)
    pages_text = [
        ("PDFuse Synthetic Lab Report - Page 1", "MARKER_REPORT_PAGE_ONE conflict serializability"),
        ("PDFuse Synthetic Lab Report - Page 2", "MARKER_REPORT_PAGE_TWO remove this duplicate page"),
        ("PDFuse Synthetic Lab Report - Page 3", "MARKER_REPORT_PAGE_THREE final results table summary"),
    ]
    for idx, (title, body) in enumerate(pages_text, start=1):
        c.setFont("Helvetica-Bold", 20)
        c.drawString(60, 760, title)
        c.setFont("Helvetica", 13)
        c.drawString(60, 710, body)
        c.drawString(60, 675, f"Synthetic test fixture page {idx} of 3 for automated verification.")
        c.showPage()
    c.save()

    # 2. Landscape JPEG photo (distinct wide rectangle with blue/gold bands)
    photo1_path = out_dir / "photo_landscape.jpg"
    img1 = Image.new("RGB", (800, 500), (28, 72, 148))
    d1 = ImageDraw.Draw(img1)
    d1.rectangle([30, 30, 770, 470], outline=(245, 208, 66), width=12)
    d1.rectangle([80, 120, 720, 220], fill=(245, 208, 66))
    d1.text((120, 160), "PHOTO ONE - LANDSCAPE 800x500", fill=(15, 20, 35))
    img1.save(photo1_path, format="JPEG", quality=90)

    # 3. Portrait PNG photo (distinct tall rectangle with green/white bands)
    photo2_path = out_dir / "photo_portrait.png"
    img2 = Image.new("RGB", (480, 720), (22, 110, 82))
    d2 = ImageDraw.Draw(img2)
    d2.rectangle([24, 24, 456, 696], outline=(235, 248, 242), width=10)
    d2.rectangle([60, 100, 420, 220], fill=(235, 248, 242))
    d2.text((90, 150), "PHOTO TWO - PORTRAIT 480x720", fill=(10, 50, 38))
    img2.save(photo2_path, format="PNG")

    # 4. Corrupt file disguised as a PDF
    corrupt_path = out_dir / "corrupt.pdf"
    corrupt_path.write_bytes(b"NOT_A_REAL_PDF_CONTENT_123456")

    return {
        "report": report_path,
        "photo1": photo1_path,
        "photo2": photo2_path,
        "corrupt": corrupt_path,
    }


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "generated"
    paths = generate_all(target)
    for k, v in paths.items():
        print(f"{k}: {v} ({v.stat().st_size} bytes)")
