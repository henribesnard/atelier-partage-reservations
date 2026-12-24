"""Demandes concurrentes de réservation (session 07, AC-07, RG-04).

Deux fils lancent chacun ``POST /api/v1/bookings`` sur la même ressource et
le même créneau. Chaque requête ouvre sa propre connexion SQLite ; un
``threading.Barrier`` placé juste après l'ouverture de ces connexions
garantit que les deux sont ouvertes en même temps avant que l'une ou l'autre
n'entame sa transaction ``BEGIN IMMEDIATE``. Exactement une requête doit
réussir.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import bookings
from app.db import connect
from tests.conftest import login_client

URL = "/api/v1/bookings"
REPETITIONS = 20
BARRIER_TIMEOUT_SECONDS = 10.0


@pytest.fixture
def two_clients(auth_app: FastAPI) -> Iterator[tuple[TestClient, TestClient]]:
    """Deux membres connectés, chacun avec son propre client."""
    with TestClient(auth_app) as first, TestClient(auth_app) as second:
        yield login_client(first, "membre1"), login_client(second, "membre2")


def _synchronize_connections(
    monkeypatch: pytest.MonkeyPatch, barrier: threading.Barrier, opened: list[sqlite3.Connection]
) -> None:
    """Chaque requête attend l'autre une fois sa propre connexion ouverte."""
    original_open = bookings._open

    def synchronized_open(request: Any) -> sqlite3.Connection:
        connection = original_open(request)
        opened.append(connection)
        barrier.wait()
        return connection

    monkeypatch.setattr(bookings, "_open", synchronized_open)


def _race(
    clients: tuple[TestClient, TestClient], payloads: tuple[dict[str, Any], dict[str, Any]]
) -> list[httpx.Response]:
    responses: list[httpx.Response | None] = [None, None]
    errors: list[BaseException] = []

    def worker(index: int) -> None:
        try:
            responses[index] = clients[index].post(URL, json=payloads[index])
        except BaseException as exc:  # remonté dans le fil principal
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
        assert not thread.is_alive(), "requête concurrente bloquée"
    assert not errors, errors
    return [response for response in responses if response is not None]


def _rows(db_path: Path) -> tuple[int, int]:
    connection = connect(db_path)
    try:
        return (
            connection.execute("SELECT COUNT(*) FROM booking").fetchone()[0],
            connection.execute("SELECT COUNT(*) FROM booking_resource").fetchone()[0],
        )
    finally:
        connection.close()


@pytest.mark.parametrize("repetition", range(REPETITIONS))
def test_two_concurrent_requests_give_one_201_and_one_409(
    two_clients: tuple[TestClient, TestClient],
    db_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    repetition: int,
) -> None:
    barrier = threading.Barrier(2, timeout=BARRIER_TIMEOUT_SECONDS)
    opened: list[sqlite3.Connection] = []
    _synchronize_connections(monkeypatch, barrier, opened)
    # Un créneau différent par répétition (toutes fictives).
    hour = 8 + repetition % 14
    payload = {
        "resource_ids": [1],
        "start": f"2030-02-{1 + repetition:02d}T{hour:02d}:00",
        "end": f"2030-02-{1 + repetition:02d}T{hour:02d}:30",
    }

    responses = _race(two_clients, (payload, dict(payload)))

    assert len(opened) == 2 and opened[0] is not opened[1], "deux connexions distinctes attendues"
    assert sorted(r.status_code for r in responses) == [201, 409], [r.text for r in responses]
    loser = next(r for r in responses if r.status_code == 409)
    assert loser.json()["erreur"]["code"] == "booking_conflict"
    assert loser.json()["erreur"]["details"] == {"resource_ids": [1]}
    assert _rows(db_path) == (1, 1)


@pytest.mark.parametrize("repetition", range(5))
def test_concurrent_multi_resource_requests_sharing_one_resource(
    two_clients: tuple[TestClient, TestClient],
    db_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    repetition: int,
) -> None:
    """Demandes [1, 2, 3] et [3, 4] : une seule passe, l'autre ne laisse rien."""
    barrier = threading.Barrier(2, timeout=BARRIER_TIMEOUT_SECONDS)
    _synchronize_connections(monkeypatch, barrier, [])
    slot = {"start": "2030-03-05T14:00", "end": "2030-03-05T14:30"}

    responses = _race(
        two_clients,
        ({"resource_ids": [1, 2, 3], **slot}, {"resource_ids": [3, 4], **slot}),
    )

    statuses = sorted(r.status_code for r in responses)
    assert statuses == [201, 409], [r.text for r in responses]
    winner = next(r for r in responses if r.status_code == 201)
    expected_links = len(winner.json()["resources"])
    assert _rows(db_path) == (1, expected_links)


def test_concurrent_requests_on_different_resources_both_succeed(
    two_clients: tuple[TestClient, TestClient],
    db_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    barrier = threading.Barrier(2, timeout=BARRIER_TIMEOUT_SECONDS)
    _synchronize_connections(monkeypatch, barrier, [])
    slot = {"start": "2030-03-06T09:00", "end": "2030-03-06T09:30"}

    responses = _race(
        two_clients, ({"resource_ids": [1], **slot}, {"resource_ids": [2], **slot})
    )

    assert [r.status_code for r in responses] == [201, 201]
    assert _rows(db_path) == (2, 2)
