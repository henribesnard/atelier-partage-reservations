"""Réservations : création (session 07), consultation et annulation (session 08).

- ``POST /api/v1/bookings`` crée une réservation ``confirmee`` pour une à dix
  ressources sur un créneau d'une ou plusieurs demi-heures consécutives du même
  jour, de 30 minutes à 14 heures (RG-02 à RG-05, AC-05 à AC-07, retour 10).
- ``GET /api/v1/bookings`` liste les réservations visibles : les siennes pour
  un membre, toutes pour un administrateur (RG-06, AC-08, AC-10), avec
  filtres ``resource_id``, ``start``/``end`` (31 jours au plus) et
  ``status``, triées par début puis identifiant, paginées par 100.
- ``POST /api/v1/bookings/{id}/cancel`` annule une réservation (RG-07 à
  RG-09, décisions Q1 et Q3) : l'auteur tant qu'elle n'a pas commencé,
  l'administrateur sans restriction d'horaire. La réservation d'autrui est
  invisible pour un membre (``404 booking_not_found``). L'annulation change
  l'état et renseigne ``cancelled_at`` / ``cancelled_by`` ; rien n'est
  supprimé.

Ordre des contrôles de la création :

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
from enum import StrEnum
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Path, Query, Request
from pydantic import (
    BaseModel,
    ConfigDict,
    StrictInt,
    StrictStr,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.auth import CurrentUser, ProtectedRoute, current_user
from app.config import get_db_path
from app.db import connect, format_utc, transaction
from app.errors import ApiError
from app.text_rules import check_payload_texts
from app.timeslots import (
    format_paris,
    get_now,
    parse_instant,
    parse_stored_utc,
    validate_period,
    validate_slot,
)

logger = logging.getLogger("app.bookings")

API_PREFIX = "/api/v1"
MAX_RESOURCES = 10
NOTE_MAX_LENGTH = 500
PAGE_SIZE = 100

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

    @model_validator(mode="before")
    @classmethod
    def _check_texts(cls, data: Any) -> Any:
        # Avant toute autre validation (session 12, retour 1) : caractère de
        # contrôle ou demi-caractère de substitution isolé, dans un champ
        # connu ou non ; seule la note admet sauts de ligne et tabulations.
        return check_payload_texts(data, multiline_fields={"note"})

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


# --- Consultation et annulation (session 08) --------------------------------

# Paramètres acceptés par ``GET /bookings`` ; tout autre est refusé (400).
_LIST_PARAMS = frozenset({"resource_id", "start", "end", "status", "page"})

# Page la plus grande dont le décalage tient dans un entier SQLite.
_MAX_PAGE = _SQLITE_MAX_INT // PAGE_SIZE

_BOOKING_NOT_FOUND_MESSAGE = "Réservation introuvable."


class BookingStatus(StrEnum):
    """États d'une réservation (filtre ``status``)."""

    confirmee = "confirmee"
    annulee = "annulee"


def _booking_not_found() -> ApiError:
    return ApiError(404, "booking_not_found", _BOOKING_NOT_FOUND_MESSAGE)


def _format_stored(value: str | None) -> str | None:
    return None if value is None else format_paris(parse_stored_utc(value))


def _invalid_query(location: str, error_type: str, message: str) -> ApiError:
    return ApiError(
        400,
        "invalid_request",
        message,
        [{"location": location, "type": error_type}],
    )


def _items(
    connection: sqlite3.Connection, rows: list[sqlite3.Row], is_admin: bool
) -> list[dict[str, Any]]:
    """Met en forme des lignes ``booking`` (avec auteur) pour la réponse.

    ``user`` et ``cancelled_by`` ne sont renvoyés qu'à un administrateur.
    """
    if not rows:
        return []
    ids = [row["id"] for row in rows]
    resource_rows = connection.execute(
        "SELECT br.booking_id, r.id, r.name, r.type "
        "FROM booking_resource AS br JOIN resource AS r ON r.id = br.resource_id "
        f"WHERE br.booking_id IN ({_placeholders(len(ids))}) "
        "ORDER BY r.type, r.name, r.id",
        ids,
    ).fetchall()
    resources: dict[int, list[dict[str, Any]]] = {booking_id: [] for booking_id in ids}
    for row in resource_rows:
        resources[row["booking_id"]].append(
            {"id": row["id"], "name": row["name"], "type": row["type"]}
        )

    items: list[dict[str, Any]] = []
    for row in rows:
        item: dict[str, Any] = {
            "id": row["id"],
            "start": _format_stored(row["start_utc"]),
            "end": _format_stored(row["end_utc"]),
            "status": row["status"],
            "note": row["note"],
            "resources": resources[row["id"]],
            "created_at": _format_stored(row["created_at"]),
            "cancelled_at": _format_stored(row["cancelled_at"]),
        }
        if is_admin:
            item["user"] = {"id": row["user_id"], "display_name": row["user_display_name"]}
            item["cancelled_by"] = (
                None
                if row["cancelled_by"] is None
                else {"id": row["cancelled_by"], "display_name": row["canceller_display_name"]}
            )
        items.append(item)
    return items


_BOOKING_COLUMNS = (
    "b.id, b.user_id, b.start_utc, b.end_utc, b.status, b.note, b.created_at, "
    "b.cancelled_at, b.cancelled_by, u.display_name AS user_display_name, "
    "c.display_name AS canceller_display_name "
    "FROM booking AS b JOIN user AS u ON u.id = b.user_id "
    "LEFT JOIN user AS c ON c.id = b.cancelled_by"
)


@router.get("")
def list_bookings(
    request: Request,
    resource_id: int | None = Query(default=None, ge=1),
    start: str | None = Query(default=None),
    end: str | None = Query(default=None),
    status: BookingStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1, le=_MAX_PAGE),
    user: CurrentUser = Depends(current_user),
) -> dict[str, Any]:
    """Réservations visibles par l'utilisateur, filtrées et paginées par 100."""
    unknown = sorted(set(request.query_params.keys()) - _LIST_PARAMS)
    if unknown:
        raise ApiError(
            400,
            "invalid_request",
            "Requête invalide : paramètre inconnu.",
            [{"location": f"query.{name}", "type": "extra_forbidden"} for name in unknown],
        )
    if (start is None) != (end is None):
        missing = "query.end" if end is None else "query.start"
        raise _invalid_query(
            missing,
            "missing",
            "Requête invalide : « start » et « end » s'emploient ensemble.",
        )

    conditions: list[str] = []
    params: list[Any] = []
    if not user.is_admin:
        conditions.append("b.user_id = ?")
        params.append(user.id)
    if start is not None and end is not None:
        period_start, period_end = validate_period(
            parse_instant(start, "query.start"), parse_instant(end, "query.end")
        )
        # Chevauchement de [début, fin) avec la période (RG-03).
        conditions.append("b.start_utc < ? AND b.end_utc > ?")
        params.extend([format_utc(period_end), format_utc(period_start)])
    if status is not None:
        conditions.append("b.status = ?")
        params.append(status.value)
    if resource_id is not None:
        conditions.append(
            "EXISTS (SELECT 1 FROM booking_resource AS f "
            "WHERE f.booking_id = b.id AND f.resource_id = ?)"
        )
        params.append(resource_id)
    where = f"WHERE {' AND '.join(conditions)} " if conditions else ""

    connection = _open(request)
    try:
        # Transaction de lecture : comptage, page et ressources voient le
        # même état de la base.
        connection.execute("BEGIN")
        try:
            if resource_id is not None:
                exists = (
                    resource_id <= _SQLITE_MAX_INT
                    and connection.execute(
                        "SELECT 1 FROM resource WHERE id = ?", (resource_id,)
                    ).fetchone()
                    is not None
                )
                if not exists:
                    raise ApiError(404, "resource_not_found", "Ressource introuvable.")
            total = connection.execute(
                f"SELECT COUNT(*) FROM booking AS b {where}", params
            ).fetchone()[0]
            rows = connection.execute(
                f"SELECT {_BOOKING_COLUMNS} {where}"
                "ORDER BY b.start_utc, b.id LIMIT ? OFFSET ?",
                (*params, PAGE_SIZE, (page - 1) * PAGE_SIZE),
            ).fetchall()
            items = _items(connection, rows, user.is_admin)
        finally:
            if connection.in_transaction:
                connection.execute("COMMIT")
    finally:
        connection.close()
    return {"items": items, "page": page, "page_size": PAGE_SIZE, "total": total}


@router.post("/{booking_id}/cancel")
def cancel_booking(
    request: Request,
    booking_id: int = Path(),
    user: CurrentUser = Depends(current_user),
    now: datetime = Depends(get_now),
) -> dict[str, Any]:
    """Annule une réservation ``confirmee`` selon les règles Q1 et Q3.

    Contrôles, dans une transaction ``BEGIN IMMEDIATE`` :

    1. ``404 booking_not_found`` : identifiant inconnu, ou réservation d'un
       autre utilisateur pour un membre (son existence n'est pas révélée) ;
    2. ``409 booking_not_confirmed`` : réservation déjà ``annulee`` ;
    3. ``409 booking_started`` : pour un membre, début atteint ou dépassé
       selon l'horloge injectée. Un administrateur n'a pas cette limite.
    """
    if not 1 <= booking_id <= _SQLITE_MAX_INT:
        raise _booking_not_found()
    now_utc = format_utc(now)
    connection = _open(request)
    try:
        with transaction(connection):
            row = connection.execute(
                "SELECT id, user_id, start_utc, status FROM booking WHERE id = ?",
                (booking_id,),
            ).fetchone()
            if row is None or (not user.is_admin and row["user_id"] != user.id):
                raise _booking_not_found()
            if row["status"] != BookingStatus.confirmee:
                raise ApiError(
                    409,
                    "booking_not_confirmed",
                    "Cette réservation n'est pas confirmée : elle est déjà annulée.",
                )
            if not user.is_admin and row["start_utc"] <= now_utc:
                raise ApiError(
                    409,
                    "booking_started",
                    "Cette réservation a déjà commencé : elle ne peut plus être annulée.",
                )
            connection.execute(
                "UPDATE booking SET status = 'annulee', updated_at = ?, "
                "cancelled_at = ?, cancelled_by = ? WHERE id = ? AND status = 'confirmee'",
                (now_utc, now_utc, user.id, booking_id),
            )
            updated = connection.execute(
                f"SELECT {_BOOKING_COLUMNS} WHERE b.id = ?", (booking_id,)
            ).fetchall()
            items = _items(connection, updated, user.is_admin)
    finally:
        connection.close()
    logger.info(
        "Réservation annulée booking_id=%s par user_id=%s", booking_id, user.id
    )
    return items[0]


def register(app: FastAPI) -> None:
    """Enregistre les routes des réservations (``/api/v1/bookings``) sur ``app``.

    ``POST /bookings`` (session 07), ``GET /bookings`` et
    ``POST /bookings/{id}/cancel`` (session 08).
    """
    app.include_router(router, prefix=API_PREFIX)
