# Rapport — Session 14 : Contrôle de la base au démarrage

## État à la fin de la session

Terminée. Les retours 2, 3 et 8 sont corrigés : au démarrage, le fichier désigné par `ATELIER_DB_PATH` (ou `data/atelier.db`) est classé en lecture seule avant toute écriture. Une base neuve ou une base de l'application est acceptée ; tout autre fichier est refusé sans écriture, et `python -m uvicorn app.main:app` s'arrête avec le code 3 et un message en français, sans trace Python. Suite complète : 695 tests verts en local (670 avant la passe).

## Ce qui a été fait

- `tests/test_database_guard.py` (nouveau, 25 tests) écrit **avant** la correction (commit `a40a55e`).
- `app/db/__init__.py` :
  - `DatabaseRefusedError` (attribut `reason`, code machine en anglais ; message en français qui nomme la cause et le fichier) ;
  - `inspect_database(path, latest_version)`, qui classe le fichier sans rien écrire : `NEW`, `APPLICATION` ou un refus ;
  - `init_db`, qui appelle l'inspection avant `connect`. L'échec de création d'une base neuve (dossier parent impossible à créer, droits) devient aussi un refus `cannot_create`.
- `app/main.py` : le middleware ASGI `DatabaseRefusalMiddleware` transforme le refus en arrêt sans trace (voir le mécanisme ci-dessous).
- `tests/test_database.py` : `test_existing_foreign_database_is_not_reset` et `test_database_newer_than_code_is_refused` attendent maintenant `DatabaseRefusedError` (raisons `foreign_schema` et `newer_version`). Les vérifications des données et de `user_version` sont conservées.
- `README.md` : nouvelle sous-section « Contrôle de la base au démarrage », dans la section qui présente la base.

### Inspection en lecture seule (vérifiée)

- La connexion d'inspection utilise l'URI `file:…?mode=ro` (`sqlite3.connect(..., uri=True)`). Le chemin est encodé par `Path.as_uri()`, qui encode `?`, `#` et `%` (vérifié : `/tmp/a b?#%.db` → `file:///tmp/a%20b%3F%23%25.db`).
- Constaté dans ce conteneur : `mode=ro` sur une base en **WAL** crée `-wal` et `-shm`. Pour l'éviter, une base dont l'en-tête (octets 18-19 = 2) indique le mode WAL est lue avec `immutable=1`, qui ne crée aucun fichier (vérifié). Si son `-wal` est non vide, elle est refusée (`pending_wal`).
- Constaté aussi : `mode=ro` sur une base qui a un journal de rollback « chaud » (arrêt brutal pendant une écriture) échoue avec `SQLITE_READONLY_ROLLBACK`. L'inspection relit alors la base avec `immutable=1`. Une base de l'application reste ainsi acceptée, et l'ouverture en écriture qui suit rejoue le journal (test `test_application_database_with_hot_journal_is_accepted`).
- La connexion d'inspection n'utilise pas `connect` et ne crée donc pas le dossier parent. `test_init_db_connections_enable_foreign_keys` reste vert, et l'inspection active elle aussi `PRAGMA foreign_keys`.

### Mécanisme d'arrêt sans trace (vérifié sur uvicorn 0.58.0, Starlette 1.11.2, FastAPI 0.168.5)

- Lu dans `starlette/routing.py` (`Router.lifespan`) : sur une exception, Starlette envoie `lifespan.startup.failed` avec `message = traceback.format_exc()`, puis relance l'exception.
- Lu dans `uvicorn/lifespan/on.py` : sur `lifespan.startup.failed`, uvicorn journalise `message` s'il n'est pas vide. Si l'exception remonte ensuite alors que `startup_failed` est vrai, `main()` retourne sans rien journaliser. Puis `uvicorn/main.py` journalise « Application startup failed. Exiting. » et appelle `sys.exit(STARTUP_FAILURE)` (code 3).
- Mécanisme retenu : le middleware retient le `lifespan.startup.failed` de Starlette. Sur `DatabaseRefusedError`, il écrit le message français sur la sortie d'erreur, envoie un `lifespan.startup.failed` sans message, puis relance l'exception (le `TestClient` la reçoit). Toute autre exception garde son comportement d'origine.
- Même logique dans uvicorn 0.30.0, plancher de `requirements.txt` : source téléchargé depuis PyPI, `uvicorn/lifespan/on.py` lignes 90 et 120.

Sortie réelle observée :

```text
INFO:     Waiting for application startup.
Démarrage refusé : le fichier n'est pas une base SQLite. Fichier désigné : /tmp/demo/notes.txt. Ce fichier n'a pas été modifié. Désignez une base de l'atelier, un fichier absent ou vide avec la variable ATELIER_DB_PATH (défaut : data/atelier.db).
ERROR:    Application startup failed. Exiting.
code=3
```

### Test qui reproduit le défaut

Sur le code de `main` (commit `a40a55e`, avant la correction) :

```text
$ python -m pytest -q tests/test_database_guard.py -k "foreign_notes_database_is_refused or uvicorn_refuses"
FAILED tests/test_database_guard.py::test_foreign_notes_database_is_refused_without_write
FAILED tests/test_database_guard.py::test_uvicorn_refuses_invalid_database_without_traceback[directory]
FAILED tests/test_database_guard.py::test_uvicorn_refuses_invalid_database_without_traceback[foreign_db]
FAILED tests/test_database_guard.py::test_uvicorn_refuses_invalid_database_without_traceback[text_file]
4 failed, 21 deselected, 1 warning in 21.80s
```

Causes : `AttributeError: module 'app.db' has no attribute 'DatabaseRefusedError'`, `ERROR:    Traceback (most recent call last):` dans la sortie d'erreur (fichier texte et dossier), et serveur démarré sur la base étrangère (« Application startup complete », délai de 20 s dépassé).

Sur la branche :

```text
PASSED tests/test_database_guard.py::test_foreign_notes_database_is_refused_without_write
PASSED tests/test_database_guard.py::test_uvicorn_refuses_invalid_database_without_traceback[directory]
PASSED tests/test_database_guard.py::test_uvicorn_refuses_invalid_database_without_traceback[foreign_db]
PASSED tests/test_database_guard.py::test_uvicorn_refuses_invalid_database_without_traceback[text_file]
4 passed, 21 deselected, 1 warning in 2.56s
```

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | `test_foreign_notes_database_is_refused_without_write` : table `notes`, une ligne fictive, `user_version` 0 → `DatabaseRefusedError` (définie dans `app.db`, `test_database_refused_error_is_defined_in_app_db`) ; SHA-256 identique, dossier inchangé |
| 2 | oui | `test_uvicorn_refuses_invalid_database_without_traceback[text_file|directory|foreign_db]` : vrai `python -m uvicorn app.main:app --host 127.0.0.1 --port <libre>`, arrêt en moins de 20 s, code non nul (3), sortie d'erreur avec « Démarrage refusé : … » et la cause, sans `Traceback` |
| 3 | oui | mêmes tests : empreinte SHA-256 du fichier, et contenu récursif du dossier parent et du dossier visé, identiques avant et après (aucun `-journal`, `-wal` ni `-shm`) |
| 4 | oui | `test_database_newer_than_code_is_refused_without_write`, `test_application_version_with_missing_table_is_refused[booking|booking_resource|resource|user|user_session]`, `test_version_zero_with_only_a_view_is_refused`, `test_refusal_messages_are_distinct` (3 messages distincts) |
| 5 | oui | `test_new_databases_are_accepted_and_start[absent|zero_byte|empty_sqlite]` (5 tables, `user_version` = dernière migration, 3 comptes) ; `test_uvicorn_starts_on_zero_byte_file` ; `test_existing_application_database_keeps_every_row` (nombre de lignes de chacune des 5 tables identique avant et après le démarrage) |
| 6 | oui | `tests/test_database.py::test_existing_foreign_database_is_not_reset` et `::test_database_newer_than_code_is_refused` attendent `DatabaseRefusedError` et vérifient toujours les données et `user_version` ; `tests/test_startup.py::test_uvicorn_serves_health_on_localhost` vert |
| 7 | oui | `README.md`, sous-section « Contrôle de la base au démarrage » dans « Comptes et ressources de démonstration » : tableau des bases acceptées et refusées, message réel affiché |
| 8 | oui (en local) | `python -m pytest -q` : 695 passed, dont `tests/test_specification.py` ; `--junitxml` produit. CI non modifiée ; son résultat est lu sur la pull request. Rapport poussé |

## Écarts par rapport au prompt de session

- Refus supplémentaires, dans l'esprit de la règle Q5 (« tout autre cas ») : `user_version` négative (`invalid_version`), chemin qui n'est pas un fichier ordinaire (`not_regular_file`), fichier illisible (`unreadable`), base WAL avec modifications en attente (`pending_wal`), base neuve impossible à créer (`cannot_create`).
- Les objets internes `sqlite_*` (par exemple `sqlite_stat1`) ne comptent pas comme objets de schéma.
- Aucun utilitaire de lancement commun n'a été factorisé : `tests/test_startup.py` et `tests/conftest.py` sont inchangés, et `tests/test_database_guard.py` a ses propres `free_port` et `uvicorn_command`.

## Non vérifié / hypothèses

- Le comportement d'arrêt sans trace a été vérifié par exécution sur uvicorn 0.58.0 et Starlette 1.11.2, et par lecture du source pour uvicorn 0.30.0. Il n'a pas été exécuté sur les versions intermédiaires de uvicorn ni de Starlette autorisées par `requirements.txt`.
- Les autres serveurs ASGI (hypercorn…) n'ont pas été essayés : seul uvicorn est documenté.

## Problèmes rencontrés

- `mode=ro` crée `-wal` et `-shm` sur une base en WAL, et échoue sur un journal chaud. Les deux cas sont traités par `immutable=1` (voir plus haut).

## Prochaine étape

Recette de la session 14 (`sessions/14-controle-de-la-base-au-demarrage.recette.md`).
