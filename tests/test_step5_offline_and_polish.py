"""Step 5 offline-readiness & Windows packaging checks."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from api.main import create_app

REPO_ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_CDNS = (
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "cdn.jsdelivr.net",
    "unpkg.com",
    "cdnjs.cloudflare.com",
)


def test_required_windows_scripts_exist() -> None:
    for name in ("setup.ps1", "start.ps1", "test.ps1", "check.ps1"):
        p = REPO_ROOT / "scripts" / name
        assert p.is_file(), f"Missing scripts/{name}"
        content = p.read_text(encoding="utf-8")
        assert len(content.strip()) > 40


def test_built_frontend_is_100_percent_offline() -> None:
    dist_dir = REPO_ROOT / "web" / "dist"
    assert (dist_dir / "index.html").is_file(), "Run npm run build in web/"

    assets = dist_dir / "assets"
    font_files = list(assets.glob("inter-latin-wght-normal-*.woff2"))
    assert len(font_files) >= 1, "Offline Inter Variable font missing from web/dist/assets"

    for artifact in (dist_dir / "index.html", *assets.glob("*.css"), *assets.glob("*.js")):
        text = artifact.read_text(encoding="utf-8", errors="ignore")
        for cdn in FORBIDDEN_CDNS:
            assert cdn not in text, f"Unexpected external CDN reference '{cdn}' in {artifact.name}"


def test_capabilities_offline_core_ready(tmp_path: Path) -> None:
    app = create_app(data_dir=tmp_path / "data")
    with TestClient(app) as client:
        res = client.get("/capabilities")
        assert res.status_code == 200
        body = res.json()
        assert body["zero_cost_local"] is True
        assert body["offline_core_ready"] is True
