"""Refus des textes invalides reçus par l'API (session 12, retours 1 et 7).

Règle (hypothèses Q1 et Q8) : tout caractère de la catégorie Unicode ``Cc``
(sauf saut de ligne, retour chariot et tabulation dans ``note`` et
``description``), tout demi-caractère de substitution isolé et tout octet
UTF-8 invalide d'un corps, d'un paramètre de requête ou d'un segment de
chemin est refusé par ``400 invalid_text``. Rien n'est nettoyé en silence.

Les dates sont fictives et l'horloge est injectée (``FIXED_NOW`` =
2030-01-15T09:00Z) : aucun test ne dépend de l'heure réelle.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.text_rules import (
    INVALID_TEXT_CODE,
    INVALID_TEXT_MESSAGE,
    find_invalid_payload_text,
    find_invalid_url_text,
    has_visible_character,
    is_valid_text,
)
from tests.conftest import DEMO_PASSWORDS

LOGIN_URL = "/api/v1/auth/login"
RESOURCES_URL = "/api/v1/resources"
BOOKINGS_URL = "/api/v1/bookings"
AVAILABILITY_URL = "/api/v1/availability"

JSON_HEADERS = {"content-type": "application/json"}

# Créneau futur valide (heure de Paris, hiver : +01:00).
START = "2030-01-20T10:00"
END = "2030-01-20T10:30"

# Caractères refusés partout (critère 3) : NUL, ESC, DEL, NEL (C1) et le
# demi-caractère de substitution isolé U+D800.
REFUSED_CHARS = ["\u0000", "\u001b", "\u007f", "\u0085", "\ud800"]
REFUSED_IDS = ["U+0000", "U+001B", "U+007F", "U+0085", "U+D800"]

# Saut de ligne, retour chariot, tabulation : admis dans note et description.
LINE_CHARS = ["\n", "\r", "\t"]
LINE_IDS = ["LF", "CR", "TAB"]


# --- Outils ---------------------------------------------------------------


def _post_json(client: TestClient, url: str, payload: Any) -> Any:
    """Envoie ``payload`` en JSON ASCII : ``\\ud800`` part en échappement JSON."""
    return client.post(url, content=json.dumps(payload), headers=JSON_HEADERS)


def _count(db_path: Path, table: str) -> int:
    # ``table`` vient d'une liste fixe du test, jamais d'une entrée externe.
    assert table in {"booking", "booking_resource", "resource", "user_session"}
    connection = sqlite3.connect(db_path)
    try:
        return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        connection.close()


def _counts(db_path: Path) -> dict[str, int]:
    return {
        table: _count(db_path, table)
        for table in ("booking", "booking_resource", "resource", "user_session")
    }


def _assert_invalid_text(response: Any, location: str | None = None) -> dict[str, Any]:
    assert response.status_code == 400, response.text
    body = response.json()
    assert set(body) == {"erreur"}
    erreur = body["erreur"]
    assert erreur["code"] == INVALID_TEXT_CODE
    assert erreur["message"] == INVALID_TEXT_MESSAGE
    # Message en français, sans la valeur reçue.
    assert erreur["message"].startswith("Texte invalide")
    assert set(erreur) <= {"code", "message", "details"}
    if location is not None:
        assert erreur["details"] == [{"location": location, "type": INVALID_TEXT_CODE}]
    return erreur


def _room(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "type": "salle",
        "name": "Salle fictive Test",
        "description": "Salle fictive pour les tests.",
        "capacity": 8,
        "usage_info": "Clé fictive à l'accueil.",
    }
    body.update(overrides)
    return body


def _booking(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {"resource_ids": [1], "start": START, "end": END, "note": "Note fictive"}
    body.update(overrides)
    return body


def _login(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {"login": "membre1", "password": DEMO_PASSWORDS["membre1"]}
    body.update(overrides)
    return body


def _inject(value: str, char: str) -> str:
    """Place ``char`` au milieu de ``value`` (jamais aux bords rognés)."""
    middle = max(1, len(value) // 2)
    return value[:middle] + char + value[middle:]


# --- Fonctions pures ------------------------------------------------------


@pytest.mark.parametrize("char", REFUSED_CHARS, ids=REFUSED_IDS)
def test_refused_characters_are_invalid(char: str) -> None:
    assert not is_valid_text(f"a{char}b")
    assert not is_valid_text(f"a{char}b", multiline=True)


@pytest.mark.parametrize(
    "codepoint", [*range(0x00, 0x20), *range(0x7F, 0xA0), 0xD800, 0xDBFF, 0xDC00, 0xDFFF]
)
def test_every_cc_and_surrogate_is_refused_outside_multiline(codepoint: int) -> None:
    assert not is_valid_text(chr(codepoint))


@pytest.mark.parametrize("char", LINE_CHARS, ids=LINE_IDS)
def test_line_characters_depend_on_multiline(char: str) -> None:
    assert is_valid_text(f"a{char}b", multiline=True)
    assert not is_valid_text(f"a{char}b")


@pytest.mark.parametrize(
    "text",
    ["", "Atelier vélo", "Salle 東", "Imprimante 3D 🖨", "a b", "�", "​", "é" * 50],
)
def test_ordinary_texts_are_valid(text: str) -> None:
    assert is_valid_text(text)
    assert is_valid_text(text, multiline=True)


def test_payload_scan_reports_first_location() -> None:
    assert find_invalid_payload_text({"a": "ok", "b": 3}) is None
    assert find_invalid_payload_text({"note": "a\nb"}, multiline_fields={"note"}) is None
    assert find_invalid_payload_text({"name": "a\nb"}, multiline_fields={"note"}) == "name"
    assert find_invalid_payload_text({"ids": [1, "x\u0000"]}) == "ids.1"
    assert find_invalid_payload_text({"x\ud800": 1}) == ""
    assert find_invalid_payload_text("a\u0000") == ""
    # Le saut de ligne n'est admis qu'au premier niveau du champ désigné.
    assert find_invalid_payload_text({"note": ["a\nb"]}, multiline_fields={"note"}) == "note.0"


@pytest.mark.parametrize(
    ("raw_path", "query_string", "expected"),
    [
        (b"/api/v1/resources", b"type=salle&include_archived=true", None),
        (b"/api/v1/r%C3%A9", b"q=%E6%9D%B1+%F0%9F%96%A8", None),
        (b"/api/v1/resources", b"type=%FF", "query.type"),
        (b"/api/v1/resources", b"type=%00", "query.type"),
        (b"/api/v1/resources", b"type=%ED%A0%80", "query.type"),
        (b"/api/v1/resources", b"a=1&start=%0A", "query.start"),
        (b"/api/v1/resources", b"%FF=1", "query"),
        (b"/api/v1/resources", b"type=\xff", "query.type"),
        (b"/api/v1/resources/%FF/archive", b"", "path"),
        (b"/api/v1/resources/%00/archive", b"", "path"),
        (b"/api/v1/bookings/%ED%A0%80/cancel", b"", "path"),
    ],
)
def test_url_scan(raw_path: bytes, query_string: bytes, expected: str | None) -> None:
    assert find_invalid_url_text(raw_path, query_string) == expected


# --- Retour 1 : note avec NUL (critère 1) ---------------------------------


def test_retour_1_note_with_nul_is_refused(member_client: TestClient, db_path: Path) -> None:
    before = _count(db_path, "booking")

    response = member_client.post(BOOKINGS_URL, json=_booking(note="a\u0000b"))

    _assert_invalid_text(response, "body.note")
    assert _count(db_path, "booking") == before
    # Le créneau reste libre : la même demande sans NUL aboutit.
    assert member_client.post(BOOKINGS_URL, json=_booking(note="ab")).status_code == 201


# --- Retour 7 : identifiant avec U+D800 (critère 2) -----------------------


def test_retour_7_login_with_lone_surrogate_is_refused(
    anonymous_client: TestClient, db_path: Path
) -> None:
    before = _count(db_path, "user_session")
    existing = anonymous_client.post(
        LOGIN_URL,
        content='{"login": "membre1\\ud800", "password": "plume-orange-17"}',
        headers=JSON_HEADERS,
    )
    unknown = anonymous_client.post(
        LOGIN_URL,
        content='{"login": "inconnu-fictif\\ud800", "password": "plume-orange-17"}',
        headers=JSON_HEADERS,
    )

    _assert_invalid_text(existing, "body.login")
    assert existing.content == unknown.content
    assert "set-cookie" not in existing.headers
    assert _count(db_path, "user_session") == before


def test_login_is_checked_before_account_lookup(
    anonymous_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import auth

    def _forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("recherche du compte avant le contrôle du texte")

    monkeypatch.setattr(auth, "_find_user", _forbidden)
    response = _post_json(anonymous_client, LOGIN_URL, _login(password="x\u0000y"))
    _assert_invalid_text(response, "body.password")


# --- Tous les champs texte des trois routes POST (critère 3) --------------


@pytest.mark.parametrize("char", REFUSED_CHARS, ids=REFUSED_IDS)
@pytest.mark.parametrize("field", ["login", "password"])
def test_login_fields_refuse_invalid_text(
    anonymous_client: TestClient, db_path: Path, field: str, char: str
) -> None:
    before = _counts(db_path)
    payload = _login()
    payload[field] = _inject(payload[field], char)

    response = _post_json(anonymous_client, LOGIN_URL, payload)

    _assert_invalid_text(response, f"body.{field}")
    assert _counts(db_path) == before


@pytest.mark.parametrize("char", REFUSED_CHARS, ids=REFUSED_IDS)
@pytest.mark.parametrize("field", ["type", "name", "description", "usage_info"])
def test_resource_fields_refuse_invalid_text(
    admin_client: TestClient, db_path: Path, field: str, char: str
) -> None:
    before = _counts(db_path)
    payload = _room()
    payload[field] = _inject(payload[field], char)

    response = _post_json(admin_client, RESOURCES_URL, payload)

    _assert_invalid_text(response, f"body.{field}")
    assert _counts(db_path) == before


@pytest.mark.parametrize("char", REFUSED_CHARS, ids=REFUSED_IDS)
@pytest.mark.parametrize("field", ["start", "end", "note"])
def test_booking_fields_refuse_invalid_text(
    member_client: TestClient, db_path: Path, field: str, char: str
) -> None:
    before = _counts(db_path)
    payload = _booking()
    payload[field] = _inject(payload[field], char)

    response = _post_json(member_client, BOOKINGS_URL, payload)

    _assert_invalid_text(response, f"body.{field}")
    assert _counts(db_path) == before


@pytest.mark.parametrize("char", REFUSED_CHARS, ids=REFUSED_IDS)
def test_invalid_text_in_unknown_field_name_is_refused(
    admin_client: TestClient, member_client: TestClient, char: str
) -> None:
    room = _room()
    room[f"x{char}"] = "valeur"
    _assert_invalid_text(_post_json(admin_client, RESOURCES_URL, room), "body")
    booking = _booking()
    booking[f"x{char}"] = "valeur"
    _assert_invalid_text(_post_json(member_client, BOOKINGS_URL, booking), "body")


def test_invalid_text_wins_over_other_body_errors(
    member_client: TestClient, admin_client: TestClient
) -> None:
    # Le contrôle du texte passe avant les autres validations du corps.
    response = _post_json(
        member_client, BOOKINGS_URL, {"resource_ids": [], "start": "x", "note": "a\u0000"}
    )
    _assert_invalid_text(response, "body.note")
    response = _post_json(admin_client, RESOURCES_URL, {"type": "equipement", "name": "\u0085"})
    _assert_invalid_text(response, "body.name")
    response = _post_json(member_client, BOOKINGS_URL, ["a\u0000"])
    _assert_invalid_text(response, "body.0")


# --- Saut de ligne, retour chariot, tabulation (critère 4) ---------------


@pytest.mark.parametrize("char", LINE_CHARS, ids=LINE_IDS)
def test_line_characters_accepted_in_note(member_client: TestClient, char: str) -> None:
    note = f"Ligne fictive 1{char}Ligne fictive 2"

    response = _post_json(member_client, BOOKINGS_URL, _booking(note=note))

    assert response.status_code == 201, response.text
    assert response.json()["note"] == note
    listed = member_client.get(BOOKINGS_URL).json()["items"]
    assert [item["note"] for item in listed if item["id"] == response.json()["id"]] == [note]


@pytest.mark.parametrize("char", LINE_CHARS, ids=LINE_IDS)
def test_line_characters_accepted_in_description(admin_client: TestClient, char: str) -> None:
    description = f"Description fictive{char}sur deux lignes"

    response = _post_json(admin_client, RESOURCES_URL, _room(description=description))

    assert response.status_code == 201, response.text
    assert response.json()["description"] == description
    listed = admin_client.get(RESOURCES_URL).json()["resources"]
    assert [r["description"] for r in listed if r["id"] == response.json()["id"]] == [description]


@pytest.mark.parametrize("char", LINE_CHARS, ids=LINE_IDS)
def test_line_characters_refused_in_other_fields(
    anonymous_client: TestClient,
    admin_client: TestClient,
    member_client: TestClient,
    db_path: Path,
    char: str,
) -> None:
    before = _counts(db_path)
    cases: list[tuple[TestClient, str, dict[str, Any], str]] = []
    for field in ("login", "password"):
        payload = _login()
        payload[field] = _inject(payload[field], char)
        cases.append((anonymous_client, LOGIN_URL, payload, field))
    for field in ("type", "name", "usage_info"):
        payload = _room()
        payload[field] = _inject(payload[field], char)
        cases.append((admin_client, RESOURCES_URL, payload, field))
    for field in ("start", "end"):
        payload = _booking()
        payload[field] = _inject(payload[field], char)
        cases.append((member_client, BOOKINGS_URL, payload, field))

    for client, url, payload, field in cases:
        _assert_invalid_text(_post_json(client, url, payload), f"body.{field}")
    assert _counts(db_path) == before


# --- Corps qui n'est pas de l'UTF-8 (critère 5) ---------------------------


def test_non_utf8_body_is_refused_on_login(anonymous_client: TestClient, db_path: Path) -> None:
    before = _count(db_path, "user_session")
    response = anonymous_client.post(
        LOGIN_URL, content=b'{"login": "membre1\xff", "password": "x"}', headers=JSON_HEADERS
    )
    _assert_invalid_text(response, "body")
    assert _count(db_path, "user_session") == before


@pytest.mark.parametrize(
    "raw",
    [b'{"type": "salle", "name": "\xff", "description": "d"}', b"\xff", b"\xed\xa0\x80"],
)
def test_non_utf8_body_is_refused_on_resources(
    admin_client: TestClient, db_path: Path, raw: bytes
) -> None:
    before = _count(db_path, "resource")
    response = admin_client.post(RESOURCES_URL, content=raw, headers=JSON_HEADERS)
    _assert_invalid_text(response, "body")
    assert _count(db_path, "resource") == before


def test_non_utf8_body_is_refused_on_bookings(member_client: TestClient, db_path: Path) -> None:
    before = _count(db_path, "booking")
    raw = (
        b'{"resource_ids": [1], "start": "2030-01-20T10:00", '
        b'"end": "2030-01-20T10:30", "note": "\xff"}'
    )
    response = member_client.post(BOOKINGS_URL, content=raw, headers=JSON_HEADERS)
    _assert_invalid_text(response, "body")
    assert _count(db_path, "booking") == before


def test_access_control_still_comes_before_invalid_text(
    anonymous_client: TestClient, member_client: TestClient
) -> None:
    # Ordre documenté : session (401), jeton anti-CSRF et rôle (403), puis 400.
    bad = b'{"name": "\xff"}'
    response = anonymous_client.post(RESOURCES_URL, content=bad, headers=JSON_HEADERS)
    assert response.status_code == 401
    response = member_client.post(RESOURCES_URL, content=bad, headers=JSON_HEADERS)
    assert response.json()["erreur"]["code"] == "forbidden"
    response = member_client.post(
        RESOURCES_URL, json=_room(name="a\u0000b")
    )
    assert response.json()["erreur"]["code"] == "forbidden"
    response = member_client.post(
        BOOKINGS_URL, content=bad, headers={**JSON_HEADERS, "X-CSRF-Token": "faux"}
    )
    assert response.json()["erreur"]["code"] == "csrf_invalid"
    response = anonymous_client.get(f"{RESOURCES_URL}?type=%FF")
    assert response.status_code == 401
    response = anonymous_client.post(f"{BOOKINGS_URL}/%FF/cancel")
    assert response.status_code == 401
    response = member_client.post(f"{RESOURCES_URL}/%FF/archive")
    assert response.json()["erreur"]["code"] == "forbidden"


# --- Paramètres de requête et segments de chemin (critère 6) -------------


QUERY_VALUES = ["%00", "%FF", "%ED%A0%80"]
QUERY_URLS = [
    f"{AVAILABILITY_URL}?start=2030-01-20T08:00&end=2030-01-20T22:00&type=salle{{value}}",
    f"{AVAILABILITY_URL}?start={{value}}&end=2030-01-20T22:00",
    f"{RESOURCES_URL}?type={{value}}",
    f"{RESOURCES_URL}?type=salle&include_archived=true{{value}}",
    f"{BOOKINGS_URL}?status={{value}}",
    f"{BOOKINGS_URL}?start=2030-01-20T08:00{{value}}&end=2030-01-20T22:00",
]


@pytest.mark.parametrize("value", QUERY_VALUES)
@pytest.mark.parametrize("template", QUERY_URLS)
def test_invalid_query_parameter_is_refused(
    admin_client: TestClient, member_client: TestClient, template: str, value: str
) -> None:
    url = template.format(value=value)
    for client in (admin_client, member_client):
        erreur = _assert_invalid_text(client.get(url))
        assert len(erreur["details"]) == 1
        assert erreur["details"][0]["location"].startswith("query.")


@pytest.mark.parametrize("value", ["%FF", "%00", "%ED%A0%80"])
def test_invalid_path_segment_is_refused(
    admin_client: TestClient, member_client: TestClient, db_path: Path, value: str
) -> None:
    before = _counts(db_path)
    _assert_invalid_text(admin_client.post(f"{RESOURCES_URL}/{value}/archive"), "path")
    _assert_invalid_text(member_client.post(f"{BOOKINGS_URL}/{value}/cancel"), "path")
    _assert_invalid_text(admin_client.post(f"{BOOKINGS_URL}/{value}/cancel"), "path")
    assert _counts(db_path) == before


def test_valid_percent_encoded_query_still_reaches_the_route(member_client: TestClient) -> None:
    # Un texte UTF-8 valide mais inattendu garde son erreur habituelle.
    response = member_client.get(f"{RESOURCES_URL}?type=v%C3%A9lo")
    assert response.status_code == 400
    assert response.json()["erreur"]["code"] == "invalid_request"
    response = member_client.get(f"{RESOURCES_URL}?type=salle")
    assert response.status_code == 200


def test_invalid_query_on_login_is_refused(anonymous_client: TestClient) -> None:
    response = anonymous_client.post(f"{LOGIN_URL}?x=%FF", json=_login())
    _assert_invalid_text(response, "query.x")
    assert "set-cookie" not in response.headers


def test_invalid_url_without_route_is_not_found(member_client: TestClient) -> None:
    response = member_client.get("/api/v1/inexistante/%FF")
    assert response.status_code == 404


# --- Aucun nettoyage silencieux (critère 7) -------------------------------


def test_valid_texts_are_read_back_as_sent(
    admin_client: TestClient, member_client: TestClient
) -> None:
    name = "Salle fictive « Ω » n° 2 – étage"
    description = "Première ligne\r\nSeconde ligne\tavec tabulation ·   fin"
    usage_info = "Badge fictif : 12 € — rendre à l'accueil 😀"
    created = _post_json(
        admin_client,
        RESOURCES_URL,
        _room(name=f"  {name}  ", description=f"\n{description}\n", usage_info=usage_info),
    )
    assert created.status_code == 201, created.text
    resource = created.json()
    # Seul le rognage des espaces de début et de fin, déjà en place, s'applique.
    assert (resource["name"], resource["description"], resource["usage_info"]) == (
        name,
        description,
        usage_info,
    )
    listed = admin_client.get(RESOURCES_URL).json()["resources"]
    assert [r for r in listed if r["id"] == resource["id"]] == [resource]

    note = "Note fictive\nsur deux lignes\tet tabulation, « guillemets » 東 🖨"
    booked = _post_json(
        member_client, BOOKINGS_URL, _booking(resource_ids=[resource["id"]], note=note)
    )
    assert booked.status_code == 201, booked.text
    assert booked.json()["note"] == note
    items = member_client.get(BOOKINGS_URL).json()["items"]
    assert [item["note"] for item in items if item["id"] == booked.json()["id"]] == [note]


def test_refused_texts_add_no_row(
    anonymous_client: TestClient,
    admin_client: TestClient,
    member_client: TestClient,
    db_path: Path,
) -> None:
    before = _counts(db_path)
    _assert_invalid_text(_post_json(member_client, BOOKINGS_URL, _booking(note="a\u001bb")))
    _assert_invalid_text(_post_json(admin_client, RESOURCES_URL, _room(name="a\u007fb")))
    _assert_invalid_text(_post_json(admin_client, RESOURCES_URL, _room(description="a\u0085b")))
    _assert_invalid_text(_post_json(admin_client, RESOURCES_URL, _room(usage_info="a\ud800b")))
    _assert_invalid_text(_post_json(anonymous_client, LOGIN_URL, _login(login="mem\u0000bre1")))
    assert _counts(db_path) == before


@pytest.mark.parametrize("char", ["\u0085", "\u001c", "\u001f"], ids=["NEL", "FS", "US"])
def test_strippable_control_character_at_edge_is_refused(
    member_client: TestClient, admin_client: TestClient, char: str
) -> None:
    # ``str.strip`` enlèverait ces caractères : ils sont refusés, pas rognés.
    _assert_invalid_text(_post_json(member_client, BOOKINGS_URL, _booking(note=f"note{char}")))
    _assert_invalid_text(_post_json(admin_client, RESOURCES_URL, _room(name=f"{char}Salle")))


# --- Noms accentués et non latins (critère 8) -----------------------------


@pytest.mark.parametrize("name", ["Atelier vélo", "Salle 東", "Imprimante 3D 🖨"])
def test_accented_and_non_latin_names_are_accepted(admin_client: TestClient, name: str) -> None:
    response = admin_client.post(RESOURCES_URL, json=_room(name=name))

    assert response.status_code == 201, response.text
    assert response.json()["name"] == name
    listed = admin_client.get(RESOURCES_URL).json()["resources"]
    assert [r["name"] for r in listed if r["id"] == response.json()["id"]] == [name]


# --- Jamais de 500 --------------------------------------------------------


def test_no_internal_error_on_any_invalid_text(auth_app: FastAPI) -> None:
    from tests.conftest import login_client

    with TestClient(auth_app, raise_server_exceptions=False) as admin:
        login_client(admin, "admin")
        for char in REFUSED_CHARS:
            for field in ("type", "name", "description", "usage_info"):
                payload = _room()
                payload[field] = _inject(payload[field], char)
                assert _post_json(admin, RESOURCES_URL, payload).status_code == 400
            for field in ("start", "end", "note"):
                payload = _booking()
                payload[field] = _inject(payload[field], char)
                assert _post_json(admin, BOOKINGS_URL, payload).status_code == 400
        for raw in (b"\xff", b'{"login": "\xed\xa0\x80"}'):
            for url in (LOGIN_URL, RESOURCES_URL, BOOKINGS_URL):
                assert admin.post(url, content=raw, headers=JSON_HEADERS).status_code == 400


# --- Intergiciel ----------------------------------------------------------


@pytest.mark.parametrize(
    ("scope_extra", "expected"),
    [
        ({"raw_path": b"/api/v1/resources/%FF/archive", "query_string": b""}, "path"),
        ({"raw_path": b"/api/v1/resources", "query_string": b"type=%00"}, "query.type"),
        ({"raw_path": b"/api/v1/resources", "query_string": b"type=salle"}, None),
        # Sans ``raw_path`` : le chemin décodé par le serveur est contrôlé.
        ({"path": "/api/v1/a\u0000b", "query_string": b""}, "path"),
        ({"path": "/api/v1/resources", "query_string": b""}, None),
    ],
)
def test_middleware_marks_scope(scope_extra: dict[str, Any], expected: str | None) -> None:
    import asyncio

    from app.text_rules import InvalidTextMiddleware, url_invalid_text_location

    seen: list[Any] = []

    async def inner(scope: Any, receive: Any, send: Any) -> None:
        seen.append(url_invalid_text_location(scope))

    scope = {"type": "http", "path": "/api/v1/resources", **scope_extra}
    asyncio.run(InvalidTextMiddleware(inner)(scope, None, None))
    assert seen == [expected]


# --- Session 13 : visibilité d'un nom de ressource (retour 6) -------------


# Textes contenant au moins un caractère visible : lettre, chiffre,
# ponctuation ou symbole Unicode (catégories L*, N*, P*, S*).
@pytest.mark.parametrize(
    "text",
    [
        "Perceuse",
        "Atelier vélo",
        "Salle 東",
        "3D",
        "#1",
        "e\u0301",
        "Imprimante 3D 🖨",
        "a b",
        "Salle\u200bn°1",  # U+200B au milieu, mais un glyphe visible ailleurs
    ],
)
def test_text_with_a_visible_character(text: str) -> None:
    assert has_visible_character(text)


# Textes sans aucun caractère visible : vide, espaces (U+0020, U+00A0,
# U+3000), caractères de format (U+200B à U+200D, U+2060, U+FEFF), marque
# combinante seule (U+0301) et mélanges.
@pytest.mark.parametrize(
    "text",
    [
        "",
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
    ],
    ids=[
        "vide",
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
    ],
)
def test_text_without_any_visible_character(text: str) -> None:
    assert not has_visible_character(text)
