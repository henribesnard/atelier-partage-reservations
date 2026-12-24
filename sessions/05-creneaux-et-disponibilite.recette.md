# Recette — Session 05 : Règles de créneau et API de disponibilité

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Suite de tests | `python -m pytest -q` | tous les tests passent | 1 à 10 |
| 2 | Règles de créneau | `python -m pytest -q tests/test_timeslots.py -v` | un test par code d'erreur et un test du passage à l'heure d'été | 1, 2 |
| 3 | Disponibilité membre | connecté en membre, `curl -s -b 'atelier_session=<valeur>' 'http://127.0.0.1:8000/api/v1/availability?start=2030-06-03T08:00&end=2030-06-03T22:00&type=salle'` | `200`, 3 salles, décalage `+02:00` | 3, 5, 7 |
| 4 | Confidentialité | lire le test qui parcourt les clés | `user`, `display_name`, `note` absents | 4 |
| 5 | Période trop longue | même requête avec `end=2030-07-10T08:00` | `400` code `period_too_long` | 6 |
| 6 | Sans session | même requête sans cookie | `401` | 3 |
| 7 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 10 |
| 8 | Points d'extension | `python -m pytest -q tests/test_extension_points.py -v`, puis lire `app/web.py`, `app/bookings.py` et `app/main.py` | tests verts ; les deux modules ne contiennent que `register(app)`, sans route, et `app/main.py` les appelle | 9 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/05-creneaux-et-disponibilite.recette.md`.
