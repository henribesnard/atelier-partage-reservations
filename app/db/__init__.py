"""Accès à la base SQLite : connexion, transactions et migrations.

- ``connect`` ouvre une connexion avec les clés étrangères activées, un délai
  d'attente de verrou et la création du dossier parent. La connexion est en
  mode ``autocommit=True`` de ``sqlite3`` (Python 3.12) : chaque transaction
  s'ouvre explicitement avec ``transaction``.
- ``init_db`` applique au démarrage les migrations ``migrations/NNNN_nom.sql``
  manquantes, chacune dans sa propre transaction, et fixe
  ``PRAGMA user_version`` au numéro de la dernière migration appliquée. Une
  base existante n'est jamais réinitialisée.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.db import seed

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
BUSY_TIMEOUT_SECONDS = 5.0
UTC_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

_MIGRATION_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")

Clock = Callable[[], datetime]


class MigrationError(RuntimeError):
    """Jeu de migrations incohérent ou base plus récente que le code."""


@dataclass(frozen=True)
class Migration:
    version: int
    path: Path


def utc_now() -> datetime:
    """Horloge réelle par défaut (UTC)."""
    return datetime.now(UTC)


def format_utc(moment: datetime) -> str:
    """Formate un instant conscient de son fuseau en ``AAAA-MM-JJTHH:MM:SSZ``."""
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("instant sans fuseau horaire")
    return moment.astimezone(UTC).strftime(UTC_FORMAT)


def connect(path: Path | str) -> sqlite3.Connection:
    """Ouvre une connexion configurée sur le fichier ``path``.

    Crée le dossier parent si besoin, active ``PRAGMA foreign_keys`` (et
    vérifie qu'il vaut bien ``1``) et attend jusqu'à
    ``BUSY_TIMEOUT_SECONDS`` qu'un verrou se libère.
    """
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(
        db_path,
        timeout=BUSY_TIMEOUT_SECONDS,
        autocommit=True,
    )
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        row = connection.execute("PRAGMA foreign_keys").fetchone()
        if row is None or row[0] != 1:
            raise RuntimeError("SQLite n'a pas activé les clés étrangères")
    except BaseException:
        connection.close()
        raise
    return connection


@contextmanager
def transaction(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Transaction ``BEGIN IMMEDIATE`` : validée en sortie, annulée sur erreur.

    ``IMMEDIATE`` prend le verrou d'écriture dès l'ouverture, ce qui
    sérialise les écritures concurrentes.
    """
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield connection
    except BaseException:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
    else:
        connection.execute("COMMIT")


def get_user_version(connection: sqlite3.Connection) -> int:
    return int(connection.execute("PRAGMA user_version").fetchone()[0])


def discover_migrations(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    """Liste les migrations ``NNNN_nom.sql``, numérotées sans trou depuis 1."""
    migrations: list[Migration] = []
    for path in sorted(directory.iterdir()):
        if path.suffix != ".sql":
            continue
        match = _MIGRATION_NAME.match(path.name)
        if match is None:
            raise MigrationError(f"nom de migration invalide : {path.name}")
        migrations.append(Migration(int(match.group(1)), path))
    for expected, migration in enumerate(migrations, start=1):
        if migration.version != expected:
            raise MigrationError(
                f"migrations non contiguës : {expected:04d} attendue, "
                f"{migration.path.name} trouvée"
            )
    return migrations


# Données à insérer dans la même transaction qu'une migration donnée.
_POST_MIGRATION: dict[int, Callable[[sqlite3.Connection, str], None]] = {
    1: seed.insert_demo_data,
}


def apply_migrations(
    connection: sqlite3.Connection,
    directory: Path = MIGRATIONS_DIR,
    clock: Clock = utc_now,
) -> list[int]:
    """Applique les migrations manquantes et renvoie leurs numéros.

    Chaque migration (script SQL, données associées et nouveau
    ``user_version``) est appliquée dans une transaction : en cas d'échec,
    la base reste exactement dans l'état de la migration précédente et
    l'exception est propagée.
    """
    migrations = discover_migrations(directory)
    latest = migrations[-1].version if migrations else 0
    applied: list[int] = []
    while True:
        with transaction(connection):
            # Relu sous verrou : deux démarrages simultanés n'appliquent pas
            # deux fois la même migration.
            current = get_user_version(connection)
            if current > latest:
                raise MigrationError(
                    f"base en version {current}, plus récente que le code ({latest})"
                )
            if current == latest:
                return applied
            migration = migrations[current]
            connection.executescript(migration.path.read_text(encoding="utf-8"))
            if not connection.in_transaction:
                raise MigrationError(
                    f"{migration.path.name} ne doit pas terminer la transaction"
                )
            post = _POST_MIGRATION.get(migration.version)
            if post is not None:
                post(connection, format_utc(clock()))
            # PRAGMA n'accepte pas de paramètre lié ; la valeur est un entier
            # issu du nom de fichier validé.
            connection.execute(f"PRAGMA user_version = {int(migration.version)}")
        applied.append(migration.version)


def init_db(
    path: Path | str,
    directory: Path = MIGRATIONS_DIR,
    clock: Clock = utc_now,
) -> list[int]:
    """Initialise ou met à jour la base ``path`` ; renvoie les migrations appliquées."""
    connection = connect(path)
    try:
        return apply_migrations(connection, directory, clock)
    finally:
        connection.close()
