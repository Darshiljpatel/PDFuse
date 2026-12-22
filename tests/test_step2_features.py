"""Step 2 unit + integration tests: ranges, split ZIP, crop, blank page, page numbers, images ZIP, N-up, worker cancellation & restart recovery."""

from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import time
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

from api.db import Database
from api.main import create_app
from api.worker import LocalWorker
from engines.ranges import RangeParseError, parse_page_ranges
from fixtures.generate_fixtures import generate_all


def _wait_for_job(client: TestClient, job_id: str, timeout: float = 15.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        res = client.get(f"/jobs/{job_id}")
        assert res.status_code == 200
        body = res.json()
        if body["status"] in ("completed", "failed", "cancelled"):
            return body
        time.sleep(0.05)
    raise AssertionError(f"Job {job_id} did not finish within {timeout}s")


@pytest.fixture()
def fixtures_dir(tmp_path: Path) -> dict[str, Path]:
    return generate_all(tmp_path / "fixtures")


@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(data_dir=tmp_path / "data")
    with TestClient(app) as tc:
        yield tc


def test_range_parser_valid_and_invalid() -> None:
    assert parse_page_ranges("1-3, 5", 6) == [0, 1, 2, 4]
    assert parse_page_ranges("2–4, 1", 5) == [1, 2, 3, 0]
    assert parse_page_ranges("3", 3) == [2]

    for bad in ("", "0", "4", "1-5", "3-1", "abc", "1,,2", "1-2-3"):
        with pytest.raises(RangeParseError):
            parse_page_ranges(bad, 3)


def test_split_zip_with_manifest_and_duplicate_section_names(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "Split Test"}).json()
    pid = proj["id"]

    with fixtures_dir["report"].open("rb") as f_rep, fixtures_dir["photo1"].open("rb") as f_p1:
        up = client.post(
            f"/projects/{pid}/sources",
            files=[
                ("files", ("report_3page.pdf", f_rep, "application/pdf")),
                ("files", ("photo_landscape.jpg", f_p1, "image/jpeg")),
            ],
        ).json()
    # Plan has 4 pages; discard page 2 by splitting only [1] and [3,4]
    res = client.post(
        "/jobs",
        json={
            "project_id": pid,
            "revision": up["project_revision"],
            "request_id": "split-req-1",
            "operation": "split",
            "filename": "lab-split",
            "split_sections": [
                {"name": "Section", "ranges": "1"},
                {"name": "Section", "ranges": "3-4"},
            ],
        },
    )
    assert res.status_code == 202
    job = _wait_for_job(client, res.json()["id"])
    assert job["status"] == "completed", job
    out = job["output"]
    assert out["mime_type"] == "application/zip"
    assert out["page_count"] == 3

    dl = client.get(out["download_url"])
    assert dl.status_code == 200
    assert len(dl.content) == out["byte_count"]

    with zipfile.ZipFile(io.BytesIO(dl.content), "r") as zf:
        names = sorted(zf.namelist())
        assert "manifest.json" in names
        assert "Section.pdf" in names
        assert "Section-2.pdf" in names

        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert manifest["total_output_pages"] == 3
        assert len(manifest["sections"]) == 2

        sec1 = PdfReader(io.BytesIO(zf.read("Section.pdf")))
        assert len(sec1.pages) == 1
        assert "MARKER_REPORT_PAGE_ONE" in (sec1.pages[0].extract_text() or "")

        sec2 = PdfReader(io.BytesIO(zf.read("Section-2.pdf")))
        assert len(sec2.pages) == 2
        sec2_text = "\n".join((p.extract_text() or "") for p in sec2.pages)
        assert "MARKER_REPORT_PAGE_THREE" in sec2_text
        assert "MARKER_REPORT_PAGE_TWO" not in sec2_text


def test_split_rejects_out_of_range_eagerly(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "Bad Split"}).json()
    pid = proj["id"]
    with fixtures_dir["report"].open("rb") as f_rep:
        up = client.post(
            f"/projects/{pid}/sources",
            files=[("files", ("report_3page.pdf", f_rep, "application/pdf"))],
        ).json()
    res = client.post(
        "/jobs",
        json={
            "project_id": pid,
            "revision": up["project_revision"],
            "request_id": "bad-split-1",
            "operation": "split",
            "split_sections": [{"name": "Too Far", "ranges": "1-9"}],
        },
    )
    assert res.status_code == 400


def test_crop_blank_page_and_page_numbers(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    orig_hash = hashlib.sha256(fixtures_dir["report"].read_bytes()).hexdigest()
    proj = client.post("/projects", json={"title": "Crop & Numbers"}).json()
    pid = proj["id"]

    with fixtures_dir["report"].open("rb") as f_rep:
        up = client.post(
            f"/projects/{pid}/sources",
            files=[("files", ("report_3page.pdf", f_rep, "application/pdf"))],
        ).json()
    blank = client.post(f"/projects/{pid}/blank").json()
    assert len(blank["added_pages"]) == 1

    # Fetch full project & crop first page 20% left and 15% top
    detail = client.get(f"/projects/{pid}").json()
    assert len(detail["pages"]) == 4
    orig_w = detail["pages"][0]["width_pt"]
    orig_h = detail["pages"][0]["height_pt"]

    plan = [
        {
            "instance_id": p["instance_id"],
            "source_id": p["source_id"],
            "source_page_index": p["source_page_index"],
            "rotation": p["rotation"],
            "crop": {"top": 0.15, "right": 0.0, "bottom": 0.0, "left": 0.20} if i == 0 else p["crop"],
        }
        for i, p in enumerate(detail["pages"])
    ]
    saved = client.put(
        f"/projects/{pid}",
        json={"expected_revision": detail["revision"], "pages": plan},
    ).json()

    # Export with page numbers skipping page 1 (cover sheet)
    job_res = client.post(
        "/jobs",
        json={
            "project_id": pid,
            "revision": saved["revision"],
            "request_id": "crop-num-1",
            "operation": "export",
            "filename": "numbered-cropped.pdf",
            "page_numbers": {
                "enabled": True,
                "position": "bottom-center",
                "format": "page_label",
                "start_number": 1,
                "skip_first": True,
            },
        },
    )
    assert job_res.status_code == 202
    job = _wait_for_job(client, job_res.json()["id"])
    assert job["status"] == "completed", job

    dl = client.get(job["output"]["download_url"])
    reader = PdfReader(io.BytesIO(dl.content))
    assert len(reader.pages) == 4

    # Page 1 cropbox must be narrower than original mediabox
    cb = reader.pages[0].cropbox
    assert float(cb.width) < orig_w * 0.85
    assert float(cb.height) < orig_h * 0.90

    # Page 1 skipped numbering; page 2 has "Page 2 of 4"
    assert "Page 1 of 4" not in (reader.pages[0].extract_text() or "")
    assert "Page 2 of 4" in (reader.pages[1].extract_text() or "")
    assert "Page 4 of 4" in (reader.pages[3].extract_text() or "")

    # Original source fixture untouched
    assert hashlib.sha256(fixtures_dir["report"].read_bytes()).hexdigest() == orig_hash


def test_images_export_zip_png_and_jpg(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "Images Export"}).json()
    pid = proj["id"]
    with fixtures_dir["report"].open("rb") as f_rep:
        up = client.post(
            f"/projects/{pid}/sources",
            files=[("files", ("report_3page.pdf", f_rep, "application/pdf"))],
        ).json()

    res = client.post(
        "/jobs",
        json={
            "project_id": pid,
            "revision": up["project_revision"],
            "request_id": "img-png-1",
            "operation": "images",
            "filename": "slides-png",
            "image_format": "png",
            "image_dpi": 100,
            "page_ranges": "1, 3",
        },
    )
    job = _wait_for_job(client, res.json()["id"])
    assert job["status"] == "completed", job
    assert job["output"]["mime_type"] == "application/zip"
    assert job["output"]["page_count"] == 2

    dl = client.get(job["output"]["download_url"])
    with zipfile.ZipFile(io.BytesIO(dl.content), "r") as zf:
        assert sorted(zf.namelist()) == ["manifest.json", "page_001.png", "page_002.png"]
        with Image.open(io.BytesIO(zf.read("page_001.png"))) as im:
            assert im.format == "PNG"
            assert im.width > 500


def test_nup_a4_print_layouts(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "N-Up Handout"}).json()
    pid = proj["id"]
    with fixtures_dir["report"].open("rb") as f1, fixtures_dir["photo1"].open("rb") as f2:
        up = client.post(
            f"/projects/{pid}/sources",
            files=[
                ("files", ("report_3page.pdf", f1, "application/pdf")),
                ("files", ("photo_landscape.jpg", f2, "image/jpeg")),
            ],
        ).json()
    # 4 pages placed onto 4-up A4 sheet with ruled note margin => 1 landscape A4 sheet
    res = client.post(
        "/jobs",
        json={
            "project_id": pid,
            "revision": up["project_revision"],
            "request_id": "nup-4-1",
            "operation": "nup",
            "filename": "handout-4up",
            "pages_per_sheet": 4,
            "notes_margin": True,
        },
    )
    job = _wait_for_job(client, res.json()["id"])
    assert job["status"] == "completed", job
    assert job["output"]["page_count"] == 1

    dl = client.get(job["output"]["download_url"])
    reader = PdfReader(io.BytesIO(dl.content))
    assert len(reader.pages) == 1
    sheet = reader.pages[0]
    assert float(sheet.mediabox.width) > float(sheet.mediabox.height)  # landscape A4
    txt = sheet.extract_text() or ""
    assert "MARKER_REPORT_PAGE_ONE" in txt
    assert "Notes" in txt


def test_restart_recovery_and_temp_cleanup(tmp_path: Path, fixtures_dir: dict[str, Path]) -> None:
    data_dir = tmp_path / "data"
    db = Database(data_dir)
    # Seed a valid source and a simulated interrupted running job + orphan .tmp file
    src_copy = db.sources_dir / "src_keep.pdf"
    src_bytes = fixtures_dir["report"].read_bytes()
    src_copy.write_bytes(src_bytes)
    orig_hash = hashlib.sha256(src_bytes).hexdigest()

    orphan = db.exports_dir / "out_partial.pdf.tmp"
    orphan.write_bytes(b"partial-garbage")

    with db.connect() as conn:
        conn.execute(
            "INSERT INTO projects (id, title, revision, created_at, updated_at) VALUES ('p1', 'T', 1, '2026-01-01', '2026-01-01')"
        )
        conn.execute(
            """
            INSERT INTO jobs (id, project_id, project_revision, request_id, operation, options_json, status, progress, created_at, updated_at)
            VALUES ('j_stuck', 'p1', 1, 'req_stuck', 'export', '{}', 'running', 45, '2026-01-01', '2026-01-01')
            """
        )

    worker = LocalWorker(db)
    recovered = worker.recover_interrupted_jobs()
    assert recovered == 1
    assert not orphan.exists()
    assert hashlib.sha256(src_copy.read_bytes()).hexdigest() == orig_hash

    with db.connect() as conn:
        row = conn.execute("SELECT status, error FROM jobs WHERE id = 'j_stuck'").fetchone()
        assert row["status"] == "failed"
        assert "restart" in row["error"].lower()


def test_cancel_job_endpoint_leaves_sources_intact(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "Cancel Test"}).json()
    pid = proj["id"]
    with fixtures_dir["report"].open("rb") as f_rep:
        up = client.post(
            f"/projects/{pid}/sources",
            files=[("files", ("report_3page.pdf", f_rep, "application/pdf"))],
        ).json()
    # Submit valid job, request cancellation immediately
    res = client.post(
        "/jobs",
        json={
            "project_id": pid,
            "revision": up["project_revision"],
            "request_id": "cancel-req-1",
            "operation": "images",
            "image_format": "png",
            "image_dpi": 200,
        },
    )
    job_id = res.json()["id"]
    cancel_res = client.delete(f"/jobs/{job_id}")
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] in ("cancelled", "completed")
    # Project sources remain fully readable
    detail = client.get(f"/projects/{pid}").json()
    assert len(detail["sources"]) == 1
    assert detail["sources"][0]["page_count"] == 3


def test_step1_database_schema_migrates_cleanly(tmp_path: Path) -> None:
    data_dir = tmp_path / "legacy"
    data_dir.mkdir(parents=True)
    db_file = data_dir / "pdfuse.db"
    conn = sqlite3.connect(str(db_file))
    conn.executescript(
        """
        CREATE TABLE projects (id TEXT PRIMARY KEY, title TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE sources (id TEXT PRIMARY KEY, project_id TEXT NOT NULL, display_name TEXT NOT NULL, detected_type TEXT NOT NULL, mime_type TEXT NOT NULL, byte_count INTEGER NOT NULL, page_count INTEGER NOT NULL, sha256 TEXT NOT NULL, has_text INTEGER NOT NULL DEFAULT 0, pages_json TEXT NOT NULL, warnings_json TEXT NOT NULL, path TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE placed_pages (instance_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, source_id TEXT NOT NULL, source_page_index INTEGER NOT NULL, position INTEGER NOT NULL, rotation INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE outputs (id TEXT PRIMARY KEY, project_id TEXT NOT NULL, filename TEXT NOT NULL, byte_count INTEGER NOT NULL, page_count INTEGER NOT NULL, has_searchable_text INTEGER NOT NULL DEFAULT 0, verified INTEGER NOT NULL DEFAULT 0, sha256 TEXT NOT NULL, path TEXT NOT NULL, created_at TEXT NOT NULL);
        """
    )
    conn.close()

    # Initializing Database must add crop_json and mime_type without error
    db = Database(data_dir)
    with db.connect() as c:
        pp_cols = {r["name"] for r in c.execute("PRAGMA table_info(placed_pages)").fetchall()}
        out_cols = {r["name"] for r in c.execute("PRAGMA table_info(outputs)").fetchall()}
    assert "crop_json" in pp_cols
    assert "mime_type" in out_cols
