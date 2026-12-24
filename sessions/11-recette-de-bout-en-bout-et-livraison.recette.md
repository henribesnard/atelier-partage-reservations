# Recette — Session 11 : Tests de bout en bout, traçabilité et documentation de livraison

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Clone neuf | `git clone <dépôt> /tmp/r11 && cd /tmp/r11`, puis les commandes du § 1 de la spécification | le serveur démarre, `python -m pytest` passe | 3 |
| 2 | Tests d'acceptation | `python -m pytest -q tests/test_acceptance.py -v` | un test `test_ac_02` à `test_ac_11`, tous verts | 1 |
| 3 | Traçabilité | lire `docs/TRACABILITE.md` | AC-01 à AC-13 et RG-01 à RG-10 présents, chacun avec un test | 2 |
| 4 | README | lire le README | sections dans l'ordre demandé, limites de la v1 explicites | 4 |
| 5 | API documentée | exécuter la vérification de la liste des routes décrite dans le rapport | aucune route absente de `docs/API.md` | 5 |
| 6 | Code inchangé | `git diff --stat origin/main -- app/` | aucun fichier | 6 |
| 7 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 7 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/11-recette-de-bout-en-bout-et-livraison.recette.md`.
