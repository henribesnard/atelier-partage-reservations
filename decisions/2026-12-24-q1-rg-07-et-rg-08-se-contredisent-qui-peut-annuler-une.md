# Décision — Q1 — RG-07 et RG-08 se contredisent : qui peut annuler une réservation, et le membre annule-t-il directement ou demande-t-il l'annulation ?

| Champ | Valeur |
| --- | --- |
| Date | 24/12/2026 |
| Statut | Décidée par le porteur de projet |
| Catégorie | Décision produit |
| Projet | Atelier partagé – réservations |
| Session | projet entier |
| Escalade | `01a2a77f-6c0b-7006-b2fa-d686c13ea847` |
| Décidé par | humain:henribesnard |

## Contexte

Question bloquante du planificateur sur la spécification.

## Question

Q1 — RG-07 et RG-08 se contredisent : qui peut annuler une réservation, et le membre annule-t-il directement ou demande-t-il l'annulation ?

## Options envisagées

- **A.** Le membre annule directement sa propre réservation avant son début ; l'administrateur annule n'importe quelle réservation confirmée : RG-08 est relue comme « seul un administrateur peut annuler la réservation d'un autre ».
- **B.** Seul l'administrateur annule ; le membre dépose une demande d'annulation qu'un administrateur traite : un état `annulation_demandee`, une file d'administration et une session de plus sont ajoutés.
- **C.** Seul le membre auteur annule, avant le début ; l'administrateur n'annule rien : RG-08 est supprimée et l'écran d'administration est en lecture seule pour les réservations.

Recommandation : Le membre annule directement sa propre réservation avant son début ; l'administrateur annule n'importe quelle réservation confirmée : RG-08 est relue comme « seul un administrateur peut annuler la réservation d'un autre ».

## Décision

Option A : Le membre annule directement sa propre réservation avant son début ; l'administrateur annule n'importe quelle réservation confirmée : RG-08 est relue comme « seul un administrateur peut annuler la réservation d'un autre ». — Décisions pour le plan : Q1 : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur peut annuler n'importe quelle réservation, sans restriction d'horaire. Aucune approbation par un tiers. Q2 : chaque créneau et chaque réservation dure exactement 30 minutes, avec début et fin alignés sur les demi-heures entre 08 h et 22 h, heure de Paris ; pas de réservation de plusieurs créneaux dans cette version. Q3 : appliquer la règle donnée pour l'administrateur, y compris si la réservation a déjà commencé. Q4 à Q9 : retenir les hypothèses simples indiquées dans la critique, compatibles avec la spécification ; vérifier réellement au clavier et à 390 px au jalon H01. Pour AC-01, inclure requirements.txt dans requirements-dev.txt afin que la commande d'installation spécifiée installe FastAPI et uvicorn. Raisons : respecter les décisions du porteur, la confidentialité et le périmètre minimal, sans mécanisme supplémentaire.

## Conséquences

Cette décision est consignée avant toute reprise (RG-11) et injectée dans le prompt des passes suivantes du projet.
