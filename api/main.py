"""PDFuse local REST API and static frontend server (single localhost origin)."""

from __future__ import annotations

import json
import logging
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import io
from fastapi import FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from api.db import Database, parse_cleanup_json, parse_crop_json, row_to_page_out, row_to_source_out, utc_now
from api.schemas import (
    JobCreate,
    JobOut,
    OutputInfo,
    PresetCreate,
    ProjectCreate,
    ProjectDetail,
    ProjectSummary,
    ProjectUpdate,
    SearchRequest,
    SourceUploadResponse,
    SubmissionCheckRequest,
)
from api.worker import LocalWorker
from engines.capabilities import detect_capabilities
from engines.image_cleanup import normalize_cleanup
from engines.ocr import (
    build_page_delimited_txt,
    classify_project_pages,
    extract_project_pages_text,
    find_ocr_binaries,
    search_project_text,
)
from engines.pdf_ops import (
    EXT_FOR_TYPE,
    SourceInspectionError,
    generate_blank_a4_pdf_bytes,
    inspect_source_bytes,
    normalize_crop,
    render_thumbnail_png,
    sanitize_display_name,
    sanitize_filename,
)
from engines.ranges import RangeParseError, parse_named_sections, parse_page_ranges
from engines.study_ai import (
    ask_local_ollama,
    check_ollama_status,
    get_index_stats,
    index_project_pages,
    remove_project_from_index,
    search_study_index,
)
from engines.submission import check_submission_plan
from engines.utilities import (
    apply_watermark_to_writer,
    compare_pdf_bytes,
    encrypt_writer_to_bytes,
    repair_pdf_bytes,
    strip_metadata_from_writer,
)

# Never log document text, file contents, or passwords
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("pdfuse.api")

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = Path(os.environ.get("PDFUSE_DATA_DIR", str(REPO_ROOT / "data")))
WEB_DIST_DIR = REPO_ROOT / "web" / "dist"


def _is_local_origin(origin: str | None) -> bool:
    if not origin:
        return True
    parsed = urlparse(origin)
    return parsed.hostname in ("127.0.0.1", "localhost", "::1")


def create_app(data_dir: Path | None = None) -> FastAPI:
    db = Database(data_dir or DEFAULT_DATA_DIR)
    worker = LocalWorker(db)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        worker.start()
        try:
            yield
        finally:
            worker.stop()

    app = FastAPI(title="PDFuse Local API", version="0.2.0", lifespan=lifespan)
    app.state.db = db
    app.state.worker = worker

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:8000",
            "http://localhost:8000",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
        expose_headers=[
            "Content-Length",
            "X-PDFuse-Byte-Count",
            "X-PDFuse-Page-Count",
            "X-PDFuse-Verified",
            "X-PDFuse-Has-Text",
            "Content-Disposition",
        ],
    )

    @app.middleware("http")
    async def validate_local_origin(request: Request, call_next):
        if request.method in ("POST", "PUT", "DELETE"):
            origin = request.headers.get("origin")
            if origin and not _is_local_origin(origin):
                return JSONResponse(status_code=403, content={"detail": "Cross-origin requests denied."})
        return await call_next(request)

    def _load_project_detail(conn, project_id: str) -> dict[str, Any]:
        proj = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")

        src_rows = conn.execute(
            "SELECT * FROM sources WHERE project_id = ? ORDER BY created_at ASC, rowid ASC",
            (project_id,),
        ).fetchall()
        pages_meta_by_source = {r["id"]: json.loads(r["pages_json"]) for r in src_rows}
        page_rows = conn.execute(
            """
            SELECT p.*, s.display_name AS source_display_name, s.detected_type AS source_detected_type
            FROM placed_pages p
            JOIN sources s ON s.id = p.source_id
            WHERE p.project_id = ?
            ORDER BY p.position ASC
            """,
            (project_id,),
        ).fetchall()

        return {
            "id": proj["id"],
            "title": proj["title"],
            "revision": proj["revision"],
            "created_at": proj["created_at"],
            "updated_at": proj["updated_at"],
            "sources": [row_to_source_out(r) for r in src_rows],
            "pages": [row_to_page_out(r, pages_meta_by_source) for r in page_rows],
        }

    def _row_to_job_out(conn, row) -> dict[str, Any]:
        output_info = None
        if row["output_id"]:
            out_row = conn.execute("SELECT * FROM outputs WHERE id = ?", (row["output_id"],)).fetchone()
            if out_row:
                raw_meta = out_row["meta_json"] if "meta_json" in out_row.keys() else "{}"
                output_info = OutputInfo(
                    id=out_row["id"],
                    filename=out_row["filename"],
                    mime_type=out_row["mime_type"],
                    byte_count=out_row["byte_count"],
                    page_count=out_row["page_count"],
                    has_searchable_text=bool(out_row["has_searchable_text"]),
                    verified=bool(out_row["verified"]),
                    sha256=out_row["sha256"],
                    download_url=f"/outputs/{out_row['id']}",
                    meta=json.loads(raw_meta or "{}"),
                ).model_dump()
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "project_revision": row["project_revision"],
            "request_id": row["request_id"],
            "operation": row["operation"],
            "status": row["status"],
            "progress": row["progress"],
            "warnings": json.loads(row["warnings_json"]),
            "error": row["error"],
            "output": output_info,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def _store_verified_source(project_id: str, data: bytes, display_name: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        info = inspect_source_bytes(data, display_name)
        source_id = f"src_{secrets.token_hex(8)}"
        ext = EXT_FOR_TYPE[info.detected_type]
        dest_path = db.sources_dir / f"{source_id}{ext}"
        tmp_path = db.sources_dir / f"{source_id}{ext}.tmp"
        try:
            with tmp_path.open("wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, dest_path)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

        now = utc_now()
        pages_meta = [
            {
                "index": p.index,
                "width_pt": p.width_pt,
                "height_pt": p.height_pt,
                "rotation": p.rotation,
                "has_text": p.has_text,
            }
            for p in info.pages
        ]
        default_crop = {"top": 0.0, "right": 0.0, "bottom": 0.0, "left": 0.0}

        with db.connect() as conn:
            pos_row = conn.execute(
                "SELECT COALESCE(MAX(position), -1) + 1 AS next_pos FROM placed_pages WHERE project_id = ?",
                (project_id,),
            ).fetchone()
            next_pos = int(pos_row["next_pos"])

            conn.execute(
                """
                INSERT INTO sources (
                    id, project_id, display_name, detected_type, mime_type,
                    byte_count, page_count, sha256, has_text, pages_json,
                    warnings_json, path, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source_id,
                    project_id,
                    display_name,
                    info.detected_type,
                    info.mime_type,
                    info.byte_count,
                    info.page_count,
                    info.sha256,
                    1 if info.has_text else 0,
                    json.dumps(pages_meta),
                    json.dumps(info.warnings),
                    str(dest_path),
                    now,
                ),
            )

            new_pages: list[dict[str, Any]] = []
            for idx in range(info.page_count):
                instance_id = f"pg_{secrets.token_hex(8)}"
                pos = next_pos + idx
                conn.execute(
                    """
                    INSERT INTO placed_pages (instance_id, project_id, source_id, source_page_index, position, rotation, crop_json)
                    VALUES (?, ?, ?, ?, ?, 0, ?)
                    """,
                    (instance_id, project_id, source_id, idx, pos, json.dumps(default_crop)),
                )
                new_pages.append(
                    {
                        "instance_id": instance_id,
                        "source_id": source_id,
                        "source_display_name": display_name,
                        "source_detected_type": info.detected_type,
                        "source_page_index": idx,
                        "display_page_number": idx + 1,
                        "position": pos,
                        "rotation": 0,
                        "crop": default_crop,
                        "has_text": pages_meta[idx]["has_text"],
                        "width_pt": pages_meta[idx]["width_pt"],
                        "height_pt": pages_meta[idx]["height_pt"],
                    }
                )

            conn.execute(
                "UPDATE projects SET revision = revision + 1, updated_at = ? WHERE id = ?",
                (now, project_id),
            )
            src_row = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
            return row_to_source_out(src_row), new_pages

    @app.get("/capabilities")
    def get_capabilities() -> dict[str, Any]:
        return detect_capabilities()

    @app.get("/projects", response_model=list[ProjectSummary])
    def list_projects() -> list[dict[str, Any]]:
        with db.connect() as conn:
            rows = conn.execute(
                """
                SELECT p.*,
                    (SELECT COUNT(*) FROM sources s WHERE s.project_id = p.id) AS source_count,
                    (SELECT COUNT(*) FROM placed_pages pp WHERE pp.project_id = p.id) AS page_count
                FROM projects p
                ORDER BY p.updated_at DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    @app.post("/projects", response_model=ProjectDetail, status_code=201)
    def create_project(payload: ProjectCreate) -> dict[str, Any]:
        project_id = f"prj_{secrets.token_hex(8)}"
        now = utc_now()
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO projects (id, title, revision, created_at, updated_at) VALUES (?, ?, 1, ?, ?)",
                (project_id, payload.title.strip(), now, now),
            )
            return _load_project_detail(conn, project_id)

    @app.get("/projects/{project_id}", response_model=ProjectDetail)
    def get_project(project_id: str) -> dict[str, Any]:
        with db.connect() as conn:
            return _load_project_detail(conn, project_id)

    @app.put("/projects/{project_id}", response_model=ProjectDetail)
    def update_project(project_id: str, payload: ProjectUpdate) -> dict[str, Any]:
        with db.connect() as conn:
            proj = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not proj:
                raise HTTPException(status_code=404, detail="Project not found.")
            if proj["revision"] != payload.expected_revision:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": "Stale project revision. Reload or save as a copy.",
                        "current_revision": proj["revision"],
                    },
                )

            src_rows = conn.execute(
                "SELECT id, page_count FROM sources WHERE project_id = ?",
                (project_id,),
            ).fetchall()
            src_pages = {r["id"]: int(r["page_count"]) for r in src_rows}

            seen_instances: set[str] = set()
            for p in payload.pages:
                if p.instance_id in seen_instances:
                    raise HTTPException(status_code=400, detail=f"Duplicate instance_id: {p.instance_id}")
                seen_instances.add(p.instance_id)
                if p.source_id not in src_pages:
                    raise HTTPException(status_code=400, detail=f"Source not owned by project: {p.source_id}")
                if p.source_page_index < 0 or p.source_page_index >= src_pages[p.source_id]:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Page index {p.source_page_index} out of bounds for source {p.source_id}",
                    )

            new_rev = proj["revision"] + 1
            new_title = payload.title.strip() if payload.title is not None else proj["title"]
            now = utc_now()

            conn.execute(
                "UPDATE projects SET title = ?, revision = ?, updated_at = ? WHERE id = ?",
                (new_title, new_rev, now, project_id),
            )
            conn.execute("DELETE FROM placed_pages WHERE project_id = ?", (project_id,))
            conn.executemany(
                """
                INSERT INTO placed_pages (instance_id, project_id, source_id, source_page_index, position, rotation, crop_json, cleanup_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        p.instance_id,
                        project_id,
                        p.source_id,
                        p.source_page_index,
                        idx,
                        p.rotation,
                        json.dumps(normalize_crop(p.crop.model_dump())),
                        json.dumps(normalize_cleanup(p.cleanup.model_dump())),
                    )
                    for idx, p in enumerate(payload.pages)
                ],
            )
            return _load_project_detail(conn, project_id)

    @app.delete("/projects/{project_id}", status_code=204)
    def delete_project(project_id: str) -> Response:
        with db.connect() as conn:
            proj = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not proj:
                raise HTTPException(status_code=404, detail="Project not found.")
            active_jobs = conn.execute(
                "SELECT id FROM jobs WHERE project_id = ? AND status IN ('queued', 'running')",
                (project_id,),
            ).fetchall()
            src_paths = [
                Path(r["path"])
                for r in conn.execute("SELECT path FROM sources WHERE project_id = ?", (project_id,)).fetchall()
            ]
            out_paths = [
                Path(r["path"])
                for r in conn.execute("SELECT path FROM outputs WHERE project_id = ?", (project_id,)).fetchall()
            ]
            for jr in active_jobs:
                worker.request_cancel(jr["id"])
            conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))

        for p in (*src_paths, *out_paths):
            try:
                if p.is_file():
                    p.unlink()
            except OSError:
                logger.warning("Failed to remove app-owned file: %s", p.name)
        return Response(status_code=204)

    @app.post("/projects/{project_id}/blank", response_model=SourceUploadResponse)
    def insert_blank_page(project_id: str) -> dict[str, Any]:
        with db.connect() as conn:
            proj = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not proj:
                raise HTTPException(status_code=404, detail="Project not found.")

        blank_bytes = generate_blank_a4_pdf_bytes()
        src_out, added = _store_verified_source(project_id, blank_bytes, "Blank page.pdf")
        with db.connect() as conn:
            rev = int(conn.execute("SELECT revision FROM projects WHERE id = ?", (project_id,)).fetchone()["revision"])
        return {
            "sources": [src_out],
            "added_pages": added,
            "errors": [],
            "project_revision": rev,
        }

    @app.post("/projects/{project_id}/sources", response_model=SourceUploadResponse)
    async def upload_sources(project_id: str, files: list[UploadFile] = File(...)) -> dict[str, Any]:
        with db.connect() as conn:
            proj = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not proj:
                raise HTTPException(status_code=404, detail="Project not found.")

        accepted_sources: list[dict[str, Any]] = []
        added_pages: list[dict[str, Any]] = []
        errors: list[dict[str, str]] = []

        for upload in files:
            display_name = sanitize_display_name(upload.filename or "upload")
            data = await upload.read()
            try:
                src_out, new_pages = _store_verified_source(project_id, data, display_name)
                accepted_sources.append(src_out)
                added_pages.extend(new_pages)
                logger.info(
                    "Stored source %s type=%s pages=%d bytes=%d",
                    src_out["id"],
                    src_out["detected_type"],
                    src_out["page_count"],
                    src_out["byte_count"],
                )
            except SourceInspectionError as exc:
                errors.append({"display_name": display_name, "error": str(exc)})
            except Exception as exc:
                errors.append({"display_name": display_name, "error": f"Storage error: {type(exc).__name__}"})

        with db.connect() as conn:
            rev = int(conn.execute("SELECT revision FROM projects WHERE id = ?", (project_id,)).fetchone()["revision"])

        return {
            "sources": accepted_sources,
            "added_pages": added_pages,
            "errors": errors,
            "project_revision": rev,
        }

    @app.get("/sources/{source_id}/pages/{page_index}/thumb")
    def get_source_thumbnail(
        source_id: str,
        page_index: int,
        w: int = Query(default=280, ge=64, le=900),
        grayscale: bool = Query(default=False),
        contrast: float = Query(default=1.0, ge=0.6, le=2.2),
        shadow: float = Query(default=0.0, ge=0.0, le=1.0),
    ) -> Response:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Source not found.")
        src_path = Path(row["path"])
        if not src_path.is_file():
            raise HTTPException(status_code=404, detail="Source file missing.")
        cleanup = {"grayscale": grayscale, "contrast": contrast, "shadow_reduction": shadow}
        try:
            png_bytes = render_thumbnail_png(
                src_path, row["detected_type"], page_index, max_width=w, cleanup=cleanup
            )
        except IndexError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Thumbnail render failed: {type(exc).__name__}") from exc

        return Response(
            content=png_bytes,
            media_type="image/png",
            headers={"Cache-Control": "public, max-age=3600, immutable"},
        )

    def _load_plan_for_engines(project_id: str) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
        with db.connect() as conn:
            proj = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not proj:
                raise HTTPException(status_code=404, detail="Project not found.")
            src_rows = conn.execute("SELECT * FROM sources WHERE project_id = ?", (project_id,)).fetchall()
            source_lookup = {}
            for r in src_rows:
                d = dict(r)
                d["pages_meta"] = json.loads(r["pages_json"])
                source_lookup[r["id"]] = d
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
        return placements, source_lookup

    @app.post("/projects/{project_id}/check")
    def run_submission_check(project_id: str, payload: SubmissionCheckRequest) -> dict[str, Any]:
        placements, source_lookup = _load_plan_for_engines(project_id)
        return check_submission_plan(
            placements=placements,
            source_lookup=source_lookup,
            max_bytes=payload.max_bytes,
            strict_under_limit=payload.strict_under_limit,
            min_pages=payload.min_pages,
            max_pages=payload.max_pages,
            last_export_bytes=payload.last_export_bytes,
        )

    @app.get("/projects/{project_id}/classify")
    def classify_pages(project_id: str) -> dict[str, Any]:
        placements, source_lookup = _load_plan_for_engines(project_id)
        tesseract, ocrmypdf = find_ocr_binaries()
        pages = classify_project_pages(placements, source_lookup)
        return {
            "ocr_engine_ready": bool(tesseract and ocrmypdf),
            "tesseract_installed": bool(tesseract),
            "ocrmypdf_installed": bool(ocrmypdf),
            "pages": pages,
        }

    @app.post("/projects/{project_id}/search")
    def search_workspace_text(project_id: str, payload: SearchRequest) -> dict[str, Any]:
        placements, source_lookup = _load_plan_for_engines(project_id)
        return search_project_text(placements, source_lookup, payload.query)

    @app.get("/projects/{project_id}/text")
    def export_workspace_txt(project_id: str) -> Response:
        placements, source_lookup = _load_plan_for_engines(project_id)
        texts = extract_project_pages_text(placements, source_lookup)
        body = build_page_delimited_txt(texts)
        return Response(
            content=body.encode("utf-8"),
            media_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="pdfuse-transcript.txt"'},
        )

    @app.get("/presets")
    def list_presets() -> list[dict[str, Any]]:
        with db.connect() as conn:
            rows = conn.execute("SELECT * FROM presets ORDER BY created_at ASC").fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "config": json.loads(r["config_json"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    @app.post("/presets", status_code=201)
    def create_preset(payload: PresetCreate) -> dict[str, Any]:
        preset_id = f"preset_{secrets.token_hex(6)}"
        now = utc_now()
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO presets (id, name, config_json, created_at) VALUES (?, ?, ?, ?)",
                (preset_id, payload.name.strip(), json.dumps(payload.config), now),
            )
        return {"id": preset_id, "name": payload.name.strip(), "config": payload.config, "created_at": now}

    @app.delete("/presets/{preset_id}", status_code=204)
    def delete_preset(preset_id: str) -> Response:
        with db.connect() as conn:
            conn.execute("DELETE FROM presets WHERE id = ?", (preset_id,))
        return Response(status_code=204)

    @app.post("/projects/{project_id}/tools/watermark")
    def watermark_project(
        project_id: str,
        text: str = Form(...),
        opacity: float = Form(default=0.22),
        angle: float = Form(default=35.0),
    ) -> Response:
        from engines.pdf_ops import _build_pdf_writer

        placements, source_lookup = _load_plan_for_engines(project_id)
        if not placements:
            raise HTTPException(status_code=400, detail="Add at least one page first.")
        try:
            writer = _build_pdf_writer(placements, source_lookup)
            apply_watermark_to_writer(writer, text=text, opacity=opacity, angle=angle)
            buf = io.BytesIO()
            writer.write(buf)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Response(
            content=buf.getvalue(),
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="pdfuse-watermarked.pdf"'},
        )

    @app.post("/projects/{project_id}/tools/sanitize-metadata")
    def sanitize_project_metadata(project_id: str) -> Response:
        from engines.pdf_ops import _build_pdf_writer

        placements, source_lookup = _load_plan_for_engines(project_id)
        if not placements:
            raise HTTPException(status_code=400, detail="Add at least one page first.")
        writer = _build_pdf_writer(placements, source_lookup)
        strip_metadata_from_writer(writer)
        buf = io.BytesIO()
        writer.write(buf)
        return Response(
            content=buf.getvalue(),
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="pdfuse-sanitized.pdf"'},
        )

    @app.post("/projects/{project_id}/tools/protect")
    def protect_project_pdf(project_id: str, password: str = Form(...)) -> Response:
        from engines.pdf_ops import _build_pdf_writer

        placements, source_lookup = _load_plan_for_engines(project_id)
        if not placements:
            raise HTTPException(status_code=400, detail="Add at least one page first.")
        try:
            writer = _build_pdf_writer(placements, source_lookup)
            encrypted = encrypt_writer_to_bytes(writer, user_password=password)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Response(
            content=encrypted,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="pdfuse-protected.pdf"'},
        )

    @app.post("/tools/compare")
    async def compare_two_pdfs(
        left: UploadFile = File(...),
        right: UploadFile = File(...),
    ) -> dict[str, Any]:
        left_data = await left.read()
        right_data = await right.read()
        try:
            return compare_pdf_bytes(left_data, right_data)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Could not compare PDFs: {type(exc).__name__}") from exc

    @app.post("/tools/repair")
    async def repair_uploaded_pdf(file: UploadFile = File(...)) -> Response:
        data = await file.read()
        try:
            repaired, meta = repair_pdf_bytes(data)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Repair failed: {type(exc).__name__}") from exc
        return Response(
            content=repaired,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="pdfuse-repaired.pdf"',
                "X-PDFuse-Recovered-Pages": str(meta["recovered_pages"]),
                "X-PDFuse-Input-Pages": str(meta["input_pages"]),
            },
        )

    @app.get("/study/status")
    def study_status() -> dict[str, Any]:
        with db.connect() as conn:
            stats = get_index_stats(conn)
        return {
            **stats,
            "ollama": check_ollama_status(),
        }

    @app.post("/study/index/{project_id}")
    def study_index_project(project_id: str) -> dict[str, Any]:
        placements, source_lookup = _load_plan_for_engines(project_id)
        texts = extract_project_pages_text(placements, source_lookup)
        pages_payload = []
        for idx, (p, txt) in enumerate(zip(placements, texts), start=1):
            src = source_lookup.get(p["source_id"])
            pages_payload.append({
                "page_number": idx,
                "source_display_name": src["display_name"] if src else "Unknown",
                "content": txt,
            })
        with db.connect() as conn:
            indexed = index_project_pages(conn, project_id, pages_payload)
        return {"project_id": project_id, "indexed_pages": indexed}

    @app.delete("/study/index/{project_id}", status_code=204)
    def study_remove_project(project_id: str) -> Response:
        with db.connect() as conn:
            remove_project_from_index(conn, project_id)
        return Response(status_code=204)

    @app.post("/study/search")
    def study_search(payload: SearchRequest) -> dict[str, Any]:
        with db.connect() as conn:
            hits = search_study_index(conn, payload.query)
        return {
            "query": payload.query,
            "match_count": len(hits),
            "matches": [
                {
                    "project_id": h["project_id"],
                    "page_number": h["page_number"],
                    "source_display_name": h["source_display_name"],
                    "snippet": h["snippet"],
                }
                for h in hits
            ],
        }

    @app.post("/study/ask")
    def study_ask(payload: SearchRequest) -> dict[str, Any]:
        with db.connect() as conn:
            citations = search_study_index(conn, payload.query, limit=5)
        return ask_local_ollama(payload.query, citations)

    @app.post("/jobs", response_model=JobOut, status_code=202)
    def submit_job(payload: JobCreate) -> dict[str, Any]:
        with db.connect() as conn:
            existing = conn.execute("SELECT * FROM jobs WHERE request_id = ?", (payload.request_id,)).fetchone()
            if existing:
                return _row_to_job_out(conn, existing)

            proj = conn.execute("SELECT * FROM projects WHERE id = ?", (payload.project_id,)).fetchone()
            if not proj:
                raise HTTPException(status_code=404, detail="Project not found.")
            if proj["revision"] != payload.revision:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": "Project revision changed before export. Please save and retry.",
                        "current_revision": proj["revision"],
                    },
                )

            page_count = int(
                conn.execute(
                    "SELECT COUNT(*) AS cnt FROM placed_pages WHERE project_id = ?",
                    (payload.project_id,),
                ).fetchone()["cnt"]
            )
            if page_count == 0:
                raise HTTPException(status_code=400, detail="Add at least one page before exporting.")

            # Validate range-based options eagerly before queueing
            try:
                if payload.operation == "split":
                    raw_sections = [s.model_dump() for s in (payload.split_sections or [])]
                    parse_named_sections(raw_sections, total_pages=page_count)
                elif payload.operation == "images" and (payload.page_ranges or "").strip():
                    parse_page_ranges(payload.page_ranges or "", total_pages=page_count)
            except RangeParseError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

            job_id = f"job_{secrets.token_hex(8)}"
            ext = ".zip" if payload.operation in ("split", "images") else ".pdf"
            safe_filename = sanitize_filename(payload.filename or proj["title"], ext=ext)
            options = {
                "filename": safe_filename,
                "page_size": payload.page_size,
                "page_numbers": payload.page_numbers.model_dump() if payload.page_numbers else None,
                "pages_per_sheet": payload.pages_per_sheet,
                "notes_margin": payload.notes_margin,
                "split_sections": [s.model_dump() for s in (payload.split_sections or [])],
                "image_format": payload.image_format,
                "image_dpi": payload.image_dpi,
                "page_ranges": payload.page_ranges,
                "target_bytes": payload.target_bytes,
                "strict_under_limit": payload.strict_under_limit,
                "ocr_languages": payload.ocr_languages,
                "ocr_deskew": payload.ocr_deskew,
            }
            now = utc_now()
            conn.execute(
                """
                INSERT INTO jobs (
                    id, project_id, project_revision, request_id, operation,
                    options_json, status, progress, warnings_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'queued', 0, '[]', ?, ?)
                """,
                (
                    job_id,
                    payload.project_id,
                    payload.revision,
                    payload.request_id,
                    payload.operation,
                    json.dumps(options),
                    now,
                    now,
                ),
            )
            job_row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            out_payload = _row_to_job_out(conn, job_row)

        worker.enqueue(job_id)
        return out_payload

    @app.get("/jobs/{job_id}", response_model=JobOut)
    def get_job(job_id: str) -> dict[str, Any]:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Job not found.")
            return _row_to_job_out(conn, row)

    @app.delete("/jobs/{job_id}", response_model=JobOut)
    def cancel_job(job_id: str) -> dict[str, Any]:
        worker.request_cancel(job_id)
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Job not found.")
            if row["status"] in ("queued", "running"):
                conn.execute(
                    "UPDATE jobs SET status = 'cancelled', error = 'Cancelled by user.', updated_at = ? WHERE id = ?",
                    (utc_now(), job_id),
                )
                row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return _row_to_job_out(conn, row)

    @app.get("/outputs/{output_id}")
    def download_output(output_id: str) -> FileResponse:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM outputs WHERE id = ?", (output_id,)).fetchone()
        if not row or not row["verified"]:
            raise HTTPException(status_code=404, detail="Verified export not found.")
        out_path = Path(row["path"])
        if not out_path.is_file():
            raise HTTPException(status_code=404, detail="Export file missing on disk.")
        return FileResponse(
            path=str(out_path),
            media_type=row["mime_type"],
            filename=row["filename"],
            headers={
                "X-PDFuse-Byte-Count": str(row["byte_count"]),
                "X-PDFuse-Page-Count": str(row["page_count"]),
                "X-PDFuse-Verified": "true" if row["verified"] else "false",
                "X-PDFuse-Has-Text": "true" if row["has_searchable_text"] else "false",
            },
        )

    if WEB_DIST_DIR.is_dir():
        assets_dir = WEB_DIST_DIR / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/")
        def serve_index() -> FileResponse:
            return FileResponse(str(WEB_DIST_DIR / "index.html"))

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str) -> Response:
            candidate = (WEB_DIST_DIR / full_path).resolve()
            if candidate.is_file() and WEB_DIST_DIR.resolve() in candidate.parents:
                return FileResponse(str(candidate))
            return FileResponse(str(WEB_DIST_DIR / "index.html"))

    return app


app = create_app()
