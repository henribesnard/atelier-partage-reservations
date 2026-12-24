"""Configuration de l'application, lue dans l'environnement.

Seule variable reconnue : ``ATELIER_DB_PATH``, chemin du fichier SQLite.
"""

from __future__ import annotations

import os
from pathlib import Path

DB_PATH_ENV = "ATELIER_DB_PATH"
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = REPO_ROOT / "data" / "atelier.db"


def get_db_path() -> Path:
    """Renvoie le chemin de la base SQLite.

    La variable ``ATELIER_DB_PATH`` est relue à chaque appel, ce qui permet
    aux tests de la surcharger. Une valeur vide est ignorée. Une valeur
    relative s'entend depuis le répertoire courant ; le défaut
    ``data/atelier.db`` s'entend depuis la racine du dépôt.
    """
    value = os.environ.get(DB_PATH_ENV, "").strip()
    if value:
        return Path(value)
    return DEFAULT_DB_PATH
