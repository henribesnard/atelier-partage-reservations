# Recette — Session 08 : API de consultation et d'annulation des réservations

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Suite de tests | `python -m pytest -q` | tous les tests passent | 1 à 10 |
| 2 | Cloisonnement | créer une réservation avec le membre A, lister avec le membre B : `curl -s -b 'atelier_session=<B>' http://127.0.0.1:8000/api/v1/bookings` | la réservation de A est absente | 1 |
| 3 | Annulation d'autrui | membre B : `POST /api/v1/bookings/<id de A>/cancel` avec `X-CSRF-Token` | `404` | 6 |
| 4 | Annulation par l'auteur | membre A, même route | `200`, `status` `annulee` ; deuxième appel `409` | 5 |
| 5 | Administrateur | administrateur : `GET /api/v1/bookings?status=annulee` puis annulation d'une autre réservation de A | réservations de tous avec `user` ; `200` | 1, 2, 7 |
| 6 | Historique | compter `booking` et `booking_resource` avant et après annulation | comptes inchangés | 8 |
| 7 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 10 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/08-api-consultation-et-annulation.recette.md`.
