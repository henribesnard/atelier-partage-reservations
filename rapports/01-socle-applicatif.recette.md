# Rapport de recette — Session 01 : Socle applicatif FastAPI, santé et format d'erreur

## État à la fin de la recette

**Verdict : VALIDÉE AVEC RÉSERVES.** Les 9 critères d'acceptation sont atteints, la CI est verte sur le commit `6706e01d` (check-run « Tests Python 3.12 » : success, artefact `junit` publié), 25 tests passent en local dans un environnement Python 3.12.16 vierge. Une réserve mineure : le journal d'accès d'uvicorn consigne la ligne de requête complète (query string comprise), ce qui est contraire à l'esprit de la règle « ni mot de passe, ni cookie, ni note dans les journaux » dès qu'une route future passerait une donnée sensible en paramètre d'URL.

Recette menée depuis un clone propre de la branche `session/01-socle-applicatif-fastapi-sante-et-format` (commit `6706e01d4ebf5ad1fba7bba416ce3481ee4b5349`), environnement rejoué : `python -m venv /tmp/venv-recette` puis `python -m pip install -r requirements-dev.txt` (fastapi 0.168.4, uvicorn 0.58.0, starlette 1.11.2, pydantic 2.14.4, httpx 0.29.0, pytest 8.4.2 — versions constatées, identiques à celles du rapport de développement).

## Ce qui a été fait

- Installation rejouée dans un venv vierge : aucune erreur ; `python -c 'import fastapi, uvicorn'` OK.
- Suite rejouée : `python -m pytest --junitxml=/tmp/junit-recette.xml -q` → **25 passed, 0 échec**, dont les 3 tests de `tests/test_specification.py` ; un seul avertissement (dépréciation httpx, voir N1).
- Serveur réel lancé (`python -m uvicorn app.main:app --host 127.0.0.1`) et sondé avec `curl` (via `--noproxy`, le conteneur ayant un proxy de sortie) : santé, 404, 405, docs désactivés, 500 avec `correlation_id`.
- CI lue par l'API GitHub : check-run du commit de tête `success` ; run 51569707566 `completed/success` ; artefact nommé `junit` (800 o) listé pour ce run.
- Essais hors checklist : risques déclarés N1 à N6 éprouvés un par un, plus perte/corruption de données et entrées inattendues (voir « Essais hors checklist »).

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | venv vierge + `pip install -r requirements-dev.txt` installe fastapi 0.168.4 et uvicorn 0.58.0 ; première ligne de `requirements-dev.txt` = `-r requirements.txt` ; `test_requirements_dev_includes_requirements` vert |
| 2 | oui | `curl http://127.0.0.1:8123/api/v1/health` sans cookie → `200`, corps exactement `{"status":"ok"}`, sans en-tête `set-cookie` ; `test_health_returns_ok_without_cookie`, `test_module_level_app_serves_health` verts |
| 3 | oui | `grep -rn 422 tests/` → aucune occurrence ; `test_invalid_query_parameter_returns_400`, `test_missing_query_parameter_returns_400`, `test_invalid_json_body_returns_400`, `test_malformed_json_returns_400` verts (400 `invalid_request`, message en français, valeur reçue non renvoyée) |
| 4 | oui | `curl /api/v1/inexistant` → `404` `{"erreur":{"code":"not_found","message":"Ressource introuvable."}}` ; idem hors `/api/v1` (`/`, `/rien`) ; `test_unknown_api_route_returns_404` vert |
| 5 | oui | route de test levée en 500 en direct : corps `{"erreur":{"code":"internal_error","message":"Erreur interne du serveur.","correlation_id":"16e1adc8…"}}`, identifiant unique par appel (2 appels → 2 id), trace + même id dans le journal, aucun détail technique dans la réponse ; `test_unexpected_exception_returns_500_with_correlation_id` (caplog), `test_correlation_ids_are_unique`, `test_unexpected_exception_does_not_log_cookie_or_query` verts |
| 6 | oui | `test_uvicorn_serves_health_on_localhost` vert (sous-processus uvicorn, port libre, `ATELIER_DB_PATH` temporaire, délai 20 s) ; suite complète en 2,18 s ; sonde manuelle : 200 en ~3 s |
| 7 | oui | `test_db_path_reads_environment`, `test_db_path_default` verts ; vérifié en direct : sans variable, `get_db_path()` = `<racine dépôt>/data/atelier.db` depuis n'importe quel répertoire ; `git check-ignore` liste `data/`, `data/atelier.db`, `.venv/`, `junit.xml`, `junit/` |
| 8 | oui | `README.md` et `docs/API.md` décrivent installation, lancement sur `127.0.0.1`, tests, format d'erreur ; `grep -rn "0\.0\.0\.0" README.md docs/` → absent ; `test_documentation_only_proposes_localhost` vert |
| 9 | oui | `python -m pytest --junitxml` local : 25 testcases, 0 échec ; check-run « Tests Python 3.12 » du commit `6706e01d` : `completed`/`success` (API GitHub) ; artefact `junit` publié (run 51569707566) ; `rapports/01-socle-applicatif.md` poussé (commit `6706e01`) |

## Essais hors checklist

| Essai | Résultat | Risque éprouvé |
| --- | --- | --- |
| N1 : avertissement de dépréciation starlette (httpx → httpx2) | Avertissement `StarletteDeprecationWarning` observé à l'import du TestClient ; tests inchangés et verts. `httpx2` existe bien sur pypi.org (v2.18.2, « The next generation HTTP client »), donc la cible de migration est réelle. Aucun effet fonctionnel aujourd'hui. | N1 |
| N2 : route inconnue hors `/api/v1` | `/`, `/rien`, `/api/v1` → `404` au format `{"erreur":…}` identique. Confirmé tel que déclaré : la session interface devra monter ses statiques en conséquence. | N2 |
| N3 : `/docs`, `/redoc`, `/openapi.json` | `404` JSON pour les trois. Confirmé. | N3 |
| N4 : exception après le début d'une réponse (flux) | Route `StreamingResponse` qui lève après le premier segment : le client reçoit `200` avec un corps tronqué (`{"debut": ` puis connexion coupée), jamais le corps 500 JSON ; le journal reçoit `correlation_id=4f9bbb9c…` + trace, et l'exception est relancée. Confirmé tel que déclaré. | N4 |
| N5 : `ATELIER_DB_PATH` relatif | Depuis `/tmp/cwdtest`, `ATELIER_DB_PATH=relatif.db` → résolu en `/tmp/cwdtest/relatif.db` ; `../autre.db` → `/tmp/autre.db` ; sans variable, le défaut reste `<racine dépôt>/data/atelier.db` quel que soit le répertoire courant. Hypothèse documentée dans le README, confirmée en exécution. | N5 |
| N6 : contenu de l'artefact `junit` | Check-runs et runs lisibles par l'API ; l'artefact `junit` (800 o) est bien listé pour le run 51569707566. Le téléchargement n'a pas été tenté (domaine externe non joignable), le contenu XML n'a donc pas été relu ; le XML produit localement contient 25 testcases sans échec. | N6 |
| Perte de données : `ATELIER_DB_PATH` pointant vers un fichier existant | Fichier sentinelle (`md5` avant/après) : requêtes health/404/405 dessus, puis `md5sum -c` → **fichier intact**. L'application n'ouvre jamais la base dans cette session (aucun `sqlite` dans `app/`), donc aucune écriture ni corruption possible. | — |
| Exécutions simultanées | Deux uvicorn sur le même `ATELIER_DB_PATH` (ports différents) → tous deux `200` ; sur le même port, le second refuse de binder (exit 3), aucune corruption. | — |
| Lancement avec la config par défaut depuis la racine | Aucun répertoire `data/` créé, `git status` propre : le socle ne crée ni n'écrase rien. | — |
| Entrées inattendues : chemin de 60 ko, cookie de 100 ko, accents, méthodes, slash final, requête malformée | Chemin 60 ko → `404` JSON (mais la ligne complète est écrite dans le journal d'accès) ; cookie 100 ko → `200` ; `/api/v1/héllo-ça` → `404` JSON ; `OPTIONS`/`TRACE` → `405` JSON avec `Allow` ; `/api/v1/health/` → `307` vers la route sans slash ; ligne de requête malformée → `400` en texte brut par h11 (niveau protocole, avant l'application). Aucun plantage. | — |
| Query string contenant une donnée fictive « sensible » | `GET /api/v1/health?note=confidentiel-fictif&jeton=abc123` → `200`, mais la **ligne de requête complète, query string comprise, est consignée telle quelle dans le journal d'accès d'uvicorn**. Le middleware d'erreur, lui, ne journalise que méthode + chemin. Voir le défaut D1. | — |

## Défauts

| Titre | Étapes | Attendu | Obtenu | Gravité |
| --- | --- | --- | --- | --- |
| D1 — Le journal d'accès d'uvicorn consigne la query string en clair | Lancer le serveur, puis `curl "http://127.0.0.1:8123/api/v1/health?note=confidentiel-fictif"`, puis lire le journal | Aucune donnée de requête (note, jeton) dans les journaux (AGENTS.md) | `INFO: 127.0.0.1 - "GET /api/v1/health?note=confidentiel-fictif&jeton=abc123 HTTP/1.1" 200 OK` est écrit tel quel | mineur |

Aucun défaut bloquant ni majeur. D1 est latent : aucune route de la v1 ne reçoit aujourd'hui de donnée sensible en query string, mais la règle du dépôt sera rompue dès qu'une route future y passera une note ou un paramètre privé. Piste pour une suite : désactiver le log d'accès d'uvicorn (`--no-access-log`) ou le configurer sans query string.

## Écarts par rapport au prompt de session

Aucun. La recette n'a modifié aucun fichier de code ; seul ce rapport est poussé.

## Non vérifié / hypothèses

- Le contenu binaire de l'artefact `junit` publié par la CI n'a pas été téléchargé (domaine des artefacts non joignable depuis le conteneur) ; l'existence et le nom de l'artefact ont été vérifiés par l'API, et le XML JUnit local a été inspecté (25 testcases, 0 échec).
- Les journaux des jobs de la CI n'ont pas été lus (domaine non joignable) ; seul l'état des check-runs a été consulté.
- Le comportement de `ATELIER_DB_PATH` relatif au répertoire courant (N5) est une hypothèse documentée, non tranchée par la spécification ; elle a été confirmée en exécution mais reste une convention choisie.

## Problèmes rencontrés

- Le conteneur de passe définit un proxy HTTP de sortie : `curl` vers `127.0.0.1` doit passer par `--noproxy` (déjà contourné dans `tests/test_startup.py` via `ProxyHandler({})`).
- Un avertissement de dépréciation (N1) apparaît à chaque exécution des tests ; il ne fait échouer aucun test.

## Prochaine étape

Session 02 (base de données et migrations) peut s'appuyer sur `app.config.get_db_path()` ; la réserve D1 (query string dans le journal d'accès) est à traiter dans une suite, par exemple en coupant le log d'accès d'uvicorn.
