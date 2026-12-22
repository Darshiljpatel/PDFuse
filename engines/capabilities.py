"""Detect optional free local engines without blocking core PDF workflows."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def _find_exe(name: str, windows_fallbacks: list[str] | None = None) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    venv_dir = Path(sys.executable).parent
    for suffix in (".exe", ""):
        venv_candidate = venv_dir / f"{name}{suffix}"
        if venv_candidate.is_file():
            return str(venv_candidate)
    for candidate in windows_fallbacks or []:
        if Path(candidate).is_file():
            return candidate
    return None


def _get_version(exe: str, args: list[str]) -> str | None:
    try:
        proc = subprocess.run(
            [exe, *args],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        out = (proc.stdout or proc.stderr or "").strip().splitlines()
        return out[0][:120] if out else None
    except Exception:
        return None


def detect_capabilities() -> dict[str, Any]:
    """Return installed local libraries and optional external tools."""
    tesseract = _find_exe(
        "tesseract",
        [r"C:\Program Files\Tesseract-OCR\tesseract.exe"],
    )
    ocrmypdf = _find_exe("ocrmypdf")
    libreoffice = _find_exe(
        "soffice",
        [r"C:\Program Files\LibreOffice\program\soffice.exe"],
    )
    verapdf = _find_exe("verapdf")
    ollama = _find_exe("ollama")

    ocr_langs: list[str] = []
    if tesseract:
        try:
            proc = subprocess.run(
                [tesseract, "--list-langs"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            lines = (proc.stdout or "").splitlines()
            ocr_langs = [ln.strip() for ln in lines if ln.strip() and not ln.startswith("List of")]
        except Exception:
            ocr_langs = []

    has_pypdf = importlib.util.find_spec("pypdf") is not None
    has_pdfium = importlib.util.find_spec("pypdfium2") is not None
    has_pillow = importlib.util.find_spec("PIL") is not None

    return {
        "zero_cost_local": True,
        "offline_core_ready": bool(has_pypdf and has_pdfium and has_pillow),
        "features": {
            "merge_organize": {
                "available": bool(has_pypdf and has_pdfium and has_pillow),
                "step": 1,
                "reason": None if (has_pypdf and has_pdfium and has_pillow) else "Install api/requirements.txt",
            },
            "split_ranges": {
                "available": bool(has_pypdf and has_pdfium and has_pillow),
                "step": 2,
                "reason": None if (has_pypdf and has_pdfium and has_pillow) else "Install api/requirements.txt",
            },
            "image_export": {
                "available": bool(has_pdfium and has_pillow),
                "step": 2,
                "reason": None if (has_pdfium and has_pillow) else "Install api/requirements.txt",
            },
            "nup_print_layout": {
                "available": bool(has_pypdf and has_pillow),
                "step": 2,
                "reason": None if (has_pypdf and has_pillow) else "Install api/requirements.txt",
            },
            "compression": {
                "available": bool(has_pypdf and has_pdfium and has_pillow),
                "step": 3,
                "reason": None if (has_pypdf and has_pdfium and has_pillow) else "Install api/requirements.txt",
            },
            "submission_checker": {
                "available": bool(has_pypdf and has_pdfium and has_pillow),
                "step": 3,
                "reason": None,
            },
            "ocr": {
                "available": bool(tesseract and ocrmypdf),
                "step": 4,
                "reason": (
                    None
                    if (tesseract and ocrmypdf)
                    else "Optional: install Tesseract + OCRmyPDF locally (or via WSL2) to run OCR on scans"
                ),
            },
            "utilities": {
                "available": bool(has_pypdf and has_pillow),
                "step": 6,
                "reason": None,
            },
            "office_to_pdf": {
                "available": bool(libreoffice),
                "step": 6,
                "reason": (
                    None
                    if libreoffice
                    else "Optional: install LibreOffice locally"
                ),
            },
            "pdfa_validate": {
                "available": False,
                "step": 6,
                "reason": "Optional: install veraPDF locally" if not verapdf else "Scheduled for advanced release",
            },
            "study_ai_ollama": {
                "available": bool(ollama),
                "step": 7,
                "reason": (
                    None
                    if ollama
                    else "FTS5 study search ready offline; install Ollama locally for AI answers"
                ),
            },
        },
        "engines": {
            "pypdf": {"available": has_pypdf, "license": "BSD-3-Clause"},
            "pypdfium2": {"available": has_pdfium, "license": "Apache-2.0 / BSD-3-Clause"},
            "pillow": {"available": has_pillow, "license": "HPND"},
            "tesseract": {
                "available": bool(tesseract),
                "version": _get_version(tesseract, ["--version"]) if tesseract else None,
                "languages": ocr_langs,
                "license": "Apache-2.0",
            },
            "ocrmypdf": {
                "available": bool(ocrmypdf),
                "version": _get_version(ocrmypdf, ["--version"]) if ocrmypdf else None,
                "license": "MPL-2.0",
            },
            "libreoffice": {
                "available": bool(libreoffice),
                "version": _get_version(libreoffice, ["--version"]) if libreoffice else None,
                "license": "MPL-2.0",
            },
            "verapdf": {
                "available": bool(verapdf),
                "version": _get_version(verapdf, ["--version"]) if verapdf else None,
                "license": "GPL-3.0 / MPL-2.0",
            },
            "ollama": {
                "available": bool(ollama),
                "version": _get_version(ollama, ["--version"]) if ollama else None,
                "license": "MIT",
            },
        },
    }
