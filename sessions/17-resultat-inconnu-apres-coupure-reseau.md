---
numero: "17"
titre: "Résultat inconnu après une coupure réseau à la confirmation"
phase: "F"
depend_de:
  - "16"
environnement: "CLOUD"
precision_environnement: "coupure réseau simulée dans le navigateur en recette"
complexite: 2
fichiers_declares:
  - "app/static/nouvelle-reservation.js"
  - "app/static/nouvelle-reservation.html"
  - "app/static/commun.js"
  - "tests/test_pages_membre.py"
  - "tests/test_pages_connexion_disponibilite.py"
  - "tests/test_booking_retry.py"
  - "README.md"
criteres:
  1: "Un test d'API vérifie l'absence de doublon : la même demande `POST /api/v1/bookings` (même membre, mêmes ressources, même début et même fin) envoyée deux fois renvoie `201` puis `409` code `booking_conflict`, et la base contient exactement une réservation `confirmee` pour ce créneau"
  2: "`app/static/commun.js` permet de borner la durée d'un appel avec `AbortController` ; `app/static/nouvelle-reservation.js` appelle `POST /bookings` avec un délai de 15 000 ms (constante `CONFIRM_TIMEOUT_MS = 15000`) ; un test sur le source vérifie ces deux points"
  3: "Un test sur le source reproduit le retour 5 : dans `nouvelle-reservation.js`, la branche d'échec réseau ou de délai dépassé de `POST /bookings` affiche un texte dédié qui contient « inconnu » et « Mes réservations », et non `A.MESSAGES.network` (le test échoue sur `main`)"
  4: "Dans ce cas, la zone `aria-live` de l'écran affiche ce texte et un lien vers `/mes-reservations` ; le bouton « Confirmer la réservation » reste désactivé tant qu'un envoi est en cours (test sur le source)"
  5: "Le message réseau générique « Impossible de joindre le serveur… » reste dans `app/static/commun.js` et sert toujours au chargement des ressources et aux autres écrans : `test_state_texts_are_distinct_french_texts` de `tests/test_pages_membre.py` et de `tests/test_pages_connexion_disponibilite.py` restent verts, le premier complété par le nouvel état, distinct des autres"
  6: "Le README (parcours membre) décrit le résultat inconnu et l'invitation à vérifier « Mes réservations » avant de recommencer"
  7: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/17-resultat-inconnu-apres-coupure-reseau.md` poussé"
recette: "sessions/17-resultat-inconnu-apres-coupure-reseau.recette.md"
---

# Session 17 — Résultat inconnu après une coupure réseau à la confirmation

## Objectif

Corriger le retour 5 : quand la réponse à « Confirmer la réservation » n'arrive pas, l'écran dit que le résultat est inconnu et invite à vérifier « Mes réservations » avant de recommencer ; confirmer de nouveau ne crée jamais de doublon.

## Références

- `spec/retours-01.md` : retour 5.
- Spécification § 4.3 (nouvelle réservation), RG-01 (non-chevauchement), AC-06, AC-12.
- `sessions/critique.yaml` : question Q4 et son hypothèse.

## Décisions applicables

- Retours de `spec/retours-01.md` : un retour d'origine « porteur » complète la spécification et prime sur elle ; un retour d'origine « vérification finale » signale un écart à la spécification sans la modifier.
- Critique de la version 2 (`sessions/critique.yaml`) : questions Q1 à Q8 non bloquantes, tranchées par leur hypothèse à défaut tant que le porteur n'a pas répondu autrement dans `decisions/`. Vérifie dans `decisions/` qu'aucune réponse plus récente ne les remplace avant de commencer.
- Décisions du porteur de la version 1 (`decisions/2026-12-24-q1-rg-07-et-rg-08-se-contredisent-qui-peut-annuler-une.md`) : toujours valables, sauf la réservation d'une seule demi-heure, levée par le retour 10 (session 18 seulement).
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle, `textContent` et jamais `innerHTML`).
- Un test qui reproduit le défaut est écrit **avant** la correction : il échoue sur le code de `main` et passe après. Le rapport recopie la sortie de ce test sur `main` (échec) puis sur la branche (succès).

## Règle retenue (hypothèse Q4)

- Aucune clé d'idempotence ni migration : la règle de non-chevauchement (déclencheur SQL de la migration 0001) garantit qu'une seconde demande identique reçoit `409` et qu'une seule réservation existe.
- Le résultat est « inconnu » quand `fetch` échoue ou qu'aucune réponse n'arrive en 15 secondes (`AbortController`). Le texte exact est choisi par la session ; il contient « inconnu » et « Mes réservations ».
- Les autres écrans gardent le message réseau générique de `app/static/commun.js`.

## À faire

1. Écrire d'abord le test du critère 3 et constater son échec sur `main`.
2. `app/static/commun.js` : option de délai dans l'appel d'API (sans changer le comportement par défaut).
3. `app/static/nouvelle-reservation.js` (et `.html` si un lien ou une zone manque) : état « résultat inconnu », bouton désactivé pendant l'envoi.
4. Test d'API de non-doublon (critère 1) dans le nouveau fichier `tests/test_booking_retry.py` (`tests/test_bookings_create.py` est modifié en parallèle par la session 12).
5. Mettre à jour le README.

## Hors périmètre

Choix de l'heure de fin (session 18) ; écran « Mes réservations » ; reprise automatique de l'envoi.

## Tests et documentation existants à adapter

- `tests/test_pages_membre.py` : `test_state_texts_are_distinct_french_texts` (liste des états, `A.MESSAGES.network` présent dans `nouvelle-reservation.js` pour le chargement des ressources), complété.
- `tests/test_pages_connexion_disponibilite.py` : texte réseau de `commun.js`, inchangé.
- `README.md` : parcours membre.

## Critères d'acceptation

1. Un test d'API vérifie l'absence de doublon : la même demande `POST /api/v1/bookings` (même membre, mêmes ressources, même début et même fin) envoyée deux fois renvoie `201` puis `409` code `booking_conflict`, et la base contient exactement une réservation `confirmee` pour ce créneau
2. `app/static/commun.js` permet de borner la durée d'un appel avec `AbortController` ; `app/static/nouvelle-reservation.js` appelle `POST /bookings` avec un délai de 15 000 ms (constante `CONFIRM_TIMEOUT_MS = 15000`) ; un test sur le source vérifie ces deux points
3. Un test sur le source reproduit le retour 5 : dans `nouvelle-reservation.js`, la branche d'échec réseau ou de délai dépassé de `POST /bookings` affiche un texte dédié qui contient « inconnu » et « Mes réservations », et non `A.MESSAGES.network` (le test échoue sur `main`)
4. Dans ce cas, la zone `aria-live` de l'écran affiche ce texte et un lien vers `/mes-reservations` ; le bouton « Confirmer la réservation » reste désactivé tant qu'un envoi est en cours (test sur le source)
5. Le message réseau générique « Impossible de joindre le serveur… » reste dans `app/static/commun.js` et sert toujours au chargement des ressources et aux autres écrans : `test_state_texts_are_distinct_french_texts` de `tests/test_pages_membre.py` et de `tests/test_pages_connexion_disponibilite.py` restent verts, le premier complété par le nouvel état, distinct des autres
6. Le README (parcours membre) décrit le résultat inconnu et l'invitation à vérifier « Mes réservations » avant de recommencer
7. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/17-resultat-inconnu-apres-coupure-reseau.md` poussé

Le rapport de fin de session est `rapports/17-resultat-inconnu-apres-coupure-reseau.md`, d'après `rapports/MODELE.md`.
