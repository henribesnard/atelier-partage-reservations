from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config


def test_health_returns_ok_without_cookie(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "set-cookie" not in response.headers


def test_module_level_app_serves_health() -> None:
    from app.main import app

    with TestClient(app) as test_client:
        response = test_client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_interactive_docs_are_disabled(client: TestClient) -> None:
    # La documentation interactive chargerait des fichiers depuis un CDN.
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_db_path_reads_environment(db_path: Path) -> None:
    assert config.get_db_path() == db_path


def test_db_path_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(config.DB_PATH_ENV, raising=False)

    path = config.get_db_path()

    assert path == config.REPO_ROOT / "data" / "atelier.db"
    assert path.relative_to(config.REPO_ROOT).as_posix() == "data/atelier.db"


def test_db_path_empty_value_uses_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.DB_PATH_ENV, "  ")

    assert config.get_db_path() == config.DEFAULT_DB_PATH


def test_gitignore_lists_local_files() -> None:
    lines = (config.REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()

    for entry in ("data/", ".venv/", "junit.xml"):
        assert entry in lines


def test_requirements_dev_includes_requirements() -> None:
    first_line = (
        (config.REPO_ROOT / "requirements-dev.txt").read_text(encoding="utf-8").splitlines()[0]
    )

    assert first_line.strip() == "-r requirements.txt"
