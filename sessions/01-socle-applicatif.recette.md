# Recette — Session 01 : Socle applicatif FastAPI, santé et format d'erreur

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Installation depuis un environnement neuf | `python -m pip install -r requirements-dev.txt` puis `python -c 'import fastapi, uvicorn'` | aucune erreur | 1 |
| 2 | Suite de tests | `python -m pytest -q` | tous les tests passent | 2 à 7, 9 |
| 3 | Santé | lancer `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`, puis `curl -s http://127.0.0.1:8000/api/v1/health` | `{"status":"ok"}` | 2 |
| 4 | Erreur de route | `curl -s -i http://127.0.0.1:8000/api/v1/inexistant` | `404` et corps `{"erreur": …}` | 4 |
| 5 | Pas de 422 | `grep -rn 422 tests/test_errors.py` et lecture du test | le test affirme `400` | 3 |
| 6 | Écoute locale | lire le README et `docs/API.md` | seul `127.0.0.1` est proposé | 8 |
| 7 | Fichiers ignorés | `git check-ignore data/atelier.db junit.xml` | les deux chemins sont listés | 7 |
| 8 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 9 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/01-socle-applicatif.recette.md`.
