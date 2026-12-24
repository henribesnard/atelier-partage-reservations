# Recette — Session 06 : Interface : connexion et disponibilité (première tranche démontrable)

Préparation, depuis la branche de la pull request de la session :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

| N° | Vérification | Commande ou geste | Résultat attendu | Critère |
| --- | --- | --- | --- | --- |
| 1 | Suite de tests | `python -m pytest -q` | tous les tests passent | 1 à 10 |
| 2 | Connexion au clavier | ouvrir `http://127.0.0.1:8000/`, atteindre chaque champ avec Tab, valider avec Entrée | redirection vers `/disponibilite` | 1, 3, 4 |
| 3 | Message neutre | saisir un mauvais mot de passe | message neutre lu dans la zone d'état | 4 |
| 4 | Disponibilité | choisir le type « Salle » et une date à venir | liste des 3 salles, demi-heures « Libre » / « Occupé », aucun nom de réservant | 5 |
| 5 | Largeur 390 px | outils de développement du navigateur, largeur 390 px | aucun défilement horizontal nécessaire | 8 |
| 6 | Erreur réseau | arrêter le serveur puis relancer une recherche | texte d'erreur réseau, pas de succès affiché | 6 |
| 7 | Pas d'innerHTML | `grep -rnE 'innerHTML' app/static/` | aucune occurrence | 7 |
| 8 | Déconnexion | bouton « Se déconnecter », puis `http://127.0.0.1:8000/disponibilite` et une recherche | retour à `/connexion` | 6, 9 |
| 9 | CI | onglet Checks de la pull request | job vert, artefact `junit` présent | 10 |

Verdict à rendre : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`, dans `rapports/06-interface-connexion-et-disponibilite.recette.md`.
