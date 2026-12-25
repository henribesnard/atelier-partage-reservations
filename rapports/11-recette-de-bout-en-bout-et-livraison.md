# Rapport — Session 11 : Tests de bout en bout, traçabilité et documentation de livraison

## État à la fin de la session

Terminée. Les quatre livrables de la session sont en place et la suite complète passe (670 tests, dont 13 nouveaux dans `tests/test_acceptance.py`). Aucun fichier sous `app/` n'a été modifié.

## Ce qui a été fait

- `tests/test_acceptance.py` (nouveau) : un test par critère AC-02 à AC-11, nommé `test_ac_02_…` à `test_ac_11_…`, qui enchaîne les rôles réels en se connectant avec les comptes de démonstration du README (`membre1`, `membre2`, `admin`) sur une base SQLite temporaire neuve, avec l'horloge injectée (`FIXED_NOW` = 2030-01-15T09:00Z, 10 h 00 à Paris). Trois tests de documentation complètent le fichier :
  - `test_api_doc_lists_every_api_v1_route_of_the_app` compare les routes réellement servies sous `/api/v1` par `app.main:app` (schéma OpenAPI) aux titres `###` de `docs/API.md` ;
  - `test_ci_publishes_junit_artifact_named_junit` vérifie que `.github/workflows/ci.yml` exécute `python -m pytest --junitxml=junit.xml` et publie l'artefact `junit` ;
  - `test_tracabilite_matrix_covers_every_ac_and_rg` vérifie que `docs/TRACABILITE.md` couvre AC-01 à AC-13 et RG-01 à RG-10, chacun avec au moins un fichier de test, et que la ligne AC-12 mentionne le jalon H01.
- `docs/TRACABILITE.md` (nouveau) : matrice AC-01…AC-13 et RG-01…RG-10 → fichiers de test (avec exemples de tests nommés) → session qui a livré ; AC-12 renvoie en plus à la recette manuelle du jalon H01 (spécification § 9).
- `README.md` : restructuré dans l'ordre exigé (installation, lancement, comptes et ressources de démonstration, parcours membre et administrateur, tests, limites de la v1) sans retirer d'information exacte ; le titre `## Interface` exigé par `tests/test_pages_connexion_disponibilite.py::test_readme_describes_interface` est conservé, avec `### Parcours membre` puis `### Parcours administrateur` en sous-sections.
- `docs/API.md` : la section « Routes » précise désormais que la liste est exhaustive et vérifiée par test ; lien vers `docs/TRACABILITE.md`.

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | `python -m pytest tests/test_acceptance.py -v` dans le clone neuf : 13 tests verts, dont `test_ac_02_demo_data_seeded_once_and_kept_across_restarts` … `test_ac_11_invalid_inputs_unknown_ids_and_states_give_documented_errors` (liste copiée ci-dessous) |
| 2 | oui | `docs/TRACABILITE.md` (chaque ligne AC/RG contient un fichier `tests/test_*` et une session) + `tests/test_acceptance.py::test_tracabilite_matrix_covers_every_ac_and_rg` vert ; la ligne AC-12 mentionne H01 |
| 3 | oui | Clone neuf `/tmp/clone-s11` de la branche poussée ; sorties recopiées ci-dessous : venv + `pip install -r requirements-dev.txt` OK, uvicorn lancé sur `127.0.0.1:8000`, `GET /api/v1/health` → `200 {"status":"ok"}`, `GET /` → `303 /connexion`, `python -m pytest` → `670 passed` |
| 4 | oui | `grep -n '^#' README.md` : `## Installation`, `## Lancement`, `## Comptes et ressources de démonstration`, `## Interface` (`### Parcours membre` puis `### Parcours administrateur`), `## Tests`, `## Limites de la v1` (127.0.0.1, créneau de 30 minutes, pas de gestion de comptes) |
| 5 | oui | `tests/test_acceptance.py::test_api_doc_lists_every_api_v1_route_of_the_app` compare les 11 routes `/api/v1` servies (openapi de `app.main:app`) aux 11 titres de route de `docs/API.md` : ensembles égaux |
| 6 | oui | `git diff 9e108e4..HEAD --stat -- app/` : aucun fichier (sortie vide) ; `git status` propre après commit |
| 7 | oui | `python -m pytest` → 670 passed localement ; `tests/test_specification.py` vert ; CI du commit poussé : voir « Vérification CI » ci-dessous (check-runs GitHub API) ; artefact `junit` publié par le workflow (vérifié par `test_ci_publishes_junit_artifact_named_junit` et par l'API GitHub des artefacts) ; ce rapport poussé |

### Sortie de `python -m pytest tests/test_acceptance.py -v` (clone neuf)

```
tests/test_acceptance.py::test_ac_02_demo_data_seeded_once_and_kept_across_restarts
tests/test_acceptance.py::test_ac_03_anonymous_cannot_read_bookings_nor_call_protected_routes
tests/test_acceptance.py::test_ac_04_availability_on_valid_period_without_revealing_reservants
tests/test_acceptance.py::test_ac_05_multi_resource_booking_creates_one_booking_with_all_links
tests/test_acceptance.py::test_ac_06_conflict_on_occupied_resource_leaves_no_partial_write
tests/test_acceptance.py::test_ac_07_concurrent_incompatible_requests_cannot_both_succeed
tests/test_acceptance.py::test_ac_08_member_sees_only_own_bookings_admin_filters_everything
tests/test_acceptance.py::test_ac_09_admin_actions_stay_refused_by_api_even_called_directly
tests/test_acceptance.py::test_ac_10_archived_resource_not_bookable_and_history_kept_for_admin
tests/test_acceptance.py::test_ac_11_invalid_inputs_unknown_ids_and_states_give_documented_errors
tests/test_acceptance.py::test_api_doc_lists_every_api_v1_route_of_the_app
tests/test_acceptance.py::test_ci_publishes_junit_artifact_named_junit
tests/test_acceptance.py::test_tracabilite_matrix_covers_every_ac_and_rg
======================== 13 passed, 1 warning in 2.27s =========================
```

### Sortie des commandes du § 1 depuis un clone neuf (`/tmp/clone-s11`, branche `session/11-tests-de-bout-en-bout-tracabilite-et-doc` à `3a89ba2`)

```bash
$ git clone /espace/depot /tmp/clone-s11 && cd /tmp/clone-s11
$ python -m venv .venv && . .venv/bin/activate
$ python --version
Python 3.12.16
$ python -m pip install -r requirements-dev.txt
[…]
Successfully installed annotated-doc-0.0.7 annotated-types-0.8.0 anyio-4.16.0 certifi-2026.11.20 click-8.5.1 fastapi-0.168.4 h11-0.16.0 httpcore-1.0.9 httptools-0.9.0 httpx-0.29.0 idna-3.22 iniconfig-2.3.1 opentelemetry-api-1.46.2 packaging-26.4 pluggy-1.7.0 pydantic-2.14.4 pydantic-core-2.50.5 pygments-2.21.1 pytest-8.4.2 python-dotenv-1.2.4 pyyaml-6.0.5 starlette-1.11.2 typing-extensions-4.16.0 typing-inspection-0.4.5 uvicorn-0.58.0 uvloop-0.24.0 watchfiles-1.3.0 websockets-17.4
$ python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
INFO:     Started server process [3948]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
$ curl -s http://127.0.0.1:8000/api/v1/health   # (avec --noproxy '*', voir « Problèmes rencontrés »)
{"status":"ok"}                                # HTTP 200
$ curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://127.0.0.1:8000/
303 http://127.0.0.1:8000/connexion
$ curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/connexion
200
$ python -m pytest
[…]
======================= 670 passed, 1 warning in 45.05s ========================
```

Aucune autre étape n'a été nécessaire : pas de clé, pas de service externe, pas de donnée réelle.

## Écarts par rapport au prompt de session

Aucun. Les quatre fichiers déclarés (`tests/test_acceptance.py`, `docs/TRACABILITE.md`, `README.md`, `docs/API.md`) sont les seuls modifiés, plus ce rapport. Le titre `## Interface` du README (exigé par un test de la session 06) est conservé : les parcours membre et administrateur y figurent en sous-sections ordonnées, ce qui satisfait le critère 4 sans affaiblir aucun test.

## Non vérifié / hypothèses

- Le téléchargement des journaux et de l'artefact `junit` de la CI est impossible depuis ce conteneur (domaine non joignable) : la présence de l'artefact est vérifiée par la lecture de `.github/workflows/ci.yml` (test `test_ci_publishes_junit_artifact_named_junit`), par l'état des check-runs lus via l'API GitHub (`/commits/<sha>/check-runs`) et, si l'API le permet, par la liste des artefacts de la run. Le contenu du XML JUnit lui-même n'a pas été téléchargé.
- AC-12 (clavier, 390 px) n'est pas vérifiable sans navigateur automatisé (hypothèse Q7 retenue) : les tests couvrent le HTML servi et la recette manuelle du jalon H01 reste le moyen de vérification prévu par la spécification § 9. Non re-vérifiée ici.
- Hypothèse : le « clone neuf » du critère 3 est un clone local de la branche de la session (commit poussé), pas un clone de `main`.

## Problèmes rencontrés

- Le `python3` en tête du PATH du conteneur (`/opt/vibe/bin/python3`) n'a pas les dépendances du projet ; les commandes du § 1 ont été exécutées dans le venv du clone (comme prévu), et la suite locale avec `/usr/local/bin/python3 -m pytest`.
- Le proxy de sortie du conteneur refuse les requêtes curl vers une adresse IP directe : le `curl` local a été fait avec `--noproxy '*'` (comme le fait déjà `tests/test_startup.py`).

## Prochaine étape

Recette de la session : `sessions/11-recette-de-bout-en-bout-et-livraison.recette.md` (vérifications 1 à 7, dont clone neuf, tests `test_ac_02` à `test_ac_11`, lecture de `docs/TRACABILITE.md`, README, liste des routes de l'API, `git diff --stat origin/main -- app/`, onglet Checks de la PR avec l'artefact `junit`).

## Vérification CI

Commit poussé : `9fe7732` (branche `session/11-tests-de-bout-en-bout-tracabilite-et-doc`, PR #12).

- `curl -s https://api.github.com/repos/henribesnard/atelier-partage-reservations/commits/9fe7732/check-runs` → 1 check-run `Tests Python 3.12` (github-actions), `status: completed`, **`conclusion: success`**.
- Artefact de la run d'actions `51634043142` (`/actions/runs/51634043142/artifacts`, HTTP 200) → **`junit`, id 17786494008, 10306 octets, non expiré** : l'artefact JUnit nommé `junit` est bien publié (AC-13). Son contenu XML n'a pas été téléchargé (domaine des artefacts non joignable depuis ce conteneur).
- `tests/test_specification.py` reste vert (inclus dans les 670 tests passés localement et en CI).
