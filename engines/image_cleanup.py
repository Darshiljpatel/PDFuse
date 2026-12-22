"""Non-destructive photo cleanup using pure Pillow (HPND, zero extra dependencies).

Designed to make phone photos of printed/handwritten notes clean and readable
while preserving faint pencil strokes.
"""

from __future__ import annotations

from typing import Any

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps


def normalize_cleanup(cleanup: dict[str, Any] | None) -> dict[str, Any]:
    if not cleanup:
        return {"grayscale": False, "contrast": 1.0, "shadow_reduction": 0.0}
    grayscale = bool(cleanup.get("grayscale", False))
    try:
        contrast = float(cleanup.get("contrast", 1.0))
    except (TypeError, ValueError):
        contrast = 1.0
    try:
        shadow = float(cleanup.get("shadow_reduction", 0.0))
    except (TypeError, ValueError):
        shadow = 0.0
    return {
        "grayscale": grayscale,
        "contrast": round(max(0.6, min(2.2, contrast)), 2),
        "shadow_reduction": round(max(0.0, min(1.0, shadow)), 2),
    }


def has_cleanup(cleanup: dict[str, Any] | None) -> bool:
    if not cleanup:
        return False
    return (
        bool(cleanup.get("grayscale", False))
        or abs(float(cleanup.get("contrast", 1.0)) - 1.0) > 0.01
        or float(cleanup.get("shadow_reduction", 0.0)) > 0.01
    )


def apply_shadow_reduction(img: Image.Image, strength: float) -> Image.Image:
    """Normalize uneven phone-photo illumination while preserving faint pencil marks."""
    s = max(0.0, min(1.0, float(strength)))
    if s <= 0.01:
        return img

    gray_bg = img.convert("L")
    # Downscale to estimate smooth illumination field quickly on CPU
    small_w = max(32, gray_bg.width // 8)
    small_h = max(32, gray_bg.height // 8)
    bg_est = gray_bg.resize((small_w, small_h), Image.Resampling.BILINEAR)
    bg_est = bg_est.filter(ImageFilter.GaussianBlur(radius=max(6, min(24, small_w // 8))))
    bg_full = bg_est.resize(gray_bg.size, Image.Resampling.BILINEAR)

    if img.mode == "L":
        # Divide pixel by background estimate and blend with original
        # Using lookup-safe formula: normalized = min(255, px * 255 / max(bg, 32))
        px = list(img.getdata())
        bg = list(bg_full.getdata())
        out = [
            int(p * (1.0 - s) + min(255, (p * 245) / max(b, 32)) * s)
            for p, b in zip(px, bg)
        ]
        res = Image.new("L", img.size)
        res.putdata(out)
        return res

    # RGB: compute bright paper lift from inverted background estimate
    inv_bg = ImageOps.invert(bg_full).convert("RGB")
    lifted = ImageChops.add(img, inv_bg, scale=1.0, offset=0)
    return Image.blend(img, lifted, alpha=s * 0.65)


def apply_photo_cleanup(img: Image.Image, cleanup: dict[str, Any] | None) -> Image.Image:
    """Apply grayscale, shadow reduction, and contrast enhancement non-destructively."""
    opts = normalize_cleanup(cleanup)
    if not has_cleanup(opts):
        return img

    work = img
    if opts["grayscale"]:
        work = work.convert("L")
    elif work.mode != "RGB":
        work = work.convert("RGB")

    if opts["shadow_reduction"] > 0.01:
        work = apply_shadow_reduction(work, opts["shadow_reduction"])

    if abs(opts["contrast"] - 1.0) > 0.01:
        work = ImageEnhance.Contrast(work).enhance(opts["contrast"])

    # Convert back to RGB for consistent PDF/PNG embedding
    if work.mode != "RGB":
        work = work.convert("RGB")
    return work
