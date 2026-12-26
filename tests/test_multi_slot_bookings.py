"""Réservation de plusieurs créneaux consécutifs (session 18, retour 10).

Une réservation va d'un début à une fin alignés sur les demi-heures, le même
jour civil de Paris, entre 08 h 00 et 22 h 00 : de 30 minutes à 14 heures.
Elle reste une seule ligne ``booking``.

Toutes les dates sont fictives et l'horloge est injectée (``FIXED_NOW`` =
2030-01-15T09:00Z, soit 10 h 00 à Paris) : aucun test ne dépend de l'heure
réelle.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.db import connect

URL = "/api/v1/bookings"


def _rows(db_path: Path) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    connection = connect(db_path)
    try:
        bookings = [
            tuple(row)
            for row in connection.execute(
                "SELECT id, start_utc, end_utc, status FROM booking ORDER BY id"
            )
        ]
        links = [
            tuple(row)
            for row in connection.execute(
                "SELECT booking_id, resource_id FROM booking_resource "
                "ORDER BY booking_id, resource_id"
            )
        ]
    finally:
        connection.close()
    return bookings, links


# --- Critère 1 : le retour 10 reproduit -------------------------------------


def test_two_hour_booking_is_one_booking_row(member_client: TestClient, db_path: Path) -> None:
    response = member_client.post(
        URL,
        json={"resource_ids": [1, 4], "start": "2030-01-20T10:00", "end": "2030-01-20T12:00"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["start"] == "2030-01-20T10:00:00+01:00"
    assert body["end"] == "2030-01-20T12:00:00+01:00"

    bookings, links = _rows(db_path)
    assert bookings == [
        (body["id"], "2030-01-20T09:00:00Z", "2030-01-20T11:00:00Z", "confirmee")
    ]
    assert links == [(body["id"], 1), (body["id"], 4)]
