"""API des ressources : consultation, création et archivage (session 04)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import FIXED_NOW

RESOURCES_URL = "/api/v1/resources"
PUBLIC_FIELDS = {"id", "type", "name", "description", "capacity", "usage_info", "status"}

DEMO_ROOMS = {"Salle Démo Azur", "Salle Démo Bruyère", "Salle Démo Cèdre"}
DEMO_EQUIPMENT = {"Perceuse Démo n° 1", "Vidéoprojecteur Démo", "Machine à coudre Démo"}


def _archive_url(resource_id: int | str) -> str:
    return f"{RESOURCES_URL}/{resource_id}/archive"


def _query(db_path: Path, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        return connection.execute(sql, params).fetchall()
    finally:
        connection.close()


def _count(db_path: Path, table: str) -> int:
    # ``table`` vient d'une liste fixe du test, jamais d'une entrée externe.
    assert table in {"resource", "booking", "booking_resource"}
    return _query(db_path, f"SELECT COUNT(*) FROM {table}")[0][0]


def _resource_id(db_path: Path, name: str) -> int:
    return _query(db_path, "SELECT id FROM resource WHERE name = ?", (name,))[0]["id"]


def _assert_error(response, status: int, code: str | None = None) -> dict[str, Any]:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"erreur"}
    assert {"code", "message"} <= set(body["erreur"])
    assert set(body["erreur"]) <= {"code", "message", "details"}
    assert isinstance(body["erreur"]["message"], str) and body["erreur"]["message"]
    if code is not None:
        assert body["erreur"]["code"] == code
    text = response.text.lower()
    for leak in ("traceback", "select ", "insert ", "update ", "sqlite", 'file "'):
        assert leak not in text
    return body


def _valid_room(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "type": "salle",
        "name": "Salle fictive de test",
        "description": "Salle inventée pour les tests.",
        "capacity": 8,
        "usage_info": "Étage fictif, clé fictive.",
    }
    body.update(overrides)
    return body


# --- Critère 1 : liste pour un membre -----------------------------------


def test_list_requires_session(anonymous_client: TestClient) -> None:
    _assert_error(anonymous_client.get(RESOURCES_URL), 401, "not_authenticated")


def test_member_lists_active_resources_with_public_fields(
    member_client: TestClient,
) -> None:
    response = member_client.get(RESOURCES_URL)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"resources"}
    resources = body["resources"]
    assert {r["name"] for r in resources} == DEMO_ROOMS | DEMO_EQUIPMENT
    for resource in resources:
        assert set(resource) == PUBLIC_FIELDS
        assert resource["status"] == "active"
        assert isinstance(resource["id"], int)
    room = next(r for r in resources if r["name"] == "Salle Démo Azur")
    assert room["type"] == "salle"
    assert room["capacity"] == 20
    assert room["usage_info"].startswith("Rez-de-chaussée fictif")
    drill = next(r for r in resources if r["name"] == "Perceuse Démo n° 1")
    assert drill["capacity"] is None and drill["usage_info"] is None


def test_member_list_hides_archived_resources(
    admin_client: TestClient, member_client: TestClient, db_path: Path
) -> None:
    archived_id = _resource_id(db_path, "Salle Démo Cèdre")
    assert admin_client.post(_archive_url(archived_id)).status_code == 200

    resources = member_client.get(RESOURCES_URL).json()["resources"]

    assert archived_id not in {r["id"] for r in resources}
    assert len(resources) == 5
    assert all(r["status"] == "active" for r in resources)


def test_list_does_not_require_csrf_token(member_client: TestClient) -> None:
    del member_client.headers["X-CSRF-Token"]
    assert member_client.get(RESOURCES_URL).status_code == 200


# --- Critère 2 : filtre par type ------------------------------------------


@pytest.mark.parametrize(
    ("resource_type", "expected"),
    [("salle", DEMO_ROOMS), ("equipement", DEMO_EQUIPMENT)],
)
def test_list_filters_by_type(
    member_client: TestClient, resource_type: str, expected: set[str]
) -> None:
    response = member_client.get(RESOURCES_URL, params={"type": resource_type})

    assert response.status_code == 200
    resources = response.json()["resources"]
    assert {r["name"] for r in resources} == expected
    assert all(r["type"] == resource_type for r in resources)


@pytest.mark.parametrize("bad_type", ["vehicule", "Salle", "", "salle,equipement"])
def test_list_rejects_unknown_type(member_client: TestClient, bad_type: str) -> None:
    body = _assert_error(
        member_client.get(RESOURCES_URL, params={"type": bad_type}), 400, "invalid_request"
    )
    assert body["erreur"]["details"][0]["location"] == "query.type"


def test_list_rejects_unknown_query_parameter(member_client: TestClient) -> None:
    body = _assert_error(
        member_client.get(RESOURCES_URL, params={"status": "archivee"}),
        400,
        "invalid_request",
    )
    assert body["erreur"]["details"] == [
        {"location": "query.status", "type": "extra_forbidden"}
    ]


def test_list_with_invalid_type_still_requires_session(
    anonymous_client: TestClient,
) -> None:
    _assert_error(
        anonymous_client.get(RESOURCES_URL, params={"type": "vehicule"}),
        401,
        "not_authenticated",
    )


# --- Critère 3 : include_archived -----------------------------------------


def test_admin_lists_archived_resources_on_request(
    admin_client: TestClient, db_path: Path
) -> None:
    archived_id = _resource_id(db_path, "Vidéoprojecteur Démo")
    assert admin_client.post(_archive_url(archived_id)).status_code == 200

    default = admin_client.get(RESOURCES_URL).json()["resources"]
    assert archived_id not in {r["id"] for r in default}

    response = admin_client.get(RESOURCES_URL, params={"include_archived": "true"})
    assert response.status_code == 200
    resources = response.json()["resources"]
    assert len(resources) == 6
    archived = next(r for r in resources if r["id"] == archived_id)
    assert archived["status"] == "archivee"
    assert set(archived) == PUBLIC_FIELDS

    filtered = admin_client.get(
        RESOURCES_URL, params={"include_archived": "true", "type": "salle"}
    ).json()["resources"]
    assert {r["name"] for r in filtered} == DEMO_ROOMS


def test_member_cannot_include_archived(member_client: TestClient) -> None:
    _assert_error(
        member_client.get(RESOURCES_URL, params={"include_archived": "true"}),
        403,
        "forbidden",
    )


def test_member_include_archived_false_is_allowed(member_client: TestClient) -> None:
    response = member_client.get(RESOURCES_URL, params={"include_archived": "false"})
    assert response.status_code == 200
    assert len(response.json()["resources"]) == 6


def test_include_archived_rejects_non_boolean(admin_client: TestClient) -> None:
    _assert_error(
        admin_client.get(RESOURCES_URL, params={"include_archived": "peut-etre"}),
        400,
        "invalid_request",
    )


# --- Critère 4 : création -------------------------------------------------


def test_admin_creates_room(admin_client: TestClient, db_path: Path) -> None:
    response = admin_client.post(
        RESOURCES_URL,
        json=_valid_room(name="  Salle fictive Dune  ", usage_info="  Accès fictif  "),
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == PUBLIC_FIELDS
    assert body["status"] == "active"
    assert body["type"] == "salle"
    assert body["name"] == "Salle fictive Dune"
    assert body["usage_info"] == "Accès fictif"
    assert body["capacity"] == 8

    row = _query(db_path, "SELECT * FROM resource WHERE id = ?", (body["id"],))[0]
    assert row["status"] == "active"
    assert row["archived_at"] is None
    assert row["created_at"] == "2030-01-15T09:00:00Z"
    assert row["name"] == "Salle fictive Dune"

    listed = admin_client.get(RESOURCES_URL).json()["resources"]
    assert body in listed


def test_admin_creates_equipment_with_minimal_body(
    admin_client: TestClient,
) -> None:
    response = admin_client.post(
        RESOURCES_URL,
        json={"type": "equipement", "name": "Perceuse fictive", "description": "Démonstration"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "active"
    assert body["capacity"] is None
    assert body["usage_info"] is None


def test_creation_accepts_limits(admin_client: TestClient) -> None:
    response = admin_client.post(
        RESOURCES_URL,
        json=_valid_room(
            name="N" * 100, description="D" * 1000, usage_info="U" * 500, capacity=1
        ),
    )
    assert response.status_code == 201
    assert response.json()["name"] == "N" * 100


def test_creation_blank_usage_info_is_stored_as_null(admin_client: TestClient) -> None:
    response = admin_client.post(RESOURCES_URL, json=_valid_room(usage_info="   "))
    assert response.status_code == 201
    assert response.json()["usage_info"] is None


def _without(field: str) -> dict[str, Any]:
    body = _valid_room()
    del body[field]
    return body


@pytest.mark.parametrize(
    ("body", "location"),
    [
        (_valid_room(name=""), "body.name"),
        (_valid_room(name="    "), "body.name"),
        (_valid_room(name="N" * 101), "body.name"),
        (_valid_room(description="D" * 1001), "body.description"),
        (_valid_room(usage_info="U" * 501), "body.usage_info"),
        (
            {"type": "equipement", "name": "Ponceuse", "description": "x", "usage_info": "y"},
            "body.usage_info",
        ),
        (
            {"type": "equipement", "name": "Ponceuse", "description": "x", "usage_info": ""},
            "body.usage_info",
        ),
        (_valid_room(capacity=0), "body.capacity"),
        (_valid_room(capacity=-3), "body.capacity"),
        (_valid_room(capacity=2.5), "body.capacity"),
        (_valid_room(capacity=2.0), "body.capacity"),
        (_valid_room(capacity="4"), "body.capacity"),
        (_valid_room(capacity=True), "body.capacity"),
        (_valid_room(capacity=2**63), "body.capacity"),
        (_valid_room(role="administrateur"), "body.role"),
        (_valid_room(status="archivee"), "body.status"),
        (_valid_room(id=999), "body.id"),
        (_valid_room(type="vehicule"), "body.type"),
        (_valid_room(name=12), "body.name"),
        (_valid_room(description=None), "body.description"),
        (_without("name"), "body.name"),
        (_without("description"), "body.description"),
        (_without("type"), "body.type"),
    ],
)
def test_creation_rejects_invalid_body(
    admin_client: TestClient, db_path: Path, body: dict[str, Any], location: str
) -> None:
    before = _count(db_path, "resource")

    error = _assert_error(admin_client.post(RESOURCES_URL, json=body), 400, "invalid_request")

    assert location in {d["location"] for d in error["erreur"]["details"]}
    assert _count(db_path, "resource") == before


@pytest.mark.parametrize(
    "kwargs",
    [
        {"content": "pas du json", "headers": {"content-type": "application/json"}},
        {"content": "[1, 2]", "headers": {"content-type": "application/json"}},
        {"content": ""},
    ],
)
def test_creation_rejects_malformed_body(
    admin_client: TestClient, kwargs: dict[str, Any]
) -> None:
    _assert_error(admin_client.post(RESOURCES_URL, **kwargs), 400, "invalid_request")


def test_creation_requires_session(anonymous_client: TestClient, db_path: Path) -> None:
    before = _count(db_path, "resource")
    _assert_error(
        anonymous_client.post(RESOURCES_URL, json=_valid_room()), 401, "not_authenticated"
    )
    assert _count(db_path, "resource") == before


def test_creation_requires_csrf_token(admin_client: TestClient, db_path: Path) -> None:
    before = _count(db_path, "resource")
    del admin_client.headers["X-CSRF-Token"]
    _assert_error(admin_client.post(RESOURCES_URL, json=_valid_room()), 403, "csrf_invalid")
    assert _count(db_path, "resource") == before


# --- Critère 5 : archivage ------------------------------------------------


def test_admin_archives_resource(
    admin_client: TestClient, app_clock, db_path: Path
) -> None:
    resource_id = _resource_id(db_path, "Salle Démo Bruyère")
    app_clock.now = FIXED_NOW.replace(hour=14, minute=30)
    before = _count(db_path, "resource")

    response = admin_client.post(_archive_url(resource_id))

    assert response.status_code == 200
    body = response.json()
    assert set(body) == PUBLIC_FIELDS
    assert body["id"] == resource_id
    assert body["status"] == "archivee"
    assert body["name"] == "Salle Démo Bruyère"
    row = _query(db_path, "SELECT * FROM resource WHERE id = ?", (resource_id,))[0]
    assert row["status"] == "archivee"
    assert row["archived_at"] == "2030-01-15T14:30:00Z"
    assert _count(db_path, "resource") == before


def test_archiving_twice_returns_conflict(admin_client: TestClient, db_path: Path) -> None:
    resource_id = _resource_id(db_path, "Machine à coudre Démo")
    assert admin_client.post(_archive_url(resource_id)).status_code == 200
    archived_at = _query(
        db_path, "SELECT archived_at FROM resource WHERE id = ?", (resource_id,)
    )[0][0]

    _assert_error(
        admin_client.post(_archive_url(resource_id)), 409, "resource_already_archived"
    )
    assert (
        _query(db_path, "SELECT archived_at FROM resource WHERE id = ?", (resource_id,))[0][0]
        == archived_at
    )


@pytest.mark.parametrize("resource_id", [999, 0, -1, 2**63, 10**30])
def test_archiving_unknown_resource_returns_not_found(
    admin_client: TestClient, resource_id: int
) -> None:
    _assert_error(admin_client.post(_archive_url(resource_id)), 404, "resource_not_found")


def test_archiving_non_numeric_id_returns_bad_request(admin_client: TestClient) -> None:
    _assert_error(admin_client.post(_archive_url("abc")), 400, "invalid_request")


def test_archiving_requires_session(anonymous_client: TestClient, db_path: Path) -> None:
    resource_id = _resource_id(db_path, "Salle Démo Azur")
    _assert_error(anonymous_client.post(_archive_url(resource_id)), 401, "not_authenticated")
    assert _query(db_path, "SELECT status FROM resource WHERE id = ?", (resource_id,))[0][0] == "active"


def test_archiving_requires_csrf_token(admin_client: TestClient, db_path: Path) -> None:
    resource_id = _resource_id(db_path, "Salle Démo Azur")
    del admin_client.headers["X-CSRF-Token"]
    _assert_error(admin_client.post(_archive_url(resource_id)), 403, "csrf_invalid")
    assert _query(db_path, "SELECT status FROM resource WHERE id = ?", (resource_id,))[0][0] == "active"


def test_created_resource_can_be_archived(admin_client: TestClient) -> None:
    created = admin_client.post(RESOURCES_URL, json=_valid_room()).json()
    response = admin_client.post(_archive_url(created["id"]))
    assert response.status_code == 200
    assert response.json()["status"] == "archivee"


# --- Critère 6 : un membre ne peut ni créer ni archiver (AC-09) -----------


@pytest.mark.parametrize(
    ("body", "headers"),
    [
        (_valid_room(), {}),
        (_valid_room(role="administrateur"), {}),
        (_valid_room(), {"X-Role": "administrateur", "X-Admin": "true"}),
        (_valid_room(role="administrateur"), {"X-User-Role": "administrateur"}),
        (_valid_room(name=""), {}),
        ({"nimporte": "quoi"}, {"X-Role": "administrateur"}),
    ],
)
def test_member_cannot_create_resource(
    member_client: TestClient, db_path: Path, body: dict[str, Any], headers: dict[str, str]
) -> None:
    before = _count(db_path, "resource")

    _assert_error(member_client.post(RESOURCES_URL, json=body, headers=headers), 403, "forbidden")

    assert _count(db_path, "resource") == before


def test_member_cannot_create_with_malformed_body(member_client: TestClient) -> None:
    _assert_error(
        member_client.post(
            RESOURCES_URL, content="pas du json", headers={"content-type": "application/json"}
        ),
        403,
        "forbidden",
    )


@pytest.mark.parametrize(
    ("body", "headers"),
    [
        (None, {}),
        ({"role": "administrateur"}, {}),
        (None, {"X-Role": "administrateur"}),
    ],
)
def test_member_cannot_archive_resource(
    member_client: TestClient,
    db_path: Path,
    body: dict[str, Any] | None,
    headers: dict[str, str],
) -> None:
    resource_id = _resource_id(db_path, "Salle Démo Azur")

    _assert_error(
        member_client.post(_archive_url(resource_id), json=body, headers=headers),
        403,
        "forbidden",
    )

    row = _query(db_path, "SELECT status, archived_at FROM resource WHERE id = ?", (resource_id,))[0]
    assert row["status"] == "active" and row["archived_at"] is None


@pytest.mark.parametrize("target", ["999", "abc"])
def test_member_gets_forbidden_before_not_found_or_validation(
    member_client: TestClient, target: str
) -> None:
    _assert_error(member_client.post(_archive_url(target)), 403, "forbidden")


# --- Critère 7 : l'archivage conserve l'historique (RG-09) ----------------


def _insert_booking(db_path: Path, resource_ids: list[int], status: str = "confirmee") -> None:
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        user_id = connection.execute(
            "SELECT id FROM user WHERE login = 'membre1'"
        ).fetchone()[0]
        admin_id = connection.execute("SELECT id FROM user WHERE login = 'admin'").fetchone()[0]
        cancelled = status == "annulee"
        cursor = connection.execute(
            "INSERT INTO booking (user_id, start_utc, end_utc, status, note, created_at, "
            "updated_at, cancelled_at, cancelled_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                user_id,
                "2030-01-10T09:00:00Z",
                "2030-01-10T09:30:00Z",
                status,
                "Note fictive",
                "2030-01-05T08:00:00Z",
                "2030-01-05T08:00:00Z",
                "2030-01-06T08:00:00Z" if cancelled else None,
                admin_id if cancelled else None,
            ),
        )
        connection.executemany(
            "INSERT INTO booking_resource (booking_id, resource_id) VALUES (?, ?)",
            [(cursor.lastrowid, resource_id) for resource_id in resource_ids],
        )
        connection.commit()
    finally:
        connection.close()


def test_archiving_keeps_bookings_and_links(admin_client: TestClient, db_path: Path) -> None:
    room_id = _resource_id(db_path, "Salle Démo Azur")
    projector_id = _resource_id(db_path, "Vidéoprojecteur Démo")
    _insert_booking(db_path, [room_id, projector_id])
    _insert_booking(db_path, [room_id], status="annulee")
    bookings_before = _count(db_path, "booking")
    links_before = _count(db_path, "booking_resource")
    room_links_before = _query(
        db_path,
        "SELECT booking_id, resource_id FROM booking_resource WHERE resource_id = ? ORDER BY booking_id",
        (room_id,),
    )
    assert bookings_before == 2 and links_before == 3 and len(room_links_before) == 2

    assert admin_client.post(_archive_url(room_id)).status_code == 200

    assert _count(db_path, "booking") == bookings_before
    assert _count(db_path, "booking_resource") == links_before
    room_links_after = _query(
        db_path,
        "SELECT booking_id, resource_id FROM booking_resource WHERE resource_id = ? ORDER BY booking_id",
        (room_id,),
    )
    assert [tuple(r) for r in room_links_after] == [tuple(r) for r in room_links_before]
    statuses = [r[0] for r in _query(db_path, "SELECT status FROM booking ORDER BY id")]
    assert statuses == ["confirmee", "annulee"]


# --- Session 13 : nom sans caractère visible refusé (retour 6) --------------


def _assert_name_empty(response) -> dict[str, Any]:
    """`400` avec le code `name_empty` sur `body.name` et un message en français."""
    error = _assert_error(response, 400)
    assert error["erreur"]["details"] == [{"location": "body.name", "type": "name_empty"}]
    assert error["erreur"]["message"].startswith("Requête invalide")
    return error


def test_retour_6_name_of_only_zero_width_spaces_is_refused(
    admin_client: TestClient, db_path: Path
) -> None:
    before = _count(db_path, "resource")

    response = admin_client.post(RESOURCES_URL, json=_valid_room(name="\u200b"))

    _assert_name_empty(response)
    assert _count(db_path, "resource") == before


# Noms sans aucun caractère visible : espaces (U+0020, U+00A0, U+3000),
# caractères de format (U+200B, U+200C, U+200D, U+2060, U+FEFF), marque
# combinante seule (U+0301) et mélanges de ces caractères.
INVISIBLE_NAMES = [
    " ",
    "\u00a0",
    "\u3000",
    " \u00a0\u3000 ",
    "\u200b",
    "\u200c",
    "\u200d",
    "\u2060",
    "\ufeff",
    "\u0301",
    "\u200b\u0301",
    " \u2060\ufeff\u00a0",
]
INVISIBLE_IDS = [
    "U+0020",
    "U+00A0",
    "U+3000",
    "espaces-mix",
    "U+200B",
    "U+200C",
    "U+200D",
    "U+2060",
    "U+FEFF",
    "U+0301",
    "U+200B+U+0301",
    "espaces+format",
]


@pytest.mark.parametrize("name", INVISIBLE_NAMES, ids=INVISIBLE_IDS)
def test_name_without_visible_character_is_refused(
    admin_client: TestClient, db_path: Path, name: str
) -> None:
    before = _count(db_path, "resource")

    response = admin_client.post(RESOURCES_URL, json=_valid_room(name=name))

    _assert_name_empty(response)
    assert _count(db_path, "resource") == before


@pytest.mark.parametrize(
    "name", ["Perceuse", "Atelier vélo", "Salle 東", "3D", "#1", "e\u0301"]
)
def test_name_with_visible_character_is_accepted(
    admin_client: TestClient, name: str
) -> None:
    response = admin_client.post(RESOURCES_URL, json=_valid_room(name=name))

    assert response.status_code == 201, response.text
    assert response.json()["name"] == name
    listed = admin_client.get(RESOURCES_URL).json()["resources"]
    assert [r["name"] for r in listed if r["id"] == response.json()["id"]] == [name]


def test_description_or_usage_info_of_only_zero_width_space_is_accepted(
    admin_client: TestClient,
) -> None:
    # La règle de visibilité ne vise que le nom (session 13, critère 4) :
    # un U+200B seul dans la description ou les informations d'usage reste
    # accepté et relu à l'identique, comme avant la session.
    response = admin_client.post(
        RESOURCES_URL, json=_valid_room(description="\u200b", usage_info="\u200b")
    )

    assert response.status_code == 201, response.text
    assert response.json()["description"] == "\u200b"
    assert response.json()["usage_info"] == "\u200b"
