# Recette — Session 18 : Réservation de plusieurs créneaux consécutifs

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Reproduction du défaut sur `main` (le test nouveau doit y échouer) :

```bash
git worktree add /tmp/r18-main origin/main
cp tests/test_multi_slot_bookings.py /tmp/r18-main/tests/
(cd /tmp/r18-main && python -m pytest -q tests/test_multi_slot_bookings.py)   # au moins un échec attendu
git worktree remove --force /tmp/r18-main
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Reproduction sur `main` | bloc « Reproduction » ci-dessus | le test 10:00–12:00 échoue sur `main` (`invalid_duration`) | 1 |
| 2 | Règles de durée | `python -m pytest -q tests/test_multi_slot_bookings.py tests/test_timeslots.py -v` | 30 min à 14 h acceptées, autres règles refusées avec leur code, jour différent `invalid_duration` | 1, 2, 3 |
| 3 | Refus en entier | `python -m pytest -q tests/test_multi_slot_bookings.py -k conflict -v` | `409`, aucune ligne ajoutée | 4 |
| 4 | Annulation et lecture | `python -m pytest -q tests/test_multi_slot_bookings.py -k 'cancel or availability or list' -v` | annulation en une fois, un seul intervalle occupé | 5, 6 |
| 5 | Écran Nouvelle réservation | connecté en `membre1`, choisir une ressource, une date future, 10:00 puis fin 12:00, vérifier puis confirmer | liste des fins de 10:30 à 22:00, résumé avec durée 2 h, succès ; « Mes réservations » montre une seule réservation 10:00–12:00 | 7 |
| 6 | Disponibilité et annulation à l'écran | ouvrir `/disponibilite` sur cette date, puis annuler la réservation dans « Mes réservations » | quatre demi-heures « Occupé », puis « Libre » après annulation | 5 |
| 7 | Tests figés adaptés | `git diff origin/main -- tests/test_timeslots.py tests/test_bookings_create.py tests/test_acceptance.py tests/test_pages_membre.py` | aucun cas retiré sans remplacement couvrant la même entrée | 8 |
| 8 | Pas de migration | `git diff --stat origin/main -- app/db/` | aucun fichier | 9 |
| 9 | Documentation | `grep -n 'pas de réservation de plusieurs créneaux' README.md` ; lire `docs/API.md` et la ligne RG-02 de `docs/TRACABILITE.md` | aucune ligne ; durée 30 min à 14 h décrite | 10 |
| 10 | CI | onglet Checks de la pull request ; `python -m pytest` | job vert, artefact `junit` présent, rapport poussé | 11 |

Chaque critère d'acceptation de `sessions/18-reservation-de-plusieurs-creneaux.md` est couvert par au moins une ligne ci-dessus. Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/18-reservation-de-plusieurs-creneaux.recette.md`.
