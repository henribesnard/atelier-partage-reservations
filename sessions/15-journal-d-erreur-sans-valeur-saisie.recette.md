# Recette — Session 15 : Journal d'erreur interne sans valeur saisie

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Reproduction du défaut sur `main` (le test nouveau doit y échouer) :

```bash
git worktree add /tmp/r15-main origin/main
cp tests/test_errors.py /tmp/r15-main/tests/
(cd /tmp/r15-main && python -m pytest -q tests/test_errors.py)   # au moins un échec attendu
git worktree remove --force /tmp/r15-main
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Reproduction sur `main` | bloc « Reproduction » ci-dessus | le test du retour 9 échoue sur `main` | 1 |
| 2 | Valeurs absentes du journal | `python -m pytest -q tests/test_errors.py -v` | tous verts ; ni `valeur-saisie-fictive` ni `note-locale-fictive` dans le journal | 1, 4, 5 |
| 3 | Contenu de l'enregistrement | lire le test du critère 2 et `app/errors.py` | type, fichier/ligne/fonction, méthode, chemin et identifiant présents ; pas d'`exc_info` | 2, 3 |
| 4 | Test existant adapté | `git diff origin/main -- tests/test_errors.py` | assertions `exc_info` et `Traceback` remplacées par des vérifications du type, de l'emplacement et de l'absence du message ; tests cookie et chaîne de requête intacts | 6 |
| 5 | Documentation | lire `docs/API.md` (« Erreur interne ») et la docstring de `app/errors.py` | contenu et exclusions du journal décrits | 7 |
| 6 | CI | onglet Checks de la pull request ; `python -m pytest` | job vert, artefact `junit` présent, rapport poussé | 8 |

Chaque critère d'acceptation de `sessions/15-journal-d-erreur-sans-valeur-saisie.md` est couvert par au moins une ligne ci-dessus. Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/15-journal-d-erreur-sans-valeur-saisie.recette.md`.
