"""API de disponibilité (session 05) : GET /api/v1/availability.

Les réservations sont insérées directement en base (la création par l'API
arrive en session 07). L'horloge de l'application est fixée par
``app_clock`` (conftest) : aucun test ne dépend de l'heure réelle.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db import connect, transaction
from tests.conftest import MutableClock, login_client

URL = "/api/v1/availability"
JUNE_DAY = {"start": "2030-06-03T08:00", "end": "2030-06-03T22:00"}
SECRET_NOTE = "Note privée fictive à ne jamais divulguer"

# Catalogue de démonstration (app/db/seed.py), identifiants 1 à 6.
SALLES = {1, 2, 3}
EQUIPEMENTS = {4, 5, 6}


@pytest.fixture
def db_conn(member_client: TestClient, db_path: Path) -> Iterator[sqlite3.Connection]:
    """Connexion à la base de l'application, une fois celle-ci initialisée."""
    connection = connect(db_path)
    try:
        yield connection
    finally:
        connection.close()


def user_id(connection: sqlite3.Connection, login: str) -> int:
    return connection.execute("SELECT id FROM user WHERE login = ?", (login,)).fetchone()[0]


def add_booking(
    connection: sqlite3.Connection,
    resource_ids: list[int],
    start_utc: str,
    end_utc: str,
    *,
    login: str = "membre2",
    status: str = "confirmee",
    note: str | None = SECRET_NOTE,
) -> int:
    """Insère une réservation et ses liaisons (instants UTC ``…Z``)."""
    author = user_id(connection, login)
    cancelled = status == "annulee"
    with transaction(connection):
        cursor = connection.execute(
            "INSERT INTO booking (user_id, start_utc, end_utc, status, note, created_at, "
            "updated_at, cancelled_at, cancelled_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                author,
                start_utc,
                end_utc,
                status,
                note,
                "2030-01-01T00:00:00Z",
                "2030-01-01T00:00:00Z",
                "2030-01-02T00:00:00Z" if cancelled else None,
                author if cancelled else None,
            ),
        )
        booking_id = cursor.lastrowid
        for resource_id in resource_ids:
            connection.execute(
                "INSERT INTO booking_resource (booking_id, resource_id) VALUES (?, ?)",
                (booking_id, resource_id),
            )
    return int(booking_id)


def archive(connection: sqlite3.Connection, resource_id: int) -> None:
    with transaction(connection):
        connection.execute(
            "UPDATE resource SET status = 'archivee', archived_at = ? WHERE id = ?",
            ("2030-01-01T00:00:00Z", resource_id),
        )


def resources_by_id(body: dict[str, Any]) -> dict[int, dict[str, Any]]:
    return {resource["id"]: resource for resource in body["resources"]}


def all_keys(value: Any) -> set[str]:
    """Toutes les clés de dictionnaire, à toute profondeur."""
    keys: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            keys.add(key)
            keys |= all_keys(item)
    elif isinstance(value, list):
        for item in value:
            keys |= all_keys(item)
    return keys


def assert_error(response: Any, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.json()["erreur"]["code"] == code
    assert response.json()["erreur"]["message"]


# --- Accès ------------------------------------------------------------------


def test_anonymous_gets_401(anonymous_client: TestClient) -> None:
    assert_error(anonymous_client.get(URL, params=JUNE_DAY), 401, "not_authenticated")


def test_anonymous_gets_401_even_with_invalid_parameters(anonymous_client: TestClient) -> None:
    assert_error(anonymous_client.get(URL), 401, "not_authenticated")
    assert_error(
        anonymous_client.get(URL, params={"start": "x", "end": "y", "type": "z"}),
        401,
        "not_authenticated",
    )


def test_admin_can_read_availability(admin_client: TestClient) -> None:
    response = admin_client.get(URL, params=JUNE_DAY)
    assert response.status_code == 200
    assert set(resources_by_id(response.json())) == SALLES | EQUIPEMENTS


# --- Contenu ----------------------------------------------------------------


def test_member_sees_every_active_resource_with_empty_busy(member_client: TestClient) -> None:
    response = member_client.get(URL, params=JUNE_DAY)
    assert response.status_code == 200
    body = response.json()
    assert body["start"] == "2030-06-03T08:00:00+02:00"
    assert body["end"] == "2030-06-03T22:00:00+02:00"
    assert [r["id"] for r in body["resources"]] == [6, 4, 5, 1, 2, 3]  # type, nom, id (comme /resources)
    for resource in body["resources"]:
        assert set(resource) == {"id", "name", "type", "busy"}
        assert resource["type"] in {"salle", "equipement"}
        assert resource["name"]
        assert resource["busy"] == []


def test_busy_intervals_come_from_confirmed_bookings_only(
    member_client: TestClient, db_conn: sqlite3.Connection
) -> None:
    add_booking(db_conn, [1, 4], "2030-06-03T08:00:00Z", "2030-06-03T08:30:00Z")
    add_booking(db_conn, [1], "2030-06-03T12:00:00Z", "2030-06-03T12:30:00Z", status="annulee")
    add_booking(db_conn, [2], "2030-06-03T09:30:00Z", "2030-06-03T10:00:00Z", login="membre1")

    body = member_client.get(URL, params=JUNE_DAY).json()
    resources = resources_by_id(body)
    expected = [{"start": "2030-06-03T10:00:00+02:00", "end": "2030-06-03T10:30:00+02:00"}]
    assert resources[1]["busy"] == expected
    assert resources[4]["busy"] == expected
    assert resources[2]["busy"] == [
        {"start": "2030-06-03T11:30:00+02:00", "end": "2030-06-03T12:00:00+02:00"}
    ]
    assert resources[3]["busy"] == []
    assert resources[5]["busy"] == []


def test_busy_intervals_are_sorted_by_start(
    member_client: TestClient, db_conn: sqlite3.Connection
) -> None:
    add_booking(db_conn, [1], "2030-06-03T15:00:00Z", "2030-06-03T15:30:00Z")
    add_booking(db_conn, [1], "2030-06-03T07:00:00Z", "2030-06-03T07:30:00Z")
    busy = resources_by_id(member_client.get(URL, params=JUNE_DAY).json())[1]["busy"]
    assert [interval["start"] for interval in busy] == [
        "2030-06-03T09:00:00+02:00",
        "2030-06-03T17:00:00+02:00",
    ]


def test_archived_resources_are_not_listed(
    member_client: TestClient, db_conn: sqlite3.Connection
) -> None:
    add_booking(db_conn, [3], "2030-06-03T08:00:00Z", "2030-06-03T08:30:00Z")
    archive(db_conn, 3)
    body = member_client.get(URL, params=JUNE_DAY).json()
    assert set(resources_by_id(body)) == {1, 2, 4, 5, 6}


def test_response_never_reveals_who_booked_or_the_note(
    member_client: TestClient, db_conn: sqlite3.Connection
) -> None:
    add_booking(db_conn, [1, 2, 4], "2030-06-03T08:00:00Z", "2030-06-03T08:30:00Z")
    add_booking(db_conn, [5], "2030-06-03T10:00:00Z", "2030-06-03T10:30:00Z", login="admin")
    response = member_client.get(URL, params=JUNE_DAY)
    assert response.status_code == 200
    body = response.json()
    assert any(resource["busy"] for resource in body["resources"])

    keys = all_keys(body)
    for forbidden in ("user", "user_id", "display_name", "login", "note"):
        assert forbidden not in keys
    # Clés autorisées, à toute profondeur.
    assert keys <= {"start", "end", "now", "resources", "id", "name", "type", "busy"}
    text = response.text
    assert SECRET_NOTE not in text
    for login, display_name in db_conn.execute("SELECT login, display_name FROM user"):
        assert login not in text
        assert display_name not in text


# --- Filtres ----------------------------------------------------------------


def test_type_filter_salle(member_client: TestClient) -> None:
    body = member_client.get(URL, params={**JUNE_DAY, "type": "salle"}).json()
    assert set(resources_by_id(body)) == SALLES
    assert {r["type"] for r in body["resources"]} == {"salle"}


def test_type_filter_equipement(member_client: TestClient) -> None:
    body = member_client.get(URL, params={**JUNE_DAY, "type": "equipement"}).json()
    assert set(resources_by_id(body)) == EQUIPEMENTS
    assert {r["type"] for r in body["resources"]} == {"equipement"}


def test_invalid_type_is_400(member_client: TestClient) -> None:
    assert_error(member_client.get(URL, params={**JUNE_DAY, "type": "autre"}), 400, "invalid_request")


def test_resource_ids_filter(member_client: TestClient, db_conn: sqlite3.Connection) -> None:
    add_booking(db_conn, [2], "2030-06-03T08:00:00Z", "2030-06-03T08:30:00Z")
    add_booking(db_conn, [3], "2030-06-03T08:00:00Z", "2030-06-03T08:30:00Z")
    body = member_client.get(URL, params={**JUNE_DAY, "resource_ids": "1,2"}).json()
    resources = resources_by_id(body)
    assert set(resources) == {1, 2}
    assert len(resources[2]["busy"]) == 1


def test_resource_ids_tolerates_spaces_and_duplicates(member_client: TestClient) -> None:
    body = member_client.get(URL, params={**JUNE_DAY, "resource_ids": " 4 ,4,1"}).json()
    assert [r["id"] for r in body["resources"]] == [4, 1]


def test_type_and_resource_ids_are_combined(member_client: TestClient) -> None:
    body = member_client.get(
        URL, params={**JUNE_DAY, "resource_ids": "1,4", "type": "equipement"}
    ).json()
    assert set(resources_by_id(body)) == {4}


@pytest.mark.parametrize("resource_ids", ["999", "1,999", str(2**63), "9" * 40])
def test_unknown_resource_id_is_404(member_client: TestClient, resource_ids: str) -> None:
    response = member_client.get(URL, params={**JUNE_DAY, "resource_ids": resource_ids})
    assert_error(response, 404, "resource_not_found")


def test_archived_resource_id_is_404(
    member_client: TestClient, db_conn: sqlite3.Connection
) -> None:
    archive(db_conn, 2)
    response = member_client.get(URL, params={**JUNE_DAY, "resource_ids": "1,2"})
    assert_error(response, 404, "resource_not_found")


@pytest.mark.parametrize("resource_ids", ["", "a", "1,,2", "1;2", "-1", "1.5", "١", "1,"])
def test_malformed_resource_ids_is_400(member_client: TestClient, resource_ids: str) -> None:
    response = member_client.get(URL, params={**JUNE_DAY, "resource_ids": resource_ids})
    assert_error(response, 400, "invalid_request")
    assert response.json()["erreur"]["details"][0]["location"] == "query.resource_ids"


def test_unknown_parameter_is_400(member_client: TestClient) -> None:
    response = member_client.get(URL, params={**JUNE_DAY, "user_id": "1"})
    assert_error(response, 400, "invalid_request")
    assert response.json()["erreur"]["details"] == [
        {"location": "query.user_id", "type": "extra_forbidden"}
    ]


# --- Période ----------------------------------------------------------------


@pytest.mark.parametrize("missing", ["start", "end"])
def test_missing_bound_is_400(member_client: TestClient, missing: str) -> None:
    params = {key: value for key, value in JUNE_DAY.items() if key != missing}
    assert_error(member_client.get(URL, params=params), 400, "invalid_request")


def test_inverted_period_is_400(member_client: TestClient) -> None:
    response = member_client.get(
        URL, params={"start": "2030-06-03T14:00", "end": "2030-06-03T12:00"}
    )
    assert_error(response, 400, "invalid_interval")


def test_empty_period_is_400(member_client: TestClient) -> None:
    response = member_client.get(
        URL, params={"start": "2030-06-03T12:00", "end": "2030-06-03T12:00"}
    )
    assert_error(response, 400, "invalid_interval")


def test_period_longer_than_31_days_is_400(member_client: TestClient) -> None:
    response = member_client.get(
        URL, params={"start": "2030-06-03T08:00", "end": "2030-07-10T08:00"}
    )
    assert_error(response, 400, "period_too_long")


def test_period_of_31_days_is_accepted(member_client: TestClient) -> None:
    response = member_client.get(
        URL, params={"start": "2030-06-01T00:00", "end": "2030-07-02T00:00"}
    )
    assert response.status_code == 200


@pytest.mark.parametrize("bound", ["start", "end"])
@pytest.mark.parametrize("value", ["demain", "2030-06-03", "2030-03-31T02:30"])
def test_invalid_datetime_is_400(member_client: TestClient, bound: str, value: str) -> None:
    response = member_client.get(URL, params={**JUNE_DAY, bound: value})
    assert_error(response, 400, "invalid_datetime")
    assert response.json()["erreur"]["details"] == [
        {"location": f"query.{bound}", "type": "invalid_datetime"}
    ]
    assert value not in response.text


def test_period_with_explicit_offset(member_client: TestClient) -> None:
    body = member_client.get(
        URL, params={"start": "2030-06-03T06:00:00Z", "end": "2030-06-03T20:00:00+00:00"}
    ).json()
    assert body["start"] == "2030-06-03T08:00:00+02:00"
    assert body["end"] == "2030-06-03T22:00:00+02:00"


def test_past_period_is_readable(member_client: TestClient, db_conn: sqlite3.Connection) -> None:
    # L'horloge injectée est en 2030 : une période de 2029 reste consultable.
    add_booking(db_conn, [1], "2029-06-03T08:00:00Z", "2029-06-03T08:30:00Z")
    body = member_client.get(
        URL, params={"start": "2029-06-03T08:00", "end": "2029-06-03T22:00"}
    ).json()
    assert len(resources_by_id(body)[1]["busy"]) == 1


# --- Fuseau et bornes semi-ouvertes ------------------------------------------


def test_instants_use_paris_offset_in_winter_and_summer(
    member_client: TestClient, db_conn: sqlite3.Connection
) -> None:
    add_booking(db_conn, [1], "2030-01-15T09:00:00Z", "2030-01-15T09:30:00Z")
    add_booking(db_conn, [1], "2030-03-31T08:00:00Z", "2030-03-31T08:30:00Z")

    winter = member_client.get(
        URL, params={"start": "2030-01-15T08:00", "end": "2030-01-15T22:00", "resource_ids": "1"}
    ).json()
    assert winter["start"] == "2030-01-15T08:00:00+01:00"
    assert winter["resources"][0]["busy"] == [
        {"start": "2030-01-15T10:00:00+01:00", "end": "2030-01-15T10:30:00+01:00"}
    ]

    # Période à cheval sur le passage à l'heure d'été (nuit du 30 au 31 mars).
    dst = member_client.get(
        URL, params={"start": "2030-03-30T12:00", "end": "2030-03-31T12:00", "resource_ids": "1"}
    ).json()
    assert dst["start"] == "2030-03-30T12:00:00+01:00"
    assert dst["end"] == "2030-03-31T12:00:00+02:00"
    assert dst["resources"][0]["busy"] == [
        {"start": "2030-03-31T10:00:00+02:00", "end": "2030-03-31T10:30:00+02:00"}
    ]


def test_booking_ending_at_period_start_is_not_busy(
    member_client: TestClient, db_conn: sqlite3.Connection
) -> None:
    # [11:30, 12:00) heure de Paris, en juin : [09:30Z, 10:00Z).
    add_booking(db_conn, [1], "2030-06-03T09:30:00Z", "2030-06-03T10:00:00Z")
    body = member_client.get(
        URL, params={"start": "2030-06-03T12:00", "end": "2030-06-03T14:00"}
    ).json()
    assert resources_by_id(body)[1]["busy"] == []


def test_booking_starting_at_period_end_is_not_busy(
    member_client: TestClient, db_conn: sqlite3.Connection
) -> None:
    # [14:00, 14:30) heure de Paris.
    add_booking(db_conn, [1], "2030-06-03T12:00:00Z", "2030-06-03T12:30:00Z")
    body = member_client.get(
        URL, params={"start": "2030-06-03T12:00", "end": "2030-06-03T14:00"}
    ).json()
    assert resources_by_id(body)[1]["busy"] == []


def test_booking_overlapping_period_bound_is_returned_whole(
    member_client: TestClient, db_conn: sqlite3.Connection
) -> None:
    # [11:30, 12:00) heure de Paris, période [11:45, 14:00) : chevauchement.
    add_booking(db_conn, [1], "2030-06-03T09:30:00Z", "2030-06-03T10:00:00Z")
    body = member_client.get(
        URL, params={"start": "2030-06-03T11:45", "end": "2030-06-03T14:00"}
    ).json()
    assert resources_by_id(body)[1]["busy"] == [
        {"start": "2030-06-03T11:30:00+02:00", "end": "2030-06-03T12:00:00+02:00"}
    ]


def test_bookings_outside_period_are_ignored(
    member_client: TestClient, db_conn: sqlite3.Connection
) -> None:
    add_booking(db_conn, [1], "2030-06-02T08:00:00Z", "2030-06-02T08:30:00Z")
    add_booking(db_conn, [1], "2030-06-04T08:00:00Z", "2030-06-04T08:30:00Z")
    body = member_client.get(URL, params=JUNE_DAY).json()
    assert resources_by_id(body)[1]["busy"] == []


# --- Session 16 : heure de référence du serveur (retour 4) ---------------------

# 2030-06-03 10 h 15 heure de Paris (heure d'été), soit 08 h 15 UTC.
JUNE_NOW = datetime(2030, 6, 3, 8, 15, tzinfo=UTC)


def member_at(
    anonymous_client: TestClient, app_clock: MutableClock, moment: datetime
) -> TestClient:
    """Règle l'horloge injectée sur ``moment`` puis connecte ``membre1``.

    La connexion suit le réglage : une session ouverte à ``FIXED_NOW``
    aurait expiré (8 heures sans activité) à une date ultérieure.
    """
    app_clock.now = moment
    return login_client(anonymous_client, "membre1")


def test_response_gives_server_now_in_paris_time(
    anonymous_client: TestClient, app_clock: MutableClock
) -> None:
    client = member_at(anonymous_client, app_clock, JUNE_NOW)
    response = client.get(URL, params=JUNE_DAY)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["now"] == "2030-06-03T10:15:00+02:00"
    assert set(body) == {"start", "end", "now", "resources"}
    assert body["resources"]
    for resource in body["resources"]:
        assert set(resource) == {"id", "name", "type", "busy"}


def test_now_follows_injected_clock_to_the_second_in_winter(
    anonymous_client: TestClient, app_clock: MutableClock
) -> None:
    moment = datetime(2030, 1, 15, 9, 0, 42, 999_000, tzinfo=UTC)
    client = member_at(anonymous_client, app_clock, moment)
    body = client.get(URL, params={"start": "2030-01-15T08:00", "end": "2030-01-15T22:00"}).json()
    assert body["now"] == "2030-01-15T10:00:42+01:00"


def test_now_is_given_even_for_a_past_or_future_period(
    anonymous_client: TestClient, app_clock: MutableClock
) -> None:
    client = member_at(anonymous_client, app_clock, JUNE_NOW)
    for day in ("2030-05-01", "2030-07-01"):
        body = client.get(URL, params={"start": f"{day}T08:00", "end": f"{day}T22:00"}).json()
        assert body["now"] == "2030-06-03T10:15:00+02:00"


def test_slot_starting_exactly_now_is_bookable(
    anonymous_client: TestClient, app_clock: MutableClock
) -> None:
    # Horloge à 10 h 00 heure de Paris : le créneau de 10 h 00 n'est pas passé.
    client = member_at(anonymous_client, app_clock, datetime(2030, 6, 3, 8, 0, tzinfo=UTC))
    availability = client.get(URL, params=JUNE_DAY).json()
    assert availability["now"] == "2030-06-03T10:00:00+02:00"
    response = client.post(
        "/api/v1/bookings",
        json={"resource_ids": [1], "start": "2030-06-03T10:00", "end": "2030-06-03T10:30"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["start"] == "2030-06-03T10:00:00+02:00"
    # Le créneau précédent, commencé avant 10 h 00, est refusé.
    earlier = client.post(
        "/api/v1/bookings",
        json={"resource_ids": [2], "start": "2030-06-03T09:30", "end": "2030-06-03T10:00"},
    )
    assert earlier.status_code == 400
    assert earlier.json()["erreur"]["code"] == "slot_in_past"
