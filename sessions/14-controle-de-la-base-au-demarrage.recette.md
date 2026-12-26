# Recette — Session 14 : Contrôle de la base au démarrage

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Reproduction du défaut sur `main` (le test nouveau doit y échouer) :

```bash
git worktree add /tmp/r14-main origin/main
cp tests/test_database_guard.py /tmp/r14-main/tests/
(cd /tmp/r14-main && python -m pytest -q tests/test_database_guard.py)   # au moins un échec attendu
git worktree remove --force /tmp/r14-main
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Reproduction sur `main` | bloc « Reproduction » ci-dessus | les tests des retours 2, 3 et 8 échouent sur `main` | 1, 2 |
| 2 | Base étrangère | `python3 -c "import sqlite3; c=sqlite3.connect('/tmp/etr.db'); c.execute('CREATE TABLE notes (t TEXT)'); c.execute(\"INSERT INTO notes VALUES ('fictif')\"); c.commit()"` ; `sha256sum /tmp/etr.db` ; `ATELIER_DB_PATH=/tmp/etr.db python -m uvicorn app.main:app --host 127.0.0.1 --port 8000; echo $?` ; `sha256sum /tmp/etr.db` | arrêt, code non nul, message français sans `Traceback`, empreinte identique | 1, 2, 3 |
| 3 | Fichier texte et dossier | `echo texte > /tmp/t.txt` puis même lancement avec `ATELIER_DB_PATH=/tmp/t.txt`, puis `mkdir -p /tmp/r14-dossier` et `ATELIER_DB_PATH=/tmp/r14-dossier` | arrêt, code non nul, message français distinct, sans `Traceback` ; fichier et dossier inchangés | 2, 3 |
| 4 | Autres refus | `python -m pytest -q tests/test_database_guard.py -v` | version trop récente, table manquante, schéma avec `user_version` 0 refusés, fichiers inchangés | 4 |
| 5 | Bases acceptées | lancement avec `ATELIER_DB_PATH` sur un chemin absent, puis sur un fichier vide (`: > /tmp/vide.db`), puis relancement sur la même base | démarrage, `curl -s http://127.0.0.1:8000/api/v1/health` renvoie `{"status":"ok"}` ; données conservées au second démarrage | 5 |
| 6 | Tests existants | `python -m pytest -q tests/test_database.py tests/test_startup.py -v` ; `git diff origin/main -- tests/test_database.py` | verts ; vérifications de données et de `user_version` gardées | 6 |
| 7 | README | lire la section sur la base | bases acceptées et refusées décrites | 7 |
| 8 | CI | onglet Checks de la pull request ; `python -m pytest` | job vert, artefact `junit` présent, rapport poussé | 8 |

Chaque critère d'acceptation de `sessions/14-controle-de-la-base-au-demarrage.md` est couvert par au moins une ligne ci-dessus. Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/14-controle-de-la-base-au-demarrage.recette.md`.
