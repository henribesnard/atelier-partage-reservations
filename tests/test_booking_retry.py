"""Résultat inconnu après une coupure réseau à la confirmation (session 17, retour 5).

Quand la réponse à « Confirmer la réservation » n'arrive pas (échec de
``fetch`` ou 15 secondes sans réponse), l'écran « Nouvelle réservation » dit
que le résultat est inconnu et invite à vérifier « Mes réservations » avant
de recommencer. Confirmer de nouveau ne crée jamais de doublon : la règle de
non-chevauchement suffit (hypothèse Q4, aucune clé d'idempotence).

Comme pour les sessions 06 et 09, aucun navigateur ni Node n'est utilisé :
les tests lisent le source des scripts de ``app/static/`` et rejouent la
requête exacte sur l'API. La coupure réseau réelle est simulée en recette.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from tests.test_pages_connexion_disponibilite import parse
from tests.test_pages_membre import function_body, js, page_body, resource_ids

# FIXED_NOW (conftest) : 2030-01-15 09:00 UTC ; le créneau choisi est à venir.
DAY = "2030-01-16"
NOTE = "Note fictive de la session 17"


def failure_handler(source: str) -> str:
    """Gestionnaire d'échec (second argument de ``.then``) de ``POST /bookings``."""
    body = function_body(source, "confirmBooking")
    call = body.index("A.api('/bookings'")
    marker = "function (error)"
    start = body.index(marker, call)
    opening = body.index("{", start)
    depth = 0
    for position in range(opening, len(body)):
        if body[position] == "{":
            depth += 1
        elif body[position] == "}":
            depth -= 1
            if depth == 0:
                return body[opening : position + 1]
    raise AssertionError("gestionnaire d'échec non terminé")


def unknown_text(source: str) -> str:
    """Valeur de ``TEXTS.unknownResult`` dans ``nouvelle-reservation.js``."""
    marker = "unknownResult: '"
    start = source.index(marker) + len(marker)
    end = source.index("',", start)
    return source[start:end]


# --- Critère 1 : une seconde demande identique ne crée pas de doublon --------------


def test_same_booking_sent_twice_gives_201_then_409_and_one_booking(
    member_client: TestClient, db_path: Path
) -> None:
    ids = resource_ids(member_client)
    chosen = [ids["Salle Démo Azur"], ids["Perceuse Démo n° 1"]]
    body = page_body(chosen, DAY, "10:00", "10:30", NOTE)

    first = member_client.post("/api/v1/bookings", json=body)
    assert first.status_code == 201, first.text
    # La réponse est perdue (coupure) ; le membre confirme de nouveau.
    second = member_client.post("/api/v1/bookings", json=body)
    assert second.status_code == 409, second.text
    erreur = second.json()["erreur"]
    assert erreur["code"] == "booking_conflict"
    assert erreur["details"] == {"resource_ids": sorted(chosen)}

    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute(
            "SELECT b.id, b.status FROM booking AS b "
            "WHERE b.start_utc = ? AND b.end_utc = ?",
            ("2030-01-16T09:00:00Z", "2030-01-16T09:30:00Z"),
        ).fetchall()
        assert len(rows) == 1
        booking_id, status = rows[0]
        assert status == "confirmee"
        assert booking_id == first.json()["id"]
        linked = connection.execute(
            "SELECT resource_id FROM booking_resource WHERE booking_id = ? ORDER BY resource_id",
            (booking_id,),
        ).fetchall()
        assert [row[0] for row in linked] == sorted(chosen)
        total = connection.execute(
            "SELECT COUNT(*) FROM booking WHERE status = 'confirmee'"
        ).fetchone()[0]
        assert total == 1
    finally:
        connection.close()

    # « Mes réservations » montre l'unique réservation enregistrée.
    mine = member_client.get("/api/v1/bookings").json()
    assert mine["total"] == 1


# --- Critère 2 : délai borné avec AbortController ------------------------------------


def test_common_request_can_be_bounded_with_abort_controller() -> None:
    common = js("commun.js")
    body = function_body(common, "request")
    assert "options.timeoutMs" in body
    assert "new AbortController()" in body
    assert "init.signal = controller.signal" in body
    assert "controller.abort()" in body
    assert "setTimeout(" in body
    assert "clearTimeout(" in body
    # Sans délai demandé, aucun AbortController n'est créé (comportement inchangé).
    assert "if (timeoutMs > 0" in body
    # Un délai dépassé est une erreur réseau, jamais un succès.
    assert "new ApiCallError('network', MESSAGES.network" in body


def test_confirm_posts_booking_with_a_15_second_timeout() -> None:
    source = js("nouvelle-reservation.js")
    assert "var CONFIRM_TIMEOUT_MS = 15000;" in source
    assert (
        "A.api('/bookings', { method: 'POST', body: request.body, timeoutMs: CONFIRM_TIMEOUT_MS })"
        in function_body(source, "confirmBooking")
    )
    # Le chargement des ressources et des heures garde l'appel par défaut.
    assert source.count("CONFIRM_TIMEOUT_MS") == 2


# --- Critère 3 : retour 5, texte dédié au résultat inconnu ---------------------------


def test_network_failure_on_confirm_shows_unknown_result_not_generic_network() -> None:
    source = js("nouvelle-reservation.js")
    handler = failure_handler(source)
    assert "error.kind === 'network'" in handler
    assert "showUnknownResult()" in handler
    assert "A.MESSAGES.network" not in handler
    # Le texte dédié dit que le résultat est inconnu et cite « Mes réservations ».
    text = unknown_text(source)
    assert "inconnu" in text
    assert "Mes réservations" in text
    assert text != "Impossible de joindre le serveur. Vérifiez qu\\'il est lancé, puis réessayez."
    shown = function_body(source, "showUnknownResult")
    assert "showStatus(TEXTS.unknownResult)" in shown
    assert "A.MESSAGES.network" not in shown
    # L'échec réseau n'est plus confié à showSendError (qui afficherait
    # le message réseau générique de showError).
    network_branch = handler[handler.index("error.kind === 'network'") :]
    assert "return;" in network_branch[: network_branch.index("showSendError")]


# --- Critère 4 : zone aria-live, lien vers Mes réservations, bouton désactivé -------


def test_unknown_result_is_shown_in_live_zone_with_link(anonymous_client: TestClient) -> None:
    _, attrs = parse(anonymous_client.get("/nouvelle-reservation").text).by_id("etat")
    assert attrs.get("aria-live") == "polite"
    source = js("nouvelle-reservation.js")
    # showStatus écrit dans la zone #etat (aria-live).
    assert "var status = document.getElementById('etat');" in source
    assert "A.setText(status, text)" in function_body(source, "showStatus")
    shown = function_body(source, "showUnknownResult")
    assert "A.createElement('a', TEXTS.unknownLink)" in shown
    assert "link.href = MY_BOOKINGS_PAGE" in shown
    assert "status.appendChild(link)" in shown
    assert "var MY_BOOKINGS_PAGE = '/mes-reservations';" in source
    assert "Mes réservations" in source[source.index("unknownLink: '") :].split("\n")[0]
    # Toute autre écriture de l'état efface le lien (textContent).
    assert "textContent" in function_body(js("commun.js"), "setText")


def test_confirm_button_stays_disabled_while_sending() -> None:
    source = js("nouvelle-reservation.js")
    body = function_body(source, "confirmBooking")
    assert "if (!pending || sending)" in body
    before_call = body[: body.index("A.api('/bookings'")]
    assert "sending = true;" in before_call
    assert "confirmButton.disabled = true;" in before_call
    # Le bouton n'est réactivé que dans les gestionnaires de réponse.
    after_call = body[body.index("A.api('/bookings'") :]
    assert "confirmButton.disabled = false" not in before_call
    handler = failure_handler(source)
    assert handler.index("sending = false;") < handler.index("showUnknownResult()")
    # Après un résultat inconnu, le résumé est masqué : pas de nouvel envoi
    # direct, le membre vérifie « Mes réservations » puis vérifie de nouveau.
    assert "hideSummary()" in function_body(source, "showUnknownResult")
    assert "showSuccess(booking, request)" in after_call
    # Le résumé (et donc le bouton) ne se rouvre pas pendant un envoi.
    submit_guard = source[source.index("form.addEventListener('submit'") :]
    assert "if (sending)" in submit_guard[: submit_guard.index("readForm()")]


def test_resource_loading_keeps_generic_network_message() -> None:
    source = js("nouvelle-reservation.js")
    assert "A.MESSAGES.network" in function_body(source, "showError")
    assert "showError(error)" in function_body(source, "loadResources")


# --- Critère 6 : README, parcours membre ----------------------------------------------


def test_readme_member_journey_describes_unknown_result() -> None:
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    journey = readme[readme.index("### Parcours membre") : readme.index("### Parcours administrateur")]
    assert "résultat inconnu" in journey
    assert "15 secondes" in journey
    assert "vérifier **Mes réservations** avant de recommencer" in journey
    assert "doublon" in journey
