---
numero: "18"
titre: "Réservation de plusieurs créneaux consécutifs"
phase: "F"
depend_de:
  - "12"
  - "13"
  - "17"
environnement: "CLOUD"
precision_environnement: "rendu navigateur vérifié en recette"
complexite: 3
fichiers_declares:
  - "app/timeslots.py"
  - "app/bookings.py"
  - "app/static/nouvelle-reservation.html"
  - "app/static/nouvelle-reservation.js"
  - "app/static/disponibilite.js"
  - "app/static/mes-reservations.js"
  - "app/static/administration.js"
  - "tests/test_multi_slot_bookings.py"
  - "tests/test_timeslots.py"
  - "tests/test_bookings_create.py"
  - "tests/test_bookings_list_cancel.py"
  - "tests/test_acceptance.py"
  - "tests/test_pages_membre.py"
  - "docs/API.md"
  - "docs/TRACABILITE.md"
  - "README.md"
criteres:
  1: "Un test reproduit le retour 10 : connecté en membre, `POST /api/v1/bookings` de 10:00 à 12:00 le même jour (heure de Paris) renvoie `201` ; la base contient une seule ligne `booking` avec ces bornes et une ligne `booking_resource` par ressource demandée (le test échoue sur `main` avec `invalid_duration`)"
  2: "`validate_slot` accepte toute durée de 30 minutes à 14 heures dont les bornes tombent sur `:00` ou `:30`, entre 08 h 00 et 22 h 00 heure de Paris le même jour (08:00 à 22:00 renvoie `201`) ; un test paramétré vérifie `slot_not_aligned`, `outside_opening_hours`, `invalid_interval` et `slot_in_past` sur des réservations de plusieurs créneaux"
  3: "Un début et une fin qui ne tombent pas le même jour civil de Paris (par exemple 21:30 puis 08:00 le lendemain) renvoient `400` code `invalid_duration`, avec un message en français qui le dit ; c'est le seul cas où ce code est renvoyé"
  4: "Refus en entier : une demande de 10:00 à 12:00 sur une ressource déjà réservée de 11:00 à 11:30, seule ou avec une autre ressource libre, renvoie `409` `booking_conflict` qui nomme la ressource prise, et le nombre de lignes de `booking` et `booking_resource` ne change pas"
  5: "Annulation en une fois : `POST /api/v1/bookings/{id}/cancel` sur une réservation de 10:00 à 12:00 avant 10:00 renvoie `200` et l'état `annulee`, et `GET /api/v1/availability` ne renvoie plus aucun intervalle occupé entre 10:00 et 12:00 ; après 10:00, un membre reçoit `409` `booking_started`"
  6: "`GET /api/v1/availability` renvoie une réservation de 10:00 à 12:00 comme un seul intervalle occupé, et `GET /api/v1/bookings` comme une seule réservation de 10:00 à 12:00"
  7: "L'écran Nouvelle réservation propose une liste `<select id=\"heure-fin\">` avec son `<label for>`, remplie des fins de début + 30 minutes à 22:00 par pas de 30 minutes, début + 30 minutes par défaut ; le résumé affiche début, fin et durée ; un test vérifie le HTML servi (`html.parser`) et la fonction du script qui calcule les fins"
  8: "Les tests qui figent la durée unique sont adaptés sans retirer de cas : `test_duration_other_than_thirty_minutes_is_invalid_duration` et le cas paramétré ligne 266 de `tests/test_timeslots.py`, le cas `une-heure` de `tests/test_bookings_create.py`, la ligne 509 de `tests/test_acceptance.py` et `test_computed_end_is_displayed` de `tests/test_pages_membre.py` vérifient la nouvelle règle (1 h acceptée, jour différent refusé)"
  9: "Aucune migration de schéma : `git diff --stat origin/main -- app/db/` est vide"
  10: "`docs/API.md` (règles de créneau, `invalid_duration`), la ligne RG-02 de `docs/TRACABILITE.md` et le README (parcours membre, limites) décrivent la durée de 30 minutes à 14 heures le même jour ; `grep -n \"pas de réservation de plusieurs créneaux\" README.md` ne renvoie rien"
  11: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/18-reservation-de-plusieurs-creneaux.md` poussé"
recette: "sessions/18-reservation-de-plusieurs-creneaux.recette.md"
---

# Session 18 — Réservation de plusieurs créneaux consécutifs

## Objectif

Appliquer le retour 10 : un membre choisit un début et une fin couvrant plusieurs demi-heures consécutives du même jour. La réservation est unique, s'annule en une fois et est refusée en entier si une seule demi-heure est déjà prise, pour l'une quelconque des ressources demandées.

## Références

- `spec/retours-01.md` : retour 10 (origine porteur, prime sur la décision Q2 de la version 1 pour la seule durée).
- Spécification § 4.3, § 4.4, RG-01, RG-02, RG-03, RG-05, RG-07, AC-05 à AC-08.
- `sessions/critique.yaml` : question Q2 et son hypothèse ; contradiction notée avec la décision Q2 du 24/12/2026.

## Décisions applicables

- Retours de `spec/retours-01.md` : un retour d'origine « porteur » complète la spécification et prime sur elle ; un retour d'origine « vérification finale » signale un écart à la spécification sans la modifier.
- Critique de la version 2 (`sessions/critique.yaml`) : questions Q1 à Q8 non bloquantes, tranchées par leur hypothèse à défaut tant que le porteur n'a pas répondu autrement dans `decisions/`. Vérifie dans `decisions/` qu'aucune réponse plus récente ne les remplace avant de commencer.
- Décisions du porteur de la version 1 (`decisions/2026-12-24-q1-rg-07-et-rg-08-se-contredisent-qui-peut-annuler-une.md`) : toujours valables, sauf la réservation d'une seule demi-heure, levée par le retour 10 (session 18 seulement).
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle, `textContent` et jamais `innerHTML`).
- Un test qui reproduit le défaut est écrit **avant** la correction : il échoue sur le code de `main` et passe après. Le rapport recopie la sortie de ce test sur `main` (échec) puis sur la branche (succès).

## Règle retenue (hypothèses du retour 10 et Q2)

- Une réservation va d'un début à une fin alignés sur les demi-heures, le même jour civil de Paris, entre 08 h 00 et 22 h 00 : de 30 minutes à 14 heures.
- Elle reste une seule ligne `booking` ; le déclencheur de non-chevauchement existant compare déjà des intervalles quelconques. Aucune migration.
- `invalid_duration` n'est plus renvoyé que pour un début et une fin de jours civils de Paris différents ; l'ordre des autres contrôles de `validate_slot` est conservé.
- L'annulation (membre avant le début, administrateur sans restriction) est inchangée et porte sur toute la réservation.

## À faire

1. Écrire d'abord le test du critère 1 et constater son échec sur `main`.
2. `app/timeslots.py` : nouvelle règle de durée (docstrings comprises) ; `app/bookings.py` seulement si une docstring ou un message cite les 30 minutes.
3. `app/static/nouvelle-reservation.html` et `.js` : liste des heures de fin, résumé avec durée ; la désactivation des débuts passés (session 16) et l'état « résultat inconnu » (session 17) restent en place.
4. Vérifier que l'écran Disponibilité marque « Occupé » toutes les demi-heures d'une réservation longue et que « Mes réservations » et Administration affichent début et fin ; ne modifier `disponibilite.js`, `mes-reservations.js` ou `administration.js` que si ce n'est pas le cas, et le dire dans le rapport.
5. Adapter les tests figés (critère 8) et la documentation (critère 10).

## Hors périmètre

Réservations récurrentes ou sur plusieurs jours ; modification d'une réservation existante ; durée maximale inférieure à la journée (suite proposée si le porteur en fixe une).

## Tests et documentation existants à adapter

- `tests/test_timeslots.py` : `test_duration_other_than_thirty_minutes_is_invalid_duration`, cas paramétré ligne 266.
- `tests/test_bookings_create.py` : cas `une-heure` ligne 257.
- `tests/test_acceptance.py` : ligne 509 (`invalid_duration` pour 10:00–11:00).
- `tests/test_pages_membre.py` : `test_computed_end_is_displayed` (`SLOT_MINUTES = 30`, `return startMinutes + SLOT_MINUTES;`, sortie `heure-fin`).
- `tests/test_bookings_list_cancel.py` : nouveaux cas d'annulation d'une réservation longue, si placés là plutôt que dans `tests/test_multi_slot_bookings.py`.
- `docs/API.md` (lignes 309, 335 et 369), `docs/TRACABILITE.md` (ligne RG-02), `README.md` (lignes 86 et 119).

## Critères d'acceptation

1. Un test reproduit le retour 10 : connecté en membre, `POST /api/v1/bookings` de 10:00 à 12:00 le même jour (heure de Paris) renvoie `201` ; la base contient une seule ligne `booking` avec ces bornes et une ligne `booking_resource` par ressource demandée (le test échoue sur `main` avec `invalid_duration`)
2. `validate_slot` accepte toute durée de 30 minutes à 14 heures dont les bornes tombent sur `:00` ou `:30`, entre 08 h 00 et 22 h 00 heure de Paris le même jour (08:00 à 22:00 renvoie `201`) ; un test paramétré vérifie `slot_not_aligned`, `outside_opening_hours`, `invalid_interval` et `slot_in_past` sur des réservations de plusieurs créneaux
3. Un début et une fin qui ne tombent pas le même jour civil de Paris (par exemple 21:30 puis 08:00 le lendemain) renvoient `400` code `invalid_duration`, avec un message en français qui le dit ; c'est le seul cas où ce code est renvoyé
4. Refus en entier : une demande de 10:00 à 12:00 sur une ressource déjà réservée de 11:00 à 11:30, seule ou avec une autre ressource libre, renvoie `409` `booking_conflict` qui nomme la ressource prise, et le nombre de lignes de `booking` et `booking_resource` ne change pas
5. Annulation en une fois : `POST /api/v1/bookings/{id}/cancel` sur une réservation de 10:00 à 12:00 avant 10:00 renvoie `200` et l'état `annulee`, et `GET /api/v1/availability` ne renvoie plus aucun intervalle occupé entre 10:00 et 12:00 ; après 10:00, un membre reçoit `409` `booking_started`
6. `GET /api/v1/availability` renvoie une réservation de 10:00 à 12:00 comme un seul intervalle occupé, et `GET /api/v1/bookings` comme une seule réservation de 10:00 à 12:00
7. L'écran Nouvelle réservation propose une liste `<select id="heure-fin">` avec son `<label for>`, remplie des fins de début + 30 minutes à 22:00 par pas de 30 minutes, début + 30 minutes par défaut ; le résumé affiche début, fin et durée ; un test vérifie le HTML servi (`html.parser`) et la fonction du script qui calcule les fins
8. Les tests qui figent la durée unique sont adaptés sans retirer de cas : `test_duration_other_than_thirty_minutes_is_invalid_duration` et le cas paramétré ligne 266 de `tests/test_timeslots.py`, le cas `une-heure` de `tests/test_bookings_create.py`, la ligne 509 de `tests/test_acceptance.py` et `test_computed_end_is_displayed` de `tests/test_pages_membre.py` vérifient la nouvelle règle (1 h acceptée, jour différent refusé)
9. Aucune migration de schéma : `git diff --stat origin/main -- app/db/` est vide
10. `docs/API.md` (règles de créneau, `invalid_duration`), la ligne RG-02 de `docs/TRACABILITE.md` et le README (parcours membre, limites) décrivent la durée de 30 minutes à 14 heures le même jour ; `grep -n "pas de réservation de plusieurs créneaux" README.md` ne renvoie rien
11. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/18-reservation-de-plusieurs-creneaux.md` poussé

Le rapport de fin de session est `rapports/18-reservation-de-plusieurs-creneaux.md`, d'après `rapports/MODELE.md`.
