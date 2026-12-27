# Rapport de livraison 2 — v0.2.0

| Élément | Valeur |
| --- | --- |
| Commit livré | `7afb7f414be88cf7c3b7f978c4b5ec5665a2a0e7` |
| Tag | v0.2.0 |
| Plan | version 2 |
| Spécification | version 2 (c4397bd) |
| Sessions | 19 livrées, 0 abandonnées |
| Coût | 0.00 € |

## Vérification finale

Verdict : **validée** (modèle claude-sonnet-5-5).

## Fonctionnalités livrées

### 01 — Socle applicatif FastAPI, santé et format d'erreur (livrée)

- `python -m pip install -r requirements-dev.txt` dans un environnement Python 3.12 vierge installe `fastapi` et `uvicorn` (ligne `-r requirements.txt` en tête de `requirements-dev.txt`)
- `GET /api/v1/health` sans cookie renvoie `200` et exactement le corps `{"status": "ok"}`
- Un paramètre ou un corps JSON invalide renvoie `400` (jamais `422`) avec le corps `{"erreur": {"code": …, "message": …}}`, message en français, vérifié dans `tests/test_errors.py`
- Une route inconnue sous `/api/v1` renvoie `404` au même format d'erreur
- Une exception imprévue renvoie `500` avec un message générique et un `correlation_id` ; la trace n'apparaît que dans le journal, avec le même identifiant (test avec `caplog`)
- `tests/test_startup.py` lance `python -m uvicorn app.main:app --host 127.0.0.1` sur un port libre avec `ATELIER_DB_PATH` temporaire et obtient `200` sur `/api/v1/health` en moins de 20 secondes
- `app/config.py` lit `ATELIER_DB_PATH` (défaut `data/atelier.db`) ; `data/`, `.venv/` et `junit.xml` figurent dans `.gitignore`
- Le README et `docs/API.md` décrivent l'installation, le lancement sur `127.0.0.1`, les tests et le format d'erreur, sans proposer d'écoute sur `0.0.0.0`
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/01-socle-applicatif.md` poussé

### 02 — Schéma SQLite, migrations et données de démonstration (livrée)

- Sur un fichier absent, le démarrage crée les tables `user`, `user_session`, `resource`, `booking` et `booking_resource` et fixe `PRAGMA user_version` à `1`
- Une base neuve contient exactement 3 comptes (2 de rôle `membre`, 1 `administrateur`) et 6 ressources `active` (3 `salle`, 3 `equipement`), tous fictifs et listés dans le README
- Un second démarrage sur la même base ne crée aucune ligne et conserve une réservation insérée entre les deux démarrages (test qui compte les lignes de chaque table)
- `PRAGMA foreign_keys` renvoie `1` sur chaque connexion ouverte par `app.db` ; supprimer un `user`, une `resource` ou un `booking` référencé lève `sqlite3.IntegrityError`
- Le déclencheur SQL refuse une liaison `booking_resource` qui chevauche une réservation `confirmee` de la même ressource, accepte `[10:00, 10:30)` après `[09:30, 10:00)` et ignore les réservations `annulee`
- Les mots de passe sont des empreintes `hashlib.scrypt` salées vérifiées par `hmac.compare_digest` ; `grep` de chaque mot de passe du README ne trouve rien sous `app/` ni dans le fichier SQLite créé
- Une migration `app/db/migrations/NNNN_nom.sql` s'applique en transaction : un test montre qu'une migration fictive en échec laisse `user_version` et les données inchangés
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/02-base-et-donnees-de-demonstration.md` poussé

### 03 — Authentification, sessions et protection anti-CSRF (livrée)

- `POST /api/v1/auth/login` avec un compte de démonstration renvoie `200`, l'utilisateur (`id`, `login`, `display_name`, `role`) et un `csrf_token`, et pose le cookie `atelier_session` avec `HttpOnly`, `SameSite=Strict` et `Path=/`
- Un identifiant inconnu et un mauvais mot de passe renvoient tous deux `401` avec le même code `invalid_credentials` et le même message
- Le jeton de session vient de `secrets.token_urlsafe` ; seule son empreinte SHA-256 est stockée dans `user_session` (test qui lit la table)
- `GET /api/v1/auth/me` renvoie `401` sans cookie, avec un cookie inconnu ou après 8 heures d'inactivité (horloge injectée), et `200` sinon
- `POST /api/v1/auth/logout` renvoie `204`, supprime la ligne `user_session` et l'ancien cookie reçoit ensuite `401`
- Toute requête `POST` authentifiée sans en-tête `X-CSRF-Token` ou avec une valeur fausse renvoie `403` code `csrf_invalid` (vérifié sur `logout`)
- Les dépendances `current_user` et `require_admin` existent ; `require_admin` renvoie `403` code `forbidden` à un membre, quel que soit le contenu du corps envoyé
- Avec `caplog`, aucun mot de passe ni valeur de cookie n'apparaît dans les journaux d'une connexion réussie ou échouée
- `tests/conftest.py` fournit `member_client`, `other_member_client` et `admin_client`, déjà connectés et envoyant `X-CSRF-Token`
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/03-authentification-et-sessions.md` poussé

### 04 — API des ressources : consultation, création et archivage (livrée)

- `GET /api/v1/resources` renvoie `401` sans session et, pour un membre, les seules ressources `active` avec `id`, `type`, `name`, `description`, `capacity`, `usage_info`, `status`
- `GET /api/v1/resources?type=salle` (ou `equipement`) filtre par type ; un autre type renvoie `400`
- `GET /api/v1/resources?include_archived=true` renvoie aussi les ressources `archivee` à un administrateur et `403` à un membre
- `POST /api/v1/resources` par un administrateur renvoie `201` et une ressource `active` ; nom vide ou de plus de 100 caractères, description de plus de 1 000, `usage_info` de plus de 500, `usage_info` sur un `equipement`, capacité non entière ou inférieure à 1, ou champ inconnu renvoient `400`
- `POST /api/v1/resources/{id}/archive` par un administrateur renvoie `200` avec `status` `archivee` ; identifiant inconnu `404` ; ressource déjà archivée `409`
- Un membre reçoit `403` sur les deux routes `POST`, même s'il ajoute `"role": "administrateur"` au corps ou un en-tête inventé (AC-09)
- Après archivage, les lignes `booking` et `booking_resource` qui la référencent sont toujours présentes (test qui compte les lignes)
- Chaque erreur suit le format `{"erreur": {"code", "message"}}` sans trace ni requête SQL ; `docs/API.md` décrit les trois routes et leurs codes
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/04-api-ressources.md` poussé

### 05 — Règles de créneau et API de disponibilité (livrée)

- `app/timeslots.py` accepte un instant ISO 8601 avec décalage ou sans décalage (lu en `Europe/Paris`) et le convertit en UTC ; `2030-03-31T10:00` (passage à l'heure d'été) donne `2030-03-31T08:00:00+00:00`
- `validate_slot` refuse avec `400` et un code distinct : fin avant ou égale au début (`invalid_interval`), durée différente de 30 minutes (`invalid_duration`), bornes hors demi-heure (`slot_not_aligned`), début avant 08 h 00 ou fin après 22 h 00 heure de Paris (`outside_opening_hours`), début passé selon l'horloge injectée (`slot_in_past`) ; il accepte `21:30–22:00`
- `GET /api/v1/availability?start=…&end=…` renvoie `401` sans session ; pour un membre, `200` avec chaque ressource `active` (`id`, `name`, `type`) et ses intervalles `busy` (`start`, `end`) issus des seules réservations `confirmee`
- Le JSON de disponibilité ne contient aucune clé `user`, `user_id`, `display_name`, `login` ni `note` (test qui parcourt toutes les clés de la réponse)
- Les filtres `type=salle` / `type=equipement` et `resource_ids=1,2` restreignent la liste ; un identifiant inconnu ou archivé renvoie `404` code `resource_not_found`
- Une période inversée renvoie `400` et une période de plus de 31 jours renvoie `400` code `period_too_long`
- Les instants renvoyés sont en ISO 8601 avec le décalage de `Europe/Paris` (`+01:00` ou `+02:00`) ; une réservation `[11:30, 12:00)` n'apparaît pas dans la période `[12:00, 14:00)`
- Les tests ne dépendent pas de l'heure réelle : ils passent avec une horloge injectée fixée, quel que soit le moment d'exécution
- `app/web.py` et `app/bookings.py` existent, exposent chacun `register(app)` sans aucune route, et `app/main.py` appelle ces deux fonctions ; le test vérifie qu'une route ajoutée par un `register` remplacé (`monkeypatch`) est servie par l'application, sans figer la liste des routes
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/05-creneaux-et-disponibilite.md` poussé

### 06 — Interface : connexion et disponibilité (première tranche démontrable) (livrée)

- `GET /connexion` et `GET /disponibilite` renvoient `200` en `text/html` sans session et ne contiennent aucune donnée de réservation ; `GET /` redirige vers `/connexion`
- Chaque page servie contient `<html lang="fr">` et `<meta name="viewport" content="width=device-width, initial-scale=1">`
- Chaque `input`, `select` et `textarea` des pages a un `<label for>` associé et aucun élément n'a de `tabindex` positif (test avec `html.parser`)
- Après connexion réussie, le script redirige vers `/disponibilite` ; un échec affiche le message neutre de l'API dans une zone `aria-live`
- La page Disponibilité filtre par type (`salle`, `equipement`, tous) et par période (dates de début et de fin, 31 jours au plus) et affiche pour chaque ressource les demi-heures de 08 h 00 à 22 h 00 avec le texte « Libre » ou « Occupé », sans nom de réservant
- Les états chargement, liste vide, erreur réseau et session expirée affichent chacun un texte français distinct présent dans le HTML ou le script ; une réponse `401` renvoie vers `/connexion`
- Aucun fichier `app/static/*.js` n'utilise `innerHTML`, `outerHTML`, `insertAdjacentHTML` ni `document.write` (test qui lit les fichiers)
- Aucune règle CSS de `app/static/` ne fixe `width` ou `min-width` au-delà de `390px`, et la disponibilité est rendue en liste, pas en tableau horizontal (test qui lit les fichiers)
- La déconnexion appelle `POST /api/v1/auth/logout` avec `X-CSRF-Token` puis affiche `/connexion` ; le README décrit ces deux écrans
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/06-interface-connexion-et-disponibilite.md` poussé

### 07 — API de création atomique d'une réservation multi-ressources (livrée)

- `POST /api/v1/bookings` avec `resource_ids` (1 à 10 identifiants distincts), `start`, `end` et `note` facultative de 500 caractères au plus renvoie `201` et une seule réservation `confirmee` avec toutes ses ressources ; la base contient alors 1 ligne `booking` et autant de lignes `booking_resource` que de ressources
- Les règles de `validate_slot` (session 05) s'appliquent : chaque code `invalid_interval`, `invalid_duration`, `slot_not_aligned`, `outside_opening_hours`, `slot_in_past` est obtenu par un test sur cette route
- Une liste vide, un identifiant en double, une note de plus de 500 caractères ou un champ inconnu renvoient `400` ; un identifiant inconnu renvoie `404` ; une ressource archivée renvoie `409` code `resource_archived` avec ses identifiants
- Une ressource déjà réservée sur un créneau qui chevauche renvoie `409` code `booking_conflict` avec `details.resource_ids`, sans nom, identifiant d'auteur ni note de l'autre réservation
- Après un conflit sur une seule des ressources demandées, aucune ligne `booking` ni `booking_resource` n'a été ajoutée (test qui compte les lignes)
- Une exception provoquée après l'insertion de la première liaison (`monkeypatch`) ne laisse aucune ligne nouvelle en base
- Deux requêtes concurrentes sur la même ressource et le même créneau, lancées depuis deux fils et deux connexions synchronisés par `threading.Barrier`, donnent exactement un `201` et un `409` ; le test est répété 20 fois
- La vérification et l'écriture se font dans une transaction `BEGIN IMMEDIATE` ; une `sqlite3.IntegrityError` du déclencheur est traduite en `409` et non en `500`
- La route exige session et `X-CSRF-Token` (`401` et `403` testés) ; un administrateur réserve pour lui-même avec la même route ; avec `caplog`, la note envoyée n'apparaît dans aucun journal, y compris après une erreur `500` provoquée
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/07-api-creation-de-reservation.md` poussé

### 08 — API de consultation et d'annulation des réservations (livrée)

- `GET /api/v1/bookings` renvoie à un membre ses seules réservations (aucune de `other_member_client`), et à un administrateur celles de tous, avec pour chacune `id`, `start`, `end`, `status`, `note`, `resources` et, pour l'administrateur seulement, `user` (`id`, `display_name`)
- Les filtres `resource_id`, `start`/`end` (31 jours au plus) et `status` (`confirmee` ou `annulee`) restreignent la liste ; une valeur invalide ou une période trop longue renvoie `400`
- La réponse est paginée par 100 (`items`, `page`, `page_size`, `total`) ; avec 101 réservations, la page 2 contient 1 élément
- Un administrateur obtient avec `resource_id` les réservations d'une ressource archivée (AC-10)
- `POST /api/v1/bookings/{id}/cancel` par l'auteur avant le début renvoie `200` et `status` `annulee` ; après le début (horloge injectée) `409` code `booking_started` ; sur une réservation `annulee` `409` code `booking_not_confirmed`
- Un membre qui vise la réservation d'un autre membre ou un identifiant inexistant reçoit `404` code `booking_not_found`, à l'annulation comme au filtre
- Un administrateur annule la réservation de n'importe quel membre, y compris déjà commencée ou terminée, et reçoit `200` ; `cancelled_at` et `cancelled_by` sont renseignés
- Après annulation, les lignes `booking` et `booking_resource` existent toujours et le créneau libéré peut être réservé de nouveau (`201`)
- L'annulation exige session et `X-CSRF-Token` (`401` et `403` testés) ; `docs/API.md` décrit les deux routes et leurs codes
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/08-api-consultation-et-annulation.md` poussé

### 09 — Interface : parcours membre (nouvelle réservation, mes réservations) (livrée)

- `GET /nouvelle-reservation` et `GET /mes-reservations` renvoient `200` en `text/html`, avec `lang="fr"`, la balise `viewport` et un `<label for>` pour chaque champ (test avec `html.parser`)
- Le formulaire propose les ressources actives en cases à cocher dans un `fieldset` avec `legend`, une date (`type="date"`), une heure de début par pas de 30 minutes de 08:00 à 21:30, affiche la fin calculée (+30 minutes) et une note limitée par `maxlength="500"`
- Avant l'envoi, un résumé liste les ressources, la date, les heures et la note ; seul le bouton « Confirmer la réservation » du résumé appelle `POST /api/v1/bookings`
- Un `409` `booking_conflict` affiche les noms des ressources indisponibles, sans autre information sur les autres réservations ; un `201` affiche un message de succès et un lien vers « Mes réservations »
- « Mes réservations » sépare « À venir » et « Historique » et libelle chaque état par un texte : « Confirmée », « En cours », « Terminée », « Annulée »
- Le bouton « Annuler la réservation » n'est proposé que pour une réservation confirmée non commencée ; il demande une confirmation, puis affiche le succès ou le message d'erreur de l'API (`409` compris), jamais un succès après un échec
- Les états chargement, liste vide, conflit, erreur réseau et succès ont chacun un texte français distinct dans une zone `aria-live`
- Les contrôles de `tests/test_pages_connexion_disponibilite.py` (aucun `innerHTML`, aucune largeur CSS au-delà de `390px`, libellés) s'appliquent aussi aux nouvelles pages et restent verts
- La navigation commune donne accès à Disponibilité, Nouvelle réservation et Mes réservations depuis chaque page ; le README décrit le parcours membre
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/09-interface-parcours-membre.md` poussé

### 10 — Interface : parcours administrateur (livrée)

- `GET /administration` renvoie `200` en `text/html` avec `lang="fr"`, la balise `viewport` et un `<label for>` pour chaque champ ; connecté en membre, la page affiche « Accès réservé aux administrateurs » et aucune donnée
- Le lien « Administration » de la navigation n'apparaît que si `GET /api/v1/auth/me` renvoie le rôle `administrateur` ; un membre qui appelle les routes d'administration reçoit toujours `403` de l'API (test API rappelé dans `tests/test_pages_administration.py`)
- La vue des réservations liste celles de tous les membres avec le nom affiché de l'auteur, filtre par ressource (archivées comprises), période (31 jours au plus) et état, et pagine par 100
- Chaque réservation `confirmee` propose « Annuler la réservation » avec confirmation ; le résultat de l'API (succès ou `409`) est affiché tel quel
- Le formulaire de création de ressource envoie `type`, `name`, `description`, `capacity` et, pour une salle, `usage_info`, avec `maxlength` 100, 1 000 et 500 ; une erreur `400` affiche le message de l'API à côté du formulaire
- « Archiver » ouvre une confirmation explicite qui nomme la ressource ; seul le bouton « Confirmer l'archivage » appelle `POST /api/v1/resources/{id}/archive`
- Aucun texte ni bouton « Supprimer » n'existe dans `app/static/` (test qui lit les fichiers)
- Les règles générales des pages (aucun `innerHTML`, aucune largeur CSS au-delà de `390px`, états chargement, vide, erreur et succès en français) s'appliquent à la page et les tests des sessions 06 et 09 restent verts
- Le README décrit le parcours administrateur
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/10-interface-administration.md` poussé

### 11 — Tests de bout en bout, traçabilité et documentation de livraison (livrée)

- `tests/test_acceptance.py` enchaîne, sur une base temporaire neuve et avec les comptes de démonstration du README, un test par critère AC-02 à AC-11 de la spécification, nommé `test_ac_02_…` à `test_ac_11_…`
- `docs/TRACABILITE.md` associe chaque critère AC-01 à AC-13 et chaque règle RG-01 à RG-10 à au moins un fichier de test et à la session qui l'a livré ; AC-12 renvoie en plus à la recette manuelle du jalon H01
- Depuis un clone neuf, la suite de commandes du § 1 de la spécification (création du venv, installation, lancement, `python -m pytest`) passe sans autre étape ; le rapport en recopie la sortie
- Le README contient, dans cet ordre, installation, lancement, comptes et ressources de démonstration, parcours membre et administrateur, tests, limites de la v1 (usage local sur `127.0.0.1`, créneau de 30 minutes, pas de gestion de comptes)
- `docs/API.md` décrit toutes les routes présentes dans `app.main:app` sous `/api/v1` (test ou commande qui compare la liste des routes à la documentation)
- Aucun code applicatif sous `app/` n'est modifié ; un écart constaté est consigné dans le rapport comme suite proposée
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/11-recette-de-bout-en-bout-et-livraison.md` poussé

### 12 — Refus des textes invalides reçus par l'API (livrée)

- Un test reproduit le retour 1 : connecté en membre, `POST /api/v1/bookings` avec une note qui contient le caractère NUL (U+0000) entre deux lettres, sur un créneau libre, renvoie `400` code `invalid_text` et le nombre de lignes de `booking` ne change pas
- Un test reproduit le retour 7 : `POST /api/v1/auth/login` dont l'identifiant contient le demi-caractère de substitution isolé U+D800 (échappement JSON) renvoie `400` code `invalid_text`, avec un corps identique que le compte existe ou non, et aucune ligne n'est ajoutée à `user_session`
- Un test paramétré envoie à `POST /api/v1/auth/login`, `POST /api/v1/resources` et `POST /api/v1/bookings` une valeur contenant U+0000, U+001B, U+007F, U+0085 ou U+D800 dans chacun de leurs champs texte : chaque cas renvoie `400` code `invalid_text` avec un message en français, aucun ne renvoie `500`
- Saut de ligne, retour chariot et tabulation sont acceptés dans `note` et `description` (`201`, texte relu à l'identique par l'API) et renvoient `400` `invalid_text` dans `login`, `password`, `name`, `usage_info` et les autres champs texte
- Un corps de requête qui n'est pas de l'UTF-8 valide (octet `0xFF`) envoyé avec `Content-Type: application/json` à chacune des trois routes du critère 3 renvoie `400` code `invalid_text`, jamais `500`
- Avec une session valide et le jeton anti-CSRF, un paramètre de requête contenant `%00`, `%FF` ou `%ED%A0%80` sur `GET /api/v1/availability`, `GET /api/v1/resources` et `GET /api/v1/bookings`, et un segment de chemin `%FF` sur `POST /api/v1/resources/{id}/archive` et `POST /api/v1/bookings/{id}/cancel`, renvoient `400` code `invalid_text`, jamais `500`
- Aucun texte n'est nettoyé en silence : un test vérifie qu'une note, un nom, une description et un `usage_info` valides sont relus tels qu'envoyés (hors rognage des espaces de début et de fin déjà en place) et qu'un texte refusé ne laisse aucune ligne ajoutée en base
- Les noms accentués ou non latins restent acceptés : `Atelier vélo`, `Salle 東` et `Imprimante 3D 🖨` créent une ressource (`201`) relue à l'identique
- `docs/API.md` décrit le code `invalid_text`, les caractères refusés et les champs concernés ; les tests existants de `tests/test_auth.py`, `tests/test_resources.py` et `tests/test_bookings_create.py` restent verts sans retrait d'assertion
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/12-refus-des-textes-invalides.md` poussé

### 13 — Nom de ressource sans caractère visible refusé (livrée)

- Un test reproduit le retour 6 : en administrateur, `POST /api/v1/resources` dont le nom ne contient que U+200B renvoie `400` code `name_empty` avec un message en français, et le nombre de lignes de `resource` ne change pas
- Un test paramétré refuse avec `400` `name_empty` un nom fait uniquement d'espaces (U+0020, U+00A0, U+3000), de caractères de format (U+200B, U+200C, U+200D, U+2060, U+FEFF), d'une marque combinante seule (U+0301) ou d'un mélange de ces caractères
- Un test paramétré accepte (`201`, nom relu à l'identique) `Perceuse`, `Atelier vélo`, `Salle 東`, `3D`, `#1` et la lettre `e` suivie de U+0301
- La règle ne vise que le nom : une description ou un `usage_info` fait uniquement de U+200B reste accepté (`201`), comme avant la session
- Un test sur `app/static/administration.js` vérifie que le texte « Ressource créée » n'est écrit que dans la branche de la réponse `201` et qu'une réponse `400` affiche `erreur.message` de l'API dans la zone de message du formulaire, avec `textContent`
- `docs/API.md` décrit la règle du nom visible (catégories Unicode lettre, chiffre, ponctuation ou symbole) pour `name_empty`
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/13-nom-de-ressource-visible.md` poussé

### 14 — Contrôle de la base au démarrage (livrée)

- Un test reproduit les retours 2 et 8 : un fichier SQLite qui contient une table `notes` avec une ligne fictive et `user_version` 0 est refusé par `init_db` (erreur dédiée définie dans `app.db`), et l'empreinte SHA-256 du fichier est identique avant et après
- Un test reproduit le retour 3 : `python -m uvicorn app.main:app --host 127.0.0.1 --port <port libre>` lancé avec `ATELIER_DB_PATH` sur un fichier texte, sur un dossier, puis sur la base du critère 1, s'arrête en moins de 20 secondes avec un code de sortie non nul ; sa sortie d'erreur contient un message en français qui nomme la cause et ne contient pas `Traceback`
- Dans les trois cas du critère 2, le fichier refusé garde la même empreinte SHA-256, aucun fichier n'est ajouté dans son dossier (`-journal`, `-wal`, `-shm` compris) et le contenu du dossier visé est inchangé
- Sont refusés de même, chacun avec un message distinct : une base dont `user_version` dépasse la dernière migration connue, une base de `user_version` 1 à laquelle manque l'une des tables `user`, `user_session`, `resource`, `booking` ou `booking_resource`, et une base de `user_version` 0 qui contient déjà un objet de schéma
- Sont acceptés et démarrent : un fichier absent, un fichier vide de 0 octet et une base SQLite sans objet de schéma avec `user_version` 0 (les cinq tables, la dernière `user_version` et les 3 comptes de démonstration sont créés) ; une base de l'application existante garde ses réservations (test qui compte les lignes de chaque table avant et après)
- `test_existing_foreign_database_is_not_reset` et `test_database_newer_than_code_is_refused` de `tests/test_database.py` attendent la nouvelle erreur et vérifient toujours que les données et `user_version` sont inchangés ; `test_uvicorn_serves_health_on_localhost` de `tests/test_startup.py` reste vert
- Le README décrit, dans la section qui présente la base, les bases acceptées et refusées et le message affiché au démarrage refusé
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/14-controle-de-la-base-au-demarrage.md` poussé

### 15 — Journal d'erreur interne sans valeur saisie (livrée)

- Un test reproduit le retour 9 : une route de test lève `ValueError` dont le message contient `valeur-saisie-fictive` et dont une variable locale vaut `note-locale-fictive` ; après la réponse `500`, aucune des deux valeurs n'apparaît dans `caplog.text` (tous journaux, niveau `DEBUG`)
- L'unique enregistrement du journal `app.errors` contient le nom du type `ValueError`, pour chaque cadre de la pile le fichier, la ligne et la fonction (dont la fonction de la route de test), la méthode, le chemin sans paramètres de requête et le même identifiant de corrélation que la réponse
- Cet enregistrement n'a ni `exc_info`, ni `exc_text`, ni `stack_info` (attributs à `None`), et le mot `Traceback` n'apparaît pas dans `caplog.text`
- Une exception chaînée (`raise … from …`) dont la cause porte un message fictif ne fait apparaître ce message nulle part dans `caplog.text`
- Une exception levée après le début de la réponse (route de test en flux) ne fait apparaître ni son message ni `Traceback` dans `caplog.text`
- Le test existant `tests/test_errors.py` (lignes 156 à 164 : `record.exc_info` et `Traceback`) est adapté pour vérifier le type, l'emplacement, l'identifiant et l'absence de `détail technique secret` ; les autres tests du fichier, cookie et chaîne de requête compris, restent verts
- `docs/API.md` (section « Erreur interne ») et la docstring de `app/errors.py` disent ce que le journal contient et ce qu'il exclut
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/15-journal-d-erreur-sans-valeur-saisie.md` poussé

### 16 — Créneaux passés affichés « Passé » (livrée)

- Un test reproduit le retour 4 côté API : avec l'horloge injectée à 2030-06-03 10 h 15 heure de Paris, `GET /api/v1/availability` sur cette journée renvoie un champ de premier niveau `now` égal à `2030-06-03T10:15:00+02:00` ; les clés de chaque ressource restent exactement `id`, `name`, `type` et `busy`
- `app/static/disponibilite.js` définit `PAST = 'Passé'` et une fonction d'état de créneau qui renvoie `PAST` quand le début du créneau est strictement antérieur au `now` de la réponse, avant tout test d'occupation ; un test sur le source vérifie cette fonction et que la comparaison n'utilise ni `Date.now()` ni `new Date()` sans argument
- Un créneau dont le début est égal à `now` n'est pas « Passé » (comparaison stricte dans le script) et l'API l'accepte : un test réserve à 10 h 00 avec l'horloge à 10 h 00 et obtient `201`
- `app/static/nouvelle-reservation.js` lit l'instant du serveur (`now` de `GET /api/v1/availability` pour la date choisie) et rend non sélectionnables (`disabled`) les heures de début strictement antérieures ; un test sur le source vérifie la lecture de `now` et la pose de `disabled`, et la liste servie des 28 heures de début de 08:00 à 21:30 reste inchangée
- Les textes « Libre », « Occupé » et « Passé » sont distincts ; `test_availability_script_period_and_slots` et `test_state_texts_are_distinct_french_texts` restent verts, complétés par `PAST = 'Passé'`
- `docs/API.md` décrit le champ `now` ; le README décrit l'écran Disponibilité avec les mentions « Libre », « Occupé » ou « Passé » et l'heure de référence du serveur
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/16-creneaux-passes-affiches-passe.md` poussé

### 17 — Résultat inconnu après une coupure réseau à la confirmation (livrée)

- Un test d'API vérifie l'absence de doublon : la même demande `POST /api/v1/bookings` (même membre, mêmes ressources, même début et même fin) envoyée deux fois renvoie `201` puis `409` code `booking_conflict`, et la base contient exactement une réservation `confirmee` pour ce créneau
- `app/static/commun.js` permet de borner la durée d'un appel avec `AbortController` ; `app/static/nouvelle-reservation.js` appelle `POST /bookings` avec un délai de 15 000 ms (constante `CONFIRM_TIMEOUT_MS = 15000`) ; un test sur le source vérifie ces deux points
- Un test sur le source reproduit le retour 5 : dans `nouvelle-reservation.js`, la branche d'échec réseau ou de délai dépassé de `POST /bookings` affiche un texte dédié qui contient « inconnu » et « Mes réservations », et non `A.MESSAGES.network` (le test échoue sur `main`)
- Dans ce cas, la zone `aria-live` de l'écran affiche ce texte et un lien vers `/mes-reservations` ; le bouton « Confirmer la réservation » reste désactivé tant qu'un envoi est en cours (test sur le source)
- Le message réseau générique « Impossible de joindre le serveur… » reste dans `app/static/commun.js` et sert toujours au chargement des ressources et aux autres écrans : `test_state_texts_are_distinct_french_texts` de `tests/test_pages_membre.py` et de `tests/test_pages_connexion_disponibilite.py` restent verts, le premier complété par le nouvel état, distinct des autres
- Le README (parcours membre) décrit le résultat inconnu et l'invitation à vérifier « Mes réservations » avant de recommencer
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/17-resultat-inconnu-apres-coupure-reseau.md` poussé

### 18 — Réservation de plusieurs créneaux consécutifs (livrée)

- Un test reproduit le retour 10 : connecté en membre, `POST /api/v1/bookings` de 10:00 à 12:00 le même jour (heure de Paris) renvoie `201` ; la base contient une seule ligne `booking` avec ces bornes et une ligne `booking_resource` par ressource demandée (le test échoue sur `main` avec `invalid_duration`)
- `validate_slot` accepte toute durée de 30 minutes à 14 heures dont les bornes tombent sur `:00` ou `:30`, entre 08 h 00 et 22 h 00 heure de Paris le même jour (08:00 à 22:00 renvoie `201`) ; un test paramétré vérifie `slot_not_aligned`, `outside_opening_hours`, `invalid_interval` et `slot_in_past` sur des réservations de plusieurs créneaux
- Un début et une fin qui ne tombent pas le même jour civil de Paris (par exemple 21:30 puis 08:00 le lendemain) renvoient `400` code `invalid_duration`, avec un message en français qui le dit ; c'est le seul cas où ce code est renvoyé
- Refus en entier : une demande de 10:00 à 12:00 sur une ressource déjà réservée de 11:00 à 11:30, seule ou avec une autre ressource libre, renvoie `409` `booking_conflict` qui nomme la ressource prise, et le nombre de lignes de `booking` et `booking_resource` ne change pas
- Annulation en une fois : `POST /api/v1/bookings/{id}/cancel` sur une réservation de 10:00 à 12:00 avant 10:00 renvoie `200` et l'état `annulee`, et `GET /api/v1/availability` ne renvoie plus aucun intervalle occupé entre 10:00 et 12:00 ; après 10:00, un membre reçoit `409` `booking_started`
- `GET /api/v1/availability` renvoie une réservation de 10:00 à 12:00 comme un seul intervalle occupé, et `GET /api/v1/bookings` comme une seule réservation de 10:00 à 12:00
- L'écran Nouvelle réservation propose une liste `<select id="heure-fin">` avec son `<label for>`, remplie des fins de début + 30 minutes à 22:00 par pas de 30 minutes, début + 30 minutes par défaut ; le résumé affiche début, fin et durée ; un test vérifie le HTML servi (`html.parser`) et la fonction du script qui calcule les fins
- Les tests qui figent la durée unique sont adaptés sans retirer de cas : `test_duration_other_than_thirty_minutes_is_invalid_duration` et le cas paramétré ligne 266 de `tests/test_timeslots.py`, le cas `une-heure` de `tests/test_bookings_create.py`, la ligne 509 de `tests/test_acceptance.py` et `test_computed_end_is_displayed` de `tests/test_pages_membre.py` vérifient la nouvelle règle (1 h acceptée, jour différent refusé)
- Aucune migration de schéma : `git diff --stat origin/main -- app/db/` est vide
- `docs/API.md` (règles de créneau, `invalid_duration`), la ligne RG-02 de `docs/TRACABILITE.md` et le README (parcours membre, limites) décrivent la durée de 30 minutes à 14 heures le même jour ; `grep -n "pas de réservation de plusieurs créneaux" README.md` ne renvoie rien
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/18-reservation-de-plusieurs-creneaux.md` poussé

### 19 — Traçabilité des retours et documentation de la livraison 2 (livrée)

- `docs/TRACABILITE.md` contient une section « Retours de la livraison 1 » avec une ligne par retour, de `\| R-01 \|` à `\| R-10 \|`, qui cite la session qui l'a traité (S-12 à S-18) et au moins un test qui le reproduit, sous la forme `tests/test_….py::test_…`
- Un test de `tests/test_acceptance.py` vérifie que les lignes R-01 à R-10 sont toutes présentes, que chacune cite une session et un test, et que chaque fonction de test citée existe dans le fichier cité ; `test_tracabilite_matrix_covers_every_ac_and_rg` reste vert
- Depuis un clone neuf de `main` à jour, la suite de commandes du § 1 de la spécification (venv, installation, lancement, `python -m pytest`) passe sans autre étape ; le rapport en recopie la sortie et le nombre de tests
- Le README garde l'ordre de ses sections (installation, lancement, comptes et ressources de démonstration, interface et parcours, tests, limites) ; sa section des limites cite la durée de 30 minutes à 14 heures le même jour et le refus d'une base qui n'est pas celle de l'atelier
- `test_api_doc_lists_every_api_v1_route_of_the_app` reste vert et `docs/API.md` cite les codes `invalid_text`, `name_empty` et `invalid_duration` avec leur règle actuelle (`grep -c` sur chacun supérieur ou égal à 1)
- Aucun code applicatif n'est modifié : `git diff --stat origin/main -- app/` est vide ; un écart constaté est consigné dans le rapport comme suite proposée
- CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/19-tracabilite-des-retours-et-livraison-2.md` poussé

## Déroulement et coûts

| Session | PR | Passes | Recettes refusées | Coût (€) |
| --- | --- | --- | --- | --- |
| 01 | #2 | 2 | 0 | 0.00 |
| 02 | #3 | 2 | 0 | 0.00 |
| 03 | #4 | 2 | 0 | 0.00 |
| 04 | #5 | 2 | 0 | 0.00 |
| 05 | #6 | 2 | 0 | 0.00 |
| 06 | #7 | 3 | 0 | 0.00 |
| 07 | #8 | 3 | 0 | 0.00 |
| 08 | #9 | 3 | 0 | 0.00 |
| 09 | #10 | 2 | 0 | 0.00 |
| 10 | #11 | 2 | 0 | 0.00 |
| 11 | #12 | 2 | 0 | 0.00 |
| 12 | #15 | 2 | 0 | 0.00 |
| 13 | #18 | 2 | 0 | 0.00 |
| 14 | #14 | 2 | 0 | 0.00 |
| 15 | #16 | 3 | 0 | 0.00 |
| 16 | #17 | 4 | 1 | 0.00 |
| 17 | #19 | 2 | 0 | 0.00 |
| 18 | #20 | 2 | 0 | 0.00 |
| 19 | #21 | 2 | 0 | 0.00 |

| Fournisseur | Coût (€) | Consommation |
| --- | --- | --- |
| anthropic | 0.00 | 49.6454 usd_cli |
| mistral | 0.00 | 67075020 jetons |

## Réserves ouvertes

- 01 : D1 — Le journal d'accès d'uvicorn consigne la ligne de requête (query string comprise) en clair
- 02 : D1 — Le déclencheur anti-chevauchement ne couvre pas les UPDATE sur booking (N1 confirmé)
- 02 : D2 — La contrainte GLOB des bornes accepte des dates calendrier impossibles
- 02 : D3 — Un fichier corrompu revendiquant user_version=1 démarre silencieusement sans schéma
- 03 : D1 — Les sessions expirées ne sont supprimées que lorsqu'on les présente ; aucune purge périodique (N2 confirmé)
- 03 : D2 — Aucune limitation du nombre de tentatives de connexion (N3 confirmé)
- 07 : Verrou tenu plus de 5 s : POST /api/v1/bookings renvoie 500 internal_error au lieu de 409 (mécanisme du risque N2)
- 08 : Réserve N1 : nom de test trompeur
- 08 : Réserve N2/N4 : 404 resource_not_found (et non booking_not_found) pour un resource_id inexistant au filtre
- 08 : Réserve N3 : champs supplémentaires dans les réponses
- 08 : Réserve N5 : un membre peut filtrer une ressource archivée
- 08 : Réserve N6 : à l'instant exact du début, la réservation est commencée
- 09 : États et bouton d'annulation fondés sur l'horloge du navigateur (N1)
- 09 : Erreur réseau après confirmation : réservation enregistrée mais erreur affichée, resoumission en 409 sur sa propre réservation (N2)
- 09 : 'Mes réservations' admin charge toutes les pages et tronque silencieusement au-delà de 10 000 réservations (N4)
- 11 : D1 — Tableaux de docs/TRACABILITE.md sans ligne d'en-tête ni ligne de séparation
- 11 : D2 — La vérification des routes documentées ignore les routes hors OpenAPI et les doublons
- 11 : D3 — Commentaire trompeur à la fin de test_ac_11
- 12 : Le refus invalid_text de l'adresse et du corps non UTF-8 dépend de la convention ProtectedRoute (risque N1 confirmé, latent)
- 13 : Caractères sans glyphe classés lettre ou symbole acceptés comme nom de ressource
- 13 : Message générique pour un nom sans caractère visible
- 14 : D1 — Fenêtre de course entre l'inspection en lecture seule et l'ouverture en écriture (N1 confirmé)
- 15 : Caractères de contrôle du chemin non échappés dans le journal
- 16 : R1 (N6 confirmé) : test_date_field_and_half_hour_start_times (session 09, non ajouté par cette branche) comptera les 28 options du futur <select id="heure-fin"> de la session 18
- 16 : R2 (N2/N8 confirmé) : aucune règle CSS .creneau-passe dans commun.css
- 17 : D1 — Après un résultat inconnu, le renvoi identique affiche « Aucune réservation n'a été enregistrée » alors que la propre réservation du membre occupe le créneau (N2)
- 19 : Le test de contrôle de la matrice R accepte les doublons et ne contrôle pas les colonnes

## Non vérifié

- 01 : Une valeur relative de `ATELIER_DB_PATH` s'entend depuis le répertoire courant (le défaut est relatif à la racine du dépôt) : hypothèse documentée, non tranchée par la spécification.
- 01 : Contenu de l'artefact `junit` publié par la CI : seul l'état des check-runs est lisible depuis le conteneur de la passe.
- 01 : Contenu binaire de l'artefact junit de la CI : existence et nom vérifiés par l'API (run 51569707566, 800 o), téléchargement non tenté (domaine externe non joignable) ; le XML JUnit local a été inspecté (25 testcases, 0 échec)
- 01 : Journaux des jobs de la CI non lisibles depuis le conteneur ; seul l'état des check-runs a été consulté
- 01 : Sémantique d'une valeur relative de ATELIER_DB_PATH (résolue depuis le répertoire courant) : hypothèse documentée, confirmée en exécution mais non tranchée par la spécification
- 02 : Contenu XML de l'artefact junit de la CI non téléchargé (domaine des artefacts non joignable) : existence, nom et état vérifiés par l'API GitHub ; le XML JUnit produit localement a été inspecté (101 testcases, 0 échec).
- 02 : Journaux des jobs de la CI non lus (domaine non joignable) ; seuls les check-runs/runs ont été consultés par l'API.
- 02 : Limites de longueur des champs texte (nom 100, description 1000, usage_info 500, note 500) non posées en base : constat en essai (login de 1 Mo et note de 500 000 caractères acceptés en SQL direct), laissées à la validation API des sessions 04/07 comme déclaré.
- 03 : Le parcours de recette n'a pas été joué avec `curl` dans le conteneur, dont le proxy intercepte les requêtes vers 127.0.0.1 : il a été joué sur un serveur uvicorn local avec un client Python (httpx), et il n'est pas exécuté par la CI.
- 03 : La présence de l'artefact `junit` : son domaine de téléchargement n'est pas joignable depuis le conteneur. Le job de CI, qui échoue si le fichier manque, est vert.
- 03 : Contenu XML de l'artefact junit de la CI non téléchargé (domaine des artefacts non joignable depuis le conteneur) ; nom, taille et état non expiré vérifiés par l'API GitHub, 170 tests comptés en local
- 03 : Journaux des jobs de la CI non lus (domaine non joignable) ; seuls check-runs, runs et artefacts consultés par l'API GitHub
- 03 : Comportement d'un vrai navigateur (cookie SameSite=Strict, HttpOnly) non testable dans ce conteneur ; seuls les attributs de l'en-tête Set-Cookie vérifiés en live
- 03 : La commande curl de la checklist a dû être lancée avec --noproxy '*' à cause du proxy de sortie du conteneur (N5) ; contournement d'environnement, pas de l'application
- 04 : Hypothèse : description est obligatoire mais peut être vide après rognage.
- 04 : Hypothèse : les longueurs (100, 1 000, 500) se comptent en caractères Unicode après rognage.
- 04 : Hypothèse : usage_info vide après rognage sur une salle est enregistré à null ; sur un équipement, toute valeur non null est refusée.
- 04 : Hypothèse : capacity est autorisée sur un équipement (RG-01).
- 04 : Présence effective de l'artefact junit de la CI non vérifiée (domaine des artefacts non joignable) ; seul l'état des vérifications est lu par l'API GitHub.
- 04 : Le contenu XML de l'artefact junit de la CI n'a pas été téléchargé (domaine des artefacts non joignable depuis le conteneur) ; présence, taille (3990 o) et état non expiré vérifiés par l'API GitHub, et les 242 tests comptés en local.
- 04 : Les journaux détaillés des jobs de la CI n'ont pas été lus (domaine non joignable) ; seuls le check-run, le run et la liste des artefacts ont été consultés par l'API GitHub.
- 04 : L'essai curl de la checklist doit être lancé avec --noproxy '*' à cause du proxy de sortie du conteneur ; artefact de l'environnement de recette, pas de l'application.
- 05 : Publication effective de l'artefact `junit` : le job CI est vert (le workflow échoue si le fichier manque), mais l'artefact n'est pas téléchargeable depuis le conteneur de la passe.
- 05 : Lecture d'une heure locale ambiguë (nuit du passage à l'heure d'hiver) comme sa première occurrence (`+02:00`) : hypothèse non tranchée par la spécification.
- 05 : Contenu XML de l'artefact junit non téléchargé (domaine de téléchargement non joignable depuis le conteneur) ; présence, nom 'junit' et taille (5354 o) vérifiés par l'API GitHub (run 51584805373), 350 tests comptés en local.
- 05 : Journaux détaillés des jobs CI non lus (domaine non joignable) ; seuls check-run, run et liste des artefacts consultés via l'API GitHub.
- 05 : N5 : dépendance confirmée à la base tz du système (import de app.timeslots échoue sans base tz, tzdata pip non installé) ; présente dans le conteneur et sur ubuntu-latest, requirements.txt inchangé conforme à la consigne conditionnelle de la session ; un environnement minimal sans base tz échouerait à l'import.
- 05 : N8 : heure locale ambiguë lue comme sa première occurrence (+02:00) ; la spécification ne tranche pas, impact limité aux bornes de période pendant l'heure répétée du passage à l'heure d'hiver (hors horaires d'ouverture).
- 05 : Le geste curl de la checklist nécessite --noproxy '*' à cause du proxy de sortie du conteneur de recette (artefact d'environnement, pas de l'application).
- 06 : Exécution réelle de commun.js, connexion.js et disponibilite.js dans un navigateur (redirections, zone aria-live, rendu des créneaux) : aucun navigateur ni Node (Q7), seule la syntaxe a été contrôlée avec esprima installé hors du dépôt ; à vérifier au jalon H01.
- 06 : Rendu visuel à 390 px et parcours complet au clavier : seuls le HTML et les règles CSS sont contrôlés par les tests ; à vérifier au jalon H01.
- 06 : Résultat de la CI GitHub et publication de l'artefact junit pour ce commit : attendue rouge tant que tests/test_extension_points.py n'est pas adapté.
- 06 : Exécution réelle de commun.js, connexion.js et disponibilite.js dans un navigateur (redirections, zone aria-live, rendu des créneaux) : aucun navigateur ni Node dans le conteneur (Q7) ; vérification prévue au jalon H01.
- 06 : Rendu à 390 px et parcours au clavier : seules les règles CSS et le HTML sont contrôlés par les tests ; vérification visuelle prévue au jalon H01.
- 06 : Présence de l'artefact junit de la CI : domaine des artefacts non joignable ; seul l'état des check-runs (succès) a été lu par l'API.
- 06 : Exécution réelle des scripts dans un navigateur (redirections, aria-live, rendu des créneaux) : aucun navigateur ni Node dans le conteneur (N3/N4, Q7), confirmé ; vérification prévue au jalon H01
- 06 : Rendu visuel à 390 px et parcours au clavier (N5) : seuls le HTML et les règles CSS sont contrôlés par les tests ; vérification prévue au jalon H01
- 06 : Téléchargement de l'artefact junit de la CI (N6) : domaine des artefacts non joignable ; seul le check-run (success) a été lu par l'API GitHub, la publication de l'artefact relevant de la config CI non modifiée
- 07 : Détail du job de CI et contenu de l'artefact junit : journaux et artefacts non joignables depuis la passe ; seul le statut failure du check-run a été lu, ce qui concorde avec l'unique échec local
- 07 : Contenu de l'artefact junit publié par la CI : il n'est pas téléchargeable depuis l'environnement de la passe. Seule la conclusion success du job a été lue par l'API GitHub.
- 07 : Contenu de l'artefact junit de la CI (N4) : domaine des artefacts non joignable depuis le conteneur de la passe ; seule sa présence (nom junit, 7227 octets) a été lue via les métadonnées de l'API GitHub sur le run green, avec la conclusion success du check-run ; le compte de tests (496) a été vérifié en local.
- 07 : Course concurrente sur une machine de CI très lente (N2) : non simulable à volonté ; le mécanisme de dépassement du délai de 5 s a été provoqué volontairement (voir defauts), jamais observé dans les courses réelles (2, 4, 8, 40 fils ; 4 exécutions de la suite ; CI).
- 08 : Interprétation de « au filtre » (critère 6) : aucun filtre par réservation n'existe ; un membre qui filtre ne voit jamais les réservations d'autrui et un resource_id inexistant renvoie 404 resource_not_found (comme /availability), pas booking_not_found.
- 08 : Résultat de la CI GitHub et présence de l'artefact junit : seuls les check-runs sont lisibles depuis le conteneur, pas les journaux ni les artefacts.
- 08 : Critère 6, « au filtre » : il n'existe pas de filtre par réservation. Un membre qui filtre ne voit jamais les réservations d'autrui (liste vide) ; un resource_id inexistant renvoie 404 resource_not_found, et non booking_not_found.
- 08 : Un membre peut filtrer par une ressource archivée pour retrouver ses propres réservations ; la spécification ne le tranche pas explicitement (AC-10 ne vise que l'administrateur).
- 08 : À l'instant exact du début, la réservation est considérée comme commencée (409 booking_started).
- 08 : Artefact junit de la CI GitHub : non consultable depuis le conteneur (seul l'état des check-runs est lisible).
- 08 : Contenu de l'artefact junit de la CI (N7) : non téléchargeable depuis le conteneur (domaines des journaux/artefacts non joignables) ; vérifiés à la place : conclusion success des check-runs via l'API GitHub, publication imposée par .github/workflows/ci.yml (name: junit, if-no-files-found: error), et 548 tests passés localement.
- 09 : Rendu réel dans un navigateur (zone aria-live lue par un lecteur d'écran, boîte window.confirm, parcours au clavier, affichage à 390 px) : aucun navigateur dans le conteneur ; vérifié par les tests sur le HTML servi et par une exécution des scripts dans QuickJS avec un faux DOM.
- 09 : Formatage Intl.DateTimeFormat en Europe/Paris dans un vrai navigateur : remplacé par un substitut lors de l'essai QuickJS.
- 09 : Présence de l'artefact junit de la CI : domaine des artefacts non joignable, seul l'état du check-run est lu.
- 09 : Rendu réel dans un navigateur (aria-live lu par lecteur d'écran, boîte window.confirm, parcours au clavier, affichage à 390 px) : aucun navigateur dans le conteneur (N6) ; vérifié par tests HTML/CSS + exécution des vrais scripts servis dans QuickJS avec faux DOM et fetch routé vers l'app réelle
- 09 : Formatage Intl.DateTimeFormat fr-FR réel (N7) : substitut QuickJS (Paris = UTC+1) ; logique de fuseau vérifiée, heures affichées cohérentes
- 09 : Contenu de l'artefact junit de la CI (N8) : domaine des artefacts non joignable ; check-run success lu par l'API GitHub + ci.yml vérifié à la source
- 09 : Serveur uvicorn en HTTP réel : le proxy du conteneur bloque 127.0.0.1:8000 et localhost:8000 ; vérifications faites in-process via TestClient (même code servi)
- 10 : Rendu dans un vrai navigateur (<dialog> modal, focus, Échap, affichage à 390 px) : non vérifié, faute de navigateur dans le conteneur. Les vrais scripts ont été exécutés dans Node 24 avec un faux DOM minimal, hors dépôt, contre le vrai serveur sur une base temporaire.
- 10 : Remarques du porteur à la levée de H01 : aucune n'est consignée dans le dépôt, donc rien n'a été appliqué à ce titre.
- 10 : Rendu dans un vrai navigateur (<dialog> modal natif, focus natif, Echap natif, affichage visuel a 390 px) : aucun navigateur dans le conteneur (node absent confirme); verifie par execution des vrais scripts servis dans QuickJS (faux DOM + vrai serveur) et par les controles HTML/CSS des tests.
- 10 : Contenu de l'artefact junit de la CI : domaine des artefacts non joignable; check-run success lu via l'API GitHub, ci.yml verifie (name: junit, if-no-files-found: error), XML JUnit produit localement (657 tests, 0 echec).
- 10 : Formatage Intl.DateTimeFormat fr-FR reel dans le harnais QuickJS : substitut (Paris = UTC+1, periode hivernale); les tests pytest utilisent le vrai Intl.
- 11 : Contenu XML de l'artefact junit de la CI non téléchargé (domaine des artefacts non joignable depuis le conteneur) : publication vérifiée via l'API GitHub (artefact 'junit' id 17786494008 sur la run 51634043142) et check-run conclusion success ; test local test_ci_publishes_junit_artifact_named_junit sur .github/workflows/ci.yml.
- 11 : AC-12 au clavier et à 390 px non re-vérifié dans cette passe : relève de la recette manuelle du jalon H01 (spec § 9), aucun navigateur automatisé (hypothèse Q7 retenue).
- 11 : Contenu XML de l'artefact junit (domaine des artefacts non joignable) : seuls la présence, le nom et la taille ont été lus via l'API GitHub
- 11 : AC-12 au clavier et à 390 px dans un vrai navigateur : aucun navigateur disponible, relève du jalon H01
- 11 : Rendu GitHub de docs/TRACABILITE.md (défaut D1) déduit des règles GFM, non observé dans un navigateur
- 12 : Résultat de la CI GitHub et contenu de l'artefact junit : lus seulement par l'API des check-runs, journaux et artefacts non joignables depuis le conteneur.
- 12 : Contenu de l'artefact junit et journaux des jobs CI: hôte des artefacts non joignable depuis le conteneur; seul le check-run 'Tests Python 3.12' (success) est lisible via l'API check-runs. Le nombre de tests compté par l'orchestrateur à partir de l'artefact n'a pas pu être recoupé (874 constatés en local).
- 13 : « 400 code name_empty » : app/errors.py étant hors des fichiers de la session, le code name_empty existant de app/resources.py apparaît dans erreur.details ([{"location": "body.name", "type": "name_empty"}]) sous le code d'enveloppe invalid_request, comme les name_empty préexistants (nom vide) et comme documenté dans docs/API.md ; le promouvoir en code de premier niveau aurait demandé de modifier app/errors.py.
- 13 : Rendu réel dans le navigateur non vérifié ici : String.prototype.trim() du navigateur ne rogne pas U+200B (spécification ECMAScript), donc un nom invisible saisi dans le formulaire parvient à l'API et reçoit le 400 — non testé dans un navigateur réel, laissé à la recette (sessions/13-nom-de-ressource-visible.recette.md).
- 13 : Rendu de l'écran Administration dans un vrai navigateur : aucun navigateur dans le conteneur, simulé sous Node 24 avec un DOM minimal et un vrai serveur
- 13 : Contenu de l'artefact junit de la CI : non téléchargeable, seuls la conclusion success et la déclaration dans ci.yml sont vérifiées
- 14 : Arrêt sans trace exécuté seulement avec uvicorn 0.58.0 et Starlette 1.11.2 ; lu dans le source d'uvicorn 0.30.0 (plancher), non exécuté sur les versions intermédiaires.
- 14 : Autres serveurs ASGI que uvicorn non essayés.
- 14 : Contenu XML de l'artefact junit de la CI (domaine des artefacts non joignable) : présence/nom/taille vérifiés via l'API GitHub uniquement
- 14 : Versions d'uvicorn strictement intermédiaires entre le plancher 0.30.0 et 0.58.0 : non exécutées (0.30.0 et 0.58.0 vérifiés par exécution)
- 14 : Scénario kill -9 réellement interrompu mid-migration : non rejoué à la main (kill arrivé avant la création du fichier) ; couvert par test_application_database_with_hot_journal_is_accepted (vert)
- 15 : Comportement d'uvicorn face à une réponse inachevée lu dans le source d'uvicorn 0.58.0 et constaté avec le protocole HTTP par défaut de l'installation ; autres implémentations et autres versions permises (>=0.30,<1) non essayées.
- 15 : Comportement d'uvicorn face à une réponse inachevée (fermeture de connexion, message générique) lu dans le source d'uvicorn 0.58.0 (version installée) et constaté avec le protocole HTTP par défaut de cette installation ; les autres implémentations de protocole et les autres versions permises par requirements.txt (>=0.30,<1) n'ont pas été essayées.
- 15 : Les chemins de fichier sont journalisés en absolu (y compris ceux des bibliothèques installées) : acceptable pour un journal local, non discuté avec le porteur.
- 15 : Les journaux des jobs de CI et l'artefact junit sont hébergés sur un domaine non joignable depuis ce conteneur : seul le statut des check-runs est lu par l'API GitHub, le contenu de l'artefact n'a pas pu être téléchargé.
- 15 : Contenu de l'artefact junit et journaux CI (domaine non joignable)
- 15 : Comportement sous uvicorn réel pour réponse inachevée, autres protocoles et versions
- 16 : Rendu dans un vrai navigateur (options grisées, lecteur d'écran, 390 px) non observé : renvoyé à la recette ; seuls node --check et une simulation locale avec un DOM factice ont été faits.
- 16 : Rendu dans un vrai navigateur (options grisées, lecteur d'écran, 390 px) : aucun navigateur ni Node dans ce conteneur de recette (N5) — pas de node --check ni de simulation DOM refaits ici
- 16 : Journaux de jobs et artefact junit de la CI non joignables (domaine séparé) : verdict CI fondé sur l'API GitHub (check-run success) et le fichier de workflow
- 16 : Rendu dans un vrai navigateur (options disabled grisées, lecteur d'écran, 390 px) : aucun navigateur dans ce conteneur
- 16 : Publication effective de l'artefact junit : journaux et artefacts de la CI non joignables, seul le statut du check-run a été lu
- 16 : Rendu dans un vrai navigateur (options grisées, lecteur d'écran, 390 px) et node --check : aucun navigateur ni Node dans le conteneur (N5/N9)
- 16 : Artefact junit de la CI : journeaux/artefacts non joignables, seul le statut du check-run a été lu via l'API GitHub (N10)
- 16 : Comportement client d'une page restée longtemps ouverte côté rendu (N1/N7) : non observable sans navigateur ; le refus API 400 slot_in_past est vérifié
- 17 : Comportement réel dans un navigateur (interruption par AbortController après 15 s, affichage du lien pendant une coupure réseau) : aucun navigateur ni Node dans le conteneur, à éprouver en recette ; syntaxe des scripts contrôlée seulement avec l'analyseur Python esprima.
- 17 : Rendu dans un vrai navigateur (coupure réseau réelle, AbortController natif, affichage du lien pendant la coupure, lecteur d'écran) : aucun navigateur ni Node dans le conteneur ; vérifié seulement par esprima (syntaxe des 7 scripts) et QuickJS (logique de commun.js exécutée)
- 17 : Artefact junit de la CI non téléchargeable (domaine des journaux non joignable) ; verdict CI fondé sur l'API GitHub (check-run success) et le fichier de workflow
- 17 : N3 : aucune entrée testée sur POST /api/v1/bookings ne produit de 500 (toutes en 400/401/403/404) ; la classification « échec » d'une hypothétique 500 reste non éprouvée
- 18 : Rendu navigateur de la liste des heures de fin et de la durée (aucun navigateur ni Node dans le conteneur). La syntaxe des scripts et l'exécution de endChoices, parseEnd et durationLabel ont été contrôlées localement avec QuickJS (paquet Python quickjs 1.19.4, hors dépôt) ; à vérifier en recette.
- 18 : Rendu dans un vrai navigateur (CSS, focus, lecteur d'écran) : aucun navigateur ni Node dans le conteneur ; vérifié par html.parser sur le HTML servi et par exécution du JavaScript réellement servi sous QuickJS avec un DOM factice.
- 18 : Serveur uvicorn réel joint en HTTP : le proxy de sortie du conteneur refuse 127.0.0.1/localhost (403) ; l'application a été exercée via le TestClient FastAPI (pile ASGI complète : routes, sessions, CSRF, SQLite).
- 18 : Artefact junit de la CI : domaine des journaux non joignable (comme prévu par l'ordre de passe) ; le verdict CI repose sur l'API GitHub (check-run success sur cd037b6 et 6760de6) et sur le workflow lu en local (upload-artifact name: junit).
- 19 : Le contenu de l'artefact junit publié par la CI n'a pas pu être téléchargé (domaine des journaux/artefacts de la CI non joignable depuis le conteneur de la passe) ; la publication est vérifiée par tests/test_acceptance.py::test_ci_publishes_junit_artifact_named_junit sur .github/workflows/ci.yml et par le check-run « Tests Python 3.12 » vert (completed/success) sur le commit poussé.
- 19 : Versions des bibliothèques : seules les bornes des requirements*.txt sont fixées ; versions constatées à l'installation dans le clone neuf (fastapi 0.169.1, uvicorn 0.58.0, pytest 8.4.2, httpx 0.29.0, starlette 1.11.2, pydantic 2.14.4).
- 19 : Contenu de l'artefact junit de la CI : présence, nom et taille vérifiés par l'API GitHub, téléchargement impossible (domaine non joignable)
- 19 : Retours 4 et 5 côté écran : vérifiés par les tests du code source JavaScript et de l'API, pas dans un navigateur réel
- Vérification finale : Affichage réel dans un navigateur (clavier, 390 px, boîtes de dialogue, lien après coupure réseau) : seuls le HTML servi et les tests sur le source ont été vérifiés ; la recette manuelle H01 reste à faire par le porteur.
- Vérification finale : Exécution du workflow GitHub Actions et publication de l'artefact junit : non lancés ici.
- Vérification finale : Journal d'une vraie erreur 500 sur le serveur en marche : aucune n'a pu être provoquée en direct, vérifié par les tests seulement.
- Vérification finale : Coupure réseau réelle pendant « Confirmer » : simulée par les tests sur le source, pas dans un navigateur.
- Vérification finale : Écritures sur une base en lecture seule : le démarrage réussit, mais le comportement d'une écriture n'a pas été essayé.
