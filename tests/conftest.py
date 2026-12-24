"""Fixtures communes : chaque test utilise une base SQLite temporaire."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import DB_PATH_ENV


@pytest.fixture(autouse=True)
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Pointe ``ATELIER_DB_PATH`` vers un fichier temporaire pour tout test."""
    path = tmp_path / "atelier-test.db"
    monkeypatch.setenv(DB_PATH_ENV, str(path))
    return path


@pytest.fixture
def client(db_path: Path) -> Iterator[TestClient]:
    """Client de test FastAPI sur une application neuve."""
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client
