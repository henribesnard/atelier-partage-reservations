"""Format d'erreur stable de l'API.

Toute erreur renvoie le corps ``{"erreur": {"code": ..., "message": ...}}``,
avec éventuellement ``details`` (et ``correlation_id`` pour une erreur
interne). Le code machine est en anglais, le message en français.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("app.errors")

INTERNAL_ERROR_MESSAGE = "Erreur interne du serveur."

# Codes et messages des erreurs HTTP produites par le routage.
_HTTP_ERRORS: dict[int, tuple[str, str]] = {
    400: ("invalid_request", "Requête invalide."),
    401: ("unauthorized", "Session absente ou invalide."),
    403: ("forbidden", "Droits insuffisants pour cette action."),
    404: ("not_found", "Ressource introuvable."),
    405: ("method_not_allowed", "Méthode non autorisée pour cette route."),
    409: ("conflict", "Conflit avec l'état actuel."),
}


class ApiError(Exception):
    """Erreur métier à renvoyer au client au format stable."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def error_body(code: str, message: str, details: Any = None, **extra: Any) -> dict[str, Any]:
    """Construit le corps d'erreur ``{"erreur": {...}}``."""
    erreur: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        erreur["details"] = details
    erreur.update(extra)
    return {"erreur": erreur}


async def _api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(exc.code, exc.message, exc.details),
    )


async def _validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Ni la valeur reçue ni le message anglais de pydantic ne sont renvoyés :
    # seuls l'emplacement du champ fautif et le type d'erreur le sont.
    details = [
        {
            "location": ".".join(str(part) for part in error.get("loc", ())),
            "type": str(error.get("type", "")),
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=400,
        content=error_body(
            "invalid_request",
            "Requête invalide : un paramètre ou le corps de la requête est incorrect.",
            details,
        ),
    )


async def _http_error_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    code, message = _HTTP_ERRORS.get(
        exc.status_code, ("http_error", "La requête n'a pas pu être traitée.")
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(code, message),
        headers=getattr(exc, "headers", None),
    )


class InternalErrorMiddleware:
    """Intercepte toute exception imprévue et renvoie une erreur ``500``.

    La trace complète part dans le journal avec un identifiant de corrélation
    aléatoire ; la réponse ne contient que ce même identifiant et un message
    générique.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception as exc:
            correlation_id = uuid.uuid4().hex
            # Seuls la méthode et le chemin sont journalisés : ni en-têtes
            # (cookies), ni chaîne de requête, ni corps.
            logger.error(
                "Erreur interne correlation_id=%s %s %s",
                correlation_id,
                scope.get("method", ""),
                scope.get("path", ""),
                exc_info=exc,
            )
            if response_started:
                # Impossible de changer une réponse déjà commencée.
                raise
            response = JSONResponse(
                status_code=500,
                content=error_body(
                    "internal_error",
                    INTERNAL_ERROR_MESSAGE,
                    correlation_id=correlation_id,
                ),
            )
            await response(scope, receive, send)


def install_error_handlers(app: FastAPI) -> None:
    """Branche les gestionnaires d'erreur sur l'application."""
    app.add_exception_handler(ApiError, _api_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_middleware(InternalErrorMiddleware)
