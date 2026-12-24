# Atelier partagé – réservations

Application web **locale** de réservation de salles et de matériel pour une association fictive. Elle tourne sur un seul poste, n'appelle aucun service externe et ne contient aucune donnée réelle.

> **Usage local uniquement.** Le serveur écoute sur `127.0.0.1`. La version 1 n'est pas conçue pour être exposée sur Internet ni sur un réseau partagé : ne changez pas l'adresse d'écoute.

## Prérequis

- Python 3.12

## Installation

Depuis la racine du dépôt :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` inclut `requirements.txt` (FastAPI, uvicorn) et ajoute les outils de test (pytest, httpx).

## Lancement

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Vérification : `http://127.0.0.1:8000/api/v1/health` renvoie `{"status": "ok"}`.

## Configuration

| Variable | Rôle | Défaut |
| --- | --- | --- |
| `ATELIER_DB_PATH` | Chemin du fichier SQLite | `data/atelier.db` (depuis la racine du dépôt) |

Une valeur relative de `ATELIER_DB_PATH` s'entend depuis le répertoire courant. Le dossier `data/` est ignoré par git.

## Tests

```bash
python -m pytest
```

Les tests utilisent toujours une base temporaire et ne touchent jamais `data/`. `tests/test_startup.py` lance réellement uvicorn sur `127.0.0.1` et un port libre. La CI exécute `python -m pytest --junitxml=junit.xml` sous Python 3.12 et publie l'artefact `junit`.

## API et format d'erreur

Toutes les routes sont sous `/api/v1`. Toute erreur renvoie :

```json
{"erreur": {"code": "invalid_request", "message": "Requête invalide : …"}}
```

Le code machine est en anglais, le message en français. Une erreur interne (`500`) ne renvoie qu'un message générique et un `correlation_id`, que l'on retrouve dans le journal du serveur avec la trace. Le détail est dans [`docs/API.md`](docs/API.md).
