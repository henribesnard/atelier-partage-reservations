# Rapport de recette — Session 09 : Interface : parcours membre (nouvelle réservation, mes réservations)

## État à la fin de la passe

**Verdict : VALIDÉE AVEC RÉSERVES** (passe de recette n° 2, branche `session/09-interface-parcours-membre-nouvelle-reser`, tête `b11c2c1`, PR n° 10). Trois réserves **mineures**, toutes éprouvées un par un (N1, N2, N4 — voir « Problèmes rencontrés ») ; aucun critère bloquant en échec, aucun défaut bloquant ou majeur, aucun test supprimé, ignoré ou affaibli, aucun commit de code de ma part (seul ce rapport est poussé).

Recette menée depuis un environnement propre : `python -m venv .venv`, `python -m pip install -r requirements-dev.txt` (versions lues par `pip list` : Python 3.12.16, FastAPI 0.168.4, pytest 8.4.2, httpx 0.29.0), puis `python -m pytest -q` rejoué par mes soins : **605 tests passés en 45,6 s** (comme annoncé par le rapport de développement). Les quatre fichiers de tests concernés rejoués seuls : `tests/test_specification.py`, `tests/test_bookings_concurrency.py`, `tests/test_pages_membre.py`, `tests/test_pages_connexion_disponibilite.py` → **133 passed**.

Le conteneur n'a **aucun navigateur** (`which chromium firefox node` → rien) et le proxy de sortie bloque `127.0.0.1:8000` et `localhost:8000`, donc pas de serveur uvicorn en HTTP réel. Toutes les vérifications ont été faites autrement, à deux niveaux :

- **Niveau HTTP/HTML** : application lancée in-process (`TestClient` sur base temporaire, horloge injectée à 2030-01-15 09:00 UTC = 10 h 00 Paris) ; script de vérification indépendant (`/tmp/verify_criteres.py`) relisant les pages servies avec `html.parser` et rejouant les gestes API exacts des scripts (connexion, réservations, conflit, annulations, 409/404) : 18/19 contrôles PASS, le 19e (C7) était un bug de comparaison de mon script, re-vérifié ensuite à la main : zones `aria-live` présentes et 9 textes distincts présents.
- **Niveau interface réelle** : les **vrais scripts servis** (`commun.js`, `nouvelle-reservation.js`, `mes-reservations.js`) exécutés dans le moteur **QuickJS** (paquet PyPI `quickjs`) avec un faux DOM construit en parsant le **vrai HTML servi**, une horloge `Date` contrôlée, un `Intl.DateTimeFormat` de substitution (Paris = UTC+1, janvier) et un `fetch` routé vers l'application réelle (TestClient connecté en membre1/membre2/admin, jeton CSRF réel). 18 scénarios « Nouvelle réservation » et 15 scénarios « Mes réservations », tous passés.

CI lue par l'API GitHub : commit tête de la PR n° 10 `b11c2c1dd05b2c33fac1f967669af85e79471bd3` ; check-run « Tests Python 3.12 » `completed`/`success` (workflow run `516222`). Le contenu de l'artefact `junit` n'est pas consultable depuis ce conteneur (domaine non joignable) ; `.github/workflows/ci.yml` est non modifié et impose l'artefact (`pytest --junitxml=junit.xml` + `actions/upload-artifact` `name: junit`, `if-no-files-found: error`).

## Critères d'acceptation

| Critère | Atteint | Preuve (rejouée par la recette) |
| --- | --- | --- |
| 1 | oui | Script indépendant : `GET /nouvelle-reservation` et `/mes-reservations` → 200 `text/html; charset=utf-8`, `lang="fr"`, `viewport width=device-width, initial-scale=1`, chaque champ (`date-reservation`, `heure-debut`, `note-reservation`) a un `<label for>`. Tests rejoués : `test_member_pages_are_html_in_french_with_viewport`, `test_member_pages_label_every_field`, `test_dynamic_checkboxes_get_a_label_for`. En QuickJS : 6 cases à cocher créées, chacune avec `label htmlFor` pointant sur la case. |
| 2 | oui | `fieldset#choix-ressources` + `legend « Ressources à réserver »` ; `input type="date"` ; **28 options 08:00 → 21:30** par pas de 30 min (liste exacte comparée) ; `<output id="heure-fin">` : en QuickJS, 21 h 30 → fin affichée **« 22 h 00 »** ; `textarea maxlength="500"`. Seules les ressources `status === 'active'` proposées (ressource archivée exclue en QuickJS avec 11 actives + 1 archivée). Tests : `test_resources_offered_as_checkboxes_in_fieldset_with_legend`, `test_date_field_and_half_hour_start_times`, `test_computed_end_is_displayed`, `test_note_is_limited_to_500_characters`. |
| 3 | oui | En QuickJS : « Vérifier la réservation » affiche le résumé (ressources, date « mercredi 16 janvier 2030 », « de 10 h 00 à 10 h 30 (heure de Paris) », note), focus posé sur le résumé ; tout changement masque le résumé. **Un seul `POST /api/v1/bookings`** dans tout le script, déclenché uniquement par le clic sur « Confirmer la réservation » du résumé (double vérification : aucun POST avant le clic ; `submit` du formulaire fait `preventDefault` sans appeler l'API). Corps exact envoyé : `{"resource_ids":[1],"start":"2030-01-16T10:00","end":"2030-01-16T10:30","note":null}` avec `X-CSRF-Token`. |
| 4 | oui | Conflit rejoué (membre2 a réservé la ressource) : `409 booking_conflict`, `details == {"resource_ids": [1, 4]}` **strictement**, aucun nom de membre ni note d'autrui dans le corps ; en QuickJS le message affiché est « Créneau indisponible pour : Salle Démo Azur. Aucune réservation n'a été enregistrée… », le bloc succès reste masqué, le résumé se masque, aucune réservation partielle côté membre1 (`total == 0`). Succès : `201` → « Réservation confirmée : Salle Démo Azur, le mercredi 16 janvier 2030 de 10 h 00 à 10 h 30. » + lien `href="/mes-reservations"` visible. |
| 5 | oui | Sections « À venir » et « Historique » présentes. En QuickJS avec 4 réservations (future, en cours, passée, future annulée) : À venir = « En cours » + « Confirmée », Historique = « Annulée » + « Terminée » (les 4 libellés en texte, tri : à venir croissant, historique plus récent d'abord). |
| 6 | oui | Bouton « Annuler la réservation » présent **uniquement** sur la réservation confirmée non commencée (1 bouton sur 2 éléments à venir, 0 en historique). `window.confirm` demandé avant l'appel (message enregistré), puis `POST /api/v1/bookings/{id}/cancel` ; succès « Réservation annulée : le créneau du … est libéré. » seulement quand l'API renvoie `status === 'annulee'`, la réservation bascule en « Annulée » dans l'historique. `409` → « Annulation impossible : Cette réservation a déjà commencé : elle ne peut plus être annulée. » (jamais de succès après un échec, vérifié aussi en réseau). `404` sur la réservation d'autrui. Double annulation → `409 booking_not_confirmed`. |
| 7 | oui | `#etat` sur les deux pages et `#message-action` sur « Mes réservations », toutes `aria-live="polite" role="status"`. Textes français distincts éprouvés en QuickJS : chargement ressources, chargement réservations, liste vide (« Vous n'avez encore aucune réservation. » + paragraphes « vide » visibles), conflit, erreur réseau, succès réservation, succès annulation, échec annulation, validations (aucune ressource, date manquante/invalide, créneau passé, note > 500, > 10 ressources). |
| 8 | oui | Re-vérifié par mes soins : aucun `innerHTML`/`outerHTML`/`insertAdjacentHTML`/`document.write` dans tous les `*.js` et `*.html` de `app/static/` ; aucune largeur CSS > 390 px (recomputé avec le même algorithme), pas de `overflow-x` ni `nowrap` ; `:focus-visible` avec `outline: 3px solid` présent. Note XSS éprouvée en QuickJS : une note `<b>gras</b> & "accents" <script>alert(1)</script>` apparaît dans le résumé **en texte brut**, aucun élément HTML créé. Les tests généraux (`ALL_PAGES` = 4 pages) restent verts (inclus dans les 133). |
| 9 | oui | Sur `/disponibilite`, `/nouvelle-reservation`, `/mes-reservations` : nav avec les 3 liens (Disponibilité / Nouvelle réservation / Mes réservations), `aria-current="page"` sur la page courante, bouton « Se déconnecter ». README : section « Parcours membre » avec `/nouvelle-reservation`, `/mes-reservations`, « Confirmer la réservation », « Annuler la réservation », « À venir », « Historique », « Confirmée », « En cours », « Terminée », « Annulée ». |
| 10 | oui | `python -m pytest -q` rejoué : **605 passed** (45,6 s), `tests/test_specification.py` inclus et vert ; check-run GitHub du commit `b11c2c1…` : « Tests Python 3.12 » `completed`/`success` ; artefact `junit` imposé par `ci.yml` non modifié (contenu non consultable ici, voir non vérifié) ; rapport de développement `rapports/09-interface-parcours-membre.md` présent sur la branche. |

## Déroulé de la checklist (`sessions/09-interface-parcours-membre.recette.md`)

| N° | Résultat |
| --- | --- |
| 1 | `python -m pytest -q` → 605 passed |
| 2 | Parcours clavier réel impossible sans navigateur (voir non vérifié) ; équivalent rejoué en QuickJS : cochage de deux ressources, date à venir, 10:00 → résumé avec les deux ressources et « de 10 h 00 à 10 h 30 » ; `tabindex` positifs absents des pages (test rejoué), focus posé sur le résumé |
| 3 | « Confirmer la réservation » → « Réservation confirmée : … » + lien « Voir mes réservations » (`/mes-reservations`) |
| 4 | Second membre, même ressource et même créneau → « Créneau indisponible pour : Salle Démo Azur… », aucun nom de membre ni note d'autrui |
| 5 | `/mes-reservations` → réservation « Confirmée » dans « À venir » |
| 6 | « Annuler la réservation », confirmation → « Réservation annulée : … est libéré. », état « Annulée » dans l'historique |
| 7 | 390 px réel impossible sans navigateur ; contrôle CSS rejoué : aucune largeur > 390 px, pas de `overflow-x`/`nowrap`, viewport présent |
| 8 | Erreur réseau (fetch rejeté) → « Impossible de joindre le serveur… », aucun succès affiché (réservation et annulation) |
| 9 | Check-run GitHub de la PR n° 10 (tête `b11c2c1`) : job « Tests Python 3.12 » vert ; artefact `junit` publié par la config (contenu non consultable depuis le conteneur) |

## Essais hors checklist (recette)

| Essai | Résultat | Risque éprouvé |
| --- | --- | --- |
| Horloge navigateur à 09 h 00 Paris (serveur à 10 h 00) : la réservation de 09 h 30 paraît « Confirmée » avec bouton d'annulation ; clic → l'API répond `409 booking_started` | « Annulation impossible : Cette réservation a déjà commencé… », jamais de succès affiché | N1 (confirmé, sûr) |
| Horloge navigateur en avance (16/01 15 h) : réservation du 16/01 14 h affichée « En cours », **aucun bouton**, alors que l'API (horloge du 15/01) accepte l'annulation (`200`) | bouton masqué à tort | N1 (confirmé) |
| Réponse perdue après le POST (réseau coupé côté client, requête exécutée côté serveur) | erreur réseau affichée alors que la réservation **est enregistrée** (`total` passe à 2) ; nouvel essai sur le même créneau → `409 booking_conflict` sur **sa propre** ressource, message « Créneau indisponible pour : … » déroutant ; aucun doublon, aucun faux succès | N2 (confirmé) |
| Réservation à date future annulée | classée « Annulée » dans **Historique**, pas « À venir » (conforme au README et à l'hypothèse déclarée) | N3 (confirmé, conforme) |
| Admin avec 139 réservations au total (131 à lui) | 2 requêtes `GET /bookings?page=1,2` (100/page), 131 affichées = uniquement les siennes (filtre `user.id`) ; **plafond `MAX_PAGES = 100`** → au-delà de 10 000 réservations, liste silencieusement tronquée | N4 (confirmé) |
| `window.confirm` refusé | aucun POST envoyé, « Annulation abandonnée : la réservation est conservée. » | N5 (confirmé, comportement prévu et sûr) |
| Rendu réel navigateur (aria-live lu par lecteur d'écran, boîte `confirm`, clavier, 390 px) | aucun navigateur dans le conteneur ; remplacé par QuickJS + contrôles HTML/CSS | N6 (non vérifiable ici) |
| `Intl.DateTimeFormat` fr-FR réel | substitut QuickJS (Paris = UTC+1) ; les heures affichées étaient cohérentes (09:00Z → 10 h 00) | N7 (non vérifiable ici) |
| Artefact `junit` de la CI | domaine non joignable ; check-run `success` lu par l'API + `ci.yml` vérifié (`name: junit`, `if-no-files-found: error`) | N8 |
| Double clic rapide sur « Confirmer la réservation » avant la réponse | 1 seul POST envoyé (garde `sending` + bouton désactivé) | — |
| Concurrence API : 8 fils, même créneau, même ressource | `1×201 + 7×409 booking_conflict`, exactement 1 réservation enregistrée sur le créneau | — |
| Note de 501 caractères ; date `2030-02-30` ; créneau passé ; 11 ressources cochées ; aucune ressource ; date vide | messages dédiés respectifs (« 500 caractères », « Date invalide », « déjà passé », « dix ressources au plus », « au moins une ressource », « Choisissez une date. ») | — |
| Note contenant `<script>`, `<b>`, guillemets, accents dans le résumé et la liste | affichée en texte brut (`textContent`), aucun élément HTML créé | — |
| Page « Mes réservations » sans session (401) | redirection vers `/connexion` | — |

## Non vérifié / hypothèses

- **Rendu réel dans un navigateur** (zone `aria-live` lue par un lecteur d'écran, boîte `window.confirm`, parcours au clavier, affichage à 390 px) : aucun navigateur dans le conteneur. Vérifié à la place par les tests sur le HTML servi, les contrôles CSS (aucune largeur > 390 px) et l'exécution des vrais scripts dans QuickJS avec un faux DOM. À refaire au jalon H01 côté porteur si souhaité.
- **Formatage `Intl.DateTimeFormat` fr-FR réel** : remplacé par un substitut dans QuickJS (N7) ; la logique de fuseau (`Europe/Paris`) est vérifiée via `parisParts`, les heures affichées étaient cohérentes.
- **Contenu de l'artefact `junit` de la CI** : domaine des artefacts non joignable (N8) ; vérifiés à la place : conclusion `success` du check-run du commit tête via l'API GitHub, et `ci.yml` non modifié imposant `name: junit` avec `if-no-files-found: error`.
- **Serveur live en HTTP réel** : le proxy du conteneur bloque `127.0.0.1:8000` et `localhost:8000` ; toutes les vérifications passent par le `TestClient` in-process (même application, même code servi).

## Problèmes rencontrés

Trois réserves, toutes **mineures** (aucun défaut bloquant ni majeur) :

1. **(N1)** Les états « En cours » / « Terminée » et l'offre du bouton d'annulation reposent sur l'horloge du navigateur : avec une horloge décalée, le bouton peut être proposé puis refusé par l'API (`409 booking_started`, message d'erreur affiché) ou masqué à tort alors que l'API accepterait l'annulation. L'API reste seule juge, l'échec n'est jamais présenté comme un succès, aucune perte de données : défaut d'affichage mineur.
2. **(N2)** Après une erreur réseau suivant la confirmation, la réservation a pu être enregistrée sans que l'utilisateur le sache ; resoumettre le même formulaire affiche alors un `409 booking_conflict` sur sa propre réservation, avec le message « Créneau indisponible pour : … » déroutant. Aucun doublon ni faux succès : défaut mineur.
3. **(N4)** « Mes réservations » d'un administrateur charge **toutes** les pages de `GET /bookings` (2 requêtes pour 139 réservations, O(total)) et le plafond `MAX_PAGES = 100` (10 000 réservations) tronque silencieusement la liste au-delà, sans message. Mineur à l'échelle v1 locale.

Aucun défaut bloquant. Aucun test supprimé, ignoré ou affaibli (605 cas, conforme au rapport de développement). Aucun code modifié par la recette.

## Prochaine étape

Session 10 (interface d'administration), puis recette de bout en bout (session 11) — avec, si possible, un vrai navigateur pour le rendu à 390 px, le clavier et le lecteur d'écran (N6).
