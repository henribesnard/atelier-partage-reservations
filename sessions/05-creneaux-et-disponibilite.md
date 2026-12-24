---
numero: "05"
titre: "Règles de créneau et API de disponibilité"
phase: "B"
depend_de:
  - "04"
environnement: "CLOUD"
complexite: 2
fichiers_declares:
  - "app/timeslots.py"
  - "app/availability.py"
  - "app/web.py"
  - "app/bookings.py"
  - "app/main.py"
  - "docs/API.md"
  - "requirements.txt"
  - "tests/test_timeslots.py"
  - "tests/test_availability.py"
  - "tests/test_extension_points.py"
criteres:
  1: "`app/timeslots.py` accepte un instant ISO 8601 avec décalage ou sans décalage (lu en `Europe/Paris`) et le convertit en UTC ; `2030-03-31T10:00` (passage à l'heure d'été) donne `2030-03-31T08:00:00+00:00`"
  2: "`validate_slot` refuse avec `400` et un code distinct : fin avant ou égale au début (`invalid_interval`), durée différente de 30 minutes (`invalid_duration`), bornes hors demi-heure (`slot_not_aligned`), début avant 08 h 00 ou fin après 22 h 00 heure de Paris (`outside_opening_hours`), début passé selon l'horloge injectée (`slot_in_past`) ; il accepte `21:30–22:00`"
  3: "`GET /api/v1/availability?start=…&end=…` renvoie `401` sans session ; pour un membre, `200` avec chaque ressource `active` (`id`, `name`, `type`) et ses intervalles `busy` (`start`, `end`) issus des seules réservations `confirmee`"
  4: "Le JSON de disponibilité ne contient aucune clé `user`, `user_id`, `display_name`, `login` ni `note` (test qui parcourt toutes les clés de la réponse)"
  5: "Les filtres `type=salle` / `type=equipement` et `resource_ids=1,2` restreignent la liste ; un identifiant inconnu ou archivé renvoie `404` code `resource_not_found`"
  6: "Une période inversée renvoie `400` et une période de plus de 31 jours renvoie `400` code `period_too_long`"
  7: "Les instants renvoyés sont en ISO 8601 avec le décalage de `Europe/Paris` (`+01:00` ou `+02:00`) ; une réservation `[11:30, 12:00)` n'apparaît pas dans la période `[12:00, 14:00)`"
  8: "Les tests ne dépendent pas de l'heure réelle : ils passent avec une horloge injectée fixée, quel que soit le moment d'exécution"
  9: "`app/web.py` et `app/bookings.py` existent, exposent chacun `register(app)` sans aucune route, et `app/main.py` appelle ces deux fonctions ; le test vérifie qu'une route ajoutée par un `register` remplacé (`monkeypatch`) est servie par l'application, sans figer la liste des routes"
  10: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/05-creneaux-et-disponibilite.md` poussé"
recette: "sessions/05-creneaux-et-disponibilite.recette.md"
---

# Session 05 — Règles de créneau et API de disponibilité

## Objectif

Centraliser les règles horaires (fuseau, créneau standard, horaires d'ouverture, passé) et exposer la disponibilité des ressources sur une période, sans révéler les réservants (RG-02, RG-03, RG-05, RG-06, AC-04).

## Références

Spécification RG-02, RG-03, RG-05, RG-06, § 5 (`GET /availability`), § 4.2 (filtre par type et période), AC-04, AC-11.

## Décisions applicables

- Décisions du porteur (critique v1) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur annule n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. Chaque réservation dure exactement 30 minutes, début et fin alignés sur les demi-heures entre 08 h 00 et 22 h 00, heure de Paris ; pas de réservation de plusieurs créneaux.
- Hypothèses retenues (Q4 à Q9 de `sessions/critique.yaml`) : `404` quand un membre vise la réservation d'autrui ; limites nom 100, description 1 000, `usage_info` 500, note 500 caractères ; période consultable de 31 jours au plus ; 100 réservations par page ; un seul champ d'usage `usage_info` ; AC-12 vérifié par tests sur le HTML servi puis au jalon H01 ; pas de gestion de comptes en v1 ; `GET /resources?include_archived=true` réservé à l'administrateur.
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle).

## À faire

1. `app/timeslots.py` : lecture des instants, conversions UTC ↔ `Europe/Paris` avec `zoneinfo`, `validate_slot` (créneau unique de 30 minutes aligné, 08 h – 22 h heure de Paris, pas dans le passé), `validate_period` (début < fin, 31 jours au plus), dépendance d'horloge `get_now` substituable en test. Si `zoneinfo` ne trouve pas `Europe/Paris` dans l'environnement de CI, ajouter `tzdata` à `requirements.txt`, avec des bornes de version vérifiées sur PyPI, et le signaler dans le rapport ; sinon `requirements.txt` reste inchangé.
2. `app/availability.py` : `GET /api/v1/availability` (paramètres `start`, `end`, `type` facultatif, `resource_ids` facultatif séparé par des virgules), ressources actives seulement, intervalles occupés par les réservations `confirmee` qui chevauchent la période.
3. Enregistrer le routeur dans `app/main.py` ; documenter dans `docs/API.md` les paramètres, la forme de réponse et les codes d'erreur.
4. Points d'extension, pour que les sessions 06 et 07 avancent en parallèle sans modifier `app/main.py` : créer `app/web.py` et `app/bookings.py`, chacun avec une fonction `register(app: FastAPI) -> None` vide et documentée, et les appeler depuis la construction de l'application dans `app/main.py`.

## Hors périmètre

Création de réservation (07) — elle réutilisera `validate_slot` sans le modifier. Interface (06). Aucune route ni page dans `app/web.py` et `app/bookings.py` : ces deux fichiers ne contiennent que leur point d'extension.

## Tests et documentation existants à adapter

Aucun test existant ne fige ce comportement. Les réservations nécessaires aux tests sont insérées directement en base dans `tests/test_availability.py`.

## Critères d'acceptation

1. `app/timeslots.py` accepte un instant ISO 8601 avec décalage ou sans décalage (lu en `Europe/Paris`) et le convertit en UTC ; `2030-03-31T10:00` (passage à l'heure d'été) donne `2030-03-31T08:00:00+00:00`
2. `validate_slot` refuse avec `400` et un code distinct : fin avant ou égale au début (`invalid_interval`), durée différente de 30 minutes (`invalid_duration`), bornes hors demi-heure (`slot_not_aligned`), début avant 08 h 00 ou fin après 22 h 00 heure de Paris (`outside_opening_hours`), début passé selon l'horloge injectée (`slot_in_past`) ; il accepte `21:30–22:00`
3. `GET /api/v1/availability?start=…&end=…` renvoie `401` sans session ; pour un membre, `200` avec chaque ressource `active` (`id`, `name`, `type`) et ses intervalles `busy` (`start`, `end`) issus des seules réservations `confirmee`
4. Le JSON de disponibilité ne contient aucune clé `user`, `user_id`, `display_name`, `login` ni `note` (test qui parcourt toutes les clés de la réponse)
5. Les filtres `type=salle` / `type=equipement` et `resource_ids=1,2` restreignent la liste ; un identifiant inconnu ou archivé renvoie `404` code `resource_not_found`
6. Une période inversée renvoie `400` et une période de plus de 31 jours renvoie `400` code `period_too_long`
7. Les instants renvoyés sont en ISO 8601 avec le décalage de `Europe/Paris` (`+01:00` ou `+02:00`) ; une réservation `[11:30, 12:00)` n'apparaît pas dans la période `[12:00, 14:00)`
8. Les tests ne dépendent pas de l'heure réelle : ils passent avec une horloge injectée fixée, quel que soit le moment d'exécution
9. `app/web.py` et `app/bookings.py` existent, exposent chacun `register(app)` sans aucune route, et `app/main.py` appelle ces deux fonctions ; le test vérifie qu'une route ajoutée par un `register` remplacé (`monkeypatch`) est servie par l'application, sans figer la liste des routes
10. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/05-creneaux-et-disponibilite.md` poussé

Le rapport de fin de session est `rapports/05-creneaux-et-disponibilite.md`, d'après `rapports/MODELE.md`.
