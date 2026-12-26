"""Réservation de plusieurs créneaux consécutifs (session 18, retour 10).

Une réservation va d'un début à une fin alignés sur les demi-heures, le même
jour civil de Paris, entre 08 h 00 et 22 h 00 : de 30 minutes à 14 heures.
Elle reste une seule ligne ``booking``.

Toutes les dates sont fictives et l'horloge est injectée (``FIXED_NOW`` =
2030-01-15T09:00Z, soit 10 h 00 à Paris) : aucun test ne dépend de l'heure
réelle.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db import connect
from tests.conftest import MutableClock

URL = "/api/v1/bookings"
AVAILABILITY_URL = "/api/v1/availability"
DAY = "2030-01-20"
DAY_PERIOD = {"start": f"{DAY}T08:00", "end": f"{DAY}T22:00"}


def _post(client: TestClient, start: str, end: str, resource_ids: list[int] | None = None) -> Any:
    return client.post(
        URL, json={"resource_ids": resource_ids or [1], "start": start, "end": end}
    )


def _book(client: TestClient, start: str, end: str, resource_ids: list[int] | None = None) -> Any:
    response = _post(client, start, end, resource_ids)
    assert response.status_code == 201, response.text
    return response.json()


def _error(response: Any) -> dict[str, Any]:
    body = response.json()
    assert set(body) == {"erreur"}
    return body["erreur"]


def _counts(db_path: Path) -> tuple[int, int]:
    bookings, links = _rows(db_path)
    return len(bookings), len(links)


def _busy(client: TestClient, resource_id: int, params: dict[str, str] | None = None) -> list[Any]:
    response = client.get(AVAILABILITY_URL, params=params or DAY_PERIOD)
    assert response.status_code == 200, response.text
    by_id = {resource["id"]: resource for resource in response.json()["resources"]}
    return by_id[resource_id]["busy"]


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


# --- Critère 2 : de 30 minutes à 14 heures, bornes sur les demi-heures -------


@pytest.mark.parametrize(
    ("start", "end"),
    [
        pytest.param("08:00", "22:00", id="journee-entiere-14h"),
        pytest.param("10:00", "10:30", id="une-demi-heure"),
        pytest.param("10:30", "12:00", id="une-heure-et-demie"),
        pytest.param("21:00", "22:00", id="derniere-heure"),
        pytest.param("08:00", "08:30", id="premiere-demi-heure"),
    ],
)
def test_any_aligned_duration_within_the_day_is_accepted(
    member_client: TestClient, db_path: Path, start: str, end: str
) -> None:
    body = _book(member_client, f"{DAY}T{start}", f"{DAY}T{end}")
    assert body["start"] == f"{DAY}T{start}:00+01:00"
    assert body["end"] == f"{DAY}T{end}:00+01:00"
    assert _counts(db_path) == (1, 1)


def test_full_day_on_summer_time_is_accepted(member_client: TestClient) -> None:
    body = _book(member_client, "2030-06-03T08:00", "2030-06-03T22:00")
    assert body["start"] == "2030-06-03T08:00:00+02:00"
    assert body["end"] == "2030-06-03T22:00:00+02:00"


@pytest.mark.parametrize(
    ("start", "end", "code"),
    [
        pytest.param(f"{DAY}T10:15", f"{DAY}T12:15", "slot_not_aligned", id="debut-quart"),
        pytest.param(f"{DAY}T10:00", f"{DAY}T11:45", "slot_not_aligned", id="fin-quart"),
        pytest.param(f"{DAY}T10:00", f"{DAY}T12:00:30", "slot_not_aligned", id="fin-secondes"),
        pytest.param(f"{DAY}T07:30", f"{DAY}T10:00", "outside_opening_hours", id="avant-8h"),
        pytest.param(f"{DAY}T20:00", f"{DAY}T22:30", "outside_opening_hours", id="apres-22h"),
        pytest.param(f"{DAY}T07:30", f"{DAY}T22:00", "outside_opening_hours", id="14h30"),
        pytest.param(f"{DAY}T12:00", f"{DAY}T10:00", "invalid_interval", id="inverse"),
        pytest.param(f"{DAY}T12:00", f"{DAY}T12:00", "invalid_interval", id="vide"),
        # FIXED_NOW = 10:00 à Paris le 15 janvier : début passé, fin future.
        pytest.param("2030-01-15T09:00", "2030-01-15T11:00", "slot_in_past", id="commence"),
        pytest.param("2030-01-14T10:00", "2030-01-14T12:00", "slot_in_past", id="hier"),
    ],
)
def test_multi_slot_rules_apply(
    member_client: TestClient, db_path: Path, start: str, end: str, code: str
) -> None:
    response = _post(member_client, start, end)
    assert response.status_code == 400, response.text
    erreur = _error(response)
    assert erreur["code"] == code
    assert erreur["message"]
    assert _counts(db_path) == (0, 0)


def test_multi_slot_starting_now_is_accepted(member_client: TestClient) -> None:
    # FIXED_NOW = 10:00 à Paris : un début égal à l'instant courant est accepté.
    _book(member_client, "2030-01-15T10:00", "2030-01-15T12:00")


# --- Critère 3 : jours civils différents ------------------------------------


@pytest.mark.parametrize(
    ("start", "end"),
    [
        pytest.param(f"{DAY}T21:30", "2030-01-21T08:00", id="21h30-puis-8h-lendemain"),
        pytest.param(f"{DAY}T10:00", "2030-01-21T10:00", id="24h"),
        pytest.param(f"{DAY}T21:30", "2030-01-21T00:00", id="minuit"),
        # 22:00Z le 20 janvier = 23:00 à Paris ; 07:30Z le 21 = 08:30 à Paris.
        pytest.param(f"{DAY}T22:00Z", "2030-01-21T07:30Z", id="avec-decalage"),
    ],
)
def test_different_paris_days_is_invalid_duration(
    member_client: TestClient, db_path: Path, start: str, end: str
) -> None:
    response = _post(member_client, start, end)
    assert response.status_code == 400, response.text
    erreur = _error(response)
    assert erreur["code"] == "invalid_duration"
    assert erreur["message"] == (
        "Le début et la fin d'une réservation doivent tomber le même jour, heure de Paris."
    )
    assert _counts(db_path) == (0, 0)


def test_same_paris_day_with_utc_offsets_is_not_invalid_duration(
    member_client: TestClient,
) -> None:
    # 23:00Z le 19 janvier = 00:00 à Paris le 20 : jours UTC différents, même
    # jour de Paris ; refusé pour les heures d'ouverture, pas pour la durée.
    response = _post(member_client, "2030-01-19T23:00Z", "2030-01-20T09:00Z")
    assert _error(response)["code"] == "outside_opening_hours"
    # 07:00Z = 08:00 à Paris, 21:00Z = 22:00 à Paris : accepté.
    _book(member_client, "2030-01-20T07:00Z", "2030-01-20T21:00Z")


# --- Critère 4 : refus en entier -------------------------------------------


@pytest.mark.parametrize(
    "resource_ids", [pytest.param([1], id="seule"), pytest.param([1, 2], id="avec-libre")]
)
def test_one_taken_half_hour_refuses_the_whole_booking(
    member_client: TestClient,
    other_member_client: TestClient,
    db_path: Path,
    resource_ids: list[int],
) -> None:
    _book(other_member_client, f"{DAY}T11:00", f"{DAY}T11:30", [1])
    before = _rows(db_path)
    assert _counts(db_path) == (1, 1)

    response = _post(member_client, f"{DAY}T10:00", f"{DAY}T12:00", resource_ids)
    assert response.status_code == 409, response.text
    erreur = _error(response)
    assert erreur["code"] == "booking_conflict"
    assert erreur["details"] == {"resource_ids": [1]}
    assert _rows(db_path) == before

    # Rien n'a été pris : la ressource libre et les demi-heures libres de la
    # ressource prise restent réservables.
    _book(member_client, f"{DAY}T10:00", f"{DAY}T11:00", [1])
    _book(member_client, f"{DAY}T10:00", f"{DAY}T12:00", [2])


def test_long_booking_blocks_every_overlapping_request(
    member_client: TestClient, other_member_client: TestClient, db_path: Path
) -> None:
    _book(member_client, f"{DAY}T10:00", f"{DAY}T12:00", [1])
    for start, end in [("09:30", "10:30"), ("11:30", "12:30"), ("10:30", "11:00"), ("08:00", "22:00")]:
        response = _post(other_member_client, f"{DAY}T{start}", f"{DAY}T{end}", [1])
        assert response.status_code == 409, (start, end, response.text)
        assert _error(response)["code"] == "booking_conflict"
    # Les créneaux adjacents restent libres.
    _book(other_member_client, f"{DAY}T09:00", f"{DAY}T10:00", [1])
    _book(other_member_client, f"{DAY}T12:00", f"{DAY}T13:00", [1])
    assert _counts(db_path) == (3, 3)


# --- Critère 5 : annulation en une fois -------------------------------------


def test_long_booking_is_cancelled_at_once(member_client: TestClient, db_path: Path) -> None:
    booking = _book(member_client, f"{DAY}T10:00", f"{DAY}T12:00", [1, 4])
    assert len(_busy(member_client, 1)) == 1

    response = member_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "annulee"
    assert response.json()["start"] == f"{DAY}T10:00:00+01:00"
    assert response.json()["end"] == f"{DAY}T12:00:00+01:00"

    assert _busy(member_client, 1) == []
    assert _busy(member_client, 4) == []
    # Rien n'est supprimé : la ligne reste, à l'état annulee.
    bookings, links = _rows(db_path)
    assert bookings == [(booking["id"], f"{DAY}T09:00:00Z", f"{DAY}T11:00:00Z", "annulee")]
    assert len(links) == 2
    # Toutes les demi-heures sont libérées.
    _book(member_client, f"{DAY}T10:00", f"{DAY}T12:00", [1, 4])


@pytest.mark.parametrize(
    "delay", [timedelta(0), timedelta(minutes=1), timedelta(hours=1), timedelta(hours=3)]
)
def test_member_cannot_cancel_long_booking_once_started(
    member_client: TestClient, app_clock: MutableClock, db_path: Path, delay: timedelta
) -> None:
    # FIXED_NOW = 10:00 à Paris le 15 janvier ; réservation 10:00–12:00 du jour.
    booking = _book(member_client, "2030-01-15T10:00", "2030-01-15T12:00")
    app_clock.advance(delay)
    response = member_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 409, response.text
    assert _error(response)["code"] == "booking_started"
    assert _rows(db_path)[0][0][3] == "confirmee"


def test_member_cancels_long_booking_just_before_start(
    member_client: TestClient, app_clock: MutableClock
) -> None:
    booking = _book(member_client, "2030-01-15T10:30", "2030-01-15T12:00")
    app_clock.advance(timedelta(minutes=29, seconds=59))
    response = member_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "annulee"


def test_admin_cancels_started_long_booking(
    member_client: TestClient, admin_client: TestClient, app_clock: MutableClock
) -> None:
    booking = _book(member_client, "2030-01-15T10:00", "2030-01-15T12:00")
    app_clock.advance(timedelta(hours=1))
    response = admin_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "annulee"
    assert _busy(member_client, 1, {"start": "2030-01-15T08:00", "end": "2030-01-15T22:00"}) == []


# --- Critère 6 : un seul intervalle, une seule réservation ------------------


def test_long_booking_is_one_busy_interval_and_one_listed_booking(
    member_client: TestClient, admin_client: TestClient
) -> None:
    booking = _book(member_client, f"{DAY}T10:00", f"{DAY}T12:00", [1, 4])
    expected = [{"start": f"{DAY}T10:00:00+01:00", "end": f"{DAY}T12:00:00+01:00"}]
    assert _busy(member_client, 1) == expected
    assert _busy(member_client, 4) == expected
    # Une période qui ne couvre qu'une partie de la réservation la renvoie entière.
    partial = {"start": f"{DAY}T11:00", "end": f"{DAY}T11:30"}
    assert _busy(member_client, 1, partial) == expected

    for client in (member_client, admin_client):
        response = client.get(URL)
        assert response.status_code == 200, response.text
        items = response.json()["items"]
        assert [(item["id"], item["start"], item["end"]) for item in items] == [
            (booking["id"], f"{DAY}T10:00:00+01:00", f"{DAY}T12:00:00+01:00")
        ]
        assert [resource["id"] for resource in items[0]["resources"]] == [4, 1]
