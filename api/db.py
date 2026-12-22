"""SQLite persistence layer for PDFuse projects, immutable sources, plans, jobs, and exports."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.sources_dir = data_dir / "sources"
        self.exports_dir = data_dir / "exports"
        self.tmp_dir = data_dir / "tmp"
        self.db_path = data_dir / "pdfuse.db"
        self.ensure_layout()
        self.init_schema()

    def ensure_layout(self) -> None:
        for folder in (self.data_dir, self.sources_dir, self.exports_dir, self.tmp_dir):
            folder.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    revision INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sources (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    detected_type TEXT NOT NULL,
                    mime_type TEXT NOT NULL,
                    byte_count INTEGER NOT NULL,
                    page_count INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    has_text INTEGER NOT NULL DEFAULT 0,
                    pages_json TEXT NOT NULL,
                    warnings_json TEXT NOT NULL,
                    path TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS placed_pages (
                    instance_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    source_page_index INTEGER NOT NULL,
                    position INTEGER NOT NULL,
                    rotation INTEGER NOT NULL DEFAULT 0,
                    crop_json TEXT NOT NULL DEFAULT '{"top":0,"right":0,"bottom":0,"left":0}',
                    cleanup_json TEXT NOT NULL DEFAULT '{"grayscale":false,"contrast":1.0,"shadow_reduction":0.0}',
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                    FOREIGN KEY (source_id) REFERENCES sources(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS outputs (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    mime_type TEXT NOT NULL DEFAULT 'application/pdf',
                    byte_count INTEGER NOT NULL,
                    page_count INTEGER NOT NULL,
                    has_searchable_text INTEGER NOT NULL DEFAULT 0,
                    verified INTEGER NOT NULL DEFAULT 0,
                    sha256 TEXT NOT NULL,
                    meta_json TEXT NOT NULL DEFAULT '{}',
                    path TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS presets (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    project_revision INTEGER NOT NULL,
                    request_id TEXT NOT NULL UNIQUE,
                    operation TEXT NOT NULL,
                    options_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    progress INTEGER NOT NULL DEFAULT 0,
                    warnings_json TEXT NOT NULL DEFAULT '[]',
                    error TEXT,
                    output_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                    FOREIGN KEY (output_id) REFERENCES outputs(id) ON DELETE SET NULL
                );
                """
            )
            # Backward-compatible migrations for Step 1 databases
            pp_cols = {r["name"] for r in conn.execute("PRAGMA table_info(placed_pages)").fetchall()}
            if "crop_json" not in pp_cols:
                conn.execute(
                    "ALTER TABLE placed_pages ADD COLUMN crop_json TEXT NOT NULL "
                    "DEFAULT '{\"top\":0,\"right\":0,\"bottom\":0,\"left\":0}'"
                )
            if "cleanup_json" not in pp_cols:
                conn.execute(
                    "ALTER TABLE placed_pages ADD COLUMN cleanup_json TEXT NOT NULL "
                    "DEFAULT '{\"grayscale\":false,\"contrast\":1.0,\"shadow_reduction\":0.0}'"
                )

            out_cols = {r["name"] for r in conn.execute("PRAGMA table_info(outputs)").fetchall()}
            if "mime_type" not in out_cols:
                conn.execute(
                    "ALTER TABLE outputs ADD COLUMN mime_type TEXT NOT NULL DEFAULT 'application/pdf'"
                )
            if "meta_json" not in out_cols:
                conn.execute(
                    "ALTER TABLE outputs ADD COLUMN meta_json TEXT NOT NULL DEFAULT '{}'"
                )

            # Seed default student presets once
            if conn.execute("SELECT COUNT(*) FROM presets").fetchone()[0] == 0:
                now = utc_now()
                conn.executemany(
                    "INSERT INTO presets (id, name, config_json, created_at) VALUES (?, ?, ?, ?)",
                    [
                        (
                            "preset_lab_submission",
                            "Lab submission",
                            json.dumps({
                                "page_size": "a4",
                                "max_bytes": 2_000_000,
                                "strict_under_limit": True,
                                "page_numbers": True,
                            }),
                            now,
                        ),
                        (
                            "preset_exam_revision",
                            "Exam revision",
                            json.dumps({
                                "page_size": "a4",
                                "pages_per_sheet": 4,
                                "notes_margin": True,
                                "page_numbers": True,
                            }),
                            now,
                        ),
                    ],
                )


def parse_cleanup_json(raw: str | None) -> dict[str, Any]:
    default: dict[str, Any] = {"grayscale": False, "contrast": 1.0, "shadow_reduction": 0.0}
    if not raw:
        return default
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            return default
        return {
            "grayscale": bool(parsed.get("grayscale", False)),
            "contrast": float(parsed.get("contrast", 1.0)),
            "shadow_reduction": float(parsed.get("shadow_reduction", 0.0)),
        }
    except Exception:
        return default


def parse_crop_json(raw: str | None) -> dict[str, float]:
    default = {"top": 0.0, "right": 0.0, "bottom": 0.0, "left": 0.0}
    if not raw:
        return default
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            return default
        return {
            "top": float(parsed.get("top", 0.0)),
            "right": float(parsed.get("right", 0.0)),
            "bottom": float(parsed.get("bottom", 0.0)),
            "left": float(parsed.get("left", 0.0)),
        }
    except Exception:
        return default


def row_to_source_out(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "display_name": row["display_name"],
        "detected_type": row["detected_type"],
        "mime_type": row["mime_type"],
        "byte_count": row["byte_count"],
        "page_count": row["page_count"],
        "sha256": row["sha256"],
        "has_text": bool(row["has_text"]),
        "warnings": json.loads(row["warnings_json"]),
        "created_at": row["created_at"],
    }


def row_to_page_out(row: sqlite3.Row, pages_meta_by_source: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    meta_list = pages_meta_by_source.get(row["source_id"], [])
    idx = row["source_page_index"]
    meta = meta_list[idx] if 0 <= idx < len(meta_list) else {}
    return {
        "instance_id": row["instance_id"],
        "source_id": row["source_id"],
        "source_display_name": row["source_display_name"],
        "source_detected_type": row["source_detected_type"],
        "source_page_index": idx,
        "display_page_number": idx + 1,
        "position": row["position"],
        "rotation": row["rotation"],
        "crop": parse_crop_json(row["crop_json"]),
        "cleanup": parse_cleanup_json(row["cleanup_json"]),
        "has_text": bool(meta.get("has_text", False)),
        "width_pt": float(meta.get("width_pt", 0.0)),
        "height_pt": float(meta.get("height_pt", 0.0)),
    }
