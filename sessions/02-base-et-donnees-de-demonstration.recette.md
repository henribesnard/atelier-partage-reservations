# Recette — Session 02 : Schéma SQLite, migrations et données de démonstration

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Suite de tests | `python -m pytest -q` | tous les tests passent | 1 à 8 |
| 2 | Base neuve | `ATELIER_DB_PATH=/tmp/r02.db python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`, arrêt, puis `python -c "import sqlite3; c=sqlite3.connect('/tmp/r02.db'); print(c.execute('pragma user_version').fetchone(), c.execute('select role, count(*) from user group by role').fetchall(), c.execute('select type, count(*) from resource group by type').fetchall())"` | `(1,)`, 2 `membre` + 1 `administrateur`, 3 `salle` + 3 `equipement` | 1, 2 |
| 3 | Redémarrage sans doublon | relancer puis arrêter le serveur sur `/tmp/r02.db`, refaire la requête de comptage | mêmes nombres | 3 |
| 4 | Aucun mot de passe en clair | pour chaque mot de passe du README : `grep -rn "<mot de passe>" app/` et `grep -c "<mot de passe>" /tmp/r02.db` | aucune occurrence | 6 |
| 5 | Intégrité | lire `tests/test_database.py` | tests de clés étrangères, de déclencheur et de migration en échec présents | 4, 5, 7 |
| 6 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 8 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/02-base-et-donnees-de-demonstration.recette.md`.
