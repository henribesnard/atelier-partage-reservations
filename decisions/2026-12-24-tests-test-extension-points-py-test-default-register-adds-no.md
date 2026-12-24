# Décision — tests/test_extension_points.py::test_default_register_adds_no_route[web] (session 05) exige que app.web.register n'ajoute aucune route, alors que la session 06 doit y enregistrer /, /connexion, /disponibilite et /static. Le fichier de session affirme qu'aucun test existant ne fige ce comportement. Autorisez-vous la session 06 à modifier ce fichier de test ?

| Champ | Valeur |
| --- | --- |
| Date | 24/12/2026 |
| Statut | Décidée par le porteur de projet |
| Catégorie | Incident technique |
| Projet | Atelier partagé – réservations |
| Session | 06 — Interface : connexion et disponibilité (première tranche démontrable) |
| Escalade | `01a2a825-076f-7006-9b8a-c271b99314b4` |
| Décidé par | humain:henribesnard |

## Contexte

Session 06 « Interface : connexion et disponibilité (première tranche démontrable) », 1 passe(s) lancée(s), état EN_DEVELOPPEMENT.
Motif : tests/test_extension_points.py::test_default_register_adds_no_route[web] (session 05) exige que app.web.register n'ajoute aucune route, alors que la session 06 doit y enregistrer /, /connexion, /disponibilite et /static. Le fichier de session affirme qu'aucun test existant ne fige ce comportement. Autorisez-vous la session 06 à modifier ce fichier de test ?
L'agent dit devoir modifier des fichiers hors des zones de cette session :
- `tests/test_extension_points.py`
Si vous les autorisez, Cadence élargit lui-même le périmètre de cette seule session, puis la relance. Un test s'y adapte sans être supprimé ni affaibli : les contrôles et la recette le vérifient.
Autres options de l'agent, à reprendre en réponse libre :
- Ne pas autoriser : la session 06 ne peut pas livrer ses routes sans laisser ce test rouge ; la passe reste bloquée et la CI rouge.
Les autres réponses sont transmises telles quelles à l'agent, qui reprend la session.
Si vous corrigez vous-même un fichier sur `main`, poussez-le avant de répondre : la session reprend aussitôt, à partir de ce que `main` contient à ce moment-là.

## Question

tests/test_extension_points.py::test_default_register_adds_no_route[web] (session 05) exige que app.web.register n'ajoute aucune route, alors que la session 06 doit y enregistrer /, /connexion, /disponibilite et /static. Le fichier de session affirme qu'aucun test existant ne fige ce comportement. Autorisez-vous la session 06 à modifier ce fichier de test ?

## Options envisagées

- **A.** Autoriser ces fichiers pour cette session : `tests/test_extension_points.py`
- **B.** Autoriser tests/test_extension_points.py pour la session 06 : la passe suivante restreint test_default_register_adds_no_route au module bookings (le cas web est couvert par tests/test_pages_connexion_disponibilite.py) ; CI verte sans affaiblir le contrôle de bookings.
- **C.** Autoriser le fichier et remplacer le cas web par un test qui vérifie que web.register ajoute exactement les routes de l'interface sans masquer /api/v1 ; un peu plus de travail, contrôle équivalent.
- **D.** Laisser la session bloquée : vous reprendrez plus tard, depuis sa fiche

Recommandation : Autoriser ces fichiers pour cette session, si les adapter fait bien partie de ce que vous attendez.

## Décision

Option A : Autoriser ces fichiers pour cette session : `tests/test_extension_points.py` — Adapte seulement le cas web : web.register doit ajouter les routes de l'interface sans masquer /api/v1. Garde le contrôle du cas bookings. Aucun test supprimé ni désactivé.

## Conséquences

Cette décision est consignée avant toute reprise (RG-11) et injectée dans le prompt des passes suivantes de la session 06 — Interface : connexion et disponibilité (première tranche démontrable).
