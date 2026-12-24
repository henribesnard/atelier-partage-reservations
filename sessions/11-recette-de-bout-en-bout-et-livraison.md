---
numero: "11"
titre: "Tests de bout en bout, traçabilité et documentation de livraison"
phase: "E"
depend_de:
  - "10"
environnement: "CLOUD"
complexite: 1
fichiers_declares:
  - "tests/test_acceptance.py"
  - "docs/TRACABILITE.md"
  - "README.md"
  - "docs/API.md"
criteres:
  1: "`tests/test_acceptance.py` enchaîne, sur une base temporaire neuve et avec les comptes de démonstration du README, un test par critère AC-02 à AC-11 de la spécification, nommé `test_ac_02_…` à `test_ac_11_…`"
  2: "`docs/TRACABILITE.md` associe chaque critère AC-01 à AC-13 et chaque règle RG-01 à RG-10 à au moins un fichier de test et à la session qui l'a livré ; AC-12 renvoie en plus à la recette manuelle du jalon H01"
  3: "Depuis un clone neuf, la suite de commandes du § 1 de la spécification (création du venv, installation, lancement, `python -m pytest`) passe sans autre étape ; le rapport en recopie la sortie"
  4: "Le README contient, dans cet ordre, installation, lancement, comptes et ressources de démonstration, parcours membre et administrateur, tests, limites de la v1 (usage local sur `127.0.0.1`, créneau de 30 minutes, pas de gestion de comptes)"
  5: "`docs/API.md` décrit toutes les routes présentes dans `app.main:app` sous `/api/v1` (test ou commande qui compare la liste des routes à la documentation)"
  6: "Aucun code applicatif sous `app/` n'est modifié ; un écart constaté est consigné dans le rapport comme suite proposée"
  7: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/11-recette-de-bout-en-bout-et-livraison.md` poussé"
recette: "sessions/11-recette-de-bout-en-bout-et-livraison.recette.md"
---

# Session 11 — Tests de bout en bout, traçabilité et documentation de livraison

## Objectif

Vérifier la livraison v1 de bout en bout et rendre la couverture de la spécification lisible : tests d'acceptation par critère, matrice de traçabilité et documentation finale (AC-01 à AC-13).

## Références

Spécification § 1, § 8 (AC-01 à AC-13), § 9, § 10.

## Décisions applicables

- Décisions du porteur (critique v1) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur annule n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. Chaque réservation dure exactement 30 minutes, début et fin alignés sur les demi-heures entre 08 h 00 et 22 h 00, heure de Paris ; pas de réservation de plusieurs créneaux.
- Hypothèses retenues (Q4 à Q9 de `sessions/critique.yaml`) : `404` quand un membre vise la réservation d'autrui ; limites nom 100, description 1 000, `usage_info` 500, note 500 caractères ; période consultable de 31 jours au plus ; 100 réservations par page ; un seul champ d'usage `usage_info` ; AC-12 vérifié par tests sur le HTML servi puis au jalon H01 ; pas de gestion de comptes en v1 ; `GET /resources?include_archived=true` réservé à l'administrateur.
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle).

## À faire

1. `tests/test_acceptance.py` : scénarios d'API qui reprennent chaque critère AC-02 à AC-11 en enchaînant les rôles réels (connexion par les comptes de démonstration).
2. `docs/TRACABILITE.md` : matrice exigences → sessions → tests.
3. Relire et compléter `README.md` et `docs/API.md`.
4. Vérifier sur la pull request que la CI publie l'artefact `junit` (AC-13) ; ne pas modifier `.github/workflows/ci.yml`.

## Hors périmètre

Toute correction de code applicatif : un défaut trouvé est signalé dans le rapport et la pull request (« Suites proposées »), un test qui l'exhibe peut être ajouté seulement s'il passe ou s'il est déclaré comme défaut bloquant à l'orchestrateur (jamais marqué `skip` ou `xfail`).

## Tests et documentation existants à adapter

README et `docs/API.md` (sessions 01 à 10) : complétés, sans retirer d'information exacte.

## Critères d'acceptation

1. `tests/test_acceptance.py` enchaîne, sur une base temporaire neuve et avec les comptes de démonstration du README, un test par critère AC-02 à AC-11 de la spécification, nommé `test_ac_02_…` à `test_ac_11_…`
2. `docs/TRACABILITE.md` associe chaque critère AC-01 à AC-13 et chaque règle RG-01 à RG-10 à au moins un fichier de test et à la session qui l'a livré ; AC-12 renvoie en plus à la recette manuelle du jalon H01
3. Depuis un clone neuf, la suite de commandes du § 1 de la spécification (création du venv, installation, lancement, `python -m pytest`) passe sans autre étape ; le rapport en recopie la sortie
4. Le README contient, dans cet ordre, installation, lancement, comptes et ressources de démonstration, parcours membre et administrateur, tests, limites de la v1 (usage local sur `127.0.0.1`, créneau de 30 minutes, pas de gestion de comptes)
5. `docs/API.md` décrit toutes les routes présentes dans `app.main:app` sous `/api/v1` (test ou commande qui compare la liste des routes à la documentation)
6. Aucun code applicatif sous `app/` n'est modifié ; un écart constaté est consigné dans le rapport comme suite proposée
7. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/11-recette-de-bout-en-bout-et-livraison.md` poussé

Le rapport de fin de session est `rapports/11-recette-de-bout-en-bout-et-livraison.md`, d'après `rapports/MODELE.md`.
