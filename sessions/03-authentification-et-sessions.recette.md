# Recette — Session 03 : Authentification, sessions et protection anti-CSRF

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Suite de tests | `python -m pytest -q` | tous les tests passent | 1 à 10 |
| 2 | Connexion | serveur lancé, `curl -s -i -H 'Content-Type: application/json' -d '{"login": "<membre du README>", "password": "<mot de passe du README>"}' http://127.0.0.1:8000/api/v1/auth/login` | `200`, `Set-Cookie: atelier_session=…; HttpOnly; Path=/; SameSite=strict` (casse indifférente) | 1 |
| 3 | Message neutre | même commande avec un mauvais mot de passe, puis avec un identifiant inconnu | deux réponses `401` identiques | 2 |
| 4 | Sans session | `curl -s -i http://127.0.0.1:8000/api/v1/auth/me` | `401` | 4 |
| 5 | CSRF | `curl -s -i -X POST -b 'atelier_session=<valeur>' http://127.0.0.1:8000/api/v1/auth/logout` sans en-tête | `403` code `csrf_invalid` | 6 |
| 6 | Empreinte du jeton | lire `tests/test_auth.py` | un test compare la table `user_session` au cookie reçu | 3 |
| 7 | Journaux | lire le test `caplog` | mot de passe et cookie absents | 8 |
| 8 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 10 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/03-authentification-et-sessions.recette.md`.
