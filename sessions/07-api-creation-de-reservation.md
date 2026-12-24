---
numero: "07"
titre: "API de création atomique d'une réservation multi-ressources"
phase: "C"
depend_de:
  - "05"
environnement: "CLOUD"
complexite: 3
fichiers_declares:
  - "app/bookings.py"
  - "app/db/migrations/"
  - "docs/API.md"
  - "tests/test_bookings_create.py"
  - "tests/test_bookings_concurrency.py"
criteres:
  1: "`POST /api/v1/bookings` avec `resource_ids` (1 à 10 identifiants distincts), `start`, `end` et `note` facultative de 500 caractères au plus renvoie `201` et une seule réservation `confirmee` avec toutes ses ressources ; la base contient alors 1 ligne `booking` et autant de lignes `booking_resource` que de ressources"
  2: "Les règles de `validate_slot` (session 05) s'appliquent : chaque code `invalid_interval`, `invalid_duration`, `slot_not_aligned`, `outside_opening_hours`, `slot_in_past` est obtenu par un test sur cette route"
  3: "Une liste vide, un identifiant en double, une note de plus de 500 caractères ou un champ inconnu renvoient `400` ; un identifiant inconnu renvoie `404` ; une ressource archivée renvoie `409` code `resource_archived` avec ses identifiants"
  4: "Une ressource déjà réservée sur un créneau qui chevauche renvoie `409` code `booking_conflict` avec `details.resource_ids`, sans nom, identifiant d'auteur ni note de l'autre réservation"
  5: "Après un conflit sur une seule des ressources demandées, aucune ligne `booking` ni `booking_resource` n'a été ajoutée (test qui compte les lignes)"
  6: "Une exception provoquée après l'insertion de la première liaison (`monkeypatch`) ne laisse aucune ligne nouvelle en base"
  7: "Deux requêtes concurrentes sur la même ressource et le même créneau, lancées depuis deux fils et deux connexions synchronisés par `threading.Barrier`, donnent exactement un `201` et un `409` ; le test est répété 20 fois"
  8: "La vérification et l'écriture se font dans une transaction `BEGIN IMMEDIATE` ; une `sqlite3.IntegrityError` du déclencheur est traduite en `409` et non en `500`"
  9: "La route exige session et `X-CSRF-Token` (`401` et `403` testés) ; un administrateur réserve pour lui-même avec la même route ; avec `caplog`, la note envoyée n'apparaît dans aucun journal, y compris après une erreur `500` provoquée"
  10: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/07-api-creation-de-reservation.md` poussé"
recette: "sessions/07-api-creation-de-reservation.recette.md"
---

# Session 07 — API de création atomique d'une réservation multi-ressources

## Objectif

Créer une réservation confirmée immédiatement, pour une ou plusieurs ressources, de façon atomique et sûre face aux demandes concurrentes (RG-03, RG-04, RG-05, AC-05, AC-06, AC-07, AC-10).

## Références

Spécification RG-01, RG-03, RG-04, RG-05, § 5 (`POST /bookings`), § 6 (transaction, verrouillage, tests après succès, conflit et échec intermédiaire), § 7, AC-05, AC-06, AC-07, AC-10, AC-11.

## Décisions applicables

- Décisions du porteur (critique v1) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur annule n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. Chaque réservation dure exactement 30 minutes, début et fin alignés sur les demi-heures entre 08 h 00 et 22 h 00, heure de Paris ; pas de réservation de plusieurs créneaux.
- Hypothèses retenues (Q4 à Q9 de `sessions/critique.yaml`) : `404` quand un membre vise la réservation d'autrui ; limites nom 100, description 1 000, `usage_info` 500, note 500 caractères ; période consultable de 31 jours au plus ; 100 réservations par page ; un seul champ d'usage `usage_info` ; AC-12 vérifié par tests sur le HTML servi puis au jalon H01 ; pas de gestion de comptes en v1 ; `GET /resources?include_archived=true` réservé à l'administrateur.
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle).

## À faire

1. `app/bookings.py` : route `POST /api/v1/bookings` ; validation (corps strict, `validate_slot` de `app/timeslots.py` utilisé tel quel), contrôle d'existence et d'état des ressources, puis dans une seule transaction `BEGIN IMMEDIATE` : recherche des chevauchements `[début, fin)` parmi les réservations `confirmee`, insertion de `booking` et des liaisons, validation.
2. Réponse `201` : `id`, `start`, `end` (heure de Paris avec décalage), `status`, `note`, `resources` (`id`, `name`, `type`), `created_at`.
3. Enregistrer le routeur dans `register(app)` de `app/bookings.py`, créée vide en session 05 et déjà appelée par l'application : ne pas modifier `app/main.py`, la session 06 avance en parallèle. Documenter dans `docs/API.md`.
4. Si le schéma de la session 02 ne suffit pas, ajouter une nouvelle migration `app/db/migrations/0002_….sql` ; ne jamais modifier `0001`.

## Hors périmètre

Liste et annulation (08), réservations récurrentes ou sur plusieurs créneaux (exclues), interface (09).

## Tests et documentation existants à adapter

Aucun test existant ne fige ce comportement. `app/timeslots.py` et ses tests (session 05) ne sont pas modifiés. Les fixtures propres à cette session restent dans ses fichiers de test.

## Critères d'acceptation

1. `POST /api/v1/bookings` avec `resource_ids` (1 à 10 identifiants distincts), `start`, `end` et `note` facultative de 500 caractères au plus renvoie `201` et une seule réservation `confirmee` avec toutes ses ressources ; la base contient alors 1 ligne `booking` et autant de lignes `booking_resource` que de ressources
2. Les règles de `validate_slot` (session 05) s'appliquent : chaque code `invalid_interval`, `invalid_duration`, `slot_not_aligned`, `outside_opening_hours`, `slot_in_past` est obtenu par un test sur cette route
3. Une liste vide, un identifiant en double, une note de plus de 500 caractères ou un champ inconnu renvoient `400` ; un identifiant inconnu renvoie `404` ; une ressource archivée renvoie `409` code `resource_archived` avec ses identifiants
4. Une ressource déjà réservée sur un créneau qui chevauche renvoie `409` code `booking_conflict` avec `details.resource_ids`, sans nom, identifiant d'auteur ni note de l'autre réservation
5. Après un conflit sur une seule des ressources demandées, aucune ligne `booking` ni `booking_resource` n'a été ajoutée (test qui compte les lignes)
6. Une exception provoquée après l'insertion de la première liaison (`monkeypatch`) ne laisse aucune ligne nouvelle en base
7. Deux requêtes concurrentes sur la même ressource et le même créneau, lancées depuis deux fils et deux connexions synchronisés par `threading.Barrier`, donnent exactement un `201` et un `409` ; le test est répété 20 fois
8. La vérification et l'écriture se font dans une transaction `BEGIN IMMEDIATE` ; une `sqlite3.IntegrityError` du déclencheur est traduite en `409` et non en `500`
9. La route exige session et `X-CSRF-Token` (`401` et `403` testés) ; un administrateur réserve pour lui-même avec la même route ; avec `caplog`, la note envoyée n'apparaît dans aucun journal, y compris après une erreur `500` provoquée
10. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/07-api-creation-de-reservation.md` poussé

Le rapport de fin de session est `rapports/07-api-creation-de-reservation.md`, d'après `rapports/MODELE.md`.
