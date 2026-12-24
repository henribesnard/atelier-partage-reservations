---
numero: "02"
titre: "Schéma SQLite, migrations et données de démonstration"
phase: "A"
depend_de:
  - "01"
environnement: "CLOUD"
complexite: 2
fichiers_declares:
  - "app/db/"
  - "app/passwords.py"
  - "app/main.py"
  - "app/config.py"
  - "README.md"
  - "tests/conftest.py"
  - "tests/test_startup.py"
  - "tests/test_database.py"
  - "tests/test_seed.py"
  - "tests/test_passwords.py"
criteres:
  1: "Sur un fichier absent, le démarrage crée les tables `user`, `user_session`, `resource`, `booking` et `booking_resource` et fixe `PRAGMA user_version` à `1`"
  2: "Une base neuve contient exactement 3 comptes (2 de rôle `membre`, 1 `administrateur`) et 6 ressources `active` (3 `salle`, 3 `equipement`), tous fictifs et listés dans le README"
  3: "Un second démarrage sur la même base ne crée aucune ligne et conserve une réservation insérée entre les deux démarrages (test qui compte les lignes de chaque table)"
  4: "`PRAGMA foreign_keys` renvoie `1` sur chaque connexion ouverte par `app.db` ; supprimer un `user`, une `resource` ou un `booking` référencé lève `sqlite3.IntegrityError`"
  5: "Le déclencheur SQL refuse une liaison `booking_resource` qui chevauche une réservation `confirmee` de la même ressource, accepte `[10:00, 10:30)` après `[09:30, 10:00)` et ignore les réservations `annulee`"
  6: "Les mots de passe sont des empreintes `hashlib.scrypt` salées vérifiées par `hmac.compare_digest` ; `grep` de chaque mot de passe du README ne trouve rien sous `app/` ni dans le fichier SQLite créé"
  7: "Une migration `app/db/migrations/NNNN_nom.sql` s'applique en transaction : un test montre qu'une migration fictive en échec laisse `user_version` et les données inchangés"
  8: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/02-base-et-donnees-de-demonstration.md` poussé"
recette: "sessions/02-base-et-donnees-de-demonstration.recette.md"
---

# Session 02 — Schéma SQLite, migrations et données de démonstration

## Objectif

Créer la base SQLite locale, son mécanisme de migration et les données de démonstration reproductibles, avec les garanties d'intégrité du § 6 (AC-02, socle de AC-05 à AC-07).

## Références

Spécification § 1 (initialisation sans réinitialisation), § 6 (tables, clés étrangères, empreintes), RG-01, RG-03, RG-09, RG-10, AC-02.

## Décisions applicables

- Décisions du porteur (critique v1) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur annule n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. Chaque réservation dure exactement 30 minutes, début et fin alignés sur les demi-heures entre 08 h 00 et 22 h 00, heure de Paris ; pas de réservation de plusieurs créneaux.
- Hypothèses retenues (Q4 à Q9 de `sessions/critique.yaml`) : `404` quand un membre vise la réservation d'autrui ; limites nom 100, description 1 000, `usage_info` 500, note 500 caractères ; période consultable de 31 jours au plus ; 100 réservations par page ; un seul champ d'usage `usage_info` ; AC-12 vérifié par tests sur le HTML servi puis au jalon H01 ; pas de gestion de comptes en v1 ; `GET /resources?include_archived=true` réservé à l'administrateur.
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle).

## À faire

1. `app/db/` : ouverture de connexion (`PRAGMA foreign_keys = ON` à chaque connexion, délai d'attente de verrou, création du dossier parent), migrations SQL numérotées suivies par `PRAGMA user_version`, chacune appliquée dans une transaction.
2. Migration `0001` — colonnes minimales à figer pour tout le plan (les sessions suivantes ne changent pas ce schéma sans nouvelle migration) :
   - `user` : `id`, `login` unique, `display_name`, `role` (`membre` ou `administrateur`), `password_hash`, `created_at` ;
   - `user_session` : `id`, `user_id`, `token_hash` unique (empreinte SHA-256 du jeton), `csrf_token`, `created_at`, `last_seen_at` ;
   - `resource` : `id`, `type` (`salle` ou `equipement`), `name`, `description`, `capacity` facultative, `usage_info` facultatif, `status` (`active` ou `archivee`), `created_at`, `archived_at` ;
   - `booking` : `id`, `user_id`, `start_utc`, `end_utc` (ISO 8601 UTC, contrainte `end_utc > start_utc`), `status` (`confirmee` ou `annulee`), `note` facultative, `created_at`, `updated_at`, `cancelled_at`, `cancelled_by` ;
   - `booking_resource` : `booking_id`, `resource_id`, clé primaire composée ;
   - clés étrangères de `booking` et `booking_resource` en `ON DELETE RESTRICT` ; déclencheur anti-chevauchement `[début, fin)` sur l'insertion dans `booking_resource`.
3. Données de démonstration insérées dans la même transaction que la migration initiale, donc seulement sur une base neuve : 2 membres, 1 administrateur, 3 salles (avec `usage_info`) et 3 équipements, noms manifestement fictifs. Les empreintes sont précalculées dans le code : aucun mot de passe en clair sous `app/`.
4. `app/passwords.py` : `hash_password` et `verify_password` avec `hashlib.scrypt` (sel aléatoire, paramètres écrits dans l'empreinte).
5. Brancher l'initialisation au démarrage de l'application (`app/main.py`, événement de cycle de vie) ; adapter `tests/conftest.py` pour fournir une base temporaire initialisée.
6. README : tableau des comptes de démonstration (identifiant, rôle, mot de passe fictif) et des ressources ; rappel que la base n'est jamais réinitialisée et que `data/atelier.db` se supprime à la main pour repartir de zéro.

## Hors périmètre

Routes d'authentification (03), routes métier, interface. Aucune route de suppression.

## Tests et documentation existants à adapter

- `tests/test_startup.py` (session 01) : il doit continuer à vérifier `200` sur `/api/v1/health` ; il peut en plus vérifier que le fichier de base temporaire est créé.
- `tests/conftest.py` (session 01) : la fixture `client` garde son nom et son comportement (base temporaire isolée).

## Critères d'acceptation

1. Sur un fichier absent, le démarrage crée les tables `user`, `user_session`, `resource`, `booking` et `booking_resource` et fixe `PRAGMA user_version` à `1`
2. Une base neuve contient exactement 3 comptes (2 de rôle `membre`, 1 `administrateur`) et 6 ressources `active` (3 `salle`, 3 `equipement`), tous fictifs et listés dans le README
3. Un second démarrage sur la même base ne crée aucune ligne et conserve une réservation insérée entre les deux démarrages (test qui compte les lignes de chaque table)
4. `PRAGMA foreign_keys` renvoie `1` sur chaque connexion ouverte par `app.db` ; supprimer un `user`, une `resource` ou un `booking` référencé lève `sqlite3.IntegrityError`
5. Le déclencheur SQL refuse une liaison `booking_resource` qui chevauche une réservation `confirmee` de la même ressource, accepte `[10:00, 10:30)` après `[09:30, 10:00)` et ignore les réservations `annulee`
6. Les mots de passe sont des empreintes `hashlib.scrypt` salées vérifiées par `hmac.compare_digest` ; `grep` de chaque mot de passe du README ne trouve rien sous `app/` ni dans le fichier SQLite créé
7. Une migration `app/db/migrations/NNNN_nom.sql` s'applique en transaction : un test montre qu'une migration fictive en échec laisse `user_version` et les données inchangés
8. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/02-base-et-donnees-de-demonstration.md` poussé

Le rapport de fin de session est `rapports/02-base-et-donnees-de-demonstration.md`, d'après `rapports/MODELE.md`.
