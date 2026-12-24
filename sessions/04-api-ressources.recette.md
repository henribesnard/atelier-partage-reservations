# Recette — Session 04 : API des ressources : consultation, création et archivage

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Suite de tests | `python -m pytest -q` | tous les tests passent | 1 à 9 |
| 2 | Liste membre | connecté en membre (cookie et `X-CSRF-Token` obtenus comme en recette 03), `curl -s -b 'atelier_session=<valeur>' 'http://127.0.0.1:8000/api/v1/resources?type=salle'` | 3 salles actives | 1, 2 |
| 3 | Archivées refusées au membre | même cookie, `?include_archived=true` | `403` | 3 |
| 4 | Création par l'administrateur | connecté en administrateur, `POST /api/v1/resources` avec `{"type": "equipement", "name": "Perceuse fictive", "description": "Démonstration"}` | `201`, `status` `active` | 4 |
| 5 | Création par un membre | même requête avec le cookie d'un membre et `"role": "administrateur"` dans le corps | `403` | 6 |
| 6 | Archivage | `POST /api/v1/resources/<id>/archive` deux fois en administrateur | `200` puis `409` | 5 |
| 7 | Historique conservé | lire `tests/test_resources.py` | un test compte `booking` et `booking_resource` avant et après archivage | 7 |
| 8 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 9 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/04-api-ressources.recette.md`.
