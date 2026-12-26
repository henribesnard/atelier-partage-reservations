# Recette — Session 13 : Nom de ressource sans caractère visible refusé

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Reproduction du défaut sur `main` (le test nouveau doit y échouer) :

```bash
git worktree add /tmp/r13-main origin/main
cp tests/test_resources.py /tmp/r13-main/tests/
(cd /tmp/r13-main && python -m pytest -q tests/test_resources.py)   # au moins un échec attendu
git worktree remove --force /tmp/r13-main
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Reproduction sur `main` | bloc « Reproduction » ci-dessus | le test du nom U+200B échoue sur `main` | 1 |
| 2 | Nom invisible refusé | `python -m pytest -q tests/test_resources.py -k 'name' -v` | `400` `name_empty` pour chaque nom invisible, aucune ligne ajoutée | 1, 2 |
| 3 | Noms ordinaires acceptés | même commande | `201` pour `Perceuse`, `Atelier vélo`, `Salle 東`, `3D`, `#1`, `e` + U+0301 | 3 |
| 4 | Autres champs | lire le test du critère 4 | description ou `usage_info` en U+200B seul acceptés | 4 |
| 5 | Écran Administration | en `admin` dans le navigateur, créer une ressource dont le nom est un espace de largeur nulle (copier U+200B) | message de l'API affiché, jamais « Ressource créée », aucune ressource ajoutée à la liste | 5 |
| 6 | Documentation | `grep -n name_empty docs/API.md` | règle du nom visible décrite | 6 |
| 7 | CI | onglet Checks de la pull request ; `python -m pytest` | job vert, artefact `junit` présent, rapport poussé | 7 |

Chaque critère d'acceptation de `sessions/13-nom-de-ressource-visible.md` est couvert par au moins une ligne ci-dessus. Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/13-nom-de-ressource-visible.recette.md`.
