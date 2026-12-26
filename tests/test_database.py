"""Connexion, schéma, intégrité et migrations de ``app.db``."""

from __future__ import annotations

import shutil
import sqlite3
import threading
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from app import db as app_db
from app.db import (
    MIGRATIONS_DIR,
    DatabaseRefusedError,
    MigrationError,
    apply_migrations,
    connect,
    discover_migrations,
    format_utc,
    get_user_version,
    init_db,
    transaction,
)

EXPECTED_TABLES = {"user", "user_session", "resource", "booking", "booking_resource"}
NOW = "2030-01-15T09:00:00Z"


def table_names(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    )
    return {row[0] for row in rows}


def columns(connection: sqlite3.Connection, table: str) -> list[str]:
    return [row["name"] for row in connection.execute(f"PRAGMA table_info({table})")]


def counts(connection: sqlite3.Connection) -> dict[str, int]:
    return {
        table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in sorted(EXPECTED_TABLES)
    }


def user_id(connection: sqlite3.Connection, login: str) -> int:
    return connection.execute("SELECT id FROM user WHERE login = ?", (login,)).fetchone()[0]


def resource_id(connection: sqlite3.Connection, name: str) -> int:
    return connection.execute("SELECT id FROM resource WHERE name = ?", (name,)).fetchone()[0]


def add_booking(
    connection: sqlite3.Connection,
    start: str,
    end: str,
    resource_ids: list[int],
    status: str = "confirmee",
    login: str = "membre1",
) -> int:
    uid = user_id(connection, login)
    cancelled = (NOW, uid) if status == "annulee" else (None, None)
    with transaction(connection):
        cursor = connection.execute(
            "INSERT INTO booking (user_id, start_utc, end_utc, status, note, created_at, "
            "updated_at, cancelled_at, cancelled_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid, start, end, status, None, NOW, NOW, *cancelled),
        )
        booking_id = cursor.lastrowid
        connection.executemany(
            "INSERT INTO booking_resource (booking_id, resource_id) VALUES (?, ?)",
            [(booking_id, rid) for rid in resource_ids],
        )
    return booking_id


# --- Création au démarrage (critère 1) --------------------------------------


def test_init_on_missing_file_creates_tables_and_sets_version(
    tmp_path: Path, fixed_clock
) -> None:
    path = tmp_path / "sous-dossier" / "absent" / "atelier.db"
    assert not path.exists()

    applied = init_db(path, clock=fixed_clock)

    assert applied == [1]
    assert path.is_file()
    connection = connect(path)
    try:
        assert table_names(connection) == EXPECTED_TABLES
        assert get_user_version(connection) == 1
    finally:
        connection.close()


def test_schema_has_planned_columns(db: sqlite3.Connection) -> None:
    assert columns(db, "user") == [
        "id", "login", "display_name", "role", "password_hash", "created_at",
    ]
    assert columns(db, "user_session") == [
        "id", "user_id", "token_hash", "csrf_token", "created_at", "last_seen_at",
    ]
    assert columns(db, "resource") == [
        "id", "type", "name", "description", "capacity", "usage_info", "status",
        "created_at", "archived_at",
    ]
    assert columns(db, "booking") == [
        "id", "user_id", "start_utc", "end_utc", "status", "note", "created_at",
        "updated_at", "cancelled_at", "cancelled_by",
    ]
    assert columns(db, "booking_resource") == ["booking_id", "resource_id"]
    pk = [row["name"] for row in db.execute("PRAGMA table_info(booking_resource)") if row["pk"]]
    assert pk == ["booking_id", "resource_id"]


def test_foreign_keys_are_restrict(db: sqlite3.Connection) -> None:
    for table in ("user_session", "booking", "booking_resource"):
        rows = db.execute(f"PRAGMA foreign_key_list({table})").fetchall()
        assert rows, table
        assert {row["on_delete"] for row in rows} == {"RESTRICT"}, table


def test_startup_creates_database_file(db_path: Path) -> None:
    from fastapi.testclient import TestClient

    from app.main import create_app

    assert not db_path.exists()
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.app.state.db_path == db_path
    connection = connect(db_path)
    try:
        assert table_names(connection) == EXPECTED_TABLES
        assert get_user_version(connection) == 1
    finally:
        connection.close()


# --- Connexion (critère 4) ---------------------------------------------------


def test_every_connection_enables_foreign_keys(initialized_db: Path) -> None:
    connections = [connect(initialized_db) for _ in range(3)]
    try:
        for connection in connections:
            assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        for connection in connections:
            connection.close()


def test_connection_has_busy_timeout(db: sqlite3.Connection) -> None:
    assert db.execute("PRAGMA busy_timeout").fetchone()[0] == 5000


def test_connect_creates_parent_directory(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b" / "base.db"

    connect(path).close()

    assert path.parent.is_dir()


def test_init_db_connections_enable_foreign_keys(
    db_path: Path, fixed_clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[int] = []
    real_connect = app_db.connect

    def spy(path):
        connection = real_connect(path)
        seen.append(connection.execute("PRAGMA foreign_keys").fetchone()[0])
        return connection

    monkeypatch.setattr(app_db, "connect", spy)
    init_db(db_path, clock=fixed_clock)

    assert seen == [1]


def test_deleting_referenced_user_raises(db: sqlite3.Connection) -> None:
    salle = resource_id(db, "Salle Démo Azur")
    add_booking(db, "2030-01-20T09:00:00Z", "2030-01-20T09:30:00Z", [salle])

    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM user WHERE login = ?", ("membre1",))


def test_deleting_user_with_session_raises(db: sqlite3.Connection) -> None:
    uid = user_id(db, "membre2")
    db.execute(
        "INSERT INTO user_session (user_id, token_hash, csrf_token, created_at, last_seen_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (uid, "empreinte-fictive", "csrf-fictif", NOW, NOW),
    )

    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM user WHERE id = ?", (uid,))


def test_deleting_canceller_raises(db: sqlite3.Connection) -> None:
    salle = resource_id(db, "Salle Démo Azur")
    booking = add_booking(db, "2030-01-20T09:00:00Z", "2030-01-20T09:30:00Z", [salle])
    admin = user_id(db, "admin")
    db.execute(
        "UPDATE booking SET status = 'annulee', cancelled_at = ?, cancelled_by = ? WHERE id = ?",
        (NOW, admin, booking),
    )

    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM user WHERE id = ?", (admin,))


def test_deleting_referenced_resource_raises(db: sqlite3.Connection) -> None:
    perceuse = resource_id(db, "Perceuse Démo n° 1")
    add_booking(db, "2030-01-20T09:00:00Z", "2030-01-20T09:30:00Z", [perceuse])

    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM resource WHERE id = ?", (perceuse,))


def test_deleting_referenced_booking_raises(db: sqlite3.Connection) -> None:
    salle = resource_id(db, "Salle Démo Azur")
    booking = add_booking(db, "2030-01-20T09:00:00Z", "2030-01-20T09:30:00Z", [salle])

    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM booking WHERE id = ?", (booking,))
    assert counts(db)["booking"] == 1
    assert counts(db)["booking_resource"] == 1


def test_link_to_unknown_resource_raises(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        add_booking(db, "2030-01-20T09:00:00Z", "2030-01-20T09:30:00Z", [9999])
    # La transaction entière est annulée : pas de réservation orpheline.
    assert counts(db)["booking"] == 0


# --- Contraintes ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2030-01-20T10:00:00Z", "2030-01-20T10:00:00Z"),
        ("2030-01-20T10:30:00Z", "2030-01-20T10:00:00Z"),
        ("2030-01-20 10:00:00", "2030-01-20 10:30:00"),
        ("2030-01-20T10:00:00+01:00", "2030-01-20T10:30:00+01:00"),
    ],
)
def test_booking_bounds_constraints(db: sqlite3.Connection, start: str, end: str) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        add_booking(db, start, end, [resource_id(db, "Salle Démo Azur")])


@pytest.mark.parametrize(
    ("sql", "params"),
    [
        (
            "INSERT INTO user (login, display_name, role, password_hash, created_at) "
            "VALUES ('x', 'X', 'invite', 'h', ?)",
            (NOW,),
        ),
        (
            "INSERT INTO user (login, display_name, role, password_hash, created_at) "
            "VALUES ('membre1', 'Doublon', 'membre', 'h', ?)",
            (NOW,),
        ),
        (
            "INSERT INTO resource (type, name, description, status, created_at) "
            "VALUES ('vehicule', 'V', 'D', 'active', ?)",
            (NOW,),
        ),
        (
            "INSERT INTO resource (type, name, description, status, created_at) "
            "VALUES ('salle', 'S', 'D', 'archivee', ?)",
            (NOW,),
        ),
        (
            "INSERT INTO resource (type, name, description, capacity, status, created_at) "
            "VALUES ('salle', 'S', 'D', 0, 'active', ?)",
            (NOW,),
        ),
    ],
)
def test_check_and_unique_constraints(db: sqlite3.Connection, sql: str, params: tuple) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(sql, params)


def test_cancelled_booking_requires_cancellation_fields(db: sqlite3.Connection) -> None:
    uid = user_id(db, "membre1")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO booking (user_id, start_utc, end_utc, status, created_at, updated_at) "
            "VALUES (?, '2030-01-20T09:00:00Z', '2030-01-20T09:30:00Z', 'annulee', ?, ?)",
            (uid, NOW, NOW),
        )


# --- Déclencheur anti-chevauchement (critère 5) -----------------------------


def test_trigger_refuses_overlap_on_same_resource(db: sqlite3.Connection) -> None:
    salle = resource_id(db, "Salle Démo Azur")
    add_booking(db, "2030-01-20T09:30:00Z", "2030-01-20T10:00:00Z", [salle])

    with pytest.raises(sqlite3.IntegrityError, match="booking_overlap"):
        add_booking(db, "2030-01-20T09:30:00Z", "2030-01-20T10:00:00Z", [salle], login="membre2")
    with pytest.raises(sqlite3.IntegrityError, match="booking_overlap"):
        add_booking(db, "2030-01-20T09:00:00Z", "2030-01-20T11:00:00Z", [salle])

    assert counts(db)["booking"] == 1
    assert counts(db)["booking_resource"] == 1


def test_trigger_accepts_adjacent_intervals(db: sqlite3.Connection) -> None:
    salle = resource_id(db, "Salle Démo Azur")
    add_booking(db, "2030-01-20T09:30:00Z", "2030-01-20T10:00:00Z", [salle])

    add_booking(db, "2030-01-20T10:00:00Z", "2030-01-20T10:30:00Z", [salle])
    add_booking(db, "2030-01-20T09:00:00Z", "2030-01-20T09:30:00Z", [salle])

    assert counts(db)["booking_resource"] == 3


def test_trigger_ignores_cancelled_bookings(db: sqlite3.Connection) -> None:
    salle = resource_id(db, "Salle Démo Azur")
    add_booking(db, "2030-01-20T09:30:00Z", "2030-01-20T10:00:00Z", [salle], status="annulee")

    add_booking(db, "2030-01-20T09:30:00Z", "2030-01-20T10:00:00Z", [salle])
    # Une réservation annulée peut aussi être liée sur un créneau occupé.
    add_booking(db, "2030-01-20T09:30:00Z", "2030-01-20T10:00:00Z", [salle], status="annulee")

    assert counts(db)["booking_resource"] == 3


def test_trigger_is_per_resource(db: sqlite3.Connection) -> None:
    azur = resource_id(db, "Salle Démo Azur")
    bruyere = resource_id(db, "Salle Démo Bruyère")
    add_booking(db, "2030-01-20T09:30:00Z", "2030-01-20T10:00:00Z", [azur])

    add_booking(db, "2030-01-20T09:30:00Z", "2030-01-20T10:00:00Z", [bruyere])

    assert counts(db)["booking"] == 2


def test_trigger_rolls_back_whole_multi_resource_booking(db: sqlite3.Connection) -> None:
    azur = resource_id(db, "Salle Démo Azur")
    perceuse = resource_id(db, "Perceuse Démo n° 1")
    add_booking(db, "2030-01-20T09:30:00Z", "2030-01-20T10:00:00Z", [perceuse])

    with pytest.raises(sqlite3.IntegrityError, match="booking_overlap"):
        add_booking(db, "2030-01-20T09:30:00Z", "2030-01-20T10:00:00Z", [azur, perceuse])

    assert counts(db)["booking"] == 1
    assert counts(db)["booking_resource"] == 1


# --- Transactions -------------------------------------------------------------


def test_transaction_commits_and_rolls_back(db: sqlite3.Connection) -> None:
    with transaction(db):
        db.execute("UPDATE resource SET name = 'Renommée' WHERE id = 1")
    assert db.execute("SELECT name FROM resource WHERE id = 1").fetchone()[0] == "Renommée"

    with pytest.raises(RuntimeError):
        with transaction(db):
            db.execute("UPDATE resource SET name = 'Perdue' WHERE id = 1")
            raise RuntimeError("échec simulé")
    assert db.execute("SELECT name FROM resource WHERE id = 1").fetchone()[0] == "Renommée"
    assert not db.in_transaction


def test_format_utc() -> None:
    paris_winter = timezone(timedelta(hours=1))
    assert format_utc(datetime(2030, 1, 20, 10, 30, tzinfo=paris_winter)) == "2030-01-20T09:30:00Z"
    assert format_utc(datetime(2030, 1, 20, 9, 30, 15, 999, tzinfo=UTC)) == "2030-01-20T09:30:15Z"
    with pytest.raises(ValueError):
        format_utc(datetime(2030, 1, 20, 9, 30))


# --- Migrations (critère 7) ---------------------------------------------------


def copy_migrations(tmp_path: Path) -> Path:
    directory = tmp_path / "migrations"
    directory.mkdir()
    shutil.copy(MIGRATIONS_DIR / "0001_schema_initial.sql", directory)
    return directory


def test_shipped_migrations_are_discovered() -> None:
    migrations = discover_migrations()

    assert [m.version for m in migrations] == [1]
    assert migrations[0].path.name == "0001_schema_initial.sql"


def test_failing_migration_leaves_version_and_data_unchanged(
    initialized_db: Path, tmp_path: Path, fixed_clock
) -> None:
    directory = copy_migrations(tmp_path)
    (directory / "0002_migration_fictive_en_echec.sql").write_text(
        "CREATE TABLE table_fictive (id INTEGER PRIMARY KEY);\n"
        "INSERT INTO table_fictive (id) VALUES (1);\n"
        "UPDATE resource SET name = 'modifiée par la migration';\n"
        "DELETE FROM user_session;\n"
        "INSERT INTO table_inexistante VALUES (1);\n",
        encoding="utf-8",
    )
    connection = connect(initialized_db)
    try:
        salle = resource_id(connection, "Salle Démo Azur")
        add_booking(connection, "2030-01-20T09:00:00Z", "2030-01-20T09:30:00Z", [salle])
        before_counts = counts(connection)
        before_names = [r[0] for r in connection.execute("SELECT name FROM resource ORDER BY id")]

        with pytest.raises(sqlite3.OperationalError):
            apply_migrations(connection, directory, fixed_clock)

        assert not connection.in_transaction
        assert get_user_version(connection) == 1
        assert counts(connection) == before_counts
        assert [
            r[0] for r in connection.execute("SELECT name FROM resource ORDER BY id")
        ] == before_names
        assert "table_fictive" not in table_names(connection)
    finally:
        connection.close()

    # Un nouveau démarrage retente la migration et échoue de la même façon,
    # toujours sans rien modifier.
    with pytest.raises(sqlite3.OperationalError):
        init_db(initialized_db, directory, fixed_clock)
    connection = connect(initialized_db)
    try:
        assert get_user_version(connection) == 1
        assert counts(connection) == before_counts
    finally:
        connection.close()


def test_failing_initial_migration_leaves_new_database_empty(
    tmp_path: Path, fixed_clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_seed(connection: sqlite3.Connection, created_at: str) -> None:
        raise RuntimeError("échec simulé pendant l'insertion des données")

    monkeypatch.setitem(app_db._POST_MIGRATION, 1, failing_seed)
    path = tmp_path / "neuve.db"

    with pytest.raises(RuntimeError):
        init_db(path, clock=fixed_clock)

    connection = connect(path)
    try:
        assert get_user_version(connection) == 0
        assert table_names(connection) == set()
    finally:
        connection.close()


def test_next_migration_applies_in_order(
    initialized_db: Path, tmp_path: Path, fixed_clock
) -> None:
    directory = copy_migrations(tmp_path)
    (directory / "0002_colonne_fictive.sql").write_text(
        "ALTER TABLE resource ADD COLUMN couleur TEXT;\n", encoding="utf-8"
    )

    assert init_db(initialized_db, directory, fixed_clock) == [2]
    assert init_db(initialized_db, directory, fixed_clock) == []

    connection = connect(initialized_db)
    try:
        assert get_user_version(connection) == 2
        assert "couleur" in columns(connection, "resource")
        assert counts(connection)["user"] == 3
    finally:
        connection.close()


def test_migration_must_not_commit(initialized_db: Path, tmp_path: Path, fixed_clock) -> None:
    directory = copy_migrations(tmp_path)
    (directory / "0002_avec_commit.sql").write_text(
        "CREATE TABLE table_fictive (id INTEGER);\nCOMMIT;\n", encoding="utf-8"
    )

    with pytest.raises(MigrationError):
        init_db(initialized_db, directory, fixed_clock)

    connection = connect(initialized_db)
    try:
        assert get_user_version(connection) == 1
    finally:
        connection.close()


def test_database_newer_than_code_is_refused(initialized_db: Path, fixed_clock) -> None:
    connection = connect(initialized_db)
    try:
        connection.execute("PRAGMA user_version = 7")
    finally:
        connection.close()

    with pytest.raises(DatabaseRefusedError) as info:
        init_db(initialized_db, clock=fixed_clock)
    assert info.value.reason == "newer_version"

    connection = connect(initialized_db)
    try:
        assert get_user_version(connection) == 7
        assert counts(connection)["user"] == 3
    finally:
        connection.close()


def test_existing_foreign_database_is_not_reset(tmp_path: Path, fixed_clock) -> None:
    path = tmp_path / "etrangere.db"
    raw = sqlite3.connect(path)
    raw.execute("CREATE TABLE user (id INTEGER PRIMARY KEY, nom TEXT)")
    raw.execute("INSERT INTO user (nom) VALUES ('donnée existante fictive')")
    raw.commit()
    raw.close()

    with pytest.raises(DatabaseRefusedError) as info:
        init_db(path, clock=fixed_clock)
    assert info.value.reason == "foreign_schema"

    raw = sqlite3.connect(path)
    try:
        assert raw.execute("SELECT nom FROM user").fetchall() == [("donnée existante fictive",)]
        assert raw.execute("PRAGMA user_version").fetchone()[0] == 0
    finally:
        raw.close()


@pytest.mark.parametrize(
    "names",
    [
        ["0001_a.sql", "0003_c.sql"],
        ["0002_b.sql"],
        ["0001_a.sql", "1_mal_nomme.sql"],
        ["0001_A_Majuscule.sql"],
    ],
)
def test_inconsistent_migration_files_are_refused(tmp_path: Path, names: list[str]) -> None:
    for name in names:
        (tmp_path / name).write_text("SELECT 1;", encoding="utf-8")

    with pytest.raises(MigrationError):
        discover_migrations(tmp_path)


def test_concurrent_initialisations_apply_migration_once(db_path: Path, fixed_clock) -> None:
    errors: list[BaseException] = []
    results: list[list[int]] = []
    barrier = threading.Barrier(4)

    def run() -> None:
        try:
            barrier.wait()
            results.append(init_db(db_path, clock=fixed_clock))
        except BaseException as exc:  # pragma: no cover - remonté plus bas
            errors.append(exc)

    threads = [threading.Thread(target=run) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert sorted(results) == [[], [], [], [1]]
    connection = connect(db_path)
    try:
        assert counts(connection)["user"] == 3
        assert counts(connection)["resource"] == 6
    finally:
        connection.close()
