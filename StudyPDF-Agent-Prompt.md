# StudyPDF — coding agent build specification

Read this entire file and implement the application in the current folder. Use the milestones in section 9, acceptance tests in section 10 and delivery instructions in section 11. Page references refer to the numbered sections below. Start with the first working export. Continue through each milestone, recording test results and blockers in the README. Use the student’s own Windows laptop and local tools. Avoid external deployment.

## 01 — StudyPDF

A personal PDF workbench for students

You have a Word cover sheet, six phone photos of handwritten work and a PDF of results. Your college portal accepts one file under 2 MB. Build a workspace that brings those sources together and shows exactly what will be submitted.

### The first version worth using

Import two PDFs and three JPGs. Drag the pages into order, rotate a sideways scan, remove a duplicate and save a new PDF. Reopen it and verify the page count, orientation and searchable text. This is your first weekend target.

### Three everyday workflows

**Assignment submission**  
Convert the cover sheet, straighten photos, add page numbers, set the portal limit in bytes and compare the compressed copy at 100% zoom. Name the download using course, roll number and assignment.

**Exam preparation**  
Combine lecture slides, printed scans and past papers. Run optical character recognition (OCR) on scans. Search all the notes for “conflict serializability” and jump to the exact page in the original source.

**Forms and reports**  
Fill fields, add a signature image, correct a short line, redact a student ID and export a separate sharing copy. Review the result before sending it anywhere.

### Build for your laptop

Start as a single-user localhost app on your HP Victus. Keep documents on the laptop and run the core tools offline after installation. The CPU is enough for the first release. Make extra engines optional so missing OCR or Office software never blocks a merge.

### What makes this project yours

Save common rules as presets. “Lab submission” could require A4 pages, a cover sheet, fewer than 2,000,000 bytes and a roll number in the filename. “Exam revision” could keep bookmarks, OCR the printed scans and lay out four slides per sheet. Let the student check each warning and choose the final file.

**Start with a task you already do**  
Use your next assignment as the usability test. Keep synthetic copies for the automated tests. Compare time taken, upload failures and manual corrections with your current process.

## 02 — What the app should do

Build in layers so each release is useful on its own.

### Release A   /   Organize and submit

**Page organizer**  
Merge files, split by range, extract pages, remove, duplicate, reorder, reverse, insert blanks, rotate, crop and undo. Offer drag-and-drop and keyboard move controls. Export one file or a ZIP of sections.

**Images and printing**  
JPG, PNG and WebP to PDF. Render selected PDF pages to JPG or PNG. Fit to A4 or preserve source size. Print 2, 4 or 6 slides per sheet with optional note margins.

**Submission checker**  
Set a byte limit and page-count rule. Flag rotated, unusually small, apparently blank or repeated pages for review. Add a cover sheet, page numbers and a safe filename. Show exact output size.

### Release B   /   Read, scan and edit

**Scan and OCR**  
Import camera images or scanned PDFs. Correct perspective, skew and orientation. Offer grayscale and contrast previews. Add searchable text, copy text, download TXT and locate uncertain words.

**Editor**  
Add text, images, arrows, ink, highlights, comments, stamps, dates and watermarks. Fill standard AcroForm fields, place a drawn signature and optionally flatten a copy. Support constrained text replacement and true redaction.

**Conversions**  
DOCX, PPTX and XLSX to PDF. PDF to text, DOCX, slide images in PPTX, and selected tables in CSV/XLSX. Preview each conversion and surface unsupported layouts. See page 6.

### Release C   /   Advanced tools

**Document utilities**  
Side-by-side comparison, visual differences, bookmarks, metadata removal, batch presets, password protection, opening with the known password, PDF/A export with validation and best-effort repair to a new file.

**Study tools**  
Search across opted-in notes, create a chapter pack, find repeated questions and add optional page-cited answers with LangChain. Prioritize the submission and scan workflows before AI.

**How to keep scope manageable**  
Ship the organizer as soon as it passes its tests. Treat each advanced tool as a separate feature with its own fixtures, preview and failure message.

## 03 — One workspace, one page order

All tools should operate on the same page selection and export plan.

### Recommended stack and what you learn

**React + TypeScript**  
Use Vite, PDF.js and dnd-kit. Render visible thumbnails on demand. Use a canvas layer such as Konva for editable marks. Learn coordinate transforms, keyboard interaction and browser memory management.

**Python + FastAPI**  
Use Pydantic for request validation, PyMuPDF for page content and annotations, and pikepdf for structural operations and optimization. Use Pillow and OpenCV for photos. Learn how PDF pages, images and text differ.

**SQLite + local files**  
Store projects, page order, commands, job state and file IDs in SQLite. Keep source files and temporary outputs in separate app-owned directories. Learn transactions, rollback and safe cleanup.

**Worker process**  
Start with one local worker for expensive renders, OCR and conversion. Run external programs with argument arrays, timeouts and their own temporary folders. The API remains responsive while a job runs.

### Workspace design

**Home**  
Show Open files, New project and recent projects the user explicitly saved. Provide quick actions for Merge, Compress, Scan and Convert. A missing engine should show its setup step.

**Editor**  
A thumbnail strip on the left, large zoomable page in the center and contextual controls on the right. Keep Undo, Redo, page count and Export visible. Show the source filename and original page on selection.

**Export**  
Show a split comparison, page count, exact bytes, warnings and destination. Offer Save a copy, Cancel and Retry. Keep a failed job’s project editable.

### Processing sequence

Inspect sources, build the ordered page list, clean selected scans, adjust image quality, recognize the final scan pixels, then add marks and numbering. Apply any redactions to the assembled content before final protection. Reopen and validate the exact export.

**Why the page list matters**  
Represent every placed page by a unique instance ID. Duplicating page 4 creates a new ID, so rotating the duplicate leaves the original untouched. Undo changes the plan without rewriting the source file.

## 04 — Merge, organize and compress

This first build turns unrelated files into one submission-ready document.

### Implement in this order

**1. Inspect**  
Read file type from content, check page counts, page boxes, rotation, text and password requirements. Assign random source IDs. Report an unreadable file by name while allowing usable imports to continue.

**2. Assemble**  
Build an ordered list of source ID, source page, placement ID, crop and rotation. Display one-based pages to users and convert to zero-based engine indices once. Validate ranges such as 1–3, 7, 9–11 and reject out-of-range entries.

**3. Export**  
Copy native PDF pages as PDF objects. Apply photo EXIF orientation before fitting to a page. Keep aspect ratio and margins. Rebuild valid internal links and bookmarks where supported and disclose anything lost.

**4. Split**  
Create a PDF per named range. Use unique filenames in a ZIP and generate a manifest mapping output pages to source pages. Never include discarded pages in an export.

### Compress toward a real upload limit

Use an explicit unit. A 2 MB preset means 2,000,000 bytes. Display MiB separately. If the portal says “under 2 MB,” require strictly fewer bytes. Let the user adjust the rule.

First optimize object streams and remove unused objects. Next try bounded image profiles, for example 200, 160 and 130 dpi with JPEG quality 85, 75 and 65. Apply to suitable photographs and scans. Preserve vector diagrams, typed text and thin line art.

Measure the complete output for each candidate. Keep the best readable candidate that meets the rule. If all attempts miss, display the smallest acceptable result and offer splitting if the portal allows it. Include a zoomed sample of the faintest scan.

### Example decision   /   illustrative sizes

For a strict 2 MB limit, a 2.09 MB result fails. If the 160 dpi export is 1.92 MB and fine labels remain legible, select it ahead of a 1.31 MB copy with blurry diagrams. If the 1.92 MB option is also illegible, flag it for review.

**Acceptance test**  
Combine a three-page report and two photos. Remove the second report page, duplicate one photo and rotate only its copy. Expect five pages. Search the report text, inspect both photos and check the downloaded byte count against the displayed value.

## 05 — Make scanned notes searchable

A scan stores a picture of a page. OCR adds words that can be searched, selected and copied.

### Page-level pipeline

**Classify**  
Extract existing words and measure how much of the page is covered by images. Distinguish digital text, image-only scans and mixed pages. A page number alone should not cause a full scanned page to be skipped.

**Clean the image**  
For photos, let the user adjust four corners and apply a perspective transform. Offer deskew, orientation correction, shadow reduction and optional grayscale. Keep the original visible beside the result and preserve pencil marks.

**Recognize**  
Start with OCRmyPDF and Tesseract for printed English. Add Hindi and Kannada as optional installed language packs. Run only the selected languages. Use around 300 dpi as a starting point for printed scans and benchmark the cost.

**Handle mixed pages**  
Retain the native text. OCR only image regions without existing text coverage, map word boxes back into page coordinates and avoid duplicate text. Let users review ambiguous pages and override classification.

**Review**  
Use Tesseract TSV word boxes and confidence scores for a review panel. Highlight uncertain words on click. Store corrections with page coordinates. Regenerate the corrected text layer and rebuild the search index for those pages.

### What the student receives

Export the original-looking pages with a selectable text layer, a page-delimited TXT file and a report of skipped or uncertain pages. Build TXT from both native and recognized text. Verify highlighting at multiple zoom levels and rotations.

### Handwriting and equations

Treat handwritten notes, matrices, circuit diagrams and mathematical notation as a separate experiment. Preserve their images. Let the student crop a line for manual transcription or test an optional handwriting model. Label uncertain output and provide an editable review step.

**Test the result honestly**  
Manually transcribe ten printed pages. Compare recognized text with that reference using character error rate, calculated as insertions, deletions and substitutions divided by reference characters. Report clean scans, phone photos and handwriting separately.

## 06 — What “convert PDF” really means

The student should know whether the result contains editable content, a table or a picture.

### Inputs to PDF

**DOCX / PPTX / XLSX**  
Use LibreOffice in headless mode with an isolated profile per job. Verify page count and preview fonts, slide boundaries, paper sizes and spreadsheet print areas. Let users select sheets or export ranges when supported.

**Images / text / HTML**  
Apply image orientation and margins. Lay out TXT using an embedded Unicode font. Print local HTML with a sandboxed browser, scripts and remote requests disabled. Support Markdown through sanitized HTML.

### Exports from PDF

**PDF to JPG / PNG**  
Render selected pages at a chosen resolution. Export as a ZIP with ordered names. Provide Extract original images as a separate command because one page may contain many images.

**PDF to Word**  
Read text blocks, spans and coordinates with PyMuPDF. Reconstruct headings, paragraphs, images and simple tables with python-docx. For scans, run OCR first. Offer a text-first output and show a warning for columns, equations or unusual fonts.

**PDF to Excel / CSV**  
Use pdfplumber for digital tables. Let users select a region, inspect cells, correct headers, preserve leading zeros and then export with openpyxl. Escape spreadsheet formula-like text by default. For scanned tables, reconstruct rows from OCR boxes and require review.

**PDF to PowerPoint**  
Use python-pptx. First produce one page image per slide, preserving the page’s appearance. An experimental mode can rebuild titles and body text as editable objects. Clearly label the mode before download.

**PDF to PDF/A**  
Use an appropriate conversion engine, choose a specific profile such as PDF/A-2b and validate with veraPDF. Report pass or failure for that profile. Preserve the source if validation fails.

### Conversion quality gate

Keep fixtures for a one-page resume, two-column paper, spreadsheet with student IDs, slide deck and scanned marks table. Open each output in its target application. Compare content, order, key cells and visibly clipped regions.

**Design decision**  
Start with Office-to-PDF and PDF-to-images. Reverse conversion needs page-layout reconstruction. Give it its own milestone and record known limitations in the UI.

## 07 — Edit without losing the original

Give users a preview of exactly what will change in the exported copy.

### Three editing modes

**Annotate**  
Let the user add text, images, ink, rectangles, highlights and comments. Store coordinates in unrotated PDF page points. Convert browser clicks through the inverse viewer transform, including crop, rotation and zoom.

**Replace a short line**  
Read the selected text span, style and bounding box. Preview the replacement in an available font. Remove the targeted old content and insert the replacement only when it fits safely. Offer resize, cancel or DOCX export for paragraph changes.

**Edit a scan**  
A photographed word is part of an image. Offer an explicit image-area replacement and rerun OCR there. Show the changed area at 100% zoom and keep the source in the project.

### Forms, signatures and private information

**Forms**  
Fill standard text fields, checkboxes and radio groups. Preserve field names and appearance streams. Reopen and verify values. Offer a separate flattened copy for submission. Report unsupported dynamic forms.

**Signature**  
Allow a drawn or imported signature image. Call it a visual signature. Detect existing digital signatures and warn that modifying the document can invalidate them. Keep the signed source intact.

**Redaction**  
Use applied redactions, rewrite a fresh output and remove obsolete hidden content. Check text, OCR layers, intersecting image pixels, metadata, attachments and comments. If verification is incomplete, flag the export for manual review.

**Password and repair**  
Use established library encryption for new protected copies and accept a known password for authorized input. Keep passwords out of logs and saved projects. Attempt damaged-file recovery on a copy and list unreadable or missing pages.

### Extra checks

Compare revisions by matching pages, then show side-by-side text changes and visual differences. Label cropping as a visible boundary change. A cropped region may remain in the underlying PDF.

**Acceptance test**  
Place a unique test ID in text, a scan and a comment. Redact the selected areas, sanitize the copy, reopen it and search extracted text and OCR. Inspect rendered output and embedded images. Repeat with rotated pages and verify nearby labels survive.

## 08 — Files, APIs and background jobs

Use this contract to connect the editor with the local processing engine.

### Data model

**Project and source**  
Store project ID, revision, title and timestamps. Each source has an ID, display name, detected type, byte count, page count, checksum and an app-managed path. Keep source bytes immutable. Use a new revision for every saved edit.

**Page and mark**  
A placed page stores instance ID, source ID, zero-based page index, position, rotation and crop box. A mark references its instance ID, type, point coordinates, content and style. Keep undo/redo commands scoped to the project.

**Job and export**  
Persist job ID, project revision, request ID, operation, immutable options, status, progress, warning codes and output IDs. Save finished files separately from temporary job data. Repeated submissions of the same request ID return the existing job.

### Minimal local API

**POST /projects**  
Create a workspace. POST /projects/{id}/sources accepts a multipart file list. Return a source ID, inspection result and warnings for each item. GET /sources/{id}/pages/{n}/thumb returns its preview.

**PUT /projects/{id}**  
Accept an ordered page plan, marks and expected revision. Validate ownership of each referenced page and bounds. On stale revision return 409 and offer reload or save as a copy.

**POST /jobs**  
Submit the project ID, revision, request ID, operation and settings. Return 202 and a job ID. GET /jobs/{id} exposes progress. DELETE /jobs/{id} requests cancellation. GET /outputs/{id} downloads a verified result.

**GET /capabilities**  
Report which converters, OCR language packs and validators are available. DELETE /projects/{id} removes app-owned data after confirmation and stops active jobs for that project.

### Failure handling

Claim jobs atomically. Write to a new temporary file, validate it, then publish by atomic rename. Recover interrupted jobs on restart. Keep partially written files out of downloads. Stop child processes on cancellation and clean their job folders.

**Local privacy defaults**  
Bind to localhost. Validate app origin, use an app session, cap page and pixel counts, and keep converters isolated with macros disabled. Avoid logging document text. Clear temporary jobs after 24 hours and retain saved workspaces until deletion.

## 09 — A realistic build sequence

Estimates assume one student working 8–10 hours per week. Increase the timeline if a conversion needs more testing.

### Core release   /   approximately 7–9 weeks

**Weekend 1**  
Build one screen with drop zone, file list and thumbnails. Import two PDFs and photos, reorder them and export. Pass the five-page example on page 4. Learn page indices and browser-to-API file handling.

**Weeks 2–3**  
Add split, ranges, crop, undo, save/reopen, page numbers, image export and A4 print layout. Add the local worker and cancellation. Restart the app midway through a job and verify the sources are intact.

**Weeks 4–5**  
Implement the submission checker, photo cleanup and size-target compression. Test a faint pencil page and a vector diagram. Deliver a real assignment locally through this workflow and record where extra manual work was needed.

**Weeks 6–7**  
Add printed English OCR, TXT, search and highlighting. Compare against manual transcripts. Verify that a mixed PDF still contains selectable native text and that OCR does not duplicate it.

**Weeks 8–9**  
Allow time for Windows setup, errors, keyboard controls and packaging. Add a launcher, dependency checks, progress and a small help screen. Verify the core workflow after disconnecting from the internet.

### Advanced release   /   allow 6–10 more weeks

**Editor and forms**  
Start with annotations, fillable fields and stamps. Then add constrained replacements and redaction. Test all four right-angle rotations. Preserve originals throughout.

**Office and utilities**  
Integrate LibreOffice, then work through Word, tables, slides, compare, repair, protection and archival export. Disable each unfinished operation until its quality checks pass.

### Stretch feature   /   study search

Index opted-in documents by chapter and page. Begin with SQLite full-text search. Add MiniLM embeddings and LangChain retrieval for related questions, then generate optional answers with a local model. Link to the exact source page and abstain when evidence is missing.

**What to build first**  
Finish the first assignment workflow before adding AI. That gives you real notes and scans to test retrieval, and a working project you can show while the advanced features are still in progress.

## 10 — How to prove it works

A repeatable demonstration gives you evidence for both a resume and a technical interview.

### Test suite

**Unit tests**  
Use pytest for range parsing, repeated pages, filenames, coordinate transforms and compression decisions. Use Vitest for selection, undo/redo and workspace persistence. Include invalid ranges, impossible size targets and Unicode names.

**Integration tests**  
Generate labeled fixtures with known text and page counts. Reopen every output in a second reader. Check rendered orientation, native text, OCR search, annotations, forms, temporary cleanup and source checksums. Test corrupt input, missing software and cancellation.

**Browser tests**  
Use Playwright for import, reorder, split, compress, compare, save and reopen. Include source files with the same name, a large document, API failure and offline operation. Use synthetic documents in automated runs.

### Record the evidence

**Benchmark**  
Use ten digital reports, ten photo-based documents and ten mixed PDFs. Record input/output bytes, pages, elapsed seconds, peak memory, errors and review outcome. Compare one fixed compression preset with the adaptive method on exactly the same inputs.

**Metrics**  
Report target-size success among readable outputs, unreadable output count, total failures, OCR character error rate and median seconds per page. Record processor, engine versions, settings and the number of files. Keep hand-checked results separate from automatic checks.

**Demo**  
Start with a sideways photo, cover sheet and report. Reorder, straighten, OCR and compress. Show a search hit and the exact file size, then open the exported PDF in another reader. End with an impossible limit and the honest warning it produces.

### Resume wording after testing

“Built a local PDF workbench using React and FastAPI. On [N] student documents, [X] met the upload limit and readability check, with [Y]% character error on printed scans.” Replace every bracket with a measured result.

**Definition of done**  
A classmate can follow your Windows README on a clean setup, create a submission, locate a word in a scan and recover from a failed job. Every enabled tool has a working export and a clear explanation of its limits.

## 11 — Hand this to your coding agent

Use the accompanying Markdown file for the complete specification in one attachment.

### Copy this instruction

Build StudyPDF in this folder using the attached specification. Start with the page organizer and produce a working local export before implementing the next milestone. Inspect existing files and preserve user work. Follow the order on page 9. Run each milestone’s tests, fix regressions and report actual results. Continue through the advanced features, keeping unfinished tools clearly unavailable. Use local processing and synthetic test data. Return tested Windows commands, the local URL, the test report and remaining limitations.

### Repository and startup contract

**Folders**  
Use web/ for React, api/ for FastAPI and the worker, engines/ for conversion adapters, fixtures/ for synthetic inputs and tests/ for the end-to-end suite. Include a lockfile, pinned Python dependencies and a PowerShell launcher.

**Windows setup**  
Create a virtual environment, install the pinned Python and npm dependencies, and build the UI. Detect Tesseract, OCRmyPDF, LibreOffice and language packs. Support a documented WSL option for OCR if native setup fails.

**First run**  
Have the agent create scripts/setup.ps1, scripts/start.ps1 and scripts/test.ps1. Serve the built app and API from one localhost origin. Document setup and verify the first-run path. Keep the study assistant optional.

### Technical references   /   click to open

[iLovePDF tool catalogue](https://www.ilovepdf.com/)

[Mozilla PDF.js PDF viewer](https://mozilla.github.io/pdf.js/)

[PyMuPDF page operations and redaction](https://pymupdf.readthedocs.io/en/latest/page.html)

[OCRmyPDF scanning cookbook](https://ocrmypdf.readthedocs.io/en/latest/cookbook.html)

[OCRmyPDF Windows installation](https://ocrmypdf.readthedocs.io/en/latest/installation.html)

[LibreOffice PDF conversion options](https://help.libreoffice.org/latest/en-US/text/shared/guide/pdf_params.html)

[pdfplumber table extraction](https://github.com/jsvine/pdfplumber)

[LangChain retrieval guide](https://docs.langchain.com/oss/python/langchain/retrieval)

**An engineering choice to explain**  
Keep the original file, the editable page plan and each exported copy separate. This lets the user undo edits, retry a failed conversion and compare multiple submission sizes without damaging the original.
