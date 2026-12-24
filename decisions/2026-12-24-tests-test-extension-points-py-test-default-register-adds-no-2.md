# Décision — tests/test_extension_points.py::test_default_register_adds_no_route[bookings] (session 05) vérifie que app.bookings.register n'ajoute aucune route, alors que la session 07 doit y enregistrer POST /api/v1/bookings. Ce fichier est hors des zones de la session. Autorisez-vous sa mise à jour pour cette session ?

| Champ | Valeur |
| --- | --- |
| Date | 24/12/2026 |
| Statut | Décidée par le porteur de projet |
| Catégorie | Incident technique |
| Projet | Atelier partagé – réservations |
| Session | 07 — API de création atomique d'une réservation multi-ressources |
| Escalade | `01a2a826-69d3-7006-99a0-33d057feb2ad` |
| Décidé par | humain:henribesnard |

## Contexte

Session 07 « API de création atomique d'une réservation multi-ressources », 1 passe(s) lancée(s), état EN_DEVELOPPEMENT.
Motif : tests/test_extension_points.py::test_default_register_adds_no_route[bookings] (session 05) vérifie que app.bookings.register n'ajoute aucune route, alors que la session 07 doit y enregistrer POST /api/v1/bookings. Ce fichier est hors des zones de la session. Autorisez-vous sa mise à jour pour cette session ?
L'agent dit devoir modifier des fichiers hors des zones de cette session :
- `tests/test_extension_points.py`
Si vous les autorisez, Cadence élargit lui-même le périmètre de cette seule session, puis la relance. Un test s'y adapte sans être supprimé ni affaibli : les contrôles et la recette le vérifient.
Les autres réponses sont transmises telles quelles à l'agent, qui reprend la session.
Si vous corrigez vous-même un fichier sur `main`, poussez-le avant de répondre : la session reprend aussitôt, à partir de ce que `main` contient à ce moment-là.

## Question

tests/test_extension_points.py::test_default_register_adds_no_route[bookings] (session 05) vérifie que app.bookings.register n'ajoute aucune route, alors que la session 07 doit y enregistrer POST /api/v1/bookings. Ce fichier est hors des zones de la session. Autorisez-vous sa mise à jour pour cette session ?

## Options envisagées

- **A.** Autoriser ces fichiers pour cette session : `tests/test_extension_points.py`
- **B.** Autoriser tests/test_extension_points.py pour la session 07 : une passe de correction limite test_default_register_adds_no_route au module web et remplace le cas bookings par une vérification que register sert POST /api/v1/bookings ; la CI devient verte sans affaiblir le contrôle du module web
- **C.** Ne pas autoriser : la session reste bloquée, la CI reste rouge sur ce test et la recette ne peut pas commencer
- **D.** Laisser la session bloquée : vous reprendrez plus tard, depuis sa fiche

Recommandation : Autoriser ces fichiers pour cette session, si les adapter fait bien partie de ce que vous attendez.

## Décision

Option A : Autoriser ces fichiers pour cette session : `tests/test_extension_points.py` — Adapte seulement le cas bookings : bookings.register doit ajouter POST /api/v1/bookings. Garde le contrôle du cas web. Aucun test supprimé ni désactivé.

## Conséquences

Cette décision est consignée avant toute reprise (RG-11) et injectée dans le prompt des passes suivantes de la session 07 — API de création atomique d'une réservation multi-ressources.
