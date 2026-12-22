"""Step 6 unit + integration tests for document utilities."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from api.main import create_app
from engines.utilities import (
    compare_pdf_bytes,
    convert_office_with_libreoffice,
    find_libreoffice_binary,
    repair_pdf_bytes,
)
from fixtures.generate_fixtures import generate_all


def _make_simple_pdf(text: str, title: str = "Secret Title") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(title)
    c.setAuthor("Test Author")
    c.setFont("Helvetica", 14)
    y = 760
    for line in text.splitlines():
        c.drawString(60, y, line)
        y -= 20
    c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture()
def fixtures_dir(tmp_path: Path) -> dict[str, Path]:
    return generate_all(tmp_path / "fixtures")


@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(data_dir=tmp_path / "data")
    with TestClient(app) as tc:
        yield tc


def test_watermark_strip_metadata_and_password_protect(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "Utils Test"}).json()
    pid = proj["id"]
    with fixtures_dir["report"].open("rb") as f_rep:
        client.post(
            f"/projects/{pid}/sources",
            files=[("files", ("report_3page.pdf", f_rep, "application/pdf"))],
        )

    # 1. Watermark
    wm = client.post(
        f"/projects/{pid}/tools/watermark",
        data={"text": "DRAFT COPY", "opacity": "0.25", "angle": "35"},
    )
    assert wm.status_code == 200
    assert wm.headers["content-type"] == "application/pdf"
    wm_reader = PdfReader(io.BytesIO(wm.content))
    assert len(wm_reader.pages) == 3
    assert "DRAFT COPY" in (wm_reader.pages[0].extract_text() or "")

    # 2. Strip metadata
    clean = client.post(f"/projects/{pid}/tools/sanitize-metadata")
    assert clean.status_code == 200
    clean_reader = PdfReader(io.BytesIO(clean.content))
    assert len(clean_reader.pages) == 3
    assert not clean_reader.metadata or not clean_reader.metadata.author

    # 3. Password protect (never logged or saved)
    enc = client.post(f"/projects/{pid}/tools/protect", data={"password": "study-secret-123"})
    assert enc.status_code == 200
    enc_reader = PdfReader(io.BytesIO(enc.content))
    assert enc_reader.is_encrypted is True
    assert enc_reader.decrypt("study-secret-123")
    assert len(enc_reader.pages) == 3


def test_compare_and_repair_endpoints(client: TestClient) -> None:
    left_pdf = _make_simple_pdf("Line A unchanged\nLine B old version", title="Left")
    right_pdf = _make_simple_pdf("Line A unchanged\nLine B new version", title="Right")

    comp = client.post(
        "/tools/compare",
        files=[
            ("left", ("left.pdf", io.BytesIO(left_pdf), "application/pdf")),
            ("right", ("right.pdf", io.BytesIO(right_pdf), "application/pdf")),
        ],
    )
    assert comp.status_code == 200
    cbody = comp.json()
    assert cbody["changed_pages"] == 1
    assert cbody["pages"][0]["status"] == "modified"
    assert any("-Line B old version" in ln for ln in cbody["pages"][0]["diff"])
    assert any("+Line B new version" in ln for ln in cbody["pages"][0]["diff"])

    rep = client.post(
        "/tools/repair",
        files=[("file", ("sample.pdf", io.BytesIO(left_pdf), "application/pdf"))],
    )
    assert rep.status_code == 200
    assert int(rep.headers["X-PDFuse-Recovered-Pages"]) == 1

    # Direct helper check
    repaired_bytes, meta = repair_pdf_bytes(left_pdf)
    assert meta["recovered_pages"] == 1
    assert len(PdfReader(io.BytesIO(repaired_bytes)).pages) == 1


def test_libreoffice_honest_missing_error(tmp_path: Path) -> None:
    if find_libreoffice_binary() is None:
        dummy = tmp_path / "doc.docx"
        dummy.write_bytes(b"placeholder")
        with pytest.raises(RuntimeError, match="LibreOffice"):
            convert_office_with_libreoffice(dummy, tmp_path / "out")
