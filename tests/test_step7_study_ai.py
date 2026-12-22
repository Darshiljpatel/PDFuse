"""Step 7 tests: opt-in SQLite FTS5 study search and local Ollama abstention behavior."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from fixtures.generate_fixtures import generate_all


@pytest.fixture()
def fixtures_dir(tmp_path: Path) -> dict[str, Path]:
    return generate_all(tmp_path / "fixtures")


@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(data_dir=tmp_path / "data")
    with TestClient(app) as tc:
        yield tc


def test_study_fts5_opt_in_index_search_and_remove(
    client: TestClient, fixtures_dir: dict[str, Path]
) -> None:
    proj = client.post("/projects", json={"title": "DBMS Notes"}).json()
    pid = proj["id"]
    with fixtures_dir["report"].open("rb") as f_rep:
        client.post(
            f"/projects/{pid}/sources",
            files=[("files", ("report_3page.pdf", f_rep, "application/pdf"))],
        )

    # Before opting in, search returns 0 matches
    pre = client.post("/study/search", json={"query": "conflict serializability"}).json()
    assert pre["match_count"] == 0

    # Opt in to FTS5 index
    idx = client.post(f"/study/index/{pid}")
    assert idx.status_code == 200
    assert idx.json()["indexed_pages"] == 3

    st = client.get("/study/status").json()
    assert st["indexed_projects"] == 1
    assert st["indexed_pages"] == 3

    # Search finds exact page citation
    hit = client.post("/study/search", json={"query": "conflict serializability"}).json()
    assert hit["match_count"] == 1
    assert hit["matches"][0]["project_id"] == pid
    assert hit["matches"][0]["page_number"] == 1

    # Ask abstains cleanly when evidence is missing
    miss = client.post("/study/ask", json={"query": "quantum teleportation zebra"}).json()
    assert miss["abstained"] is True
    assert miss["answered"] is False
    assert miss["citations"] == []

    # Ask returns page citations even if local Ollama isn't running
    ans = client.post("/study/ask", json={"query": "conflict serializability"}).json()
    assert len(ans["citations"]) == 1
    assert ans["citations"][0]["page_number"] == 1

    # Remove workspace from index
    assert client.delete(f"/study/index/{pid}").status_code == 204
    post = client.post("/study/search", json={"query": "conflict serializability"}).json()
    assert post["match_count"] == 0
