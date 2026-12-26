import logging
import re
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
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

    @application.get(f"{API_PREFIX}/_test/value-error")
    def value_error_route() -> None:
        note = "note-locale-fictive"
        raise ValueError(f"Valeur refusée : valeur-saisie-fictive ({len(note)})")

    @application.get(f"{API_PREFIX}/_test/chained")
    def chained_route() -> None:
        try:
            raise KeyError("cause-saisie-fictive")
        except KeyError as cause:
            raise RuntimeError("effet-saisi-fictif") from cause

    @application.get(f"{API_PREFIX}/_test/streaming")
    def streaming_route() -> StreamingResponse:
        def chunks() -> Iterator[bytes]:
            yield b"debut;"
            raise ValueError("flux-saisi-fictif")

        return StreamingResponse(chunks(), media_type="text/plain")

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

    # Le journal garde le type, l'emplacement et le même identifiant, sans
    # le message de l'exception ni la trace formatée (retour 9).
    records = [r for r in caplog.records if r.name == "app.errors"]
    assert len(records) == 1
    record = records[0]
    message = record.getMessage()
    assert f"correlation_id={correlation_id}" in message
    assert "RuntimeError" in message
    assert re.search(r"test_errors\.py:\d+ crash_route", message)
    assert record.exc_info is None
    assert "détail technique secret" not in caplog.text
    assert "Traceback" not in caplog.text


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


def app_errors_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == "app.errors"]


def test_internal_error_log_excludes_message_and_locals(
    test_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    """Retour 9 : ni message d'exception ni variable locale dans les journaux."""
    with caplog.at_level(logging.DEBUG):
        response = test_client.get(f"{API_PREFIX}/_test/value-error")

    assert response.status_code == 500
    assert "valeur-saisie-fictive" not in caplog.text
    assert "note-locale-fictive" not in caplog.text
    assert "valeur-saisie-fictive" not in response.text


def test_internal_error_log_keeps_type_location_and_correlation_id(
    test_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        response = test_client.get(
            f"{API_PREFIX}/_test/value-error", params={"q": "requete-fictive"}
        )

    correlation_id = response.json()["erreur"]["correlation_id"]
    records = app_errors_records(caplog)
    assert len(records) == 1
    record = records[0]
    message = record.getMessage()

    assert "ValueError" in message
    assert f"correlation_id={correlation_id}" in message
    assert f"GET {API_PREFIX}/_test/value-error" in message
    # Chemin sans chaîne de requête (le client de test httpx journalise
    # lui-même l'URL complète : seul l'enregistrement de l'application compte).
    assert "requete-fictive" not in message
    assert "?" not in message
    # Chaque cadre de la pile : fichier, ligne et fonction.
    frames = re.findall(r"^  (\S+):(\d+) (\S+)$", message, flags=re.MULTILINE)
    assert len(frames) >= 2
    assert all(lineno.isdigit() and int(lineno) > 0 for _, lineno, _ in frames)
    assert frames[0][2] == "__call__" and frames[0][0].endswith("errors.py")
    assert frames[-1][0].endswith("test_errors.py")
    assert frames[-1][2] == "value_error_route"
    # Ni trace formatée ni pile attachée à l'enregistrement.
    assert record.exc_info is None
    assert record.exc_text is None
    assert record.stack_info is None
    assert "Traceback" not in caplog.text


def test_internal_error_log_excludes_chained_messages(
    test_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        response = test_client.get(f"{API_PREFIX}/_test/chained")

    assert response.status_code == 500
    assert "cause-saisie-fictive" not in caplog.text
    assert "effet-saisi-fictif" not in caplog.text
    assert "Traceback" not in caplog.text
    records = app_errors_records(caplog)
    assert len(records) == 1
    message = records[0].getMessage()
    # Le type de la cause chaînée est gardé, avec son emplacement.
    assert "RuntimeError" in message
    assert "KeyError" in message
    assert message.count(" chained_route") >= 2


def test_internal_error_after_response_start_logs_without_message(
    test_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        try:
            test_client.get(f"{API_PREFIX}/_test/streaming")
        except Exception:  # noqa: BLE001 - réponse interrompue : seul le journal compte
            pass

    assert "flux-saisi-fictif" not in caplog.text
    assert "Traceback" not in caplog.text
    records = app_errors_records(caplog)
    assert len(records) == 1
    message = records[0].getMessage()
    assert "ValueError" in message
    assert re.search(r"test_errors\.py:\d+ chunks$", message, flags=re.MULTILINE)
    assert records[0].exc_info is None
