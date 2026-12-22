# Open-Source License Audit — PDFuse

PDFuse follows a **zero-cost, 100% local, offline-ready** architecture. No paid APIs,
no cloud OCR, and no subscription services are used anywhere in this repository.

## Step 1 Python Dependencies (`api/requirements.txt`)

| Package | Version | License | Notes |
| --- | --- | --- | --- |
| `fastapi` | `0.115.0` | MIT | Local REST API & static file serving |
| `uvicorn` | `0.30.6` | BSD-3-Clause | Local ASGI server bound to `127.0.0.1` |
| `pydantic` | `2.9.2` | MIT | Request/response schema validation |
| `python-multipart` | `0.0.12` | Apache-2.0 | Multipart file uploads |
| `pillow` | `11.3.0` | HPND (MIT-CMU) | Photo decoding, EXIF orientation, RGB conversion, PDF image page export |
| `pypdf` | `6.9.2` | BSD-3-Clause | Native PDF inspection, lossless page assembly, rotation, export verification |
| `pypdfium2` | `5.16.0` | Apache-2.0 / BSD-3-Clause | Local PDF page thumbnail rendering via PDFium (avoids AGPL PyMuPDF) |
| `reportlab` | `5.1.0` | BSD-3-Clause | Synthetic PDF fixture generation for automated tests |
| `cryptography` | `49.0.0` | Apache-2.0 / BSD-3-Clause | AES-128 PDF password encryption & decryption via `pypdf` |
| `pytest` | `8.3.3` | MIT | Unit and integration tests |
| `httpx` | `0.27.2` | BSD-3-Clause | FastAPI `TestClient` transport |

## Step 1 Frontend Dependencies (`web/package.json`)

| Package | License | Notes |
| --- | --- | --- |
| `react`, `react-dom` | MIT | UI library |
| `vite`, `@vitejs/plugin-react` | MIT | Dev server & production bundler |
| `typescript` | Apache-2.0 | Type safety |
| `@dnd-kit/core`, `@dnd-kit/sortable`, `@dnd-kit/utilities` | MIT | Drag-and-drop & keyboard-accessible page reordering |
| `lucide-react` | ISC | Local SVG icons (no external icon CDN) |
| `@fontsource-variable/inter` | OFL-1.1 | Offline bundled Inter variable font (zero external CDN requests) |

## Future Optional Local Engines (Not Installed / Not Required in Step 1)

| Tool | License | Planned Step |
| --- | --- | --- |
| `pikepdf` | MPL-2.0 | Compression / object stream optimization / repair |
| `Tesseract` | Apache-2.0 | Printed OCR |
| `OCRmyPDF` | MPL-2.0 | Searchable OCR PDF layer |
| `LibreOffice` | MPL-2.0 | DOCX/PPTX/XLSX to PDF |
| `pdfplumber` | MIT | Table extraction |
| `python-docx` / `openpyxl` / `python-pptx` | MIT | Reverse Office exports |
| `veraPDF` | GPL-3.0 / MPL-2.0 | PDF/A validation |
| `Ollama` | MIT | Optional local AI study assistant |

> **Note on PyMuPDF (`fitz`):** PyMuPDF is **AGPL-3.0** (free for personal/local use, copyleft if redistributed closed-source). Step 1 intentionally uses permissive libraries (`pypdf` + `pypdfium2` + `Pillow`) instead so the core has zero AGPL requirements. Any future decision to add AGPL tooling will be confirmed with you first.
