---
numero: "08"
titre: "API de consultation et d'annulation des réservations"
phase: "C"
depend_de:
  - "07"
environnement: "CLOUD"
complexite: 2
fichiers_declares:
  - "app/bookings.py"
  - "app/main.py"
  - "docs/API.md"
  - "tests/test_bookings_list_cancel.py"
criteres:
  1: "`GET /api/v1/bookings` renvoie à un membre ses seules réservations (aucune de `other_member_client`), et à un administrateur celles de tous, avec pour chacune `id`, `start`, `end`, `status`, `note`, `resources` et, pour l'administrateur seulement, `user` (`id`, `display_name`)"
  2: "Les filtres `resource_id`, `start`/`end` (31 jours au plus) et `status` (`confirmee` ou `annulee`) restreignent la liste ; une valeur invalide ou une période trop longue renvoie `400`"
  3: "La réponse est paginée par 100 (`items`, `page`, `page_size`, `total`) ; avec 101 réservations, la page 2 contient 1 élément"
  4: "Un administrateur obtient avec `resource_id` les réservations d'une ressource archivée (AC-10)"
  5: "`POST /api/v1/bookings/{id}/cancel` par l'auteur avant le début renvoie `200` et `status` `annulee` ; après le début (horloge injectée) `409` code `booking_started` ; sur une réservation `annulee` `409` code `booking_not_confirmed`"
  6: "Un membre qui vise la réservation d'un autre membre ou un identifiant inexistant reçoit `404` code `booking_not_found`, à l'annulation comme au filtre"
  7: "Un administrateur annule la réservation de n'importe quel membre, y compris déjà commencée ou terminée, et reçoit `200` ; `cancelled_at` et `cancelled_by` sont renseignés"
  8: "Après annulation, les lignes `booking` et `booking_resource` existent toujours et le créneau libéré peut être réservé de nouveau (`201`)"
  9: "L'annulation exige session et `X-CSRF-Token` (`401` et `403` testés) ; `docs/API.md` décrit les deux routes et leurs codes"
  10: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/08-api-consultation-et-annulation.md` poussé"
recette: "sessions/08-api-consultation-et-annulation.recette.md"
---

# Session 08 — API de consultation et d'annulation des réservations

## Objectif

Permettre à chacun de consulter les réservations qu'il a le droit de voir et d'annuler selon les règles décidées par le porteur, en conservant l'historique (RG-06 à RG-09, AC-08, AC-10, AC-11).

## Références

Spécification RG-06, RG-07, RG-08, RG-09, § 5 (`GET /bookings`, `POST /bookings/{id}/cancel`), § 7, AC-08, AC-09, AC-10, AC-11.

## Décisions applicables

- Q1 (porteur) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur peut annuler n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. RG-08 est relue comme « seul un administrateur peut annuler la réservation d'un autre ».
- Q3 (porteur) : la règle de l'administrateur s'applique même si la réservation a déjà commencé ; seule une réservation déjà `annulee` lui renvoie `409`.
- Q4 et Q5 (hypothèses retenues) : `404` pour la réservation d'autrui ; période filtrée de 31 jours au plus ; 100 réservations par page.
- Conventions transverses : « Règles propres au projet » de `AGENTS.md`.

## À faire

1. Dans `app/bookings.py` : `GET /api/v1/bookings` (filtres, pagination, tri par début croissant puis identifiant) et `POST /api/v1/bookings/{id}/cancel`.
2. L'annulation met à jour `status`, `updated_at`, `cancelled_at`, `cancelled_by` ; aucune suppression.
3. Documenter dans `docs/API.md`.

## Hors périmètre

Modification d'une réservation, demande d'annulation soumise à approbation (exclue par Q1), écrans (09, 10).

## Tests et documentation existants à adapter

`tests/test_bookings_create.py` et `tests/test_bookings_concurrency.py` (session 07) restent inchangés et verts : la création n'est pas modifiée.

## Critères d'acceptation

1. `GET /api/v1/bookings` renvoie à un membre ses seules réservations (aucune de `other_member_client`), et à un administrateur celles de tous, avec pour chacune `id`, `start`, `end`, `status`, `note`, `resources` et, pour l'administrateur seulement, `user` (`id`, `display_name`)
2. Les filtres `resource_id`, `start`/`end` (31 jours au plus) et `status` (`confirmee` ou `annulee`) restreignent la liste ; une valeur invalide ou une période trop longue renvoie `400`
3. La réponse est paginée par 100 (`items`, `page`, `page_size`, `total`) ; avec 101 réservations, la page 2 contient 1 élément
4. Un administrateur obtient avec `resource_id` les réservations d'une ressource archivée (AC-10)
5. `POST /api/v1/bookings/{id}/cancel` par l'auteur avant le début renvoie `200` et `status` `annulee` ; après le début (horloge injectée) `409` code `booking_started` ; sur une réservation `annulee` `409` code `booking_not_confirmed`
6. Un membre qui vise la réservation d'un autre membre ou un identifiant inexistant reçoit `404` code `booking_not_found`, à l'annulation comme au filtre
7. Un administrateur annule la réservation de n'importe quel membre, y compris déjà commencée ou terminée, et reçoit `200` ; `cancelled_at` et `cancelled_by` sont renseignés
8. Après annulation, les lignes `booking` et `booking_resource` existent toujours et le créneau libéré peut être réservé de nouveau (`201`)
9. L'annulation exige session et `X-CSRF-Token` (`401` et `403` testés) ; `docs/API.md` décrit les deux routes et leurs codes
10. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/08-api-consultation-et-annulation.md` poussé

Le rapport de fin de session est `rapports/08-api-consultation-et-annulation.md`, d'après `rapports/MODELE.md`.
