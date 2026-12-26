# Rapport — Session 14 (recette) : Contrôle de la base au démarrage

## État à la fin de la session

Recette terminée. Verdict : **VALIDÉE AVEC RÉSERVES**.

Les huit critères d'acceptation sont atteints, chacun vérifié par moi-même (commande ou test exécuté dans ce conteneur, pas repris du rapport de développement). Un défaut mineur a été trouvé : la fenêtre de course entre l'inspection en lecture seule et l'ouverture en écriture (risque déclaré N1) est réelle et confirmée par essai — un processus concurrent qui remplacerait le fichier dans cette fenêtre ferait appliquer les migrations sur une base étrangère. Aucun critère bloquant n'est en échec. Commit recetté : `bd3ed53` (branche `session/14-controle-de-la-base-au-demarrage`, PR #14). La recette n'a modifié aucun fichier de code, de test ni de documentation : seul ce rapport est poussé.

## Ce qui a été fait

### Environnement propre et reproduction sur `main`

```bash
$ git checkout session/14-controle-de-la-base-au-demarrage   # bd3ed53, à jour d'origin
$ python3 -m venv .venv && . .venv/bin/activate
$ python -m pip install -r requirements-dev.txt               # sans erreur
$ python -m pip show uvicorn starlette fastapi
uvicorn 0.58.0 / starlette 1.11.2 / fastapi 0.168.5          # Python 3.12.16
$ python -m pytest -q --junitxml=/tmp/r14-junit.xml
695 passed, 1 warning in 39.36s                             # XML JUnit : tests=695, failures=0, errors=0, skipped=0

# Reproduction sur main (worktree) :
$ git worktree add /tmp/r14-main origin/main && cp tests/test_database_guard.py /tmp/r14-main/tests/
$ (cd /tmp/r14-main && python -m pytest -q tests/test_database_guard.py)
19 failed, 6 passed in 22.49s                               # les 6 verts sont les cas « acceptés »
```

La reproduction est conforme : sur `main`, les tests des retours 2, 3 et 8 échouent (absence de `DatabaseRefusedError`, trace `Traceback` affichée, serveur qui démarre sur la base étrangère), et ils passent tous sur la branche (`25 passed` pour `tests/test_database_guard.py` seul).

### Checklist `sessions/14-controle-de-la-base-au-demarrage.recette.md`

| N° | Vérification | Résultat |
| --- | --- | --- |
| 1 | Reproduction sur `main` | Conforme : 19 échecs sur `origin/main` avec `tests/test_database_guard.py` copié, 25/25 verts sur la branche. |
| 2 | Base étrangère (`notes`, `user_version` 0) | Conforme : `ATELIER_DB_PATH=/tmp/r14-essais/etr/etr.db python -m uvicorn app.main:app --host 127.0.0.1 --port 8123` s'arrête en 0,5 s, code 3, stderr = « Démarrage refusé : la base contient déjà 1 objet(s) de schéma … », aucun `Traceback`, SHA-256 identique avant/après (`ddd1fdeb…`), aucun fichier ajouté dans le dossier. Aucun « Uvicorn running on » : le serveur n'écoute jamais. |
| 3 | Fichier texte et dossier | Conforme : `notes.txt` → code 3, « le fichier n'est pas une base SQLite » ; dossier → code 3, « le chemin désigne un dossier, pas un fichier de base » ; deux messages distincts, aucun `Traceback`, empreintes et contenus de dossier inchangés. |
| 4 | Autres refus | Conforme : `python -m pytest -v tests/test_database_guard.py` — `newer_version`, `missing_tables` (les 5 tables testées une à une), objet de schéma avec `user_version` 0 (table ou vue), `test_refusal_messages_are_distinct` : 25/25 verts. |
| 5 | Bases acceptées | Conforme : lancement réel sur chemin absent, fichier 0 octet, base SQLite vide — `curl --noproxy '*' http://127.0.0.1:<port>/api/v1/health` renvoie `{"status":"ok"}` [200] dans les trois cas ; chacune recoit les 5 tables, `user_version` 1, les 3 comptes (`admin`, `membre1`, `membre2`) ; second démarrage sur la même base : health 200, données conservées. |
| 6 | Tests existants | Conforme : `python -m pytest -q tests/test_database.py tests/test_startup.py tests/test_specification.py` → 48 passed ; `git diff origin/main...HEAD -- tests/test_database.py` montre que `test_existing_foreign_database_is_not_reset` et `test_database_newer_than_code_is_refused` attendent `DatabaseRefusedError` (`foreign_schema` / `newer_version`) et vérifient toujours données et `user_version` inchangés ; `tests/test_startup.py` et `tests/conftest.py` non modifiés. |
| 7 | README | Conforme : sous-section « Contrôle de la base au démarrage » dans « Comptes et ressources de démonstration > Configuration » — tableau des bases acceptées/refusées, message réel affiché, causes listées. L'ordre des sections du README est inchangé (Pré-requis, Installation, Lancement, Comptes…, Interface, Tests, Limites, API). |
| 8 | CI | Conforme : check-runs du commit `bd3ed5349d74…` (API GitHub) : « Tests Python 3.12 », `completed`, `success` (run 51933638942) ; artefacts de cette run : `junit`, 10 307 octets, non expiré (vu via l'API `actions/runs/…/artifacts`) ; `.github/workflows/ci.yml` non modifié par la branche et publie `junit` avec `if-no-files-found: error` ; rapport de développement `rapports/14-controle-de-la-base-au-demarrage.md` présent (commit `bd3ed53`). Suite locale : 695 passed dont `tests/test_specification.py`. |

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | `pytest tests/test_database_guard.py::test_foreign_notes_database_is_refused_without_write` vert ; vérifié à la main : `init_db` lève `DatabaseRefusedError` (définie dans `app.db`, test `test_database_refused_error_is_defined_in_app_db`) sur une base `notes` à `user_version` 0, SHA-256 identique avant/après. Échoue sur `main` (reproduction ci-dessus). |
| 2 | oui | Lancements réels uvicorn sur fichier texte, dossier et base `notes` : arrêt en ~0,5 s (< 20 s), code 3, message français nommant la cause sur stderr, zéro occurrence de `Traceback` (stdout et stderr) — tests `test_uvicorn_refuses_invalid_database_without_traceback[text_file|directory|foreign_db]` verts. |
| 3 | oui | Mêmes lancements : SHA-256 du fichier cible identique, contenu récursif du dossier inchangé (pas de `-journal`, `-wal`, `-shm`) — critères couverts par les mêmes tests et vérifiés à la main (`ls` + `sha256sum` avant/après). |
| 4 | oui | `pytest -v tests/test_database_guard.py` : `test_database_newer_than_code_is_refused_without_write`, `test_application_version_with_missing_table_is_refused[booking|booking_resource|resource|user|user_session]`, `test_version_zero_with_only_a_view_is_refused`, `test_refusal_messages_are_distinct` (3 messages distincts) — tous verts, fichiers inchangés. |
| 5 | oui | Lancements réels sur chemin absent / fichier 0 octet / base SQLite sans objet : health 200, 5 tables, `user_version` 1, 3 comptes ; relance : données conservées. Tests `test_new_databases_are_accepted_and_start[absent|zero_byte|empty_sqlite]`, `test_uvicorn_starts_on_zero_byte_file`, `test_existing_application_database_keeps_every_row` (compte les lignes des 5 tables avant/après) verts. |
| 6 | oui | `tests/test_database.py` : les deux tests attendent `DatabaseRefusedError` avec la bonne `reason` et vérifient données et `user_version` inchangés (lu dans le diff et exécuté : 48 passed avec `test_startup.py` + `test_specification.py`). |
| 7 | oui | README, sous-section « Contrôle de la base au démarrage » : tableau acceptées/refusées + exemple réel du message de refus (constaté identique à la sortie observée). |
| 8 | oui | 695 passed en local (XML JUnit 695/0/0/0) ; check-run CI `success` sur `bd3ed53` ; artefact `junit` listé via l'API GitHub (10 307 octets, non expiré) ; rapport de développement poussé. |

## Essais hors checklist

| # | Essai | Résultat | Risque |
| --- | --- | --- | --- |
| E1 | Fenêtre de course : un « autre processus » remplace le fichier entre l'inspection et l'ouverture en écriture (simulé en enveloppant `app.db.connect` dans un script jetable, fichier vide remplacé par une base `notes` à ce moment) puis `init_db` est appelé. | **Confirmé** : `init_db` poursuit, applique la migration 1 sur la base étrangère (tables de l'atelier ajoutées à côté de `notes`, `user_version` 0 → 1). Voir défaut D1. | N1 |
| E2 | Base WAL avec `-wal` non vide (connexion vivante) pointée par `ATELIER_DB_PATH`. | Refus `pending_wal`, dossier inchangé (y compris les fichiers du détenteur). | N2 |
| E3 | Base WAL étrangère bien fermée (pas de `-wal`) : inspection puis refus. | Refus `foreign_schema`, et l'inspection n'a créé aucun `-wal`/`-shm` (listing identique avant/après). | N2 |
| E4 | Base neuve en mode WAL avec `-wal` non vide. | Refus `pending_wal`, même pour une base « neuve » — conforme à ce que déclare le rapport de développement. | N2 |
| E5 | Base de l'application en mode WAL, bien fermée : second démarrage. | Acceptée, aucune migration réappliquée, 5 tables et 3 comptes conservés, `integrity_check` = ok. (`-wal`/`-shm` transitoires pendant l'ouverture en écriture, supprimés à la fermeture : normal pour une base WAL acceptée.) | N2 |
| E6 | `python -m uvicorn … --log-level critical` sur un fichier texte refusé. | Le message « Démarrage refusé : … » reste seul sur stderr (ligne `print` brute, sans préfixe de journal uvicorn), code 3, pas de `Traceback`, empreinte identique. | N3 |
| E7 | Plancher `uvicorn==0.30.0` (venv dédié, starlette 1.11.2, fastapi 0.168.5) lancé sur la base `notes` puis sur le fichier texte. | Même comportement exécuté : code 3, message français, zéro `Traceback`, SHA-256 identique. | N4 |
| E8 | Autre serveur ASGI : `hypercorn app.main:app` sur le fichier texte refusé. | Le message français est affiché et le fichier non modifié, mais hypercorn ajoute une trace complète (`LifespanFailureError`) et sort avec le code 0. Hors du périmètre documenté : la spec et le README ne documentent que `python -m uvicorn`. | N5 |
| E9 | Chemins exotiques : `ma base ?#%.db`, nom de 100 accents, symlink vers une base étrangère. | Refus `foreign_schema` correct dans les trois cas (l'encodage `as_uri` fonctionne), empreinte de la cible inchangée pour le symlink. | null |
| E10 | `/dev/null` et un FIFO comme `ATELIER_DB_PATH`. | Refus `not_regular_file` : aucune écriture sur un périphérique ou un tube. | null |
| E11 | Fichier en `chmod 000` ; base corrompue (magic + 500 octets aléatoires) ; fichier de 16 octets (magic seul) ; dossier parent en lecture seule avec fichier absent. | Refus dédiés : `unreadable`, `not_sqlite`, `not_sqlite`, `cannot_create` — aucun ne touche au fichier ni au dossier. | null |
| E12 | Base de l'application à laquelle on a ajouté une table étrangère `notes` (`user_version` 1, 5 tables présentes). | Acceptée, `notes` conservée, 3 comptes conservés — conforme à la règle retenue (Q5) : seules les tables manquantes comptent pour une base de l'application. | null |
| E13 | Deux uvicorn simultanés sur le même chemin absent. | Les deux servent health 200 ; seed appliqué une seule fois (3 users, `user_version` 1), `integrity_check` ok, aucun fichier parasite. | null |
| E14 | `kill -9` à 0,3 s pendant le premier démarrage, puis relance. | La relance démarre (health 200), base correcte (3 users, intégrité ok). Le kill a atterri avant la création du fichier ; le cas « journal chaud » est couvert par `test_application_database_with_hot_journal_is_accepted` (vert). | null |
| E15 | `ATELIER_DB_PATH` vide ou composé d'espaces → chemin par défaut ; valeur relative → résolue depuis le cwd (vérifié via `get_db_path()` sans lancer de serveur). | Conforme à la docstring de `app/config.py` et au README. | null |
| E16 | Comparaison croisée avec les sessions 12, 13, 15, 16, 17, 18, 19 : liste des tests ajoutés/modifiés par la branche (`tests/test_database_guard.py`, 2 tests de `tests/test_database.py`) croisée avec les fichiers déclarés et les critères de chaque session future. | Aucun chevauchement de fichiers de test (aucune session future ne déclare `test_database*.py`, `test_startup.py`, `conftest.py`, `app/main.py`, `app/db/__init__.py`, `app/config.py`) ; les tests ajoutés n'utilisent que `GET /api/v1/health`, les 5 tables du schéma, `user_version`, les 3 comptes de démonstration et des INSERT SQL directs — rien que les sessions futures promettent de changer (S18 promet explicitement « aucune migration de schéma »). Aucune assertion de type « route absente » ou « 405 ». Aucun défaut bloquant. | null |

## Défauts

### D1 — Fenêtre de course entre l'inspection en lecture seule et l'ouverture en écriture (mineur)

- **Étapes** : lancer `init_db` sur un fichier classé « base neuve » (ici un fichier de 0 octet) tout en remplaçant ce fichier par une base SQLite étrangère (table `notes`, `user_version` 0) au moment de l'ouverture de la connexion en écriture — simulé par un script jetable qui enveloppe `app.db.connect` ; rejoué tel quel, le remplacement par un autre processus dans la fenêtre réelle produit le même résultat.
- **Attendu** : refus sans écriture, ou re-vérification du classement sous le verrou d'écriture (`apply_migrations` relit bien `user_version` sous verrou, mais pas l'absence d'objets étrangers).
- **Obtenu** : `init_db` applique la migration 1 sur la base étrangère — les 5 tables de l'atelier sont créées à côté de `notes` et `user_version` passe à 1. Le fichier étranger est donc modifié, ce qui contredit l'esprit de RG-08 dans ce cas.
- **Gravité** : mineur. La fenêtre est étroite (entre `inspect_database` et `connect`, quelques millisecondes) et exige un processus concurrent écrivant exactement ce fichier au même moment ; l'usage documenté est un serveur local sur `127.0.0.1` (spec § 1). Aucun critère d'acceptation n'est en échec : les cas déterministes (critères 1 à 4) sont tous refusés sans écriture.

## Avis sur les risques déclarés

- **N1** : confirmé (E1, défaut D1). La relecture de `user_version` sous verrou ne couvre pas l'absence d'objets étrangers.
- **N2** : conforme, sans défaut. `-wal` non vide → `pending_wal` (même pour une base neuve), inspection WAL sans création de `-wal`/`-shm`, base de l'application WAL acceptée avec données conservées (E2 à E5).
- **N3** : confirmé tel que déclaré. Le message passe par `print` sur stderr : il reste visible avec `--log-level critical` mais n'est pas formaté comme une ligne de journal uvicorn (E6). Le critère 2 (message sur stderr, sans `Traceback`) est satisfait dans tous les cas.
- **N4** : vérifié par exécution sur uvicorn 0.58.0/starlette 1.11.2 (conteneur) **et** sur le plancher uvicorn 0.30.0 (venv dédié) : même arrêt sans trace (E7). Les versions intermédiaires entre 0.30.0 et 0.58.0 restent non exécutées.
- **N5** : essayé avec hypercorn (E8) : message affiché et fichier non modifié, mais trace complète et code de sortie 0. Seul uvicorn est documenté (spec § 1, README) ; hors périmètre promis, donc pas un défaut de cette session, mais à garder en tête si un autre serveur ASGI est un jour documenté.

## Écarts par rapport au prompt de session

Aucun écart de la recette. Ports 8123 à 8192 utilisés à la place de 8000 pour les essais en local. `curl` vers `127.0.0.1` nécessite `--noproxy '*'` dans ce conteneur (proxy de sortie) : les essais manuels l'utilisent, les tests utilisent `urllib` avec `ProxyHandler({})`.

## Non vérifié / hypothèses

- Contenu XML de l'artefact `junit` de la CI : non téléchargé (domaine des artefacts non joignable) ; présence, nom et taille vérifiés via l'API GitHub (`actions/runs/51933638942/artifacts` → `junit`, 10 307 octets, non expiré). Le XML local (`--junitxml`) a été produit et compte 695 tests, 0 échec.
- Versions d'uvicorn strictement intermédiaires entre 0.30.0 et 0.58.0 : non exécutées (plancher et version installée vérifiés par exécution).
- Le `kill -9` manuel (E14) a atterri avant la création du fichier ; le scénario « journal chaud » n'a pas été rejoué à la main, il est couvert par le test automatisé vert.

## Problèmes rencontrés

- Aucun problème bloquant. Le proxy de sortie du conteneur refuse `curl` vers une adresse IP directe (403 « adresse IP directe interdite ») : `--noproxy '*'` nécessaire pour joindre le serveur local à la main.

## Verdict

**VALIDÉE AVEC RÉSERVES** — huit critères atteints, aucun critère bloquant en échec, un défaut mineur (D1, fenêtre de course N1). Réserves : D1 ; portée du mécanisme d'arrêt sans trace limitée à uvicorn (N4 vérifié au plancher 0.30.0 et sur 0.58.0, N5 observé sur hypercorn avec trace et code 0, hors périmètre documenté) ; artefact `junit` vérifié par sa présence via l'API, pas par son contenu.
