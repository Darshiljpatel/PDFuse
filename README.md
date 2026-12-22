# PDFuse

A zero-cost, 100% local, offline-ready personal PDF workbench for students.

Combine PDFs and photos, reorder and clean pages, split by ranges, compress toward exact portal upload limits, search text, and export verified copies — all locally on your laptop with no paid APIs, cloud OCR, or subscriptions.

## Highlights

- **Zero cost & local-only:** Every operation executes on your machine using free, open-source libraries. No files ever leave your device.
- **Offline-ready core:** Core PDF and image workflows work completely offline after installation, including a locally bundled **Inter Variable** font.
- **Non-destructive editing:** Original source files stay immutable in local storage. Reordering, rotating, cropping, photo cleanup, and duplicating pages only update the workspace plan.
- **Verified exports:** Outputs are written atomically, reopened to verify integrity and page count, and report exact decimal byte sizes (plus MiB separately).

## Features

### Available Now
- **Organize & merge:** Import PDFs, JPG, PNG, and WebP files (validated via magic bytes). Drag-and-drop or keyboard-reorder pages (`Alt+←/→`), rotate 90° clockwise (`R`), duplicate independently, remove (`Del`), reverse order, insert blank A4 pages, and undo/redo.
- **Split & extract:** Split a workspace by named 1-based page ranges (e.g., `1-3, 5, 7–9`) into a verified ZIP containing separate PDFs and a `manifest.json` mapping output pages back to sources.
- **Visible crop & page numbers:** Adjust non-destructive crop margins across any rotation and add vector page numbers (`1 / N`, `1, 2, 3`, `Page 1 of N`, with optional skip cover sheet).
- **Image export & A4 print layout:** Render selected pages to ordered PNG or JPG archives (`72–300 DPI`) or lay out `2`, `4`, or `6` slides per A4 sheet with an optional ruled note margin.
- **Submission checker & adaptive compression:** Save reusable presets, build safe submission filenames (course, roll number, assignment), flag rotated/small/blank/duplicate pages, and compress toward strict decimal byte limits while comparing tried profiles and keeping digital text searchable.
- **Photo cleanup:** Non-destructive grayscale, contrast, and shadow reduction with live thumbnail previews (designed to preserve faint pencil marks).
- **Search, classification & OCR support:** Classify pages (`digital_text`, `image_only_scan`, `mixed`, `blank`), search workspace text with click-to-jump matches, export page-delimited TXT transcripts, and run optional local **Tesseract + OCRmyPDF** when installed.
- **Background worker & recovery:** Asynchronous local job queue with progress tracking, cooperative cancellation, atomic claiming, and restart recovery that preserves original sources.

### Planned
- Annotations, fillable AcroForm fields, visual signatures, and true redaction
- Local Office and format conversions (LibreOffice, DOCX, Excel/CSV tables, PowerPoint)
- Password protection, best-effort repair, side-by-side compare, and PDF/A validation
- Optional local AI study search powered by **Ollama**

## Architecture & Tech Stack

- **Frontend (`web/`):** React, TypeScript, Vite, `dnd-kit`, `lucide-react`, bundled `@fontsource-variable/inter`
- **Backend (`api/`):** FastAPI, Pydantic, Uvicorn, SQLite, single local background worker
- **Engines (`engines/`):** `pypdf`, `pypdfium2`, `Pillow`, `reportlab` (zero AGPL dependencies in the core stack)
- **Single local origin:** FastAPI serves the built UI (`web/dist`) and REST API together on `http://127.0.0.1:8000`

## Folder Layout

```text
web/        React + TypeScript + Vite workbench UI
api/        FastAPI server, SQLite persistence, schemas, local worker
engines/    PDF, image, range, compression, submission, OCR & capability adapters
fixtures/   Synthetic test fixture generator
tests/      Automated pytest unit and integration test suites
scripts/    Windows PowerShell setup, start, and test scripts
```

## Quick Start (Windows)

```powershell
# 1. First-time setup (creates .venv, installs pinned Python & npm deps, builds UI)
.\scripts\setup.ps1

# 2. Start PDFuse locally on http://127.0.0.1:8000
.\scripts\start.ps1

# 3. Run automated tests and verify frontend production build
.\scripts\test.ps1
```

## Optional Local Engines

Core PDF organizing, splitting, image export, A4 layouts, photo cleanup, compression, page classification, and text search work without any external installs. Optional tools enhance extra workflows automatically when installed locally:

- **Tesseract + OCRmyPDF:** Offline OCR on scanned PDFs (native Windows install or WSL2)
- **LibreOffice:** Local Office-to-PDF conversions *(planned)*
- **veraPDF:** PDF/A validation *(planned)*
- **Ollama:** Local models for optional study assistant features *(planned)*

## Documentation

- [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) — UI tokens, typography, layout rules, and reusable components
- [LICENSES.md](LICENSES.md) — Open-source license audit for all dependencies and optional engines
- [PROGRESS.md](PROGRESS.md) — Detailed development log and verification history

## Privacy & Security Defaults

- Server binds strictly to `127.0.0.1` with localhost origin validation on mutating requests.
- Uploaded files are sniffed by magic bytes, capped for size/page/pixel safety, and stored with random IDs.
- Document text, contents, and passwords are never written to logs.
