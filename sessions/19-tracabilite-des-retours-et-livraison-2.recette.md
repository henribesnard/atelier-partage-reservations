# Recette — Session 19 : Traçabilité des retours et documentation de la livraison 2

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```


| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Section des retours | lire `docs/TRACABILITE.md` | lignes R-01 à R-10, chacune avec une session S-12 à S-18 et un test `fichier::fonction` | 1 |
| 2 | Contrôle automatique | `python -m pytest -q tests/test_acceptance.py -v` | tests de traçabilité (AC, RG, retours) et de routes verts | 2, 5 |
| 3 | Clone neuf | `git clone <dépôt> /tmp/r19 && cd /tmp/r19`, puis les commandes du § 1 de la spécification | le serveur démarre, `python -m pytest` passe | 3 |
| 4 | README | lire le README | ordre des sections gardé ; limites à jour (durée, base étrangère) | 4 |
| 5 | Codes documentés | `grep -c invalid_text docs/API.md` ; `grep -c name_empty docs/API.md` ; `grep -c invalid_duration docs/API.md` | chaque résultat supérieur ou égal à 1 | 5 |
| 6 | Code inchangé | `git diff --stat origin/main -- app/` | aucun fichier | 6 |
| 7 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent, rapport poussé | 7 |

Chaque critère d'acceptation de `sessions/19-tracabilite-des-retours-et-livraison-2.md` est couvert par au moins une ligne ci-dessus. Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/19-tracabilite-des-retours-et-livraison-2.recette.md`.
