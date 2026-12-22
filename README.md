# PDFuse

A zero-cost, 100% local, offline-ready personal PDF workbench for students.

> **Architecture constraint:** Zero paid APIs, zero cloud OCR, zero subscription services. All document processing runs locally on your machine. Open-source licenses are audited in [LICENSES.md](LICENSES.md).

## Current Status — Step 4 Complete

- [x] **Step 1 — Organize & Export MVP:** Drop zone, source file list, magic-byte file inspection, thumbnails, drag-and-drop (`dnd-kit`) + keyboard reordering, rotate 90° CW, duplicate (independent `instance_id`), remove, undo/redo, SQLite persistence, immutable source storage, atomic temp-write-then-rename export, second-reader verification, exact byte count display, single localhost origin.
- [x] **UI/UX Redesign:** Warm-white (`#FDFBF8`) + coral-red (`#F34F4F`) design system, offline bundled Inter Variable font, responsive across desktop/tablet/mobile (`1920×1080` down to `360×800`).
- [x] **Step 2 — Split, Ranges, Crop, Page Numbers, Image Export, A4 Print Layout, Background Worker & Cancellation**
- [x] **Step 3 — Submission Checker, Photo Cleanup & Adaptive Byte-Limit Compression**
- [x] **Step 4 — Page Classification, Search, TXT Export & Optional Local OCR (Tesseract + OCRmyPDF)**
- [ ] **Step 5 — Windows Packaging, Keyboard Polish, Offline Verification & Error Help**
- [ ] **Step 6 — Advanced Release (Annotations, Forms, Redaction, LibreOffice Conversions, PDF/A, Compare)**
- [ ] **Step 7 — Optional Study Search (SQLite FTS + Ollama local models)**

## Folder Layout

- `web/` — React + TypeScript + Vite UI (built to `web/dist` and served by FastAPI on one origin)
- `api/` — FastAPI server, Pydantic schemas, SQLite storage, pinned `requirements.txt`
- `engines/` — Local capability detector and PDF/image processing adapters
- `fixtures/` — Synthetic test fixture generator (`fixtures/generated/`)
- `tests/` — Automated pytest unit & integration tests
- `scripts/` — PowerShell scripts: `setup.ps1`, `start.ps1`, `test.ps1`

## Windows Commands

```powershell
# First-time setup (creates .venv, installs pinned Python + npm deps, builds UI)
.\scripts\setup.ps1

# Start PDFuse locally on http://127.0.0.1:8000
.\scripts\start.ps1

# Run automated tests and verify frontend production build
.\scripts\test.ps1
```

## Step 1 Verification Results (2026-12-22)

- **Python tests (`pytest -v`):** **7 / 7 passed** in `2.57s`
  - Magic-byte sniffing (`PDF`, `JPEG`, `PNG`, `WebP`, rejects disguised text)
  - Filename sanitization (Windows forbidden chars, path traversal `..`, Unicode names)
  - Rotation normalization (multiple-of-90° clockwise validation)
  - `GET /capabilities` reports `zero_cost_local: true`, `offline_core_ready: true` with missing optional engines cleanly non-blocking
  - Corrupt file skipped with per-file error without blocking valid uploads
  - **Section 04 5-page acceptance scenario:** 3-page searchable report + 2 photos → remove page 2 → duplicate photo 1 and rotate only its copy 90° CW → verified **5 pages**, report page 1 & 3 searchable text preserved, page 2 marker absent, original landscape photo unchanged while rotated duplicate is portrait (confirmed via both `pypdf` and `pypdfium2`), stale revision returns `409`, idempotent `POST /jobs` returns existing job, downloaded `Content-Length` matches exact byte count, original source SHA-256 checksums untouched
  - Duplicate source filenames remain distinct by source ID
- **Frontend production build (`npm run build`):** Passed (`tsc -b && vite build`, `214.83 kB` JS / `68.30 kB` gzip, `9.63 kB` CSS)
- **Single-origin smoke test:** Served `http://127.0.0.1:8765/` (`200 OK`, `text/html`) and `/capabilities` (`200 OK`)

## Known Limits & Notes (Step 1)

- Password-protected PDFs are not yet unlocked (scheduled for advanced release).
- Export currently runs synchronously inside `POST /jobs` (single local background worker + cancellation come in Step 2).
- Optional external engines (Tesseract, OCRmyPDF, LibreOffice, veraPDF, Ollama) are not installed on this laptop yet; core merging/organizing/exporting works 100% offline without them.
- `pypdfium2` was upgraded from yanked `4.30.1` to `5.16.0` (avoiding upstream text-extraction regression `crbug.com/387277993`).
- `npm install` reported 2 audit advisories (1 moderate, 1 critical — not fixed with `--force` to avoid breaking Vite 5; review before any redistribution).
- No Playwright browser tests yet (unit + API + dual-reader PDF verification are complete; Playwright E2E planned later).
