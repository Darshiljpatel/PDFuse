# PDFuse Build Progress

> **Architecture constraint:** Zero-cost, 100% local, offline-ready. No paid APIs, cloud OCR, or subscription services. Open-source licenses tracked in [LICENSES.md](LICENSES.md).

## Completed

### Step 1 — Organize & Export MVP (`2026-12-22`)
- [x] FastAPI local backend (`api/`), SQLite persistence, immutable source storage (`data/sources/`)
- [x] Local permissive-license PDF/image engine (`engines/pdf_ops.py`: `pypdf`, `pypdfium2`, `Pillow`)
- [x] Optional engine detection (`engines/capabilities.py`: Tesseract, OCRmyPDF, LibreOffice, veraPDF, Ollama)
- [x] Magic-byte sniffing, EXIF orientation transpose, safe filename sanitization, optimistic concurrency (`409`), idempotent `POST /jobs`
- [x] Atomic temp-write-then-rename export with dual-reader verification (`pypdf` + `pypdfium2`)
- [x] Synthetic fixture generator (`fixtures/generate_fixtures.py`) & 7/7 passing pytest tests (`tests/test_step1_acceptance.py`)
- [x] PowerShell scripts (`scripts/setup.ps1`, `scripts/start.ps1`, `scripts/test.ps1`) serving UI + API from one localhost origin

### UI/UX Redesign Pass (`2026-12-22`)
- [x] Warm-white (`#FDFBF8`) + coral-red (`#F34F4F`) design system with CSS custom property tokens
- [x] Offline bundled **`@fontsource-variable/inter`** (OFL-1.1, zero CDN requests)
- [x] Reusable components in `web/src/components/`: `Navbar`, `PDFuseLogo`, `UploadDropzone`, `DocumentIllustration`, `QuickTools`, `ToolCard`, `RecentFiles`, `FileRow`, `FileActionMenu`, `SettingsMenu`, `EmptyState`, `PrimaryButton`, `AllToolsView`, `WorkspaceView`, `PageCard`
- [x] Truthful Step 1 format text (`PDF, JPG, PNG or WebP`) — no unimplemented formats advertised
- [x] Quick tools grid with custom outline SVG icons & exact hex colors (`#ED4949`, `#285795`, `#608A50`, `#74538D`, `#ED9700`, `#287C7C`); `Merge PDF` connected, upcoming tools labeled `Coming soon`
- [x] Real `Recent files` table backed by `GET /projects` + `DELETE /projects/{id}` with clean empty state (no hardcoded fake rows)
- [x] Consistent warm-white + coral-red restyling of Step 1 Workspace (`WorkspaceView` + `PageCard`)
- [x] Verified via headless Microsoft Edge CDP across **all 7 viewports** (`1920×1080`, `1536×864`, `1366×768`, `1024×768`, `768×1024`, `390×844`, `360×800`) — **0 horizontal overflow**, **0 console/runtime errors**
- [x] Re-verified production build (`npm run build`) and full Step 1 pytest suite (**7 / 7 passed in 1.83s**)

### Step 2 — Split, Ranges, Crop, Page Numbers, Images, N-Up, Worker & Recovery (`2026-12-22`)
- [x] 1-based range parser & validator (`engines/ranges.py`: supports `-`, `–`, out-of-range/reversed rejection)
- [x] Split by named ranges → verified ZIP with `manifest.json` mapping output pages to original sources (`export_split_zip`)
- [x] Non-destructive visible crop (`crop_json` persisted in SQLite with backward-compatible migration; mapped cleanly across all 4 rotations; honest visible-boundary note)
- [x] Blank A4 page insertion (`POST /projects/{id}/blank`) & reverse page order
- [x] Vector page numbers via `reportlab` (BSD-3-Clause: `1 / N`, `1, 2, 3`, `Page 1 of N`, position, skip cover sheet)
- [x] PDF pages → ordered PNG/JPG ZIP with DPI selector (`72–300`), optional page range filter & `manifest.json` (`export_images_zip`)
- [x] A4 print N-up layout (`2`, `4`, `6` slides per sheet + optional ruled note margin) preserving searchable vector text
- [x] Local background worker (`api/worker.py`) with atomic job claiming, live progress, cooperative cancellation (`DELETE /jobs/{id}`), startup interrupted-job recovery & orphan `.tmp` cleanup
- [x] Step 2 UI controls matching approved warm-white + coral-red design system (`Split PDF` unlocked on homepage, `PDF | Split | Images` tabs, crop sliders, live progress/Cancel/Retry card)
- [x] Full verification: **16 / 16 pytest tests passed** (`7.65s`), `tsc -b && vite build` clean, live Edge CDP Split ZIP export verified (**0 console errors**)

### Step 3 — Submission Checker, Photo Cleanup & Adaptive Compression (`2026-12-22`)
- [x] Non-destructive photo cleanup (`engines/image_cleanup.py`: pure Pillow HPND — grayscale preserving faint pencil strokes, contrast, background-normalized shadow reduction, live preview query params on `/sources/{id}/pages/{n}/thumb`, persisted in SQLite `placed_pages.cleanup_json`)
- [x] Submission checker (`engines/submission.py`: flags rotated, unusually small, apparently blank, visually duplicate, no-text pages, and decimal byte-limit violations)
- [x] Safe submission filename builder (course, roll number, assignment → Windows-safe `.pdf`)
- [x] Local presets stored in SQLite (`GET/POST/DELETE /presets`, seeded with `Lab submission` & `Exam revision`)
- [x] Adaptive byte-limit compression (`operation: "compress"`): lossless stream optimization first, then bounded image profiles (`200/85`, `160/75`, `130/65`, `110/55`), preserves digital vector text, strict `< target_bytes` decimal rule (`2 MB = 2,000,000 B`, MiB shown separately), candidate comparison table in UI, honest warning if target is unreachable
- [x] Unlocked **`Compress`** on homepage Quick tools grid & added **`Size`** tab + Photo cleanup sliders in `WorkspaceView`

### Step 4 — Page Classification, Search, TXT Export & Optional Local OCR (`2026-12-22`)
- [x] OCR module (`engines/ocr.py`): page-level classifier (`digital_text`, `image_only_scan`, `mixed`, `blank` — lone page numbers never skip a full scan), Tesseract TSV confidence parser, exact Levenshtein CER calculator, page-delimited TXT transcript export (`GET /projects/{id}/text`), case-insensitive workspace text search (`POST /projects/{id}/search`)
- [x] Optional local `ocrmypdf` + `tesseract` job runner (`operation: "ocr"`) using argument arrays, isolated temp directory, cooperative cancellation, and output verification — fails honestly with Windows/WSL install commands when binaries are not installed (never fabricates OCR text)
- [x] Unlocked **`Scan & OCR`** card on homepage & added **`OCR`** tab in `WorkspaceView` showing real engine status, page classification badges, jump-to-page search hits, TXT download, and Run OCR button
- [x] Full verification: **24 / 24 pytest tests passed** (`11.09s`), `tsc -b && vite build` clean (`263.94 kB` JS / `80.87 kB` gzip)

### Global UI Consistency Pass (`2026-12-22`)
- [x] Unified typography (`Inter Variable` everywhere; `.mono` uses `font-variant-numeric: tabular-nums` instead of switching font families; only inline shell commands in `<code>` use monospace; PDF document content untouched)
- [x] Replaced uppercase micro-headings (`SOURCES`, `PAGE PLAN`, `INSPECTOR & EXPORT`, `EXPORT SETTINGS`, `COMPRESSION CANDIDATES`, `INSTALLED ENGINES`) with calm sentence-case `#171717` headings matching the approved homepage
- [x] Unified card hierarchy across all screens: crisp white `#FFFFFF` cards (`1px solid #D6D3D1`, `14px` radius) directly on warm cream `#FDFBF8` canvas
- [x] Aligned workspace toolbar & 3-column grid to exact shared container width (`min(1380px, 88%)`), unified button heights (`40px`) and radii (`10px`), and added color-coded active tool badge matching homepage Quick tools colors
- [x] Documented single source of truth in [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md)
- [x] Verified computed `fontFamily` (`Inter Variable`), `overflow=False`, and `0` console errors across Home, Merge, Compress, OCR (`1366×840`), and mobile Workspace (`390×844`)

### Step 5 — Core Release Polish, Help Screen & Offline Verification (`2026-12-22`)
- [x] Added Windows environment doctor script (`scripts/check.ps1`)
- [x] Added global keyboard shortcuts (`Ctrl+Z`, `Ctrl+Y` / `Ctrl+Shift+Z`, `?`, `Esc`)
- [x] Added accessible `HelpModal` matching [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md), wired from `SettingsMenu` and `?`
- [x] Verified built `web/dist` contains zero external CDN references and bundles offline Inter Variable `.woff2` fonts
- [x] Verified all PowerShell launcher/setup/test/check scripts exist & **27 / 27 pytest tests passed**

### Step 6 — Advanced Utilities & Optional Engine Adapters (`2026-12-22`)
- [x] Watermarks (`POST /projects/{id}/tools/watermark` — translucent angled overlay via `reportlab`, BSD-3-Clause)
- [x] Metadata removal (`POST /projects/{id}/tools/sanitize-metadata` — strips `/Info` & XMP `/Metadata`)
- [x] Password protection (`POST /projects/{id}/tools/protect` — AES-128 encryption; passwords never logged or saved)
- [x] Side-by-side text comparison (`POST /tools/compare` — page-by-page unified diff)
- [x] Best-effort PDF repair (`POST /tools/repair` — recovers readable pages into a new copy)
- [x] Headless LibreOffice conversion adapter (`engines/utilities.py` — isolated profile, honest setup error when not installed)
- [x] Full verification: **30 / 30 pytest tests passed**

### Step 7 — Optional Local Study Search (SQLite FTS5 + Ollama) (`2026-12-22`)
- [x] Opt-in cross-workspace SQLite FTS5 index (`POST/DELETE /study/index/{project_id}`) with BM25 ranking & snippets
- [x] Local study status & Ollama probe (`GET /study/status` hitting `127.0.0.1:11434` only)
- [x] Page-cited FTS5 search (`POST /study/search`) & grounded local Ollama QA (`POST /study/ask`) that abstains honestly when evidence is missing or Ollama is offline
- [x] Full verification: **31 / 31 pytest tests passed**

## Roadmap Status
All planned milestones (**Steps 1–7**, UI/UX Redesign, and Global UI Consistency Pass) are implemented, verified, and pushed individually to GitHub.
