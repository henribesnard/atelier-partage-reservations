"""Protection anti-CSRF des requêtes authentifiées (session 03, critère 6)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app import auth
from app.auth import CurrentUser, ProtectedRoute, current_user

LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/auth/me"


class _Counter(BaseModel):
    count: int


def _session_count(db_path: Path) -> int:
    connection = sqlite3.connect(db_path)
    try:
        return connection.execute("SELECT COUNT(*) FROM user_session").fetchone()[0]
    finally:
        connection.close()


def _assert_csrf_invalid(response) -> None:
    assert response.status_code == 403
    assert response.json() == {
        "erreur": {"code": "csrf_invalid", "message": auth.CSRF_INVALID_MESSAGE}
    }


def test_logout_without_csrf_header_is_403_and_keeps_session(
    member_client: TestClient, db_path: Path
) -> None:
    token = member_client.headers.pop("X-CSRF-Token")

    _assert_csrf_invalid(member_client.post(LOGOUT_URL))

    assert _session_count(db_path) == 1
    assert member_client.get(ME_URL).status_code == 200
    member_client.headers["X-CSRF-Token"] = token
    assert member_client.post(LOGOUT_URL).status_code == 204


@pytest.mark.parametrize(
    "value",
    ["", "faux", "x" * 43, " "],
)
def test_logout_with_wrong_csrf_value_is_403(
    member_client: TestClient, db_path: Path, value: str
) -> None:
    member_client.headers["X-CSRF-Token"] = value
    _assert_csrf_invalid(member_client.post(LOGOUT_URL))
    assert _session_count(db_path) == 1


def test_rejected_csrf_request_does_not_extend_session(
    member_client: TestClient, app_clock, db_path: Path
) -> None:
    from datetime import timedelta

    app_clock.advance(timedelta(hours=7))
    member_client.headers["X-CSRF-Token"] = "faux"
    _assert_csrf_invalid(member_client.post(LOGOUT_URL))

    connection = sqlite3.connect(db_path)
    try:
        last_seen = connection.execute("SELECT last_seen_at FROM user_session").fetchone()[0]
    finally:
        connection.close()
    assert last_seen == "2030-01-15T09:00:00Z"
    app_clock.advance(timedelta(hours=1))
    assert member_client.get(ME_URL).status_code == 401


def test_csrf_token_of_another_session_is_rejected(
    member_client: TestClient, other_member_client: TestClient, db_path: Path
) -> None:
    member_client.headers["X-CSRF-Token"] = other_member_client.headers["X-CSRF-Token"]
    _assert_csrf_invalid(member_client.post(LOGOUT_URL))
    assert _session_count(db_path) == 2


def test_csrf_token_with_extra_characters_is_rejected(member_client: TestClient) -> None:
    member_client.headers["X-CSRF-Token"] = member_client.headers["X-CSRF-Token"] + "a"
    _assert_csrf_invalid(member_client.post(LOGOUT_URL))


def test_csrf_token_in_body_or_query_is_not_enough(member_client: TestClient) -> None:
    token = member_client.headers.pop("X-CSRF-Token")
    _assert_csrf_invalid(
        member_client.post(f"{LOGOUT_URL}?csrf_token={token}", json={"csrf_token": token})
    )


def test_unauthenticated_post_is_401_before_csrf(anonymous_client: TestClient) -> None:
    response = anonymous_client.post(LOGOUT_URL)
    assert response.status_code == 401
    assert response.json()["erreur"]["code"] == "not_authenticated"


def test_get_does_not_require_csrf(member_client: TestClient) -> None:
    member_client.headers.pop("X-CSRF-Token")
    assert member_client.get(ME_URL).status_code == 200


def test_csrf_applies_to_every_state_changing_route_using_current_user(
    auth_app: FastAPI, member_client: TestClient
) -> None:
    router = APIRouter(prefix="/api/v1/test-csrf", route_class=ProtectedRoute)

    @router.api_route("/action", methods=["POST", "PUT", "PATCH", "DELETE"])
    def action(user: CurrentUser = Depends(current_user)) -> dict[str, str]:
        return {"by": user.login}

    auth_app.include_router(router)
    token = member_client.headers.pop("X-CSRF-Token")
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        _assert_csrf_invalid(member_client.request(method, "/api/v1/test-csrf/action"))
        _assert_csrf_invalid(
            member_client.request(
                method,
                "/api/v1/test-csrf/action",
                headers={"X-CSRF-Token": "faux"},
            )
        )
        ok = member_client.request(
            method, "/api/v1/test-csrf/action", headers={"X-CSRF-Token": token}
        )
        assert ok.status_code == 200
        assert ok.json() == {"by": "membre1"}


def test_csrf_checked_before_body_validation(
    auth_app: FastAPI, member_client: TestClient
) -> None:
    router = APIRouter(prefix="/api/v1/test-csrf", route_class=ProtectedRoute)

    @router.post("/with-body")
    def with_body(
        payload: _Counter, user: CurrentUser = Depends(current_user)
    ) -> dict[str, int]:
        return {"count": payload.count}

    auth_app.include_router(router)
    member_client.headers.pop("X-CSRF-Token")
    _assert_csrf_invalid(
        member_client.post(
            "/api/v1/test-csrf/with-body",
            content=b"{mal forme",
            headers={"Content-Type": "application/json"},
        )
    )
    _assert_csrf_invalid(member_client.post("/api/v1/test-csrf/with-body", json={}))
