# Décision — tests/test_bookings_create.py::test_note_never_appears_in_logs (ligne 642, session 07) exige que le message d'une exception interne ('panne simulée') figure dans le journal, ce que le retour 9 interdit. Autorisez-vous la session 15 à modifier ce fichier pour adapter cette seule assertion ?

| Champ | Valeur |
| --- | --- |
| Date | 26/12/2026 |
| Statut | Décidée par le porteur de projet |
| Catégorie | Incident technique |
| Projet | Atelier partagé – réservations |
| Session | 15 — Journal d'erreur interne sans valeur saisie |
| Escalade | `01a2b1f7-0a69-7006-9c8f-4aa144e380d4` |
| Décidé par | humain:henribesnard |

## Contexte

Session 15 « Journal d'erreur interne sans valeur saisie », 1 passe(s) lancée(s), état EN_DEVELOPPEMENT.
L'agent dit devoir modifier des fichiers hors des zones de cette session :
- `tests/test_bookings_create.py`
Si vous les autorisez, Cadence élargit lui-même le périmètre de cette seule session, puis la relance. Un test s'y adapte sans être supprimé ni affaibli : les contrôles et la recette le vérifient.
Ce que l'agent proposait à ce sujet. Seule l'option de Cadence élargit vraiment le périmètre ; recopiez en précision la manière de faire qui vous convient :
- Autoriser tests/test_bookings_create.py pour la session 15 : une passe de correction remplace la ligne 642 par l'absence du message et la présence du type RuntimeError ; la CI redevient verte, le reste du test est inchangé
- Ne pas autoriser : la session 15 reste bloquée et la CI rouge, le retour 9 n'est pas livré
Les autres réponses sont transmises telles quelles à l'agent, qui reprend la session.
« Laisser la session bloquée » ne relance rien : vous la reprendrez depuis sa fiche.
Si vous corrigez vous-même un fichier sur `main`, poussez-le avant de répondre : la session reprend aussitôt, à partir de ce que `main` contient à ce moment-là.

## Question

tests/test_bookings_create.py::test_note_never_appears_in_logs (ligne 642, session 07) exige que le message d'une exception interne ('panne simulée') figure dans le journal, ce que le retour 9 interdit. Autorisez-vous la session 15 à modifier ce fichier pour adapter cette seule assertion ?

## Options envisagées

- **A.** Autoriser ces fichiers pour cette session : `tests/test_bookings_create.py`
- **B.** Renoncer au retour 9 pour les messages d'exception : le journal garderait des valeurs saisies, contraire à l'attendu du porteur
- **C.** Laisser la session bloquée : vous reprendrez plus tard, depuis sa fiche

Recommandation : Autoriser ces fichiers pour cette session, si les adapter fait bien partie de ce que vous attendez.

## Décision

Option A : Autoriser ces fichiers pour cette session : `tests/test_bookings_create.py` — Adapte seulement cette assertion : vérifie que le message « panne simulée » est absent du journal, et que le type RuntimeError et l'identifiant de corrélation y figurent. Mets à jour le commentaire au-dessus. Garde toutes les vérifications sur la note, et ne supprime aucun test.

## Conséquences

Cette décision est consignée avant toute reprise (RG-11) et injectée dans le prompt des passes suivantes de la session 15 — Journal d'erreur interne sans valeur saisie.
