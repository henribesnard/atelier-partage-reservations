"""Fixtures communes : chaque test utilise une base SQLite temporaire."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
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


# --- Authentification (session 03) ----------------------------------------

# Mots de passe fictifs des comptes de démonstration (documentés dans le
# README) : ils n'apparaissent que dans le README et les tests.
DEMO_PASSWORDS: dict[str, str] = {
    "membre1": "plume-orange-17",
    "membre2": "galet-bleu-42",
    "admin": "phare-vert-93",
}


class MutableClock:
    """Horloge injectée que les tests avancent à la main."""

    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, delta: timedelta) -> None:
        self.now = self.now + delta


@pytest.fixture
def app_clock() -> MutableClock:
    """Horloge de l'application de test, partant de ``FIXED_NOW``."""
    return MutableClock(FIXED_NOW)


@pytest.fixture
def auth_app(db_path: Path, app_clock: MutableClock) -> FastAPI:
    """Application neuve dont les sessions suivent ``app_clock``."""
    from app.main import create_app

    return create_app(clock=app_clock)


def login_client(test_client: TestClient, login: str) -> TestClient:
    """Connecte ``test_client`` avec un compte de démonstration.

    Le cookie de session est conservé par le client et l'en-tête
    ``X-CSRF-Token`` est ajouté à toutes ses requêtes suivantes.
    """
    response = test_client.post(
        "/api/v1/auth/login",
        json={"login": login, "password": DEMO_PASSWORDS[login]},
    )
    assert response.status_code == 200, response.text
    test_client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return test_client


def _logged_in_client(application: FastAPI, login: str) -> Iterator[TestClient]:
    with TestClient(application) as test_client:
        yield login_client(test_client, login)


@pytest.fixture
def member_client(auth_app: FastAPI) -> Iterator[TestClient]:
    """Client connecté en tant que ``membre1`` (rôle membre)."""
    yield from _logged_in_client(auth_app, "membre1")


@pytest.fixture
def other_member_client(auth_app: FastAPI) -> Iterator[TestClient]:
    """Client connecté en tant que ``membre2`` (autre membre)."""
    yield from _logged_in_client(auth_app, "membre2")


@pytest.fixture
def admin_client(auth_app: FastAPI) -> Iterator[TestClient]:
    """Client connecté en tant que ``admin`` (rôle administrateur)."""
    yield from _logged_in_client(auth_app, "admin")


@pytest.fixture
def anonymous_client(auth_app: FastAPI) -> Iterator[TestClient]:
    """Client sans session sur la même application que les clients connectés."""
    with TestClient(auth_app) as test_client:
        yield test_client
