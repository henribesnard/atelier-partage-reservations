---
numero: "01"
titre: "Socle applicatif FastAPI, santé et format d'erreur"
phase: "A"
environnement: "CLOUD"
complexite: 2
fichiers_declares:
  - "app/__init__.py"
  - "app/main.py"
  - "app/config.py"
  - "app/errors.py"
  - "requirements.txt"
  - "requirements-dev.txt"
  - ".gitignore"
  - "README.md"
  - "docs/API.md"
  - "tests/conftest.py"
  - "tests/test_health.py"
  - "tests/test_errors.py"
  - "tests/test_startup.py"
criteres:
  1: "`python -m pip install -r requirements-dev.txt` dans un environnement Python 3.12 vierge installe `fastapi` et `uvicorn` (ligne `-r requirements.txt` en tête de `requirements-dev.txt`)"
  2: "`GET /api/v1/health` sans cookie renvoie `200` et exactement le corps `{\"status\": \"ok\"}`"
  3: "Un paramètre ou un corps JSON invalide renvoie `400` (jamais `422`) avec le corps `{\"erreur\": {\"code\": …, \"message\": …}}`, message en français, vérifié dans `tests/test_errors.py`"
  4: "Une route inconnue sous `/api/v1` renvoie `404` au même format d'erreur"
  5: "Une exception imprévue renvoie `500` avec un message générique et un `correlation_id` ; la trace n'apparaît que dans le journal, avec le même identifiant (test avec `caplog`)"
  6: "`tests/test_startup.py` lance `python -m uvicorn app.main:app --host 127.0.0.1` sur un port libre avec `ATELIER_DB_PATH` temporaire et obtient `200` sur `/api/v1/health` en moins de 20 secondes"
  7: "`app/config.py` lit `ATELIER_DB_PATH` (défaut `data/atelier.db`) ; `data/`, `.venv/` et `junit.xml` figurent dans `.gitignore`"
  8: "Le README et `docs/API.md` décrivent l'installation, le lancement sur `127.0.0.1`, les tests et le format d'erreur, sans proposer d'écoute sur `0.0.0.0`"
  9: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/01-socle-applicatif.md` poussé"
recette: "sessions/01-socle-applicatif.recette.md"
---

# Session 01 — Socle applicatif FastAPI, santé et format d'erreur

## Objectif

Poser l'application FastAPI minimale (`app.main:app`), sa configuration, son point de santé et un format d'erreur stable, de sorte que les commandes du § 1 de la spécification fonctionnent depuis un clone neuf (AC-01, AC-13).

## Références

Spécification § 1 (commandes de référence, écoute locale), § 5 (`GET /health`, préfixe `/api/v1`), § 7 (codes d'erreur, erreur interne avec identifiant de corrélation), AC-01, AC-11 (forme des erreurs), AC-13.

## Décisions applicables

- Décisions du porteur (critique v1) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur annule n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. Chaque réservation dure exactement 30 minutes, début et fin alignés sur les demi-heures entre 08 h 00 et 22 h 00, heure de Paris ; pas de réservation de plusieurs créneaux.
- Hypothèses retenues (Q4 à Q9 de `sessions/critique.yaml`) : `404` quand un membre vise la réservation d'autrui ; limites nom 100, description 1 000, `usage_info` 500, note 500 caractères ; période consultable de 31 jours au plus ; 100 réservations par page ; un seul champ d'usage `usage_info` ; AC-12 vérifié par tests sur le HTML servi puis au jalon H01 ; pas de gestion de comptes en v1 ; `GET /resources?include_archived=true` réservé à l'administrateur.
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle).

## À faire

1. Ajouter `-r requirements.txt` en tête de `requirements-dev.txt` (décision du porteur pour AC-01). Ne pas changer les bornes de versions existantes.
2. Créer le paquet `app/` : `app/main.py` expose `app`, monte un routeur sous `/api/v1` et la route `GET /api/v1/health` (accessible sans session, aucune donnée utilisateur).
3. `app/config.py` : lecture de `ATELIER_DB_PATH` (défaut `data/atelier.db`, relatif à la racine du dépôt), sans autre variable.
4. `app/errors.py` : exception `ApiError(status_code, code, message, details=None)` réutilisable par toutes les sessions suivantes, gestionnaires qui produisent `{"erreur": {"code", "message"[, "details"]}}` pour `ApiError`, les erreurs de validation FastAPI (converties en `400`, code `invalid_request`), les `404`/`405` de routage et les exceptions imprévues (`500`, code `internal_error`, `correlation_id` aléatoire, trace journalisée).
5. `tests/conftest.py` : fixture `client` (client de test FastAPI) qui pointe `ATELIER_DB_PATH` vers un fichier temporaire.
6. README : installation, lancement, tests, rappel « usage local uniquement ». `docs/API.md` : conventions (préfixe, dates ISO 8601, format d'erreur, codes du § 7) et `GET /health`.

## Hors périmètre

Base de données et migrations (session 02), authentification (03), toute route métier, interface. Aucune modification de `.github/workflows/ci.yml` : la CI existante convient (Python 3.12, `python -m pytest --junitxml=junit.xml`, artefact `junit`). Si elle devait changer, déclarer un besoin humain `SECRET_OU_ACCES`.

## Tests et documentation existants à adapter

`tests/test_specification.py` reste inchangé et vert. Les tests de cette session ne figent pas la liste des routes de l'application : les sessions suivantes en ajoutent.

## Critères d'acceptation

1. `python -m pip install -r requirements-dev.txt` dans un environnement Python 3.12 vierge installe `fastapi` et `uvicorn` (ligne `-r requirements.txt` en tête de `requirements-dev.txt`)
2. `GET /api/v1/health` sans cookie renvoie `200` et exactement le corps `{"status": "ok"}`
3. Un paramètre ou un corps JSON invalide renvoie `400` (jamais `422`) avec le corps `{"erreur": {"code": …, "message": …}}`, message en français, vérifié dans `tests/test_errors.py`
4. Une route inconnue sous `/api/v1` renvoie `404` au même format d'erreur
5. Une exception imprévue renvoie `500` avec un message générique et un `correlation_id` ; la trace n'apparaît que dans le journal, avec le même identifiant (test avec `caplog`)
6. `tests/test_startup.py` lance `python -m uvicorn app.main:app --host 127.0.0.1` sur un port libre avec `ATELIER_DB_PATH` temporaire et obtient `200` sur `/api/v1/health` en moins de 20 secondes
7. `app/config.py` lit `ATELIER_DB_PATH` (défaut `data/atelier.db`) ; `data/`, `.venv/` et `junit.xml` figurent dans `.gitignore`
8. Le README et `docs/API.md` décrivent l'installation, le lancement sur `127.0.0.1`, les tests et le format d'erreur, sans proposer d'écoute sur `0.0.0.0`
9. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/01-socle-applicatif.md` poussé

Le rapport de fin de session est `rapports/01-socle-applicatif.md`, d'après `rapports/MODELE.md`.
