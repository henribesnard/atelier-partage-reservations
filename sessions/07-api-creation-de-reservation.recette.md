# Recette — Session 07 : API de création atomique d'une réservation multi-ressources

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Suite de tests | `python -m pytest -q` | tous les tests passent | 1 à 10 |
| 2 | Concurrence | `python -m pytest -q tests/test_bookings_concurrency.py -v` | tests verts, 20 répétitions | 7 |
| 3 | Réservation multi-ressources | connecté en membre, `POST /api/v1/bookings` avec deux ressources et `start=2030-06-03T10:00`, `end=2030-06-03T10:30` | `201`, deux ressources dans la réponse | 1 |
| 4 | Conflit | même requête avec un autre membre et une seule des deux ressources | `409` `booking_conflict`, `details.resource_ids`, aucun nom | 4 |
| 5 | Pas de reste partiel | compter les lignes : `python -c "import sqlite3; c=sqlite3.connect('<base>'); print(c.execute('select count(*) from booking').fetchone(), c.execute('select count(*) from booking_resource').fetchone())"` avant et après le conflit | comptes inchangés | 5 |
| 6 | Créneau invalide | `start=2030-06-03T10:00`, `end=2030-06-03T11:00` | `400` `invalid_duration` | 2 |
| 7 | Transaction | lire `app/bookings.py` | `BEGIN IMMEDIATE` englobe vérification et écriture | 8 |
| 8 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 10 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/07-api-creation-de-reservation.recette.md`.
