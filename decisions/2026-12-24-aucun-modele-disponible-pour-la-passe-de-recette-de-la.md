# Décision — Aucun modèle disponible pour la passe de recette de la session 01 : que faire ?

| Champ | Valeur |
| --- | --- |
| Date | 24/12/2026 |
| Statut | Décidée par le porteur de projet |
| Catégorie | Incident technique |
| Projet | Atelier partagé – réservations |
| Session | 01 — Socle applicatif FastAPI, santé et format d'erreur |
| Escalade | `01a2a7b0-2172-7008-b7f6-336a50970c02` |
| Décidé par | humain:henribesnard |

## Contexte

Session 01 « Socle applicatif FastAPI, santé et format d'erreur », 1 passe(s) lancée(s), état EN_RECETTE.
Motif : Aucun modèle disponible pour la passe de recette de la session 01 : que faire ?
Raison : aucun modèle de niveau suffisant (complexité 2) : niveau 1 par défaut, jamais évalué, pour claude-sonnet-5-5, mistral-large-4-0, mistral-small-2603 ; aucun modèle distinct de ceux qui ont développé la session pour la recette (RG-02).
Complexité retenue : 2.
Modèles écartés :
- claude-opus-5-5 : a développé ou corrigé la session (RG-02)
- claude-sonnet-5-5 : niveau 1 < complexité 2
- mistral-large-4 : exclu par le porteur
- mistral-large-4-0 : niveau 1 < complexité 2
- mistral-small-2603 : niveau 1 < complexité 2
Une option « …, puis reprendre » se fait d'abord (écran Réglages) ; répondre relance la session aussitôt. Une session laissée bloquée se reprend depuis sa fiche.

## Question

Aucun modèle disponible pour la passe de recette de la session 01 : que faire ?

## Options envisagées

- **A.** Ajouter une clé d'API ou un abonnement (autre fournisseur de préférence) ; ou réintégrer un modèle exclu, puis reprendre
- **B.** Accepter un modèle de niveau inférieur pour cette session : claude-sonnet-5-5, mistral-large-4-0, mistral-small-2603
- **C.** Accepter un modèle de niveau inférieur pour tout le projet : révocable dans Réglages
- **D.** Laisser la session bloquée

Recommandation : Ajouter une clé d'API ou un abonnement (autre fournisseur de préférence) ; ou réintégrer un modèle exclu, puis reprendre

## Décision

Option C : Accepter un modèle de niveau inférieur pour tout le projet : révocable dans Réglages

## Conséquences

Cette décision est consignée avant toute reprise (RG-11) et injectée dans le prompt des passes suivantes de la session 01 — Socle applicatif FastAPI, santé et format d'erreur.
