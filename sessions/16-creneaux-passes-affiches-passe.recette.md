# Recette — Session 16 : Créneaux passés affichés « Passé »

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Reproduction du défaut sur `main` (le test nouveau doit y échouer) :

```bash
git worktree add /tmp/r16-main origin/main
cp tests/test_availability.py /tmp/r16-main/tests/
(cd /tmp/r16-main && python -m pytest -q tests/test_availability.py)   # au moins un échec attendu
git worktree remove --force /tmp/r16-main
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Reproduction sur `main` | bloc « Reproduction » ci-dessus | le test du champ `now` échoue sur `main` | 1 |
| 2 | Champ `now` | `python -m pytest -q tests/test_availability.py -k now -v` | `now` égal à l'instant injecté, clés par ressource inchangées | 1 |
| 3 | Script Disponibilité | `python -m pytest -q tests/test_pages_connexion_disponibilite.py -v` ; lire la fonction d'état de `disponibilite.js` | `PAST = 'Passé'`, comparaison stricte avec `now`, sans `Date.now()` | 2, 3, 5 |
| 4 | Écran Disponibilité | connecté en `membre1`, ouvrir `/disponibilite` sur la date du jour | les demi-heures commencées ou terminées sont « Passé », les suivantes « Libre » ou « Occupé » | 2 |
| 5 | Écran Nouvelle réservation | même session, `/nouvelle-reservation`, date du jour | les heures de début passées ne peuvent pas être choisies ; les dates futures proposent 08:00 à 21:30 | 4 |
| 6 | Documentation | `grep -n now docs/API.md` ; `grep -n Passé README.md` | champ `now` et mention « Passé » décrits | 6 |
| 7 | CI | onglet Checks de la pull request ; `python -m pytest` | job vert, artefact `junit` présent, rapport poussé | 7 |

Chaque critère d'acceptation de `sessions/16-creneaux-passes-affiches-passe.md` est couvert par au moins une ligne ci-dessus. Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/16-creneaux-passes-affiches-passe.recette.md`.
