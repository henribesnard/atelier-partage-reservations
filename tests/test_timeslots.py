"""Règles horaires (session 05) : lecture des instants, créneau, période, horloge."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.errors import ApiError
from app.timeslots import (
    PARIS,
    format_paris,
    get_now,
    parse_instant,
    parse_stored_utc,
    to_paris,
    to_utc,
    validate_period,
    validate_slot,
)
from tests.conftest import FIXED_NOW

# Horloge fixe pour les créneaux : 2030-06-03 07:00 UTC = 09:00 heure de Paris.
NOW = datetime(2030, 6, 3, 7, 0, tzinfo=UTC)


def paris(year: int, month: int, day: int, hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=PARIS)


def error_of(excinfo: pytest.ExceptionInfo[ApiError]) -> tuple[int, str]:
    return excinfo.value.status_code, excinfo.value.code


# --- Lecture des instants ---------------------------------------------------


def test_naive_instant_is_read_in_paris_on_dst_day() -> None:
    result = parse_instant("2030-03-31T10:00")
    assert result.isoformat() == "2030-03-31T08:00:00+00:00"
    assert result.tzinfo is UTC


def test_naive_instant_in_winter_and_summer() -> None:
    assert parse_instant("2030-01-15T10:00").isoformat() == "2030-01-15T09:00:00+00:00"
    assert parse_instant("2030-06-03T10:00:00").isoformat() == "2030-06-03T08:00:00+00:00"
    # Veille du passage à l'heure d'été : encore +01:00.
    assert parse_instant("2030-03-30T10:00").isoformat() == "2030-03-30T09:00:00+00:00"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2030-03-31T10:00+02:00", "2030-03-31T08:00:00+00:00"),
        ("2030-03-31T08:00Z", "2030-03-31T08:00:00+00:00"),
        ("2030-03-31T08:00:00+00:00", "2030-03-31T08:00:00+00:00"),
        ("2030-03-31T03:00-05:00", "2030-03-31T08:00:00+00:00"),
    ],
)
def test_instant_with_offset_is_converted_to_utc(value: str, expected: str) -> None:
    assert parse_instant(value).isoformat() == expected


def test_nonexistent_local_time_is_refused() -> None:
    # 02:30 n'existe pas à Paris le 31 mars 2030 (passage de 02:00 à 03:00).
    with pytest.raises(ApiError) as excinfo:
        parse_instant("2030-03-31T02:30", "query.start")
    assert error_of(excinfo) == (400, "invalid_datetime")
    assert excinfo.value.details == [{"location": "query.start", "type": "invalid_datetime"}]


def test_ambiguous_local_time_takes_first_occurrence() -> None:
    # 02:30 existe deux fois le 27 octobre 2030 : la première est en +02:00.
    assert parse_instant("2030-10-27T02:30").isoformat() == "2030-10-27T00:30:00+00:00"


@pytest.mark.parametrize(
    "value",
    [
        "",
        "2030-06-03",
        "2030-06-03 10:00",
        "2030-06-03T10",
        "2030-06-03T10:00:00.5",
        "2030-06-03T10:00\n",
        "2030-13-03T10:00",
        "2030-02-30T10:00",
        "2030-06-03T24:00",
        "2030-06-03T10:00+25:00",
        "20300603T1000",
        "demain",
        "٢٠٣٠-06-03T10:00",
        "0001-01-01T00:00",
        "9999-12-31T23:30Z",
    ],
)
def test_invalid_instants_are_refused(value: str) -> None:
    with pytest.raises(ApiError) as excinfo:
        parse_instant(value)
    assert error_of(excinfo) == (400, "invalid_datetime")


def test_conversions_and_formatting() -> None:
    moment = datetime(2030, 6, 3, 6, 0, tzinfo=UTC)
    assert format_paris(moment) == "2030-06-03T08:00:00+02:00"
    assert format_paris(datetime(2030, 1, 15, 7, 0, tzinfo=UTC)) == "2030-01-15T08:00:00+01:00"
    assert to_paris(moment).hour == 8
    assert to_utc(paris(2030, 6, 3, 8)) == moment
    assert parse_stored_utc("2030-06-03T06:00:00Z") == moment
    with pytest.raises(ValueError):
        to_utc(datetime(2030, 6, 3, 8))


# --- validate_slot ----------------------------------------------------------


def test_valid_slot_returns_utc_bounds() -> None:
    start, end = validate_slot(paris(2030, 6, 3, 10), paris(2030, 6, 3, 10, 30), NOW)
    assert start.isoformat() == "2030-06-03T08:00:00+00:00"
    assert end.isoformat() == "2030-06-03T08:30:00+00:00"


def test_last_slot_of_the_day_is_accepted() -> None:
    validate_slot(paris(2030, 6, 3, 21, 30), paris(2030, 6, 3, 22), NOW)


def test_first_slot_of_the_day_is_accepted() -> None:
    validate_slot(paris(2030, 6, 4, 8), paris(2030, 6, 4, 8, 30), NOW)


def test_slot_on_dst_day_is_accepted() -> None:
    validate_slot(
        parse_instant("2030-03-31T10:00"),
        parse_instant("2030-03-31T10:30"),
        datetime(2030, 3, 1, tzinfo=UTC),
    )


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (paris(2030, 6, 3, 10, 30), paris(2030, 6, 3, 10)),
        (paris(2030, 6, 3, 10), paris(2030, 6, 3, 10)),
    ],
)
def test_end_before_or_equal_to_start_is_invalid_interval(start: datetime, end: datetime) -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_slot(start, end, NOW)
    assert error_of(excinfo) == (400, "invalid_interval")


# Session 18 (retour 10) : une durée autre que 30 minutes n'est plus refusée
# en soi. Les trois cas d'origine sont conservés : une heure est acceptée,
# une borne hors demi-heure reste refusée (``slot_not_aligned``). Seul un
# début et une fin de jours civils de Paris différents donnent
# ``invalid_duration``.
@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (paris(2030, 6, 3, 10), paris(2030, 6, 3, 11), None),
        (paris(2030, 6, 3, 10), paris(2030, 6, 3, 10, 15), "slot_not_aligned"),
        (paris(2030, 6, 3, 10), paris(2030, 6, 3, 10, 30, 1), "slot_not_aligned"),
        (paris(2030, 6, 3, 21, 30), paris(2030, 6, 4, 8), "invalid_duration"),
    ],
)
def test_duration_other_than_thirty_minutes_follows_the_multi_slot_rule(
    start: datetime, end: datetime, expected: str | None
) -> None:
    if expected is None:
        assert validate_slot(start, end, NOW) == (to_utc(start), to_utc(end))
        return
    with pytest.raises(ApiError) as excinfo:
        validate_slot(start, end, NOW)
    assert error_of(excinfo) == (400, expected)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (paris(2030, 6, 3, 10, 15), paris(2030, 6, 3, 10, 45)),
        (paris(2030, 6, 3, 10, 0, 30), paris(2030, 6, 3, 10, 30, 30)),
    ],
)
def test_bounds_off_the_half_hour_are_slot_not_aligned(start: datetime, end: datetime) -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_slot(start, end, NOW)
    assert error_of(excinfo) == (400, "slot_not_aligned")


# Session 18 : 23:30 puis 00:00 le lendemain tombe sur deux jours civils de
# Paris ; le contrôle de jour (``invalid_duration``) précède celui des heures
# d'ouverture, dans l'ordre conservé de ``validate_slot``.
@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (paris(2030, 6, 3, 7, 30), paris(2030, 6, 3, 8), "outside_opening_hours"),
        (paris(2030, 6, 3, 22), paris(2030, 6, 3, 22, 30), "outside_opening_hours"),
        (paris(2030, 6, 3, 23, 30), paris(2030, 6, 4, 0), "invalid_duration"),
        (paris(2030, 6, 4, 0), paris(2030, 6, 4, 0, 30), "outside_opening_hours"),
    ],
)
def test_slot_outside_opening_hours_is_refused(
    start: datetime, end: datetime, expected: str
) -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_slot(start, end, NOW)
    assert error_of(excinfo) == (400, expected)


def test_opening_hours_follow_paris_time_not_utc() -> None:
    # 07:00 UTC en juin = 09:00 à Paris : ouvert. 07:00 UTC en janvier = 08:00 à Paris.
    winter_now = datetime(2030, 1, 1, tzinfo=UTC)
    validate_slot(
        datetime(2030, 1, 15, 7, 0, tzinfo=UTC),
        datetime(2030, 1, 15, 7, 30, tzinfo=UTC),
        winter_now,
    )
    # 06:30 UTC en janvier = 07:30 à Paris : fermé.
    with pytest.raises(ApiError) as excinfo:
        validate_slot(
            datetime(2030, 1, 15, 6, 30, tzinfo=UTC),
            datetime(2030, 1, 15, 7, 0, tzinfo=UTC),
            winter_now,
        )
    assert error_of(excinfo) == (400, "outside_opening_hours")


def test_slot_started_before_injected_now_is_in_past() -> None:
    # NOW = 09:00 à Paris : le créneau 08:30–09:00 est passé.
    with pytest.raises(ApiError) as excinfo:
        validate_slot(paris(2030, 6, 3, 8, 30), paris(2030, 6, 3, 9), NOW)
    assert error_of(excinfo) == (400, "slot_in_past")


def test_slot_starting_exactly_now_is_accepted() -> None:
    validate_slot(paris(2030, 6, 3, 9), paris(2030, 6, 3, 9, 30), NOW)


def test_past_is_judged_by_the_injected_clock_only() -> None:
    # Créneau de 2020 : passé avec une horloge en 2030, accepté avec une
    # horloge en 2019, quelle que soit l'heure réelle d'exécution.
    start, end = paris(2020, 6, 3, 10), paris(2020, 6, 3, 10, 30)
    with pytest.raises(ApiError) as excinfo:
        validate_slot(start, end, NOW)
    assert error_of(excinfo) == (400, "slot_in_past")
    validate_slot(start, end, datetime(2019, 1, 1, tzinfo=UTC))


def test_slot_accepts_any_offset_and_rejects_naive_datetimes() -> None:
    plus_five = timezone(timedelta(hours=5))
    validate_slot(
        datetime(2030, 6, 3, 13, 0, tzinfo=plus_five),
        datetime(2030, 6, 3, 13, 30, tzinfo=plus_five),
        NOW,
    )
    with pytest.raises(ValueError):
        validate_slot(datetime(2030, 6, 3, 10), datetime(2030, 6, 3, 10, 30), NOW)


def test_error_codes_are_distinct() -> None:
    cases: list[tuple[datetime, datetime]] = [
        (paris(2030, 6, 3, 10, 30), paris(2030, 6, 3, 10)),
        # Session 18 : jours civils différents (une heure le même jour est
        # désormais acceptée, voir ci-dessous).
        (paris(2030, 6, 3, 21, 30), paris(2030, 6, 4, 8)),
        (paris(2030, 6, 3, 10, 15), paris(2030, 6, 3, 10, 45)),
        (paris(2030, 6, 3, 22), paris(2030, 6, 3, 22, 30)),
        (paris(2030, 6, 3, 8), paris(2030, 6, 3, 8, 30)),
    ]
    codes = []
    for start, end in cases:
        with pytest.raises(ApiError) as excinfo:
            validate_slot(start, end, NOW)
        assert excinfo.value.status_code == 400
        assert excinfo.value.message
        codes.append(excinfo.value.code)
    assert codes == [
        "invalid_interval",
        "invalid_duration",
        "slot_not_aligned",
        "outside_opening_hours",
        "slot_in_past",
    ]
    # L'ancien cas 10:00–11:00 est accepté par la nouvelle règle.
    validate_slot(paris(2030, 6, 3, 10), paris(2030, 6, 3, 11), NOW)


# --- validate_period --------------------------------------------------------


def test_valid_period_returns_utc_bounds() -> None:
    start, end = validate_period(paris(2030, 6, 3, 8), paris(2030, 6, 3, 22))
    assert start == datetime(2030, 6, 3, 6, tzinfo=UTC)
    assert end == datetime(2030, 6, 3, 20, tzinfo=UTC)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (paris(2030, 6, 3, 12), paris(2030, 6, 3, 10)),
        (paris(2030, 6, 3, 12), paris(2030, 6, 3, 12)),
    ],
)
def test_inverted_or_empty_period_is_invalid_interval(start: datetime, end: datetime) -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_period(start, end)
    assert error_of(excinfo) == (400, "invalid_interval")


def test_period_of_exactly_31_days_is_accepted() -> None:
    validate_period(paris(2030, 6, 1, 0), paris(2030, 7, 2, 0))


def test_period_longer_than_31_days_is_refused() -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_period(paris(2030, 6, 1, 0), paris(2030, 7, 2, 0, 0, 1))
    assert error_of(excinfo) == (400, "period_too_long")


# --- Horloge injectée -------------------------------------------------------


def _clock_app(application: FastAPI) -> FastAPI:
    @application.get("/test/now")
    def read_now(now: datetime = Depends(get_now)) -> dict[str, Any]:
        return {"now": now.isoformat()}

    return application


def test_get_now_reads_the_injected_application_clock(db_path: Any) -> None:
    from app.main import create_app

    application = _clock_app(create_app(clock=lambda: FIXED_NOW))
    with TestClient(application) as test_client:
        assert test_client.get("/test/now").json() == {"now": FIXED_NOW.isoformat()}


def test_get_now_converts_the_clock_to_utc(db_path: Any) -> None:
    from app.main import create_app

    application = _clock_app(create_app(clock=lambda: paris(2030, 6, 3, 9)))
    with TestClient(application) as test_client:
        assert test_client.get("/test/now").json() == {"now": "2030-06-03T07:00:00+00:00"}


def test_get_now_can_be_overridden(db_path: Any) -> None:
    from app.main import create_app

    application = _clock_app(create_app())
    application.dependency_overrides[get_now] = lambda: NOW
    with TestClient(application) as test_client:
        assert test_client.get("/test/now").json() == {"now": NOW.isoformat()}
