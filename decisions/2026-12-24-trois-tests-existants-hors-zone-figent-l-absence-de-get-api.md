# Décision — Trois tests existants hors zone figent l'absence de GET /api/v1/bookings (405 attendu) et l'ajout d'une seule route par app.bookings.register : tests/test_bookings_create.py::test_get_is_not_served_by_this_session, ::test_route_is_registered_by_register et tests/test_extension_points.py::test_default_register_adds_no_route[bookings]. La session 08 doit servir GET /api/v1/bookings (critère 1), ce qui est incompatible avec ces tests. Autorisez-vous leur adaptation pour cette session ?

| Champ | Valeur |
| --- | --- |
| Date | 24/12/2026 |
| Statut | Décidée par le porteur de projet |
| Catégorie | Incident technique |
| Projet | Atelier partagé – réservations |
| Session | 08 — API de consultation et d'annulation des réservations |
| Escalade | `01a2a8a9-80a8-7006-b5aa-c1b44fa95a99` |
| Décidé par | humain:henribesnard |

## Contexte

Session 08 « API de consultation et d'annulation des réservations », 1 passe(s) lancée(s), état EN_DEVELOPPEMENT.
Motif : Trois tests existants hors zone figent l'absence de GET /api/v1/bookings (405 attendu) et l'ajout d'une seule route par app.bookings.register : tests/test_bookings_create.py::test_get_is_not_served_by_this_session, ::test_route_is_registered_by_register et tests/test_extension_points.py::test_default_register_adds_no_route[bookings]. La session 08 doit servir GET /api/v1/bookings (critère 1), ce qui est incompatible avec ces tests. Autorisez-vous leur adaptation pour cette session ?
L'agent dit devoir modifier des fichiers hors des zones de cette session :
- `tests/test_bookings_create.py`
- `tests/test_extension_points.py`
Si vous les autorisez, Cadence élargit lui-même le périmètre de cette seule session, puis la relance. Un test s'y adapte sans être supprimé ni affaibli : les contrôles et la recette le vérifient.
Autres options de l'agent, à reprendre en réponse libre :
- Laisser la session bloquée et reprendre plus tard depuis sa fiche
Les autres réponses sont transmises telles quelles à l'agent, qui reprend la session.
Si vous corrigez vous-même un fichier sur `main`, poussez-le avant de répondre : la session reprend aussitôt, à partir de ce que `main` contient à ce moment-là.

## Question

Trois tests existants hors zone figent l'absence de GET /api/v1/bookings (405 attendu) et l'ajout d'une seule route par app.bookings.register : tests/test_bookings_create.py::test_get_is_not_served_by_this_session, ::test_route_is_registered_by_register et tests/test_extension_points.py::test_default_register_adds_no_route[bookings]. La session 08 doit servir GET /api/v1/bookings (critère 1), ce qui est incompatible avec ces tests. Autorisez-vous leur adaptation pour cette session ?

## Options envisagées

- **A.** Autoriser ces fichiers pour cette session : `tests/test_bookings_create.py`, `tests/test_extension_points.py`
- **B.** Autoriser tests/test_bookings_create.py et tests/test_extension_points.py pour la session 08 : les attentes 405 deviennent « GET /api/v1/bookings est servi (401 sans session, 200 connecté) », et le cas bookings de test_extension_points vérifie que register ajoute exactement POST /bookings, GET /bookings et POST /bookings/{id}/cancel ; aucun test supprimé ; CI verte
- **C.** Ne pas autoriser : la session reste bloquée, la CI reste rouge sur ces trois tests et la recette ne peut pas commencer
- **D.** Laisser la session bloquée : vous reprendrez plus tard, depuis sa fiche

Recommandation : Autoriser ces fichiers pour cette session, si les adapter fait bien partie de ce que vous attendez.

## Décision

Option A : Autoriser ces fichiers pour cette session : `tests/test_bookings_create.py`, `tests/test_extension_points.py` — Adapte seulement les attentes devenues fausses : GET /api/v1/bookings doit être servi, 401 sans session et 200 connecté. Aucun test supprimé ni désactivé. N'écris aucun test qui interdit des routes ou des pages que les sessions 09, 10 et 11 doivent ajouter.

## Conséquences

Cette décision est consignée avant toute reprise (RG-11) et injectée dans le prompt des passes suivantes de la session 08 — API de consultation et d'annulation des réservations.
