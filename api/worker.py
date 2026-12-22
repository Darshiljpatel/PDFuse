"""Single local background worker with atomic claiming, cooperative cancellation, and restart recovery."""

from __future__ import annotations

import json
import logging
import queue
import secrets
import threading
from pathlib import Path
from typing import Any

from api.db import Database, parse_cleanup_json, parse_crop_json, utc_now
from engines.ocr import run_ocrmypdf_job
from engines.pdf_ops import (
    JobCancelledError,
    export_assembled_pdf,
    export_images_zip,
    export_split_zip,
    sanitize_filename,
)
from engines.ranges import RangeParseError, parse_named_sections, parse_page_ranges
from engines.submission import export_compressed_pdf

logger = logging.getLogger("pdfuse.worker")


class LocalWorker:
    """Processes queued jobs sequentially on one local background thread."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._cancel_lock = threading.Lock()
        self._cancel_events: dict[str, threading.Event] = {}
        self._thread: threading.Thread | None = None
        self._stopping = False

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stopping = False
        self.recover_interrupted_jobs()
        self._thread = threading.Thread(target=self._run_loop, name="pdfuse-worker", daemon=True)
        self._thread.start()
        logger.info("Local background worker started.")

    def stop(self, timeout: float = 3.0) -> None:
        self._stopping = True
        with self._cancel_lock:
            for ev in self._cancel_events.values():
                ev.set()
        self._queue.put(None)
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None

    def recover_interrupted_jobs(self) -> int:
        """Mark interrupted jobs as failed on restart and clean orphaned temp files."""
        now = utc_now()
        with self.db.connect() as conn:
            cur = conn.execute(
                """
                UPDATE jobs
                SET status = 'failed',
                    error = 'Interrupted by app restart. Original sources remain intact; please retry.',
                    updated_at = ?
                WHERE status IN ('queued', 'running')
                """,
                (now,),
            )
            recovered = cur.rowcount

        cleaned = 0
        for folder in (self.db.exports_dir, self.db.tmp_dir, self.db.sources_dir):
            if not folder.is_dir():
                continue
            for tmp_file in folder.glob("*.tmp"):
                try:
                    tmp_file.unlink(missing_ok=True)
                    cleaned += 1
                except OSError:
                    logger.warning("Could not remove temp file: %s", tmp_file.name)

        if recovered or cleaned:
            logger.info("Startup recovery: marked %d interrupted jobs failed, cleaned %d temp files.", recovered, cleaned)
        return recovered

    def enqueue(self, job_id: str) -> None:
        with self._cancel_lock:
            self._cancel_events.setdefault(job_id, threading.Event())
        self._queue.put(job_id)

    def request_cancel(self, job_id: str) -> None:
        with self._cancel_lock:
            ev = self._cancel_events.get(job_id)
            if ev is not None:
                ev.set()

    def _run_loop(self) -> None:
        while not self._stopping:
            job_id = self._queue.get()
            if job_id is None:
                break
            try:
                self._execute_job(job_id)
            except Exception:
                logger.exception("Unexpected error in worker while handling job %s", job_id)
            finally:
                with self._cancel_lock:
                    self._cancel_events.pop(job_id, None)

    def _execute_job(self, job_id: str) -> None:
        # Atomically claim the job only if it is still queued (not cancelled before start)
        with self.db.connect() as conn:
            cur = conn.execute(
                """
                UPDATE jobs
                SET status = 'running', progress = 5, updated_at = ?
                WHERE id = ? AND status = 'queued'
                """,
                (utc_now(), job_id),
            )
            if cur.rowcount == 0:
                return
            job_row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not job_row:
                return

            project_id = job_row["project_id"]
            operation = job_row["operation"]
            options = json.loads(job_row["options_json"])

            src_rows = conn.execute("SELECT * FROM sources WHERE project_id = ?", (project_id,)).fetchall()
            source_lookup = {r["id"]: dict(r) for r in src_rows}
            page_rows = conn.execute(
                "SELECT * FROM placed_pages WHERE project_id = ? ORDER BY position ASC",
                (project_id,),
            ).fetchall()
            placements = [
                {
                    "instance_id": r["instance_id"],
                    "source_id": r["source_id"],
                    "source_page_index": r["source_page_index"],
                    "position": r["position"],
                    "rotation": r["rotation"],
                    "crop": parse_crop_json(r["crop_json"]),
                    "cleanup": parse_cleanup_json(r["cleanup_json"]),
                }
                for r in page_rows
            ]

        with self._cancel_lock:
            cancel_event = self._cancel_events.setdefault(job_id, threading.Event())

        def progress_cb(pct: int) -> None:
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE jobs SET progress = ?, updated_at = ? WHERE id = ? AND status = 'running'",
                    (pct, utc_now(), job_id),
                )

        output_id = f"out_{secrets.token_hex(8)}"
        ext = ".zip" if operation in ("split", "images") else ".pdf"
        dest_path = self.db.exports_dir / f"{output_id}{ext}"
        safe_filename = sanitize_filename(options.get("filename") or "pdfuse-export", ext=ext)

        try:
            if not placements:
                raise ValueError("Add at least one page before exporting.")

            if operation == "split":
                raw_sections = options.get("split_sections") or []
                sections = parse_named_sections(raw_sections, total_pages=len(placements))
                result = export_split_zip(
                    placements=placements,
                    source_lookup=source_lookup,
                    sections=sections,
                    dest_path=dest_path,
                    page_size=options.get("page_size", "a4"),
                    page_numbers=options.get("page_numbers"),
                    cancel_event=cancel_event,
                    progress_cb=progress_cb,
                )
            elif operation == "images":
                range_expr = (options.get("page_ranges") or "").strip()
                if range_expr:
                    indices = parse_page_ranges(range_expr, total_pages=len(placements))
                else:
                    indices = list(range(len(placements)))
                result = export_images_zip(
                    placements=placements,
                    source_lookup=source_lookup,
                    selected_indices_zero_based=indices,
                    dest_path=dest_path,
                    image_format=options.get("image_format", "png"),
                    dpi=int(options.get("image_dpi", 150)),
                    cancel_event=cancel_event,
                    progress_cb=progress_cb,
                )
            elif operation == "compress":
                result = export_compressed_pdf(
                    placements=placements,
                    source_lookup=source_lookup,
                    dest_path=dest_path,
                    target_bytes=int(options.get("target_bytes", 2_000_000)),
                    strict_under_limit=bool(options.get("strict_under_limit", True)),
                    page_size=options.get("page_size", "a4"),
                    cancel_event=cancel_event,
                    progress_cb=progress_cb,
                )
            elif operation == "ocr":
                assembled_tmp = self.db.tmp_dir / f"ocr_in_{job_id}.pdf"
                try:
                    export_assembled_pdf(
                        placements=placements,
                        source_lookup=source_lookup,
                        dest_path=assembled_tmp,
                        page_size=options.get("page_size", "a4"),
                        cancel_event=cancel_event,
                        progress_cb=None,
                    )
                    result = run_ocrmypdf_job(
                        input_pdf_path=assembled_tmp,
                        dest_path=dest_path,
                        languages=options.get("ocr_languages") or ["eng"],
                        deskew=bool(options.get("ocr_deskew", True)),
                        cancel_event=cancel_event,
                        progress_cb=progress_cb,
                    )
                finally:
                    assembled_tmp.unlink(missing_ok=True)
            else:
                # "export" or "nup"
                per_sheet = int(options.get("pages_per_sheet", 1))
                if operation == "nup" and per_sheet not in (2, 4, 6):
                    per_sheet = 4
                result = export_assembled_pdf(
                    placements=placements,
                    source_lookup=source_lookup,
                    dest_path=dest_path,
                    page_size=options.get("page_size", "a4"),
                    page_numbers=options.get("page_numbers"),
                    pages_per_sheet=per_sheet,
                    notes_margin=bool(options.get("notes_margin", False)),
                    cancel_event=cancel_event,
                    progress_cb=progress_cb,
                )

            if cancel_event.is_set():
                raise JobCancelledError("Job cancelled by user.")

            meta_payload = {}
            if operation == "compress":
                meta_payload = {
                    "selected_profile": result.get("selected_profile"),
                    "target_bytes": result.get("target_bytes"),
                    "strict_under_limit": result.get("strict_under_limit"),
                    "meets_limit": result.get("meets_limit"),
                    "candidates": result.get("candidates", []),
                }

            now = utc_now()
            with self.db.connect() as conn:
                conn.execute(
                    """
                    INSERT INTO outputs (
                        id, project_id, filename, mime_type, byte_count, page_count,
                        has_searchable_text, verified, sha256, meta_json, path, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        output_id,
                        project_id,
                        safe_filename,
                        result["mime_type"],
                        result["byte_count"],
                        result["page_count"],
                        1 if result["has_searchable_text"] else 0,
                        1 if result["verified"] else 0,
                        result["sha256"],
                        json.dumps(meta_payload),
                        str(dest_path),
                        now,
                    ),
                )
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = 'completed', progress = 100, output_id = ?, warnings_json = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (output_id, json.dumps(result["warnings"]), now, job_id),
                )
            logger.info(
                "Job %s (%s) completed pages=%d bytes=%d",
                job_id,
                operation,
                result["page_count"],
                result["byte_count"],
            )
        except JobCancelledError:
            dest_path.unlink(missing_ok=True)
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE jobs SET status = 'cancelled', progress = 0, error = 'Cancelled by user.', updated_at = ? WHERE id = ?",
                    (utc_now(), job_id),
                )
            logger.info("Job %s cancelled cleanly.", job_id)
        except (RangeParseError, ValueError, FileNotFoundError, IndexError, RuntimeError) as exc:
            dest_path.unlink(missing_ok=True)
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE jobs SET status = 'failed', progress = 0, error = ?, updated_at = ? WHERE id = ?",
                    (str(exc)[:300], utc_now(), job_id),
                )
            logger.warning("Job %s failed: %s", job_id, str(exc)[:120])
        except Exception as exc:
            dest_path.unlink(missing_ok=True)
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE jobs SET status = 'failed', progress = 0, error = ?, updated_at = ? WHERE id = ?",
                    (f"Processing error ({type(exc).__name__})", utc_now(), job_id),
                )
            logger.exception("Job %s failed with unexpected error", job_id)
