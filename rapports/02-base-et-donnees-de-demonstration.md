# Rapport — Session 02 : Schéma SQLite, migrations et données de démonstration

## État à la fin de la session

Terminée (passe n° 1). Les livrables sont sur la branche `session/02-schema-sqlite-migrations-et-donnees-de-d`, en pull request brouillon vers `main`. `python -m pytest` : 101 tests verts en local sous Python 3.12 (25 avant la session).

## Ce qui a été fait

- `app/db/__init__.py` :
  - `connect` : crée le dossier parent, délai d'attente de verrou de 5 s, `PRAGMA foreign_keys = ON` sur chaque connexion (avec une vérification qui lève une erreur si la valeur n'est pas `1`), `row_factory = sqlite3.Row`, mode `autocommit=True` de `sqlite3` (Python 3.12) ;
  - `transaction` : `BEGIN IMMEDIATE` / `COMMIT`, `ROLLBACK` sur erreur ;
  - moteur de migrations : fichiers `app/db/migrations/NNNN_nom.sql` numérotés sans trou, chacun appliqué dans sa propre transaction avec ses données associées et le nouveau `PRAGMA user_version`. La version est relue sous verrou (deux démarrages simultanés n'appliquent qu'une fois). Le moteur refuse une base plus récente que le code, une migration qui termine elle-même la transaction et un jeu de fichiers incohérent ;
  - `format_utc` : format fixe `AAAA-MM-JJTHH:MM:SSZ`.
- `app/db/migrations/0001_schema_initial.sql` : tables `user`, `user_session`, `resource`, `booking`, `booking_resource` avec les colonnes prévues par la session, clés étrangères `ON DELETE RESTRICT`, contraintes `CHECK` (rôles, types, états, `end_utc > start_utc`, format UTC des bornes, cohérence `status`/`archived_at` et `status`/`cancelled_at`/`cancelled_by`, capacité ≥ 1) et déclencheur `booking_resource_no_overlap` (intervalle `[début, fin)`, réservations `annulee` ignorées, erreur `booking_overlap`).
- `app/db/seed.py` : 2 membres, 1 administrateur, 3 salles (avec `usage_info`) et 3 équipements, noms marqués « Démo », empreintes `scrypt` précalculées. Insertion dans la transaction de la migration `0001`, donc seulement sur une base neuve.
- `app/passwords.py` : `hash_password` / `verify_password`, `hashlib.scrypt` (n=2^14, r=8, p=1, sel aléatoire de 16 octets, paramètres écrits dans l'empreinte), comparaison par `hmac.compare_digest`. Une empreinte mal formée ou aux paramètres démesurés renvoie `False`.
- `app/main.py` : initialisation de la base dans le cycle de vie (`lifespan`), chemin exposé dans `app.state.db_path`.
- `tests/conftest.py` : fixture `client` inchangée dans son nom et son rôle ; ajout de `fixed_clock`, `initialized_db` et `db`.
- Tests : `tests/test_database.py`, `tests/test_seed.py`, `tests/test_passwords.py`, compléments dans `tests/test_startup.py` (fichier de base créé par le vrai serveur uvicorn).
- README : comptes et ressources de démonstration, règle de non-réinitialisation, suppression manuelle de `data/atelier.db` pour repartir de zéro.

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | `test_init_on_missing_file_creates_tables_and_sets_version`, `test_startup_creates_database_file`, `test_uvicorn_serves_health_on_localhost` (tables exactes, `user_version = 1`) |
| 2 | oui | `test_new_database_has_three_accounts`, `test_new_database_has_six_active_resources`, `test_accounts_match_readme`, `test_resources_match_readme` |
| 3 | oui | `test_second_startup_creates_no_row_and_keeps_booking` (compte les lignes des 5 tables avant et après le second démarrage, contenu identique), `test_init_db_twice_applies_nothing` |
| 4 | oui | `test_every_connection_enables_foreign_keys`, `test_init_db_connections_enable_foreign_keys`, `test_deleting_referenced_user_raises`, `test_deleting_referenced_resource_raises`, `test_deleting_referenced_booking_raises` |
| 5 | oui | `test_trigger_refuses_overlap_on_same_resource`, `test_trigger_accepts_adjacent_intervals`, `test_trigger_ignores_cancelled_bookings` ; sans le déclencheur, 2 tests échouent (essai manuel de mutation) |
| 6 | oui | `tests/test_passwords.py` (dont `test_verify_uses_compare_digest`), `test_stored_hashes_verify_readme_passwords`, `test_passwords_absent_from_app_and_database` ; `grep -rqF <mot de passe> app/ <base créée>` rend le code 1 pour les 3 mots de passe |
| 7 | oui | `test_failing_migration_leaves_version_and_data_unchanged` (migration fictive `0002` qui crée une table, modifie et supprime des lignes puis échoue : `user_version` reste 1, données et tables inchangées), `test_failing_initial_migration_leaves_new_database_empty` |
| 8 | oui | `python -m pytest` : 101 passed en local ; `tests/test_specification.py` vert ; CI de la pull request : voir l'état des vérifications de la PR ; ce rapport est poussé |

## Écarts par rapport au prompt de session

- Contraintes `CHECK` ajoutées au-delà de la liste des colonnes (format UTC fixe des bornes, cohérence des champs d'archivage et d'annulation, capacité ≥ 1). Elles figent des invariants utiles au déclencheur et aux sessions 04, 07 et 08 ; elles ne fixent aucune limite de longueur de texte (laissées à la validation de l'API).
- Connexions en mode `autocommit=True` : les sessions suivantes ouvrent leurs transactions avec `app.db.transaction` (`BEGIN IMMEDIATE`).

## Non vérifié / hypothèses

- Aucun élément non vérifié : seules la bibliothèque standard (`sqlite3`, `hashlib.scrypt`, `hmac`) et les dépendances existantes sont utilisées ; le comportement a été vérifié par les tests sous Python 3.12.16 et SQLite 3.40.1 en local.
- Hypothèse : le déclencheur ne couvre que l'insertion dans `booking_resource`, comme le prévoit la session. La remise à l'état `confirmee` d'une réservation annulée ou la modification de ses bornes n'est pas contrôlée par la base.

## Problèmes rencontrés

Aucun.

## Prochaine étape

Recette de la session 02, puis session 03 (authentification et sessions), qui utilisera `user_session`, `app.passwords.verify_password` et `app.db.connect`.
