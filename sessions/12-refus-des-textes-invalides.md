---
numero: "12"
titre: "Refus des textes invalides reçus par l'API"
phase: "F"
environnement: "CLOUD"
complexite: 2
fichiers_declares:
  - "app/text_rules.py"
  - "app/errors.py"
  - "app/auth.py"
  - "app/resources.py"
  - "app/bookings.py"
  - "tests/test_text_rules.py"
  - "tests/test_auth.py"
  - "tests/test_resources.py"
  - "tests/test_bookings_create.py"
  - "tests/test_errors.py"
  - "docs/API.md"
criteres:
  1: "Un test reproduit le retour 1 : connecté en membre, `POST /api/v1/bookings` avec une note qui contient le caractère NUL (U+0000) entre deux lettres, sur un créneau libre, renvoie `400` code `invalid_text` et le nombre de lignes de `booking` ne change pas"
  2: "Un test reproduit le retour 7 : `POST /api/v1/auth/login` dont l'identifiant contient le demi-caractère de substitution isolé U+D800 (échappement JSON) renvoie `400` code `invalid_text`, avec un corps identique que le compte existe ou non, et aucune ligne n'est ajoutée à `user_session`"
  3: "Un test paramétré envoie à `POST /api/v1/auth/login`, `POST /api/v1/resources` et `POST /api/v1/bookings` une valeur contenant U+0000, U+001B, U+007F, U+0085 ou U+D800 dans chacun de leurs champs texte : chaque cas renvoie `400` code `invalid_text` avec un message en français, aucun ne renvoie `500`"
  4: "Saut de ligne, retour chariot et tabulation sont acceptés dans `note` et `description` (`201`, texte relu à l'identique par l'API) et renvoient `400` `invalid_text` dans `login`, `password`, `name`, `usage_info` et les autres champs texte"
  5: "Un corps de requête qui n'est pas de l'UTF-8 valide (octet `0xFF`) envoyé avec `Content-Type: application/json` à chacune des trois routes du critère 3 renvoie `400` code `invalid_text`, jamais `500`"
  6: "Avec une session valide et le jeton anti-CSRF, un paramètre de requête contenant `%00`, `%FF` ou `%ED%A0%80` sur `GET /api/v1/availability`, `GET /api/v1/resources` et `GET /api/v1/bookings`, et un segment de chemin `%FF` sur `POST /api/v1/resources/{id}/archive` et `POST /api/v1/bookings/{id}/cancel`, renvoient `400` code `invalid_text`, jamais `500`"
  7: "Aucun texte n'est nettoyé en silence : un test vérifie qu'une note, un nom, une description et un `usage_info` valides sont relus tels qu'envoyés (hors rognage des espaces de début et de fin déjà en place) et qu'un texte refusé ne laisse aucune ligne ajoutée en base"
  8: "Les noms accentués ou non latins restent acceptés : `Atelier vélo`, `Salle 東` et `Imprimante 3D 🖨` créent une ressource (`201`) relue à l'identique"
  9: "`docs/API.md` décrit le code `invalid_text`, les caractères refusés et les champs concernés ; les tests existants de `tests/test_auth.py`, `tests/test_resources.py` et `tests/test_bookings_create.py` restent verts sans retrait d'assertion"
  10: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/12-refus-des-textes-invalides.md` poussé"
recette: "sessions/12-refus-des-textes-invalides.recette.md"
---

# Session 12 — Refus des textes invalides reçus par l'API

## Objectif

Corriger les retours 1 et 7 de la livraison 1 : un texte reçu par l'API qui contient un caractère de contrôle, un demi-caractère de substitution isolé ou un octet UTF-8 invalide est refusé par une erreur de saisie `400` au format stable, jamais accepté tel quel ni transformé en erreur interne `500`.

## Références

- `spec/retours-01.md` : retour 1 (note acceptant le caractère NUL), retour 7 (texte Unicode invalide et erreur 500).
- Spécification § 7 (format et codes d'erreur), RG-10 (confidentialité), § 5 (routes).
- `sessions/critique.yaml` : questions Q1 et Q8 et leurs hypothèses.

## Décisions applicables

- Retours de `spec/retours-01.md` : un retour d'origine « porteur » complète la spécification et prime sur elle ; un retour d'origine « vérification finale » signale un écart à la spécification sans la modifier.
- Critique de la version 2 (`sessions/critique.yaml`) : questions Q1 à Q8 non bloquantes, tranchées par leur hypothèse à défaut tant que le porteur n'a pas répondu autrement dans `decisions/`. Vérifie dans `decisions/` qu'aucune réponse plus récente ne les remplace avant de commencer.
- Décisions du porteur de la version 1 (`decisions/2026-12-24-q1-rg-07-et-rg-08-se-contredisent-qui-peut-annuler-une.md`) : toujours valables, sauf la réservation d'une seule demi-heure, levée par le retour 10 (session 18 seulement).
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle, `textContent` et jamais `innerHTML`).
- Un test qui reproduit le défaut est écrit **avant** la correction : il échoue sur le code de `main` et passe après. Le rapport recopie la sortie de ce test sur `main` (échec) puis sur la branche (succès).

## Règle retenue (hypothèses Q1 et Q8)

- Est refusé, avec `400` et le code `invalid_text` : tout caractère de la catégorie Unicode `Cc` (U+0000 à U+001F, U+007F à U+009F), sauf saut de ligne (U+000A), retour chariot (U+000D) et tabulation (U+0009) dans `note` et `description` ; tout demi-caractère de substitution isolé (U+D800 à U+DFFF) ; tout octet UTF-8 invalide dans un corps, un paramètre de requête ou un segment de chemin.
- S'applique à tous les textes reçus : corps JSON des trois routes `POST` à corps, paramètres de requête et segments de chemin de toutes les routes `/api/v1`.
- Rien n'est nettoyé en silence. Le message est en français, sans recopier la valeur reçue ; `details` peut citer l'emplacement du champ (`body.note`, `query.type`).
- Sur `POST /api/v1/auth/login`, le contrôle a lieu avant toute recherche du compte : la réponse est la même que le compte existe ou non.

## À faire

1. Écrire d'abord les tests qui reproduisent les retours 1 et 7 (critères 1 et 2) et constater leur échec sur `main`.
2. Créer `app/text_rules.py` : une fonction pure de contrôle d'un texte (avec ou sans sauts de ligne admis) et l'erreur `ApiError(400, "invalid_text", …)`.
3. L'appliquer aux champs texte des corps de `app/auth.py`, `app/resources.py` et `app/bookings.py`, avant les autres validations, et aux paramètres de requête et segments de chemin par un intergiciel ASGI qui lit `query_string` et `raw_path` en octets, branché par `install_error_handlers` dans `app/errors.py` (ni `app/main.py` ni `app/availability.py` ne sont déclarés : la session 14 modifie le premier, la session 16 le second, en parallèle).
4. Traiter le corps non UTF-8 de `POST /api/v1/auth/login` (lecture directe du corps) comme des autres routes.
5. Documenter dans `docs/API.md` (section « Format d'erreur » et routes concernées).

## Hors périmètre

- Règle du nom « visible » (caractères de format, espaces) : session 13.
- Contenu du journal d'erreur interne : session 15.
- Toute modification de l'interface : les écrans affichent déjà le message d'erreur de l'API.

## Tests et documentation existants à adapter

- Les nouveaux cas vont dans `tests/test_text_rules.py` (paramètres de requête et segments de chemin compris : `tests/test_availability.py` et `tests/test_bookings_list_cancel.py` ne sont pas déclarés, la session 16 modifie le premier en parallèle).
- `tests/test_auth.py`, `tests/test_resources.py`, `tests/test_bookings_create.py`, `tests/test_errors.py` : adaptés seulement si nécessaire, sans retirer d'assertion ; un test existant qui attendrait `invalid_request` pour un caractère de contrôle est adapté à `invalid_text` et le rapport le signale.
- `docs/API.md` : nouveau code d'erreur.

## Critères d'acceptation

1. Un test reproduit le retour 1 : connecté en membre, `POST /api/v1/bookings` avec une note qui contient le caractère NUL (U+0000) entre deux lettres, sur un créneau libre, renvoie `400` code `invalid_text` et le nombre de lignes de `booking` ne change pas
2. Un test reproduit le retour 7 : `POST /api/v1/auth/login` dont l'identifiant contient le demi-caractère de substitution isolé U+D800 (échappement JSON) renvoie `400` code `invalid_text`, avec un corps identique que le compte existe ou non, et aucune ligne n'est ajoutée à `user_session`
3. Un test paramétré envoie à `POST /api/v1/auth/login`, `POST /api/v1/resources` et `POST /api/v1/bookings` une valeur contenant U+0000, U+001B, U+007F, U+0085 ou U+D800 dans chacun de leurs champs texte : chaque cas renvoie `400` code `invalid_text` avec un message en français, aucun ne renvoie `500`
4. Saut de ligne, retour chariot et tabulation sont acceptés dans `note` et `description` (`201`, texte relu à l'identique par l'API) et renvoient `400` `invalid_text` dans `login`, `password`, `name`, `usage_info` et les autres champs texte
5. Un corps de requête qui n'est pas de l'UTF-8 valide (octet `0xFF`) envoyé avec `Content-Type: application/json` à chacune des trois routes du critère 3 renvoie `400` code `invalid_text`, jamais `500`
6. Avec une session valide et le jeton anti-CSRF, un paramètre de requête contenant `%00`, `%FF` ou `%ED%A0%80` sur `GET /api/v1/availability`, `GET /api/v1/resources` et `GET /api/v1/bookings`, et un segment de chemin `%FF` sur `POST /api/v1/resources/{id}/archive` et `POST /api/v1/bookings/{id}/cancel`, renvoient `400` code `invalid_text`, jamais `500`
7. Aucun texte n'est nettoyé en silence : un test vérifie qu'une note, un nom, une description et un `usage_info` valides sont relus tels qu'envoyés (hors rognage des espaces de début et de fin déjà en place) et qu'un texte refusé ne laisse aucune ligne ajoutée en base
8. Les noms accentués ou non latins restent acceptés : `Atelier vélo`, `Salle 東` et `Imprimante 3D 🖨` créent une ressource (`201`) relue à l'identique
9. `docs/API.md` décrit le code `invalid_text`, les caractères refusés et les champs concernés ; les tests existants de `tests/test_auth.py`, `tests/test_resources.py` et `tests/test_bookings_create.py` restent verts sans retrait d'assertion
10. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/12-refus-des-textes-invalides.md` poussé

Le rapport de fin de session est `rapports/12-refus-des-textes-invalides.md`, d'après `rapports/MODELE.md`.
