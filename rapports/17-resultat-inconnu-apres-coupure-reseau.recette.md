# Rapport de recette — Session 17 : Résultat inconnu après une coupure réseau à la confirmation (passe n° 2)

## État à la fin de la session

Recette terminée, rejouée depuis la branche `session/17-resultat-inconnu-apres-une-coupure-resea` au commit `b3e2143` : venv neuf, `python -m pip install -r requirements-dev.txt` (Python 3.12.16, pytest 8.4.2, fastapi 0.168.5), suite complète `python -m pytest` : **966 passed**, dont `tests/test_specification.py`. Reproduction du retour 5 sur `origin/main` par worktree (`git worktree add /tmp/r17-main origin/main`, `tests/test_pages_membre.py` et `tests/test_booking_retry.py` de la branche copiés dessus) : **8 tests échouent sur `main`**, dont le test du critère 3 (`test_network_failure_on_confirm_shows_unknown_result_not_generic_network`) ; les 8 passent sur la branche. CI lue par l'API GitHub : check-run « Tests Python 3.12 » `completed / success` sur `b3e2143ab2a3caaffd0b90da96ee0e3980354f0f` (pull request n° 19) ; le workflow publie l'artefact `junit` (`if: always()`, `name: junit`).

**Verdict : VALIDÉE AVEC RÉSERVES** — les 7 critères sont atteints, aucun défaut bloquant, aucune comparaison bloquante avec les sessions 18 et 19. Réserve : le risque déclaré N2 est confirmé (défaut D1, mineur).

## Ce qui a été fait

- Checklist `sessions/17-resultat-inconnu-apres-coupure-reseau.recette.md` déroulée point par point depuis la branche, par mes propres commandes (pas reprises du rapport de développement) : reproduction sur `main`, tests ciblés, lecture du source et du README, CI par l'API GitHub.
- Chaque critère d'acceptation vérifié à l'appui (table ci-dessous).
- Comparaison test par test des ajouts de la branche (`git diff origin/main...HEAD`) avec les objectifs et critères des sessions 18 et 19.
- Essais hors checklist : exécution réelle de `app/static/commun.js` dans le moteur JavaScript QuickJS (installé par pip dans le venv, hors dépôt) avec `fetch`, `AbortController` et minuteurs simulés ; essais API en direct sur base temporaire (doublon, concurrence, entrées inattendues) ; risques déclarés N1 à N5 éprouvés un par un.
- Le point 4 de la checklist (coupure réseau dans un navigateur) n'est pas exécutable dans ce conteneur (ni navigateur ni Node) : voir « Non vérifié ».

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | `python -m pytest tests/test_booking_retry.py -v` : 8 passed, dont `test_same_booking_sent_twice_gives_201_then_409_and_one_booking` (201 puis 409 `booking_conflict`, une seule ligne `booking` `confirmee` sur le créneau, avec ses deux liaisons). Essai propre en direct : second POST identique → 409 `booking_conflict` avec `details.resource_ids=[1, 2]` ; POST identique avec une autre note → 409 aussi ; `GET /api/v1/bookings` → `total = 1`. |
| 2 | oui | `test_common_request_can_be_bounded_with_abort_controller` et `test_confirm_posts_booking_with_a_15_second_timeout` (appel exact `A.api('/bookings', { method: 'POST', body: request.body, timeoutMs: CONFIRM_TIMEOUT_MS })`, `var CONFIRM_TIMEOUT_MS = 15000;`, exactement 2 occurrences). Exécution QuickJS de `commun.js` : délai de 100 ms dépassé sur un `fetch` sans réponse → rejet `ApiCallError` `kind='network'`, `timedOut=true` ; sans `timeoutMs`, aucun `AbortController` n'est créé et l'appel n'est pas borné. |
| 3 | oui | `test_network_failure_on_confirm_shows_unknown_result_not_generic_network` : **échoue sur `origin/main`** (parmi les 8 échecs constatés par worktree) et passe sur la branche. La branche d'échec de `POST /bookings` appelle `showUnknownResult()` pour `error.kind === 'network'`, jamais `A.MESSAGES.network` ; le texte contient « inconnu » et « Mes réservations ». |
| 4 | oui | `test_unknown_result_is_shown_in_live_zone_with_link` (zone `#etat` servie avec `aria-live="polite"` et `role="status"` — `app/static/nouvelle-reservation.html` ligne 94 ; lien créé avec `createElement`/`textContent` vers `/mes-reservations`) et `test_confirm_button_stays_disabled_while_sending` (bouton désactivé avant l'appel, réactivé seulement dans les gestionnaires de réponse). `showUnknownResult` écrit le texte puis ajoute le lien dans la zone. |
| 5 | oui | `test_state_texts_are_distinct_french_texts` vert dans `tests/test_pages_membre.py` (état « résultat inconnu » ajouté, distinct des autres) et dans `tests/test_pages_connexion_disponibilite.py` (inchangé) ; `test_resource_loading_keeps_generic_network_message` ; grep : `A.MESSAGES.network` reste utilisé par `administration.js`, `disponibilite.js`, `mes-reservations.js` et par `showError` (chargement des ressources) de `nouvelle-reservation.js`. Aucun `innerHTML` dans `app/static/`. |
| 6 | oui | `test_readme_member_journey_describes_unknown_result` ; lecture directe de l'étape 3 du « Parcours membre » : résultat inconnu, 15 secondes sans réponse, lien vers « Mes réservations » avant de recommencer, « ne crée jamais de doublon ». |
| 7 | oui | `python -m pytest` : 966 passed (dont `tests/test_specification.py`) ; check-run CI `completed / success` sur `b3e2143` lu par l'API GitHub ; `.github/workflows/ci.yml` non modifié et publie l'artefact `junit` ; rapport de développement `rapports/17-resultat-inconnu-apres-coupure-reseau.md` présent sur la branche (commit `b3e2143`). |

## Essais hors checklist

- **Reproduction sur `main`** (checklist point 1) : worktree `origin/main` + fichiers de test de la branche → `8 failed, 48 passed` ; sur la branche les mêmes fichiers passent. Le test du critère 3 échoue bien sur `main`.
- **Exécution réelle de `commun.js` sous QuickJS** (N5 partiel) : 7 scénarios rejoués avec `fetch`/`AbortController`/horloge factice — (1) délai dépassé, `fetch` sans réponse → rejet `network`, `timedOut=true` ; (2) sans `timeoutMs` → aucun signal, aucun minuteur ; (3) réponse 201 JSON → succès, minuteur arrêté ; (4) corps de réponse interrompu après le délai → `network`, `timedOut=true` ; (5) réponse 409 → rejet `api`, `code='booking_conflict'`, `details` transmis ; (6) N1 : jeton non en cache et réseau coupé → seul `GET /auth/me` est émis, `POST /bookings` n'est **jamais envoyé**, mais l'erreur reçue vaut `kind='network'` ; (7) jeton en cache puis coupure pendant le POST → abort à 15 s → `network`, `timedOut=true`, 2 appels émis.
- **Concurrence et doublon** (perte/corruption de données) : deux POST identiques simultanés (même membre, deux sessions) répétés 5 fois, plus membre1 contre membre2 sur le même créneau : à chaque essai exactement un `201`, les autres `409 booking_conflict`, et exactement **une** ligne `confirmee` en base ; aucune erreur de verrou SQLite, aucun 500.
- **Entrées inattendues sur `POST /api/v1/bookings`** : `resource_ids` dupliqué → 400 ; note de 501 caractères → 400, de 500 → 201 ; champ inconnu → 400 ; `start > end` → 400 `invalid_interval` ; début 10:15 → 400 `slot_not_aligned` ; créneau passé → 400 `slot_in_past` ; ressource inexistante ou id `2^63` → 404 ; surrogate isolé envoyé en corps brut → 400 `invalid_text` ; corps liste → 400 ; `resource_ids` vide → 400 ; 11 ressources → 400 ; sans jeton → 403 `csrf_invalid` ; sans session → 401. **Aucun 500** (N3 non reproduit).
- **N1 éprouvé** (QuickJS, scénario 6) : si l'obtention du jeton échoue faute de réseau avant l'envoi, la page affiche « résultat inconnu » alors que rien n'a été envoyé. Avis : cas prudent et acceptable — le texte « la réservation **a pu** être enregistrée » reste vrai ; en pratique le jeton est en cache dès le chargement (`fetchCurrentUser` dans `start()`), ce chemin exige une panne entre les deux.
- **N2 confirmé** : voir défaut D1.
- **N3** : non reproduit — toutes les entrées testées répondent 4xx ; la transaction est validée ou annulée en bloc (`BEGIN IMMEDIATE`) avant toute réponse d'erreur, une 500 ne pouvant survenir qu'après un échec interne non atteignable ici. La classification « échec » d'une éventuelle 500 reste donc acceptable.
- **N4** : `tests/test_pages_membre.py` figure dans les fichiers déclarés de la session 18, qui peut donc adapter l'appel exact attendu (`timeoutMs: CONFIRM_TIMEOUT_MS`) ; pas de défaut bloquant.
- **N5** : syntaxe des 7 scripts `app/static/*.js` validée par esprima (pip, hors dépôt) ; logique de `commun.js` exécutée sous QuickJS. Le rendu dans un vrai navigateur et l'`AbortController` natif restent non vérifiés (voir ci-dessous).
- **Comparaison avec les sessions 18 et 19** (`git diff origin/main...HEAD` parcouru test par test) : aucun test ajouté ou modifié par la branche ne fige une route, une page, une méthode HTTP, un fichier, une table, un lien ou une commande promis par la session 18 ou 19 — aucun défaut bloquant. `test_booking_retry.py` importe `js`, `function_body`, `page_body`, `resource_ids` depuis `tests/test_pages_membre.py` (fichier déclaré de la session 18) : `page_body(ids, day, start, end, note)` accepte déjà une fin quelconque, compatible avec les créneaux multiples de la session 18. Points de vigilance (risques, pas des défauts certains) : `test_confirm_posts_booking_with_a_15_second_timeout` exige la chaîne exacte de l'appel `A.api('/bookings', …)` et `count("CONFIRM_TIMEOUT_MS") == 2` dans `nouvelle-reservation.js`, fichier que la session 18 réécrit en s'engageant à garder l'état « résultat inconnu » en place ; `test_readme_member_journey_describes_unknown_result` exige des libellés exacts (« 15 secondes », « doublon ») dans la section « Parcours membre » du README, que la session 18 (critère 10) et la session 19 (critère 4, « sans retirer d'information exacte ») éditent. À surveiller à leurs livraisons.

## Défauts

### D1 — Après un résultat inconnu, le renvoi identique affiche « Aucune réservation n'a été enregistrée » alors que la propre réservation du membre occupe le créneau (N2 confirmé)

- Étapes : 1) `membre1` envoie `POST /api/v1/bookings` → 201, la réponse est perdue (coupure) ; 2) il vérifie de nouveau la même demande et confirme → `POST` identique → 409 `booking_conflict` ; 3) `showSendError` affiche « Créneau indisponible pour : … Aucune réservation n'a été enregistrée. Choisissez un autre créneau ou d'autres ressources. »
- Attendu : un message nuancé quand le conflit provient de la propre réservation du membre issue du premier envoi.
- Obtenu : le message générique de conflit, inexact dans ce cas — `GET /api/v1/bookings` montre bien `total = 1`, la réservation du membre occupe le créneau (vérifié en direct et par `test_same_booking_sent_twice_gives_201_then_409_and_one_booking`).
- Gravité : mineur (aucun doublon créé — le 409 le garantit —, aucune perte de données ; le lien « Vérifier Mes réservations » a été affiché à l'étape du résultat inconnu).

## Écarts par rapport au prompt de session

- Aucun écart sur les critères 1 à 7. Le périmètre de la branche est respecté : `git diff origin/main...HEAD --stat` ne touche que `README.md`, `app/static/commun.js`, `app/static/nouvelle-reservation.js`, `tests/test_booking_retry.py`, `tests/test_pages_membre.py` et le rapport de développement (`nouvelle-reservation.html` et `tests/test_pages_connexion_disponibilite.py`, déclarés, sont restés inchangés).

## Non vérifié / hypothèses

- Rendu dans un vrai navigateur (coupure réseau réelle, `AbortController` natif, affichage du lien pendant la coupure, lecteur d'écran) : **non vérifié** — aucun navigateur ni Node dans le conteneur ; vérifié seulement par esprima (syntaxe des 7 scripts) et QuickJS (logique de `commun.js` exécutée, scénarios ci-dessus).
- Artefact `junit` de la CI : non téléchargeable (domaine des journaux non joignable) ; le verdict CI repose sur l'API GitHub (check-run `success` sur `b3e2143`) et sur le fichier de workflow (`actions/upload-artifact`, `name: junit`, `if: always()`).
- Hypothèse Q4 (aucune clé d'idempotence, la règle de non-chevauchement suffit) : vérifiée en pratique, y compris en concurrence (201 puis 409, une seule ligne en base).

## Problèmes rencontrés

- Aucun. (Le worktree de reproduction `/tmp/r17-main` a été supprimé après usage ; le venv `.venv` est ignoré par git.)

## Prochaine étape

- Verdict **VALIDÉE AVEC RÉSERVES** (défaut D1, mineur). Suites proposées, hors périmètre de cette recette : nuancer le message affiché pour un 409 `booking_conflict` survenant après un résultat inconnu (N2/D1) ; éprouver la coupure réseau dans un vrai navigateur lors d'une recette ultérieure (N5) ; surveiller à la livraison des sessions 18 et 19 les tests « chaînes exactes » sur `nouvelle-reservation.js` et le README signalés ci-dessus.
