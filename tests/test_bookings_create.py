"""Création atomique d'une réservation (session 07) : ``POST /api/v1/bookings``.

Toutes les dates sont fictives et l'horloge est injectée (``FIXED_NOW`` =
2030-01-15T09:00Z, soit 10 h 00 à Paris) : aucun test ne dépend de l'heure
réelle.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import bookings
from app.db import connect

URL = "/api/v1/bookings"

# Créneau futur valide (heure de Paris, hiver : +01:00).
START = "2030-01-20T10:00"
END = "2030-01-20T10:30"

SECRET_NOTE = "Note fictive confidentielle 7f3c-zeta"


# --- Outils ---------------------------------------------------------------


def _payload(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {"resource_ids": [1], "start": START, "end": END}
    body.update(overrides)
    return body


def _counts(db_path: Path) -> tuple[int, int]:
    connection = connect(db_path)
    try:
        bookings_count = connection.execute("SELECT COUNT(*) FROM booking").fetchone()[0]
        links_count = connection.execute("SELECT COUNT(*) FROM booking_resource").fetchone()[0]
    finally:
        connection.close()
    return bookings_count, links_count


def _user_id(db_path: Path, login: str) -> int:
    connection = connect(db_path)
    try:
        return connection.execute("SELECT id FROM user WHERE login = ?", (login,)).fetchone()[0]
    finally:
        connection.close()


def _archive(db_path: Path, resource_id: int) -> None:
    connection = connect(db_path)
    try:
        connection.execute(
            "UPDATE resource SET status = 'archivee', archived_at = '2030-01-01T00:00:00Z' "
            "WHERE id = ?",
            (resource_id,),
        )
    finally:
        connection.close()


def _error(response: Any) -> dict[str, Any]:
    body = response.json()
    assert set(body) == {"erreur"}
    return body["erreur"]


# --- Succès (critère 1) ---------------------------------------------------


def test_single_resource_booking_is_created(member_client: TestClient, db_path: Path) -> None:
    response = member_client.post(URL, json=_payload(note="  Atelier fictif  "))
    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body) == {"id", "start", "end", "status", "note", "resources", "created_at"}
    assert body["status"] == "confirmee"
    assert body["start"] == "2030-01-20T10:00:00+01:00"
    assert body["end"] == "2030-01-20T10:30:00+01:00"
    assert body["note"] == "Atelier fictif"
    assert body["created_at"] == "2030-01-15T10:00:00+01:00"
    assert body["resources"] == [{"id": 1, "name": "Salle Démo Azur", "type": "salle"}]
    assert _counts(db_path) == (1, 1)

    connection = connect(db_path)
    try:
        row = connection.execute("SELECT * FROM booking WHERE id = ?", (body["id"],)).fetchone()
    finally:
        connection.close()
    assert row["user_id"] == _user_id(db_path, "membre1")
    assert row["start_utc"] == "2030-01-20T09:00:00Z"
    assert row["end_utc"] == "2030-01-20T09:30:00Z"
    assert row["status"] == "confirmee"
    assert row["note"] == "Atelier fictif"
    assert row["created_at"] == row["updated_at"] == "2030-01-15T09:00:00Z"
    assert row["cancelled_at"] is None and row["cancelled_by"] is None


def test_multi_resource_booking_creates_one_booking_and_all_links(
    member_client: TestClient, db_path: Path
) -> None:
    response = member_client.post(URL, json=_payload(resource_ids=[4, 1, 5]))
    assert response.status_code == 201, response.text
    body = response.json()
    assert {r["id"] for r in body["resources"]} == {1, 4, 5}
    assert _counts(db_path) == (1, 3)
    connection = connect(db_path)
    try:
        linked = {
            row[0]
            for row in connection.execute(
                "SELECT resource_id FROM booking_resource WHERE booking_id = ?", (body["id"],)
            )
        }
    finally:
        connection.close()
    assert linked == {1, 4, 5}


def test_resources_are_sorted_by_type_name_id(member_client: TestClient) -> None:
    response = member_client.post(URL, json=_payload(resource_ids=[6, 2, 5, 1]))
    assert response.status_code == 201, response.text
    names = [(r["type"], r["name"]) for r in response.json()["resources"]]
    assert names == sorted(names)


def test_ten_resources_are_accepted(admin_client: TestClient, db_path: Path) -> None:
    for index in range(4):
        created = admin_client.post(
            "/api/v1/resources",
            json={"type": "equipement", "name": f"Objet fictif {index}", "description": ""},
        )
        assert created.status_code == 201
    response = admin_client.post(URL, json=_payload(resource_ids=list(range(1, 11))))
    assert response.status_code == 201, response.text
    assert len(response.json()["resources"]) == 10
    assert _counts(db_path) == (1, 10)


def test_note_is_optional_and_empty_note_is_null(member_client: TestClient) -> None:
    first = member_client.post(URL, json=_payload())
    assert first.status_code == 201 and first.json()["note"] is None
    second = member_client.post(URL, json=_payload(resource_ids=[2], note="   "))
    assert second.status_code == 201 and second.json()["note"] is None
    third = member_client.post(URL, json=_payload(resource_ids=[3], note=None))
    assert third.status_code == 201 and third.json()["note"] is None


def test_note_of_exactly_500_characters_is_accepted(member_client: TestClient) -> None:
    response = member_client.post(URL, json=_payload(note="é" * 500))
    assert response.status_code == 201, response.text
    assert len(response.json()["note"]) == 500


def test_note_is_stored_as_plain_text(member_client: TestClient, db_path: Path) -> None:
    note = "<script>alert('fictif')</script> ' OR 1=1 --"
    response = member_client.post(URL, json=_payload(note=note))
    assert response.status_code == 201
    assert response.json()["note"] == note


def test_dates_with_offset_are_accepted(member_client: TestClient) -> None:
    response = member_client.post(
        URL, json=_payload(start="2030-01-20T09:00:00Z", end="2030-01-20T10:30:00+01:00")
    )
    assert response.status_code == 201, response.text
    assert response.json()["start"] == "2030-01-20T10:00:00+01:00"


def test_summer_time_is_presented_with_plus_two(member_client: TestClient) -> None:
    response = member_client.post(
        URL, json=_payload(start="2030-06-03T21:30", end="2030-06-03T22:00")
    )
    assert response.status_code == 201, response.text
    assert response.json()["start"] == "2030-06-03T21:30:00+02:00"
    assert response.json()["end"] == "2030-06-03T22:00:00+02:00"


def test_slot_starting_now_is_accepted(member_client: TestClient) -> None:
    # FIXED_NOW = 10 h 00 à Paris le 15 janvier 2030.
    response = member_client.post(
        URL, json=_payload(start="2030-01-15T10:00", end="2030-01-15T10:30")
    )
    assert response.status_code == 201, response.text


def test_adjacent_slots_do_not_conflict(member_client: TestClient, db_path: Path) -> None:
    """RG-03 : intervalles semi-ouverts ``[début, fin)``."""
    assert member_client.post(URL, json=_payload()).status_code == 201
    before = member_client.post(
        URL, json=_payload(start="2030-01-20T09:30", end="2030-01-20T10:00")
    )
    after = member_client.post(
        URL, json=_payload(start="2030-01-20T10:30", end="2030-01-20T11:00")
    )
    assert before.status_code == 201 and after.status_code == 201
    assert _counts(db_path) == (3, 3)


def test_other_resource_same_slot_is_accepted(member_client: TestClient) -> None:
    assert member_client.post(URL, json=_payload(resource_ids=[1])).status_code == 201
    assert member_client.post(URL, json=_payload(resource_ids=[2])).status_code == 201


def test_cancelled_booking_does_not_block(member_client: TestClient, db_path: Path) -> None:
    created = member_client.post(URL, json=_payload())
    assert created.status_code == 201
    connection = connect(db_path)
    try:
        connection.execute(
            "UPDATE booking SET status = 'annulee', cancelled_at = ?, cancelled_by = user_id "
            "WHERE id = ?",
            ("2030-01-15T09:00:00Z", created.json()["id"]),
        )
    finally:
        connection.close()
    again = member_client.post(URL, json=_payload())
    assert again.status_code == 201, again.text


def test_admin_books_for_himself_with_the_same_route(
    admin_client: TestClient, db_path: Path
) -> None:
    response = admin_client.post(URL, json=_payload(resource_ids=[2, 3]))
    assert response.status_code == 201, response.text
    connection = connect(db_path)
    try:
        row = connection.execute(
            "SELECT user_id FROM booking WHERE id = ?", (response.json()["id"],)
        ).fetchone()
    finally:
        connection.close()
    assert row["user_id"] == _user_id(db_path, "admin")


def test_user_id_in_body_is_refused(member_client: TestClient, db_path: Path) -> None:
    """L'auteur vient toujours de la session : un champ ``user_id`` est refusé."""
    response = member_client.post(URL, json=_payload(user_id=_user_id(db_path, "membre2")))
    assert response.status_code == 400
    assert _counts(db_path) == (0, 0)


# --- Règles de créneau (critère 2) ----------------------------------------


@pytest.mark.parametrize(
    ("start", "end", "code"),
    [
        pytest.param("2030-01-20T10:30", "2030-01-20T10:00", "invalid_interval", id="inverse"),
        pytest.param("2030-01-20T10:00", "2030-01-20T10:00", "invalid_interval", id="vide"),
        # Session 18 (retour 10) : une heure est acceptée (voir
        # ``test_one_hour_slot_is_accepted``) ; ``invalid_duration`` ne vise
        # plus qu'un début et une fin de jours civils de Paris différents.
        pytest.param(
            "2030-01-20T21:30", "2030-01-21T08:00", "invalid_duration", id="jours-differents"
        ),
        pytest.param("2030-01-20T10:15", "2030-01-20T10:45", "slot_not_aligned", id="quart"),
        pytest.param(
            "2030-01-20T10:00:10", "2030-01-20T10:30:10", "slot_not_aligned", id="secondes"
        ),
        pytest.param(
            "2030-01-20T07:30", "2030-01-20T08:00", "outside_opening_hours", id="avant-8h"
        ),
        pytest.param(
            "2030-01-20T22:00", "2030-01-20T22:30", "outside_opening_hours", id="apres-22h"
        ),
        pytest.param("2030-01-15T09:30", "2030-01-15T10:00", "slot_in_past", id="passe"),
        pytest.param("2030-01-20 10:00", "2030-01-20T10:30", "invalid_datetime", id="format"),
        pytest.param("2030-03-31T02:30", "2030-03-31T03:30", "invalid_datetime", id="heure-sautee"),
    ],
)
def test_slot_rules_apply(
    member_client: TestClient, db_path: Path, start: str, end: str, code: str
) -> None:
    response = member_client.post(URL, json=_payload(start=start, end=end))
    assert response.status_code == 400, response.text
    assert _error(response)["code"] == code
    assert _counts(db_path) == (0, 0)


def test_one_hour_slot_is_accepted(member_client: TestClient, db_path: Path) -> None:
    """Ancien cas ``une-heure`` : accepté depuis la session 18 (retour 10)."""
    response = member_client.post(URL, json=_payload(start="2030-01-20T10:00", end="2030-01-20T11:00"))
    assert response.status_code == 201, response.text
    assert response.json()["start"] == "2030-01-20T10:00:00+01:00"
    assert response.json()["end"] == "2030-01-20T11:00:00+01:00"
    assert _counts(db_path) == (1, 1)


# --- Corps invalide, ressources inconnues ou archivées (critère 3) --------


@pytest.mark.parametrize(
    ("overrides", "location", "error_type"),
    [
        pytest.param({"resource_ids": []}, "body.resource_ids", "resource_ids_empty", id="vide"),
        pytest.param(
            {"resource_ids": [1, 2, 1]}, "body.resource_ids", "resource_ids_duplicate", id="doublon"
        ),
        pytest.param(
            {"resource_ids": list(range(1, 12))},
            "body.resource_ids",
            "resource_ids_too_many",
            id="onze",
        ),
        pytest.param({"note": "x" * 501}, "body.note", "note_too_long", id="note-501"),
        pytest.param({"status": "annulee"}, "body.status", "extra_forbidden", id="champ-inconnu"),
        pytest.param({"resource_ids": ["1"]}, "body.resource_ids.0", "int_type", id="id-texte"),
        pytest.param({"resource_ids": [True]}, "body.resource_ids.0", "int_type", id="id-booleen"),
        pytest.param({"resource_ids": [1.0]}, "body.resource_ids.0", "int_type", id="id-decimal"),
        pytest.param({"resource_ids": 1}, "body.resource_ids", "list_type", id="pas-une-liste"),
        pytest.param({"note": 12}, "body.note", "string_type", id="note-nombre"),
        pytest.param({"start": 20300120}, "body.start", "string_type", id="start-nombre"),
    ],
)
def test_invalid_body_returns_400(
    member_client: TestClient,
    db_path: Path,
    overrides: dict[str, Any],
    location: str,
    error_type: str,
) -> None:
    response = member_client.post(URL, json=_payload(**overrides))
    assert response.status_code == 400, response.text
    erreur = _error(response)
    assert erreur["code"] == "invalid_request"
    assert {"location": location, "type": error_type} in erreur["details"]
    assert _counts(db_path) == (0, 0)


@pytest.mark.parametrize("missing", ["resource_ids", "start", "end"])
def test_missing_field_returns_400(member_client: TestClient, missing: str) -> None:
    body = _payload()
    del body[missing]
    response = member_client.post(URL, json=body)
    assert response.status_code == 400
    assert {"location": f"body.{missing}", "type": "missing"} in _error(response)["details"]


@pytest.mark.parametrize(
    "raw",
    [b"", b"{", b"[]", b"null", b'"texte"'],
    ids=["vide", "mal-forme", "liste", "null", "texte"],
)
def test_malformed_json_returns_400(member_client: TestClient, raw: bytes) -> None:
    response = member_client.post(
        URL, content=raw, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 400
    assert _error(response)["code"] == "invalid_request"


def test_long_note_value_is_not_echoed(member_client: TestClient) -> None:
    response = member_client.post(URL, json=_payload(note=SECRET_NOTE + "x" * 500))
    assert response.status_code == 400
    assert SECRET_NOTE not in response.text


@pytest.mark.parametrize("unknown", [999, 0, -3, 2**63, 2**70], ids=str)
def test_unknown_resource_returns_404(
    member_client: TestClient, db_path: Path, unknown: int
) -> None:
    response = member_client.post(URL, json=_payload(resource_ids=[1, unknown]))
    assert response.status_code == 404, response.text
    erreur = _error(response)
    assert erreur["code"] == "resource_not_found"
    assert erreur["details"] == {"resource_ids": [unknown]}
    assert _counts(db_path) == (0, 0)


def test_archived_resource_returns_409_with_its_ids(
    member_client: TestClient, db_path: Path
) -> None:
    _archive(db_path, 5)
    _archive(db_path, 2)
    response = member_client.post(URL, json=_payload(resource_ids=[5, 1, 2]))
    assert response.status_code == 409, response.text
    erreur = _error(response)
    assert erreur["code"] == "resource_archived"
    assert erreur["details"] == {"resource_ids": [2, 5]}
    assert _counts(db_path) == (0, 0)


def test_archived_resource_via_admin_route_cannot_be_booked(
    admin_client: TestClient, db_path: Path
) -> None:
    assert admin_client.post("/api/v1/resources/3/archive").status_code == 200
    response = admin_client.post(URL, json=_payload(resource_ids=[3]))
    assert response.status_code == 409
    assert _error(response)["code"] == "resource_archived"


def test_unknown_resource_takes_precedence_over_archived(
    member_client: TestClient, db_path: Path
) -> None:
    _archive(db_path, 2)
    response = member_client.post(URL, json=_payload(resource_ids=[2, 999]))
    assert response.status_code == 404


def test_slot_rules_are_checked_before_resources(member_client: TestClient) -> None:
    response = member_client.post(
        URL, json=_payload(resource_ids=[999], start="2030-01-20T10:15", end="2030-01-20T10:45")
    )
    assert response.status_code == 400
    assert _error(response)["code"] == "slot_not_aligned"


# --- Conflits (critères 4 et 5) -------------------------------------------


def test_conflict_returns_409_without_other_booking_details(
    member_client: TestClient, other_member_client: TestClient, db_path: Path
) -> None:
    first = other_member_client.post(URL, json=_payload(resource_ids=[1], note=SECRET_NOTE))
    assert first.status_code == 201
    other_id = _user_id(db_path, "membre2")

    response = member_client.post(
        URL, json=_payload(resource_ids=[1], start="2030-01-20T10:00", end="2030-01-20T10:30")
    )
    assert response.status_code == 409, response.text
    erreur = _error(response)
    assert erreur["code"] == "booking_conflict"
    assert erreur["details"] == {"resource_ids": [1]}
    assert set(erreur) == {"code", "message", "details"}
    text = response.text
    assert SECRET_NOTE not in text
    assert "Dominique" not in text and "membre2" not in text
    assert "Azur" not in text
    assert "user" not in text
    assert '"booking_id"' not in text
    assert str(other_id) not in erreur["message"]


def test_conflict_on_one_resource_adds_no_row(
    member_client: TestClient, other_member_client: TestClient, db_path: Path
) -> None:
    assert other_member_client.post(URL, json=_payload(resource_ids=[3])).status_code == 201
    before = _counts(db_path)
    assert before == (1, 1)

    response = member_client.post(URL, json=_payload(resource_ids=[1, 2, 3, 4]))
    assert response.status_code == 409
    assert _error(response)["details"] == {"resource_ids": [3]}
    assert _counts(db_path) == before

    # Les ressources libres de la demande refusée restent libres.
    assert member_client.post(URL, json=_payload(resource_ids=[1, 2, 4])).status_code == 201
    assert _counts(db_path) == (2, 4)


def test_conflict_lists_every_conflicting_resource(
    member_client: TestClient, db_path: Path
) -> None:
    assert member_client.post(URL, json=_payload(resource_ids=[5, 2])).status_code == 201
    response = member_client.post(URL, json=_payload(resource_ids=[1, 5, 2]))
    assert response.status_code == 409
    assert _error(response)["details"] == {"resource_ids": [2, 5]}
    assert _counts(db_path) == (1, 2)


def test_same_member_cannot_double_book(member_client: TestClient, db_path: Path) -> None:
    assert member_client.post(URL, json=_payload()).status_code == 201
    response = member_client.post(URL, json=_payload())
    assert response.status_code == 409
    assert _counts(db_path) == (1, 1)


# --- Atomicité sur échec intermédiaire (critère 6) ------------------------


def _fail_after_first_link(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    original = bookings._insert_link
    inserted: list[int] = []

    def failing(connection: sqlite3.Connection, booking_id: int, resource_id: int) -> None:
        original(connection, booking_id, resource_id)
        inserted.append(resource_id)
        # La liaison est bien en base, dans la transaction en cours.
        count = connection.execute(
            "SELECT COUNT(*) FROM booking_resource WHERE booking_id = ?", (booking_id,)
        ).fetchone()[0]
        assert count == 1
        raise RuntimeError("panne simulée après la première liaison")

    monkeypatch.setattr(bookings, "_insert_link", failing)
    return inserted


def test_failure_after_first_link_leaves_no_new_row(
    member_client: TestClient, db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert member_client.post(URL, json=_payload(resource_ids=[6])).status_code == 201
    before = _counts(db_path)

    inserted = _fail_after_first_link(monkeypatch)
    response = member_client.post(URL, json=_payload(resource_ids=[1, 2, 3]))
    assert response.status_code == 500
    erreur = _error(response)
    assert erreur["code"] == "internal_error"
    assert set(erreur) == {"code", "message", "correlation_id"}
    assert inserted == [1]
    assert _counts(db_path) == before

    # La base n'est pas restée verrouillée : une nouvelle demande passe.
    monkeypatch.undo()
    assert member_client.post(URL, json=_payload(resource_ids=[1, 2, 3])).status_code == 201


# --- Transaction et déclencheur (critère 8) -------------------------------


def _trace_statements(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    statements: list[str] = []
    original_open = bookings._open

    def traced_open(request: Any) -> sqlite3.Connection:
        connection = original_open(request)
        connection.set_trace_callback(statements.append)
        return connection

    monkeypatch.setattr(bookings, "_open", traced_open)
    return statements


def test_check_and_write_happen_in_one_begin_immediate_transaction(
    member_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    statements = _trace_statements(monkeypatch)
    response = member_client.post(URL, json=_payload(resource_ids=[1, 4]))
    assert response.status_code == 201

    normalized = [" ".join(s.split()).upper() for s in statements]
    begin = normalized.index("BEGIN IMMEDIATE")
    commit = normalized.index("COMMIT")
    assert normalized.count("BEGIN IMMEDIATE") == 1 and normalized.count("COMMIT") == 1
    inside = normalized[begin + 1 : commit]
    assert any(s.startswith("SELECT ID, TYPE, NAME, STATUS FROM RESOURCE") for s in inside)
    assert any("FROM BOOKING_RESOURCE AS BR JOIN BOOKING" in s for s in inside)
    assert sum(s.startswith("INSERT INTO BOOKING ") for s in inside) == 1
    # SQLite rappelle la même instruction pour chaque étape du déclencheur :
    # on compte les liaisons distinctes.
    assert len({s for s in inside if s.startswith("INSERT INTO BOOKING_RESOURCE")}) == 2
    outside = normalized[:begin] + normalized[commit + 1 :]
    assert not any(s.startswith(("SELECT", "INSERT")) for s in outside)


def test_conflict_rolls_back_the_transaction(
    member_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert member_client.post(URL, json=_payload()).status_code == 201
    statements = _trace_statements(monkeypatch)
    assert member_client.post(URL, json=_payload()).status_code == 409
    normalized = [s.strip().upper() for s in statements]
    assert "BEGIN IMMEDIATE" in normalized and "ROLLBACK" in normalized
    assert "COMMIT" not in normalized


def test_trigger_integrity_error_becomes_409(
    member_client: TestClient, db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sans le contrôle applicatif, le déclencheur refuse la liaison : ``409``, pas ``500``."""
    assert member_client.post(URL, json=_payload(resource_ids=[2])).status_code == 201
    before = _counts(db_path)

    monkeypatch.setattr(bookings, "_find_conflicts", lambda *args, **kwargs: [])
    response = member_client.post(URL, json=_payload(resource_ids=[1, 2, 3]))
    assert response.status_code == 409, response.text
    erreur = _error(response)
    assert erreur["code"] == "booking_conflict"
    assert erreur["details"] == {"resource_ids": [2]}
    assert _counts(db_path) == before


def test_other_integrity_error_is_not_masked_as_conflict(
    member_client: TestClient, db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(connection: sqlite3.Connection, booking_id: int, resource_id: int) -> None:
        raise sqlite3.IntegrityError("FOREIGN KEY constraint failed")

    monkeypatch.setattr(bookings, "_insert_link", broken)
    response = member_client.post(URL, json=_payload())
    assert response.status_code == 500
    assert _counts(db_path) == (0, 0)


# --- Accès et confidentialité (critère 9) ---------------------------------


def test_without_session_returns_401(anonymous_client: TestClient, db_path: Path) -> None:
    response = anonymous_client.post(URL, json=_payload())
    assert response.status_code == 401
    assert _error(response)["code"] == "not_authenticated"
    assert _counts(db_path) == (0, 0)


def test_without_session_invalid_body_still_returns_401(anonymous_client: TestClient) -> None:
    response = anonymous_client.post(URL, json={"resource_ids": [], "inconnu": 1})
    assert response.status_code == 401


@pytest.mark.parametrize("token", [None, "", "faux-jeton-fictif"], ids=["absent", "vide", "faux"])
def test_without_valid_csrf_token_returns_403(
    member_client: TestClient, db_path: Path, token: str | None
) -> None:
    if token is None:
        del member_client.headers["X-CSRF-Token"]
    else:
        member_client.headers["X-CSRF-Token"] = token
    response = member_client.post(URL, json=_payload())
    assert response.status_code == 403
    assert _error(response)["code"] == "csrf_invalid"
    assert _counts(db_path) == (0, 0)


def test_csrf_is_checked_before_body_validation(member_client: TestClient) -> None:
    del member_client.headers["X-CSRF-Token"]
    response = member_client.post(URL, json={"resource_ids": []})
    assert response.status_code == 403


def test_get_is_not_served_by_this_session(member_client: TestClient) -> None:
    """La création (session 07) ne sert pas la lecture : depuis la session 08,
    ``GET /api/v1/bookings`` est la consultation, servie à un membre connecté."""
    assert member_client.get(URL).status_code == 200


def test_note_never_appears_in_logs(
    member_client: TestClient,
    db_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    created = member_client.post(URL, json=_payload(note=SECRET_NOTE))
    assert created.status_code == 201
    conflict = member_client.post(URL, json=_payload(note=SECRET_NOTE))
    assert conflict.status_code == 409
    too_long = member_client.post(URL, json=_payload(note=SECRET_NOTE + "x" * 500))
    assert too_long.status_code == 400

    _fail_after_first_link(monkeypatch)
    failed = member_client.post(URL, json=_payload(resource_ids=[2, 3], note=SECRET_NOTE))
    assert failed.status_code == 500
    correlation_id = _error(failed)["correlation_id"]

    # L'erreur interne est bien journalisée, avec son identifiant de
    # corrélation et le type de l'exception (retour 9 : jamais le message)…
    assert correlation_id in caplog.text
    assert "RuntimeError" in caplog.text
    assert "panne simulée" not in caplog.text
    # … et la note n'apparaît dans aucun enregistrement, quel que soit le niveau.
    assert any(record.levelno >= logging.ERROR for record in caplog.records)
    for record in caplog.records:
        assert SECRET_NOTE not in record.getMessage()
        assert SECRET_NOTE not in str(record.args)
    assert SECRET_NOTE not in caplog.text
    assert SECRET_NOTE not in failed.text


def test_route_is_registered_by_register() -> None:
    """``register`` suffit à servir la route, sans passer par ``create_app``."""
    from fastapi import FastAPI

    from app.errors import install_error_handlers

    application = FastAPI()
    install_error_handlers(application)
    bookings.register(application)
    with TestClient(application) as test_client:
        # Sans cookie, le contrôle d'accès répond avant tout accès à la base.
        assert test_client.post(URL, json=_payload()).status_code == 401
        # La consultation (session 08) est servie elle aussi : sans session, 401.
        assert test_client.get(URL).status_code == 401
