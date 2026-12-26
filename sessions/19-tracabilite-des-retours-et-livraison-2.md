---
numero: "19"
titre: "Traçabilité des retours et documentation de la livraison 2"
phase: "F"
depend_de:
  - "13"
  - "14"
  - "15"
  - "18"
environnement: "CLOUD"
complexite: 1
fichiers_declares:
  - "docs/TRACABILITE.md"
  - "README.md"
  - "docs/API.md"
  - "tests/test_acceptance.py"
criteres:
  1: "`docs/TRACABILITE.md` contient une section « Retours de la livraison 1 » avec une ligne par retour, de `| R-01 |` à `| R-10 |`, qui cite la session qui l'a traité (S-12 à S-18) et au moins un test qui le reproduit, sous la forme `tests/test_….py::test_…`"
  2: "Un test de `tests/test_acceptance.py` vérifie que les lignes R-01 à R-10 sont toutes présentes, que chacune cite une session et un test, et que chaque fonction de test citée existe dans le fichier cité ; `test_tracabilite_matrix_covers_every_ac_and_rg` reste vert"
  3: "Depuis un clone neuf de `main` à jour, la suite de commandes du § 1 de la spécification (venv, installation, lancement, `python -m pytest`) passe sans autre étape ; le rapport en recopie la sortie et le nombre de tests"
  4: "Le README garde l'ordre de ses sections (installation, lancement, comptes et ressources de démonstration, interface et parcours, tests, limites) ; sa section des limites cite la durée de 30 minutes à 14 heures le même jour et le refus d'une base qui n'est pas celle de l'atelier"
  5: "`test_api_doc_lists_every_api_v1_route_of_the_app` reste vert et `docs/API.md` cite les codes `invalid_text`, `name_empty` et `invalid_duration` avec leur règle actuelle (`grep -c` sur chacun supérieur ou égal à 1)"
  6: "Aucun code applicatif n'est modifié : `git diff --stat origin/main -- app/` est vide ; un écart constaté est consigné dans le rapport comme suite proposée"
  7: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/19-tracabilite-des-retours-et-livraison-2.md` poussé"
recette: "sessions/19-tracabilite-des-retours-et-livraison-2.recette.md"
---

# Session 19 — Traçabilité des retours et documentation de la livraison 2

## Objectif

Rendre lisible la couverture des dix retours de la livraison 1 et vérifier la livraison 2 de bout en bout depuis un clone neuf, sans modifier le code applicatif.

## Références

- `spec/retours-01.md` : retours 1 à 10.
- Spécification § 1, § 8 (AC-01 à AC-13), § 9.
- Sessions 12 à 18 et leurs rapports (`rapports/12-…` à `rapports/18-…`).

## Décisions applicables

- Retours de `spec/retours-01.md` : un retour d'origine « porteur » complète la spécification et prime sur elle ; un retour d'origine « vérification finale » signale un écart à la spécification sans la modifier.
- Critique de la version 2 (`sessions/critique.yaml`) : questions Q1 à Q8 non bloquantes, tranchées par leur hypothèse à défaut tant que le porteur n'a pas répondu autrement dans `decisions/`. Vérifie dans `decisions/` qu'aucune réponse plus récente ne les remplace avant de commencer.
- Décisions du porteur de la version 1 (`decisions/2026-12-24-q1-rg-07-et-rg-08-se-contredisent-qui-peut-annuler-une.md`) : toujours valables, sauf la réservation d'une seule demi-heure, levée par le retour 10 (session 18 seulement).
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle, `textContent` et jamais `innerHTML`).
- Un test qui reproduit le défaut est écrit **avant** la correction : il échoue sur le code de `main` et passe après. Le rapport recopie la sortie de ce test sur `main` (échec) puis sur la branche (succès).

## À faire

1. `docs/TRACABILITE.md` : section « Retours de la livraison 1 » (retour, nature, session, test qui le reproduit), sans retirer les lignes AC et RG existantes.
2. `tests/test_acceptance.py` : contrôle automatique de cette section (critère 2).
3. Relire le README et `docs/API.md` : cohérence avec les sessions 12 à 18, sans retirer d'information exacte.
4. Clone neuf et commandes du § 1 ; vérifier sur la pull request que la CI publie l'artefact `junit` (ne pas modifier `.github/workflows/ci.yml`).

## Hors périmètre

Toute correction de code applicatif : un défaut trouvé est signalé dans le rapport et la pull request (« Suites proposées »). Un test qui l'exhibe n'est ajouté que s'il passe, ou s'il est déclaré comme défaut bloquant à l'orchestrateur (jamais marqué `skip` ou `xfail`).

## Tests et documentation existants à adapter

`tests/test_acceptance.py` (`test_tracabilite_matrix_covers_every_ac_and_rg` garde ses vérifications), `docs/TRACABILITE.md`, `README.md` (section « Limites de la v1 »), `docs/API.md`.

## Critères d'acceptation

1. `docs/TRACABILITE.md` contient une section « Retours de la livraison 1 » avec une ligne par retour, de `| R-01 |` à `| R-10 |`, qui cite la session qui l'a traité (S-12 à S-18) et au moins un test qui le reproduit, sous la forme `tests/test_….py::test_…`
2. Un test de `tests/test_acceptance.py` vérifie que les lignes R-01 à R-10 sont toutes présentes, que chacune cite une session et un test, et que chaque fonction de test citée existe dans le fichier cité ; `test_tracabilite_matrix_covers_every_ac_and_rg` reste vert
3. Depuis un clone neuf de `main` à jour, la suite de commandes du § 1 de la spécification (venv, installation, lancement, `python -m pytest`) passe sans autre étape ; le rapport en recopie la sortie et le nombre de tests
4. Le README garde l'ordre de ses sections (installation, lancement, comptes et ressources de démonstration, interface et parcours, tests, limites) ; sa section des limites cite la durée de 30 minutes à 14 heures le même jour et le refus d'une base qui n'est pas celle de l'atelier
5. `test_api_doc_lists_every_api_v1_route_of_the_app` reste vert et `docs/API.md` cite les codes `invalid_text`, `name_empty` et `invalid_duration` avec leur règle actuelle (`grep -c` sur chacun supérieur ou égal à 1)
6. Aucun code applicatif n'est modifié : `git diff --stat origin/main -- app/` est vide ; un écart constaté est consigné dans le rapport comme suite proposée
7. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/19-tracabilite-des-retours-et-livraison-2.md` poussé

Le rapport de fin de session est `rapports/19-tracabilite-des-retours-et-livraison-2.md`, d'après `rapports/MODELE.md`.
