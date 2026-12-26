---
numero: "15"
titre: "Journal d'erreur interne sans valeur saisie"
phase: "F"
depend_de:
  - "12"
environnement: "CLOUD"
complexite: 1
fichiers_declares:
  - "app/errors.py"
  - "tests/test_errors.py"
  - "docs/API.md"
criteres:
  1: "Un test reproduit le retour 9 : une route de test lève `ValueError` dont le message contient `valeur-saisie-fictive` et dont une variable locale vaut `note-locale-fictive` ; après la réponse `500`, aucune des deux valeurs n'apparaît dans `caplog.text` (tous journaux, niveau `DEBUG`)"
  2: "L'unique enregistrement du journal `app.errors` contient le nom du type `ValueError`, pour chaque cadre de la pile le fichier, la ligne et la fonction (dont la fonction de la route de test), la méthode, le chemin sans paramètres de requête et le même identifiant de corrélation que la réponse"
  3: "Cet enregistrement n'a ni `exc_info`, ni `exc_text`, ni `stack_info` (attributs à `None`), et le mot `Traceback` n'apparaît pas dans `caplog.text`"
  4: "Une exception chaînée (`raise … from …`) dont la cause porte un message fictif ne fait apparaître ce message nulle part dans `caplog.text`"
  5: "Une exception levée après le début de la réponse (route de test en flux) ne fait apparaître ni son message ni `Traceback` dans `caplog.text`"
  6: "Le test existant `tests/test_errors.py` (lignes 156 à 164 : `record.exc_info` et `Traceback`) est adapté pour vérifier le type, l'emplacement, l'identifiant et l'absence de `détail technique secret` ; les autres tests du fichier, cookie et chaîne de requête compris, restent verts"
  7: "`docs/API.md` (section « Erreur interne ») et la docstring de `app/errors.py` disent ce que le journal contient et ce qu'il exclut"
  8: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/15-journal-d-erreur-sans-valeur-saisie.md` poussé"
recette: "sessions/15-journal-d-erreur-sans-valeur-saisie.recette.md"
---

# Session 15 — Journal d'erreur interne sans valeur saisie

## Objectif

Appliquer le retour 9 : lors d'une erreur interne, le journal garde le type d'erreur, l'emplacement dans le code et l'identifiant de corrélation, sans aucune valeur saisie par l'utilisateur (ni message d'exception, ni variable locale, ni trace complète).

## Références

- `spec/retours-01.md` : retour 9.
- Spécification § 7 (« les détails techniques restent dans le journal local »), RG-10 (confidentialité).
- `sessions/critique.yaml` : question Q7 et son hypothèse ; contradiction notée avec la docstring actuelle de `app/errors.py`.

## Décisions applicables

- Retours de `spec/retours-01.md` : un retour d'origine « porteur » complète la spécification et prime sur elle ; un retour d'origine « vérification finale » signale un écart à la spécification sans la modifier.
- Critique de la version 2 (`sessions/critique.yaml`) : questions Q1 à Q8 non bloquantes, tranchées par leur hypothèse à défaut tant que le porteur n'a pas répondu autrement dans `decisions/`. Vérifie dans `decisions/` qu'aucune réponse plus récente ne les remplace avant de commencer.
- Décisions du porteur de la version 1 (`decisions/2026-12-24-q1-rg-07-et-rg-08-se-contredisent-qui-peut-annuler-une.md`) : toujours valables, sauf la réservation d'une seule demi-heure, levée par le retour 10 (session 18 seulement).
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle, `textContent` et jamais `innerHTML`).
- Un test qui reproduit le défaut est écrit **avant** la correction : il échoue sur le code de `main` et passe après. Le rapport recopie la sortie de ce test sur `main` (échec) puis sur la branche (succès).

## Règle retenue (hypothèse Q7)

Le journal d'une erreur interne contient : le nom qualifié du type de l'exception (et de ses causes chaînées), la pile réduite à fichier, ligne et fonction de chaque cadre (par exemple avec `traceback.extract_tb`, sans la ligne de code source si elle peut contenir une valeur littérale : à trancher et justifier dans le rapport), la méthode et le chemin de la route sans chaîne de requête, et l'identifiant de corrélation. Il ne contient jamais le message de l'exception, les variables locales, `exc_info` ni la trace formatée par `logging`.

## À faire

1. Écrire d'abord le test du critère 1 et constater son échec sur `main`.
2. Modifier `InternalErrorMiddleware` dans `app/errors.py` ; traiter aussi le cas d'une réponse déjà commencée (aujourd'hui l'exception est relancée et uvicorn la journalise avec sa trace).
3. Mettre à jour `docs/API.md` et la docstring.

## Hors périmètre

Les journaux d'accès d'uvicorn (méthode, chemin, statut) ; les codes d'erreur `4xx` (session 12).

## Tests et documentation existants à adapter

`tests/test_errors.py` : `record.exc_info is not None`, `isinstance(record.exc_info[1], RuntimeError)`, `"détail technique secret" in caplog.text` et `"Traceback" in caplog.text` figent l'ancien comportement ; ils deviennent des vérifications du type, de l'emplacement et de l'absence du message.

## Critères d'acceptation

1. Un test reproduit le retour 9 : une route de test lève `ValueError` dont le message contient `valeur-saisie-fictive` et dont une variable locale vaut `note-locale-fictive` ; après la réponse `500`, aucune des deux valeurs n'apparaît dans `caplog.text` (tous journaux, niveau `DEBUG`)
2. L'unique enregistrement du journal `app.errors` contient le nom du type `ValueError`, pour chaque cadre de la pile le fichier, la ligne et la fonction (dont la fonction de la route de test), la méthode, le chemin sans paramètres de requête et le même identifiant de corrélation que la réponse
3. Cet enregistrement n'a ni `exc_info`, ni `exc_text`, ni `stack_info` (attributs à `None`), et le mot `Traceback` n'apparaît pas dans `caplog.text`
4. Une exception chaînée (`raise … from …`) dont la cause porte un message fictif ne fait apparaître ce message nulle part dans `caplog.text`
5. Une exception levée après le début de la réponse (route de test en flux) ne fait apparaître ni son message ni `Traceback` dans `caplog.text`
6. Le test existant `tests/test_errors.py` (lignes 156 à 164 : `record.exc_info` et `Traceback`) est adapté pour vérifier le type, l'emplacement, l'identifiant et l'absence de `détail technique secret` ; les autres tests du fichier, cookie et chaîne de requête compris, restent verts
7. `docs/API.md` (section « Erreur interne ») et la docstring de `app/errors.py` disent ce que le journal contient et ce qu'il exclut
8. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/15-journal-d-erreur-sans-valeur-saisie.md` poussé

Le rapport de fin de session est `rapports/15-journal-d-erreur-sans-valeur-saisie.md`, d'après `rapports/MODELE.md`.
