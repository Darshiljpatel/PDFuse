"""Step 1 unit + integration acceptance tests for PDFuse."""

from __future__ import annotations

import hashlib
import io
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
import pypdfium2 as pdfium

from api.main import create_app
from engines.pdf_ops import (
    normalize_rotation,
    sanitize_filename,
    sniff_file_type,
)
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


def test_magic_byte_sniffing() -> None:
    assert sniff_file_type(b"%PDF-1.7\n...") == "pdf"
    assert sniff_file_type(b"\xff\xd8\xff\xe0...") == "jpeg"
    assert sniff_file_type(b"\x89PNG\r\n\x1a\n...") == "png"
    assert sniff_file_type(b"RIFF\x00\x00\x00\x00WEBP") == "webp"
    assert sniff_file_type(b"plain text disguised as pdf") is None


def test_filename_sanitization() -> None:
    assert sanitize_filename("Lab 1: CS101/2026*.pdf") == "Lab 1- CS101-2026.pdf"
    assert sanitize_filename("../../etc/passwd.pdf") == "etc-passwd.pdf"
    assert sanitize_filename("  रिपोर्ट  ") == "रिपोर्ट.pdf"
    assert sanitize_filename("") == "pdfuse-export.pdf"
    assert sanitize_filename("assignment.pdf").endswith(".pdf")


def test_rotation_normalization() -> None:
    assert normalize_rotation(0) == 0
    assert normalize_rotation(90) == 90
    assert normalize_rotation(-90) == 270
    assert normalize_rotation(450) == 90
    with pytest.raises(ValueError):
        normalize_rotation(45)


def test_capabilities_reports_zero_cost_local(client: TestClient) -> None:
    res = client.get("/capabilities")
    assert res.status_code == 200
    body = res.json()
    assert body["zero_cost_local"] is True
    assert body["offline_core_ready"] is True
    assert body["features"]["merge_organize"]["available"] is True
    # Missing optional engines never block core Step 1
    assert "pypdf" in body["engines"]
    assert "pypdfium2" in body["engines"]
    assert "pillow" in body["engines"]


def test_corrupt_file_rejected_without_blocking_valid_upload(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "Corrupt Mix"}).json()
    pid = proj["id"]

    with (
        fixtures_dir["report"].open("rb") as f_ok,
        fixtures_dir["corrupt"].open("rb") as f_bad,
    ):
        res = client.post(
            f"/projects/{pid}/sources",
            files=[
                ("files", ("corrupt.pdf", f_bad, "application/pdf")),
                ("files", ("report_3page.pdf", f_ok, "application/pdf")),
            ],
        )

    assert res.status_code == 200
    data = res.json()
    assert len(data["sources"]) == 1
    assert data["sources"][0]["display_name"] == "report_3page.pdf"
    assert data["sources"][0]["page_count"] == 3
    assert len(data["errors"]) == 1
    assert data["errors"][0]["display_name"] == "corrupt.pdf"


def test_five_page_acceptance_scenario(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    """Section 04 acceptance test:
    Combine a 3-page report and 2 photos.
    Remove the second report page, duplicate one photo, rotate only its copy 90° CW.
    Expect 5 pages, searchable report text preserved, page 2 text absent,
    original photo orientation unchanged, duplicate rotated, exact byte count matches,
    and original source files stay byte-for-byte intact.
    """
    orig_hashes = {
        k: hashlib.sha256(p.read_bytes()).hexdigest()
        for k, p in fixtures_dir.items()
        if k != "corrupt"
    }

    proj = client.post("/projects", json={"title": "Five Page Acceptance"}).json()
    pid = proj["id"]

    # Import 3-page report + 2 photos
    with (
        fixtures_dir["report"].open("rb") as f_rep,
        fixtures_dir["photo1"].open("rb") as f_p1,
        fixtures_dir["photo2"].open("rb") as f_p2,
    ):
        up = client.post(
            f"/projects/{pid}/sources",
            files=[
                ("files", ("report_3page.pdf", f_rep, "application/pdf")),
                ("files", ("photo_landscape.jpg", f_p1, "image/jpeg")),
                ("files", ("photo_portrait.png", f_p2, "image/png")),
            ],
        )
    assert up.status_code == 200
    up_body = up.json()
    assert len(up_body["errors"]) == 0
    assert len(up_body["added_pages"]) == 5

    # Verify thumbnails render cleanly as PNGs for both PDF and image sources
    for pg in up_body["added_pages"]:
        thumb = client.get(f"/sources/{pg['source_id']}/pages/{pg['source_page_index']}/thumb?w=200")
        assert thumb.status_code == 200
        assert thumb.headers["content-type"] == "image/png"
        with Image.open(io.BytesIO(thumb.content)) as im:
            assert im.width > 0 and im.height > 0

    pages = up_body["added_pages"]
    # Initial: [report p1, report p2, report p3, photo1 (landscape), photo2 (portrait)]
    rep_p1, _rep_p2, rep_p3, photo1_orig, photo2 = pages

    # Duplicate photo1 with a brand new unique instance_id and rotate ONLY the copy
    photo1_dup = {
        "instance_id": "pg_photo1_rotated_copy",
        "source_id": photo1_orig["source_id"],
        "source_page_index": photo1_orig["source_page_index"],
        "rotation": 90,
    }
    plan = [
        {
            "instance_id": rep_p1["instance_id"],
            "source_id": rep_p1["source_id"],
            "source_page_index": rep_p1["source_page_index"],
            "rotation": 0,
        },
        {
            "instance_id": rep_p3["instance_id"],
            "source_id": rep_p3["source_id"],
            "source_page_index": rep_p3["source_page_index"],
            "rotation": 0,
        },
        {
            "instance_id": photo1_orig["instance_id"],
            "source_id": photo1_orig["source_id"],
            "source_page_index": photo1_orig["source_page_index"],
            "rotation": 0,
        },
        photo1_dup,
        {
            "instance_id": photo2["instance_id"],
            "source_id": photo2["source_id"],
            "source_page_index": photo2["source_page_index"],
            "rotation": 0,
        },
    ]

    # Save plan
    saved = client.put(
        f"/projects/{pid}",
        json={"expected_revision": up_body["project_revision"], "pages": plan},
    )
    assert saved.status_code == 200
    saved_body = saved.json()
    assert len(saved_body["pages"]) == 5

    # Stale revision must return 409
    stale = client.put(
        f"/projects/{pid}",
        json={"expected_revision": up_body["project_revision"], "pages": plan},
    )
    assert stale.status_code == 409

    # Export with idempotency check
    req_id = "acceptance-req-001"
    job_res = client.post(
        "/jobs",
        json={
            "project_id": pid,
            "revision": saved_body["revision"],
            "request_id": req_id,
            "operation": "export",
            "filename": "five-page-submission.pdf",
            "page_size": "a4",
        },
    )
    assert job_res.status_code == 202
    initial_job = job_res.json()
    job = _wait_for_job(client, initial_job["id"])
    assert job["status"] == "completed"
    out = job["output"]
    assert out is not None
    assert out["verified"] is True
    assert out["page_count"] == 5
    assert out["has_searchable_text"] is True

    # Submitting same request_id returns the exact same job
    dup_job = client.post(
        "/jobs",
        json={
            "project_id": pid,
            "revision": saved_body["revision"],
            "request_id": req_id,
            "operation": "export",
            "filename": "five-page-submission.pdf",
            "page_size": "a4",
        },
    )
    assert dup_job.status_code == 202
    assert dup_job.json()["id"] == initial_job["id"]

    # Download and check exact byte count
    dl = client.get(out["download_url"])
    assert dl.status_code == 200
    assert len(dl.content) == out["byte_count"]
    assert int(dl.headers["X-PDFuse-Byte-Count"]) == len(dl.content)

    # Reopen in pypdf (second reader check)
    reader = PdfReader(io.BytesIO(dl.content))
    assert len(reader.pages) == 5

    all_text = "\n".join((p.extract_text() or "") for p in reader.pages)
    assert "MARKER_REPORT_PAGE_ONE" in all_text
    assert "MARKER_REPORT_PAGE_THREE" in all_text
    assert "MARKER_REPORT_PAGE_TWO" not in all_text

    # Reopen in PDFium (third independent reader check) to verify page orientations
    pdfium_doc = pdfium.PdfDocument(dl.content)
    try:
        assert len(pdfium_doc) == 5
        # Page index 2: original landscape photo (wider than tall)
        p_orig_w, p_orig_h = pdfium_doc[2].get_size()
        assert p_orig_w > p_orig_h, f"Expected landscape original, got {p_orig_w}x{p_orig_h}"

        # Page index 3: rotated duplicate copy (taller than wide after 90° CW)
        p_dup_w, p_dup_h = pdfium_doc[3].get_size()
        assert p_dup_h > p_dup_w, f"Expected portrait rotated duplicate, got {p_dup_w}x{p_dup_h}"

        # Page index 4: original portrait photo (taller than wide)
        p2_w, p2_h = pdfium_doc[4].get_size()
        assert p2_h > p2_w, f"Expected portrait photo 2, got {p2_w}x{p2_h}"
    finally:
        pdfium_doc.close()

    # Original source fixture files must remain byte-for-byte unchanged
    for k, old_hash in orig_hashes.items():
        new_hash = hashlib.sha256(fixtures_dir[k].read_bytes()).hexdigest()
        assert new_hash == old_hash


def test_duplicate_source_filenames_stay_distinct(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "Same Names"}).json()
    pid = proj["id"]

    with fixtures_dir["photo1"].open("rb") as f1, fixtures_dir["photo2"].open("rb") as f2:
        up = client.post(
            f"/projects/{pid}/sources",
            files=[
                ("files", ("scan.jpg", f1, "image/jpeg")),
                ("files", ("scan.jpg", f2, "image/png")),
            ],
        )
    assert up.status_code == 200
    body = up.json()
    assert len(body["sources"]) == 2
    assert body["sources"][0]["id"] != body["sources"][1]["id"]
    assert body["sources"][0]["detected_type"] == "jpeg"
    assert body["sources"][1]["detected_type"] == "png"
