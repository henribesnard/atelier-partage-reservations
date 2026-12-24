"""Réservations : création atomique multi-ressources (session 07).

``POST /api/v1/bookings`` crée une réservation ``confirmee`` pour une à dix
ressources sur un créneau standard (RG-03, RG-04, RG-05, AC-05 à AC-07).

Ordre des contrôles :

1. session puis jeton anti-CSRF (``401`` / ``403``), avant toute validation
   grâce à ``ProtectedRoute`` ;
2. corps strict (``400 invalid_request``) puis dates (``400
   invalid_datetime``) et règles de créneau de ``app.timeslots.validate_slot``
   utilisées telles quelles (``400``) ;
3. dans une seule transaction ``BEGIN IMMEDIATE`` (verrou d'écriture pris dès
   l'ouverture, ce qui sérialise deux demandes concurrentes) : existence des
   ressources (``404 resource_not_found``), état (``409
   resource_archived``), chevauchements ``[début, fin)`` parmi les
   réservations ``confirmee`` (``409 booking_conflict``), puis insertion de la
   réservation et de ses liaisons, et validation.

Le déclencheur ``booking_resource_no_overlap`` (migration 0001) reste le
dernier rempart : son ``sqlite3.IntegrityError`` (``booking_overlap``) est
traduit en ``409 booking_conflict``. Toute erreur annule la transaction
entière : aucune réservation ni liaison partielle ne subsiste.

La note n'est jamais journalisée ; une erreur de conflit ne révèle ni le nom,
ni l'auteur, ni la note de l'autre réservation.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Request
from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr, field_validator
from pydantic_core import PydanticCustomError

from app.auth import CurrentUser, ProtectedRoute, current_user
from app.config import get_db_path
from app.db import connect, format_utc, transaction
from app.errors import ApiError
from app.timeslots import format_paris, get_now, parse_instant, parse_stored_utc, validate_slot

logger = logging.getLogger("app.bookings")

API_PREFIX = "/api/v1"
MAX_RESOURCES = 10
NOTE_MAX_LENGTH = 500

# Plus grand entier accepté par SQLite (entier signé sur 64 bits).
_SQLITE_MAX_INT = 2**63 - 1

# Message du déclencheur anti-chevauchement (migration 0001).
_OVERLAP_TRIGGER_MESSAGE = "booking_overlap"

router = APIRouter(prefix="/bookings", route_class=ProtectedRoute)


class BookingCreate(BaseModel):
    """Corps de ``POST /bookings`` (champs inconnus refusés).

    ``note`` est rognée ; sa longueur se compte après rognage, en
    caractères ; vide après rognage, elle est enregistrée à ``null``.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    resource_ids: list[StrictInt]
    start: StrictStr
    end: StrictStr
    note: StrictStr | None = None

    @field_validator("resource_ids")
    @classmethod
    def _check_resource_ids(cls, value: list[int]) -> list[int]:
        if not value:
            raise PydanticCustomError(
                "resource_ids_empty", "Au moins une ressource est requise."
            )
        if len(value) > MAX_RESOURCES:
            raise PydanticCustomError(
                "resource_ids_too_many", "Dix ressources au plus par réservation."
            )
        if len(set(value)) != len(value):
            raise PydanticCustomError(
                "resource_ids_duplicate", "Une ressource est demandée deux fois."
            )
        return value

    @field_validator("note")
    @classmethod
    def _check_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if len(value) > NOTE_MAX_LENGTH:
            raise PydanticCustomError("note_too_long", "Note trop longue.")
        return value or None


def _open(request: Request) -> sqlite3.Connection:
    return connect(getattr(request.app.state, "db_path", None) or get_db_path())


def _conflict(resource_ids: list[int]) -> ApiError:
    return ApiError(
        409,
        "booking_conflict",
        "Une ou plusieurs ressources sont déjà réservées sur ce créneau.",
        {"resource_ids": sorted(resource_ids)},
    )


def _placeholders(count: int) -> str:
    # Uniquement des « ? » : les valeurs restent des paramètres liés.
    return ", ".join("?" for _ in range(count))


def _find_conflicts(
    connection: sqlite3.Connection, resource_ids: list[int], start_utc: str, end_utc: str
) -> list[int]:
    """Ressources demandées déjà liées à une réservation ``confirmee`` qui chevauche."""
    rows = connection.execute(
        "SELECT DISTINCT br.resource_id "
        "FROM booking_resource AS br JOIN booking AS b ON b.id = br.booking_id "
        f"WHERE br.resource_id IN ({_placeholders(len(resource_ids))}) "
        "AND b.status = 'confirmee' AND b.start_utc < ? AND b.end_utc > ? "
        "ORDER BY br.resource_id",
        (*resource_ids, end_utc, start_utc),
    ).fetchall()
    return [row["resource_id"] for row in rows]


def _insert_link(connection: sqlite3.Connection, booking_id: int, resource_id: int) -> None:
    """Insère une liaison ; le déclencheur anti-chevauchement peut la refuser."""
    connection.execute(
        "INSERT INTO booking_resource (booking_id, resource_id) VALUES (?, ?)",
        (booking_id, resource_id),
    )


def _create(
    connection: sqlite3.Connection,
    user_id: int,
    resource_ids: list[int],
    start_utc: str,
    end_utc: str,
    note: str | None,
    now_utc: str,
) -> tuple[int, list[sqlite3.Row]]:
    """Contrôles et écriture dans une transaction ``BEGIN IMMEDIATE``."""
    with transaction(connection):
        rows = connection.execute(
            "SELECT id, type, name, status FROM resource "
            f"WHERE id IN ({_placeholders(len(resource_ids))}) "
            "ORDER BY type, name, id",
            resource_ids,
        ).fetchall()
        found = {row["id"] for row in rows}
        unknown = [rid for rid in resource_ids if rid not in found]
        if unknown:
            raise ApiError(
                404,
                "resource_not_found",
                "Ressource introuvable.",
                {"resource_ids": sorted(unknown)},
            )
        archived = [row["id"] for row in rows if row["status"] != "active"]
        if archived:
            raise ApiError(
                409,
                "resource_archived",
                "Une ressource archivée ne peut pas être réservée.",
                {"resource_ids": sorted(archived)},
            )
        conflicts = _find_conflicts(connection, resource_ids, start_utc, end_utc)
        if conflicts:
            raise _conflict(conflicts)

        cursor = connection.execute(
            "INSERT INTO booking (user_id, start_utc, end_utc, status, note, created_at, updated_at) "
            "VALUES (?, ?, ?, 'confirmee', ?, ?, ?)",
            (user_id, start_utc, end_utc, note, now_utc, now_utc),
        )
        booking_id = int(cursor.lastrowid)
        for resource_id in resource_ids:
            try:
                _insert_link(connection, booking_id, resource_id)
            except sqlite3.IntegrityError as exc:
                if _OVERLAP_TRIGGER_MESSAGE in str(exc):
                    raise _conflict([resource_id]) from None
                raise
    return booking_id, rows


@router.post("", status_code=201)
def create_booking(
    request: Request,
    body: BookingCreate,
    user: CurrentUser = Depends(current_user),
    now: datetime = Depends(get_now),
) -> dict[str, Any]:
    """Crée une réservation ``confirmee`` pour toutes les ressources demandées ou aucune."""
    start, end = validate_slot(
        parse_instant(body.start, "body.start"),
        parse_instant(body.end, "body.end"),
        now,
    )
    # Hors des entiers SQLite ou non positif : aucune ressource ne peut
    # porter cet identifiant.
    out_of_range = [rid for rid in body.resource_ids if not 1 <= rid <= _SQLITE_MAX_INT]
    if out_of_range:
        raise ApiError(
            404,
            "resource_not_found",
            "Ressource introuvable.",
            {"resource_ids": sorted(out_of_range)},
        )

    start_utc = format_utc(start)
    end_utc = format_utc(end)
    now_utc = format_utc(now)
    connection = _open(request)
    try:
        booking_id, rows = _create(
            connection, user.id, body.resource_ids, start_utc, end_utc, body.note, now_utc
        )
    finally:
        connection.close()
    logger.info(
        "Réservation créée booking_id=%s user_id=%s ressources=%s",
        booking_id,
        user.id,
        len(rows),
    )
    return {
        "id": booking_id,
        "start": format_paris(start),
        "end": format_paris(end),
        "status": "confirmee",
        "note": body.note,
        "resources": [
            {"id": row["id"], "name": row["name"], "type": row["type"]} for row in rows
        ],
        "created_at": format_paris(parse_stored_utc(now_utc)),
    }


def register(app: FastAPI) -> None:
    """Enregistre les routes des réservations (``/api/v1/bookings``) sur ``app``."""
    app.include_router(router, prefix=API_PREFIX)
