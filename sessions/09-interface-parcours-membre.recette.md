# Recette — Session 09 : Interface : parcours membre (nouvelle réservation, mes réservations)

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Suite de tests | `python -m pytest -q` | tous les tests passent | 1 à 10 |
| 2 | Réservation au clavier | connecté en membre, uniquement au clavier : `/nouvelle-reservation`, cocher deux ressources, choisir une date à venir et 10:00 | résumé avec les deux ressources et 10:00 – 10:30 | 2, 3 |
| 3 | Succès | « Confirmer la réservation » | message de succès, lien vers « Mes réservations » | 4 |
| 4 | Conflit | second membre, même ressource et même créneau | message citant la ressource, aucun nom de membre | 4, 7 |
| 5 | Mes réservations | ouvrir `/mes-reservations` | réservation « Confirmée » dans « À venir » | 5 |
| 6 | Annulation | « Annuler la réservation », confirmer | succès visible, état « Annulée » | 6 |
| 7 | 390 px | outils de développement, largeur 390 px, sur les deux pages | aucun défilement horizontal, boutons atteignables | 8 |
| 8 | Erreur réseau | arrêter le serveur, confirmer une réservation | message d'erreur réseau, aucun succès | 7 |
| 9 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 10 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/09-interface-parcours-membre.recette.md`.
