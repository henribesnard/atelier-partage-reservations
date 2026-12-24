"""Fixtures communes : chaque test utilise une base SQLite temporaire."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import DB_PATH_ENV

# Instant fictif et fixe : aucun test ne dépend de l'heure réelle.
FIXED_NOW = datetime(2030, 1, 15, 9, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Pointe ``ATELIER_DB_PATH`` vers un fichier temporaire pour tout test."""
    path = tmp_path / "atelier-test.db"
    monkeypatch.setenv(DB_PATH_ENV, str(path))
    return path


@pytest.fixture
def fixed_clock() -> Callable[[], datetime]:
    """Horloge injectée renvoyant toujours ``FIXED_NOW``."""
    return lambda: FIXED_NOW


@pytest.fixture
def initialized_db(db_path: Path, fixed_clock: Callable[[], datetime]) -> Path:
    """Base temporaire initialisée (schéma et données de démonstration)."""
    from app.db import init_db

    init_db(db_path, clock=fixed_clock)
    return db_path


@pytest.fixture
def db(initialized_db: Path) -> Iterator[sqlite3.Connection]:
    """Connexion ouverte par ``app.db`` sur la base temporaire initialisée."""
    from app.db import connect

    connection = connect(initialized_db)
    try:
        yield connection
    finally:
        connection.close()


@pytest.fixture
def client(db_path: Path) -> Iterator[TestClient]:
    """Client de test FastAPI sur une application neuve et une base temporaire."""
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client
