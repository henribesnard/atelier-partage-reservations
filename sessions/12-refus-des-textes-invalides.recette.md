# Recette — Session 12 : Refus des textes invalides reçus par l'API

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Reproduction du défaut sur `main` (le test nouveau doit y échouer) :

```bash
git worktree add /tmp/r12-main origin/main
cp tests/test_text_rules.py /tmp/r12-main/tests/
(cd /tmp/r12-main && python -m pytest -q tests/test_text_rules.py)   # au moins un échec attendu
git worktree remove --force /tmp/r12-main
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Reproduction sur `main` | bloc « Reproduction » ci-dessus | les tests des retours 1 et 7 échouent sur `main` | 1, 2 |
| 2 | Retour 1 (NUL dans la note) | `python -m pytest -q tests/test_text_rules.py -k 'nul or note' -v` | `400` `invalid_text`, aucune réservation ajoutée | 1 |
| 3 | Retour 7 (U+D800 à la connexion) | serveur lancé, `curl -s -i -X POST -H 'Content-Type: application/json' --data '{"login":"\ud800","password":"x"}' http://127.0.0.1:8000/api/v1/auth/login` | `400`, code `invalid_text`, message en français | 2 |
| 4 | Champs texte des trois routes | `python -m pytest -q tests/test_text_rules.py -v` | tous les cas paramétrés verts, aucun `500` | 3, 4, 5 |
| 5 | Paramètres et chemins | lire les cas `%00`, `%FF`, `%ED%A0%80` dans les tests, puis `python -m pytest -q tests/test_text_rules.py -k 'query or path'` | `400` `invalid_text` sur les cinq routes citées | 6 |
| 6 | Aucun nettoyage silencieux | lire `app/text_rules.py` et le test du critère 7 | aucun remplacement ni retrait de caractère ; textes valides relus à l'identique | 7 |
| 7 | Accents et écritures non latines | `python -m pytest -q tests/ -k 'velo or accent or unicode'` ou cas du critère 8 | `201`, noms relus à l'identique | 8 |
| 8 | Documentation et tests existants | `grep -n invalid_text docs/API.md` ; `git diff origin/main -- tests/test_auth.py tests/test_resources.py tests/test_bookings_create.py` | code documenté ; aucune assertion retirée | 9 |
| 9 | CI | onglet Checks de la pull request ; `python -m pytest` | job vert, artefact `junit` présent, rapport poussé | 10 |

Chaque critère d'acceptation de `sessions/12-refus-des-textes-invalides.md` est couvert par au moins une ligne ci-dessus. Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/12-refus-des-textes-invalides.recette.md`.
