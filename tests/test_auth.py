"""Connexion, sessions, expiration et dépendances d'accès (session 03)."""

from __future__ import annotations

import hashlib
import logging
import sqlite3
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app import auth
from app.auth import CurrentUser, ProtectedRoute, current_user, require_admin
from tests.conftest import DEMO_PASSWORDS, FIXED_NOW, MutableClock, login_client

LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/auth/me"
LOGOUT_URL = "/api/v1/auth/logout"


def _session_rows(db_path: Path) -> list[sqlite3.Row]:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        return connection.execute("SELECT * FROM user_session ORDER BY id").fetchall()
    finally:
        connection.close()


def _set_cookie_header(response) -> str:
    headers = [
        value
        for value in response.headers.get_list("set-cookie")
        if value.startswith(f"{auth.SESSION_COOKIE}=")
    ]
    assert len(headers) == 1
    return headers[0]


def _login(client: TestClient, login: str, password: str | None = None):
    return client.post(
        LOGIN_URL,
        json={"login": login, "password": password or DEMO_PASSWORDS[login]},
    )


# --- Critère 1 : connexion ------------------------------------------------


@pytest.mark.parametrize(
    ("login", "display_name", "role"),
    [
        ("membre1", "Camille Démo", "membre"),
        ("membre2", "Dominique Démo", "membre"),
        ("admin", "Alex Démo (administration)", "administrateur"),
    ],
)
def test_login_returns_user_csrf_token_and_cookie(
    anonymous_client: TestClient, login: str, display_name: str, role: str
) -> None:
    response = _login(anonymous_client, login)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"user", "csrf_token"}
    assert set(body["user"]) == {"id", "login", "display_name", "role"}
    assert isinstance(body["user"]["id"], int)
    assert body["user"]["login"] == login
    assert body["user"]["display_name"] == display_name
    assert body["user"]["role"] == role
    assert isinstance(body["csrf_token"], str) and len(body["csrf_token"]) >= 32

    cookie = _set_cookie_header(response)
    attributes = [part.strip().lower() for part in cookie.split(";")[1:]]
    assert "httponly" in attributes
    assert "samesite=strict" in attributes
    assert "path=/" in attributes
    assert "secure" not in attributes
    assert anonymous_client.cookies.get(auth.SESSION_COOKIE)


def test_login_accepts_json_with_charset(anonymous_client: TestClient) -> None:
    response = anonymous_client.post(
        LOGIN_URL,
        content=b'{"login": "membre1", "password": "plume-orange-17"}',
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    assert response.status_code == 200


# --- Critère 2 : message neutre -------------------------------------------


def test_unknown_login_and_wrong_password_give_same_401(
    anonymous_client: TestClient,
) -> None:
    unknown = _login(anonymous_client, "inconnu", "plume-orange-17")
    wrong_password = _login(anonymous_client, "membre1", "mauvais-mot-de-passe")
    wrong_case = _login(anonymous_client, "MEMBRE1", "plume-orange-17")
    other_password = _login(anonymous_client, "membre1", DEMO_PASSWORDS["membre2"])

    for response in (unknown, wrong_password, wrong_case, other_password):
        assert response.status_code == 401
        assert response.json() == {
            "erreur": {
                "code": "invalid_credentials",
                "message": auth.INVALID_CREDENTIALS_MESSAGE,
            }
        }
        assert "set-cookie" not in response.headers
    assert unknown.content == wrong_password.content


def test_failed_login_creates_no_session(
    anonymous_client: TestClient, db_path: Path
) -> None:
    _login(anonymous_client, "membre1", "faux")
    _login(anonymous_client, "personne", "faux")
    assert _session_rows(db_path) == []


@pytest.mark.parametrize(
    ("content", "content_type", "code"),
    [
        (b'{"login": "membre1", "password": "plume-orange-17"}', "text/plain", "invalid_request"),
        (b"login=membre1&password=plume-orange-17", "application/x-www-form-urlencoded", "invalid_request"),
        (b'{"login": "membre1", "password": "plume-orange-17"}', None, "invalid_request"),
        (b"{pas du json", "application/json", "invalid_request"),
        (b"\xff\xfe", "application/json", "invalid_text"),
        (b"[]", "application/json", "invalid_request"),
        (b'"membre1"', "application/json", "invalid_request"),
        (b"{}", "application/json", "invalid_request"),
        (b'{"login": "membre1"}', "application/json", "invalid_request"),
        (b'{"password": "plume-orange-17"}', "application/json", "invalid_request"),
        (b'{"login": 1, "password": "plume-orange-17"}', "application/json", "invalid_request"),
        (b'{"login": "membre1", "password": null}', "application/json", "invalid_request"),
    ],
)
def test_login_rejects_non_json_or_malformed_body(
    anonymous_client: TestClient, content: bytes, content_type: str | None, code: str
) -> None:
    # Session 12 : un corps qui n'est pas de l'UTF-8 valide (``\xff\xfe``)
    # est refusé par ``invalid_text`` (critère 5) ; les autres restent
    # ``invalid_request``.
    headers = {"Content-Type": content_type} if content_type else {}
    response = anonymous_client.post(LOGIN_URL, content=content, headers=headers)

    assert response.status_code == 400
    assert response.json()["erreur"]["code"] == code
    assert "set-cookie" not in response.headers


def test_login_does_not_require_csrf_token(anonymous_client: TestClient) -> None:
    assert "X-CSRF-Token" not in anonymous_client.headers
    assert _login(anonymous_client, "membre1").status_code == 200


# --- Critère 3 : jeton imprévisible, empreinte seule en base ---------------


def test_only_sha256_of_session_token_is_stored(
    anonymous_client: TestClient, db_path: Path
) -> None:
    response = _login(anonymous_client, "membre1")
    token = anonymous_client.cookies.get(auth.SESSION_COOKIE)
    assert token

    rows = _session_rows(db_path)
    assert len(rows) == 1
    row = rows[0]
    assert row["token_hash"] == hashlib.sha256(token.encode("utf-8")).hexdigest()
    assert row["user_id"] == response.json()["user"]["id"]
    assert row["csrf_token"] == response.json()["csrf_token"]
    assert row["created_at"] == row["last_seen_at"] == "2030-01-15T09:00:00Z"
    # Le jeton en clair n'apparaît dans aucune colonne.
    assert all(token not in str(value) for value in tuple(row))


def test_session_token_comes_from_secrets_token_urlsafe(
    anonymous_client: TestClient, db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    real = auth.secrets.token_urlsafe

    def spy(nbytes: int | None = None) -> str:
        calls.append(nbytes)
        return real(nbytes)

    monkeypatch.setattr(auth.secrets, "token_urlsafe", spy)
    _login(anonymous_client, "membre1")

    assert calls[0] == auth.SESSION_TOKEN_BYTES == 32
    token = anonymous_client.cookies.get(auth.SESSION_COOKIE)
    # 32 octets en base64 URL sans remplissage : 43 caractères.
    assert len(token) == 43


def test_each_login_gets_distinct_tokens(
    auth_app: FastAPI, db_path: Path
) -> None:
    tokens, csrf_tokens = set(), set()
    for _ in range(3):
        with TestClient(auth_app) as test_client:
            response = _login(test_client, "membre1")
            tokens.add(test_client.cookies.get(auth.SESSION_COOKIE))
            csrf_tokens.add(response.json()["csrf_token"])
    assert len(tokens) == 3 and len(csrf_tokens) == 3
    assert len(_session_rows(db_path)) == 3


# --- Critère 4 : /me et expiration ---------------------------------------


def test_me_without_cookie_is_401(anonymous_client: TestClient) -> None:
    response = anonymous_client.get(ME_URL)
    assert response.status_code == 401
    assert response.json()["erreur"]["code"] == "not_authenticated"


def test_me_with_unknown_cookie_is_401(anonymous_client: TestClient) -> None:
    anonymous_client.cookies.set(auth.SESSION_COOKIE, "jeton-inconnu")
    response = anonymous_client.get(ME_URL)
    assert response.status_code == 401
    assert response.json()["erreur"]["code"] == "not_authenticated"


def test_me_returns_user_when_logged_in(member_client: TestClient) -> None:
    response = member_client.get(ME_URL)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["login"] == "membre1"
    assert body["user"]["role"] == "membre"
    assert body["csrf_token"] == member_client.headers["X-CSRF-Token"]


def test_session_expires_after_8_hours_of_inactivity(
    member_client: TestClient, app_clock: MutableClock, db_path: Path
) -> None:
    app_clock.advance(timedelta(hours=8))

    response = member_client.get(ME_URL)
    assert response.status_code == 401
    assert response.json()["erreur"]["code"] == "not_authenticated"
    # La session expirée est supprimée et ne revit pas.
    assert _session_rows(db_path) == []
    app_clock.now = FIXED_NOW
    assert member_client.get(ME_URL).status_code == 401


def test_session_valid_just_before_8_hours(
    member_client: TestClient, app_clock: MutableClock
) -> None:
    app_clock.advance(timedelta(hours=8) - timedelta(seconds=1))
    assert member_client.get(ME_URL).status_code == 200


def test_activity_extends_session_and_updates_last_seen(
    member_client: TestClient, app_clock: MutableClock, db_path: Path
) -> None:
    app_clock.advance(timedelta(hours=7))
    assert member_client.get(ME_URL).status_code == 200
    assert _session_rows(db_path)[0]["last_seen_at"] == "2030-01-15T16:00:00Z"

    app_clock.advance(timedelta(hours=7))
    assert member_client.get(ME_URL).status_code == 200
    assert _session_rows(db_path)[0]["last_seen_at"] == "2030-01-15T23:00:00Z"
    assert _session_rows(db_path)[0]["created_at"] == "2030-01-15T09:00:00Z"


# --- Critère 5 : déconnexion ----------------------------------------------


def test_logout_deletes_session_and_old_cookie_gets_401(
    member_client: TestClient, db_path: Path
) -> None:
    old_token = member_client.cookies.get(auth.SESSION_COOKIE)
    assert len(_session_rows(db_path)) == 1

    response = member_client.post(LOGOUT_URL)

    assert response.status_code == 204
    assert response.content == b""
    assert _session_rows(db_path) == []
    cleared = _set_cookie_header(response).lower()
    assert "max-age=0" in cleared and "path=/" in cleared

    member_client.cookies.set(auth.SESSION_COOKIE, old_token)
    again = member_client.get(ME_URL)
    assert again.status_code == 401
    assert again.json()["erreur"]["code"] == "not_authenticated"
    assert member_client.post(LOGOUT_URL).status_code == 401


def test_logout_only_ends_own_session(
    member_client: TestClient, other_member_client: TestClient, db_path: Path
) -> None:
    assert member_client.post(LOGOUT_URL).status_code == 204
    assert other_member_client.get(ME_URL).status_code == 200
    rows = _session_rows(db_path)
    assert len(rows) == 1


def test_logout_without_session_is_401(anonymous_client: TestClient) -> None:
    response = anonymous_client.post(LOGOUT_URL, headers={"X-CSRF-Token": "x"})
    assert response.status_code == 401
    assert response.json()["erreur"]["code"] == "not_authenticated"


# --- Critère 7 : current_user et require_admin ----------------------------


class _Payload(BaseModel):
    name: str
    count: int


def _add_guarded_routes(application: FastAPI) -> None:
    router = APIRouter(prefix="/api/v1/test-guard", route_class=ProtectedRoute)

    @router.post("/admin")
    def admin_action(
        payload: _Payload, user: CurrentUser = Depends(require_admin)
    ) -> dict[str, object]:
        return {"by": user.login, "name": payload.name}

    @router.post("/admin-nobody", dependencies=[Depends(require_admin)])
    def admin_no_body() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/admin-query")
    def admin_query(limit: int, user: CurrentUser = Depends(require_admin)) -> dict[str, int]:
        return {"limit": limit}

    @router.post("/member")
    def member_action(
        payload: _Payload, user: CurrentUser = Depends(current_user)
    ) -> dict[str, object]:
        return {"by": user.login}

    application.include_router(router)


_BODIES = [
    {"json": {"name": "Salle", "count": 1}},
    {"json": {"name": "Salle", "count": 1, "role": "administrateur", "is_admin": True}},
    {"json": {}},
    {"json": {"count": "pas un nombre"}},
    {"json": []},
    {"content": b"{json mal forme", "headers": {"Content-Type": "application/json"}},
    {"content": b"role=administrateur", "headers": {"Content-Type": "text/plain"}},
    {},
]


@pytest.mark.parametrize("kwargs", _BODIES)
def test_require_admin_rejects_member_whatever_the_body(
    auth_app: FastAPI,
    member_client: TestClient,
    other_member_client: TestClient,
    kwargs: dict,
) -> None:
    _add_guarded_routes(auth_app)
    for client in (member_client, other_member_client):
        response = client.post("/api/v1/test-guard/admin", **kwargs)
        assert response.status_code == 403
        assert response.json()["erreur"]["code"] == "forbidden"

        response = client.post("/api/v1/test-guard/admin-nobody", **kwargs)
        assert response.status_code == 403
        assert response.json()["erreur"]["code"] == "forbidden"


def test_require_admin_rejects_member_with_invalid_query(
    auth_app: FastAPI, member_client: TestClient
) -> None:
    _add_guarded_routes(auth_app)
    for url in ("/api/v1/test-guard/admin-query", "/api/v1/test-guard/admin-query?limit=x"):
        response = member_client.get(url)
        assert response.status_code == 403
        assert response.json()["erreur"]["code"] == "forbidden"


def test_require_admin_accepts_admin_and_still_validates(
    auth_app: FastAPI, admin_client: TestClient
) -> None:
    _add_guarded_routes(auth_app)
    ok = admin_client.post("/api/v1/test-guard/admin", json={"name": "Salle", "count": 1})
    assert ok.status_code == 200
    assert ok.json() == {"by": "admin", "name": "Salle"}
    assert admin_client.post("/api/v1/test-guard/admin-nobody").status_code == 200

    for kwargs in _BODIES[2:]:
        response = admin_client.post("/api/v1/test-guard/admin", **kwargs)
        assert response.status_code == 400
        assert response.json()["erreur"]["code"] == "invalid_request"
    assert admin_client.get("/api/v1/test-guard/admin-query?limit=x").status_code == 400


@pytest.mark.parametrize("kwargs", _BODIES)
def test_protected_routes_reject_anonymous_whatever_the_body(
    auth_app: FastAPI, anonymous_client: TestClient, kwargs: dict
) -> None:
    _add_guarded_routes(auth_app)
    for url in ("/api/v1/test-guard/admin", "/api/v1/test-guard/member"):
        response = anonymous_client.post(url, **kwargs)
        assert response.status_code == 401
        assert response.json()["erreur"]["code"] == "not_authenticated"


def test_current_user_accepts_member(
    auth_app: FastAPI, member_client: TestClient
) -> None:
    _add_guarded_routes(auth_app)
    response = member_client.post(
        "/api/v1/test-guard/member", json={"name": "x", "count": 2}
    )
    assert response.status_code == 200
    assert response.json() == {"by": "membre1"}
    bad = member_client.post("/api/v1/test-guard/member", json={})
    assert bad.status_code == 400


# --- Critère 8 : journaux -------------------------------------------------


def test_logs_contain_no_password_nor_cookie(
    anonymous_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    wrong_password = "mot-de-passe-errone-9"

    assert _login(anonymous_client, "membre1", wrong_password).status_code == 401
    assert _login(anonymous_client, "inconnu", wrong_password).status_code == 401
    response = _login(anonymous_client, "membre1")
    assert response.status_code == 200
    token = anonymous_client.cookies.get(auth.SESSION_COOKIE)
    csrf_token = response.json()["csrf_token"]
    anonymous_client.headers["X-CSRF-Token"] = csrf_token
    assert anonymous_client.get(ME_URL).status_code == 200
    assert anonymous_client.post(LOGOUT_URL).status_code == 204

    text = caplog.text
    assert caplog.records, "les connexions doivent être journalisées"
    assert "Échec de connexion" in text and "Connexion réussie" in text
    for secret in (DEMO_PASSWORDS["membre1"], wrong_password, token, csrf_token):
        assert secret not in text
    for record in caplog.records:
        rendered = f"{record.getMessage()} {record.args!r}"
        for secret in (DEMO_PASSWORDS["membre1"], wrong_password, token, csrf_token):
            assert secret not in rendered


# --- Critère 9 : fixtures ------------------------------------------------


@pytest.mark.parametrize(
    ("fixture_name", "login", "role"),
    [
        ("member_client", "membre1", "membre"),
        ("other_member_client", "membre2", "membre"),
        ("admin_client", "admin", "administrateur"),
    ],
)
def test_logged_in_fixtures(
    request: pytest.FixtureRequest, fixture_name: str, login: str, role: str
) -> None:
    client: TestClient = request.getfixturevalue(fixture_name)
    assert client.headers.get("X-CSRF-Token")
    assert client.cookies.get(auth.SESSION_COOKIE)

    response = client.get(ME_URL)
    assert response.status_code == 200
    assert response.json()["user"]["login"] == login
    assert response.json()["user"]["role"] == role
    assert response.json()["csrf_token"] == client.headers["X-CSRF-Token"]


def test_fixtures_have_distinct_sessions(
    member_client: TestClient,
    other_member_client: TestClient,
    admin_client: TestClient,
) -> None:
    cookies = {
        c.cookies.get(auth.SESSION_COOKIE)
        for c in (member_client, other_member_client, admin_client)
    }
    tokens = {
        c.headers["X-CSRF-Token"]
        for c in (member_client, other_member_client, admin_client)
    }
    assert len(cookies) == 3 and len(tokens) == 3


def test_login_client_helper_can_reconnect(auth_app: FastAPI) -> None:
    with TestClient(auth_app) as test_client:
        login_client(test_client, "admin")
        assert test_client.get(ME_URL).json()["user"]["role"] == "administrateur"
