# Rapport de recette — Session 07 : API de création atomique d'une réservation multi-ressources

## État à la fin de la passe

**Verdict : VALIDÉE AVEC RÉSERVES** (passe n° 3, branche `session/07-api-de-creation-atomique-d-une-reservati`, tête `ce2b2ad`, PR n° 8). Une réserve mineure (risque N2, voir « Problèmes rencontrés ») ; aucun critère bloquant en échec, aucun défaut bloquant.

Recette menée depuis un environnement propre : `python -m venv .venv`, `python -m pip install -r requirements-dev.txt` (versions vérifiées à la source par `pip list` : Python 3.12.16, FastAPI 0.168.4, pydantic 2.14.4, pytest 8.4.2, httpx 0.29.0), puis `python -m pytest -q` rejoué par mes soins : **496 tests passés** en 39,6 s. Collecte comparée : 496 cas sur la branche contre 398 sur `origin/main` (+98) ; `comm -23` entre les deux listes de cas collectés est **vide** : aucun cas de test existant supprimé, renommé ou retiré (RG-08). `tests/test_specification.py` : 3 tests passés. `tests/test_extension_points.py` : 9 cas passés, dont les deux cas `web` et `bookings` de `test_default_register_adds_no_route`.

Serveur uvicorn réel lancé sur `127.0.0.1` (ports 8123/8124/8125) avec des bases temporaires (`ATELIER_DB_PATH=/tmp/recette07/…`) pour les essais de bout en bout en HTTP réel (le proxy du conteneur interceptant les URL en IP littérale, les appels locaux passent par `curl --noproxy '*'` vers `localhost`, ou `urllib` avec `ProxyHandler({})`).

CI lue par l'API GitHub : PR n° 8, tête `ce2b2ad9956f1c53784b8732a0c257eb431149bd` ; check-run « Tests Python 3.12 » `completed`/`success` (workflow run `51608417569`, 2026-12-24T14:50Z) ; artefact **`junit` présent** dans les métadonnées du run (nom `junit`, 7 227 octets). `.github/workflows/ci.yml` non modifié (`pytest --junitxml=junit.xml` + `actions/upload-artifact` `name: junit`).

## Critères d'acceptation

| Critère | Atteint | Preuve (rejouée par la recette) |
| --- | --- | --- |
| 1 | oui | Tests rejoués un par un : `test_single_resource_booking_is_created` (réponse complète : `id`, `start`/`end` en `+01:00`, `status=confirmee`, `note` rognée, `resources`, `created_at` ; ligne en base avec UTC `2030-01-20T09:00:00Z`, comptes `(1,1)`), `test_multi_resource_booking_creates_one_booking_and_all_links` (comptes `(1,3)`), `test_ten_resources_are_accepted` (`(1,10)`), `test_note_of_exactly_500_characters_is_accepted`. En live : `POST /api/v1/bookings` membre1 `[1,4]` 2030-06-03T10:00→10:30 → `201`, 2 ressources dans la réponse, base : 1 `booking`, 2 `booking_resource`. |
| 2 | oui | `test_slot_rules_apply` : 10 cas paramétrés rejoués, couvrant `invalid_interval` (×2), `invalid_duration`, `slot_not_aligned` (×2), `outside_opening_hours` (×2), `slot_in_past`, plus `invalid_datetime` (×2). En live : 10:00→11:00 → `400 invalid_duration`. |
| 3 | oui | 29 tests rejoués (`test_invalid_body_returns_400` ×10, `test_missing_field_returns_400` ×3, `test_malformed_json_returns_400` ×5, `test_unknown_resource_returns_404` ×5 dont `0`, `-3`, `2**63`, `2**70`, `test_archived_resource_returns_409_with_its_ids` avec `details == {"resource_ids": [2, 5]}`, `test_long_note_value_is_not_echoed`). En live : liste vide → `400 resource_ids_empty`, doublon → `400 resource_ids_duplicate`, note 501 → `400 note_too_long`, champ inconnu `user_id` → `400 extra_forbidden`, 11 ressources → `400 resource_ids_too_many`, id 999 / 0 / -3 / 2^63 → `404 resource_not_found` avec `details.resource_ids` triés. |
| 4 | oui | `test_conflict_returns_409_without_other_booking_details` rejoué (aucune clé `user`, aucun `booking_id`, ni note ni nom ni login de l'autre réservation dans le corps) et `test_conflict_lists_every_conflicting_resource`. En live : membre2 `[1]` sur le créneau pris par membre1 → `409 {"erreur":{"code":"booking_conflict","details":{"resource_ids":[1]}}}` — aucun nom, auteur ni note. |
| 5 | oui | `test_conflict_on_one_resource_adds_no_row` rejoué (comptes identiques avant/après un conflit sur 1 ressource parmi 4, ressources libres de la demande refusée restent réservables). En live : comptes `(1, 2)` inchangés après le conflit. |
| 6 | oui | `test_failure_after_first_link_leaves_no_new_row` rejoué : `monkeypatch` de `_insert_link` levant après la première liaison (vérifiée présente dans la transaction) → `500 internal_error` à corps `{code, message, correlation_id}`, comptes inchangés, base non verrouillée ensuite. |
| 7 | oui | `tests/test_bookings_concurrency.py` : 26 tests rejoués 4 fois de suite (3 en `-q`, 1 en `-v`), tous verts ; le cas principal est paramétré ×20 avec `threading.Barrier` et deux connexions distinctes vérifiées. En live : course à 8 fils sur même ressource/créneau → exactement `1×201 + 7×409`, comptes cohérents ; course à 4 fils multi-ressources chevauchantes → exactement une des demandes partageant la ressource réussit. Contre-épreuve rejouée par mes soins : avec `BEGIN` différé à la place de `BEGIN IMMEDIATE`, la même course donne `[201, 500]` (`database is locked`) — le test détecte bien l'absence de verrou immédiat. |
| 8 | oui | Code lu : `_create` fait tout (SELECT ressources, état, chevauchements, INSERT booking + liaisons) dans `with transaction(connection)` qui exécute `BEGIN IMMEDIATE` (`app/db/__init__.py`). Tests rejoués : `test_check_and_write_happen_in_one_begin_immediate_transaction` (trace SQL : un seul `BEGIN IMMEDIATE`, toutes lectures/écritures avant `COMMIT`), `test_conflict_rolls_back_the_transaction` (ROLLBACK, pas de COMMIT), `test_trigger_integrity_error_becomes_409` (contrôle applicatif neutralisé → déclencheur `booking_overlap` → `409 booking_conflict`, pas de `500`), `test_other_integrity_error_is_not_masked_as_conflict`. |
| 9 | oui | Tests rejoués : `test_without_session_returns_401`, `test_without_valid_csrf_token_returns_403[absent/vide/faux]`, `test_csrf_is_checked_before_body_validation`, `test_admin_books_for_himself_with_the_same_route`, `test_note_never_appears_in_logs` (`caplog` DEBUG y compris après un `500` provoqué). En live : sans session → `401 not_authenticated`, session sans jeton → `403 csrf_invalid`. Journal du serveur uvicorn réel après 201/409/400/500 avec une note secrète : `grep` de la note dans le log → **aucune occurrence**. |
| 10 | oui | `python -m pytest -q` rejoué : 496 passed ; `tests/test_specification.py` : 3 passed ; check-run GitHub du commit tête de la PR n° 8 (`ce2b2ad9…`) : « Tests Python 3.12 » `completed`/`success` ; artefact `junit` listé dans les métadonnées du run (7 227 octets) ; `.github/workflows/ci.yml` inchangé ; rapport de développement `rapports/07-api-creation-de-reservation.md` présent sur la branche. |

## Contrôle du fichier de test autorisé (`tests/test_extension_points.py`)

Diff `origin/main...HEAD` lu ligne à ligne, conforme à la décision du porteur (option A) :

- `test_default_register_adds_no_route` **garde son nom et ses deux cas** (`web`, `bookings`) ; aucun test supprimé, ignoré, renommé ou affaibli ;
- le cas `bookings` exige désormais que `bookings.register` ajoute **exactement un** élément (routes existantes conservées dans l'ordre) et que `POST /api/v1/bookings` soit servie (`401` sans session, `405` en GET, `404` ailleurs) — vérifié par requêtes réelles, ce qui est justifié : FastAPI 0.168.4 (version installée localement, vérifiée) ajoute bien un objet sans attribut `path` après `include_router` (risque N3) ;
- le cas `web` est inchangé dans son contrôle (routes de l'interface, rien sous `/api/v1`) ; les 9 cas du fichier passent.

## Essais hors checklist (recette)

| Essai | Résultat | Risque éprouvé |
| --- | --- | --- |
| Réservation live avec note `<script>alert(1)</script> éàü "x" — 🎉` + espaces en bordure | `201`, note stockée et renvoyée telle quelle après rognage, en JSON (texte brut, jamais interprété comme HTML) | N1 |
| Note composée d'espaces → `null` ; `created_at` en heure de Paris (`+01:00` en décembre, `+02:00` en juin, vérifié en live et en test) | conforme, documenté dans `docs/API.md` | N1 |
| Identifiants `0`, `-3`, `2**63` → `404 resource_not_found` avec `details.resource_ids` | conforme | N1 |
| Note de 100 000 caractères → `400 note_too_long`, la valeur n'est pas renvoyée dans la réponse | conforme | N1 |
| `Content-Type: text/plain` → `400 invalid_request` ; heure sautée `2030-03-31T02:30` → `400 invalid_datetime` | conforme | — |
| Créneaux adjacents `[10:00,10:30)` puis `[10:30,11:00)` sur la même ressource → `201` (intervalle semi-ouvert) | conforme (RG-03) | — |
| Course à 8 fils, même ressource et même créneau (serveur live) | `1×201 + 7×409`, base cohérente | N2 |
| Course à 4 fils, demandes `[5,6]`/`[6,1]`/`[6,2]`/`[3,4]` même créneau | exactement une des trois partageant la ressource 6 réussit (`201`), `[3,4]` réussit (`201`), les deux autres `409` ; 0 chevauchement confirmé en base, 0 réservation sans liaison, 0 liaison orpheline | N2 |
| `kill -9` du serveur au milieu d'une rafale de 20 réservations concurrentes | `PRAGMA integrity_check=ok`, `foreign_key_check` vide, aucune réservation partielle | — |
| `kill -9` du serveur au milieu d'une file de 40 demandes concurrentes sur le **même** créneau (sérialisées sur le verrou) | réponses reçues avant le kill : `1×201 + 1×409` ; base : exactement 1 `booking` `confirmee` avec ses 3 liaisons, intégrité OK, aucun chevauchement | — |
| Verrou d'écriture externe (`BEGIN IMMEDIATE` non commitée) tenu 7 s pendant un `POST` | `500 internal_error` propre (message générique + `correlation_id`) après exactement 5,0 s — et non `409` ; **aucune donnée écrite** (comptes inchangés, intégrité OK). Le mode de défaillance de N2 existe donc, mais il exige un verrou tenu plus de 5 s : dans toutes les courses à 2, 4, 8 et 40 fils, la transaction gagnante dure quelques millisecondes et le perdant reçoit toujours `409` | N2 |
| Contre-épreuve du test de concurrence : `BEGIN` différé à la place de `BEGIN IMMEDIATE` | la course à 2 fils donne `[201, 500]` au lieu de `[201, 409]` : le test est bien sensible à l'absence de verrou immédiat | N2 |
| Cas `bookings` de `test_default_register_adds_no_route` | vérifié par requêtes (`401`/`405`/`404`) et par « un seul élément ajouté » ; FastAPI 0.168.4 confirmée en local | N3 |
| Artefact `junit` de la CI | présent dans les métadonnées du run green (nom `junit`, 7 227 octets) ; **contenu non téléchargeable** depuis ce conteneur (domaine des artefacts non joignable) | N4 |
| Note secrète dans le journal du serveur live (uvicorn) après succès, conflit, `400` et `500` | aucune occurrence dans le log | N1 |

## Non vérifié / hypothèses

- Contenu de l'artefact `junit` publié par la CI (N4) : non téléchargeable depuis l'environnement de la passe ; seule sa présence (nom et taille) a été lue via les métadonnées de l'API GitHub, la conclusion `success` du check-run, et le compte de tests local (496) ont été vérifiés.
- Comportement de la course concurrente sur une machine de CI « très lente » (N2) : non simulable à volonté ; le mécanisme de dépassement du délai de 5 s a été provoqué volontairement (résultat ci-dessus), jamais observé dans les courses réelles (2/4/8/40 fils, 4 exécutions de la suite + CI, toutes `[201, 409]`).
- Hypothèses documentées dans `docs/API.md` et vérifiées en live/tests : note rognée et vide → `null` ; identifiant `≤ 0` ou hors entiers SQLite → `404` ; `details.resource_ids` aussi sur `404` ; `resources` triées par type, nom, identifiant ; `created_at` en heure de Paris.

## Problèmes rencontrés

Un seul, **mineur** (réserve, non bloquant) : sous un verrou d'écriture tenu plus de 5 secondes (délai `BUSY_TIMEOUT_SECONDS`), un `POST /api/v1/bookings` en attente renvoie un `500 internal_error` conforme au contrat d'erreur (message générique + `correlation_id`, rien d'autre) au lieu d'un `409` — aucune donnée n'est écrite et la base reste intègre. Ce mode n'est pas atteignable par deux demandes concurrentes normales (le gagnant valide en quelques millisecondes) ; il n'a été observé que provoqué volontairement. À rapprocher de N2.

Aucun défaut bloquant ni majeur. Aucun test supprimé, ignoré, renommé ou affaibli nulle part (collect 398 → 496 cas, diff des cas collectés vide).

## Prochaine étape

Session 08 (consultation et annulation) ; le cas `bookings` de `test_default_register_adds_no_route` devra alors être adapté à nouveau (une route de plus ajoutée par un autre routeur dans `register`), comme le signale le développeur (N3).
