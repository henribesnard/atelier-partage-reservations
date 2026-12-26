---
numero: "14"
titre: "Contrôle de la base au démarrage"
phase: "F"
environnement: "CLOUD"
complexite: 2
fichiers_declares:
  - "app/db/__init__.py"
  - "app/main.py"
  - "app/config.py"
  - "tests/conftest.py"
  - "tests/test_database.py"
  - "tests/test_database_guard.py"
  - "tests/test_startup.py"
  - "README.md"
criteres:
  1: "Un test reproduit les retours 2 et 8 : un fichier SQLite qui contient une table `notes` avec une ligne fictive et `user_version` 0 est refusé par `init_db` (erreur dédiée définie dans `app.db`), et l'empreinte SHA-256 du fichier est identique avant et après"
  2: "Un test reproduit le retour 3 : `python -m uvicorn app.main:app --host 127.0.0.1 --port <port libre>` lancé avec `ATELIER_DB_PATH` sur un fichier texte, sur un dossier, puis sur la base du critère 1, s'arrête en moins de 20 secondes avec un code de sortie non nul ; sa sortie d'erreur contient un message en français qui nomme la cause et ne contient pas `Traceback`"
  3: "Dans les trois cas du critère 2, le fichier refusé garde la même empreinte SHA-256, aucun fichier n'est ajouté dans son dossier (`-journal`, `-wal`, `-shm` compris) et le contenu du dossier visé est inchangé"
  4: "Sont refusés de même, chacun avec un message distinct : une base dont `user_version` dépasse la dernière migration connue, une base de `user_version` 1 à laquelle manque l'une des tables `user`, `user_session`, `resource`, `booking` ou `booking_resource`, et une base de `user_version` 0 qui contient déjà un objet de schéma"
  5: "Sont acceptés et démarrent : un fichier absent, un fichier vide de 0 octet et une base SQLite sans objet de schéma avec `user_version` 0 (les cinq tables, la dernière `user_version` et les 3 comptes de démonstration sont créés) ; une base de l'application existante garde ses réservations (test qui compte les lignes de chaque table avant et après)"
  6: "`test_existing_foreign_database_is_not_reset` et `test_database_newer_than_code_is_refused` de `tests/test_database.py` attendent la nouvelle erreur et vérifient toujours que les données et `user_version` sont inchangés ; `test_uvicorn_serves_health_on_localhost` de `tests/test_startup.py` reste vert"
  7: "Le README décrit, dans la section qui présente la base, les bases acceptées et refusées et le message affiché au démarrage refusé"
  8: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/14-controle-de-la-base-au-demarrage.md` poussé"
recette: "sessions/14-controle-de-la-base-au-demarrage.recette.md"
---

# Session 14 — Contrôle de la base au démarrage

## Objectif

Corriger les retours 2, 3 et 8 : au démarrage, l'application vérifie le fichier désigné par `ATELIER_DB_PATH` (ou `data/atelier.db`) avant d'y écrire. Une base neuve ou une base de l'application est acceptée ; tout autre fichier est refusé avec un message clair en français, sans trace Python et sans modifier le fichier.

## Références

- `spec/retours-01.md` : retours 2, 3 et 8.
- Spécification § 1 (installation et lancement locaux), § 6 (données), RG-08 (pas de réinitialisation d'une base existante).
- `sessions/critique.yaml` : question Q5 et son hypothèse.

## Décisions applicables

- Retours de `spec/retours-01.md` : un retour d'origine « porteur » complète la spécification et prime sur elle ; un retour d'origine « vérification finale » signale un écart à la spécification sans la modifier.
- Critique de la version 2 (`sessions/critique.yaml`) : questions Q1 à Q8 non bloquantes, tranchées par leur hypothèse à défaut tant que le porteur n'a pas répondu autrement dans `decisions/`. Vérifie dans `decisions/` qu'aucune réponse plus récente ne les remplace avant de commencer.
- Décisions du porteur de la version 1 (`decisions/2026-12-24-q1-rg-07-et-rg-08-se-contredisent-qui-peut-annuler-une.md`) : toujours valables, sauf la réservation d'une seule demi-heure, levée par le retour 10 (session 18 seulement).
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle, `textContent` et jamais `innerHTML`).
- Un test qui reproduit le défaut est écrit **avant** la correction : il échoue sur le code de `main` et passe après. Le rapport recopie la sortie de ce test sur `main` (échec) puis sur la branche (succès).

## Règle retenue (hypothèse Q5)

| Fichier désigné | Décision |
| --- | --- |
| absent, ou vide (0 octet), ou base SQLite sans aucun objet de schéma et `user_version` 0 | base neuve : migrations et données de démonstration appliquées comme aujourd'hui |
| `user_version` de 1 à la dernière migration connue, tables `user`, `user_session`, `resource`, `booking` et `booking_resource` présentes | base de l'application : migrations manquantes appliquées |
| tout autre cas (objet de schéma avec `user_version` 0, table de l'application manquante, `user_version` plus récente que le code, fichier qui n'est pas une base SQLite, dossier) | refus : aucune écriture, processus arrêté avec un code non nul et un message en français sur la sortie d'erreur, sans trace |

## À faire

1. Écrire d'abord les tests des critères 1 et 2 et constater leur échec sur `main`.
2. Dans `app/db/__init__.py`, une inspection en lecture seule (par exemple une connexion `file:…?mode=ro` en URI, à vérifier dans la documentation de `sqlite3`) qui classe le fichier avant tout `connect` en écriture, et une erreur dédiée qui porte le message français.
3. Dans `app/main.py`, faire en sorte qu'un refus arrête `python -m uvicorn app.main:app` sans trace. Un échec dans le cycle de vie (`lifespan`) fait afficher par uvicorn la trace puis « Application startup failed » : vérifie le comportement réel de la version d'uvicorn installée (`python -m pip show uvicorn`) et consigne dans le rapport le mécanisme retenu et ce qui a été vérifié.
4. Les tests qui lancent uvicorn suivent le modèle de `tests/test_startup.py` (port libre, `127.0.0.1`, délai borné).
5. Mettre à jour le README.

## Hors périmètre

Sauvegarde, réparation ou conversion d'une base refusée ; nouvelle migration de schéma (aucune n'est nécessaire).

## Tests et documentation existants à adapter

- `tests/test_database.py` : `test_existing_foreign_database_is_not_reset` (attend aujourd'hui `sqlite3.OperationalError`) et `test_database_newer_than_code_is_refused` (attend `MigrationError`) : adapter l'exception attendue, garder les vérifications de données et de `user_version`.
- `tests/test_startup.py` et `tests/conftest.py` : seulement si un utilitaire de lancement commun est factorisé.
- `README.md` : section « Comptes et ressources de démonstration » (configuration de la base).

## Critères d'acceptation

1. Un test reproduit les retours 2 et 8 : un fichier SQLite qui contient une table `notes` avec une ligne fictive et `user_version` 0 est refusé par `init_db` (erreur dédiée définie dans `app.db`), et l'empreinte SHA-256 du fichier est identique avant et après
2. Un test reproduit le retour 3 : `python -m uvicorn app.main:app --host 127.0.0.1 --port <port libre>` lancé avec `ATELIER_DB_PATH` sur un fichier texte, sur un dossier, puis sur la base du critère 1, s'arrête en moins de 20 secondes avec un code de sortie non nul ; sa sortie d'erreur contient un message en français qui nomme la cause et ne contient pas `Traceback`
3. Dans les trois cas du critère 2, le fichier refusé garde la même empreinte SHA-256, aucun fichier n'est ajouté dans son dossier (`-journal`, `-wal`, `-shm` compris) et le contenu du dossier visé est inchangé
4. Sont refusés de même, chacun avec un message distinct : une base dont `user_version` dépasse la dernière migration connue, une base de `user_version` 1 à laquelle manque l'une des tables `user`, `user_session`, `resource`, `booking` ou `booking_resource`, et une base de `user_version` 0 qui contient déjà un objet de schéma
5. Sont acceptés et démarrent : un fichier absent, un fichier vide de 0 octet et une base SQLite sans objet de schéma avec `user_version` 0 (les cinq tables, la dernière `user_version` et les 3 comptes de démonstration sont créés) ; une base de l'application existante garde ses réservations (test qui compte les lignes de chaque table avant et après)
6. `test_existing_foreign_database_is_not_reset` et `test_database_newer_than_code_is_refused` de `tests/test_database.py` attendent la nouvelle erreur et vérifient toujours que les données et `user_version` sont inchangés ; `test_uvicorn_serves_health_on_localhost` de `tests/test_startup.py` reste vert
7. Le README décrit, dans la section qui présente la base, les bases acceptées et refusées et le message affiché au démarrage refusé
8. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/14-controle-de-la-base-au-demarrage.md` poussé

Le rapport de fin de session est `rapports/14-controle-de-la-base-au-demarrage.md`, d'après `rapports/MODELE.md`.
