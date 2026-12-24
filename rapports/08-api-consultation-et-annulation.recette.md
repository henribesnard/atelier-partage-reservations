# Rapport de recette — Session 08 : API de consultation et d'annulation des réservations

## État à la fin de la passe

**Verdict : VALIDÉE AVEC RÉSERVES** (passe de recette n° 3, branche `session/08-api-de-consultation-et-d-annulation-des`, tête `16443eb`, PR n° 9). Cinq réserves mineures, toutes documentées (voir « Problèmes rencontrés ») ; aucun critère bloquant en échec, aucun défaut bloquant, aucun test supprimé, ignoré, renommé ou affaibli.

Recette menée depuis un environnement propre : `python -m venv .venv`, `python -m pip install -r requirements-dev.txt` (versions vérifiées à la source par `pip list` : Python 3.12.16, FastAPI 0.168.4, pytest 8.4.2, httpx 0.29.0), puis `python -m pytest -q` rejoué par mes soins : **548 tests passés** en 73,7 s. Collecte comparée : 548 cas sur la branche contre 496 sur `origin/main` (+52) ; `comm -23` entre les deux listes de cas collectés est **vide** : aucun cas de test existant supprimé, renommé ou retiré (RG-08). Les 52 nouveaux cas sont tous dans `tests/test_bookings_list_cancel.py`. `tests/test_specification.py` vert (inclus dans les 548).

Serveur uvicorn réel lancé sur `127.0.0.1:8000` avec une base temporaire (`ATELIER_DB_PATH=/tmp/recette08.db`) pour les essais de bout en bout en HTTP réel (le proxy du conteneur interceptant les URL en IP littérale, les appels locaux passent par `curl --noproxy '*'`).

CI lue par l'API GitHub : PR n° 9, tête `16443ebe0d4566455e06ca3ad7739cbb198e6c94` ; check-run « Tests Python 3.12 » `completed`/`success` (workflow run `516163`). Le contenu de l'artefact `junit` n'est pas téléchargeable depuis ce conteneur (N7) ; `.github/workflows/ci.yml` non modifié (`pytest --junitxml=junit.xml` + `actions/upload-artifact` `name: junit`, `if-no-files-found: error`).

## Critères d'acceptation

| Critère | Atteint | Preuve (rejouée par la recette) |
| --- | --- | --- |
| 1 | oui | Tests rejoués : `test_member_sees_only_own_bookings` (membre1 ne voit que sa réservation, clés exactement `{id, start, end, status, note, resources, created_at, cancelled_at}`, pas de `user` ; la note de l'autre membre absente du corps), `test_admin_sees_all_bookings_with_user` (`user` = `{id, display_name}` pour chaque élément, `cancelled_by` présent), `test_empty_list`. En live : membre1 liste → ses seules réservations sans `user` ; admin liste → toutes avec `user` et `cancelled_by`. |
| 2 | oui | Tests rejoués : `test_filters_restrict_the_list`, `test_period_bounds_are_half_open`, `test_period_of_31_days_is_accepted`, `test_invalid_filters_return_400` (15 cas). En live : `resource_id`, `status`, `start`/`end` combinés restreignent ; 31 jours exactement → `200`, 31 jours + 1 min → `400 period_too_long` ; `status=inconnu`/`CONFIRMEE`/vide → `400` ; `resource_id=abc`/`1.5`/`0`/`-3` → `400` ; `start` seul ou `end` seul → `400` ; date illisible → `400 invalid_datetime` ; `end` avant `start` → `400 invalid_interval` ; `page=0`/`abc`/2^63 → `400` ; paramètre inconnu (y compris `user_id`) → `400` ; tentative d'injection `' OR 1=1--` → `400 int_parsing` ; décalage `+01:00` accepté (200) ; doublon `status=confirmee&status=annulee` → dernière valeur retenue. |
| 3 | oui | Test rejoué : `test_pagination_by_100` (101 réservations : page 1 = 100 éléments, `total` 101, page 2 = 1 élément, page 3 vide). En live : 104 réservations insérées en base pour membre1 → page 1 = 100, page 2 = 4, `page_size` 100 ; tri vérifié (début croissant puis id : `(1, 2031-03-10…), (2, 2031-03-11…), (4, 2031-03-12…), (5, 2031-05-01T10:00+02:00)…`). Page maximale valide (2^63//100) → `200` avec `items` vide. |
| 4 | oui | Test rejoué : `test_admin_lists_bookings_of_archived_resource`. En live : réservation de membre1 sur la ressource 3, archivage par l'admin (`POST /api/v1/resources/3/archive`), puis `GET /api/v1/bookings?resource_id=3` en admin → la réservation avec `user` ; nouvelle réservation sur la ressource archivée → `409 resource_archived`. |
| 5 | oui | Tests rejoués : `test_author_cancels_before_start`, `test_author_can_cancel_just_before_start` (29 min 59 s avant → 200), `test_author_cannot_cancel_once_started` (30/45/60 min après → `409 booking_started`, statut inchangé en base), `test_second_cancel_returns_booking_not_confirmed`. En live : annulation par l'auteur → `200` `status=annulee` avec `cancelled_at`, deuxième appel → `409 booking_not_confirmed`. Essai à l'horloge injectée (script hors dépôt) : 1 s avant le début → `200` ; **à l'instant exact du début → `409 booking_started`** (N6) ; après la fin → `409 booking_started`. |
| 6 | oui, selon l'interprétation documentée (réserve, voir N2/N4) | Tests rejoués : `test_member_cannot_cancel_other_member_booking` (membre2 → `404 booking_not_found`, note d'autrui absente du corps, même réponse pour une réservation d'autrui annulée), `test_unknown_booking_returns_404` (`999`, `0`, `-1`, 2^63), `test_non_integer_booking_id_returns_400`, `test_member_filter_never_reveals_other_bookings`. En live : membre2 annule la réservation 1 de membre1 → `404 booking_not_found` ; membre2 filtre `resource_id=1` → ne voit que sa propre réservation, la note de membre1 absente du corps ; `resource_id=999` ou 2^63 au filtre → `404 resource_not_found` (et non `booking_not_found`). |
| 7 | oui | Test rejoué : `test_admin_cancels_any_booking_even_started_or_ended` (0 min, 45 min, 2 h après le début ; `cancelled_at`/`cancelled_by` contrôlés en base), `test_admin_cannot_cancel_already_cancelled` (`409 booking_not_confirmed`), `test_admin_unknown_booking_returns_404`. En live : admin annule la réservation 2 de membre1 → `200`, `cancelled_by = {id: 3, display_name: "Alex Démo (administration)"}` ; à l'horloge injectée, admin à l'instant exact du début et après la fin → `200`. |
| 8 | oui | Test rejoué : `test_cancel_keeps_rows_and_frees_slot` (comptes `booking`/`booking_resource` inchangés après annulation, liaisons toujours présentes, nouvelle réservation sur le créneau → `201`). En live : comptes `(1,1)` avant et après l'annulation, ligne `booking` toujours présente (`annulee`, `cancelled_at`, `cancelled_by` renseignés), recréation sur le créneau libéré par membre2 → `201`. `grep 'DELETE FROM' app/` : aucun `DELETE` sur `booking`, `booking_resource`, `user` ou `resource` (seules les sessions sont supprimées, dans `app/auth.py`). |
| 9 | oui | Tests rejoués : `test_cancel_requires_session`, `test_cancel_requires_csrf_token` (absent/vide/faux → `403 csrf_invalid`, réservation inchangée), `test_list_does_not_require_csrf_token`, `test_api_doc_describes_both_routes`. En live : `GET` et `POST .../cancel` sans session → `401 not_authenticated` ; cancel sans jeton ou avec faux jeton → `403 csrf_invalid`, base inchangée. `docs/API.md` lit : sections `GET /api/v1/bookings` et `POST /api/v1/bookings/{id}/cancel` avec paramètres, exemples de réponse et tableaux des codes (`invalid_request`, `invalid_datetime`, `invalid_interval`, `period_too_long`, `not_authenticated`, `csrf_invalid`, `resource_not_found`, `booking_not_found`, `booking_not_confirmed`, `booking_started`). |
| 10 | oui | `python -m pytest -q` rejoué : **548 passed** ; `tests/test_specification.py` vert ; check-run GitHub du commit tête de la PR n° 9 (`16443eb…`) : « Tests Python 3.12 » `completed`/`success` ; contenu de l'artefact `junit` non consultable depuis le conteneur (N7), sa publication est imposée par `.github/workflows/ci.yml` (`if-no-files-found: error`) ; rapport de développement `rapports/08-api-consultation-et-annulation.md` présent sur la branche. |

## Contrôle des deux fichiers de tests autorisés (`tests/test_bookings_create.py`, `tests/test_extension_points.py`)

Diff `origin/main...HEAD` lu ligne à ligne, conforme à la décision du 24/12/2026 (option A) :

- `tests/test_bookings_create.py` : 41 fonctions de test avant et après, 81 cas collectés avant et après (avec `test_extension_points.py`) ; seuls deux assertions changent : `test_get_is_not_served_by_this_session` attend désormais `200` pour un membre connecté (au lieu de `405`), `test_route_is_registered_by_register` attend `401` sans session pour `GET` (au lieu de `405`). Noms conservés, docstrings explicatives ajoutées, tous les autres contrôles inchangés. Les deux tests rejoués un par un : verts.
- `tests/test_extension_points.py` : 6 fonctions avant et après ; le cas `bookings` de `test_default_register_adds_no_route` attend désormais `401` (et non `405`) sur `GET /api/v1/bookings` sans session ; le `404` sur une route inconnue et sur `/` sont conservés (ils ne portent que sur `bookings.register`, pas sur l'application, et n'interdisent rien aux sessions 09 à 11). Cas rejoué : vert.
- Aucun test supprimé, ignoré, renommé pour disparaître ou affaibli dans ces deux fichiers ; `comm -23` des cas collectés main → branche vide.

## Essais hors checklist (recette)

| Essai | Résultat | Risque éprouvé |
| --- | --- | --- |
| Nom `test_get_is_not_served_by_this_session` conservé alors que le test attend désormais `200` | le test passe ; le nom ne décrit plus l'attente, la docstring l'explique (imposé par la décision du porteur) | N1 |
| `GET /api/v1/bookings?resource_id=999` (et 2^63) en membre | `404 resource_not_found`, et non `booking_not_found` (cohérent avec `GET /availability` et le § 7 de la spécification : 404 = « ressource ou réservation inconnue ») | N2 |
| Champs de la réponse au-delà de ceux exigés par le critère 1 | `created_at` et `cancelled_at` pour tous, `cancelled_by` en plus pour l'admin ; le test membre affirme l'ensemble exact des clés, donc `user`/`cancelled_by` jamais visibles d'un membre (vérifié aussi en live) | N3 |
| Filtre sans identifiant de réservation : membre filtrant (`resource_id`, `status`, période) | liste vide, jamais de réservation d'autrui ; note d'autrui absente du corps (vérifié en live avec une note « note de Camille » sur la réservation d'autrui) | N4 |
| Membre filtrant une ressource archivée (`resource_id=3` après archivage) | voit ses propres réservations sur cette ressource ; la spécification ne l'interdit pas (AC-10 ne vise que l'admin, qui voit aussi) | N5 |
| Instant exact du début, horloge injectée | membre → `409 booking_started` (la réservation est considérée comme commencée), 1 s avant → `200` ; admin au même instant → `200` | N6 |
| Artefact `junit` de la CI | non consultable depuis le conteneur (domaines des journaux/artefacts non joignables) ; CI verte lue par l'API des check-runs (`completed`/`success` sur `16443eb`) | N7 |
| Annulations concurrentes de la même réservation (2 fils, live) | exactement `1×200 + 1×409 booking_not_confirmed` ; base cohérente (`annulee`, `cancelled_by` renseigné une fois) | — |
| Annulations concurrentes de réservations distinctes (membre + admin, live) | `2×200`, `cancelled_by` correct pour chacun | — |
| Créations concurrentes sur le même créneau (2 membres, live) | `1×201 + 1×409 booking_conflict` ; exactement 1 réservation `confirmee` sur le créneau en base | — |
| Verrou d'écriture externe (`BEGIN IMMEDIATE` tenu 6 s) pendant un cancel | `500 internal_error` à corps propre (message générique + `correlation_id`, aucun détail interne) ; après libération, la réservation est inchangée (`confirmee`, `cancelled_at` NULL) : aucune écriture partielle, aucune corruption | — |
| Identifiants de cancel atypiques (live) | `abc`/`1.5` → `400 invalid_request` ; `0`, `-1`, 2^63, 2^63+1 → `404 booking_not_found` ; `GET` sur la route cancel → `405 method_not_allowed` ; `GET /api/v1/bookings/3` → `404` ; corps JSON parasite sur cancel → ignoré (la route n'attend pas de corps), `404` si réservation d'autrui | — |
| Paramètre de requête très long (8000 caractères) | `400 invalid_request` (paramètre inconnu), pas de débordement | — |
| Note de 501 caractères → `400` ; note de 500 caractères avec accents et emoji → `201`, renvoyée telle quelle en JSON | conforme | — |
| Journal du serveur live après 200/400/404/409/500 avec une note secrète | aucune occurrence de la note, ni des mots de passe, ni des cookies de session dans le log | — |
| Insertion directe en base de créneaux en double sur une même ressource | refusée par le déclencheur `booking_overlap` (`sqlite3.IntegrityError`) : le dernier rempart tient hors API | — |

## Non vérifié / hypothèses

- Contenu de l'artefact `junit` publié par la CI (N7) : non téléchargeable depuis l'environnement de la passe ; vérifiés à la place : conclusion `success` du check-run du commit tête via l'API GitHub, présence imposée par `.github/workflows/ci.yml` (`name: junit`, `if-no-files-found: error`), et le compte local de 548 tests passés.
- Interprétation du critère 6 « au filtre » (N2/N4) : il n'existe pas de filtre par réservation ; un `resource_id` inexistant renvoie `404 resource_not_found` (et non `booking_not_found`), comme pour `GET /availability`. Le porteur est invité à confirmer cette lecture si le critère 6 visait autre chose.

## Problèmes rencontrés

Cinq réserves, toutes **mineures** (aucun défaut bloquant ni majeur) :

1. (N1) Le nom `test_get_is_not_served_by_this_session` ne décrit plus son attente (`200` pour un membre connecté) ; conservé sur consigne de la décision du 24/12/2026, la docstring compense.
2. (N2/N4) Au filtre, un `resource_id` inexistant renvoie `404 resource_not_found` et non `booking_not_found` ; un membre qui filtre ne voit jamais les réservations d'autrui (liste vide). Lecture retenue, documentée par le développeur et cohérente avec le § 7 de la spécification.
3. (N3) Les réponses comportent `created_at`, `cancelled_at` (tous) et `cancelled_by` (admin seulement) en plus des champs exigés par le critère 1 ; rien n'y contrevient, et `user`/`cancelled_by` restent réservés à l'admin (ensemble de clés exact vérifié).
4. (N5) Un membre peut filtrer par une ressource archivée pour retrouver ses propres réservations ; la spécification ne le tranche pas (AC-10 ne vise que l'administrateur).
5. (N6) À l'instant exact du début, la réservation est considérée comme commencée (`409 booking_started` pour le membre), cohérent avec RG-07 « tant qu'elle n'a pas commencé ».

Aucun défaut bloquant. Aucun test supprimé, ignoré, renommé ou affaibli (496 → 548 cas, diff des cas collectés vide ; 81 = 81 cas dans les deux fichiers autorisés).

## Prochaine étape

Sessions 09 à 11 (interfaces membre et administration), puis recette de bout en bout (session 11).
