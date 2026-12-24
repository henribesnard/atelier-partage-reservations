"""Données de démonstration : contenu, unicité, absence de mot de passe en clair."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import REPO_ROOT
from app.db import connect, init_db, transaction
from app.db.seed import DEMO_RESOURCES, DEMO_USERS
from app.passwords import verify_password

TABLES = ("user", "user_session", "resource", "booking", "booking_resource")
README = REPO_ROOT / "README.md"
ACCOUNT_ROW = re.compile(
    r"^\| `(?P<login>[^`]+)` \| (?P<display_name>[^|]+?) \| `(?P<role>[^`]+)` \| `(?P<password>[^`]+)` \|$",
    flags=re.MULTILINE,
)
RESOURCE_ROW = re.compile(
    r"^\| `(?P<type>salle|equipement)` \| (?P<name>[^|]+?) \| [^|]+ \| [^|]+ \|$",
    flags=re.MULTILINE,
)


def readme_accounts() -> list[dict[str, str]]:
    return [m.groupdict() for m in ACCOUNT_ROW.finditer(README.read_text(encoding="utf-8"))]


def readme_resources() -> list[dict[str, str]]:
    return [m.groupdict() for m in RESOURCE_ROW.finditer(README.read_text(encoding="utf-8"))]


def count_rows(connection: sqlite3.Connection) -> dict[str, int]:
    return {t: connection.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}


def dump(connection: sqlite3.Connection) -> dict[str, list[tuple]]:
    return {
        t: [tuple(r) for r in connection.execute(f"SELECT * FROM {t} ORDER BY rowid")]
        for t in TABLES
    }


# --- Contenu d'une base neuve (critère 2) ------------------------------------


def test_new_database_has_three_accounts(db: sqlite3.Connection) -> None:
    roles = [r[0] for r in db.execute("SELECT role FROM user ORDER BY id")]

    assert len(roles) == 3
    assert roles.count("membre") == 2
    assert roles.count("administrateur") == 1


def test_new_database_has_six_active_resources(db: sqlite3.Connection) -> None:
    rows = db.execute("SELECT type, status, usage_info FROM resource").fetchall()

    assert len(rows) == 6
    assert {row["status"] for row in rows} == {"active"}
    assert sum(row["type"] == "salle" for row in rows) == 3
    assert sum(row["type"] == "equipement" for row in rows) == 3
    # Chaque salle porte ses informations d'usage (RG-01, Q6).
    assert all(row["usage_info"] for row in rows if row["type"] == "salle")


def test_new_database_has_no_booking_nor_session(db: sqlite3.Connection) -> None:
    counts = count_rows(db)

    assert counts["booking"] == counts["booking_resource"] == counts["user_session"] == 0


def test_seed_uses_injected_clock(db: sqlite3.Connection) -> None:
    created = {r[0] for r in db.execute("SELECT created_at FROM user UNION SELECT created_at FROM resource")}

    assert created == {"2030-01-15T09:00:00Z"}


def test_accounts_match_readme(db: sqlite3.Connection) -> None:
    accounts = readme_accounts()
    rows = db.execute("SELECT login, display_name, role FROM user ORDER BY id").fetchall()

    assert [(a["login"], a["display_name"], a["role"]) for a in accounts] == [
        tuple(row) for row in rows
    ]


def test_resources_match_readme(db: sqlite3.Connection) -> None:
    rows = db.execute("SELECT type, name FROM resource ORDER BY id").fetchall()

    assert [(r["type"], r["name"]) for r in readme_resources()] == [tuple(row) for row in rows]


def test_demo_data_is_reproducible(tmp_path: Path, fixed_clock) -> None:
    first, second = tmp_path / "une.db", tmp_path / "deux.db"
    init_db(first, clock=fixed_clock)
    init_db(second, clock=fixed_clock)

    a, b = connect(first), connect(second)
    try:
        assert dump(a) == dump(b)
    finally:
        a.close()
        b.close()


def test_demo_names_are_marked_as_fictitious() -> None:
    for user in DEMO_USERS:
        assert "Démo" in user["display_name"]
    for resource in DEMO_RESOURCES:
        assert "Démo" in str(resource["name"])
        assert re.search(r"fictif|fictive", str(resource["description"]))


# --- Second démarrage (critère 3) --------------------------------------------


def test_second_startup_creates_no_row_and_keeps_booking(db_path: Path) -> None:
    from app.main import create_app

    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200

    connection = connect(db_path)
    try:
        after_first = count_rows(connection)
        assert after_first == {
            "user": 3, "user_session": 0, "resource": 6, "booking": 0, "booking_resource": 0,
        }
        member = connection.execute("SELECT id FROM user WHERE login = 'membre1'").fetchone()[0]
        salle = connection.execute("SELECT id FROM resource WHERE type = 'salle' LIMIT 1").fetchone()[0]
        with transaction(connection):
            booking = connection.execute(
                "INSERT INTO booking (user_id, start_utc, end_utc, note, created_at, updated_at) "
                "VALUES (?, '2030-01-20T09:00:00Z', '2030-01-20T09:30:00Z', 'note fictive', "
                "'2030-01-15T09:00:00Z', '2030-01-15T09:00:00Z')",
                (member,),
            ).lastrowid
            connection.execute(
                "INSERT INTO booking_resource (booking_id, resource_id) VALUES (?, ?)",
                (booking, salle),
            )
        before_second = count_rows(connection)
        snapshot = dump(connection)
    finally:
        connection.close()

    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200

    connection = connect(db_path)
    try:
        assert count_rows(connection) == before_second
        assert before_second == {**after_first, "booking": 1, "booking_resource": 1}
        assert dump(connection) == snapshot
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
    finally:
        connection.close()


def test_init_db_twice_applies_nothing(initialized_db: Path, fixed_clock) -> None:
    assert init_db(initialized_db, clock=fixed_clock) == []


# --- Mots de passe (critère 6) -------------------------------------------------


def test_readme_lists_one_password_per_account() -> None:
    accounts = readme_accounts()

    assert len(accounts) == 3
    assert len({a["password"] for a in accounts}) == 3


def test_stored_hashes_verify_readme_passwords(db: sqlite3.Connection) -> None:
    hashes = dict(db.execute("SELECT login, password_hash FROM user").fetchall())

    for account in readme_accounts():
        stored = hashes[account["login"]]
        assert stored.startswith("scrypt$n=16384,r=8,p=1$")
        assert verify_password(account["password"], stored)
        assert not verify_password(account["password"] + "x", stored)


def test_passwords_absent_from_app_and_database(initialized_db: Path) -> None:
    passwords = [a["password"].encode("utf-8") for a in readme_accounts()]
    files = [p for p in (REPO_ROOT / "app").rglob("*") if p.is_file()]
    db_files = [p for p in initialized_db.parent.iterdir() if p.name.startswith(initialized_db.name)]

    assert files and db_files
    for path in files + db_files:
        content = path.read_bytes()
        for password in passwords:
            assert password not in content, path
