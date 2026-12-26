---
numero: "16"
titre: "Créneaux passés affichés « Passé »"
phase: "F"
environnement: "CLOUD"
precision_environnement: "rendu navigateur vérifié en recette"
complexite: 2
fichiers_declares:
  - "app/availability.py"
  - "app/static/disponibilite.js"
  - "app/static/disponibilite.html"
  - "app/static/nouvelle-reservation.js"
  - "app/static/nouvelle-reservation.html"
  - "app/static/commun.js"
  - "tests/test_availability.py"
  - "tests/test_pages_connexion_disponibilite.py"
  - "tests/test_pages_membre.py"
  - "docs/API.md"
  - "README.md"
criteres:
  1: "Un test reproduit le retour 4 côté API : avec l'horloge injectée à 2030-06-03 10 h 15 heure de Paris, `GET /api/v1/availability` sur cette journée renvoie un champ de premier niveau `now` égal à `2030-06-03T10:15:00+02:00` ; les clés de chaque ressource restent exactement `id`, `name`, `type` et `busy`"
  2: "`app/static/disponibilite.js` définit `PAST = 'Passé'` et une fonction d'état de créneau qui renvoie `PAST` quand le début du créneau est strictement antérieur au `now` de la réponse, avant tout test d'occupation ; un test sur le source vérifie cette fonction et que la comparaison n'utilise ni `Date.now()` ni `new Date()` sans argument"
  3: "Un créneau dont le début est égal à `now` n'est pas « Passé » (comparaison stricte dans le script) et l'API l'accepte : un test réserve à 10 h 00 avec l'horloge à 10 h 00 et obtient `201`"
  4: "`app/static/nouvelle-reservation.js` lit l'instant du serveur (`now` de `GET /api/v1/availability` pour la date choisie) et rend non sélectionnables (`disabled`) les heures de début strictement antérieures ; un test sur le source vérifie la lecture de `now` et la pose de `disabled`, et la liste servie des 28 heures de début de 08:00 à 21:30 reste inchangée"
  5: "Les textes « Libre », « Occupé » et « Passé » sont distincts ; `test_availability_script_period_and_slots` et `test_state_texts_are_distinct_french_texts` restent verts, complétés par `PAST = 'Passé'`"
  6: "`docs/API.md` décrit le champ `now` ; le README décrit l'écran Disponibilité avec les mentions « Libre », « Occupé » ou « Passé » et l'heure de référence du serveur"
  7: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/16-creneaux-passes-affiches-passe.md` poussé"
recette: "sessions/16-creneaux-passes-affiches-passe.recette.md"
---

# Session 16 — Créneaux passés affichés « Passé »

## Objectif

Corriger le retour 4 : un créneau déjà commencé ou terminé n'est jamais présenté comme libre. L'écran Disponibilité l'affiche « Passé » et l'écran Nouvelle réservation ne permet pas de le choisir. L'heure de référence est celle du serveur, présentée en heure de Paris.

## Références

- `spec/retours-01.md` : retour 4.
- Spécification § 4.2 (disponibilité), RG-03 (fuseau), RG-05 (pas de réservation dans le passé), AC-04, AC-12.
- `sessions/critique.yaml` : question Q3 et son hypothèse ; hypothèse du retour 4 (champ `now`).

## Décisions applicables

- Retours de `spec/retours-01.md` : un retour d'origine « porteur » complète la spécification et prime sur elle ; un retour d'origine « vérification finale » signale un écart à la spécification sans la modifier.
- Critique de la version 2 (`sessions/critique.yaml`) : questions Q1 à Q8 non bloquantes, tranchées par leur hypothèse à défaut tant que le porteur n'a pas répondu autrement dans `decisions/`. Vérifie dans `decisions/` qu'aucune réponse plus récente ne les remplace avant de commencer.
- Décisions du porteur de la version 1 (`decisions/2026-12-24-q1-rg-07-et-rg-08-se-contredisent-qui-peut-annuler-une.md`) : toujours valables, sauf la réservation d'une seule demi-heure, levée par le retour 10 (session 18 seulement).
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle, `textContent` et jamais `innerHTML`).
- Un test qui reproduit le défaut est écrit **avant** la correction : il échoue sur le code de `main` et passe après. Le rapport recopie la sortie de ce test sur `main` (échec) puis sur la branche (succès).

## Règle retenue (hypothèses du retour 4 et Q3)

- L'instant de référence est celui du serveur (horloge injectée `app.state.clock`), renvoyé par `GET /api/v1/availability` dans un nouveau champ de premier niveau `now`, en ISO 8601 avec le décalage de Paris, à la seconde.
- Un créneau est « Passé » si son début est **strictement** antérieur à `now`, qu'il soit occupé ou non. Un créneau qui commence exactement à `now` reste réservable, comme l'accepte déjà l'API (`slot_in_past` seulement si le début est antérieur).
- L'horloge du navigateur ne sert plus qu'à proposer la date par défaut des filtres.

## À faire

1. Écrire d'abord le test du critère 1 et constater son échec sur `main`.
2. `app/availability.py` : ajouter `now` à la réponse.
3. `app/static/disponibilite.js` : état « Passé » et texte associé (sans `innerHTML`).
4. `app/static/nouvelle-reservation.js` : lecture de `now` et heures de début passées désactivées pour la date choisie ; la réponse `400` `slot_in_past` de l'API reste affichée si elle survient.
5. Mettre à jour `docs/API.md` et le README.

## Hors périmètre

Choix de l'heure de fin (session 18) ; comportement de l'écran après une coupure réseau (session 17) ; toute règle de l'API de création de réservation.

## Tests et documentation existants à adapter

- `tests/test_pages_connexion_disponibilite.py` : `test_availability_script_period_and_slots` (`FREE = 'Libre'`, `BUSY = 'Occupé'`) et `test_state_texts_are_distinct_french_texts`, complétés.
- `tests/test_availability.py` : `test_member_sees_every_active_resource_with_empty_busy` (clés par ressource) reste tel quel ; nouveaux tests sur `now`.
- `tests/test_pages_membre.py` : la liste des 28 heures de début servie reste vérifiée ; nouveau contrôle du script.
- `README.md` (« Écrans disponibles » : Disponibilité) et `docs/API.md` (`GET /api/v1/availability`).

## Critères d'acceptation

1. Un test reproduit le retour 4 côté API : avec l'horloge injectée à 2030-06-03 10 h 15 heure de Paris, `GET /api/v1/availability` sur cette journée renvoie un champ de premier niveau `now` égal à `2030-06-03T10:15:00+02:00` ; les clés de chaque ressource restent exactement `id`, `name`, `type` et `busy`
2. `app/static/disponibilite.js` définit `PAST = 'Passé'` et une fonction d'état de créneau qui renvoie `PAST` quand le début du créneau est strictement antérieur au `now` de la réponse, avant tout test d'occupation ; un test sur le source vérifie cette fonction et que la comparaison n'utilise ni `Date.now()` ni `new Date()` sans argument
3. Un créneau dont le début est égal à `now` n'est pas « Passé » (comparaison stricte dans le script) et l'API l'accepte : un test réserve à 10 h 00 avec l'horloge à 10 h 00 et obtient `201`
4. `app/static/nouvelle-reservation.js` lit l'instant du serveur (`now` de `GET /api/v1/availability` pour la date choisie) et rend non sélectionnables (`disabled`) les heures de début strictement antérieures ; un test sur le source vérifie la lecture de `now` et la pose de `disabled`, et la liste servie des 28 heures de début de 08:00 à 21:30 reste inchangée
5. Les textes « Libre », « Occupé » et « Passé » sont distincts ; `test_availability_script_period_and_slots` et `test_state_texts_are_distinct_french_texts` restent verts, complétés par `PAST = 'Passé'`
6. `docs/API.md` décrit le champ `now` ; le README décrit l'écran Disponibilité avec les mentions « Libre », « Occupé » ou « Passé » et l'heure de référence du serveur
7. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/16-creneaux-passes-affiches-passe.md` poussé

Le rapport de fin de session est `rapports/16-creneaux-passes-affiches-passe.md`, d'après `rapports/MODELE.md`.
