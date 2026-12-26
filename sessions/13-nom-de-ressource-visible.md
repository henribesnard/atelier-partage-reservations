---
numero: "13"
titre: "Nom de ressource sans caractère visible refusé"
phase: "F"
depend_de:
  - "12"
environnement: "CLOUD"
precision_environnement: "écran Administration vérifié dans le navigateur en recette"
complexite: 1
fichiers_declares:
  - "app/resources.py"
  - "app/text_rules.py"
  - "app/static/administration.js"
  - "tests/test_resources.py"
  - "tests/test_text_rules.py"
  - "tests/test_pages_administration.py"
  - "docs/API.md"
  - "README.md"
criteres:
  1: "Un test reproduit le retour 6 : en administrateur, `POST /api/v1/resources` dont le nom ne contient que U+200B renvoie `400` code `name_empty` avec un message en français, et le nombre de lignes de `resource` ne change pas"
  2: "Un test paramétré refuse avec `400` `name_empty` un nom fait uniquement d'espaces (U+0020, U+00A0, U+3000), de caractères de format (U+200B, U+200C, U+200D, U+2060, U+FEFF), d'une marque combinante seule (U+0301) ou d'un mélange de ces caractères"
  3: "Un test paramétré accepte (`201`, nom relu à l'identique) `Perceuse`, `Atelier vélo`, `Salle 東`, `3D`, `#1` et la lettre `e` suivie de U+0301"
  4: "La règle ne vise que le nom : une description ou un `usage_info` fait uniquement de U+200B reste accepté (`201`), comme avant la session"
  5: "Un test sur `app/static/administration.js` vérifie que le texte « Ressource créée » n'est écrit que dans la branche de la réponse `201` et qu'une réponse `400` affiche `erreur.message` de l'API dans la zone de message du formulaire, avec `textContent`"
  6: "`docs/API.md` décrit la règle du nom visible (catégories Unicode lettre, chiffre, ponctuation ou symbole) pour `name_empty`"
  7: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/13-nom-de-ressource-visible.md` poussé"
recette: "sessions/13-nom-de-ressource-visible.recette.md"
---

# Session 13 — Nom de ressource sans caractère visible refusé

## Objectif

Corriger le retour 6 : une ressource ne peut plus être créée avec un nom sans caractère visible, ni par l'API ni par l'écran Administration ; les noms ordinaires, accents et écritures non latines compris, restent acceptés.

## Références

- `spec/retours-01.md` : retour 6.
- Spécification § 4.5 (gestion des ressources), § 7 (erreurs), RG-09.
- `sessions/critique.yaml` : question Q6 et son hypothèse.
- Session 12 : `app/text_rules.py` et le code `invalid_text`, réutilisés.

## Décisions applicables

- Retours de `spec/retours-01.md` : un retour d'origine « porteur » complète la spécification et prime sur elle ; un retour d'origine « vérification finale » signale un écart à la spécification sans la modifier.
- Critique de la version 2 (`sessions/critique.yaml`) : questions Q1 à Q8 non bloquantes, tranchées par leur hypothèse à défaut tant que le porteur n'a pas répondu autrement dans `decisions/`. Vérifie dans `decisions/` qu'aucune réponse plus récente ne les remplace avant de commencer.
- Décisions du porteur de la version 1 (`decisions/2026-12-24-q1-rg-07-et-rg-08-se-contredisent-qui-peut-annuler-une.md`) : toujours valables, sauf la réservation d'une seule demi-heure, levée par le retour 10 (session 18 seulement).
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle, `textContent` et jamais `innerHTML`).
- Un test qui reproduit le défaut est écrit **avant** la correction : il échoue sur le code de `main` et passe après. Le rapport recopie la sortie de ce test sur `main` (échec) puis sur la branche (succès).

## Règle retenue (hypothèse Q6)

Un nom est visible s'il contient au moins un caractère des catégories Unicode `L*` (lettre), `N*` (chiffre), `P*` (ponctuation) ou `S*` (symbole), calculées avec `unicodedata.category`. Sinon `POST /api/v1/resources` renvoie `400` avec le code existant `name_empty`. Un caractère de contrôle reste refusé par `invalid_text` (session 12), contrôlé avant cette règle. La longueur maximale (100) se compte comme aujourd'hui.

## À faire

1. Écrire d'abord le test du critère 1 et constater son échec sur `main`.
2. Ajouter la fonction de visibilité (dans `app/text_rules.py`) et l'appliquer au validateur du nom dans `app/resources.py`.
3. Vérifier l'écran Administration : un `400` affiche le message de l'API et jamais « Ressource créée » ; corriger `administration.js` seulement si ce n'est pas le cas.
4. Documenter dans `docs/API.md` ; le README ne change que s'il décrit la règle du nom.

## Hors périmètre

Modification ou renommage d'une ressource existante (une ressource déjà créée avec un nom invisible n'est pas corrigée en base) ; règles des autres champs (session 12).

## Tests et documentation existants à adapter

`tests/test_resources.py` (cas `name_empty` existants, gardés), `tests/test_pages_administration.py` (nouveau contrôle du script), `docs/API.md`.

## Critères d'acceptation

1. Un test reproduit le retour 6 : en administrateur, `POST /api/v1/resources` dont le nom ne contient que U+200B renvoie `400` code `name_empty` avec un message en français, et le nombre de lignes de `resource` ne change pas
2. Un test paramétré refuse avec `400` `name_empty` un nom fait uniquement d'espaces (U+0020, U+00A0, U+3000), de caractères de format (U+200B, U+200C, U+200D, U+2060, U+FEFF), d'une marque combinante seule (U+0301) ou d'un mélange de ces caractères
3. Un test paramétré accepte (`201`, nom relu à l'identique) `Perceuse`, `Atelier vélo`, `Salle 東`, `3D`, `#1` et la lettre `e` suivie de U+0301
4. La règle ne vise que le nom : une description ou un `usage_info` fait uniquement de U+200B reste accepté (`201`), comme avant la session
5. Un test sur `app/static/administration.js` vérifie que le texte « Ressource créée » n'est écrit que dans la branche de la réponse `201` et qu'une réponse `400` affiche `erreur.message` de l'API dans la zone de message du formulaire, avec `textContent`
6. `docs/API.md` décrit la règle du nom visible (catégories Unicode lettre, chiffre, ponctuation ou symbole) pour `name_empty`
7. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/13-nom-de-ressource-visible.md` poussé

Le rapport de fin de session est `rapports/13-nom-de-ressource-visible.md`, d'après `rapports/MODELE.md`.
