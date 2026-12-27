"""Tests d'acceptation de bout en bout (session 11) : AC-02 à AC-11.

Chaque test enchaîne les rôles réels de l'application en se connectant avec
les comptes de démonstration documentés dans le README (``membre1``,
``membre2``, ``admin`` — voir ``tests/conftest.py``), sur une base SQLite
temporaire neuve (fixture ``db_path`` commune à tous les tests).

L'horloge est injectée (``FIXED_NOW`` = 2030-01-15T09:00Z, soit 10 h 00 à
Paris en hiver) : aucun test ne dépend de l'heure réelle. Les créneaux
fictifs utilisés sont en juin 2030 (heure d'été, +02:00) ou le 15 janvier
2030 à partir de 10 h 00, heure de Paris.

Trois tests complètent les scénarios d'acceptation :

- ``test_api_doc_lists_every_api_v1_route_of_the_app`` compare la liste des
  routes servies sous ``/api/v1`` par ``app.main:app`` aux titres de route
  de ``docs/API.md`` (critère 5 de la session) ;
- ``test_ci_publishes_junit_artifact_named_junit`` vérifie que le workflow
  CI publie l'artefact ``junit`` (AC-13) ;
- ``test_tracabilite_matrix_covers_every_ac_and_rg`` vérifie que
  ``docs/TRACABILITE.md`` couvre AC-01 à AC-13 et RG-01 à RG-10 (critère 2) ;
- ``test_tracabilite_retour_rows_cover_r01_to_r10_and_cited_tests_exist``
  vérifie que la section « Retours de la livraison 1 » de
  ``docs/TRACABILITE.md`` couvre R-01 à R-10, chaque ligne citant une session
  S-12 à S-18 et au moins un test dont la fonction existe dans le fichier
  cité (session 19).
"""

from __future__ import annotations

import ast
import re
import sqlite3
import threading
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import bookings
from app.config import REPO_ROOT
from app.db import connect, init_db
from app.main import create_app
from tests.conftest import DEMO_PASSWORDS, login_client

BOOKINGS_URL = "/api/v1/bookings"
RESOURCES_URL = "/api/v1/resources"

# Créneau fictif en heure d'été (Paris +02:00), bien après FIXED_NOW.
SLOT = {"start": "2030-06-03T10:00", "end": "2030-06-03T10:30"}
# Créneau du jour même, strictement après FIXED_NOW (10 h 00 à Paris) :
# annulable tant que l'horloge injectée n'a pas atteint son début.
TODAY_SLOT = {"start": "2030-01-15T10:30", "end": "2030-01-15T11:00"}


# --- Outils ---------------------------------------------------------------


def _error(response: Any) -> dict[str, Any]:
    """Corps d'erreur stable, sans détail interne."""
    body = response.json()
    assert set(body) == {"erreur"}, body
    erreur = body["erreur"]
    assert set(erreur) <= {"code", "message", "details", "correlation_id"}, erreur
    assert isinstance(erreur["code"], str) and erreur["code"]
    assert isinstance(erreur["message"], str) and erreur["message"]
    text = response.text
    for forbidden in ("Traceback", "ValidationError", "pydantic", "Internal Server Error"):
        assert forbidden not in text, forbidden
    return erreur


def _expect_error(response: Any, status: int, code: str) -> dict[str, Any]:
    assert response.status_code == status, response.text
    erreur = _error(response)
    assert erreur["code"] == code, erreur
    return erreur


def _book(
    client: TestClient,
    resource_ids: list[int],
    slot: dict[str, str],
    note: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"resource_ids": resource_ids, **slot}
    if note is not None:
        payload["note"] = note
    response = client.post(BOOKINGS_URL, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _counts(db_path: Path) -> tuple[int, int]:
    """Nombre de réservations et de liaisons en base."""
    connection = connect(db_path)
    try:
        return (
            connection.execute("SELECT COUNT(*) FROM booking").fetchone()[0],
            connection.execute("SELECT COUNT(*) FROM booking_resource").fetchone()[0],
        )
    finally:
        connection.close()


def _all_keys(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _all_keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from _all_keys(item)


# --- AC-02 : données de démonstration, une seule fois, jamais réinitialisées


def test_ac_02_demo_data_seeded_once_and_kept_across_restarts(
    db_path: Path,
    fixed_clock,
    auth_app: FastAPI,
    app_clock,
    member_client: TestClient,
    admin_client: TestClient,
) -> None:
    # Sur une base neuve, les comptes du README permettent de se connecter
    # et le catalogue de démonstration est présent.
    me = admin_client.get("/api/v1/auth/me").json()["user"]
    assert me == {
        "id": me["id"],
        "login": "admin",
        "display_name": "Alex Démo (administration)",
        "role": "administrateur",
    }
    resources = admin_client.get(RESOURCES_URL).json()["resources"]
    assert len(resources) == 6
    assert all(resource["status"] == "active" for resource in resources)

    # Une réservation est créée avant le « redémarrage ».
    booking = _book(member_client, [1], SLOT, note="avant redémarrage")

    # Réinitialisation manuelle du moteur : aucune migration n'est réappliquée.
    assert init_db(db_path, clock=fixed_clock) == []
    connection = connect(db_path)
    try:
        assert connection.execute("SELECT COUNT(*) FROM user").fetchone()[0] == 3
        assert connection.execute("SELECT COUNT(*) FROM resource").fetchone()[0] == 6
        assert connection.execute("SELECT COUNT(*) FROM booking").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM booking_resource").fetchone()[0] == 1
        logins = [
            row["login"]
            for row in connection.execute("SELECT login FROM user ORDER BY id")
        ]
        assert logins == ["membre1", "membre2", "admin"]
        for row in connection.execute("SELECT password_hash FROM user"):
            assert row["password_hash"].startswith("scrypt$")
    finally:
        connection.close()

    # Nouveau démarrage de l'application sur la même base : rien n'est
    # dupliqué, la réservation enregistrée est toujours là.
    with TestClient(create_app(clock=app_clock)) as restarted:
        admin = login_client(restarted, "admin")
        assert len(admin.get(RESOURCES_URL).json()["resources"]) == 6
        listed = admin.get(BOOKINGS_URL).json()
        assert listed["total"] == 1
        assert listed["items"][0]["id"] == booking["id"]
        assert listed["items"][0]["status"] == "confirmee"


# --- AC-03 : visiteur non connecté -----------------------------------------


def test_ac_03_anonymous_cannot_read_bookings_nor_call_protected_routes(
    anonymous_client: TestClient,
) -> None:
    # La route de santé est publique et ne renvoie aucune donnée utilisateur.
    response = anonymous_client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

    protected: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", BOOKINGS_URL, None),
        ("GET", RESOURCES_URL, None),
        ("GET", "/api/v1/availability?start=2030-06-03T08:00&end=2030-06-03T22:00", None),
        ("GET", "/api/v1/auth/me", None),
        ("POST", BOOKINGS_URL, {"resource_ids": [1], **SLOT}),
        ("POST", RESOURCES_URL, {"type": "salle", "name": "Salle fictive", "description": "x"}),
        ("POST", f"{BOOKINGS_URL}/1/cancel", None),
        ("POST", "/api/v1/auth/logout", None),
    ]
    for method, url, body in protected:
        _expect_error(anonymous_client.request(method, url, json=body), 401, "not_authenticated")

    # Mauvais mot de passe : même 401, sans dire lequel des deux est faux.
    _expect_error(
        anonymous_client.post(
            "/api/v1/auth/login",
            json={"login": "membre1", "password": "mot-de-passe-faux"},
        ),
        401,
        "invalid_credentials",
    )


# --- AC-04 : ressources actives et disponibilité, sans révéler les réservants


def test_ac_04_availability_on_valid_period_without_revealing_reservants(
    member_client: TestClient,
    other_member_client: TestClient,
) -> None:
    _book(member_client, [1], SLOT, note="note fictive ac04 zeta-7f3a")

    resources = other_member_client.get(RESOURCES_URL).json()["resources"]
    assert len(resources) == 6
    assert all(resource["status"] == "active" for resource in resources)

    response = other_member_client.get(
        "/api/v1/availability?start=2030-06-03T08:00&end=2030-06-03T22:00"
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    azur = next(item for item in payload["resources"] if item["id"] == 1)
    assert azur["busy"] == [
        {"start": "2030-06-03T10:00:00+02:00", "end": "2030-06-03T10:30:00+02:00"}
    ]
    # Ni réservant ni note dans la réponse (RG-06).
    forbidden_keys = {"user", "user_id", "login", "display_name", "note"}
    assert not (forbidden_keys & set(_all_keys(payload)))
    assert "zeta-7f3a" not in response.text
    assert "Camille" not in response.text

    # Le filtre par type fonctionne sur la même période valide.
    salles = other_member_client.get(
        "/api/v1/availability?start=2030-06-03T08:00&end=2030-06-03T22:00&type=salle"
    ).json()
    assert {item["type"] for item in salles["resources"]} == {"salle"}


# --- AC-05 : demande multi-ressources atomique ------------------------------


def test_ac_05_multi_resource_booking_creates_one_booking_with_all_links(
    member_client: TestClient,
    db_path: Path,
) -> None:
    booking = _book(member_client, [1, 4, 5], SLOT, note="atelier fictif")
    assert booking["status"] == "confirmee"
    assert sorted(item["id"] for item in booking["resources"]) == [1, 4, 5]

    # Une seule réservation et toutes ses liaisons, dans une transaction.
    connection = connect(db_path)
    try:
        assert connection.execute("SELECT COUNT(*) FROM booking").fetchone()[0] == 1
        row = connection.execute(
            "SELECT id, user_id, status, note FROM booking"
        ).fetchone()
        assert row["status"] == "confirmee"
        assert row["note"] == "atelier fictif"
        links = connection.execute(
            "SELECT resource_id FROM booking_resource WHERE booking_id = ? ORDER BY resource_id",
            (row["id"],),
        ).fetchall()
        assert [link["resource_id"] for link in links] == [1, 4, 5]
        author = connection.execute(
            "SELECT login FROM user WHERE id = ?", (row["user_id"],)
        ).fetchone()
        assert author["login"] == "membre1"
    finally:
        connection.close()


# --- AC-06 : conflit explicite, aucune écriture partielle ------------------


def test_ac_06_conflict_on_occupied_resource_leaves_no_partial_write(
    member_client: TestClient,
    other_member_client: TestClient,
    db_path: Path,
) -> None:
    _book(member_client, [1], SLOT)

    # membre2 demande [1, 2] sur le même créneau : conflit explicite sur la
    # ressource occupée, sans révéler l'autre réservation.
    response = other_member_client.post(
        BOOKINGS_URL, json={"resource_ids": [1, 2], **SLOT}
    )
    erreur = _expect_error(response, 409, "booking_conflict")
    assert erreur["details"] == {"resource_ids": [1]}
    assert "Camille" not in response.text and "note" not in response.text

    # Aucune réservation ni liaison partielle ne subsiste.
    assert _counts(db_path) == (1, 1)

    # Bornes semi-ouvertes : le créneau suivant reste réservable.
    _book(other_member_client, [1], {"start": "2030-06-03T10:30", "end": "2030-06-03T11:00"})
    assert _counts(db_path) == (2, 2)


# --- AC-07 : deux demandes concurrentes incompatibles -----------------------


def test_ac_07_concurrent_incompatible_requests_cannot_both_succeed(
    auth_app: FastAPI,
    db_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with TestClient(auth_app) as first, TestClient(auth_app) as second:
        clients = (login_client(first, "membre1"), login_client(second, "membre2"))
        original_open = bookings._open
        for hour in (9, 10, 11):
            # Les deux connexions sont ouvertes en même temps avant que
            # l'une ou l'autre n'entame sa transaction BEGIN IMMEDIATE.
            barrier = threading.Barrier(2, timeout=10.0)
            opened: list[sqlite3.Connection] = []

            def synchronized_open(request: Any, _original=original_open) -> sqlite3.Connection:
                connection = _original(request)
                opened.append(connection)
                barrier.wait()
                return connection

            monkeypatch.setattr(bookings, "_open", synchronized_open)
            payload = {
                "resource_ids": [1],
                "start": f"2030-06-04T{hour:02d}:00",
                "end": f"2030-06-04T{hour:02d}:30",
            }
            responses: list[Any] = [None, None]

            def worker(index: int) -> None:
                responses[index] = clients[index].post(BOOKINGS_URL, json=payload)

            threads = [threading.Thread(target=worker, args=(index,)) for index in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=30)
                assert not thread.is_alive(), "requête concurrente bloquée"
            assert all(response is not None for response in responses)
            assert len(opened) == 2 and opened[0] is not opened[1]
            # Exactement une des deux demandes incompatibles réussit.
            assert sorted(response.status_code for response in responses) == [201, 409]
            loser = next(response for response in responses if response.status_code == 409)
            _expect_error(loser, 409, "booking_conflict")
        # Trois créneaux, trois réservations : jamais deux sur le même.
        assert _counts(db_path) == (3, 3)


# --- AC-08 : cloisonnement membre / administrateur ----------------------------


def test_ac_08_member_sees_only_own_bookings_admin_filters_everything(
    member_client: TestClient,
    other_member_client: TestClient,
    admin_client: TestClient,
) -> None:
    first = _book(member_client, [1], SLOT, note="note fictive ac08")
    _book(member_client, [2], {"start": "2030-06-04T14:00", "end": "2030-06-04T14:30"})

    # membre2 ne voit aucune des réservations de membre1.
    listed = other_member_client.get(BOOKINGS_URL).json()
    assert listed["total"] == 0
    assert listed["items"] == []

    # ... et ne peut pas annuler celle d'autrui : 404, existence non révélée.
    _expect_error(
        other_member_client.post(f"{BOOKINGS_URL}/{first['id']}/cancel"),
        404,
        "booking_not_found",
    )

    # L'administrateur consulte toutes les réservations, auteur affiché.
    everything = admin_client.get(BOOKINGS_URL).json()
    assert everything["total"] == 2
    item = next(entry for entry in everything["items"] if entry["id"] == first["id"])
    assert item["user"]["display_name"] == "Camille Démo"
    assert item["note"] == "note fictive ac08"

    # Filtres : ressource, état, période.
    by_resource = admin_client.get(f"{BOOKINGS_URL}?resource_id=1").json()
    assert [entry["id"] for entry in by_resource["items"]] == [first["id"]]
    by_status = admin_client.get(f"{BOOKINGS_URL}?status=confirmee").json()
    assert by_status["total"] == 2
    by_period = admin_client.get(
        f"{BOOKINGS_URL}?start=2030-06-03T00:00&end=2030-06-04T00:00"
    ).json()
    assert [entry["id"] for entry in by_period["items"]] == [first["id"]]


# --- AC-09 : actions d'administration refusées par l'API ----------------------


def test_ac_09_admin_actions_stay_refused_by_api_even_called_directly(
    auth_app: FastAPI,
    member_client: TestClient,
    admin_client: TestClient,
) -> None:
    valid_resource = {"type": "salle", "name": "Salle fictive", "description": "Test"}
    # Création, archivage et liste des archivées refusés à un membre,
    # même en ajoutant un champ « role » ou un en-tête forgé.
    forged_body = {**valid_resource, "role": "administrateur"}
    _expect_error(member_client.post(RESOURCES_URL, json=forged_body), 403, "forbidden")
    _expect_error(
        member_client.post(
            RESOURCES_URL, json=valid_resource, headers={"X-Role": "administrateur"}
        ),
        403,
        "forbidden",
    )
    _expect_error(member_client.post(f"{RESOURCES_URL}/1/archive"), 403, "forbidden")
    _expect_error(
        member_client.get(f"{RESOURCES_URL}?include_archived=true"), 403, "forbidden"
    )

    # Membre authentifié mais sans jeton anti-CSRF : 403 csrf_invalid.
    with TestClient(auth_app) as raw:
        login = raw.post(
            "/api/v1/auth/login",
            json={"login": "membre2", "password": DEMO_PASSWORDS["membre2"]},
        )
        assert login.status_code == 200, login.text
        _expect_error(raw.post(RESOURCES_URL, json=valid_resource), 403, "csrf_invalid")

    # Contrôle positif : l'administrateur, lui, peut créer une ressource.
    created = admin_client.post(RESOURCES_URL, json=valid_resource)
    assert created.status_code == 201, created.text
    assert created.json()["status"] == "active"


# --- AC-10 : ressource archivée ----------------------------------------------


def test_ac_10_archived_resource_not_bookable_and_history_kept_for_admin(
    member_client: TestClient,
    admin_client: TestClient,
) -> None:
    booking = _book(member_client, [6], SLOT)

    archived = admin_client.post(f"{RESOURCES_URL}/6/archive")
    assert archived.status_code == 200, archived.text
    assert archived.json()["status"] == "archivee"

    # Elle ne peut plus être réservée à l'avenir.
    future = {"start": "2030-06-05T10:00", "end": "2030-06-05T10:30"}
    erreur = _expect_error(
        member_client.post(BOOKINGS_URL, json={"resource_ids": [6], **future}),
        409,
        "resource_archived",
    )
    assert erreur["details"] == {"resource_ids": [6]}

    # Elle disparaît de la liste active et de la disponibilité.
    active = member_client.get(RESOURCES_URL).json()["resources"]
    assert len(active) == 5
    assert all(item["id"] != 6 for item in active)
    availability = member_client.get(
        "/api/v1/availability?start=2030-06-03T08:00&end=2030-06-03T22:00"
    ).json()
    assert all(item["id"] != 6 for item in availability["resources"])

    # Son historique reste consultable par l'administrateur.
    with_archived = admin_client.get(f"{RESOURCES_URL}?include_archived=true").json()["resources"]
    assert next(item for item in with_archived if item["id"] == 6)["status"] == "archivee"
    history = admin_client.get(f"{BOOKINGS_URL}?resource_id=6").json()
    assert [entry["id"] for entry in history["items"]] == [booking["id"]]

    # Double archivage : état incompatible, code documenté.
    _expect_error(admin_client.post(f"{RESOURCES_URL}/6/archive"), 409, "resource_already_archived")


# --- AC-11 : erreurs documentées, sans détail interne -----------------------


def test_ac_11_invalid_inputs_unknown_ids_and_states_give_documented_errors(
    auth_app: FastAPI,
    member_client: TestClient,
    other_member_client: TestClient,
    admin_client: TestClient,
    app_clock,
) -> None:
    # Champ invalide : note trop longue (400, type précisé, valeur non renvoyée).
    response = member_client.post(
        BOOKINGS_URL,
        json={"resource_ids": [1], **SLOT, "note": "x" * 501},
    )
    erreur = _expect_error(response, 400, "invalid_request")
    assert erreur["details"] == [{"location": "body.note", "type": "note_too_long"}]
    assert "x" * 100 not in response.text

    # Champ inconnu refusé.
    response = member_client.post(
        BOOKINGS_URL, json={"resource_ids": [1], **SLOT, "user_id": 2}
    )
    _expect_error(response, 400, "invalid_request")

    # Ressource inconnue : 404.
    erreur = _expect_error(
        member_client.post(BOOKINGS_URL, json={"resource_ids": [9999], **SLOT}),
        404,
        "resource_not_found",
    )
    assert erreur["details"] == {"resource_ids": [9999]}

    # Dates illisibles et règles de créneau : 400 avec code documenté.
    for body, code in [
        ({"resource_ids": [1], "start": "2030-06-03 10:00", "end": "2030-06-03T10:30"}, "invalid_datetime"),
        ({"resource_ids": [1], "start": "2030-06-03T10:30", "end": "2030-06-03T10:00"}, "invalid_interval"),
        # Session 18 (retour 10) : seul un début et une fin de jours différents.
        ({"resource_ids": [1], "start": "2030-06-03T21:30", "end": "2030-06-04T08:00"}, "invalid_duration"),
        ({"resource_ids": [1], "start": "2030-06-03T10:15", "end": "2030-06-03T10:45"}, "slot_not_aligned"),
        ({"resource_ids": [1], "start": "2030-06-03T07:00", "end": "2030-06-03T07:30"}, "outside_opening_hours"),
        ({"resource_ids": [1], "start": "2030-01-15T09:30", "end": "2030-01-15T10:00"}, "slot_in_past"),
    ]:
        _expect_error(member_client.post(BOOKINGS_URL, json=body), 400, code)

    # Session 18 (retour 10) : une heure le même jour est acceptée (ressource 4,
    # jour sans autre réservation dans ce test).
    one_hour = member_client.post(
        BOOKINGS_URL,
        json={"resource_ids": [4], "start": "2030-06-05T10:00", "end": "2030-06-05T11:00"},
    )
    assert one_hour.status_code == 201, one_hour.text
    assert one_hour.json()["end"] == "2030-06-05T11:00:00+02:00"

    # Paramètre de requête inconnu et identifiant non entier : 400.
    _expect_error(member_client.get(f"{BOOKINGS_URL}?inconnu=1"), 400, "invalid_request")
    _expect_error(member_client.post(f"{BOOKINGS_URL}/abc/cancel"), 400, "invalid_request")

    # Réservation inconnue : 404 ; ressource d'archivage inconnue : 404.
    _expect_error(member_client.post(f"{BOOKINGS_URL}/424242/cancel"), 404, "booking_not_found")
    _expect_error(admin_client.post(f"{RESOURCES_URL}/9999/archive"), 404, "resource_not_found")

    # États incompatibles : double annulation (409) puis début atteint (409
    # pour le membre, l'administrateur n'a pas cette limite).
    booking = _book(member_client, [2], TODAY_SLOT)
    cancelled = member_client.post(f"{BOOKINGS_URL}/{booking['id']}/cancel")
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "annulee"
    assert cancelled.json()["cancelled_at"] is not None
    _expect_error(
        member_client.post(f"{BOOKINGS_URL}/{booking['id']}/cancel"),
        409,
        "booking_not_confirmed",
    )

    started = _book(other_member_client, [3], TODAY_SLOT)
    app_clock.advance(timedelta(minutes=31))  # 10 h 31 à Paris : créneau commencé
    _expect_error(
        other_member_client.post(f"{BOOKINGS_URL}/{started['id']}/cancel"),
        409,
        "booking_started",
    )
    # L'annulation conserve la réservation : toujours en base, état annulee.
    admin_cancel = admin_client.post(f"{BOOKINGS_URL}/{started['id']}/cancel")
    assert admin_cancel.status_code == 200, admin_cancel.text
    assert admin_cancel.json()["status"] == "annulee"
    assert admin_cancel.json()["cancelled_by"]["display_name"] == "Alex Démo (administration)"

    # Connexion : corps non JSON (400) puis mauvais mot de passe (401).
    _expect_error(
        member_client.post(
            "/api/v1/auth/login",
            content="login=membre1&password=x",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        ),
        400,
        "invalid_request",
    )


# --- Documentation : routes de l'API, artefact CI, traçabilité ----------------

ROUTE_HEADING = re.compile(r"^### `([A-Z]+) (/api/v1/[^`]+)`$", re.MULTILINE)


def _normalize_path(path: str) -> str:
    """Remplace les paramètres de chemin par ``{}`` (nommage indifférent)."""
    return re.sub(r"\{[^}]+\}", "{}", path)


def test_api_doc_lists_every_api_v1_route_of_the_app(db_path: Path) -> None:
    """``docs/API.md`` décrit exactement les routes servies sous ``/api/v1``."""
    schema = create_app().openapi()
    app_routes = {
        (method.upper(), _normalize_path(path))
        for path, operations in schema["paths"].items()
        if path.startswith("/api/v1")
        for method in operations
    }
    assert app_routes, "aucune route /api/v1 trouvée"

    text = (REPO_ROOT / "docs" / "API.md").read_text(encoding="utf-8")
    doc_routes = {
        (method, _normalize_path(path)) for method, path in ROUTE_HEADING.findall(text)
    }
    assert app_routes == doc_routes, (
        f"routes de l'application : {sorted(app_routes)} ; "
        f"routes documentées : {sorted(doc_routes)}"
    )


def test_ci_publishes_junit_artifact_named_junit() -> None:
    """Le workflow CI exécute les tests et publie l'artefact ``junit`` (AC-13)."""
    workflow = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "python -m pytest --junitxml=junit.xml" in workflow
    assert "actions/upload-artifact" in workflow
    assert re.search(r"^\s*name:\s*junit\s*$", workflow, re.MULTILINE)


def test_tracabilite_matrix_covers_every_ac_and_rg() -> None:
    """``docs/TRACABILITE.md`` associe chaque AC et chaque RG à un test."""
    text = (REPO_ROOT / "docs" / "TRACABILITE.md").read_text(encoding="utf-8")
    rows = [
        line
        for line in text.splitlines()
        if re.match(r"^\| (AC|RG)-\d{2} \|", line)
    ]
    covered = {re.match(r"^\| ((?:AC|RG)-\d{2}) \|", row).group(1) for row in rows}
    expected = {f"AC-{n:02d}" for n in range(1, 14)} | {f"RG-{n:02d}" for n in range(1, 11)}
    assert covered == expected
    for row in rows:
        assert "tests/test_" in row, row
    # AC-12 renvoie en plus à la recette manuelle du jalon H01.
    ac12 = next(row for row in rows if row.startswith("| AC-12 "))
    assert "H01" in ac12


def test_tracabilite_retour_rows_cover_r01_to_r10_and_cited_tests_exist() -> None:
    """La section « Retours de la livraison 1 » couvre R-01 à R-10 (S-19).

    Chaque ligne cite la session qui a traité le retour (S-12 à S-18) et au
    moins un test sous la forme ``tests/test_….py::test_…`` ; chaque fonction
    de test citée existe dans le fichier cité.
    """
    text = (REPO_ROOT / "docs" / "TRACABILITE.md").read_text(encoding="utf-8")
    heading = "## Retours de la livraison 1"
    assert heading in text, "section « Retours de la livraison 1 » absente"
    after = text.split(heading, 1)[1]
    section = after.split("\n## ", 1)[0]
    rows = [
        line
        for line in section.splitlines()
        if re.match(r"^\| R-\d{2} \|", line)
    ]
    retour_ids = {re.match(r"^\| (R-\d{2}) \|", row).group(1) for row in rows}
    expected = {f"R-{n:02d}" for n in range(1, 11)}
    assert retour_ids == expected, f"retours couverts : {sorted(retour_ids)}"

    test_ref = re.compile(r"(tests/test_[A-Za-z0-9_]+\.py)::(test_[A-Za-z0-9_]+)")
    for row in rows:
        session = re.search(r"\bS-(\d{2})\b", row)
        assert session is not None, f"aucune session citée : {row}"
        assert 12 <= int(session.group(1)) <= 18, f"session hors S-12 à S-18 : {row}"
        refs = test_ref.findall(row)
        assert refs, f"aucun test cité : {row}"
        for file_name, function_name in refs:
            path = REPO_ROOT / file_name
            assert path.is_file(), f"{file_name} introuvable (cité dans : {row})"
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=file_name)
            defined = {
                node.name
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            assert function_name in defined, (
                f"{file_name}::{function_name} n'existe pas (cité dans : {row})"
            )
