"""Accès à la base SQLite : connexion, transactions et migrations.

- ``connect`` ouvre une connexion avec les clés étrangères activées, un délai
  d'attente de verrou et la création du dossier parent. La connexion est en
  mode ``autocommit=True`` de ``sqlite3`` (Python 3.12) : chaque transaction
  s'ouvre explicitement avec ``transaction``.
- ``init_db`` applique au démarrage les migrations ``migrations/NNNN_nom.sql``
  manquantes, chacune dans sa propre transaction, et fixe
  ``PRAGMA user_version`` au numéro de la dernière migration appliquée. Une
  base existante n'est jamais réinitialisée.
- ``inspect_database`` classe d'abord le fichier en lecture seule : base
  neuve, base de l'application, ou refus (``DatabaseRefusedError``) sans
  aucune écriture dans le fichier ni à côté.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path

from app.db import seed

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
BUSY_TIMEOUT_SECONDS = 5.0
UTC_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

_MIGRATION_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")

# Tables que toute base de l'application contient depuis la migration 0001.
APPLICATION_TABLES = frozenset(
    {"user", "user_session", "resource", "booking", "booking_resource"}
)
_SQLITE_MAGIC = b"SQLite format 3\x00"

Clock = Callable[[], datetime]


class MigrationError(RuntimeError):
    """Jeu de migrations incohérent ou base plus récente que le code."""


class DatabaseRefusedError(RuntimeError):
    """Fichier désigné qui n'est ni une base neuve ni une base de l'application.

    ``reason`` est un code machine stable (en anglais) ; le message, en
    français, nomme la cause et le fichier. Aucune écriture n'a eu lieu.
    """

    def __init__(self, reason: str, cause: str, path: Path | str) -> None:
        self.reason = reason
        self.path = Path(path)
        super().__init__(
            f"Démarrage refusé : {cause}. Fichier désigné : {self.path}. "
            "Ce fichier n'a pas été modifié. Désignez une base de l'atelier, "
            "un fichier absent ou vide avec la variable ATELIER_DB_PATH "
            "(défaut : data/atelier.db)."
        )


class DatabaseKind(Enum):
    """Classement d'un fichier de base acceptable."""

    NEW = "new"
    APPLICATION = "application"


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


def _read_header(path: Path) -> bytes:
    with path.open("rb") as handle:
        return handle.read(100)


def _read_only_uri(path: Path, immutable: bool) -> str:
    # ``as_uri`` encode les caractères réservés (« ? », « # », « % »…).
    uri = f"{path.resolve().as_uri()}?mode=ro"
    return f"{uri}&immutable=1" if immutable else uri


def _read_schema(path: Path, immutable: bool) -> tuple[int, list[tuple[str, str]]]:
    """Lit ``user_version`` et les objets de schéma, en lecture seule."""
    connection = sqlite3.connect(
        _read_only_uri(path, immutable),
        uri=True,
        timeout=BUSY_TIMEOUT_SECONDS,
        autocommit=True,
    )
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        version = int(connection.execute("PRAGMA user_version").fetchone()[0])
        objects = [
            (str(row[0]), str(row[1]))
            for row in connection.execute(
                "SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite\\_%' ESCAPE '\\'"
            )
        ]
    finally:
        connection.close()
    return version, objects


def inspect_database(path: Path | str, latest_version: int) -> DatabaseKind:
    """Classe le fichier ``path`` sans rien y écrire ni créer à côté.

    Renvoie ``DatabaseKind.NEW`` (fichier absent, vide, ou base SQLite sans
    objet de schéma avec ``user_version`` 0) ou ``DatabaseKind.APPLICATION``
    (``user_version`` de 1 à ``latest_version`` et les tables de
    l'application présentes). Tout autre cas lève ``DatabaseRefusedError``.

    L'inspection passe par une connexion SQLite ``mode=ro``. Une base en
    mode WAL est lue avec ``immutable=1`` (sinon SQLite créerait ``-wal`` et
    ``-shm``), après avoir vérifié que son ``-wal`` est absent ou vide. Une
    base accompagnée d'un journal de rollback « chaud » est lue de même :
    la lecture seule ne peut pas rejouer ce journal, l'ouverture en écriture
    qui suit le fera.
    """
    db_path = Path(path)
    if db_path.is_dir():
        raise DatabaseRefusedError(
            "directory", "le chemin désigne un dossier, pas un fichier de base", db_path
        )
    if not db_path.exists():
        return DatabaseKind.NEW
    if not db_path.is_file():
        raise DatabaseRefusedError(
            "not_regular_file", "le chemin ne désigne pas un fichier ordinaire", db_path
        )
    try:
        header = _read_header(db_path)
    except OSError as exc:
        raise DatabaseRefusedError(
            "unreadable", f"le fichier ne peut pas être lu ({exc.strerror})", db_path
        ) from None
    if not header:
        return DatabaseKind.NEW

    # Octets 18 et 19 de l'en-tête : 2 = base en mode WAL.
    wal_mode = header.startswith(_SQLITE_MAGIC) and header[18:20] == b"\x02\x02"
    if wal_mode:
        wal_file = Path(f"{db_path}-wal")
        if wal_file.exists() and wal_file.stat().st_size > 0:
            raise DatabaseRefusedError(
                "pending_wal",
                "le fichier a des modifications en attente dans son journal WAL "
                "(-wal) : une autre application l'utilise peut-être",
                db_path,
            )

    try:
        try:
            version, objects = _read_schema(db_path, immutable=wal_mode)
        except sqlite3.OperationalError as exc:
            if getattr(exc, "sqlite_errorname", "") != "SQLITE_READONLY_ROLLBACK":
                raise
            version, objects = _read_schema(db_path, immutable=True)
    except sqlite3.DatabaseError as exc:
        if getattr(exc, "sqlite_errorname", "") == "SQLITE_NOTADB":
            raise DatabaseRefusedError(
                "not_sqlite", "le fichier n'est pas une base SQLite", db_path
            ) from None
        raise DatabaseRefusedError(
            "unreadable",
            "le fichier ne peut pas être lu comme une base SQLite "
            "(fichier endommagé, verrouillé ou sans droit de lecture)",
            db_path,
        ) from None

    if version == 0:
        if not objects:
            return DatabaseKind.NEW
        raise DatabaseRefusedError(
            "foreign_schema",
            f"la base contient déjà {len(objects)} objet(s) de schéma (tables, "
            "index, vues…) d'une autre application et n'a pas de version de "
            "l'atelier (user_version 0)",
            db_path,
        )
    if version < 0:
        raise DatabaseRefusedError(
            "invalid_version",
            f"la base porte une version invalide (user_version {version})",
            db_path,
        )
    if version > latest_version:
        raise DatabaseRefusedError(
            "newer_version",
            f"la base est en version {version}, plus récente que ce code "
            f"(dernière migration connue : {latest_version})",
            db_path,
        )
    tables = {name for kind, name in objects if kind == "table"}
    missing = sorted(APPLICATION_TABLES - tables)
    if missing:
        raise DatabaseRefusedError(
            "missing_tables",
            f"la base est en version {version} mais il lui manque les tables "
            f"de l'atelier : {', '.join(missing)}",
            db_path,
        )
    return DatabaseKind.APPLICATION


def init_db(
    path: Path | str,
    directory: Path = MIGRATIONS_DIR,
    clock: Clock = utc_now,
) -> list[int]:
    """Initialise ou met à jour la base ``path`` ; renvoie les migrations appliquées.

    Le fichier est d'abord classé en lecture seule par ``inspect_database`` :
    un fichier refusé lève ``DatabaseRefusedError`` avant toute écriture.
    """
    migrations = discover_migrations(directory)
    latest = migrations[-1].version if migrations else 0
    db_path = Path(path)
    kind = inspect_database(db_path, latest)
    try:
        connection = connect(db_path)
    except (OSError, sqlite3.OperationalError) as exc:
        if kind is not DatabaseKind.NEW:
            raise
        raise DatabaseRefusedError(
            "cannot_create",
            "le fichier de base ne peut pas être créé à cet emplacement "
            f"({getattr(exc, 'strerror', None) or exc})",
            db_path,
        ) from None
    try:
        return apply_migrations(connection, directory, clock)
    finally:
        connection.close()
