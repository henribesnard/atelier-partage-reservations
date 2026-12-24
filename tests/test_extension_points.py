"""Points d'extension ``app.web.register`` et ``app.bookings.register`` (session 05)."""

from __future__ import annotations

from collections.abc import Callable
from types import ModuleType

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import bookings, web

MODULES = [pytest.param(web, id="web"), pytest.param(bookings, id="bookings")]


@pytest.mark.parametrize("module", MODULES)
def test_default_register_adds_no_route(module: ModuleType) -> None:
    application = FastAPI()
    before = list(application.routes)
    assert module.register(application) is None
    assert list(application.routes) == before


@pytest.mark.parametrize("module", MODULES)
def test_register_is_documented(module: ModuleType) -> None:
    assert module.__doc__
    assert module.register.__doc__


def test_create_app_calls_both_register_functions(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.main import create_app

    calls: list[tuple[str, FastAPI]] = []
    monkeypatch.setattr(web, "register", lambda app: calls.append(("web", app)))
    monkeypatch.setattr(bookings, "register", lambda app: calls.append(("bookings", app)))

    application = create_app()
    assert sorted(name for name, _ in calls) == ["bookings", "web"]
    assert all(app is application for _, app in calls)


def _adding_route(path: str, payload: dict[str, str]) -> Callable[[FastAPI], None]:
    def register(app: FastAPI) -> None:
        @app.get(path)
        def extension_route() -> dict[str, str]:
            return payload

    return register


@pytest.mark.parametrize(
    ("module", "path"),
    [
        pytest.param(web, "/extension-web", id="web"),
        pytest.param(bookings, "/api/v1/extension-bookings", id="bookings"),
    ],
)
def test_route_added_by_replaced_register_is_served(
    monkeypatch: pytest.MonkeyPatch, module: ModuleType, path: str
) -> None:
    from app.main import create_app

    monkeypatch.setattr(module, "register", _adding_route(path, {"source": module.__name__}))

    with TestClient(create_app()) as test_client:
        response = test_client.get(path)
        assert response.status_code == 200
        assert response.json() == {"source": module.__name__}
        # Les routes de l'API restent servies.
        assert test_client.get("/api/v1/health").json() == {"status": "ok"}


def test_without_replacement_the_extension_paths_are_not_served() -> None:
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        assert test_client.get("/extension-web").status_code == 404
        assert test_client.get("/api/v1/extension-bookings").status_code == 404
