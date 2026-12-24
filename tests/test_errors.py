import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.errors import INTERNAL_ERROR_MESSAGE, ApiError
from app.main import API_PREFIX, create_app


class Payload(BaseModel):
    name: str
    count: int


def build_app() -> FastAPI:
    """Application réelle complétée de routes propres aux tests."""
    application = create_app()

    @application.get(f"{API_PREFIX}/_test/query")
    def query_route(limit: int) -> dict[str, int]:
        return {"limit": limit}

    @application.post(f"{API_PREFIX}/_test/body")
    def body_route(payload: Payload) -> dict[str, str]:
        return {"name": payload.name}

    @application.get(f"{API_PREFIX}/_test/api-error")
    def api_error_route() -> None:
        raise ApiError(409, "booking_conflict", "Créneau déjà réservé.", {"resource_id": 3})

    @application.get(f"{API_PREFIX}/_test/crash")
    def crash_route() -> None:
        raise RuntimeError("détail technique secret")

    return application


@pytest.fixture
def test_client() -> TestClient:
    return TestClient(build_app(), raise_server_exceptions=False)


def assert_error_shape(body: dict, code: str) -> dict:
    assert set(body) == {"erreur"}
    erreur = body["erreur"]
    assert erreur["code"] == code
    assert isinstance(erreur["message"], str) and erreur["message"]
    return erreur


def test_invalid_query_parameter_returns_400(test_client: TestClient) -> None:
    response = test_client.get(f"{API_PREFIX}/_test/query", params={"limit": "abc"})

    assert response.status_code == 400
    erreur = assert_error_shape(response.json(), "invalid_request")
    assert erreur["message"].startswith("Requête invalide")
    assert erreur["details"] == [{"location": "query.limit", "type": "int_parsing"}]
    # La valeur reçue n'est pas renvoyée.
    assert "abc" not in response.text


def test_missing_query_parameter_returns_400(test_client: TestClient) -> None:
    response = test_client.get(f"{API_PREFIX}/_test/query")

    assert response.status_code == 400
    assert_error_shape(response.json(), "invalid_request")


def test_invalid_json_body_returns_400(test_client: TestClient) -> None:
    response = test_client.post(f"{API_PREFIX}/_test/body", json={"name": "Perceuse", "count": "x"})

    assert response.status_code == 400
    erreur = assert_error_shape(response.json(), "invalid_request")
    assert {"location": "body.count", "type": "int_parsing"} in erreur["details"]


def test_malformed_json_returns_400(test_client: TestClient) -> None:
    response = test_client.post(
        f"{API_PREFIX}/_test/body",
        content=b"{pas du json",
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 400
    assert_error_shape(response.json(), "invalid_request")


def test_valid_requests_still_succeed(test_client: TestClient) -> None:
    assert test_client.get(f"{API_PREFIX}/_test/query", params={"limit": 5}).json() == {"limit": 5}
    response = test_client.post(f"{API_PREFIX}/_test/body", json={"name": "Salle A", "count": 2})
    assert response.json() == {"name": "Salle A"}


def test_api_error_uses_stable_format(test_client: TestClient) -> None:
    response = test_client.get(f"{API_PREFIX}/_test/api-error")

    assert response.status_code == 409
    assert response.json() == {
        "erreur": {
            "code": "booking_conflict",
            "message": "Créneau déjà réservé.",
            "details": {"resource_id": 3},
        }
    }


def test_api_error_without_details_omits_field(test_client: TestClient) -> None:
    application = build_app()

    @application.get(f"{API_PREFIX}/_test/forbidden")
    def forbidden() -> None:
        raise ApiError(403, "forbidden", "Droits insuffisants.")

    response = TestClient(application).get(f"{API_PREFIX}/_test/forbidden")

    assert response.status_code == 403
    assert response.json() == {"erreur": {"code": "forbidden", "message": "Droits insuffisants."}}


def test_unknown_api_route_returns_404(client: TestClient) -> None:
    response = client.get(f"{API_PREFIX}/route-inconnue")

    assert response.status_code == 404
    assert response.json() == {
        "erreur": {"code": "not_found", "message": "Ressource introuvable."}
    }


def test_wrong_method_returns_405(client: TestClient) -> None:
    response = client.post(f"{API_PREFIX}/health")

    assert response.status_code == 405
    assert_error_shape(response.json(), "method_not_allowed")
    assert "GET" in response.headers["allow"]


def test_unexpected_exception_returns_500_with_correlation_id(
    test_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR, logger="app.errors"):
        response = test_client.get(f"{API_PREFIX}/_test/crash")

    assert response.status_code == 500
    erreur = assert_error_shape(response.json(), "internal_error")
    assert erreur["message"] == INTERNAL_ERROR_MESSAGE
    correlation_id = erreur["correlation_id"]
    assert len(correlation_id) == 32
    assert set(erreur) == {"code", "message", "correlation_id"}
    # Aucun détail technique dans la réponse.
    assert "secret" not in response.text
    assert "RuntimeError" not in response.text
    assert "Traceback" not in response.text

    # La trace est dans le journal, avec le même identifiant.
    records = [r for r in caplog.records if r.name == "app.errors"]
    assert len(records) == 1
    record = records[0]
    assert correlation_id in record.getMessage()
    assert record.exc_info is not None
    assert isinstance(record.exc_info[1], RuntimeError)
    assert "détail technique secret" in caplog.text
    assert "Traceback" in caplog.text


def test_correlation_ids_are_unique(test_client: TestClient) -> None:
    first = test_client.get(f"{API_PREFIX}/_test/crash").json()["erreur"]["correlation_id"]
    second = test_client.get(f"{API_PREFIX}/_test/crash").json()["erreur"]["correlation_id"]

    assert first != second


def test_unexpected_exception_does_not_log_cookie_or_query(
    test_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR, logger="app.errors"):
        test_client.get(
            f"{API_PREFIX}/_test/crash",
            params={"note": "note-privee-fictive"},
            headers={"cookie": "session=cookie-fictif"},
        )

    assert "cookie-fictif" not in caplog.text
    assert "note-privee-fictive" not in caplog.text
