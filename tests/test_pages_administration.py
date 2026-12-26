"""Interface web : parcours administrateur (session 10).

Comme pour les sessions 06 et 09, aucun navigateur ni Node n'est utilisé
(Q7) : les tests lisent le HTML servi avec ``html.parser`` et le texte des
scripts de ``app/static/``, et rejouent sur l'API les requêtes exactes que
construit ``administration.js``. Le rendu réel au clavier et à 390 px
(boîtes ``<dialog>``, focus, Échap) est vérifié en recette.

Les règles générales (en-têtes, langue, ``viewport``, libellés, absence de
``innerHTML``, largeur CSS, absence de donnée) s'appliquent aussi à
``/administration`` par ``tests/test_pages_connexion_disponibilite.py``
(``ALL_PAGES``) et ``tests/test_pages_membre.py`` (navigation).
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.conftest import MutableClock
from tests.test_pages_connexion_disponibilite import (
    FORBIDDEN_JS,
    STATIC_DIR,
    VIEWPORT,
    css_width_violations,
    parse,
    static_text,
    strip_js_comments,
)
from tests.test_pages_membre import function_body, page_body, resource_ids

ADMIN_PAGE = "/administration"
CONNECTED_PAGES = ["/disponibilite", "/nouvelle-reservation", "/mes-reservations", ADMIN_PAGE]
NEW_FILES = ["administration.html", "administration.js"]
FORBIDDEN_TEXT = "Accès réservé aux administrateurs"
ROOT = Path(__file__).resolve().parents[1]

# FIXED_NOW (conftest) : 2030-01-15 09:00 UTC, soit 10 h 00 à Paris.
NOTE = "Note fictive de la session 10 <i>italique</i>"


def js(name: str = "administration.js") -> str:
    return strip_js_comments(static_text(name))


def element_inner_html(html: str, element_id: str) -> str:
    """Contenu brut de l'élément d'identifiant ``element_id`` (balises non imbriquées du même nom)."""
    match = re.search(rf'<(\w+)[^>]*\bid="{element_id}"[^>]*>', html)
    assert match, element_id
    tag = match.group(1)
    depth = 0
    for token in re.finditer(rf"<(/?){tag}\b[^>]*>", html[match.start() :]):
        depth += -1 if token.group(1) else 1
        if depth == 0:
            return html[match.end() : match.start() + token.start()]
    raise AssertionError(element_id)


def page_filters_query(
    resource_id: int | None = None,
    start_day: str | None = None,
    end_day: str | None = None,
    status: str | None = None,
    page: int = 1,
) -> dict[str, str]:
    """Paramètres construits par ``bookingsQuery`` d'``administration.js``."""
    params: dict[str, str] = {}
    if resource_id is not None:
        params["resource_id"] = str(resource_id)
    if start_day and end_day:
        params["start"] = f"{start_day}T08:00"
        params["end"] = f"{end_day}T22:00"
    if status:
        params["status"] = status
    params["page"] = str(page)
    return params


def book(client: TestClient, ids: list[int], day: str, start: str, end: str, note=None) -> dict:
    response = client.post("/api/v1/bookings", json=page_body(ids, day, start, end, note))
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def page_client(anonymous_client: TestClient) -> TestClient:
    return anonymous_client


# --- Critère 1 : page servie, langue, viewport, libellés, accès refusé ---------------


def test_admin_page_is_html_in_french_with_viewport(page_client: TestClient) -> None:
    response = page_client.get(ADMIN_PAGE)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    parser = parse(response.text)
    assert [a.get("lang") for a in parser.find("html")] == ["fr"]
    assert [a.get("content") for a in parser.find("meta") if a.get("name") == "viewport"] == [
        VIEWPORT
    ]


def test_admin_page_labels_every_field(page_client: TestClient) -> None:
    parser = parse(page_client.get(ADMIN_PAGE).text)
    targets = [a.get("for") for a in parser.find("label")]
    fields = [(n, a) for n, a in parser.elements if n in ("input", "select", "textarea")]
    assert len(fields) == 9
    for name, attrs in fields:
        assert attrs.get("id") in targets, f"{name}#{attrs.get('id')} sans <label for>"


def test_admin_page_served_to_member_contains_no_data(
    member_client: TestClient, admin_client: TestClient
) -> None:
    ids = resource_ids(admin_client)
    book(member_client, [ids["Salle Démo Azur"]], "2030-01-16", "10:00", "10:30", NOTE)
    html = member_client.get(ADMIN_PAGE).text
    for forbidden in (NOTE, "Camille Démo", "Salle Démo Azur", "2030-01-16"):
        assert forbidden not in html
    # Zone d'administration masquée tant que le rôle n'est pas vérifié.
    _, zone = parse(html).by_id("zone-administration")
    assert "hidden" in zone
    # Listes vides dans le HTML servi.
    for list_id in ("liste-reservations", "liste-ressources-admin"):
        assert element_inner_html(html, list_id).strip() == ""


def test_member_sees_access_reserved_message_and_no_api_call() -> None:
    html = static_text("administration.html")
    assert FORBIDDEN_TEXT in element_inner_html(html, "acces-refuse")
    source = js()
    assert f"forbidden: '{FORBIDDEN_TEXT}.'" in source
    start = function_body(source, "start")
    # Le rôle est vérifié avant tout autre appel : un membre ne déclenche
    # aucune requête de données et la zone reste masquée.
    check = start.index("if (!A.isAdmin(user))")
    refusal = start.index("showForbidden();", check)
    assert start.index("return;", refusal) < start.index("loadResources()")
    assert start.index("adminZone.hidden = false") > refusal
    assert "A.api(" not in start
    forbidden = function_body(source, "showForbidden")
    assert "adminZone.hidden = true" in forbidden
    assert "forbiddenNotice.hidden = false" in forbidden
    assert "A.setText(status, TEXTS.forbidden)" in forbidden
    assert "A.clearElement(bookingList)" in forbidden


def test_403_from_api_closes_the_admin_zone() -> None:
    source = js()
    assert "error.status === 403" in function_body(source, "isForbidden")
    for name in ("loadResources", "loadBookings", "confirmArchive", "confirmCancel", "createResource"):
        assert "showForbidden()" in function_body(source, name), name


def test_admin_page_is_registered_after_api(page_client: TestClient) -> None:
    assert page_client.get("/api/v1/health").json() == {"status": "ok"}
    assert page_client.get("/static/administration.js").status_code == 200


# --- Critère 2 : lien de navigation selon le rôle, 403 de l'API -------------------------


@pytest.mark.parametrize("path", CONNECTED_PAGES)
def test_admin_link_hidden_by_default_on_connected_pages(
    page_client: TestClient, path: str
) -> None:
    html = page_client.get(path).text
    nav = re.search(r"<nav[^>]*>(.*?)</nav>", html, re.DOTALL)
    assert nav
    item = re.search(r'<li id="lien-administration" hidden><a href="/administration"[^>]*>Administration</a></li>', nav.group(1))
    assert item, path
    assert nav.group(1).count("/administration") == 1


def test_admin_link_shown_only_for_admin_role() -> None:
    source = js("commun.js")
    assert "var ADMIN_ROLE = 'administrateur';" in source
    assert "user.role === ADMIN_ROLE" in function_body(source, "isAdmin")
    navigation = function_body(source, "initNavigation")
    assert "getElementById('lien-administration')" in navigation
    assert "adminLink.hidden = !isAdmin(user)" in navigation
    # Chaque page connectée passe l'utilisateur de GET /auth/me à la navigation.
    for name in ("disponibilite.js", "nouvelle-reservation.js", "mes-reservations.js", "administration.js"):
        assert "A.initNavigation(user" in js(name), name
        assert "A.fetchCurrentUser(" in js(name), name


def test_auth_me_returns_the_role_used_by_navigation(
    member_client: TestClient, admin_client: TestClient
) -> None:
    assert admin_client.get("/api/v1/auth/me").json()["user"]["role"] == "administrateur"
    assert member_client.get("/api/v1/auth/me").json()["user"]["role"] == "membre"


def test_member_calling_admin_routes_gets_403(member_client: TestClient) -> None:
    """Rappel (AC-09) : masquer le lien n'est pas une protection."""
    ids = resource_ids(member_client)
    responses = [
        member_client.get("/api/v1/resources", params={"include_archived": "true"}),
        member_client.post(
            "/api/v1/resources",
            json={"type": "equipement", "name": "Ponceuse fictive", "description": "", "capacity": None},
        ),
        member_client.post(f"/api/v1/resources/{ids['Salle Démo Azur']}/archive"),
        # Même sans passer par l'interface ni par un identifiant valide.
        member_client.post("/api/v1/resources/999999/archive"),
    ]
    for response in responses:
        assert response.status_code == 403, response.text
        assert response.json()["erreur"]["code"] == "forbidden"
    # Rien n'a changé.
    assert "Salle Démo Azur" in resource_ids(member_client)
    assert "Ponceuse fictive" not in resource_ids(member_client)


# --- Critère 3 : vue de toutes les réservations, filtres, pagination -------------------


def test_bookings_filters_in_page(page_client: TestClient) -> None:
    parser = parse(page_client.get(ADMIN_PAGE).text)
    assert parser.by_id("filtre-ressource")[0] == "select"
    assert parser.by_id("filtre-etat")[0] == "select"
    for field in ("filtre-debut", "filtre-fin"):
        tag, attrs = parser.by_id(field)
        assert tag == "input" and attrs.get("type") == "date"
    html = page_client.get(ADMIN_PAGE).text
    states = element_inner_html(html, "filtre-etat")
    assert 'value="confirmee"' in states and 'value="annulee"' in states
    assert parser.by_id("liste-reservations")[0] == "ul"
    for button in ("page-precedente", "page-suivante"):
        tag, attrs = parser.by_id(button)
        assert tag == "button" and attrs.get("type") == "button"


def test_bookings_query_built_by_script() -> None:
    source = js()
    assert "var PAGE_SIZE = 100;" in source
    assert "var MAX_DAYS = 31;" in source
    query = function_body(source, "bookingsQuery")
    for fragment in (
        "params.set('resource_id', filters.resourceId)",
        "params.set('start', filters.start + 'T' + OPENING_HOUR)",
        "params.set('end', filters.end + 'T' + CLOSING_HOUR)",
        "params.set('status', filters.status)",
        "params.set('page', String(page))",
        "return '/bookings?' + params.toString()",
    ):
        assert fragment in query, fragment
    assert "var OPENING_HOUR = '08:00';" in source
    assert "var CLOSING_HOUR = '22:00';" in source
    period = function_body(source, "checkPeriod")
    assert "+ 1 > MAX_DAYS" in period
    assert "TEXTS.periodTooLong" in period
    # Les ressources du filtre incluent les archivées.
    assert "A.api('/resources?include_archived=true')" in function_body(source, "loadResources")
    assert "', archivée'" in function_body(source, "resourceLabel")
    # L'auteur est affiché pour chaque réservation.
    assert "'Réservée par : ' + authorName(booking)" in function_body(source, "renderBooking")
    assert "booking.user.display_name" in function_body(source, "authorName")
    # Pagination par 100.
    pagination = function_body(source, "updatePagination")
    assert "Math.ceil(total / PAGE_SIZE)" in pagination
    assert "nextButton.disabled = currentPage >= pages" in pagination


def test_admin_lists_all_members_bookings_with_author_and_filters(
    member_client: TestClient,
    other_member_client: TestClient,
    admin_client: TestClient,
) -> None:
    ids = resource_ids(admin_client)
    azur, perceuse = ids["Salle Démo Azur"], ids["Perceuse Démo n° 1"]
    first = book(member_client, [azur], "2030-01-16", "10:00", "10:30", NOTE)
    second = book(other_member_client, [perceuse], "2030-01-20", "11:00", "11:30")
    third = book(other_member_client, [azur, perceuse], "2030-02-20", "08:00", "08:30")
    admin_client.post(f"/api/v1/bookings/{second['id']}/cancel")

    everything = admin_client.get("/api/v1/bookings", params=page_filters_query()).json()
    assert everything["page_size"] == 100
    assert [item["id"] for item in everything["items"]] == [first["id"], second["id"], third["id"]]
    authors = {item["id"]: item["user"]["display_name"] for item in everything["items"]}
    assert authors == {
        first["id"]: "Camille Démo",
        second["id"]: "Dominique Démo",
        third["id"]: "Dominique Démo",
    }
    assert everything["items"][0]["note"] == NOTE

    by_resource = admin_client.get(
        "/api/v1/bookings", params=page_filters_query(resource_id=perceuse)
    ).json()
    assert [item["id"] for item in by_resource["items"]] == [second["id"], third["id"]]

    by_status = admin_client.get(
        "/api/v1/bookings", params=page_filters_query(status="annulee")
    ).json()
    assert [item["id"] for item in by_status["items"]] == [second["id"]]

    # Période de 31 jours exactement (dates incluses), telle que la page la construit.
    by_period = admin_client.get(
        "/api/v1/bookings",
        params=page_filters_query(start_day="2030-01-16", end_day="2030-02-15"),
    )
    assert by_period.status_code == 200, by_period.text
    assert [item["id"] for item in by_period.json()["items"]] == [first["id"], second["id"]]

    combined = admin_client.get(
        "/api/v1/bookings",
        params=page_filters_query(azur, "2030-01-16", "2030-01-16", "confirmee"),
    ).json()
    assert [item["id"] for item in combined["items"]] == [first["id"]]

    # Un membre ne voit jamais que les siennes (AC-08).
    own = member_client.get("/api/v1/bookings", params=page_filters_query()).json()
    assert [item["id"] for item in own["items"]] == [first["id"]]
    assert "user" not in own["items"][0]


def test_period_longer_than_31_days_is_refused_by_api(admin_client: TestClient) -> None:
    response = admin_client.get(
        "/api/v1/bookings",
        params=page_filters_query(start_day="2030-01-16", end_day="2030-02-16"),
    )
    assert response.status_code == 400
    assert response.json()["erreur"]["code"] == "period_too_long"


def test_archived_resource_history_is_listed(
    member_client: TestClient, admin_client: TestClient, app_clock: MutableClock
) -> None:
    ids = resource_ids(admin_client)
    cedre = ids["Salle Démo Cèdre"]
    booking = book(member_client, [cedre], "2030-01-15", "11:00", "11:30")
    # Réservation passée (sessions de 8 heures : l'horloge avance de 2 heures).
    app_clock.advance(timedelta(hours=2))
    archived = admin_client.post(f"/api/v1/resources/{cedre}/archive")
    assert archived.status_code == 200
    listed = admin_client.get("/api/v1/resources", params={"include_archived": "true"}).json()
    assert {"id": cedre, "status": "archivee"}.items() <= next(
        r for r in listed["resources"] if r["id"] == cedre
    ).items()
    history = admin_client.get(
        "/api/v1/bookings", params=page_filters_query(resource_id=cedre)
    ).json()
    assert [item["id"] for item in history["items"]] == [booking["id"]]
    # Le bouton « Voir ses réservations » applique ce filtre.
    show = function_body(js(), "showResourceHistory")
    assert "resourceFilter.value = String(resource.id)" in show
    assert "applyFilters()" in show


def test_bookings_are_paginated_by_100(
    member_client: TestClient, admin_client: TestClient
) -> None:
    azur = resource_ids(admin_client)["Salle Démo Azur"]
    for index in range(101):
        day = f"2030-01-{16 + index // 28:02d}"
        minutes = 8 * 60 + (index % 28) * 30
        start = f"{minutes // 60:02d}:{minutes % 60:02d}"
        end = f"{(minutes + 30) // 60:02d}:{(minutes + 30) % 60:02d}"
        book(member_client, [azur], day, start, end)
    page1 = admin_client.get("/api/v1/bookings", params=page_filters_query()).json()
    page2 = admin_client.get("/api/v1/bookings", params=page_filters_query(page=2)).json()
    assert (len(page1["items"]), page1["total"], page1["page_size"]) == (100, 101, 100)
    assert (len(page2["items"]), page2["page"]) == (1, 2)
    assert page1["items"][-1]["start"] < page2["items"][0]["start"]


# --- Critère 4 : annulation par l'administrateur -----------------------------------------


def test_cancel_button_for_every_confirmed_booking_with_confirmation() -> None:
    source = js()
    assert "return booking.status === 'confirmee';" in function_body(source, "canCancel")
    render = function_body(source, "renderBooking")
    assert "if (canCancel(booking))" in render
    assert "TEXTS.cancelButton" in render
    assert "askCancel(booking, button)" in render
    assert "cancelButton: 'Annuler la réservation'" in source
    # Le clic ouvre la boîte ; seul « Confirmer l'annulation » appelle l'API.
    assert "A.api(" not in function_body(source, "askCancel")
    assert "openDialog(cancelDialog" in function_body(source, "askCancel")
    assert source.count("'/cancel'") == 1
    assert "'/cancel'" in function_body(source, "confirmCancel")
    assert "confirmCancelButton.addEventListener('click', confirmCancel)" in source


def test_cancel_result_from_api_is_displayed_as_is() -> None:
    confirm = function_body(js(), "confirmCancel")
    assert "updated.status !== 'annulee'" in confirm
    assert "TEXTS.cancelledPrefix" in confirm
    assert "TEXTS.cancelFailedPrefix + errorText(error)" in confirm
    assert "return error && error.message ? error.message" in function_body(js(), "errorText")


def test_cancel_api_success_and_409_for_admin(
    member_client: TestClient, admin_client: TestClient, app_clock: MutableClock
) -> None:
    ids = resource_ids(admin_client)
    booking = book(member_client, [ids["Salle Démo Bruyère"]], "2030-01-15", "11:00", "11:30")
    # L'administrateur annule même une réservation commencée.
    app_clock.advance(timedelta(hours=1, minutes=10))
    done = admin_client.post(f"/api/v1/bookings/{booking['id']}/cancel")
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "annulee"
    assert done.json()["cancelled_by"]["display_name"] == "Alex Démo (administration)"
    again = admin_client.post(f"/api/v1/bookings/{booking['id']}/cancel")
    assert again.status_code == 409
    body = again.json()["erreur"]
    assert body["message"] and body["code"]


def test_cancel_dialog_in_page(page_client: TestClient) -> None:
    html = page_client.get(ADMIN_PAGE).text
    tag, _ = parse(html).by_id("dialogue-annulation")
    assert tag == "dialog"
    inner = element_inner_html(html, "dialogue-annulation")
    assert ">Confirmer l'annulation</button>" in inner
    assert ">Garder la réservation</button>" in inner


# --- Critère 5 : création de ressource -------------------------------------------------------


def test_resource_form_fields_and_limits(page_client: TestClient) -> None:
    html = page_client.get(ADMIN_PAGE).text
    parser = parse(html)
    tag, _ = parser.by_id("ressource-type")
    assert tag == "select"
    types = element_inner_html(html, "ressource-type")
    assert 'value="salle"' in types and 'value="equipement"' in types
    expected = {
        "ressource-nom": ("input", "name", "100"),
        "ressource-description": ("textarea", "description", "1000"),
        "ressource-usage": ("textarea", "usage_info", "500"),
    }
    for field_id, (field_tag, name, limit) in expected.items():
        tag, attrs = parser.by_id(field_id)
        assert (tag, attrs.get("name"), attrs.get("maxlength")) == (field_tag, name, limit)
    tag, attrs = parser.by_id("ressource-capacite")
    assert tag == "input" and attrs.get("type") == "number" and attrs.get("min") == "1"
    # Le message d'erreur se trouve dans le formulaire, à côté des champs.
    form = element_inner_html(html, "formulaire-ressource")
    assert 'id="message-creation"' in form
    _, message = parser.by_id("message-creation")
    assert message.get("aria-live") == "polite"


def test_resource_body_built_by_script() -> None:
    source = js()
    body = function_body(source, "buildResourceBody")
    for fragment in (
        "type: typeInput.value",
        "name: name",
        "description: descriptionInput.value",
        "capacity: capacity",
        "if (body.type === 'salle')",
        "body.usage_info =",
    ):
        assert fragment in body, fragment
    assert "TEXTS.nameRequired" in body
    create = function_body(source, "createResource")
    assert "A.api('/resources', { method: 'POST', body: body })" in create
    assert "TEXTS.createFailedPrefix + errorText(error) + fieldsText(error)" in create
    assert "usageField.hidden = !isRoom" in function_body(source, "updateUsageField")


def test_resource_bodies_built_by_page_are_accepted(admin_client: TestClient) -> None:
    room = admin_client.post(
        "/api/v1/resources",
        json={
            "type": "salle",
            "name": "Salle fictive Dune",
            "description": "Salle de démonstration.",
            "capacity": 12,
            "usage_info": "Étage fictif.",
        },
    )
    assert room.status_code == 201, room.text
    assert room.json()["status"] == "active"
    tool = admin_client.post(
        "/api/v1/resources",
        json={"type": "equipement", "name": "Scie fictive", "description": "", "capacity": None},
    )
    assert tool.status_code == 201, tool.text
    assert tool.json()["usage_info"] is None
    # Salle sans informations d'usage : la page envoie null.
    empty = admin_client.post(
        "/api/v1/resources",
        json={"type": "salle", "name": "Salle fictive Erable", "description": "", "capacity": None, "usage_info": None},
    )
    assert empty.status_code == 201, empty.text


def test_resource_400_returns_a_french_message_shown_by_page(admin_client: TestClient) -> None:
    response = admin_client.post(
        "/api/v1/resources",
        json={"type": "salle", "name": "N" * 101, "description": "", "capacity": None},
    )
    assert response.status_code == 400
    erreur = response.json()["erreur"]
    assert erreur["message"].startswith("Requête invalide")
    assert {"location": "body.name", "type": "name_too_long"} in erreur["details"]
    # La page traduit l'emplacement en nom de champ.
    assert "'body.name': 'Nom'" in js()
    assert "FIELD_LABELS[detail.location]" in function_body(js(), "fieldsText")


def test_created_text_only_in_201_branch_and_400_shows_api_message_with_textcontent() -> None:
    """Session 13, critère 5 : « Ressource créée » seulement sur un 201.

    Une réponse ``400`` (nom sans caractère visible, par exemple) affiche
    ``erreur.message`` de l'API dans la zone de message du formulaire
    (``message-creation``), écrite avec ``textContent``.
    """
    source = js()
    assert source.count("Ressource créée") == 1
    create = function_body(source, "createResource")
    call = create.index("A.api('/resources', { method: 'POST', body: body })")
    success = create.index("function (created)", call)
    failure = create.index("function (error)", call)
    success_branch = create[success:failure]
    error_branch = create[failure:]
    # « Ressource créée » n'est écrit que dans la branche de la réponse 201.
    assert "TEXTS.createdPrefix" in success_branch
    assert "TEXTS.createdPrefix" not in error_branch
    # La branche d'erreur écrit dans la zone de message du formulaire.
    assert "createMessage = document.getElementById('message-creation')" in source
    assert (
        "A.setText(createMessage, TEXTS.createFailedPrefix + errorText(error) + fieldsText(error))"
        in error_branch
    )
    assert "message message-erreur" in error_branch
    # errorText reprend le message de l'API (erreur.message du corps d'erreur).
    assert "return error && error.message ? error.message : A.MESSAGES.unexpected" in function_body(
        source, "errorText"
    )
    commun = js("commun.js")
    assert "erreur && typeof erreur.message === 'string' ? erreur.message" in function_body(
        commun, "errorFromBody"
    )
    # Le texte est écrit avec textContent, jamais interprété comme du HTML.
    assert "textContent" in function_body(commun, "setText")
    for forbidden in FORBIDDEN_JS:
        assert forbidden not in source


# --- Critère 6 : archivage avec confirmation explicite -----------------------------------------


def test_archive_dialog_in_page(page_client: TestClient) -> None:
    html = page_client.get(ADMIN_PAGE).text
    tag, attrs = parse(html).by_id("dialogue-archivage")
    assert tag == "dialog"
    assert attrs.get("aria-labelledby") == "dialogue-archivage-titre"
    inner = element_inner_html(html, "dialogue-archivage")
    assert ">Confirmer l'archivage</button>" in inner
    assert ">Ne pas archiver</button>" in inner


def test_only_confirm_archive_button_calls_archive() -> None:
    source = js()
    assert source.count("'/archive'") == 1
    assert "'/archive', { method: 'POST' }" in function_body(source, "confirmArchive")
    assert "confirmArchiveButton.addEventListener('click', confirmArchive)" in source
    assert len(re.findall(r"\bconfirmArchive\b", source)) == 2  # définition et branchement
    # « Archiver » ouvre la boîte qui nomme la ressource, sans appeler l'API.
    render = function_body(source, "renderResource")
    assert "askArchive(resource, archiveButton)" in render
    assert "archiveButton: 'Archiver'" in source
    ask = function_body(source, "askArchive")
    assert "A.api(" not in ask
    assert "TEXTS.archiveTitlePrefix + resource.name" in ask
    assert "TEXTS.archiveQuestionPrefix + resource.name" in ask
    assert "openDialog(archiveDialog, abortArchiveButton, opener)" in ask


def test_dialogs_are_keyboard_accessible() -> None:
    source = js()
    open_dialog = function_body(source, "openDialog")
    assert "dialog.showModal()" in open_dialog
    assert "focusTarget.focus()" in open_dialog
    assert "openerButton.focus()" in function_body(source, "closeDialog")
    watch = function_body(source, "watchDialog")
    assert "addEventListener('cancel'" in watch
    assert "event.key === 'Escape'" in watch
    assert "watchDialog(cancelDialog, abortCancel)" in source
    assert "watchDialog(archiveDialog, abortArchive)" in source


def test_archive_api_success_then_409(admin_client: TestClient) -> None:
    ids = resource_ids(admin_client)
    target = ids["Vidéoprojecteur Démo"]
    done = admin_client.post(f"/api/v1/resources/{target}/archive")
    assert done.status_code == 200
    assert done.json()["status"] == "archivee"
    again = admin_client.post(f"/api/v1/resources/{target}/archive")
    assert again.status_code == 409
    assert again.json()["erreur"]["message"] == "Cette ressource est déjà archivée."


# --- Critère 7 : aucun « Supprimer » -------------------------------------------------------


def test_no_delete_text_or_button_in_static_files() -> None:
    files = [path for path in STATIC_DIR.rglob("*") if path.is_file()]
    assert any(path.name == "administration.js" for path in files)
    for path in files:
        content = path.read_text(encoding="utf-8").lower()
        assert "supprimer" not in content, path.name
        assert "suppression" not in content, path.name


# --- Critère 8 : règles générales ------------------------------------------------------------


@pytest.mark.parametrize("name", NEW_FILES)
def test_new_files_never_insert_html(name: str) -> None:
    source = static_text(name)
    for forbidden in FORBIDDEN_JS:
        assert forbidden not in source, (name, forbidden)
    if name.endswith(".js"):
        assert "'use strict'" in source
        assert "A.setText(" in source and "A.createElement(" in source


def test_css_still_within_390px() -> None:
    for path in sorted(STATIC_DIR.glob("*.css")):
        assert css_width_violations(path.read_text(encoding="utf-8")) == [], path.name
    css = static_text("commun.css")
    assert re.search(r"\[hidden\]\s*\{\s*display:\s*none !important;", css)


def test_admin_states_are_distinct_french_texts() -> None:
    source = static_text("administration.js")
    texts = [
        "Vérification de vos droits…",
        "Chargement des réservations…",
        "Aucune réservation ne correspond à ces filtres.",
        "Chargement des ressources…",
        "Aucune ressource pour le moment.",
        "Réservation annulée : ",
        "Annulation impossible : ",
        "Ressource archivée : ",
        "Archivage impossible : ",
        "Ressource créée : ",
        "Création impossible : ",
        "Accès réservé aux administrateurs.",
    ]
    for text in texts:
        assert text in source, text
    assert len(set(texts)) == len(texts)
    assert "A.MESSAGES.network" in source


@pytest.mark.parametrize("zone", ["etat", "etat-reservations", "message-reservations", "etat-ressources", "message-ressources", "message-creation"])
def test_status_zones_are_live(page_client: TestClient, zone: str) -> None:
    tag, attrs = parse(page_client.get(ADMIN_PAGE).text).by_id(zone)
    assert tag == "p"
    assert attrs.get("aria-live") == "polite"
    assert attrs.get("role") == "status"


# --- Critère 9 : README -------------------------------------------------------------------


def test_readme_describes_admin_journey() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "### Parcours administrateur" in readme
    for text in (
        "`/administration`",
        FORBIDDEN_TEXT,
        "Administration",
        "Annuler la réservation",
        "Confirmer l'annulation",
        "Créer la ressource",
        "Archiver",
        "Confirmer l'archivage",
        "Voir ses réservations",
        "31 jours",
        "100",
    ):
        assert text in readme, text
