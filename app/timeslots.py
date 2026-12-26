"""Règles horaires de l'atelier (session 05) : RG-02, RG-03, RG-05.

- Fuseau de présentation : ``Europe/Paris`` (``zoneinfo``). Les instants sont
  stockés en UTC au format ``AAAA-MM-JJTHH:MM:SSZ`` (voir ``app.db``).
- ``parse_instant`` lit un instant ISO 8601 reçu du client : avec décalage
  (``Z``, ``+02:00``…) il est pris tel quel ; sans décalage, il est lu en
  heure de Paris. Le résultat est toujours en UTC.
- ``validate_slot`` applique la règle de créneau : une ou plusieurs
  demi-heures consécutives (de 30 minutes à 14 heures, session 18, retour
  10), début et fin le même jour civil de Paris, bornes alignées sur ``:00``
  ou ``:30``, entre 08 h 00 et 22 h 00 heure de Paris, début non passé selon
  l'horloge injectée.
- ``validate_period`` contrôle une période de consultation : début avant la
  fin, 31 jours au plus.
- ``get_now`` est la dépendance d'horloge des routes : elle lit l'horloge
  injectée ``app.state.clock`` (``create_app(clock=...)``) et peut aussi être
  remplacée par ``app.dependency_overrides[get_now]``.

Toute règle non respectée lève ``app.errors.ApiError`` avec le statut
``400`` et un code machine distinct.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import Request

from app.db import utc_now
from app.errors import ApiError

PARIS = ZoneInfo("Europe/Paris")

# Pas de la grille horaire : durée minimale d'une réservation et pas de ses
# bornes. La durée maximale (14 heures) découle de la plage d'ouverture.
SLOT_DURATION = timedelta(minutes=30)
OPENING_TIME = time(8, 0)
CLOSING_TIME = time(22, 0)
MAX_PERIOD = timedelta(days=31)

# Date et heure obligatoires, secondes facultatives, décalage facultatif.
_INSTANT_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?",
    re.ASCII,
)


def _invalid_datetime(field: str) -> ApiError:
    return ApiError(
        400,
        "invalid_datetime",
        "Date ou heure invalide : format ISO 8601 attendu (AAAA-MM-JJTHH:MM, décalage facultatif).",
        [{"location": field, "type": "invalid_datetime"}],
    )


def parse_instant(value: str, field: str = "instant") -> datetime:
    """Lit un instant ISO 8601 et le renvoie en UTC.

    Formats acceptés : ``AAAA-MM-JJTHH:MM`` ou ``AAAA-MM-JJTHH:MM:SS``,
    suivis ou non d'un décalage (``Z`` ou ``±HH:MM``). Sans décalage,
    l'instant est une heure locale de Paris. Une heure locale qui n'existe
    pas (heure sautée au passage à l'heure d'été) est refusée ; une heure
    locale ambiguë (répétée au passage à l'heure d'hiver) désigne sa
    première occurrence.

    ``field`` sert à indiquer le champ fautif dans ``details``.
    """
    if not isinstance(value, str) or not _INSTANT_PATTERN.fullmatch(value):
        raise _invalid_datetime(field)
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            local = parsed.replace(tzinfo=PARIS)
            result = local.astimezone(UTC)
            # Heure locale inexistante : l'aller-retour ne la retrouve pas.
            if result.astimezone(PARIS).replace(tzinfo=None) != parsed:
                raise _invalid_datetime(field)
        else:
            result = parsed.astimezone(UTC)
        # L'instant doit aussi être représentable en heure de Paris (bornes
        # extrêmes des années 1 et 9999).
        result.astimezone(PARIS)
        return result
    except (ValueError, OverflowError):
        raise _invalid_datetime(field) from None


def _require_aware(moment: datetime) -> datetime:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("instant sans fuseau horaire")
    return moment


def to_utc(moment: datetime) -> datetime:
    """Convertit un instant conscient de son fuseau en UTC."""
    return _require_aware(moment).astimezone(UTC)


def to_paris(moment: datetime) -> datetime:
    """Convertit un instant conscient de son fuseau en heure de Paris."""
    return _require_aware(moment).astimezone(PARIS)


def format_paris(moment: datetime) -> str:
    """ISO 8601 en heure de Paris, avec décalage : ``2030-06-03T08:00:00+02:00``."""
    return to_paris(moment).isoformat(timespec="seconds")


def parse_stored_utc(value: str) -> datetime:
    """Lit un instant stocké en base (``AAAA-MM-JJTHH:MM:SSZ``) en UTC."""
    return datetime.fromisoformat(value).astimezone(UTC)


def get_now(request: Request) -> datetime:
    """Dépendance FastAPI : instant courant (UTC) selon l'horloge injectée."""
    clock = getattr(request.app.state, "clock", utc_now)
    return to_utc(clock())


def _invalid_interval() -> ApiError:
    return ApiError(400, "invalid_interval", "La fin doit être postérieure au début.")


def validate_slot(start: datetime, end: datetime, now: datetime) -> tuple[datetime, datetime]:
    """Vérifie un créneau de réservation et renvoie ses bornes en UTC.

    Contrôles, dans cet ordre (``400`` au premier échec) :

    1. ``invalid_interval`` : fin avant ou égale au début ;
    2. ``invalid_duration`` : début et fin qui ne tombent pas le même jour
       civil de Paris (seul cas de ce code) ;
    3. ``slot_not_aligned`` : une borne hors ``:00`` / ``:30`` (secondes
       comprises) ;
    4. ``outside_opening_hours`` : début avant 08 h 00 ou fin après 22 h 00,
       heure de Paris, le jour du début ;
    5. ``slot_in_past`` : début antérieur à ``now`` (un début égal à
       ``now`` est accepté).

    Toute durée multiple de 30 minutes est donc acceptée, de 30 minutes à
    14 heures (08 h 00 à 22 h 00), le même jour. Les trois instants doivent être conscients de leur fuseau
    (``ValueError`` sinon).
    """
    start_utc = to_utc(start)
    end_utc = to_utc(end)
    now_utc = to_utc(now)

    if end_utc <= start_utc:
        raise _invalid_interval()
    if start_utc.astimezone(PARIS).date() != end_utc.astimezone(PARIS).date():
        raise ApiError(
            400,
            "invalid_duration",
            "Le début et la fin d'une réservation doivent tomber le même jour, heure de Paris.",
        )
    for bound in (start_utc, end_utc):
        local = bound.astimezone(PARIS)
        if local.minute not in (0, 30) or local.second or local.microsecond:
            raise ApiError(
                400,
                "slot_not_aligned",
                "Le début et la fin doivent tomber sur une heure pile ou une demi-heure.",
            )
    start_local = start_utc.astimezone(PARIS)
    day = start_local.date()
    opening = datetime.combine(day, OPENING_TIME, tzinfo=PARIS).astimezone(UTC)
    closing = datetime.combine(day, CLOSING_TIME, tzinfo=PARIS).astimezone(UTC)
    if start_utc < opening or end_utc > closing:
        raise ApiError(
            400,
            "outside_opening_hours",
            "L'atelier est ouvert de 08 h 00 à 22 h 00, heure de Paris.",
        )
    if start_utc < now_utc:
        raise ApiError(400, "slot_in_past", "Ce créneau est déjà commencé ou passé.")
    return start_utc, end_utc


def validate_period(start: datetime, end: datetime) -> tuple[datetime, datetime]:
    """Vérifie une période de consultation ``[start, end)`` et la renvoie en UTC.

    ``invalid_interval`` si la fin n'est pas postérieure au début,
    ``period_too_long`` si la période dépasse 31 jours (31 jours exactement
    sont acceptés).
    """
    start_utc = to_utc(start)
    end_utc = to_utc(end)
    if end_utc <= start_utc:
        raise _invalid_interval()
    if end_utc - start_utc > MAX_PERIOD:
        raise ApiError(
            400,
            "period_too_long",
            "La période consultée ne peut pas dépasser 31 jours.",
        )
    return start_utc, end_utc
