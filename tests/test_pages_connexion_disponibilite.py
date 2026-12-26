"""Interface web : écrans Connexion et Disponibilité (session 06).

Aucun navigateur ni Node n'est utilisé (Q7) : les tests lisent le HTML servi
avec ``html.parser`` et le texte des fichiers de ``app/static/``. Le rendu
réel au clavier et à 390 px est vérifié par le porteur au jalon H01.

Ces tests ne figent ni la liste complète des fichiers de ``app/static/`` ni
le contenu exact de la navigation : les sessions 09 et 10 y ajoutent des
pages et des liens. Les règles générales (en-têtes, langue, ``viewport``,
libellés, absence de script en ligne et de donnée) s'appliquent à toutes les
pages de ``ALL_PAGES`` ; la session 09 y a ajouté ses deux écrans et la
session 10 l'écran d'administration.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.auth import INVALID_CREDENTIALS_MESSAGE
from app.db import connect
from tests.conftest import MutableClock, login_client

STATIC_DIR = Path(__file__).resolve().parents[1] / "app" / "static"
PAGES = ["/connexion", "/disponibilite"]
# Toutes les pages servies : écrans de la session 06, parcours membre (09)
# et administration (10).
ALL_PAGES = PAGES + ["/nouvelle-reservation", "/mes-reservations", "/administration"]
VIEWPORT = "width=device-width, initial-scale=1"

# Note et réservant fictifs, insérés pour vérifier qu'aucune page ne les montre.
SECRET_NOTE = "Note-fictive-ne-doit-jamais-apparaitre-7f3a"


class PageParser(HTMLParser):
    """Collecte les éléments utiles aux contrôles d'accessibilité."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[tuple[str, dict[str, str | None]]] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.elements.append((tag, dict(attrs)))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        self.text.append(data)

    def find(self, tag: str) -> list[dict[str, str | None]]:
        return [attrs for name, attrs in self.elements if name == tag]

    def by_id(self, element_id: str) -> tuple[str, dict[str, str | None]]:
        matches = [(n, a) for n, a in self.elements if a.get("id") == element_id]
        assert len(matches) == 1, element_id
        return matches[0]


def parse(html: str) -> PageParser:
    parser = PageParser()
    parser.feed(html)
    parser.close()
    return parser


def static_text(name: str) -> str:
    return (STATIC_DIR / name).read_text(encoding="utf-8")


def js_files() -> list[Path]:
    files = sorted(STATIC_DIR.glob("*.js"))
    assert files
    return files


def css_files() -> list[Path]:
    files = sorted(STATIC_DIR.glob("*.css"))
    assert files
    return files


def strip_js_comments(source: str) -> str:
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)
    return re.sub(r"(?m)^\s*//.*$", "", source)


@pytest.fixture
def page_client(anonymous_client: TestClient) -> TestClient:
    return anonymous_client


# --- Critère 1 : pages servies sans session, sans donnée --------------------


@pytest.mark.parametrize("path", ALL_PAGES)
def test_page_is_served_as_html_without_session(page_client: TestClient, path: str) -> None:
    response = page_client.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "charset=utf-8" in response.headers["content-type"]
    assert "set-cookie" not in response.headers


def test_root_redirects_to_login(page_client: TestClient) -> None:
    response = page_client.get("/", follow_redirects=False)
    assert response.status_code in (302, 303, 307)
    assert response.headers["location"] == "/connexion"
    followed = page_client.get("/")
    assert followed.status_code == 200
    assert str(followed.url).endswith("/connexion")


def _insert_booking(db_path: Path) -> None:
    connection = connect(db_path)
    try:
        with connection:
            user_id = connection.execute(
                "SELECT id FROM user WHERE login = 'membre2'"
            ).fetchone()["id"]
            resource_id = connection.execute(
                "SELECT id FROM resource ORDER BY id LIMIT 1"
            ).fetchone()["id"]
            cursor = connection.execute(
                "INSERT INTO booking (user_id, start_utc, end_utc, status, note, created_at, updated_at) "
                "VALUES (?, ?, ?, 'confirmee', ?, ?, ?)",
                (
                    user_id,
                    "2030-01-15T09:00:00Z",
                    "2030-01-15T09:30:00Z",
                    SECRET_NOTE,
                    "2030-01-15T08:00:00Z",
                    "2030-01-15T08:00:00Z",
                ),
            )
            connection.execute(
                "INSERT INTO booking_resource (booking_id, resource_id) VALUES (?, ?)",
                (cursor.lastrowid, resource_id),
            )
    finally:
        connection.close()


@pytest.mark.parametrize("path", ALL_PAGES)
def test_pages_contain_no_booking_data(
    page_client: TestClient, db_path: Path, path: str
) -> None:
    _insert_booking(db_path)
    html = page_client.get(path).text
    for forbidden in (
        SECRET_NOTE,
        "Dominique Démo",
        "membre2",
        "Camille Démo",
        "Salle Démo Azur",
        "2030-01-15",
    ):
        assert forbidden not in html


@pytest.mark.parametrize("path", ALL_PAGES)
def test_pages_send_protective_headers(page_client: TestClient, path: str) -> None:
    response = page_client.get(path)
    assert response.headers["cache-control"] == "no-store"
    csp = response.headers["content-security-policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert response.headers["x-content-type-options"] == "nosniff"


def test_api_routes_still_take_precedence(page_client: TestClient) -> None:
    assert page_client.get("/api/v1/health").json() == {"status": "ok"}
    # Les pages ne donnent accès à aucune donnée protégée (AC-03).
    response = page_client.get(
        "/api/v1/availability", params={"start": "2030-01-15T08:00", "end": "2030-01-15T22:00"}
    )
    assert response.status_code == 401
    assert response.json()["erreur"]["code"] == "not_authenticated"


@pytest.mark.parametrize("path", ALL_PAGES)
def test_referenced_scripts_and_styles_are_served(page_client: TestClient, path: str) -> None:
    parser = parse(page_client.get(path).text)
    scripts = [attrs["src"] for attrs in parser.find("script")]
    styles = [attrs["href"] for attrs in parser.find("link") if attrs.get("rel") == "stylesheet"]
    assert "/static/commun.js" in scripts
    assert "/static/commun.css" in styles
    for url in scripts + styles:
        assert url and url.startswith("/static/"), url
        response = page_client.get(url)
        assert response.status_code == 200, url
    assert page_client.get("/static/commun.js").headers["content-type"].split(";")[0] in (
        "text/javascript",
        "application/javascript",
    )
    assert page_client.get("/static/commun.css").headers["content-type"].startswith("text/css")


@pytest.mark.parametrize("path", ALL_PAGES)
def test_pages_have_no_inline_script_nor_external_resource(
    page_client: TestClient, path: str
) -> None:
    parser = parse(page_client.get(path).text)
    for attrs in parser.find("script"):
        assert attrs.get("src"), "script en ligne interdit par la politique de sécurité"
    for name, attrs in parser.elements:
        for key, value in attrs.items():
            assert not key.startswith("on"), (name, key)
            if key in ("src", "href") and value:
                assert not re.match(r"^(https?:)?//", value), value
        assert name != "style"


def test_unknown_static_file_is_404(page_client: TestClient) -> None:
    assert page_client.get("/static/inexistant.js").status_code == 404


# --- Critère 2 : langue et viewport ------------------------------------------


@pytest.mark.parametrize("path", ALL_PAGES)
def test_page_language_and_viewport(page_client: TestClient, path: str) -> None:
    html = page_client.get(path).text
    assert '<html lang="fr">' in html
    assert f'<meta name="viewport" content="{VIEWPORT}">' in html
    parser = parse(html)
    assert [a.get("lang") for a in parser.find("html")] == ["fr"]
    assert [a.get("content") for a in parser.find("meta") if a.get("name") == "viewport"] == [
        VIEWPORT
    ]
    assert [a.get("charset") for a in parser.find("meta") if a.get("charset")] == ["utf-8"]


# --- Critère 3 : étiquettes et ordre de tabulation ---------------------------


@pytest.mark.parametrize("path", ALL_PAGES)
def test_every_field_has_an_associated_label(page_client: TestClient, path: str) -> None:
    parser = parse(page_client.get(path).text)
    label_targets = [attrs.get("for") for attrs in parser.find("label")]
    fields = [
        (name, attrs)
        for name, attrs in parser.elements
        if name in ("input", "select", "textarea")
    ]
    if path in PAGES:
        # Les écrans de la session 06 ont tous des champs ; « Mes
        # réservations » n'en a aucun dans son HTML.
        assert fields
    ids = [attrs.get("id") for _, attrs in parser.elements if attrs.get("id")]
    assert len(ids) == len(set(ids)), "identifiants en double"
    for name, attrs in fields:
        field_id = attrs.get("id")
        assert field_id, f"{name} sans id"
        assert label_targets.count(field_id) >= 1, f"{name}#{field_id} sans <label for>"
    for target in label_targets:
        assert target in ids, f"<label for={target!r}> ne vise aucun élément"


@pytest.mark.parametrize("path", ALL_PAGES)
def test_no_positive_tabindex(page_client: TestClient, path: str) -> None:
    parser = parse(page_client.get(path).text)
    for name, attrs in parser.elements:
        value = attrs.get("tabindex")
        if value is not None:
            assert int(value) <= 0, f"{name} tabindex={value}"


def test_parser_detects_missing_label_and_positive_tabindex() -> None:
    parser = parse('<label for="a">A</label><input id="a"><input id="b" tabindex="2">')
    targets = [a.get("for") for a in parser.find("label")]
    inputs = parser.find("input")
    assert [i["id"] in targets for i in inputs] == [True, False]
    assert int(inputs[1]["tabindex"] or 0) > 0


# --- Critère 4 : connexion ---------------------------------------------------


def test_login_page_form_and_live_region(page_client: TestClient) -> None:
    parser = parse(page_client.get("/connexion").text)
    _, login = parser.by_id("identifiant")
    _, password = parser.by_id("mot-de-passe")
    assert login.get("autocomplete") == "username"
    assert password.get("type") == "password"
    assert password.get("autocomplete") == "current-password"
    _, message = parser.by_id("message-connexion")
    assert message.get("aria-live") in ("polite", "assertive")
    scripts = [attrs["src"] for attrs in parser.find("script")]
    assert "/static/connexion.js" in scripts


def test_login_script_redirects_and_shows_api_message() -> None:
    source = strip_js_comments(static_text("connexion.js"))
    assert "'/auth/login'" in source
    assert "method: 'POST'" in source
    assert "AFTER_LOGIN_PAGE = '/disponibilite'" in source
    assert "A.goTo(AFTER_LOGIN_PAGE)" in source
    # Le message de l'API est écrit dans la zone aria-live, sans redirection
    # automatique sur le 401 « identifiants incorrects ».
    assert "redirectOn401: false" in source
    assert "getElementById('message-connexion')" in source
    assert "showError(error.message)" in source


def test_api_login_failure_message_is_neutral(page_client: TestClient) -> None:
    unknown = page_client.post("/api/v1/auth/login", json={"login": "inconnu", "password": "x"})
    wrong = page_client.post("/api/v1/auth/login", json={"login": "membre1", "password": "x"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()
    assert unknown.json()["erreur"]["message"] == INVALID_CREDENTIALS_MESSAGE


def test_common_script_reads_api_error_message() -> None:
    source = strip_js_comments(static_text("commun.js"))
    assert "body.erreur" in source
    assert "erreur.message" in source


# --- Critère 5 : filtres et créneaux -----------------------------------------


def test_availability_page_filters(page_client: TestClient) -> None:
    parser = parse(page_client.get("/disponibilite").text)
    tag, _ = parser.by_id("filtre-type")
    assert tag == "select"
    values = [
        attrs.get("value")
        for name, attrs in parser.elements
        if name == "option"
    ]
    assert set(values) >= {"", "salle", "equipement"}
    for field_id in ("filtre-debut", "filtre-fin"):
        tag, attrs = parser.by_id(field_id)
        assert tag == "input"
        assert attrs.get("type") == "date"
    assert "/static/disponibilite.js" in [a["src"] for a in parser.find("script")]


def test_availability_script_period_and_slots() -> None:
    source = strip_js_comments(static_text("disponibilite.js"))
    assert "'/availability?'" in source
    assert "MAX_DAYS = 31" in source
    assert "OPENING_HOUR = 8" in source
    assert "CLOSING_HOUR = 22" in source
    assert "SLOT_MINUTES = 30" in source
    assert "FREE = 'Libre'" in source
    assert "BUSY = 'Occupé'" in source
    assert "PAST = 'Passé'" in source
    assert "typeSelect.value === 'salle' || typeSelect.value === 'equipement'" in source
    # Le script n'utilise que les bornes des intervalles occupés.
    for field in ("display_name", "login", "user_id", "note"):
        assert f".{field}" not in source, field


def test_availability_api_used_by_page_hides_booker(
    member_client: TestClient, db_path: Path
) -> None:
    _insert_booking(db_path)
    response = member_client.get(
        "/api/v1/availability",
        params={"start": "2030-01-15T08:00", "end": "2030-01-15T22:00"},
    )
    assert response.status_code == 200
    body = response.text
    assert SECRET_NOTE not in body
    assert "Dominique" not in body
    assert "membre2" not in body
    busy = [r for r in response.json()["resources"] if r["busy"]]
    assert busy and busy[0]["busy"] == [
        {"start": "2030-01-15T10:00:00+01:00", "end": "2030-01-15T10:30:00+01:00"}
    ]


def test_availability_period_built_by_page_is_accepted_for_31_days(
    member_client: TestClient,
) -> None:
    # La page envoie début J 08:00 et fin J+30 22:00 (31 jours inclus).
    response = member_client.get(
        "/api/v1/availability",
        params={"start": "2030-01-01T08:00", "end": "2030-01-31T22:00", "type": "salle"},
    )
    assert response.status_code == 200
    assert {r["type"] for r in response.json()["resources"]} == {"salle"}
    too_long = member_client.get(
        "/api/v1/availability",
        params={"start": "2030-01-01T08:00", "end": "2030-02-01T22:00"},
    )
    assert too_long.status_code == 400
    assert too_long.json()["erreur"]["code"] == "period_too_long"


# --- Critère 6 : états et 401 ------------------------------------------------


def test_state_texts_are_distinct_french_texts() -> None:
    sources = "\n".join(static_text(name) for name in ("disponibilite.js", "commun.js"))
    login_html = static_text("connexion.html")
    texts = {
        "chargement": "Chargement des disponibilités…",
        "vide": "Aucune ressource ne correspond à ces critères.",
        "reseau": "Impossible de joindre le serveur. Vérifiez qu\\'il est lancé, puis réessayez.",
        "session": "Votre session a expiré. Reconnectez-vous pour continuer.",
    }
    for key, text in texts.items():
        assert text in sources or text in login_html, key
    assert texts["session"] in login_html
    assert len(set(texts.values())) == len(texts)
    # États d'un créneau (session 16) : trois textes français distincts.
    slot_states = {"FREE": "Libre", "BUSY": "Occupé", "PAST": "Passé"}
    for constant, text in slot_states.items():
        assert f"{constant} = '{text}'" in sources, constant
    assert len(set(slot_states.values())) == len(slot_states)


# --- Session 16 : créneaux passés (retour 4) ----------------------------------


def js_function_body(source: str, name: str) -> str:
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


BROWSER_CLOCK = ("Date.now(", "new Date()")


def test_slot_state_is_past_before_any_busy_test() -> None:
    source = strip_js_comments(static_text("disponibilite.js"))
    body = js_function_body(source, "slotState")
    assert "function slotState(slotStart, isBusy, now)" in source
    # Comparaison stricte avec l'heure du serveur : un début égal à now
    # n'est pas « Passé ».
    assert "slotStart < now" in body
    assert "<=" not in body
    assert body.index("return PAST;") < body.index("BUSY")
    assert body.index("return PAST;") < body.index("isBusy ?")
    assert "return isBusy ? BUSY : FREE;" in body
    # Ni l'horloge du navigateur, ni dans la fonction, ni dans le script.
    for forbidden in BROWSER_CLOCK:
        assert forbidden not in body, forbidden
        assert forbidden not in source, forbidden


def test_slot_state_uses_now_of_the_response() -> None:
    source = strip_js_comments(static_text("disponibilite.js"))
    render = js_function_body(source, "render")
    assert "A.parisDateTimeKey(body.now)" in render
    assert "renderResource(resource, days, now)" in render
    assert "renderDay(day, busyKeys, now, " in js_function_body(source, "renderResource")
    day = js_function_body(source, "renderDay")
    assert "slotState(slot.key + ':00', Boolean(busyKeys[slot.key]), now)" in day
    # Le texte de l'état est écrit par createElement (textContent).
    assert "A.createElement('span', slot.state, 'creneau-etat')" in day
    assert "STATE_CLASSES[PAST] = 'creneau creneau-passe'" in source
    assert "passé', 'passés'" in day


def test_common_paris_key_reads_an_instant_without_browser_clock() -> None:
    source = strip_js_comments(static_text("commun.js"))
    body = js_function_body(source, "parisDateTimeKey")
    assert "Date.parse(value)" in body
    assert "parisParts(date)" in body
    assert "getUTCSeconds()" in body
    for forbidden in BROWSER_CLOCK:
        assert forbidden not in body, forbidden
    assert "parisDateTimeKey: parisDateTimeKey" in source


def test_availability_page_shows_server_reference_time(page_client: TestClient) -> None:
    html = page_client.get("/disponibilite").text
    parser = parse(html)
    tag, _ = parser.by_id("heure-reference")
    assert tag == "p"
    assert "« Passé »" in html
    source = strip_js_comments(static_text("disponibilite.js"))
    assert "document.getElementById('heure-reference')" in source
    assert "'Heure de référence du serveur : '" in source
    assert "A.setText(referenceText, '')" in js_function_body(source, "clearResults")


def test_server_now_shares_the_slot_key_frame(
    anonymous_client: TestClient, app_clock: MutableClock
) -> None:
    # 2030-06-03 10 h 15 à Paris : la page compare 'AAAA-MM-JJTHH:MM:SS'.
    app_clock.now = datetime(2030, 6, 3, 8, 15, tzinfo=UTC)
    client = login_client(anonymous_client, "membre1")
    response = client.get(
        "/api/v1/availability", params={"start": "2030-06-03T08:00", "end": "2030-06-03T22:00"}
    )
    assert response.status_code == 200
    now = response.json()["now"]
    assert now == "2030-06-03T10:15:00+02:00"
    key = now[:19]
    slot_keys = [f"2030-06-03T{m // 60:02d}:{m % 60:02d}:00" for m in range(8 * 60, 22 * 60, 30)]
    past = [slot for slot in slot_keys if slot < key]
    assert past[0] == "2030-06-03T08:00:00" and past[-1] == "2030-06-03T10:00:00"
    assert len(past) == 5


def test_401_redirects_to_login() -> None:
    source = strip_js_comments(static_text("commun.js"))
    assert "LOGIN_PAGE = '/connexion'" in source
    assert "EXPIRED_LOGIN_PAGE = '/connexion?session=expiree'" in source
    assert "response.status === 401 && redirectOn401" in source
    assert "window.location.assign(path)" in source
    login = strip_js_comments(static_text("connexion.js"))
    assert "get('session') === 'expiree'" in login


def test_common_script_fetch_options() -> None:
    source = strip_js_comments(static_text("commun.js"))
    assert "credentials: 'same-origin'" in source
    assert "CSRF_HEADER = 'X-CSRF-Token'" in source
    assert "request('/auth/me'" in source
    assert "new Intl.DateTimeFormat('fr-FR'" in source
    assert "TIME_ZONE = 'Europe/Paris'" in source
    assert ".textContent" in source


# --- Critère 7 : aucune insertion HTML -----------------------------------------


FORBIDDEN_JS = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")


@pytest.mark.parametrize("forbidden", FORBIDDEN_JS)
def test_no_html_injection_api_in_scripts(forbidden: str) -> None:
    for path in js_files():
        assert forbidden not in path.read_text(encoding="utf-8"), path.name


@pytest.mark.parametrize("forbidden", FORBIDDEN_JS)
def test_no_html_injection_api_in_pages(forbidden: str) -> None:
    for path in sorted(STATIC_DIR.glob("*.html")):
        assert forbidden not in path.read_text(encoding="utf-8"), path.name


# --- Critère 8 : largeur et liste ---------------------------------------------

_LENGTH = re.compile(r"(-?\d*\.?\d+)(px|rem|em|vw|%|ch)?", re.IGNORECASE)
_WIDTH_DECLARATION = re.compile(r"(?<![-\w])(min-width|width)\s*:\s*([^;}]+)", re.IGNORECASE)


def _width_in_px(value: float, unit: str | None) -> float | None:
    unit = (unit or "").lower()
    if unit == "px" or (unit == "" and value == 0):
        return value
    if unit in ("rem", "em"):
        return value * 16
    if unit == "ch":
        return value * 8
    return None  # % et vw : relatives à l'écran, jamais au-delà de 100.


def css_width_violations(css: str) -> list[str]:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    violations = []
    for prop, value in _WIDTH_DECLARATION.findall(css):
        for number, unit in _LENGTH.findall(value):
            amount = float(number)
            if (unit or "").lower() in ("%", "vw"):
                if amount > 100:
                    violations.append(f"{prop}: {value.strip()}")
                continue
            px = _width_in_px(amount, unit)
            if px is None or px > 390:
                violations.append(f"{prop}: {value.strip()}")
    return violations


def test_css_width_checker_detects_violations() -> None:
    assert css_width_violations("a { width: 400px; }") == ["width: 400px"]
    assert css_width_violations("a { min-width: 30rem }") == ["min-width: 30rem"]
    assert css_width_violations("a { max-width: 60rem; width: 100%; min-width: 0 }") == []
    assert css_width_violations("a { border-width: 900px }") == []


def test_no_css_width_beyond_390px() -> None:
    for path in css_files():
        assert css_width_violations(path.read_text(encoding="utf-8")) == [], path.name


def test_css_has_visible_keyboard_focus() -> None:
    css = "\n".join(path.read_text(encoding="utf-8") for path in css_files())
    assert ":focus-visible" in css
    assert re.search(r":focus-visible\s*\{[^}]*outline:\s*3px solid", css)
    assert "outline: none" not in css and "outline:none" not in css


def test_availability_rendered_as_list_not_table(page_client: TestClient) -> None:
    html = page_client.get("/disponibilite").text
    assert "<table" not in html
    tag, _ = parse(html).by_id("liste-ressources")
    assert tag == "ul"
    for path in js_files():
        source = path.read_text(encoding="utf-8")
        assert "'table'" not in source and '"table"' not in source, path.name
    source = static_text("disponibilite.js")
    assert "createElement('ul'" in source
    assert "createElement('li'" in source
    css = "\n".join(path.read_text(encoding="utf-8") for path in css_files())
    assert "overflow-x" not in css
    assert "nowrap" not in css


# --- Critère 9 : déconnexion et README ----------------------------------------


def test_navigation_has_logout_button(page_client: TestClient) -> None:
    parser = parse(page_client.get("/disponibilite").text)
    assert parser.find("nav")
    tag, attrs = parser.by_id("deconnexion")
    assert tag == "button"
    assert attrs.get("type") == "button"
    assert any(a.get("href") == "/disponibilite" for a in parser.find("a"))


def test_logout_script_posts_with_csrf_then_shows_login() -> None:
    source = strip_js_comments(static_text("commun.js"))
    assert "api('/auth/logout', { method: 'POST'" in source
    assert "headers[CSRF_HEADER] = options.csrf" in source
    assert "withToken.csrf = token" in source
    assert "redirectToLogin(false)" in source
    assert "getElementById('deconnexion')" in source


def test_logout_api_requires_csrf_and_closes_session(member_client: TestClient) -> None:
    token = member_client.headers.pop("X-CSRF-Token")
    refused = member_client.post("/api/v1/auth/logout")
    assert refused.status_code == 403
    assert refused.json()["erreur"]["code"] == "csrf_invalid"
    done = member_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": token})
    assert done.status_code == 204
    assert member_client.get("/api/v1/auth/me").status_code == 401
    # Après la déconnexion, l'écran de connexion reste servi.
    assert member_client.get("/connexion").status_code == 200


def test_readme_describes_interface() -> None:
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    assert "## Interface" in readme
    assert "http://127.0.0.1:8000/" in readme
    assert "`/connexion`" in readme
    assert "`/disponibilite`" in readme
    assert "Se déconnecter" in readme


def test_docs_describe_past_slots_and_server_now() -> None:
    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "« Libre », « Occupé » ou « Passé »" in readme
    assert "heure de référence est celle du serveur" in readme
    api_doc = (root / "docs" / "API.md").read_text(encoding="utf-8")
    assert '"now": "2030-06-03T10:15:00+02:00"' in api_doc
    assert "- `now` : l'instant courant selon l'horloge du serveur" in api_doc
