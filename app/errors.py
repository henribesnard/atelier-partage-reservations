"""Format d'erreur stable de l'API.

Toute erreur renvoie le corps ``{"erreur": {"code": ..., "message": ...}}``,
avec éventuellement ``details`` (et ``correlation_id`` pour une erreur
interne). Le code machine est en anglais, le message en français.

Journal d'une erreur interne (retour 9, journaliseur ``app.errors``) : un
seul enregistrement, de niveau ``ERROR``, qui contient l'identifiant de
corrélation renvoyé au client, la méthode et le chemin de la requête (sans
chaîne de requête), le nom qualifié du type de l'exception et de ses causes
chaînées (``__cause__`` et ``__context__``), et pour chacune la pile réduite à
fichier, ligne et fonction de chaque cadre. Il ne contient jamais le message
d'une exception, les variables locales, la ligne de code source (elle peut
porter une valeur littérale), les en-têtes (donc ni cookie), le corps, ni
``exc_info`` ou ``stack_info`` : ``logging`` ne formate donc aucune trace.
"""

from __future__ import annotations

import logging
import traceback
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


# Types d'erreur pydantic qui signalent un texte invalide : ``invalid_text``
# (``app.text_rules``) et ``string_unicode`` (chaîne non encodable en UTF-8).
_INVALID_TEXT_TYPES = frozenset({"invalid_text", "string_unicode"})


def _invalid_text_details(errors: Any) -> list[dict[str, str]]:
    """Emplacements des erreurs de texte invalide, sans valeur reçue."""
    from app.text_rules import is_valid_text  # import tardif : dépendance circulaire

    details: list[dict[str, str]] = []
    for error in errors:
        if error.get("type") not in _INVALID_TEXT_TYPES:
            continue
        parts = [str(part) for part in error.get("loc", ())]
        field = (error.get("ctx") or {}).get("field")
        if isinstance(field, str) and field:
            parts.append(field)
        location = ".".join(parts)
        # L'emplacement lui-même peut venir d'une clé invalide : il n'est
        # cité que s'il ne contient que des caractères admis.
        if not is_valid_text(location):
            location = parts[0] if parts else "body"
        entry = {"location": location, "type": "invalid_text"}
        if entry not in details:
            details.append(entry)
    return details


async def _validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Un texte invalide (session 12) prime sur toute autre erreur du corps.
    invalid_text = _invalid_text_details(exc.errors())
    if invalid_text:
        from app.text_rules import INVALID_TEXT_CODE, INVALID_TEXT_MESSAGE

        return JSONResponse(
            status_code=400,
            content=error_body(INVALID_TEXT_CODE, INVALID_TEXT_MESSAGE, invalid_text),
        )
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


# Nombre maximal d'exceptions chaînées décrites dans le journal.
_MAX_CHAINED_EXCEPTIONS = 10


def _type_name(exc: BaseException) -> str:
    """Nom qualifié du type, sans le message de l'exception."""
    exc_type = type(exc)
    module = exc_type.__module__
    if module == "builtins":
        return exc_type.__qualname__
    return f"{module}.{exc_type.__qualname__}"


def _frame_lines(exc: BaseException) -> list[str]:
    """Fichier, ligne et fonction de chaque cadre, sans source ni locales."""
    return [
        f"  {frame.f_code.co_filename}:{lineno} {frame.f_code.co_name}"
        for frame, lineno in traceback.walk_tb(exc.__traceback__)
    ]


def describe_exception(exc: BaseException) -> str:
    """Décrit une exception pour le journal sans aucune valeur qu'elle porte.

    Seuls les types (l'exception, puis ses causes chaînées) et les
    emplacements dans le code sont repris ; ni ``str(exc)``, ni ``args``,
    ni variables locales, ni ligne de source.
    """
    lines: list[str] = []
    seen: set[int] = set()
    current: BaseException | None = exc
    label = "exception"
    while current is not None and id(current) not in seen:
        if len(seen) >= _MAX_CHAINED_EXCEPTIONS:
            lines.append("autres causes chaînées omises")
            break
        seen.add(id(current))
        lines.append(f"{label}={_type_name(current)}")
        lines.extend(_frame_lines(current))
        if current.__cause__ is not None:
            current, label = current.__cause__, "cause"
        elif current.__context__ is not None and not current.__suppress_context__:
            current, label = current.__context__, "contexte"
        else:
            current = None
    return "\n".join(lines)


class InternalErrorMiddleware:
    """Intercepte toute exception imprévue et renvoie une erreur ``500``.

    La réponse ne contient qu'un message générique et un identifiant de
    corrélation aléatoire. Le journal ``app.errors`` reçoit un seul
    enregistrement avec ce même identifiant, la méthode, le chemin sans
    chaîne de requête, et la description de ``describe_exception`` (types et
    pile fichier/ligne/fonction) : jamais le message de l'exception, ses
    variables locales, ``exc_info`` ni la trace formatée.

    Si la réponse a déjà commencé (réponse en flux), elle ne peut plus être
    changée : l'exception est journalisée de la même façon puis absorbée, et
    le serveur ferme la connexion d'une réponse restée inachevée. Elle n'est
    pas relancée, sinon le serveur la journaliserait avec sa trace complète.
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
            # Ni en-têtes (cookies), ni chaîne de requête, ni corps, ni
            # message d'exception : voir la docstring du module.
            logger.error(
                "Erreur interne correlation_id=%s %s %s%s\n%s",
                correlation_id,
                scope.get("method", ""),
                scope.get("path", ""),
                " (réponse déjà commencée, interrompue)" if response_started else "",
                describe_exception(exc),
            )
            if response_started:
                # Impossible de changer une réponse déjà commencée : rendre
                # la main sans la terminer fait fermer la connexion.
                return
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
    # Repère les textes invalides du chemin et de la chaîne de requête
    # (session 12). Ajouté avant ``InternalErrorMiddleware``, il s'exécute à
    # l'intérieur de celui-ci.
    from app.text_rules import InvalidTextMiddleware

    app.add_middleware(InvalidTextMiddleware)
    app.add_middleware(InternalErrorMiddleware)
