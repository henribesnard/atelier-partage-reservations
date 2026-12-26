"""Ressources : consultation, création et archivage (session 04).

- ``GET /resources`` : ressources actives pour tout utilisateur connecté,
  filtre facultatif ``type`` ; ``include_archived=true`` est réservé à
  l'administrateur (``403`` pour un membre).
- ``POST /resources`` : création d'une ressource ``active`` par un
  administrateur, corps validé strictement (champs inconnus refusés).
- ``POST /resources/{id}/archive`` : archivage par un administrateur ;
  ``status`` passe à ``archivee`` et ``archived_at`` est fixé. Aucune
  suppression : les réservations et liaisons qui référencent la ressource
  restent en base (RG-09).

Le contrôle d'accès (session, jeton anti-CSRF, rôle) passe avant la
validation grâce à ``ProtectedRoute`` (voir ``app.auth``).
"""

from __future__ import annotations

import sqlite3
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import (
    BaseModel,
    ConfigDict,
    StrictInt,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.auth import CurrentUser, ProtectedRoute, check_admin, current_user, require_admin
from app.config import get_db_path
from app.db import connect, format_utc, transaction, utc_now
from app.errors import ApiError
from app.text_rules import check_payload_texts, has_visible_character

NAME_MAX_LENGTH = 100
DESCRIPTION_MAX_LENGTH = 1000
USAGE_INFO_MAX_LENGTH = 500

# Plus grand entier accepté par SQLite (entier signé sur 64 bits).
_SQLITE_MAX_INT = 2**63 - 1

ResourceType = Literal["salle", "equipement"]

_ALLOWED_LIST_PARAMS = frozenset({"type", "include_archived"})

_PUBLIC_COLUMNS = "id, type, name, description, capacity, usage_info, status"

router = APIRouter(prefix="/resources", route_class=ProtectedRoute)


class ResourceCreate(BaseModel):
    """Corps de ``POST /resources``.

    Les textes sont rognés ; les longueurs se comptent après rognage, en
    caractères. ``usage_info`` vide après rognage équivaut à son absence.
    Le nom doit en outre contenir au moins un caractère visible (lettre,
    chiffre, ponctuation ou symbole Unicode ; session 13, retour 6) :
    sinon il est refusé avec le code ``name_empty``.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    type: ResourceType
    name: str
    description: str
    capacity: StrictInt | None = None
    usage_info: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _check_texts(cls, data: Any) -> Any:
        # Avant toute autre validation (session 12) : caractère de contrôle
        # ou demi-caractère de substitution isolé, dans un champ connu ou
        # non ; seule la description admet sauts de ligne et tabulations.
        return check_payload_texts(data, multiline_fields={"description"})

    @field_validator("name")
    @classmethod
    def _check_name(cls, value: str) -> str:
        value = value.strip()
        # Retour 6 (session 13) : un nom sans aucun caractère visible
        # (espaces, caractères de format, marques combinantes seules…) est
        # refusé comme un nom vide, avec le code existant ``name_empty``.
        if not has_visible_character(value):
            raise PydanticCustomError(
                "name_empty", "Le nom est obligatoire et doit contenir au moins un caractère visible."
            )
        if len(value) > NAME_MAX_LENGTH:
            raise PydanticCustomError("name_too_long", "Nom trop long.")
        return value

    @field_validator("description")
    @classmethod
    def _check_description(cls, value: str) -> str:
        value = value.strip()
        if len(value) > DESCRIPTION_MAX_LENGTH:
            raise PydanticCustomError("description_too_long", "Description trop longue.")
        return value

    @field_validator("capacity")
    @classmethod
    def _check_capacity(cls, value: int | None) -> int | None:
        if value is not None and not 1 <= value <= _SQLITE_MAX_INT:
            raise PydanticCustomError("capacity_out_of_range", "Capacité invalide.")
        return value

    @field_validator("usage_info")
    @classmethod
    def _check_usage_info(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        if info.data.get("type") == "equipement":
            raise PydanticCustomError(
                "usage_info_not_allowed",
                "Les informations d'usage sont réservées aux salles.",
            )
        value = value.strip()
        if len(value) > USAGE_INFO_MAX_LENGTH:
            raise PydanticCustomError("usage_info_too_long", "Informations d'usage trop longues.")
        return value or None


def _open(request: Request) -> sqlite3.Connection:
    return connect(getattr(request.app.state, "db_path", None) or get_db_path())


def _clock_now(request: Request) -> str:
    clock = getattr(request.app.state, "clock", utc_now)
    return format_utc(clock())


def _public(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "type": row["type"],
        "name": row["name"],
        "description": row["description"],
        "capacity": row["capacity"],
        "usage_info": row["usage_info"],
        "status": row["status"],
    }


def _not_found() -> ApiError:
    return ApiError(404, "resource_not_found", "Ressource introuvable.")


@router.get("")
def list_resources(
    request: Request,
    type: ResourceType | None = Query(default=None),
    include_archived: bool = Query(default=False),
    user: CurrentUser = Depends(current_user),
) -> dict[str, Any]:
    """Liste des ressources, triée par type puis nom puis identifiant."""
    unknown = sorted(set(request.query_params.keys()) - _ALLOWED_LIST_PARAMS)
    if unknown:
        raise ApiError(
            400,
            "invalid_request",
            "Requête invalide : paramètre inconnu.",
            [{"location": f"query.{name}", "type": "extra_forbidden"} for name in unknown],
        )
    if include_archived:
        check_admin(user)

    clauses: list[str] = []
    params: list[Any] = []
    if not include_archived:
        clauses.append("status = 'active'")
    if type is not None:
        clauses.append("type = ?")
        params.append(type)
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    connection = _open(request)
    try:
        rows = connection.execute(
            f"SELECT {_PUBLIC_COLUMNS} FROM resource{where} ORDER BY type, name, id",
            params,
        ).fetchall()
    finally:
        connection.close()
    return {"resources": [_public(row) for row in rows]}


@router.post("", status_code=201)
def create_resource(
    request: Request,
    body: ResourceCreate,
    user: CurrentUser = Depends(require_admin),
) -> dict[str, Any]:
    """Crée une ressource ``active``."""
    now = _clock_now(request)
    connection = _open(request)
    try:
        with transaction(connection):
            cursor = connection.execute(
                "INSERT INTO resource (type, name, description, capacity, usage_info, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'active', ?)",
                (body.type, body.name, body.description, body.capacity, body.usage_info, now),
            )
            row = connection.execute(
                f"SELECT {_PUBLIC_COLUMNS} FROM resource WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
    finally:
        connection.close()
    return _public(row)


@router.post("/{resource_id}/archive")
def archive_resource(
    request: Request,
    resource_id: int,
    user: CurrentUser = Depends(require_admin),
) -> dict[str, Any]:
    """Archive une ressource active : ``404`` si inconnue, ``409`` si déjà archivée."""
    if not 1 <= resource_id <= _SQLITE_MAX_INT:
        raise _not_found()
    now = _clock_now(request)
    connection = _open(request)
    try:
        with transaction(connection):
            row = connection.execute(
                "SELECT status FROM resource WHERE id = ?", (resource_id,)
            ).fetchone()
            if row is None:
                raise _not_found()
            if row["status"] == "archivee":
                raise ApiError(
                    409, "resource_already_archived", "Cette ressource est déjà archivée."
                )
            connection.execute(
                "UPDATE resource SET status = 'archivee', archived_at = ? WHERE id = ?",
                (now, resource_id),
            )
            updated = connection.execute(
                f"SELECT {_PUBLIC_COLUMNS} FROM resource WHERE id = ?", (resource_id,)
            ).fetchone()
    finally:
        connection.close()
    return _public(updated)
