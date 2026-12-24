"""Points d'extension ``app.web.register`` et ``app.bookings.register`` (session 05)."""

from __future__ import annotations

from collections.abc import Callable
from types import ModuleType

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import bookings, web

MODULES = [pytest.param(web, id="web"), pytest.param(bookings, id="bookings")]


# Routes que ``app.web.register`` ajoute depuis la session 06 (interface).
# Les sessions suivantes peuvent en ajouter d'autres : le contrôle porte sur
# leur présence, pas sur une liste fermée.
WEB_INTERFACE_PATHS = {"/", "/connexion", "/disponibilite", "/static"}


def _route_path(route: object) -> str:
    return getattr(route, "path", "")


def _assert_bookings_register_adds_only_create_route(
    application: FastAPI, before: list[object]
) -> None:
    """``bookings.register`` ajoute ``POST /api/v1/bookings`` (session 07),
    ``GET /api/v1/bookings`` et ``POST /api/v1/bookings/{id}/cancel`` (session 08).

    Selon la version de FastAPI, ``include_router`` peut ajouter un objet sans
    attribut ``path`` : la route est donc vérifiée par des requêtes réelles.
    """
    from app.errors import install_error_handlers

    # Les routes existantes sont conservées, dans le même ordre, et un seul
    # élément (le routeur des réservations) est ajouté.
    routes = list(application.routes)
    assert routes[: len(before)] == before
    assert len(routes) == len(before) + 1

    install_error_handlers(application)
    with TestClient(application) as test_client:
        # La route existe : sans session, le contrôle d'accès répond (et non 404).
        assert test_client.post("/api/v1/bookings", json={}).status_code == 401
        # La consultation (session 08) est servie : sans session, 401 (et non 405).
        assert test_client.get("/api/v1/bookings").status_code == 401
        # Rien d'autre n'est servi, ni sous ``/api/v1`` ni à la racine.
        assert test_client.get("/api/v1/route-inconnue").status_code == 404
        assert test_client.get("/").status_code == 404


@pytest.mark.parametrize("module", MODULES)
def test_default_register_adds_no_route(module: ModuleType) -> None:
    """``bookings.register`` n'ajoute que les routes des réservations (sessions 07, 08) ;
    ``web.register`` (session 06) n'ajoute que les routes de l'interface, sans
    rien sous ``/api/v1``."""
    application = FastAPI()
    before = list(application.routes)
    assert module.register(application) is None
    if module is bookings:
        _assert_bookings_register_adds_only_create_route(application, before)
        return

    # Les routes existantes sont conservées, dans le même ordre.
    assert list(application.routes)[: len(before)] == before
    added = {_route_path(route) for route in application.routes[len(before) :]}
    assert WEB_INTERFACE_PATHS <= added
    # Aucun montage à la racine (chemin vide), qui capterait tout ``/api/v1``.
    assert "" not in added
    assert not any(
        path == "/api/v1" or path.startswith("/api/v1/") or path == "/api"
        for path in added
    )


def test_web_register_does_not_mask_api_routes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Dans l'application, les routes ``/api/v1`` précèdent celles de l'interface
    et restent servies telles quelles."""
    from app.main import create_app

    application = create_app()
    monkeypatch.setattr(web, "register", lambda app: None)
    without_web = create_app()

    # Les routes de l'interface sont ajoutées après toutes celles de l'API.
    routes = list(application.routes)
    api_count = len(without_web.routes)
    assert [type(route) for route in routes[:api_count]] == [
        type(route) for route in without_web.routes
    ]
    web_paths = {_route_path(route) for route in routes[api_count:]}
    assert WEB_INTERFACE_PATHS <= web_paths

    with TestClient(application) as test_client:
        assert test_client.get("/api/v1/health").json() == {"status": "ok"}
        response = test_client.get("/api/v1/route-inconnue")
        assert response.status_code == 404
        assert response.headers["content-type"].startswith("application/json")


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
