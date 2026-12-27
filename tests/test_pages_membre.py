"""Interface web : parcours membre (session 09).

Écrans « Nouvelle réservation » et « Mes réservations ». Comme pour la
session 06, aucun navigateur ni Node n'est utilisé (Q7) : les tests lisent le
HTML servi avec ``html.parser`` et le texte des scripts de ``app/static/``,
et rejouent sur l'API les requêtes exactes que construisent les scripts. Le
rendu réel au clavier et à 390 px est vérifié en recette.

Les règles générales (en-têtes, langue, ``viewport``, libellés, absence de
``innerHTML``, largeur CSS) sont appliquées aux nouvelles pages par
``tests/test_pages_connexion_disponibilite.py`` (``ALL_PAGES``, fichiers
``*.js`` et ``*.css``).
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.conftest import MutableClock, login_client
from tests.test_pages_connexion_disponibilite import (
    FORBIDDEN_JS,
    STATIC_DIR,
    VIEWPORT,
    css_width_violations,
    parse,
    static_text,
    strip_js_comments,
)

MEMBER_PAGES = ["/nouvelle-reservation", "/mes-reservations"]
# La page d'administration (session 10) garde la même navigation.
CONNECTED_PAGES = ["/disponibilite", *MEMBER_PAGES, "/administration"]
NAV_LINKS = {
    "/disponibilite": "Disponibilité",
    "/nouvelle-reservation": "Nouvelle réservation",
    "/mes-reservations": "Mes réservations",
}
NEW_FILES = [
    "nouvelle-reservation.html",
    "nouvelle-reservation.js",
    "mes-reservations.html",
    "mes-reservations.js",
]

# FIXED_NOW (conftest) : 2030-01-15 09:00 UTC, soit 10 h 00 à Paris.
NOTE = "Note fictive de la session 09 <b>gras</b>"


def js(name: str) -> str:
    return strip_js_comments(static_text(name))


def function_body(source: str, name: str) -> str:
    """Corps (accolades comprises) de ``function name(`` dans ``source``."""
    start = source.index(f"function {name}(")
    opening = source.index("{", start)
    depth = 0
    for position in range(opening, len(source)):
        if source[position] == "{":
            depth += 1
        elif source[position] == "}":
            depth -= 1
            if depth == 0:
                return source[opening : position + 1]
    raise AssertionError(f"fonction {name} non terminée")


def listener_body(source: str, target: str, event: str) -> str:
    """Corps du gestionnaire ``target.addEventListener('event', function () {…})``."""
    marker = f"{target}.addEventListener('{event}', function"
    start = source.index(marker)
    opening = source.index("{", start)
    depth = 0
    for position in range(opening, len(source)):
        if source[position] == "{":
            depth += 1
        elif source[position] == "}":
            depth -= 1
            if depth == 0:
                return source[opening : position + 1]
    raise AssertionError(marker)


def resource_ids(client: TestClient) -> dict[str, int]:
    response = client.get("/api/v1/resources")
    assert response.status_code == 200
    return {r["name"]: r["id"] for r in response.json()["resources"]}


def page_body(ids: list[int], day: str, start: str, end: str, note: str | None) -> dict:
    """Corps envoyé par ``nouvelle-reservation.js`` (``request.body``)."""
    return {"resource_ids": ids, "start": f"{day}T{start}", "end": f"{day}T{end}", "note": note}


@pytest.fixture
def page_client(anonymous_client: TestClient) -> TestClient:
    return anonymous_client


# --- Critère 1 : pages servies, langue, viewport, libellés --------------------


@pytest.mark.parametrize("path", MEMBER_PAGES)
def test_member_pages_are_html_in_french_with_viewport(
    page_client: TestClient, path: str
) -> None:
    response = page_client.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    parser = parse(response.text)
    assert [a.get("lang") for a in parser.find("html")] == ["fr"]
    assert [a.get("content") for a in parser.find("meta") if a.get("name") == "viewport"] == [
        VIEWPORT
    ]


@pytest.mark.parametrize("path", MEMBER_PAGES)
def test_member_pages_label_every_field(page_client: TestClient, path: str) -> None:
    parser = parse(page_client.get(path).text)
    targets = [a.get("for") for a in parser.find("label")]
    for name, attrs in parser.elements:
        if name in ("input", "select", "textarea"):
            assert attrs.get("id") in targets, f"{name}#{attrs.get('id')} sans <label for>"


def test_new_booking_page_has_its_fields(page_client: TestClient) -> None:
    parser = parse(page_client.get("/nouvelle-reservation").text)
    fields = {a.get("id") for n, a in parser.elements if n in ("input", "select", "textarea")}
    # Session 18 : liste des heures de fin ajoutée.
    assert fields == {"date-reservation", "heure-debut", "heure-fin", "note-reservation"}


def test_dynamic_checkboxes_get_a_label_for() -> None:
    source = js("nouvelle-reservation.js")
    body = function_body(source, "renderChoices")
    assert "box.type = 'checkbox'" in body
    assert "box.id = 'ressource-' + resource.id" in body
    assert "A.createElement('label', resourceLabel(resource))" in body
    assert "label.htmlFor = box.id" in body


def test_member_pages_scripts_are_served(page_client: TestClient) -> None:
    for name in NEW_FILES:
        assert page_client.get(f"/static/{name}").status_code == 200, name
    scripts = {
        path: [a["src"] for a in parse(page_client.get(path).text).find("script")]
        for path in MEMBER_PAGES
    }
    assert scripts["/nouvelle-reservation"] == [
        "/static/commun.js",
        "/static/nouvelle-reservation.js",
    ]
    assert scripts["/mes-reservations"] == ["/static/commun.js", "/static/mes-reservations.js"]


def test_member_pages_are_registered_after_api(page_client: TestClient) -> None:
    from app.web import PAGES

    assert PAGES["/nouvelle-reservation"] == "nouvelle-reservation.html"
    assert PAGES["/mes-reservations"] == "mes-reservations.html"
    assert page_client.get("/api/v1/bookings").status_code == 401


# --- Critère 2 : formulaire ----------------------------------------------------


def test_resources_offered_as_checkboxes_in_fieldset_with_legend(
    page_client: TestClient,
) -> None:
    html = page_client.get("/nouvelle-reservation").text
    match = re.search(r'<fieldset id="choix-ressources"[^>]*>(.*?)</fieldset>', html, re.DOTALL)
    assert match, "fieldset des ressources absent"
    inner = match.group(1)
    assert re.search(r"<legend>\s*Ressources à réserver\s*</legend>", inner)
    assert '<ul id="liste-choix"' in inner
    source = js("nouvelle-reservation.js")
    assert "getElementById('liste-choix')" in source
    # Seules les ressources actives sont proposées.
    assert "A.api('/resources')" in source
    assert "resource.status === 'active'" in source
    assert "include_archived" not in source


def test_resources_api_used_by_page_lists_only_active(
    member_client: TestClient, admin_client: TestClient
) -> None:
    ids = resource_ids(member_client)
    archived = admin_client.post(f"/api/v1/resources/{ids['Salle Démo Cèdre']}/archive")
    assert archived.status_code == 200
    listed = member_client.get("/api/v1/resources").json()["resources"]
    assert "Salle Démo Cèdre" not in {r["name"] for r in listed}
    assert {r["status"] for r in listed} == {"active"}


def test_date_field_and_half_hour_start_times(page_client: TestClient) -> None:
    parser = parse(page_client.get("/nouvelle-reservation").text)
    tag, attrs = parser.by_id("date-reservation")
    assert tag == "input" and attrs.get("type") == "date"
    tag, _ = parser.by_id("heure-debut")
    assert tag == "select"
    # Session 18 : seules les options de la liste des débuts (la page a aussi
    # une liste des heures de fin).
    html = page_client.get("/nouvelle-reservation").text
    values = [a.get("value") for a in select_options(html, "heure-debut")]
    expected = [f"{m // 60:02d}:{m % 60:02d}" for m in range(8 * 60, 22 * 60, 30)]
    assert values == expected
    assert values[0] == "08:00" and values[-1] == "21:30" and len(values) == 28


# --- Session 16 : heures de début passées non sélectionnables ------------------------

BROWSER_CLOCK = ("Date.now(", "new Date()")


class SelectOptionsParser(HTMLParser):
    """Options (attributs) du seul ``<select id=…>`` visé, sans celles des autres listes."""

    def __init__(self, select_id: str) -> None:
        super().__init__(convert_charrefs=True)
        self.select_id = select_id
        self.inside = False
        self.found = 0
        self.options: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "select" and values.get("id") == self.select_id:
            self.inside = True
            self.found += 1
        elif tag == "option" and self.inside:
            self.options.append(values)

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self.inside = False


def select_options(html: str, select_id: str) -> list[dict[str, str | None]]:
    parser = SelectOptionsParser(select_id)
    parser.feed(html)
    parser.close()
    assert parser.found == 1, select_id
    return parser.options


def test_select_options_ignores_other_lists_of_the_page() -> None:
    # Une autre liste de la page (par exemple des heures de fin) ne compte pas
    # parmi les heures de début.
    html = (
        '<select id="heure-debut"><option value="08:00">08 h 00</option>'
        '<option value="08:30">08 h 30</option></select>'
        '<select id="heure-fin"><option value="08:30">08 h 30</option>'
        '<option value="09:00" disabled>09 h 00</option></select>'
    )
    starts = select_options(html, "heure-debut")
    assert [a.get("value") for a in starts] == ["08:00", "08:30"]
    assert all("disabled" not in attrs for attrs in starts)
    assert len(select_options(html, "heure-fin")) == 2


def test_served_start_times_are_all_enabled_in_html(page_client: TestClient) -> None:
    # Les 28 heures de début restent servies ; seule la page, d'après l'heure
    # du serveur, pose ``disabled`` sur celles qui sont passées. Seules les
    # options de ``<select id="heure-debut">`` sont comptées : d'autres listes
    # de la page n'entrent pas dans ce contrôle.
    options = select_options(page_client.get("/nouvelle-reservation").text, "heure-debut")
    values = [a.get("value") for a in options]
    assert values == [f"{m // 60:02d}:{m % 60:02d}" for m in range(8 * 60, 22 * 60, 30)]
    assert all("disabled" not in attrs for attrs in options)


def test_new_booking_reads_server_now_for_the_chosen_date() -> None:
    source = js("nouvelle-reservation.js")
    refresh = function_body(source, "refreshServerNow")
    assert "var day = dateInput.value;" in refresh
    assert "params.set('start', day + 'T' + minutesToValue(OPENING_MINUTES))" in refresh
    assert "params.set('end', day + 'T' + minutesToValue(LAST_START_MINUTES + SLOT_MINUTES))" in refresh
    assert "A.api('/availability?' + params.toString())" in refresh
    assert "A.parisDateTimeKey(body && body.now)" in refresh
    assert "serverNow = now;" in refresh
    assert "applyPastStarts()" in refresh
    # Lecture au chargement et à chaque changement de date.
    assert "dateInput.addEventListener('change', refreshServerNow)" in source
    assert "loadResources(false).then(refreshServerNow)" in function_body(source, "start")
    # Une réponse plus ancienne ne remplace pas la dernière.
    assert "current !== nowRequestNumber" in refresh


def test_new_booking_disables_strictly_past_start_times() -> None:
    source = js("nouvelle-reservation.js")
    is_past = function_body(source, "isPastStart")
    assert "slotStartKey(day, startMinutes) < serverNow" in is_past
    assert "<=" not in is_past
    assert "return day + 'T' + minutesToValue(startMinutes) + ':00';" in function_body(
        source, "slotStartKey"
    )
    apply = function_body(source, "applyPastStarts")
    assert "options[i].disabled = day !== null && minutes !== null && isPastStart(day, minutes);" in apply
    # L'heure sélectionnée passée est remplacée par la première à venir.
    assert "selected.disabled && firstOpen" in apply
    assert "startSelect.value = firstOpen.value;" in apply
    # Le contrôle avant résumé suit aussi l'heure du serveur.
    read = function_body(source, "readForm")
    assert "isPastStart(day, startMinutes)" in read
    assert "parisNow()" not in read
    for name in ("isPastStart", "slotStartKey", "applyPastStarts", "refreshServerNow", "readForm"):
        body = function_body(source, name)
        for forbidden in BROWSER_CLOCK:
            assert forbidden not in body, (name, forbidden)


def test_new_booking_keeps_showing_slot_in_past_from_api() -> None:
    source = js("nouvelle-reservation.js")
    send_error = function_body(source, "showSendError")
    assert "showStatus(TEXTS.failedPrefix + (error.message || A.MESSAGES.unexpected));" in send_error
    assert "error.code === 'slot_in_past'" in send_error
    assert send_error.index("TEXTS.failedPrefix") < send_error.index("refreshServerNow()")
    assert (
        "dayOver: 'Plus aucune heure de début n\\'est disponible à cette date : "
        "choisissez une date à venir.'" in source
    )


def test_availability_request_built_by_new_booking_gives_now(
    anonymous_client: TestClient, app_clock: MutableClock
) -> None:
    # Horloge à 10 h 15 à Paris : 08 h 00 à 10 h 00 sont passées, 10 h 30 non.
    app_clock.now = datetime(2030, 6, 3, 8, 15, tzinfo=UTC)
    client = login_client(anonymous_client, "membre1")
    response = client.get(
        "/api/v1/availability", params={"start": "2030-06-03T08:00", "end": "2030-06-03T22:00"}
    )
    assert response.status_code == 200
    assert response.json()["now"] == "2030-06-03T10:15:00+02:00"
    ids = resource_ids(client)
    past = client.post(
        "/api/v1/bookings",
        json=page_body([ids["Salle Démo Azur"]], "2030-06-03", "10:00", "10:30", None),
    )
    assert past.status_code == 400
    assert past.json()["erreur"]["code"] == "slot_in_past"
    upcoming = client.post(
        "/api/v1/bookings",
        json=page_body([ids["Salle Démo Azur"]], "2030-06-03", "10:30", "11:00", None),
    )
    assert upcoming.status_code == 201, upcoming.text


def test_computed_end_is_displayed(page_client: TestClient) -> None:
    # Session 18 (retour 10) : l'heure de fin n'est plus calculée seule, elle
    # se choisit dans une liste dont la valeur par défaut reste début + 30
    # minutes ; la durée calculée est affichée.
    html = page_client.get("/nouvelle-reservation").text
    parser = parse(html)
    tag, attrs = parser.by_id("heure-fin")
    assert tag == "select"
    assert "heure-fin" in [a.get("for") for a in parser.find("label")]
    tag, attrs = parser.by_id("duree")
    assert tag == "output"
    assert attrs.get("for") == "heure-debut heure-fin"
    # HTML servi : début 08:00, fins de 08:30 à 22:00, 08:30 sélectionnée
    # (une heure acceptée : 09:00 est proposée).
    ends = select_options(html, "heure-fin")
    assert [a.get("value") for a in ends][:2] == ["08:30", "09:00"]
    assert [a.get("value") for a in ends if "selected" in a] == ["08:30"]
    source = js("nouvelle-reservation.js")
    assert "SLOT_MINUTES = 30" in source
    assert "return startMinutes + SLOT_MINUTES;" in function_body(source, "endOf")
    assert "A.setText(durationOutput" in function_body(source, "updateEnd")
    assert "LAST_START_MINUTES = 21 * 60 + 30" in source
    # Jour différent refusé : aucune fin après 22 h 00 n'est proposée.
    assert "CLOSING_MINUTES = 22 * 60" in source
    assert "minutes <= CLOSING_MINUTES" in function_body(source, "endChoices")


def test_note_is_limited_to_500_characters(page_client: TestClient) -> None:
    parser = parse(page_client.get("/nouvelle-reservation").text)
    tag, attrs = parser.by_id("note-reservation")
    assert tag == "textarea"
    assert attrs.get("maxlength") == "500"
    assert "NOTE_MAX_LENGTH = 500" in js("nouvelle-reservation.js")


# --- Critère 3 : résumé puis confirmation ---------------------------------------


def test_summary_lists_resources_date_times_and_note(page_client: TestClient) -> None:
    parser = parse(page_client.get("/nouvelle-reservation").text)
    tag, attrs = parser.by_id("resume")
    assert tag == "section"
    assert "hidden" in attrs
    for element_id in ("resume-ressources", "resume-date", "resume-heures", "resume-note"):
        parser.by_id(element_id)
    tag, attrs = parser.by_id("bouton-confirmer")
    assert tag == "button" and attrs.get("type") == "button"
    html = page_client.get("/nouvelle-reservation").text
    assert ">Confirmer la réservation</button>" in html
    body = function_body(js("nouvelle-reservation.js"), "showSummary")
    for element in ("summaryResources", "summaryDate", "summaryTimes", "summaryNote"):
        assert element in body
    assert "summary.hidden = false" in body


def test_only_the_confirm_button_posts_the_booking() -> None:
    source = js("nouvelle-reservation.js")
    # Un seul appel à POST /bookings, dans confirmBooking, branché sur le
    # bouton « Confirmer la réservation » du résumé.
    assert source.count("'/bookings'") == 1
    # Session 17 : l'appel est borné à CONFIRM_TIMEOUT_MS (15 secondes).
    assert (
        "A.api('/bookings', { method: 'POST', body: request.body, timeoutMs: CONFIRM_TIMEOUT_MS })"
        in function_body(source, "confirmBooking")
    )
    assert "confirmButton.addEventListener('click', confirmBooking)" in source
    assert source.count("confirmBooking") == 2
    submit = listener_body(source, "form", "submit")
    assert "event.preventDefault()" in submit
    assert "A.api" not in submit
    assert "showSummary(request)" in submit
    # Changer un choix après le résumé masque ce résumé.
    assert "hideSummary()" in function_body(source, "onChange")


def test_booking_body_built_by_page_is_accepted(member_client: TestClient) -> None:
    ids = resource_ids(member_client)
    chosen = [ids["Salle Démo Azur"], ids["Perceuse Démo n° 1"]]
    # Dernier créneau de la journée : 21 h 30 -> 22 h 00 (fin calculée).
    response = member_client.post(
        "/api/v1/bookings", json=page_body(chosen, "2030-01-16", "21:30", "22:00", NOTE)
    )
    assert response.status_code == 201, response.text
    booking = response.json()
    assert booking["start"] == "2030-01-16T21:30:00+01:00"
    assert booking["end"] == "2030-01-16T22:00:00+01:00"
    assert booking["note"] == NOTE
    assert {r["name"] for r in booking["resources"]} == {"Salle Démo Azur", "Perceuse Démo n° 1"}
    # Note vide : la page envoie null.
    empty_note = member_client.post(
        "/api/v1/bookings",
        json=page_body([ids["Salle Démo Bruyère"]], "2030-01-16", "08:00", "08:30", None),
    )
    assert empty_note.status_code == 201
    assert empty_note.json()["note"] is None


def test_booking_post_requires_csrf_token(member_client: TestClient) -> None:
    ids = resource_ids(member_client)
    token = member_client.headers.pop("X-CSRF-Token")
    refused = member_client.post(
        "/api/v1/bookings",
        json=page_body([ids["Salle Démo Azur"]], "2030-01-16", "10:00", "10:30", None),
    )
    assert refused.status_code == 403
    assert refused.json()["erreur"]["code"] == "csrf_invalid"
    member_client.headers["X-CSRF-Token"] = token
    # Le script obtient le jeton par GET /auth/me (commun.js).
    assert "withToken.csrf = token" in js("commun.js")


# --- Critère 4 : conflit et succès ------------------------------------------------


def test_conflict_shows_only_resource_names() -> None:
    source = js("nouvelle-reservation.js")
    body = function_body(source, "showSendError")
    assert "error.code === 'booking_conflict'" in body
    assert "TEXTS.conflictPrefix + namesOf(ids) + TEXTS.conflictSuffix" in body
    assert "details.resource_ids" in function_body(source, "idsFromDetails")
    assert "resource.name" in function_body(source, "nameOf")
    # Aucune autre donnée d'une réservation existante n'est lue.
    for field in ("display_name", "login", "user_id", ".user", "cancelled_by"):
        assert field not in source, field
    # commun.js transmet erreur.details.
    common = js("commun.js")
    assert "var details = erreur && erreur.details ? erreur.details : null;" in common
    assert "this.details = details" in common


def test_conflict_api_used_by_page_returns_only_ids(
    member_client: TestClient, other_member_client: TestClient
) -> None:
    ids = resource_ids(member_client)
    azur, perceuse, bruyere = (
        ids["Salle Démo Azur"],
        ids["Perceuse Démo n° 1"],
        ids["Salle Démo Bruyère"],
    )
    first = other_member_client.post(
        "/api/v1/bookings",
        json=page_body([azur, perceuse], "2030-01-16", "14:00", "14:30", "Note-secrete-autrui"),
    )
    assert first.status_code == 201
    conflict = member_client.post(
        "/api/v1/bookings",
        json=page_body([bruyere, azur, perceuse], "2030-01-16", "14:00", "14:30", None),
    )
    assert conflict.status_code == 409
    erreur = conflict.json()["erreur"]
    assert erreur["code"] == "booking_conflict"
    assert erreur["details"] == {"resource_ids": sorted([azur, perceuse])}
    for forbidden in ("Note-secrete-autrui", "Dominique", "membre2"):
        assert forbidden not in conflict.text
    # Aucune réservation partielle : Bruyère reste libre sur ce créneau.
    mine = member_client.get("/api/v1/bookings").json()
    assert mine["total"] == 0


def test_success_shows_message_and_link_to_my_bookings(page_client: TestClient) -> None:
    parser = parse(page_client.get("/nouvelle-reservation").text)
    tag, attrs = parser.by_id("succes")
    assert tag == "p" and "hidden" in attrs
    html = page_client.get("/nouvelle-reservation").text
    assert re.search(
        r'<p id="succes"[^>]*><a href="/mes-reservations">Voir mes réservations</a></p>', html
    )
    source = js("nouvelle-reservation.js")
    success = function_body(source, "showSuccess")
    assert "TEXTS.successPrefix" in success
    assert "success.hidden = false" in success
    # Le succès n'est affiché que dans le gestionnaire de réussite de l'appel.
    assert source.count("showSuccess(") == 2
    assert "TEXTS.successPrefix" not in function_body(source, "showSendError")


# --- Critère 5 : à venir, historique et états ---------------------------------------


def test_my_bookings_page_has_upcoming_and_history(page_client: TestClient) -> None:
    html = page_client.get("/mes-reservations").text
    assert re.search(r"<h2[^>]*>À venir</h2>", html)
    assert re.search(r"<h2[^>]*>Historique</h2>", html)
    parser = parse(html)
    for element_id in ("liste-a-venir", "liste-historique"):
        tag, _ = parser.by_id(element_id)
        assert tag == "ul"
    assert "<table" not in html


def test_state_labels_are_texts() -> None:
    source = js("mes-reservations.js")
    for label in ("Confirmée", "En cours", "Terminée", "Annulée"):
        assert f"'{label}'" in source, label
    state = function_body(source, "stateOf")
    assert "booking.status === 'annulee'" in state
    assert "now < start" in state and "now < end" in state
    assert "state === 'confirmed' || state === 'ongoing'" in function_body(source, "isUpcoming")
    assert "STATE_LABELS[state]" in function_body(source, "renderBooking")


def test_my_bookings_loads_every_page_and_keeps_own_bookings() -> None:
    source = js("mes-reservations.js")
    fetch = function_body(source, "fetchPage")
    assert "A.api('/bookings?page=' + page)" in fetch
    assert "fetchPage(page + 1, all)" in fetch
    assert "booking.user.id === currentUser.id" in function_body(source, "isMine")


def test_bookings_api_used_by_page_has_what_the_page_needs(
    member_client: TestClient,
    other_member_client: TestClient,
    admin_client: TestClient,
    app_clock: MutableClock,
) -> None:
    ids = resource_ids(member_client)
    azur = ids["Salle Démo Azur"]
    other_member_client.post(
        "/api/v1/bookings", json=page_body([azur], "2030-01-15", "12:00", "12:30", None)
    )
    created = member_client.post(
        "/api/v1/bookings", json=page_body([azur], "2030-01-15", "11:00", "11:30", NOTE)
    ).json()
    admin_own = admin_client.post(
        "/api/v1/bookings", json=page_body([azur], "2030-01-15", "13:00", "13:30", None)
    ).json()
    body = member_client.get("/api/v1/bookings", params={"page": 1}).json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["id"] == created["id"]
    for key in ("start", "end", "status", "note", "resources", "cancelled_at"):
        assert key in item
    assert "user" not in item
    # Administrateur : la page filtre sur user.id, fourni par l'API.
    admin_items = admin_client.get("/api/v1/bookings").json()["items"]
    assert len(admin_items) == 3
    me = admin_client.get("/api/v1/auth/me").json()["user"]
    assert [b["id"] for b in admin_items if b["user"]["id"] == me["id"]] == [admin_own["id"]]


# --- Critère 6 : annulation ------------------------------------------------------


def test_cancel_button_only_for_confirmed_not_started() -> None:
    source = js("mes-reservations.js")
    can_cancel = function_body(source, "canCancel")
    assert "booking.status === 'confirmee'" in can_cancel
    assert "stateOf(booking, now) === 'confirmed'" in can_cancel
    render = function_body(source, "renderBooking")
    assert "if (canCancel(booking, now))" in render
    assert "TEXTS.cancelButton" in render
    assert "cancelButton: 'Annuler la réservation'" in source


def test_cancel_asks_confirmation_and_never_shows_success_after_failure() -> None:
    source = js("mes-reservations.js")
    cancel = function_body(source, "cancelBooking")
    confirm_at = cancel.index("window.confirm(")
    api_at = cancel.index("A.api('/bookings/' + encodeURIComponent(booking.id) + '/cancel'")
    assert confirm_at < api_at
    assert "TEXTS.cancelAborted" in cancel[:api_at]
    # Succès seulement si l'API renvoie la réservation annulée.
    assert "updated.status !== 'annulee'" in cancel
    assert cancel.count("TEXTS.cancelledPrefix") == 1
    failure = cancel[cancel.index("function (error)") :]
    assert "TEXTS.cancelledPrefix" not in failure
    assert "TEXTS.cancelFailedPrefix + error.message" in failure
    assert "method: 'POST'" in cancel


def test_cancel_api_success_and_409_messages(
    member_client: TestClient, app_clock: MutableClock
) -> None:
    ids = resource_ids(member_client)
    future = member_client.post(
        "/api/v1/bookings",
        json=page_body([ids["Salle Démo Azur"]], "2030-01-16", "09:00", "09:30", None),
    ).json()
    done = member_client.post(f"/api/v1/bookings/{future['id']}/cancel")
    assert done.status_code == 200
    assert done.json()["status"] == "annulee"
    again = member_client.post(f"/api/v1/bookings/{future['id']}/cancel")
    assert again.status_code == 409
    assert again.json()["erreur"]["code"] == "booking_not_confirmed"
    assert again.json()["erreur"]["message"]

    # Réservation qui commence à l'instant courant, puis commencée.
    soon = member_client.post(
        "/api/v1/bookings",
        json=page_body([ids["Salle Démo Bruyère"]], "2030-01-15", "10:00", "10:30", None),
    ).json()
    app_clock.advance(timedelta(minutes=1))
    started = member_client.post(f"/api/v1/bookings/{soon['id']}/cancel")
    assert started.status_code == 409
    erreur = started.json()["erreur"]
    assert erreur["code"] == "booking_started"
    assert erreur["message"] == (
        "Cette réservation a déjà commencé : elle ne peut plus être annulée."
    )


def test_cancel_api_hides_bookings_of_others(
    member_client: TestClient, other_member_client: TestClient
) -> None:
    ids = resource_ids(member_client)
    other = other_member_client.post(
        "/api/v1/bookings",
        json=page_body([ids["Salle Démo Azur"]], "2030-01-16", "09:00", "09:30", None),
    ).json()
    response = member_client.post(f"/api/v1/bookings/{other['id']}/cancel")
    assert response.status_code == 404
    assert response.json()["erreur"]["code"] == "booking_not_found"


# --- Critère 7 : états dans une zone aria-live -------------------------------------


@pytest.mark.parametrize("path", MEMBER_PAGES)
def test_member_pages_have_live_status_zone(page_client: TestClient, path: str) -> None:
    parser = parse(page_client.get(path).text)
    tag, attrs = parser.by_id("etat")
    assert tag == "p"
    assert attrs.get("aria-live") == "polite"
    assert attrs.get("role") == "status"
    assert "A.setText(status, text)" in js(path.strip("/") + ".js")


def test_action_message_zone_is_live(page_client: TestClient) -> None:
    _, attrs = parse(page_client.get("/mes-reservations").text).by_id("message-action")
    assert attrs.get("aria-live") == "polite"
    assert "A.setText(actionMessage, text)" in js("mes-reservations.js")


def test_state_texts_are_distinct_french_texts() -> None:
    new_booking = static_text("nouvelle-reservation.js")
    my_bookings = static_text("mes-reservations.js")
    common = static_text("commun.js")
    texts = {
        "chargement ressources": ("Chargement des ressources…", new_booking),
        "chargement réservations": ("Chargement de vos réservations…", my_bookings),
        "vide ressources": (
            "Aucune ressource active ne peut être réservée pour le moment.",
            new_booking,
        ),
        "vide réservations": ("Vous n\\'avez encore aucune réservation.", my_bookings),
        "conflit": ("Créneau indisponible pour : ", new_booking),
        "réseau": (
            "Impossible de joindre le serveur. Vérifiez qu\\'il est lancé, puis réessayez.",
            common,
        ),
        "succès réservation": ("Réservation confirmée : ", new_booking),
        "succès annulation": ("Réservation annulée : le créneau du ", my_bookings),
        "échec annulation": ("Annulation impossible : ", my_bookings),
        # Session 17 (retour 5) : échec réseau ou délai dépassé à la confirmation.
        "résultat inconnu": (
            "Résultat inconnu : la réponse du serveur n\\'est pas arrivée et la réservation "
            "a pu être enregistrée. Vérifiez « Mes réservations » avant de recommencer. ",
            new_booking,
        ),
    }
    for key, (text, source) in texts.items():
        assert text in source, key
    values = [text for text, _ in texts.values()]
    assert len(set(values)) == len(values)
    # Les deux scripts affichent le message réseau commun.
    assert "A.MESSAGES.network" in new_booking
    assert "A.MESSAGES.network" in my_bookings


# --- Critère 8 : règles générales sur les nouveaux fichiers --------------------------


@pytest.mark.parametrize("name", NEW_FILES)
def test_new_files_never_insert_html(name: str) -> None:
    source = static_text(name)
    for forbidden in FORBIDDEN_JS:
        assert forbidden not in source, (name, forbidden)
    if name.endswith(".js"):
        assert "textContent" in static_text("commun.js")
        assert "'use strict'" in source


def test_common_css_still_within_390px() -> None:
    for path in sorted(STATIC_DIR.glob("*.css")):
        assert css_width_violations(path.read_text(encoding="utf-8")) == [], path.name


# --- Critère 9 : navigation et README -----------------------------------------------


@pytest.mark.parametrize("path", CONNECTED_PAGES)
def test_navigation_reaches_the_three_member_screens(page_client: TestClient, path: str) -> None:
    html = page_client.get(path).text
    nav = re.search(r"<nav[^>]*>(.*?)</nav>", html, re.DOTALL)
    assert nav
    for href, label in NAV_LINKS.items():
        assert re.search(rf'<a href="{href}"[^>]*>{label}</a>', nav.group(1)), (path, href)
    current = re.findall(r'<a href="([^"]+)" aria-current="page">', nav.group(1))
    assert current == [path]
    parser = parse(html)
    tag, attrs = parser.by_id("deconnexion")
    assert tag == "button" and attrs.get("type") == "button"
    assert "A.initNavigation(" in js(path.strip("/") + ".js")


def test_readme_describes_member_journey() -> None:
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    assert "`/nouvelle-reservation`" in readme
    assert "`/mes-reservations`" in readme
    for text in (
        "Vérifier la réservation",
        "Confirmer la réservation",
        "Annuler la réservation",
        "À venir",
        "Historique",
        "Confirmée",
        "En cours",
        "Terminée",
        "Annulée",
    ):
        assert text in readme, text
