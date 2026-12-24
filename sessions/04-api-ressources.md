---
numero: "04"
titre: "API des ressources : consultation, création et archivage"
phase: "B"
depend_de:
  - "03"
environnement: "CLOUD"
complexite: 2
fichiers_declares:
  - "app/resources.py"
  - "app/main.py"
  - "docs/API.md"
  - "tests/test_resources.py"
criteres:
  1: "`GET /api/v1/resources` renvoie `401` sans session et, pour un membre, les seules ressources `active` avec `id`, `type`, `name`, `description`, `capacity`, `usage_info`, `status`"
  2: "`GET /api/v1/resources?type=salle` (ou `equipement`) filtre par type ; un autre type renvoie `400`"
  3: "`GET /api/v1/resources?include_archived=true` renvoie aussi les ressources `archivee` à un administrateur et `403` à un membre"
  4: "`POST /api/v1/resources` par un administrateur renvoie `201` et une ressource `active` ; nom vide ou de plus de 100 caractères, description de plus de 1 000, `usage_info` de plus de 500, `usage_info` sur un `equipement`, capacité non entière ou inférieure à 1, ou champ inconnu renvoient `400`"
  5: "`POST /api/v1/resources/{id}/archive` par un administrateur renvoie `200` avec `status` `archivee` ; identifiant inconnu `404` ; ressource déjà archivée `409`"
  6: "Un membre reçoit `403` sur les deux routes `POST`, même s'il ajoute `\"role\": \"administrateur\"` au corps ou un en-tête inventé (AC-09)"
  7: "Après archivage, les lignes `booking` et `booking_resource` qui la référencent sont toujours présentes (test qui compte les lignes)"
  8: "Chaque erreur suit le format `{\"erreur\": {\"code\", \"message\"}}` sans trace ni requête SQL ; `docs/API.md` décrit les trois routes et leurs codes"
  9: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/04-api-ressources.md` poussé"
recette: "sessions/04-api-ressources.recette.md"
---

# Session 04 — API des ressources : consultation, création et archivage

## Objectif

Exposer le catalogue des ressources aux membres et permettre à l'administrateur de créer et d'archiver une ressource, contrôles faits par l'API (RG-01, RG-09, AC-04, AC-09, AC-10, AC-11).

## Références

Spécification RG-01, RG-09, § 5 (`GET /resources`, `POST /resources`, `POST /resources/{id}/archive`), § 7, AC-04, AC-09, AC-10, AC-11.

## Décisions applicables

- Décisions du porteur (critique v1) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur annule n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. Chaque réservation dure exactement 30 minutes, début et fin alignés sur les demi-heures entre 08 h 00 et 22 h 00, heure de Paris ; pas de réservation de plusieurs créneaux.
- Hypothèses retenues (Q4 à Q9 de `sessions/critique.yaml`) : `404` quand un membre vise la réservation d'autrui ; limites nom 100, description 1 000, `usage_info` 500, note 500 caractères ; période consultable de 31 jours au plus ; 100 réservations par page ; un seul champ d'usage `usage_info` ; AC-12 vérifié par tests sur le HTML servi puis au jalon H01 ; pas de gestion de comptes en v1 ; `GET /resources?include_archived=true` réservé à l'administrateur.
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle).

## À faire

1. `app/resources.py` : les trois routes, avec les dépendances `current_user` / `require_admin` et la vérification anti-CSRF de la session 03.
2. Validation stricte du corps de création (`type`, `name`, `description`, `capacity` facultative, `usage_info` facultatif réservé aux salles), noms rognés et non vides, champs inconnus refusés.
3. L'archivage fixe `status = 'archivee'` et `archived_at` ; aucune suppression.
4. Enregistrer le routeur dans `app/main.py` ; documenter dans `docs/API.md`.

## Hors périmètre

Disponibilité (05), réservations (07, 08), désarchivage et modification d'une ressource (suite proposée), interface d'administration (10).

## Tests et documentation existants à adapter

Aucun test existant ne fige ce comportement. Les fixtures utiles qui manquent se définissent dans `tests/test_resources.py`, pas dans `tests/conftest.py`.

## Critères d'acceptation

1. `GET /api/v1/resources` renvoie `401` sans session et, pour un membre, les seules ressources `active` avec `id`, `type`, `name`, `description`, `capacity`, `usage_info`, `status`
2. `GET /api/v1/resources?type=salle` (ou `equipement`) filtre par type ; un autre type renvoie `400`
3. `GET /api/v1/resources?include_archived=true` renvoie aussi les ressources `archivee` à un administrateur et `403` à un membre
4. `POST /api/v1/resources` par un administrateur renvoie `201` et une ressource `active` ; nom vide ou de plus de 100 caractères, description de plus de 1 000, `usage_info` de plus de 500, `usage_info` sur un `equipement`, capacité non entière ou inférieure à 1, ou champ inconnu renvoient `400`
5. `POST /api/v1/resources/{id}/archive` par un administrateur renvoie `200` avec `status` `archivee` ; identifiant inconnu `404` ; ressource déjà archivée `409`
6. Un membre reçoit `403` sur les deux routes `POST`, même s'il ajoute `"role": "administrateur"` au corps ou un en-tête inventé (AC-09)
7. Après archivage, les lignes `booking` et `booking_resource` qui la référencent sont toujours présentes (test qui compte les lignes)
8. Chaque erreur suit le format `{"erreur": {"code", "message"}}` sans trace ni requête SQL ; `docs/API.md` décrit les trois routes et leurs codes
9. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/04-api-ressources.md` poussé

Le rapport de fin de session est `rapports/04-api-ressources.md`, d'après `rapports/MODELE.md`.
