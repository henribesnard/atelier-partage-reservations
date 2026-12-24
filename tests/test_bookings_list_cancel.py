"""Consultation et annulation des réservations (session 08).

``GET /api/v1/bookings`` et ``POST /api/v1/bookings/{id}/cancel``.

Toutes les dates sont fictives et l'horloge est injectée (``FIXED_NOW`` =
2030-01-15T09:00Z, soit 10 h 00 à Paris) : aucun test ne dépend de l'heure
réelle.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db import connect
from tests.conftest import FIXED_NOW, MutableClock

URL = "/api/v1/bookings"

SECRET_NOTE = "Note fictive confidentielle 9d2e-omega"

MEMBER_KEYS = {"id", "start", "end", "status", "note", "resources", "created_at", "cancelled_at"}
ADMIN_KEYS = MEMBER_KEYS | {"user", "cancelled_by"}


# --- Outils ---------------------------------------------------------------


def _book(client: TestClient, start: str, end: str, resource_ids: list[int] | None = None,
          note: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"resource_ids": resource_ids or [1], "start": start, "end": end}
    if note is not None:
        body["note"] = note
    response = client.post(URL, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _user_id(db_path: Path, login: str) -> int:
    connection = connect(db_path)
    try:
        return connection.execute("SELECT id FROM user WHERE login = ?", (login,)).fetchone()[0]
    finally:
        connection.close()


def _insert_bookings(db_path: Path, login: str, count: int, resource_id: int = 1) -> list[int]:
    """Insère ``count`` réservations confirmées fictives, une par jour à 09:00Z."""
    user_id = _user_id(db_path, login)
    ids: list[int] = []
    connection = connect(db_path)
    try:
        for index in range(count):
            day = FIXED_NOW + timedelta(days=index + 1)
            start = day.strftime("%Y-%m-%dT09:00:00Z")
            end = day.strftime("%Y-%m-%dT09:30:00Z")
            cursor = connection.execute(
                "INSERT INTO booking (user_id, start_utc, end_utc, status, note, created_at, "
                "updated_at) VALUES (?, ?, ?, 'confirmee', NULL, ?, ?)",
                (user_id, start, end, "2030-01-15T09:00:00Z", "2030-01-15T09:00:00Z"),
            )
            ids.append(int(cursor.lastrowid))
            connection.execute(
                "INSERT INTO booking_resource (booking_id, resource_id) VALUES (?, ?)",
                (cursor.lastrowid, resource_id),
            )
    finally:
        connection.close()
    return ids


def _booking_row(db_path: Path, booking_id: int) -> Any:
    connection = connect(db_path)
    try:
        return connection.execute("SELECT * FROM booking WHERE id = ?", (booking_id,)).fetchone()
    finally:
        connection.close()


def _counts(db_path: Path) -> tuple[int, int]:
    connection = connect(db_path)
    try:
        return (
            connection.execute("SELECT COUNT(*) FROM booking").fetchone()[0],
            connection.execute("SELECT COUNT(*) FROM booking_resource").fetchone()[0],
        )
    finally:
        connection.close()


def _archive(db_path: Path, resource_id: int) -> None:
    connection = connect(db_path)
    try:
        connection.execute(
            "UPDATE resource SET status = 'archivee', archived_at = '2030-01-16T00:00:00Z' "
            "WHERE id = ?",
            (resource_id,),
        )
    finally:
        connection.close()


def _error(response: Any) -> dict[str, Any]:
    body = response.json()
    assert set(body) == {"erreur"}
    return body["erreur"]


def _ids(response: Any) -> list[int]:
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()["items"]]


# --- Critère 1 : cloisonnement et champs ------------------------------------


def test_member_sees_only_own_bookings(
    member_client: TestClient, other_member_client: TestClient
) -> None:
    mine = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30", [1, 4], SECRET_NOTE)
    theirs = _book(other_member_client, "2030-01-20T11:00", "2030-01-20T11:30", [2])

    response = member_client.get(URL)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 1
    [item] = body["items"]
    assert set(item) == MEMBER_KEYS
    assert item["id"] == mine["id"]
    assert item["start"] == "2030-01-20T10:00:00+01:00"
    assert item["end"] == "2030-01-20T10:30:00+01:00"
    assert item["status"] == "confirmee"
    assert item["note"] == SECRET_NOTE
    assert item["resources"] == mine["resources"]
    assert item["created_at"] == "2030-01-15T10:00:00+01:00"
    assert item["cancelled_at"] is None
    assert "user" not in item

    # L'autre membre ne voit que la sienne, jamais la note du premier.
    other = other_member_client.get(URL)
    assert _ids(other) == [theirs["id"]]
    assert SECRET_NOTE not in other.text


def test_admin_sees_all_bookings_with_user(
    member_client: TestClient, other_member_client: TestClient, admin_client: TestClient,
    db_path: Path,
) -> None:
    first = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30")
    second = _book(other_member_client, "2030-01-20T11:00", "2030-01-20T11:30")

    response = admin_client.get(URL)
    assert _ids(response) == [first["id"], second["id"]]
    items = response.json()["items"]
    assert all(set(item) == ADMIN_KEYS for item in items)
    assert items[0]["user"] == {"id": _user_id(db_path, "membre1"), "display_name": "Camille Démo"}
    assert items[1]["user"] == {
        "id": _user_id(db_path, "membre2"),
        "display_name": "Dominique Démo",
    }
    assert items[0]["cancelled_by"] is None


def test_empty_list(member_client: TestClient) -> None:
    response = member_client.get(URL)
    assert response.status_code == 200
    assert response.json() == {"items": [], "page": 1, "page_size": 100, "total": 0}


def test_list_requires_session(anonymous_client: TestClient) -> None:
    response = anonymous_client.get(URL)
    assert response.status_code == 401
    assert _error(response)["code"] == "not_authenticated"
    # Un paramètre invalide ne masque pas le 401.
    assert anonymous_client.get(URL, params={"status": "inconnu"}).status_code == 401


# --- Critère 2 : filtres ----------------------------------------------------


def test_filters_restrict_the_list(member_client: TestClient) -> None:
    a = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30", [1])
    b = _book(member_client, "2030-01-21T10:00", "2030-01-21T10:30", [2, 4])
    c = _book(member_client, "2030-02-25T10:00", "2030-02-25T10:30", [4])
    assert member_client.post(f"{URL}/{c['id']}/cancel").status_code == 200

    assert _ids(member_client.get(URL, params={"resource_id": 4})) == [b["id"], c["id"]]
    assert _ids(member_client.get(URL, params={"resource_id": 3})) == []
    assert _ids(member_client.get(URL, params={"status": "confirmee"})) == [a["id"], b["id"]]
    assert _ids(member_client.get(URL, params={"status": "annulee"})) == [c["id"]]
    period = {"start": "2030-01-20T00:00", "end": "2030-01-21T00:00"}
    assert _ids(member_client.get(URL, params=period)) == [a["id"]]
    combined = {"start": "2030-01-20T00:00", "end": "2030-02-20T00:00", "resource_id": 2}
    assert _ids(member_client.get(URL, params=combined)) == [b["id"]]
    both = {"resource_id": 4, "status": "annulee"}
    assert _ids(member_client.get(URL, params=both)) == [c["id"]]


def test_period_bounds_are_half_open(member_client: TestClient) -> None:
    booking = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30")
    # La période [10:30, 12:00) ne contient pas [10:00, 10:30).
    after = {"start": "2030-01-20T10:30", "end": "2030-01-20T12:00"}
    assert _ids(member_client.get(URL, params=after)) == []
    before = {"start": "2030-01-20T08:00", "end": "2030-01-20T10:00"}
    assert _ids(member_client.get(URL, params=before)) == []
    overlap = {"start": "2030-01-20T10:15", "end": "2030-01-20T12:00"}
    assert _ids(member_client.get(URL, params=overlap)) == [booking["id"]]


def test_period_of_31_days_is_accepted(member_client: TestClient) -> None:
    response = member_client.get(URL, params={"start": "2030-01-01T00:00", "end": "2030-02-01T00:00"})
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("params", "code"),
    [
        ({"status": "inconnu"}, "invalid_request"),
        ({"status": "CONFIRMEE"}, "invalid_request"),
        ({"resource_id": "abc"}, "invalid_request"),
        ({"resource_id": "0"}, "invalid_request"),
        ({"resource_id": "-3"}, "invalid_request"),
        ({"resource_id": "1.5"}, "invalid_request"),
        ({"start": "2030-01-20T00:00"}, "invalid_request"),
        ({"end": "2030-01-20T00:00"}, "invalid_request"),
        ({"start": "pas-une-date", "end": "2030-01-20T00:00"}, "invalid_datetime"),
        ({"start": "2030-01-20T00:00", "end": "2030-01-20T00:00"}, "invalid_interval"),
        ({"start": "2030-01-01T00:00", "end": "2030-02-01T00:01"}, "period_too_long"),
        ({"page": "0"}, "invalid_request"),
        ({"page": "abc"}, "invalid_request"),
        ({"page": str(2**63)}, "invalid_request"),
        ({"user_id": "2"}, "invalid_request"),
    ],
)
def test_invalid_filters_return_400(
    member_client: TestClient, params: dict[str, str], code: str
) -> None:
    response = member_client.get(URL, params=params)
    assert response.status_code == 400, response.text
    assert _error(response)["code"] == code


def test_unknown_resource_filter_returns_404(member_client: TestClient) -> None:
    for value in ("999", str(2**63)):
        response = member_client.get(URL, params={"resource_id": value})
        assert response.status_code == 404
        assert _error(response)["code"] == "resource_not_found"


# --- Critère 3 : pagination -------------------------------------------------


def test_pagination_by_100(member_client: TestClient, db_path: Path) -> None:
    ids = _insert_bookings(db_path, "membre1", 101)

    first = member_client.get(URL)
    assert first.status_code == 200
    body = first.json()
    assert (body["page"], body["page_size"], body["total"]) == (1, 100, 101)
    assert [item["id"] for item in body["items"]] == ids[:100]

    second = member_client.get(URL, params={"page": 2}).json()
    assert (second["page"], second["page_size"], second["total"]) == (2, 100, 101)
    assert [item["id"] for item in second["items"]] == ids[100:]

    third = member_client.get(URL, params={"page": 3}).json()
    assert third["items"] == [] and third["total"] == 101


def test_sorted_by_start_then_id(member_client: TestClient, other_member_client: TestClient,
                                 admin_client: TestClient) -> None:
    late = _book(member_client, "2030-01-21T10:00", "2030-01-21T10:30", [1])
    early = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30", [1])
    # Même début, identifiants croissants.
    same_1 = _book(member_client, "2030-01-20T12:00", "2030-01-20T12:30", [1])
    same_2 = _book(other_member_client, "2030-01-20T12:00", "2030-01-20T12:30", [2])
    assert _ids(admin_client.get(URL)) == [early["id"], same_1["id"], same_2["id"], late["id"]]


# --- Critère 4 : ressource archivée (AC-10) ---------------------------------


def test_admin_lists_bookings_of_archived_resource(
    member_client: TestClient, admin_client: TestClient, db_path: Path
) -> None:
    booking = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30", [3])
    _book(member_client, "2030-01-20T11:00", "2030-01-20T11:30", [1])
    _archive(db_path, 3)

    response = admin_client.get(URL, params={"resource_id": 3})
    assert _ids(response) == [booking["id"]]
    assert response.json()["items"][0]["resources"][0]["id"] == 3
    # L'auteur garde aussi son historique.
    assert _ids(member_client.get(URL, params={"resource_id": 3})) == [booking["id"]]


# --- Critère 5 : annulation par l'auteur ------------------------------------


def test_author_cancels_before_start(member_client: TestClient, db_path: Path) -> None:
    booking = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30", note=SECRET_NOTE)
    response = member_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == MEMBER_KEYS
    assert body["id"] == booking["id"]
    assert body["status"] == "annulee"
    assert body["cancelled_at"] == "2030-01-15T10:00:00+01:00"

    row = _booking_row(db_path, booking["id"])
    assert row["status"] == "annulee"
    assert row["cancelled_at"] == "2030-01-15T09:00:00Z"
    assert row["updated_at"] == "2030-01-15T09:00:00Z"
    assert row["cancelled_by"] == _user_id(db_path, "membre1")


def test_second_cancel_returns_booking_not_confirmed(member_client: TestClient) -> None:
    booking = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30")
    assert member_client.post(f"{URL}/{booking['id']}/cancel").status_code == 200
    response = member_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 409
    assert _error(response)["code"] == "booking_not_confirmed"


@pytest.mark.parametrize("delay", [timedelta(minutes=30), timedelta(minutes=45), timedelta(hours=1)])
def test_author_cannot_cancel_once_started(
    member_client: TestClient, app_clock: MutableClock, db_path: Path, delay: timedelta
) -> None:
    # Créneau 10:30-11:00 à Paris ; l'horloge part de 10:00.
    booking = _book(member_client, "2030-01-15T10:30", "2030-01-15T11:00")
    app_clock.advance(delay)
    response = member_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 409
    assert _error(response)["code"] == "booking_started"
    assert _booking_row(db_path, booking["id"])["status"] == "confirmee"


def test_author_can_cancel_just_before_start(
    member_client: TestClient, app_clock: MutableClock
) -> None:
    booking = _book(member_client, "2030-01-15T10:30", "2030-01-15T11:00")
    app_clock.advance(timedelta(minutes=29, seconds=59))
    assert member_client.post(f"{URL}/{booking['id']}/cancel").status_code == 200


# --- Critère 6 : réservation d'autrui ou inconnue ---------------------------


def test_member_cannot_cancel_other_member_booking(
    member_client: TestClient, other_member_client: TestClient, db_path: Path
) -> None:
    booking = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30", note=SECRET_NOTE)
    response = other_member_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 404
    error = _error(response)
    assert error["code"] == "booking_not_found"
    assert SECRET_NOTE not in response.text
    assert _booking_row(db_path, booking["id"])["status"] == "confirmee"

    # Même réponse qu'une réservation annulée d'autrui : l'état n'est pas révélé.
    assert member_client.post(f"{URL}/{booking['id']}/cancel").status_code == 200
    again = other_member_client.post(f"{URL}/{booking['id']}/cancel")
    assert again.status_code == 404
    assert _error(again)["code"] == "booking_not_found"


@pytest.mark.parametrize("booking_id", ["999", "0", "-1", str(2**63)])
def test_unknown_booking_returns_404(member_client: TestClient, booking_id: str) -> None:
    response = member_client.post(f"{URL}/{booking_id}/cancel")
    assert response.status_code == 404
    assert _error(response)["code"] == "booking_not_found"


def test_non_integer_booking_id_returns_400(member_client: TestClient) -> None:
    response = member_client.post(f"{URL}/abc/cancel")
    assert response.status_code == 400
    assert _error(response)["code"] == "invalid_request"


def test_member_filter_never_reveals_other_bookings(
    member_client: TestClient, other_member_client: TestClient
) -> None:
    theirs = _book(other_member_client, "2030-01-20T10:00", "2030-01-20T10:30", [5])
    for params in (
        {"resource_id": 5},
        {"status": "confirmee"},
        {"start": "2030-01-20T00:00", "end": "2030-01-21T00:00"},
    ):
        response = member_client.get(URL, params=params)
        assert _ids(response) == []
        assert response.json()["total"] == 0
    assert _ids(other_member_client.get(URL, params={"resource_id": 5})) == [theirs["id"]]


# --- Critère 7 : annulation par l'administrateur ----------------------------


@pytest.mark.parametrize("delay", [timedelta(0), timedelta(minutes=45), timedelta(hours=2)])
def test_admin_cancels_any_booking_even_started_or_ended(
    member_client: TestClient, admin_client: TestClient, app_clock: MutableClock,
    db_path: Path, delay: timedelta,
) -> None:
    booking = _book(member_client, "2030-01-15T10:30", "2030-01-15T11:00")
    app_clock.advance(delay)
    response = admin_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 200, response.text
    body = response.json()
    admin_id = _user_id(db_path, "admin")
    assert set(body) == ADMIN_KEYS
    assert body["status"] == "annulee"
    assert body["user"]["id"] == _user_id(db_path, "membre1")
    assert body["cancelled_by"] == {"id": admin_id, "display_name": "Alex Démo (administration)"}

    row = _booking_row(db_path, booking["id"])
    expected = (FIXED_NOW + delay).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert row["status"] == "annulee"
    assert row["cancelled_at"] == expected
    assert row["updated_at"] == expected
    assert row["cancelled_by"] == admin_id

    # La liste de l'administrateur montre qui a annulé.
    listed = admin_client.get(URL, params={"status": "annulee"}).json()["items"]
    assert listed[0]["cancelled_by"]["id"] == admin_id


def test_admin_cannot_cancel_already_cancelled(
    member_client: TestClient, admin_client: TestClient
) -> None:
    booking = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30")
    assert member_client.post(f"{URL}/{booking['id']}/cancel").status_code == 200
    response = admin_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 409
    assert _error(response)["code"] == "booking_not_confirmed"


def test_admin_unknown_booking_returns_404(admin_client: TestClient) -> None:
    response = admin_client.post(f"{URL}/999/cancel")
    assert response.status_code == 404
    assert _error(response)["code"] == "booking_not_found"


# --- Critère 8 : historique conservé et créneau libéré ----------------------


def test_cancel_keeps_rows_and_frees_slot(
    member_client: TestClient, other_member_client: TestClient, db_path: Path
) -> None:
    booking = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30", [1, 4])
    assert _counts(db_path) == (1, 2)
    assert member_client.post(f"{URL}/{booking['id']}/cancel").status_code == 200
    assert _counts(db_path) == (1, 2)

    connection = connect(db_path)
    try:
        links = connection.execute(
            "SELECT resource_id FROM booking_resource WHERE booking_id = ? ORDER BY resource_id",
            (booking["id"],),
        ).fetchall()
    finally:
        connection.close()
    assert [row[0] for row in links] == [1, 4]

    response = other_member_client.post(
        URL, json={"resource_ids": [1, 4], "start": "2030-01-20T10:00", "end": "2030-01-20T10:30"}
    )
    assert response.status_code == 201, response.text
    assert _counts(db_path) == (2, 4)


# --- Critère 9 : session et jeton anti-CSRF ---------------------------------


def test_cancel_requires_session(
    member_client: TestClient, anonymous_client: TestClient, db_path: Path
) -> None:
    booking = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30")
    response = anonymous_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 401
    assert _error(response)["code"] == "not_authenticated"
    # Un identifiant mal formé ne masque pas le 401.
    assert anonymous_client.post(f"{URL}/abc/cancel").status_code == 401
    assert _booking_row(db_path, booking["id"])["status"] == "confirmee"


@pytest.mark.parametrize("token", [None, "", "jeton-faux"])
def test_cancel_requires_csrf_token(
    member_client: TestClient, db_path: Path, token: str | None
) -> None:
    booking = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30")
    good = member_client.headers.pop("X-CSRF-Token")
    if token is not None:
        member_client.headers["X-CSRF-Token"] = token
    response = member_client.post(f"{URL}/{booking['id']}/cancel")
    assert response.status_code == 403
    assert _error(response)["code"] == "csrf_invalid"
    assert member_client.post(f"{URL}/abc/cancel").status_code == 403
    assert _booking_row(db_path, booking["id"])["status"] == "confirmee"
    member_client.headers["X-CSRF-Token"] = good
    assert member_client.post(f"{URL}/{booking['id']}/cancel").status_code == 200


def test_list_does_not_require_csrf_token(member_client: TestClient) -> None:
    member_client.headers.pop("X-CSRF-Token")
    assert member_client.get(URL).status_code == 200


def test_api_doc_describes_both_routes() -> None:
    doc = (Path(__file__).resolve().parent.parent / "docs" / "API.md").read_text(encoding="utf-8")
    assert "### `GET /api/v1/bookings`" in doc
    assert "### `POST /api/v1/bookings/{id}/cancel`" in doc
    for code in ("booking_not_found", "booking_not_confirmed", "booking_started",
                 "period_too_long", "csrf_invalid", "not_authenticated"):
        assert code in doc


# --- Confidentialité ----------------------------------------------------------


def test_cancel_does_not_log_note(
    member_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    booking = _book(member_client, "2030-01-20T10:00", "2030-01-20T10:30", note=SECRET_NOTE)
    with caplog.at_level(logging.DEBUG):
        assert member_client.post(f"{URL}/{booking['id']}/cancel").status_code == 200
        assert member_client.get(URL).status_code == 200
    assert SECRET_NOTE not in caplog.text
    assert f"booking_id={booking['id']}" in caplog.text
