"""Step 3 & Step 4 unit + integration tests."""

from __future__ import annotations

import hashlib
import io
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

from api.main import create_app
from engines.image_cleanup import apply_photo_cleanup
from engines.ocr import (
    build_page_delimited_txt,
    classify_page,
    compute_cer,
    parse_tesseract_tsv,
)
from engines.submission import build_submission_filename
from fixtures.generate_fixtures import generate_all


def _wait_for_job(client: TestClient, job_id: str, timeout: float = 20.0) -> dict:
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


def test_submission_filename_builder() -> None:
    assert (
        build_submission_filename("CS 201", "22CS045", "Lab 3: DBMS")
        == "CS_201_22CS045_Lab_3-_DBMS.pdf"
    )
    assert build_submission_filename("", "", "") == "pdfuse-submission.pdf"


def test_photo_cleanup_grayscale_contrast_shadow(fixtures_dir: dict[str, Path]) -> None:
    with Image.open(fixtures_dir["photo1"]) as img:
        cleaned = apply_photo_cleanup(
            img.convert("RGB"),
            {"grayscale": True, "contrast": 1.3, "shadow_reduction": 0.4},
        )
        assert cleaned.size == img.size
        assert cleaned.mode == "RGB"
        # Grayscale converted to RGB has equal R, G, B channels
        r, g, b = cleaned.getpixel((cleaned.width // 2, cleaned.height // 2))
        assert abs(r - g) <= 2 and abs(g - b) <= 2


def test_presets_seeded_and_crud(client: TestClient) -> None:
    presets = client.get("/presets").json()
    names = {p["name"] for p in presets}
    assert "Lab submission" in names
    assert "Exam revision" in names

    created = client.post(
        "/presets",
        json={"name": "Quiz Scan", "config": {"max_bytes": 1_000_000, "strict_under_limit": True}},
    )
    assert created.status_code == 201
    pid = created.json()["id"]
    assert any(p["id"] == pid for p in client.get("/presets").json())

    assert client.delete(f"/presets/{pid}").status_code == 204
    assert all(p["id"] != pid for p in client.get("/presets").json())


def test_submission_checker_flags_blank_duplicate_rotated_and_size_limit(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "Checker Test"}).json()
    pid = proj["id"]

    with fixtures_dir["photo1"].open("rb") as f1:
        client.post(
            f"/projects/{pid}/sources",
            files=[("files", ("photo_landscape.jpg", f1, "image/jpeg"))],
        )
    client.post(f"/projects/{pid}/blank")

    detail = client.get(f"/projects/{pid}").json()
    p0 = detail["pages"][0]
    blank_p = detail["pages"][1]

    # Duplicate photo, rotate original 90° CW => flags rotated + duplicate + blank + byte limit
    plan = [
        {
            "instance_id": p0["instance_id"],
            "source_id": p0["source_id"],
            "source_page_index": 0,
            "rotation": 90,
        },
        {
            "instance_id": "pg_dup_copy",
            "source_id": p0["source_id"],
            "source_page_index": 0,
            "rotation": 90,
        },
        {
            "instance_id": blank_p["instance_id"],
            "source_id": blank_p["source_id"],
            "source_page_index": 0,
            "rotation": 0,
        },
    ]
    client.put(f"/projects/{pid}", json={"expected_revision": detail["revision"], "pages": plan})

    res = client.post(
        f"/projects/{pid}/check",
        json={"max_bytes": 2_000_000, "strict_under_limit": True, "last_export_bytes": 2_050_000},
    )
    assert res.status_code == 200
    body = res.json()
    codes = {w["code"] for w in body["warnings"]}
    assert "exceeds_byte_limit" in codes
    assert "rotated_page" in codes
    assert "duplicate_page" in codes
    assert "apparently_blank" in codes
    assert body["ok"] is False


def test_adaptive_compression_meets_realistic_limit_and_warns_when_impossible(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    orig_hash = hashlib.sha256(fixtures_dir["photo1"].read_bytes()).hexdigest()
    proj = client.post("/projects", json={"title": "Compress Test"}).json()
    pid = proj["id"]

    with fixtures_dir["report"].open("rb") as f_rep, fixtures_dir["photo1"].open("rb") as f_p1:
        up = client.post(
            f"/projects/{pid}/sources",
            files=[
                ("files", ("report_3page.pdf", f_rep, "application/pdf")),
                ("files", ("photo_landscape.jpg", f_p1, "image/jpeg")),
            ],
        ).json()

    # 1. Realistic 2 MB decimal limit (2,000,000 bytes)
    ok_res = client.post(
        "/jobs",
        json={
            "project_id": pid,
            "revision": up["project_revision"],
            "request_id": "comp-ok-1",
            "operation": "compress",
            "filename": "submission-2mb",
            "target_bytes": 2_000_000,
            "strict_under_limit": True,
        },
    )
    assert ok_res.status_code == 202
    job = _wait_for_job(client, ok_res.json()["id"])
    assert job["status"] == "completed", job
    out = job["output"]
    assert out["byte_count"] < 2_000_000
    assert out["meta"]["meets_limit"] is True
    assert len(out["meta"]["candidates"]) >= 1

    # Searchable digital report text preserved after compression!
    dl = client.get(out["download_url"])
    reader = PdfReader(io.BytesIO(dl.content))
    all_txt = "\n".join((p.extract_text() or "") for p in reader.pages)
    assert "conflict serializability" in all_txt

    # 2. Impossible 10,000 byte limit => honest warning, never crashes
    miss_res = client.post(
        "/jobs",
        json={
            "project_id": pid,
            "revision": up["project_revision"],
            "request_id": "comp-miss-1",
            "operation": "compress",
            "filename": "impossible-limit",
            "target_bytes": 10_000,
            "strict_under_limit": True,
        },
    )
    miss_job = _wait_for_job(client, miss_res.json()["id"])
    assert miss_job["status"] == "completed"
    assert miss_job["output"]["meta"]["meets_limit"] is False
    assert any("Could not fit" in w for w in miss_job["warnings"])

    # Original source fixture untouched
    assert hashlib.sha256(fixtures_dir["photo1"].read_bytes()).hexdigest() == orig_hash


def test_cleanup_thumbnail_preview_endpoint(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "Cleanup Thumb"}).json()
    with fixtures_dir["photo1"].open("rb") as f1:
        up = client.post(
            f"/projects/{proj['id']}/sources",
            files=[("files", ("photo_landscape.jpg", f1, "image/jpeg"))],
        ).json()
    sid = up["sources"][0]["id"]
    thumb = client.get(f"/sources/{sid}/pages/0/thumb?w=180&grayscale=true&contrast=1.4&shadow=0.3")
    assert thumb.status_code == 200
    assert thumb.headers["content-type"] == "image/png"
    with Image.open(io.BytesIO(thumb.content)) as im:
        assert im.width > 0 and im.height > 0


def test_ocr_classifier_tsv_cer_and_txt_helpers() -> None:
    # A full scanned page with only a page number (word_count=2) must NOT be skipped
    assert classify_page(word_count=2, image_coverage_ratio=0.92) == "image_only_scan"
    assert classify_page(word_count=120, image_coverage_ratio=0.0) == "digital_text"
    assert classify_page(word_count=80, image_coverage_ratio=0.45) == "mixed"
    assert classify_page(word_count=0, image_coverage_ratio=0.0) == "blank"

    tsv = (
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "5\t1\t1\t1\t1\t1\t10\t20\t40\t12\t96.5\tHello\n"
        "5\t1\t1\t1\t1\t2\t60\t20\t45\t12\t52.0\tworld?\n"
    )
    parsed = parse_tesseract_tsv(tsv, uncertain_threshold=70.0)
    assert parsed["word_count"] == 2
    assert parsed["uncertain_count"] == 1
    assert parsed["uncertain_words"][0]["text"] == "world?"

    assert compute_cer("hello", "hello") == 0.0
    assert compute_cer("hello", "hxllo") == 0.2
    assert compute_cer("abc", "") == 1.0

    txt = build_page_delimited_txt(["First page text", "Second page text"])
    assert "=== Page 1 ===" in txt and "=== Page 2 ===" in txt


def test_classify_search_txt_and_honest_missing_ocr_engine(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "OCR & Search"}).json()
    pid = proj["id"]
    with fixtures_dir["report"].open("rb") as f_rep, fixtures_dir["photo1"].open("rb") as f_p1:
        up = client.post(
            f"/projects/{pid}/sources",
            files=[
                ("files", ("report_3page.pdf", f_rep, "application/pdf")),
                ("files", ("photo_landscape.jpg", f_p1, "image/jpeg")),
            ],
        ).json()

    cls = client.get(f"/projects/{pid}/classify")
    assert cls.status_code == 200
    cbody = cls.json()
    assert len(cbody["pages"]) == 4
    assert cbody["pages"][0]["classification"] == "digital_text"
    assert cbody["pages"][3]["classification"] == "image_only_scan"

    srch = client.post(f"/projects/{pid}/search", json={"query": "conflict serializability"})
    assert srch.status_code == 200
    sbody = srch.json()
    assert sbody["match_count"] == 1
    assert sbody["matches"][0]["page_number"] == 1

    txt = client.get(f"/projects/{pid}/text")
    assert txt.status_code == 200
    assert "=== Page 1 ===" in txt.text
    assert "MARKER_REPORT_PAGE_ONE" in txt.text

    # When OCR binaries are not installed locally, OCR job fails honestly with setup instructions
    if not cbody["ocr_engine_ready"]:
        ocr_res = client.post(
            "/jobs",
            json={
                "project_id": pid,
                "revision": up["project_revision"],
                "request_id": "ocr-missing-1",
                "operation": "ocr",
            },
        )
        ocr_job = _wait_for_job(client, ocr_res.json()["id"])
        assert ocr_job["status"] == "failed"
        assert "tesseract" in ocr_job["error"].lower()
