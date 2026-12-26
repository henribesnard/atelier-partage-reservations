"""Authentification : connexion, sessions, anti-CSRF et dépendances d'accès.

- Le jeton de session vient de ``secrets.token_urlsafe(32)`` ; il n'est
  envoyé qu'au navigateur, dans le cookie ``atelier_session``. La table
  ``user_session`` n'en stocke que l'empreinte SHA-256 (hexadécimale).
- Une session expire après ``SESSION_IDLE_TIMEOUT`` sans activité ; chaque
  requête authentifiée met à jour ``last_seen_at``. L'heure vient de
  l'horloge injectée ``app.state.clock``.
- Toute requête authentifiée qui modifie l'état (``POST``, ``PUT``,
  ``PATCH``, ``DELETE``) doit porter l'en-tête ``X-CSRF-Token`` égal au jeton
  anti-CSRF de la session.
- ``current_user`` et ``require_admin`` sont les dépendances FastAPI à
  utiliser par les routes protégées. Les routeurs doivent être créés avec
  ``route_class=ProtectedRoute`` pour que le contrôle d'accès passe avant
  la validation du corps (un corps mal formé ne masque jamais un ``401`` ou
  un ``403``).

Ni mot de passe, ni jeton de session, ni jeton anti-CSRF n'est journalisé.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import sqlite3
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.dependencies.models import Dependant
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from app.config import get_db_path
from app.db import Clock, connect, format_utc, transaction, utc_now
from app.errors import ApiError
from app.passwords import hash_password, verify_password
from app.text_rules import (
    find_invalid_body,
    find_invalid_payload_text,
    invalid_text_error,
    url_invalid_text_location,
)

logger = logging.getLogger("app.auth")

SESSION_COOKIE = "atelier_session"
CSRF_HEADER = "X-CSRF-Token"
SESSION_IDLE_TIMEOUT = timedelta(hours=8)
SESSION_TOKEN_BYTES = 32
CSRF_TOKEN_BYTES = 32
ADMIN_ROLE = "administrateur"

# Méthodes qui ne modifient pas l'état : pas de jeton anti-CSRF exigé.
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

INVALID_CREDENTIALS_MESSAGE = "Identifiant ou mot de passe incorrect."
NOT_AUTHENTICATED_MESSAGE = "Session absente, expirée ou invalide : connectez-vous."
CSRF_INVALID_MESSAGE = "Jeton anti-CSRF absent ou invalide."
FORBIDDEN_MESSAGE = "Droits insuffisants pour cette action."


@dataclass(frozen=True)
class CurrentUser:
    """Utilisateur authentifié par la session de la requête."""

    id: int
    login: str
    display_name: str
    role: str
    session_id: int
    csrf_token: str

    @property
    def is_admin(self) -> bool:
        return self.role == ADMIN_ROLE

    def public(self) -> dict[str, Any]:
        """Champs renvoyés au client (jamais d'empreinte ni de jeton de session)."""
        return {
            "id": self.id,
            "login": self.login,
            "display_name": self.display_name,
            "role": self.role,
        }


def hash_session_token(token: str) -> str:
    """Empreinte SHA-256 (hexadécimale) du jeton de session."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _clock(request: Request) -> Clock:
    return getattr(request.app.state, "clock", utc_now)


def _db_path(request: Request) -> Any:
    return getattr(request.app.state, "db_path", None) or get_db_path()


def _open(request: Request) -> sqlite3.Connection:
    return connect(_db_path(request))


def _not_authenticated() -> ApiError:
    return ApiError(401, "not_authenticated", NOT_AUTHENTICATED_MESSAGE)


# Empreinte factice calculée une seule fois : un identifiant inconnu coûte
# le même calcul scrypt qu'un mauvais mot de passe.
_dummy_hash: str | None = None


def _get_dummy_hash() -> str:
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password(secrets.token_urlsafe(16))
    return _dummy_hash


# --- Authentification d'une requête -------------------------------------


def _check_csrf(request: Request, expected: str) -> None:
    """Lève ``403 csrf_invalid`` si une méthode modifiant l'état n'a pas le bon jeton."""
    if request.method.upper() in _SAFE_METHODS:
        return
    sent = request.headers.get(CSRF_HEADER, "")
    if not sent or not hmac.compare_digest(
        sent.encode("utf-8"), expected.encode("utf-8")
    ):
        raise ApiError(403, "csrf_invalid", CSRF_INVALID_MESSAGE)


def authenticate(request: Request) -> CurrentUser:
    """Renvoie l'utilisateur de la session de la requête.

    Lève ``401 not_authenticated`` si le cookie manque, est inconnu ou si la
    session a expiré (la ligne expirée est alors supprimée), puis
    ``403 csrf_invalid`` si la méthode modifie l'état et que l'en-tête
    ``X-CSRF-Token`` manque ou est faux. Met à jour ``last_seen_at``.
    """
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise _not_authenticated()
    token_hash = hash_session_token(token)
    now = _clock(request)()
    connection = _open(request)
    try:
        with transaction(connection):
            row = connection.execute(
                "SELECT s.id AS session_id, s.csrf_token, s.last_seen_at, "
                "u.id, u.login, u.display_name, u.role "
                "FROM user_session AS s JOIN user AS u ON u.id = s.user_id "
                "WHERE s.token_hash = ?",
                (token_hash,),
            ).fetchone()
            if row is None:
                raise _not_authenticated()
            last_seen = datetime.fromisoformat(row["last_seen_at"])
            if now - last_seen >= SESSION_IDLE_TIMEOUT:
                connection.execute(
                    "DELETE FROM user_session WHERE id = ?", (row["session_id"],)
                )
                expired = True
            else:
                # Une requête refusée faute de jeton anti-CSRF ne prolonge
                # pas la session : contrôle avant la mise à jour.
                _check_csrf(request, row["csrf_token"])
                connection.execute(
                    "UPDATE user_session SET last_seen_at = ? WHERE id = ?",
                    (format_utc(now), row["session_id"]),
                )
                expired = False
    finally:
        connection.close()
    if expired:
        raise _not_authenticated()

    user = CurrentUser(
        id=row["id"],
        login=row["login"],
        display_name=row["display_name"],
        role=row["role"],
        session_id=row["session_id"],
        csrf_token=row["csrf_token"],
    )
    return user


def check_admin(user: CurrentUser) -> CurrentUser:
    """Lève ``403 forbidden`` si l'utilisateur n'est pas administrateur."""
    if not user.is_admin:
        raise ApiError(403, "forbidden", FORBIDDEN_MESSAGE)
    return user


def current_user(request: Request) -> CurrentUser:
    """Dépendance : utilisateur connecté (``401`` / ``403 csrf_invalid`` sinon)."""
    return authenticate(request)


def require_admin(user: CurrentUser = Depends(current_user)) -> CurrentUser:
    """Dépendance : administrateur connecté (``403 forbidden`` pour un membre)."""
    return check_admin(user)


# --- Priorité du contrôle d'accès sur la validation ----------------------


def _required_access(dependant: Dependant) -> str | None:
    """``"admin"``, ``"user"`` ou ``None`` selon les dépendances de la route."""
    found: str | None = None
    stack = list(dependant.dependencies)
    while stack:
        dep = stack.pop()
        if dep.call is require_admin:
            return "admin"
        if dep.call is current_user:
            found = "user"
        stack.extend(dep.dependencies)
    return found


class ProtectedRoute(APIRoute):
    """Route dont le contrôle d'accès passe avant la validation de la requête.

    FastAPI lit et valide le corps JSON avant d'exécuter les dépendances :
    sans cette classe, un corps mal formé envoyé par un visiteur ou un
    membre à une route protégée recevrait ``400`` au lieu de ``401`` ou
    ``403``. En cas d'erreur de validation, l'accès est d'abord vérifié ;
    l'erreur ``400`` n'est renvoyée qu'à un utilisateur autorisé.
    """

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original = super().get_route_handler()
        access = _required_access(self.dependant)

        async def check_access(request: Request) -> None:
            if access is None:
                return
            user = await run_in_threadpool(authenticate, request)
            if access == "admin":
                check_admin(user)

        async def handler(request: Request) -> Response:
            # Texte invalide dans l'adresse (noté par InvalidTextMiddleware)
            # ou corps qui n'est pas de l'UTF-8 : 400 invalid_text, après le
            # contrôle d'accès (session 12).
            location = url_invalid_text_location(request.scope)
            if location is None:
                location = find_invalid_body(await request.body())
            if location is not None:
                await check_access(request)
                raise invalid_text_error(location)
            if access is None:
                return await original(request)
            try:
                return await original(request)
            except RequestValidationError:
                await check_access(request)
                raise

        return handler


# --- Routes ---------------------------------------------------------------

router = APIRouter(prefix="/auth", route_class=ProtectedRoute)


def _set_session_cookie(response: Response, token: str) -> None:
    # Pas d'attribut Secure : service local en HTTP (voir docs/API.md).
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="strict",
        path="/",
        secure=False,
    )


def _is_json(request: Request) -> bool:
    content_type = request.headers.get("content-type", "")
    return content_type.split(";", 1)[0].strip().lower() == "application/json"


def _invalid_login_body() -> ApiError:
    return ApiError(
        400,
        "invalid_request",
        "Requête invalide : corps JSON attendu avec les champs « login » et « password ».",
    )


def _find_user(request: Request, login: str) -> sqlite3.Row | None:
    connection = _open(request)
    try:
        return connection.execute(
            "SELECT id, login, display_name, role, password_hash FROM user WHERE login = ?",
            (login,),
        ).fetchone()
    finally:
        connection.close()


def _create_session(request: Request, user_id: int) -> tuple[str, str]:
    token = secrets.token_urlsafe(SESSION_TOKEN_BYTES)
    csrf_token = secrets.token_urlsafe(CSRF_TOKEN_BYTES)
    now = format_utc(_clock(request)())
    connection = _open(request)
    try:
        with transaction(connection):
            connection.execute(
                "INSERT INTO user_session (user_id, token_hash, csrf_token, created_at, last_seen_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, hash_session_token(token), csrf_token, now, now),
            )
    finally:
        connection.close()
    return token, csrf_token


@router.post("/login")
async def login(request: Request) -> Response:
    """Connexion par identifiant et mot de passe (corps JSON uniquement)."""
    if not _is_json(request):
        raise _invalid_login_body()
    raw = await request.body()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise invalid_text_error("body") from None
    try:
        payload = json.loads(text)
    except ValueError:
        raise _invalid_login_body() from None
    # Texte invalide (caractère de contrôle, U+D800 isolé) : refusé avant
    # toute autre validation et toute recherche du compte, pour que la
    # réponse soit la même que le compte existe ou non.
    invalid = find_invalid_payload_text(payload)
    if invalid is not None:
        raise invalid_text_error(f"body.{invalid}" if invalid else "body")
    if not isinstance(payload, dict):
        raise _invalid_login_body()
    login_value = payload.get("login")
    password = payload.get("password")
    if not isinstance(login_value, str) or not isinstance(password, str):
        raise _invalid_login_body()

    row = await run_in_threadpool(_find_user, request, login_value)
    password_hash = row["password_hash"] if row is not None else _get_dummy_hash()
    valid = await run_in_threadpool(verify_password, password, password_hash)
    if row is None or not valid:
        logger.info("Échec de connexion")
        raise ApiError(401, "invalid_credentials", INVALID_CREDENTIALS_MESSAGE)

    token, csrf_token = await run_in_threadpool(_create_session, request, row["id"])
    logger.info("Connexion réussie user_id=%s", row["id"])
    response = JSONResponse(
        {
            "user": {
                "id": row["id"],
                "login": row["login"],
                "display_name": row["display_name"],
                "role": row["role"],
            },
            "csrf_token": csrf_token,
        }
    )
    _set_session_cookie(response, token)
    return response


@router.post("/logout", status_code=204)
def logout(request: Request, user: CurrentUser = Depends(current_user)) -> Response:
    """Déconnexion : supprime la session en base et efface le cookie."""
    connection = _open(request)
    try:
        with transaction(connection):
            connection.execute(
                "DELETE FROM user_session WHERE id = ?", (user.session_id,)
            )
    finally:
        connection.close()
    logger.info("Déconnexion user_id=%s", user.id)
    response = Response(status_code=204)
    response.delete_cookie(
        SESSION_COOKIE, path="/", httponly=True, samesite="strict", secure=False
    )
    return response


@router.get("/me")
def me(user: CurrentUser = Depends(current_user)) -> dict[str, Any]:
    """Utilisateur connecté et jeton anti-CSRF de sa session."""
    return {"user": user.public(), "csrf_token": user.csrf_token}
