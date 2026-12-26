"""Contrôle de la base au démarrage (session 14, retours 2, 3 et 8).

Une base neuve ou une base de l'application est acceptée ; tout autre
fichier est refusé par ``init_db`` avec ``DatabaseRefusedError``, sans
aucune écriture, et ``python -m uvicorn app.main:app`` s'arrête avec un
code non nul et un message en français, sans trace Python.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db as app_db
from app.config import DB_PATH_ENV, REPO_ROOT
from app.db import connect, discover_migrations, get_user_version, init_db, transaction

EXPECTED_TABLES = {"user", "user_session", "resource", "booking", "booking_resource"}
NOW = "2030-01-15T09:00:00Z"
STARTUP_TIMEOUT_SECONDS = 20
LATEST_VERSION = discover_migrations()[-1].version


# --- Outils --------------------------------------------------------------------


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(directory: Path) -> dict[str, str | None]:
    """Contenu d'un dossier, récursif : chemin relatif -> empreinte (``None`` pour un dossier)."""
    return {
        str(path.relative_to(directory)): (sha256(path) if path.is_file() else None)
        for path in sorted(directory.rglob("*"))
    }


def make_foreign_notes_db(path: Path) -> None:
    """Base SQLite d'une autre application : table ``notes``, ``user_version`` 0."""
    raw = sqlite3.connect(path)
    try:
        raw.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, texte TEXT NOT NULL)")
        raw.execute("INSERT INTO notes (texte) VALUES ('note fictive de démonstration')")
        raw.commit()
    finally:
        raw.close()


def make_text_file(path: Path) -> None:
    path.write_text("Ceci est un fichier texte fictif, pas une base.\n", encoding="utf-8")


def make_empty_sqlite_db(path: Path) -> None:
    """Base SQLite non vide sur disque mais sans aucun objet de schéma."""
    raw = sqlite3.connect(path)
    try:
        raw.execute("CREATE TABLE temporaire (x)")
        raw.execute("DROP TABLE temporaire")
        raw.commit()
    finally:
        raw.close()
    assert path.stat().st_size > 0


def table_names(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    )
    return {row[0] for row in rows}


def all_counts(connection: sqlite3.Connection) -> dict[str, int]:
    return {
        table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in sorted(EXPECTED_TABLES)
    }


def assert_refused_unchanged(path: Path, reason: str, fixed_clock) -> str:
    """Vérifie que ``init_db`` refuse ``path`` sans rien écrire ; renvoie le message."""
    parent_before = snapshot(path.parent)

    with pytest.raises(app_db.DatabaseRefusedError) as info:
        init_db(path, clock=fixed_clock)

    assert info.value.reason == reason
    assert snapshot(path.parent) == parent_before
    return str(info.value)


# --- init_db : refus (critères 1 et 4) ----------------------------------------


def test_foreign_notes_database_is_refused_without_write(tmp_path: Path, fixed_clock) -> None:
    """Retours 2 et 8 : une table ``notes`` et ``user_version`` 0 sont refusées."""
    path = tmp_path / "etrangere.db"
    make_foreign_notes_db(path)
    before = sha256(path)

    message = assert_refused_unchanged(path, "foreign_schema", fixed_clock)

    assert sha256(path) == before
    assert "autre application" in message
    raw = sqlite3.connect(path)
    try:
        assert raw.execute("SELECT texte FROM notes").fetchall() == [
            ("note fictive de démonstration",)
        ]
        assert raw.execute("PRAGMA user_version").fetchone()[0] == 0
        assert table_names(raw) == {"notes"}
    finally:
        raw.close()


def test_database_refused_error_is_defined_in_app_db() -> None:
    assert app_db.DatabaseRefusedError.__module__ == "app.db"
    assert issubclass(app_db.DatabaseRefusedError, Exception)


def test_version_zero_with_only_a_view_is_refused(tmp_path: Path, fixed_clock) -> None:
    path = tmp_path / "vue.db"
    raw = sqlite3.connect(path)
    raw.execute("CREATE VIEW constante AS SELECT 1 AS un")
    raw.commit()
    raw.close()

    assert_refused_unchanged(path, "foreign_schema", fixed_clock)


def test_database_newer_than_code_is_refused_without_write(
    initialized_db: Path, fixed_clock
) -> None:
    raw = sqlite3.connect(initialized_db)
    raw.execute(f"PRAGMA user_version = {LATEST_VERSION + 1}")
    raw.close()
    before = sha256(initialized_db)

    message = assert_refused_unchanged(initialized_db, "newer_version", fixed_clock)

    assert sha256(initialized_db) == before
    assert f"version {LATEST_VERSION + 1}" in message


@pytest.mark.parametrize("missing", sorted(EXPECTED_TABLES))
def test_application_version_with_missing_table_is_refused(
    tmp_path: Path, fixed_clock, missing: str
) -> None:
    path = tmp_path / "incomplete.db"
    raw = sqlite3.connect(path)
    for table in sorted(EXPECTED_TABLES - {missing}):
        raw.execute(f'CREATE TABLE "{table}" (id INTEGER PRIMARY KEY)')
    raw.execute("PRAGMA user_version = 1")
    raw.commit()
    raw.close()
    before = sha256(path)

    message = assert_refused_unchanged(path, "missing_tables", fixed_clock)

    assert sha256(path) == before
    assert missing in message


def test_negative_version_is_refused(tmp_path: Path, fixed_clock) -> None:
    path = tmp_path / "negative.db"
    raw = sqlite3.connect(path)
    raw.execute("PRAGMA user_version = -3")
    raw.close()

    assert_refused_unchanged(path, "invalid_version", fixed_clock)


def test_refusal_messages_are_distinct(tmp_path: Path, fixed_clock) -> None:
    """Critère 4 : version trop récente, table manquante, objet en version 0."""
    newer = tmp_path / "recente.db"
    init_db(newer, clock=fixed_clock)
    raw = sqlite3.connect(newer)
    raw.execute(f"PRAGMA user_version = {LATEST_VERSION + 1}")
    raw.close()

    missing = tmp_path / "manquante.db"
    raw = sqlite3.connect(missing)
    raw.execute("CREATE TABLE user (id INTEGER PRIMARY KEY)")
    raw.execute("PRAGMA user_version = 1")
    raw.commit()
    raw.close()

    foreign = tmp_path / "etrangere.db"
    make_foreign_notes_db(foreign)

    messages = []
    for path in (newer, missing, foreign):
        with pytest.raises(app_db.DatabaseRefusedError) as info:
            init_db(path, clock=fixed_clock)
        messages.append(str(info.value))

    assert len(set(messages)) == 3
    for message in messages:
        assert "Traceback" not in message
        assert "n'a pas été modifié" in message


def test_text_file_is_refused_without_write(tmp_path: Path, fixed_clock) -> None:
    path = tmp_path / "notes.txt"
    make_text_file(path)
    before = sha256(path)

    message = assert_refused_unchanged(path, "not_sqlite", fixed_clock)

    assert sha256(path) == before
    assert "pas une base SQLite" in message


def test_directory_is_refused_without_write(tmp_path: Path, fixed_clock) -> None:
    path = tmp_path / "dossier"
    path.mkdir()
    (path / "contenu.txt").write_text("contenu fictif\n", encoding="utf-8")
    inside = snapshot(path)

    message = assert_refused_unchanged(path, "directory", fixed_clock)

    assert snapshot(path) == inside
    assert "dossier" in message


def test_wal_database_with_pending_changes_is_refused(tmp_path: Path, fixed_clock) -> None:
    path = tmp_path / "wal.db"
    holder = sqlite3.connect(path)
    try:
        holder.execute("PRAGMA journal_mode = wal")
        holder.execute("PRAGMA wal_autocheckpoint = 0")
        holder.execute("CREATE TABLE notes (texte TEXT)")
        holder.execute("INSERT INTO notes VALUES ('note fictive')")
        holder.commit()
        assert Path(f"{path}-wal").stat().st_size > 0

        assert_refused_unchanged(path, "pending_wal", fixed_clock)
    finally:
        holder.close()


def test_foreign_wal_database_is_inspected_without_creating_files(
    tmp_path: Path, fixed_clock
) -> None:
    path = tmp_path / "wal.db"
    raw = sqlite3.connect(path)
    raw.execute("PRAGMA journal_mode = wal")
    raw.execute("CREATE TABLE notes (texte TEXT)")
    raw.commit()
    raw.close()
    # La fermeture de la dernière connexion a reporté puis supprimé le -wal.
    assert sorted(p.name for p in tmp_path.iterdir()) == ["wal.db"]

    assert_refused_unchanged(path, "foreign_schema", fixed_clock)


# --- init_db : bases acceptées (critère 5) ------------------------------------


def assert_new_database_initialized(path: Path) -> None:
    connection = connect(path)
    try:
        assert table_names(connection) == EXPECTED_TABLES
        assert get_user_version(connection) == LATEST_VERSION
        logins = {row[0] for row in connection.execute("SELECT login FROM user")}
        assert logins == {"membre1", "membre2", "admin"}
    finally:
        connection.close()


@pytest.mark.parametrize("kind", ["absent", "zero_byte", "empty_sqlite"])
def test_new_databases_are_accepted_and_start(db_path: Path, kind: str) -> None:
    from app.main import create_app

    if kind == "zero_byte":
        db_path.write_bytes(b"")
    elif kind == "empty_sqlite":
        make_empty_sqlite_db(db_path)

    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200

    assert_new_database_initialized(db_path)


def test_existing_application_database_keeps_every_row(initialized_db: Path) -> None:
    from app.main import create_app

    connection = connect(initialized_db)
    try:
        uid = connection.execute("SELECT id FROM user WHERE login = 'membre1'").fetchone()[0]
        rid = connection.execute("SELECT id FROM resource ORDER BY id LIMIT 1").fetchone()[0]
        with transaction(connection):
            connection.execute(
                "INSERT INTO user_session (user_id, token_hash, csrf_token, created_at, "
                "last_seen_at) VALUES (?, 'empreinte-fictive', 'csrf-fictif', ?, ?)",
                (uid, NOW, NOW),
            )
            cursor = connection.execute(
                "INSERT INTO booking (user_id, start_utc, end_utc, status, note, created_at, "
                "updated_at) VALUES (?, '2030-01-20T09:00:00Z', '2030-01-20T09:30:00Z', "
                "'confirmee', 'note fictive', ?, ?)",
                (uid, NOW, NOW),
            )
            connection.execute(
                "INSERT INTO booking_resource (booking_id, resource_id) VALUES (?, ?)",
                (cursor.lastrowid, rid),
            )
        before = all_counts(connection)
    finally:
        connection.close()
    assert before["booking"] == 1

    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200

    connection = connect(initialized_db)
    try:
        assert all_counts(connection) == before
        assert get_user_version(connection) == LATEST_VERSION
    finally:
        connection.close()


def test_application_database_with_hot_journal_is_accepted(
    tmp_path: Path, fixed_clock
) -> None:
    """Base de l'application laissée avec un journal « chaud » (arrêt brutal).

    L'inspection en lecture seule ne peut pas rejouer le journal ; la base
    reste acceptée et SQLite rétablit l'état validé à l'ouverture en écriture.
    """
    source = tmp_path / "source.db"
    init_db(source, clock=fixed_clock)
    raw = sqlite3.connect(source, isolation_level=None)
    raw.execute("PRAGMA cache_size = 1")
    raw.execute("BEGIN IMMEDIATE")
    for index in range(300):
        raw.execute(
            "INSERT INTO resource (type, name, description, status, created_at) "
            "VALUES ('equipement', ?, ?, 'active', ?)",
            (f"Outil fictif {index}", "x" * 400, NOW),
        )
    crashed = tmp_path / "crash" / "atelier.db"
    crashed.parent.mkdir()
    shutil.copy(source, crashed)
    shutil.copy(f"{source}-journal", f"{crashed}-journal")
    raw.execute("ROLLBACK")
    raw.close()
    # Le journal est bien « chaud » : une lecture seule simple échoue.
    probe = sqlite3.connect(f"{crashed.resolve().as_uri()}?mode=ro", uri=True)
    try:
        with pytest.raises(sqlite3.OperationalError) as info:
            probe.execute("SELECT COUNT(*) FROM resource").fetchone()
        assert info.value.sqlite_errorname == "SQLITE_READONLY_ROLLBACK"
    finally:
        probe.close()

    assert init_db(crashed, clock=fixed_clock) == []
    assert not Path(f"{crashed}-journal").exists()

    connection = connect(crashed)
    try:
        assert connection.execute("SELECT COUNT(*) FROM resource").fetchone()[0] == 6
    finally:
        connection.close()


def test_startup_refusal_raises_in_test_client(db_path: Path) -> None:
    from app.main import create_app

    make_foreign_notes_db(db_path)
    before = sha256(db_path)

    with pytest.raises(app_db.DatabaseRefusedError):
        with TestClient(create_app()):
            pass

    assert sha256(db_path) == before


# --- uvicorn réel (critères 2 et 3) -------------------------------------------


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def uvicorn_command(port: int) -> list[str]:
    return [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]


REFUSED_CASES = {
    "text_file": "n'est pas une base SQLite",
    "directory": "dossier",
    "foreign_db": "autre application",
}


@pytest.mark.parametrize("kind", sorted(REFUSED_CASES))
def test_uvicorn_refuses_invalid_database_without_traceback(tmp_path: Path, kind: str) -> None:
    workdir = tmp_path / "cible"
    workdir.mkdir()
    if kind == "text_file":
        target = workdir / "notes.txt"
        make_text_file(target)
    elif kind == "directory":
        target = workdir / "dossier"
        target.mkdir()
        (target / "contenu.txt").write_text("contenu fictif\n", encoding="utf-8")
    else:
        target = workdir / "etrangere.db"
        make_foreign_notes_db(target)
    before = snapshot(workdir)
    before_target = snapshot(target) if target.is_dir() else sha256(target)

    env = {**os.environ, DB_PATH_ENV: str(target)}
    started = time.monotonic()
    process = subprocess.Popen(
        uvicorn_command(free_port()),
        cwd=REPO_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        stdout, stderr = process.communicate(timeout=STARTUP_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        stdout, stderr = process.communicate()
        pytest.fail(f"uvicorn ne s'est pas arrêté : {stderr.decode(errors='replace')}")
    elapsed = time.monotonic() - started
    error_text = stderr.decode("utf-8", errors="replace")

    assert elapsed < STARTUP_TIMEOUT_SECONDS
    assert process.returncode != 0
    assert "Traceback" not in error_text
    assert "Traceback" not in stdout.decode("utf-8", errors="replace")
    assert "Démarrage refusé" in error_text, error_text
    assert REFUSED_CASES[kind] in error_text, error_text
    assert DB_PATH_ENV in error_text
    # Critère 3 : aucune écriture, ni dans le fichier ni à côté.
    assert snapshot(workdir) == before
    after_target = snapshot(target) if target.is_dir() else sha256(target)
    assert after_target == before_target


def test_uvicorn_starts_on_zero_byte_file(tmp_path: Path) -> None:
    target = tmp_path / "vide.db"
    target.write_bytes(b"")
    port = free_port()
    process = subprocess.Popen(
        uvicorn_command(port),
        cwd=REPO_ROOT,
        env={**os.environ, DB_PATH_ENV: str(target)},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    status = None
    try:
        deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
        while time.monotonic() < deadline and process.poll() is None:
            try:
                with opener.open(f"http://127.0.0.1:{port}/api/v1/health", timeout=2) as response:
                    status = response.status
                break
            except (urllib.error.URLError, ConnectionError, TimeoutError):
                time.sleep(0.2)
    finally:
        process.terminate()
        try:
            output, _ = process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()

    assert status == 200, output.decode(errors="replace")
    assert_new_database_initialized(target)
