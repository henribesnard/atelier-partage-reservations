# Rapport de recette — Session 02 : Schéma SQLite, migrations et données de démonstration

## État à la fin de la recette

**Verdict : VALIDÉE AVEC RÉSERVES.** Les 8 critères d'acceptation sont atteints, chacun vérifié à la main et non seulement par les tests du développeur. La suite rejouée dans un venv vierge passe : **101 tests, 0 échec** (Python 3.12.16, SQLite 3.40.1, fastapi 0.168.4, pytest 8.4.2 — versions constatées). La CI est verte sur le commit de tête `1940e8c39a27caf12b78aa1665e1af9f177e3576` de la branche (check-run « Tests Python 3.12 » : `completed`/`success` ; run 51574000374 ; artefact nommé `junit` listé pour ce run, 2119 o, non expiré). Trois réserves, aucun défaut bloquant : le déclencheur anti-chevauchement ne couvre pas les `UPDATE` sur `booking` (risque N1 confirmé, défaut D1 majeur), la contrainte GLOB des bornes accepte des dates calendrier impossibles (D2 mineur), et un fichier corrompu revendiquant `user_version = 1` démarre silencieusement sans schéma (D3 mineur).

Recette menée depuis le dépôt propre sur la branche `session/02-schema-sqlite-migrations-et-donnees-de-d` (commit `1940e8c39a27caf12b78aa1665e1af9f177e3576`, PR #3 ouverte en brouillon). Environnement rejoué comme la checklist l'indique : `python -m venv .venv`, `. .venv/bin/activate`, `python -m pip install -r requirements-dev.txt`. Aucun fichier de code modifié : seul ce rapport est poussé.

## Ce qui a été fait

- Installation rejouée dans un venv vierge du dépôt : aucune erreur.
- Checklist déroulée intégralement : `python -m pytest -q` → 101 passed ; base neuve et redémarrage testés avec un **vrai serveur uvicorn** sur `ATELIER_DB_PATH=/tmp/r02.db` (health `200 {"status":"ok"}`, arrêt, redémarrage) ; grep des trois mots de passe du README dans `app/` et dans le fichier SQLite créé.
- CI lue par l'API GitHub : PR #3 ouverte sur la branche ; check-run du commit de tête `success` ; artefact `junit` présent pour le run 51574000374.
- Chaque critère vérifié à la main en SQL direct contre une base initialisée par `app.db.init_db` (pas seulement via les tests livrés) : tables et `user_version`, clés étrangères et `RESTRICT`, déclencheur (formulation exacte du critère 5), migration fictive en échec, comptes/ressources README vs base.
- Essais hors checklist : risques déclarés N1 à N4 éprouvés un par un, plus perte/corruption de données (fichier illisible, base étrangère, base « future », crash au milieu d'une transaction, deux serveurs simultanés) et entrées inattendues (vides, très longues, accents, doublons, formats invalides). Voir « Essais hors checklist ».

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | Vrai uvicorn sur `/tmp/r02.db` absent : 5 tables exactement (`user`, `user_session`, `resource`, `booking`, `booking_resource`) et `PRAGMA user_version` = 1 ; complément à la main : `init_db` sur un chemin à 3 dossiers parents absents crée tout, `applied == [1]` ; tests `test_init_on_missing_file_creates_tables_and_sets_version`, `test_startup_creates_database_file`, `test_uvicorn_serves_health_on_localhost` verts |
| 2 | oui | Requête de la checklist sur `/tmp/r02.db` : `(1,)`, `[('administrateur', 1), ('membre', 2)]`, `[('equipement', 3), ('salle', 3)]` ; comparaison manuelle README vs base : comptes et ressources identiques, noms marqués « Démo »/fictifs, 3 mots de passe distincts ; tests `test_new_database_has_three_accounts`, `test_accounts_match_readme`, `test_resources_match_readme` verts |
| 3 | oui | Réservation insérée entre deux démarrages réels d'uvicorn sur `/tmp/r02.db` : après le second démarrage, `user_version` = 1, counts inchangés (`user` 3, `resource` 6, `booking` 1, `booking_resource` 1, `user_session` 0) et la réservation conservée intacte ; test `test_second_startup_creates_no_row_and_keeps_booking` vert |
| 4 | oui | À la main sur 3 connexions `app.db.connect` : `PRAGMA foreign_keys` = `[1, 1, 1]` ; `DELETE` d'un `user` référencé par un booking, d'une `resource` référencée, d'un `booking` référencé → `sqlite3.IntegrityError` (FOREIGN KEY constraint failed) à chaque fois ; tests `test_every_connection_enables_foreign_keys`, `test_deleting_referenced_*` verts |
| 5 | oui | À la main : `[09:30,10:00)` confirmée puis `[10:00,10:30)` **acceptée** (intervalle semi-ouvert) ; chevauchement `[09:45,10:15)` **refusé** (`booking_overlap`) ; réservation `annulee` sur créneau pris insérée, puis `confirmee` sur le même créneau acceptée, et une seconde `confirmee` chevauchante refusée ; tests `test_trigger_refuses_overlap_on_same_resource`, `test_trigger_accepts_adjacent_intervals`, `test_trigger_ignores_cancelled_bookings` verts |
| 6 | oui | `grep -rn -F <chaque mot de passe du README> app/` → rc 1 (aucune occurrence) ; `grep -a -c -F <mdp> /tmp/r02.db` (et `-journal`/`-wal`/`-shm`) → 0 ; recherche dans tout le dépôt hors README/tests/sessions → rien ; empreintes en base au format `scrypt$n=16384,r=8,p=1$…` ; `verify_password(mdp README, empreinte)` = True pour les 3 comptes et False pour un mot de passe altéré ; `hmac.compare_digest` confirmé par `test_verify_uses_compare_digest` |
| 7 | oui | Refait à la main : répertoire de migrations copié + `0002_echec.sql` (crée une table, modifie et supprime des lignes, puis échoue) → `apply_migrations` lève `OperationalError`, `in_transaction` = False après, `user_version` reste 1, counts et noms de ressources identiques, table fictive absente ; second `init_db` échoue pareil sans rien changer ; tests `test_failing_migration_leaves_version_and_data_unchanged`, `test_failing_initial_migration_leaves_new_database_empty` verts |
| 8 | oui | `python -m pytest -q` → **101 passed** en local, `tests/test_specification.py` vert, XML JUnit local : 101 testcases 0 échec ; API GitHub : check-run « Tests Python 3.12 » du commit `1940e8c` `completed`/`success`, run 51574000374 `success`, artefact `junit` listé (non expiré) ; rapport de développement `rapports/02-base-et-donnees-de-demonstration.md` présent et poussé (commit `1940e8c`) |

## Essais hors checklist

| Essai | Résultat | Risque éprouvé |
| --- | --- | --- |
| N1 : `UPDATE booking SET status='confirmee', cancelled_at=NULL, cancelled_by=NULL` sur une réservation annulée chevauchant une confirmée | **Accepté** : la requête de comptage trouve alors 2 paires de réservations confirmées qui se chevauchent sur la même ressource. Le déclencheur `BEFORE INSERT ON booking_resource` ne voit pas les `UPDATE`. | N1 |
| N1 : `UPDATE booking SET start_utc/end_utc` pour faire chevaucher une réservation annulée puis la remettre `confirmee` | **Accepté** : chevauchement créé par modification des bornes. | N1 |
| N2 : chaque contrainte CHECK (rôle, type, statut, capacité ≥ 1, format UTC, `end_utc > start_utc`, cohérence archivage/annulation) | Toutes refusées avec `IntegrityError` (message de la contrainte citée). Mais la sonde `2030-99-99T99:99:99Z` est **acceptée** : le GLOB ne contrôle que la forme (chiffres), pas la validité calendrier. | N2 |
| N3 : `DELETE` par SQL direct d'un `user` et d'une `resource` jamais référencés | **Accepté** (retour aux counts de seed, aucune exception) : les `RESTRICT` ne protègent que les lignes référencées. Aucune route ne permet cela (seul `/api/v1/health` existe). | N3 |
| N4 : mode `autocommit=True` des connexions `app.db.connect` | Confirmé : `in_transaction` = False après un INSERT hors `transaction()`, ligne visible immédiatement depuis une seconde connexion ; dans `transaction()` : `BEGIN IMMEDIATE` (`in_transaction` = True), COMMIT en sortie. | N4 |
| Perte/corruption : `ATELIER_DB_PATH` pointant sur un fichier texte existant | `init_db` lève `DatabaseError: file is not a database`, **fichier inchangé** (octets identiques avant/après) ; vrai uvicorn : exit 3, même erreur, fichier intact. | — |
| Perte/corruption : base étrangère valide (table `user` existe avec une donnée) | `init_db` lève `OperationalError: table user already exists` ; la donnée étrangère est conservée, `user_version` reste 0. La base existante n'est jamais réinitialisée. | — |
| Corruption : fichier SQLite valide avec `PRAGMA user_version = 1` mais aucun schéma | `init_db` renvoie `[]` **sans erreur** : le démarrage réussirait et servirait une base inutilisable (`no such table: user`). Atteignable uniquement par un fichier externe trafiqué (les migrations de l'app sont transactionnelles). Voir défaut D3. | — |
| `ATELIER_DB_PATH` étant un répertoire | `OperationalError: unable to open database file`, aucun fichier créé. | — |
| Base plus récente que le code (`user_version = 7`) | `MigrationError: base en version 7, plus récente que le code (1)` ; version et données conservées. | — |
| Exécutions simultanées : deux uvicorn réels sur la même base neuve (ports 8011/8012) | Tous deux `200 {"status":"ok"}`, aucune erreur dans les journaux ; seed appliqué **une seule fois** (`user_version` 1, 3 users, 6 resources). | — |
| Écriture interrompue : crash brutal (`os._exit`) au milieu d'une `transaction()` avec un INSERT en cours | À la réouverture : rollback complet (0 booking), `user_version` = 1, seed intact. Aucune donnée partielle. | — |
| Entrées inattendues (SQL direct) : login de 1 Mo, login vide, note de 500 000 caractères | Acceptés (aucune limite de longueur en base — laissée à la validation API des sessions 04/07, comme déclaré). Accents OK. | — |
| Doublons et formats invalides | Doublon de `login` refusé (UNIQUE) ; double liaison `(booking_id, resource_id)` refusée (PK composée) ; 7 formats de date invalides (`''`, sans heure, compact, `z` minuscule, avec millisecondes, chiffres isolés…) tous refusés par le GLOB. | — |
| Chemin par défaut | Sans `ATELIER_DB_PATH`, vrai uvicorn crée `<racine>/data/atelier.db` (`user_version` 1, 3 users) ; `git status` reste propre (`data/` ignoré) ; répertoire supprimé après l'essai. | — |

## Défauts

| Titre | Étapes | Attendu | Obtenu | Gravité |
| --- | --- | --- | --- | --- |
| D1 — Le déclencheur anti-chevauchement ne couvre pas les `UPDATE` sur `booking` (N1 confirmé) | Base initialisée ; insérer A `confirmee` `[09:00,09:30)` sur une salle et B `annulee` sur le même créneau ; exécuter `UPDATE booking SET status='confirmee', cancelled_at=NULL, cancelled_by=NULL WHERE id=B` (ou modifier `start_utc`/`end_utc` de B) | RG-03 : deux réservations `confirmee` ne peuvent jamais se chevaucher sur une même ressource ; refus par la base | L'`UPDATE` est accepté et crée un chevauchement de réservations confirmées (constaté en SQL direct). Aucune route livrée ne permet cet `UPDATE` aujourd'hui, mais toute route future modifiant `booking` (ré-confirmation, changement de bornes) passera outre. | majeur |
| D2 — La contrainte GLOB des bornes accepte des dates calendrier impossibles | `INSERT INTO booking … end_utc='2030-99-99T99:99:99Z'` | Refus d'un instant hors calendrier (le format fixe `AAAA-MM-JJTHH:MM:SSZ` implique des valeurs valides) | Accepté : le GLOB ne vérifie que la forme à chiffres. L'ordre lexicographique reste cohérent, donc le déclencheur n'est pas perturbé ; atteint seulement en SQL direct. | mineur |
| D3 — Un fichier corrompu revendiquant `user_version = 1` démarre silencieusement sans schéma | Créer un fichier SQLite vide, `PRAGMA user_version = 1`, lancer le serveur | Échec explicite au démarrage (schéma absent) ou réparation | `init_db` renvoie `[]` sans erreur ; le serveur démarre, `/api/v1/health` répond 200, mais toute requête métier échouera (`no such table: user`). Atteignable uniquement par un fichier externe trafiqué. | mineur |

Aucun défaut bloquant. D1 est la réserve principale : elle n'est pas déclenchable par l'API livrée (aucune route métier n'existe), mais l'invariant RG-03 n'est pas garanti au niveau de la base sur la voie `UPDATE` ; les sessions 07/08 devront soit n jamais modifier les bornes ni remettre `confirmee` une réservation annulée, soit ajouter (par nouvelle migration) un déclencheur sur `UPDATE booking`. D2 et D3 ne sont atteignables qu'en SQL direct et sont des cas de corruption externe.

## Écarts par rapport au prompt de session

Aucun côté livraison : la recette n'a modifié aucun fichier de code ; seul ce rapport est poussé. Les écarts déclarés par le développeur (contraintes CHECK ajoutées, connexions en `autocommit=True`) ont été éprouvés et sont conformes à sa déclaration (voir N2 et N4).

## Non vérifié / hypothèses

- Le contenu XML de l'artefact `junit` publié par la CI n'a pas été téléchargé (domaine des artefacts non joignable depuis le conteneur) ; l'existence, le nom et l'état non expiré de l'artefact ont été vérifiés par l'API GitHub, et le XML JUnit produit localement a été inspecté (101 testcases, 0 échec, 0 erreur).
- Les journaux des jobs de la CI n'ont pas été lus (domaine non joignable) ; seuls les check-runs et les runs ont été consultés par l'API.
- Les limites de longueur (nom 100, description 1 000, `usage_info` 500, note 500 caractères, hypothèses Q4-Q9) ne sont pas posées en base : elles restent à la charge de la validation API des sessions 04 et 07, comme déclaré par le développeur ; constaté en essai (login de 1 Mo et note de 500 000 caractères acceptés en SQL direct).

## Problèmes rencontrés

- Le conteneur de passe définit un proxy HTTP de sortie : `curl` vers `127.0.0.1` doit passer par `--noproxy '*'` (déjà contourné dans `tests/test_startup.py` via `ProxyHandler({})`).
- Un avertissement de dépréciation starlette/httpx apparaît à chaque exécution des tests ; il ne fait échouer aucun test.

## Prochaine étape

La session 03 (authentification et sessions) peut s'appuyer sur `app.db.connect`, `app.db.transaction` (`BEGIN IMMEDIATE`, les connexions étant en autocommit), `user_session` et `app.passwords.verify_password`. Traiter la réserve D1 avant toute route modifiant une réservation (sessions 07/08) : déclencheur sur `UPDATE booking` ou interdiction applicative de remettre `confirmee` / changer les bornes. D2 et D3 sont des suites facultatives (validation calendrier des bornes, contrôle de cohérence schéma/`user_version` au démarrage).
