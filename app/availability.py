"""Disponibilité des ressources sur une période (session 05) : RG-03, RG-06, AC-04.

``GET /availability?start=…&end=…[&type=…][&resource_ids=1,2]`` renvoie les
ressources ``active`` et, pour chacune, les intervalles occupés par des
réservations ``confirmee`` qui chevauchent la période ``[start, end)``.

La réponse ne révèle jamais le réservant ni la note : seules les bornes des
intervalles occupés sont renvoyées (RG-06).

La réponse donne aussi ``now`` (session 16, retour 4) : l'instant courant
selon l'horloge du serveur (``app.state.clock``), en heure de Paris à la
seconde. L'interface s'en sert pour marquer « Passé » les créneaux dont le
début lui est strictement antérieur, sans dépendre de l'horloge du navigateur.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from app.auth import CurrentUser, ProtectedRoute, current_user
from app.config import get_db_path
from app.db import connect, format_utc
from app.errors import ApiError
from app.resources import ResourceType
from app.timeslots import (
    format_paris,
    get_now,
    parse_instant,
    parse_stored_utc,
    validate_period,
)

_ALLOWED_PARAMS = frozenset({"start", "end", "type", "resource_ids"})

# Plus grand entier accepté par SQLite (entier signé sur 64 bits).
_SQLITE_MAX_INT = 2**63 - 1

router = APIRouter(prefix="/availability", route_class=ProtectedRoute)


def _open(request: Request) -> sqlite3.Connection:
    return connect(getattr(request.app.state, "db_path", None) or get_db_path())


def _invalid_resource_ids() -> ApiError:
    return ApiError(
        400,
        "invalid_request",
        "Requête invalide : « resource_ids » attend des identifiants entiers séparés par des virgules.",
        [{"location": "query.resource_ids", "type": "invalid_resource_ids"}],
    )


def _parse_resource_ids(value: str) -> list[int]:
    """Lit ``1,2,3`` : entiers décimaux positifs, doublons ignorés, ordre conservé."""
    ids: list[int] = []
    for part in value.split(","):
        part = part.strip()
        if not part or not part.isascii() or not part.isdigit():
            raise _invalid_resource_ids()
        number = int(part)
        if number not in ids:
            ids.append(number)
    return ids


@router.get("")
def get_availability(
    request: Request,
    start: str = Query(),
    end: str = Query(),
    type: ResourceType | None = Query(default=None),
    resource_ids: str | None = Query(default=None),
    user: CurrentUser = Depends(current_user),
) -> dict[str, Any]:
    """Ressources actives et intervalles occupés sur ``[start, end)``."""
    unknown = sorted(set(request.query_params.keys()) - _ALLOWED_PARAMS)
    if unknown:
        raise ApiError(
            400,
            "invalid_request",
            "Requête invalide : paramètre inconnu.",
            [{"location": f"query.{name}", "type": "extra_forbidden"} for name in unknown],
        )
    period_start, period_end = validate_period(
        parse_instant(start, "query.start"), parse_instant(end, "query.end")
    )
    requested = _parse_resource_ids(resource_ids) if resource_ids is not None else None

    connection = _open(request)
    try:
        rows = connection.execute(
            "SELECT id, type, name FROM resource WHERE status = 'active' "
            "ORDER BY type, name, id"
        ).fetchall()
        active = {row["id"]: row for row in rows}
        if requested is not None:
            # Inconnue, archivée ou hors des entiers SQLite : même réponse.
            missing = [rid for rid in requested if rid > _SQLITE_MAX_INT or rid not in active]
            if missing:
                raise ApiError(404, "resource_not_found", "Ressource introuvable.")
        selected = [
            row
            for row in rows
            if (type is None or row["type"] == type)
            and (requested is None or row["id"] in requested)
        ]
        busy_rows = connection.execute(
            "SELECT br.resource_id, b.start_utc, b.end_utc "
            "FROM booking AS b JOIN booking_resource AS br ON br.booking_id = b.id "
            "WHERE b.status = 'confirmee' AND b.start_utc < ? AND b.end_utc > ? "
            "ORDER BY b.start_utc, b.end_utc, b.id",
            (format_utc(period_end), format_utc(period_start)),
        ).fetchall()
    finally:
        connection.close()

    busy: dict[int, list[dict[str, str]]] = {row["id"]: [] for row in selected}
    for row in busy_rows:
        intervals = busy.get(row["resource_id"])
        if intervals is not None:
            intervals.append(
                {
                    "start": format_paris(parse_stored_utc(row["start_utc"])),
                    "end": format_paris(parse_stored_utc(row["end_utc"])),
                }
            )

    return {
        "start": format_paris(period_start),
        "end": format_paris(period_end),
        "now": format_paris(get_now(request)),
        "resources": [
            {
                "id": row["id"],
                "name": row["name"],
                "type": row["type"],
                "busy": busy[row["id"]],
            }
            for row in selected
        ],
    }
