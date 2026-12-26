# Rapport de recette — Session 12 : Refus des textes invalides reçus par l'API

Passe n° 2 (recette). Je n'ai ni développé ni corrigé cette session ; je ne pousse que ce rapport. Branche examinée : `session/12-refus-des-textes-invalides-recus-par-l-a`, tête `757b5a9` (commit `5d59d4506e404adc15496dab81f6369220b799e9` + 4 commits). Pull request : #15 (`[S-12] Refus des textes invalides reçus par l'API`).

## État à la fin de la session

**Verdict : VALIDÉE AVEC RÉSERVES.** Les 10 critères d'acceptation sont atteints, la suite complète passe (874 tests réussis en local, CI GitHub verte), aucun défaut bloquant. Une réserve mineure : le risque N1 déclaré par le développeur est confirmé comme latent (voir « Défauts »).

Environnement rejoué depuis zéro dans le conteneur : `python -m venv .venv`, `python -m pip install -r requirements-dev.txt` (Python 3.12.16, FastAPI 0.168.5, Starlette 1.11.2, pydantic 2.14.4, pytest 8.4.2, httpx 0.29.0 — versions identiques à celles déclarées dans le rapport de développement). `python -m pytest -q` : **874 passed, 0 failed** (46 s). `tests/test_specification.py` : 3 passed. `tests/test_text_rules.py` : 204 passed.

## Ce qui a été vérifié (checklist de `sessions/12-refus-des-textes-invalides.recette.md`)

1. **Reproduction sur `main`** : `git worktree add /tmp/r12-main origin/main`, copie de `tests/test_text_rules.py` → erreur de collection (`app.text_rules` absent sur `main`, attendu). Les deux tests de reproduction copiés à l'identique hors import du nouveau module échouent sur `main` : retour 1 → `assert 201 == 400` (la note `a\u0000b` est stockée, réponse 201) ; retour 7 → `assert 500 == 400` (`{"erreur":{"code":"internal_error",…}}`, `UnicodeEncodeError` sur le surrogat dans `_find_user`). Sur la branche, les mêmes tests passent.
2. **Retour 1** : `python -m pytest -q tests/test_text_rules.py -k 'nul or note' -v` → 9 passed (`400 invalid_text`, `details` = `body.note`, compte de lignes `booking` inchangé, puis la même demande sans NUL aboutit à 201).
3. **Retour 7 en live** : serveur `python -m uvicorn app.main:app --host 127.0.0.1 --port 8766` (base temporaire), puis exactement le geste de la checklist : `curl -s -i --noproxy '*' -X POST -H 'Content-Type: application/json' --data '{"login":"\ud800","password":"x"}' http://127.0.0.1:8766/api/v1/auth/login` → `HTTP/1.1 400`, `{"erreur":{"code":"invalid_text","message":"Texte invalide : …","details":[{"location":"body.login","type":"invalid_text"}]}}`. (`curl` passe par le mandataire de sortie sans `--noproxy '*'` ; `http.client` a aussi été utilisé pour 25 vérifications en live, voir « Essais hors checklist ».) Le corps est identique pour un compte existant et un compte inconnu (test + live), aucun cookie de session, aucune ligne `user_session`.
4. **Champs texte des trois routes** : `python -m pytest -q tests/test_text_rules.py -v` → 204 passed, dont les cas paramétrés 2×5 (login), 4×5 (ressource), 3×5 (réservation) et `test_no_internal_error_on_any_invalid_text` (`raise_server_exceptions=False` : aucun 500).
5. **Paramètres et chemins** : `python -m pytest -q tests/test_text_rules.py -k 'query or path'` → 35 passed (6 adresses × `%00`/`%FF`/`%ED%A0%80` × membre et administrateur, segments `%FF`/`%00`/`%ED%A0%80` sur `/resources/{id}/archive` et `/bookings/{id}/cancel`).
6. **Aucun nettoyage silencieux** : `app/text_rules.py` relu en entier — aucune fonction ne remplace ni ne retire de caractère ; `test_valid_texts_are_read_back_as_sent`, `test_refused_texts_add_no_row`, `test_strippable_control_character_at_edge_is_refused` passent. En live, la base utilisée par le serveur de test ne contient qu'une seule réservation (la note valide), enregistrée verbatim (`'ligne1\nligne2\r\ttab'` en SQL, vrais caractères de ligne) ; les demandes refusées n'y ont laissé aucune ligne.
7. **Accents et non latin** : `python -m pytest -q tests/ -k 'velo or accent or unicode or non_latin or read_back'` → 5 passed ; en live, `Atelier vélo`, `Salle 東`, `Imprimante 3D 🖨` → 201 et relus à l'identique par `GET /api/v1/resources`.
8. **Documentation et tests existants** : `grep -c invalid_text docs/API.md` → 17 (section « Textes invalides (`invalid_text`) » : caractères refusés, champs et emplacements, exemple, ordre des contrôles ; lignes `invalid_text` dans les tableaux des routes). `git diff origin/main...HEAD -- tests/test_auth.py tests/test_resources.py tests/test_bookings_create.py tests/test_errors.py` : la seule assertion modifiée est dans `test_login_rejects_non_json_or_malformed_body`, où `invalid_request` devient un paramètre `code` (`invalid_text` pour le seul corps `\xff\xfe`, `invalid_request` pour les 11 autres) ; **aucune assertion retirée**, les trois fichiers restent verts.
9. **CI** : check-runs du commit `757b5a9` via l'API GitHub → 1 check-run, `Tests Python 3.12`, `status=completed`, `conclusion=success` (2026-12-26T10:20:39Z → 10:21:29Z). Rapport de développement `rapports/12-refus-des-textes-invalides.md` poussé (commit `757b5a9`).

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | `test_retour_1_note_with_nul_is_refused` vert sur la branche, échoue sur `main` (`201` constaté) ; live : `POST /bookings` note `a\u0000b` → 400 `invalid_text`, base inchangée |
| 2 | oui | `test_retour_7_login_with_lone_surrogate_is_refused` + `test_login_is_checked_before_account_lookup` verts ; live curl (checklist n° 3) → 400 `invalid_text` `body.login`, corps identique compte connu/inconnu, pas de cookie, aucune ligne `user_session` ; échoue sur `main` (`500`) |
| 3 | oui | `test_login_fields_refuse_invalid_text`, `test_resource_fields_refuse_invalid_text`, `test_booking_fields_refuse_invalid_text` (champs × U+0000/U+001B/U+007F/U+0085/U+D800) : 400 `invalid_text`, message français ; `test_no_internal_error_on_any_invalid_text` : aucun 500 |
| 4 | oui | `test_line_characters_accepted_in_note/…_in_description` (201, relu à l'identique par la réponse et par `GET`, vérifié aussi en live) ; `test_line_characters_refused_in_other_fields` (login, password, type, name, usage_info, start, end) ; live : saut de ligne dans `name` → 400 |
| 5 | oui | `test_non_utf8_body_is_refused_on_login/…_on_resources/…_on_bookings` (corps `0xFF`) verts ; live sur les trois routes → 400 `invalid_text`, jamais 500 |
| 6 | oui | `test_invalid_query_parameter_is_refused` (18 cas) et `test_invalid_path_segment_is_refused` (3 valeurs × 2 routes) verts ; vérifié en live sur `/availability`, `/resources`, `/bookings`, `/resources/%FF/archive`, `/bookings/%ED%A0%80/cancel`, `/bookings/%00/cancel` → 400 `invalid_text` |
| 7 | oui | `test_valid_texts_are_read_back_as_sent`, `test_refused_texts_add_no_row`, `test_strippable_control_character_at_edge_is_refused` verts ; `app/text_rules.py` ne nettoie rien ; base live : aucune ligne pour les textes refusés, note valide stockée verbatim |
| 8 | oui | `test_accented_and_non_latin_names_are_accepted[Atelier vélo / Salle 東 / Imprimante 3D 🖨]` → 201, relus à l'identique (test + live) |
| 9 | oui | `grep -c invalid_text docs/API.md` = 17 ; diff des tests existants : aucune assertion retirée (seule la paramétrisation du code d'erreur dans `test_auth.py`, conforme au critère 5) ; `tests/test_auth.py`, `test_resources.py`, `test_bookings_create.py` verts |
| 10 | oui | `python -m pytest -q` : 874 passed ; `tests/test_specification.py` : 3 passed ; check-run GitHub `Tests Python 3.12` = success sur `757b5a9` ; rapport de développement poussé |

## Comparaison avec les sessions 13 à 19 (tests ajoutés vs périmètres futurs)

`git diff origin/main...HEAD` ne touche, côté tests, que `tests/test_text_rules.py` (nouveau, 204 tests) et `tests/test_auth.py` (paramétrisation d'un code d'erreur). Pour chaque test ajouté, j'ai confronté l'objectif et les critères de chaque session listée :

- **S13** (nom visible, possède `tests/test_text_rules.py`) : aucun test de la branche n'accepte en 201 un nom sans caractère visible ; `test_ordinary_texts_are_valid` porte sur la fonction `is_valid_text` (niveau fonction, fichier dans le périmètre de S13). Le critère 4 de S13 (description/`usage_info` en U+200B restent acceptés) est compatible avec la branche. Aucun défaut.
- **S14** (contrôle de la base, possède `tests/conftest.py`) : les tests de la branche n'utilisent que les fixtures habituels (`db_path`, `auth_app`, clients connectés, `DEMO_PASSWORDS`, `login_client`) sur base temporaire neuve ; aucun ne dépend du démarrage sur une base étrangère. Aucun défaut.
- **S15** (journal d'erreur, possède `tests/test_errors.py`) : aucun test de la branche n'assert le contenu du journal interne ; `test_no_internal_error_on_any_invalid_text` assert seulement l'absence de 500. Aucun défaut.
- **S16** (créneaux passés, ne possède PAS `tests/test_text_rules.py`) : vérifié par grep et lecture complète — aucun test de la branche n'appelle `/availability` avec une date passée (toutes les dates sont 2030-01-20, après `FIXED_NOW` 2030-01-15), aucun n'assert le champ `now` ni les clés exactes `id/name/type/busy` d'une réponse 200 de disponibilité ; les appels à `/availability` de la branche ne le sont qu'avec un paramètre invalide (400 avant la route). Aucun test ne fige « GET renvoie 405 » ni une liste exacte de routes. Aucun défaut.
- **S17** (résultat inconnu, fichiers statiques + `test_booking_retry.py`) : `test_retour_1_note_with_nul_is_refused` assert que la demande refusée puis rejouée sans NUL aboutit à 201 — compatible avec le 201 puis 409 de S17 (la première demande de S17 est valide). Aucun défaut.
- **S18** (multi-creneaux, ne possède PAS `tests/test_text_rules.py`) : vérifié par grep — aucun test de la branche n'assert `invalid_duration` ni le refus d'une réservation de plus de 30 minutes (toutes les réservations de test sont 10:00–10:30). Aucun défaut.
- **S19** (traçabilité, possède `tests/test_acceptance.py`) : la branche ne modifie pas `test_acceptance.py` ; les fonctions citées pour R-01/R-07 (`tests/test_text_rules.py::test_retour_1_…`, `test_retour_7_…`) existent bien. Aucun défaut.

**Aucun défaut bloquant de périmètre trouvé.**

## Essais hors checklist

Risques déclarés éprouvés un par un, plus des essais libres (perte/corruption de données, entrées inattendues). Serveur réel `uvicorn` sur `127.0.0.1:8765/8766` avec base temporaire, client `http.client` (et `curl --noproxy '*'` pour le geste de la checklist).

| Essai | Résultat | Risque |
| --- | --- | --- |
| N1 : énumération des routes — les 11 routes `/api/v1` (health, auth×3, resources×3, availability, bookings×3) viennent toutes de routeurs `route_class=ProtectedRoute` ; démo en bac à sable : une route `/api/v1` ajoutée sans `ProtectedRoute` laisse passer `?x=%FF` (200) et ne contrôle pas le corps | Toutes les routes actuelles sont couvertes ; le mécanisme de refus dépend de la convention `ProtectedRoute` et échapperait à une future route déclarée sans | N1 (confirmé, latent — voir Défauts) |
| N2 : `GET /api/v1/inexistante/%FF` (membre connecté et anonyme) | 404 `not_found`, jamais 400/500 — conforme à la règle déclarée (routes existantes seules visées) | N2 |
| N3 : corps `\xff\xfe` en `text/plain` sur `POST /api/v1/bookings` | 400 `invalid_text` — le corps est contrôlé quel que soit le `Content-Type` | N3 |
| N4 : membre, `GET /api/v1/resources?include_archived=true%FF` | 400 `invalid_text` (pas 403) — la valeur illisible ne vaut pas `true` | N4 |
| N5 : `test_login_rejects_non_json_or_malformed_body[\xff\xfe…]` | vert avec `code=invalid_text` ; les 11 autres cas restent `invalid_request` ; aucune assertion retirée (diff) | N5 |
| N6 : `curl https://api.github.com/repos/henribesnard/atelier-partage-reservations/commits/757b5a9/check-runs` | 1 check-run `Tests Python 3.12`, `conclusion=success` ; journaux et artefact `junit` non joignables depuis le conteneur (domaine hors liste) | N6 |
| Ordre des contrôles en live : sans session, `?type=%FF` → 401 ; membre sur route admin avec corps invalide → 403 `forbidden` ; mauvais jeton CSRF → 403 `csrf_invalid` | conforme à l'ordre documenté 401 → 403 → 400 | — |
| Fuite de données : journal uvicorn après 25 requêtes (mots de passe, notes, `\ud800`, cookie) | aucune valeur saisie dans le journal (RG-10) ; la réponse 400 ne recopie pas la valeur reçue (`VALEUR-SECRETE-FICTIVE` absente du corps) | — |
| Perte de données : base live après toutes les demandes refusées | `booking` = 1 (seule la demande valide), note stockée verbatim ; `resource` = 9 démo + 3 créées ; aucune ligne pour les textes refusés | — |
| Note de 600 caractères avec NUL en dernière position | 400 `invalid_text` `body.note` (prioritaire sur la longueur), 0 ligne ajoutée, pas de 500 | — |
| Note de 600 caractères sans caractère de contrôle | 400 `invalid_request` (longueur), pas de 500 | — |
| `resource_ids: [1, "x\u0000"]` | 400 `invalid_text`, `details` = `body.resource_ids.1` | — |
| Clé JSON doublonnée (`note` avec NUL puis `note: "ok"`) | 201 avec `note: "ok"` : c'est le parseur JSON (dernier gagne) qui écarte la première clé, pas l'application qui nettoierait | — |
| Note vide ou faite d'espaces | 201, `note` enregistrée à `null` (rognage déjà en place, documenté) | — |
| Corps avec BOM UTF-8 | 400 `invalid_request` (JSON mal formé), pas de 500 | — |
| Segment `%2F` dans le chemin, paramètre sans `=` (`?%FF`), paramètre répété (`type=%FF&type=salle`), champ inconnu avec NUL à la connexion, `GET /api/v1/auth/me?q=%ED%A0%80`, `GET /api/v1/health?x=%FF`, `POST /resources/%31/archive` | 404 (atteint la route), 400 `query`, 400 `invalid_text`, 400 `body.extra`, 400 `invalid_text`, 400 `invalid_text`, 200 — jamais de 500 | — |
| Créneau déjà réservé + note avec NUL | 400 `invalid_text` (le contrôle du texte prime sur le conflit 409) | — |

## Défauts

| Titre | Étapes | Attendu | Obtenu | Gravité |
| --- | --- | --- | --- | --- |
| Le refus `invalid_text` de l'adresse et du corps non UTF-8 dépend de la convention `ProtectedRoute` (risque N1 confirmé) | Bac à sable : ajouter à l'app une route `/api/v1/…` via un `APIRouter` sans `route_class=ProtectedRoute`, puis `GET /api/v1/…?x=%FF` | 400 `invalid_text` pour toute route `/api/v1` | 200 : la requête passe ; le corps non UTF-8 n'est pas non plus contrôlé. Aucune des 11 routes actuelles n'est concernée (toutes `ProtectedRoute`), et aucune session 13–19 du plan n'ajoute de route `/api/v1` | mineur (réserve) |

Aucun défaut bloquant. Aucun critère bloquant en échec.

## Écarts par rapport au prompt de session

- Aucun. Le test existant adapté dans `tests/test_auth.py` (`\xff\xfe` → `invalid_text`) est exigé par le critère 5 et n'a retiré aucune assertion.
- La checklist n° 3 (`curl`) a été exécutée avec `--noproxy '*'` : sans cette option, `curl` vers `127.0.0.1` passe par le mandataire de sortie du conteneur (constaté aussi par le développeur) ; `http.client` a été utilisé pour les autres essais en live.

## Non vérifié / hypothèses

- Contenu de l'artefact `junit` et journaux des jobs CI : l'hôte des artefacts n'est pas joignable depuis le conteneur (hors pypi.org / files.pythonhosted.org / api.github.com) ; seul le check-run `Tests Python 3.12` = `success` est lisible via l'API des check-runs. Le nombre de tests compté par l'orchestrateur à partir de l'artefact n'a donc pas pu être recoupé ici (874 tests constatés en local).
- Hypothèses Q1/Q8 de `sessions/critique.yaml` : aucune décision plus récente dans `decisions/` ne les remplace (décisions lues).

## Problèmes rencontrés

- Aucun blocage. Le worktree de reproduction sur `main` a été nettoyé (`git worktree remove --force`).

## Prochaine étape

Fusion de la PR #15 par l'orchestrateur si le verdict est confirmé, puis session 13 (nom de ressource visible). La réserve N1 peut être levée en faisant prononcer le refus `invalid_text` par l'intergiciel lui-même (ou par un garde-fou de test qui énumère les routes `/api/v1` et exige `ProtectedRoute`), en « Suites proposées » de la PR.
