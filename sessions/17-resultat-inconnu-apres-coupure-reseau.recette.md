# Recette — Session 17 : Résultat inconnu après une coupure réseau à la confirmation

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Reproduction du défaut sur `main` (le test nouveau doit y échouer) :

```bash
git worktree add /tmp/r17-main origin/main
cp tests/test_pages_membre.py /tmp/r17-main/tests/
(cd /tmp/r17-main && python -m pytest -q tests/test_pages_membre.py)   # au moins un échec attendu
git worktree remove --force /tmp/r17-main
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Reproduction sur `main` | bloc « Reproduction » ci-dessus | le test du critère 3 échoue sur `main` | 3 |
| 2 | Pas de doublon | `python -m pytest -q tests/test_booking_retry.py -v` | `201` puis `409` `booking_conflict`, une seule réservation | 1 |
| 3 | Délai et état inconnu | `python -m pytest -q tests/test_pages_membre.py -v` ; lire `CONFIRM_TIMEOUT_MS` et la branche d'échec de `POST /bookings` | délai de 15 000 ms, texte avec « inconnu » et « Mes réservations », bouton désactivé pendant l'envoi | 2, 3, 4 |
| 4 | Coupure dans le navigateur | connecté en `membre1`, préparer une réservation, passer l'onglet hors ligne (outils de développement) puis cliquer « Confirmer la réservation » | message « résultat inconnu » avec lien vers « Mes réservations », pas « Impossible de joindre le serveur… » | 3, 4 |
| 5 | Autres écrans | couper le réseau puis recharger la liste sur `/mes-reservations` | message réseau générique inchangé | 5 |
| 6 | README | lire le parcours membre | résultat inconnu décrit | 6 |
| 7 | CI | onglet Checks de la pull request ; `python -m pytest` | job vert, artefact `junit` présent, rapport poussé | 7 |

Chaque critère d'acceptation de `sessions/17-resultat-inconnu-apres-coupure-reseau.md` est couvert par au moins une ligne ci-dessus. Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/17-resultat-inconnu-apres-coupure-reseau.recette.md`.
