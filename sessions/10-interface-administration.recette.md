# Recette — Session 10 : Interface : parcours administrateur

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Suite de tests | `python -m pytest -q` | tous les tests passent | 1 à 9 |
| 2 | Accès membre | connecté en membre, ouvrir `/administration` | « Accès réservé aux administrateurs », aucune donnée ; pas de lien « Administration » | 1, 2 |
| 3 | Refus API | cookie et jeton d'un membre : `curl -s -i -X POST -H 'X-CSRF-Token: <jeton>' -H 'Content-Type: application/json' -b 'atelier_session=<valeur>' -d '{"type": "salle", "name": "Test", "description": "x"}' http://127.0.0.1:8000/api/v1/resources` | `403` | 2 |
| 4 | Vue et filtres | connecté en administrateur : filtrer par ressource, période et état | réservations de tous les membres, nom affiché de l'auteur | 3 |
| 5 | Création | créer une salle au clavier, avec un nom de 101 caractères puis un nom valide | message `400` puis succès | 5 |
| 6 | Archivage | « Archiver » la nouvelle salle, refuser puis confirmer | rien ne change au refus ; ressource archivée à la confirmation, toujours filtrable dans la vue des réservations | 6, 3 |
| 7 | Pas de suppression | `grep -rni supprimer app/static/` | aucune occurrence | 7 |
| 8 | 390 px | largeur 390 px | aucun défilement horizontal | 8 |
| 9 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 9 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/10-interface-administration.recette.md`.
