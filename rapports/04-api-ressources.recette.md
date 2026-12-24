# Rapport de recette — Session 04 : API des ressources : consultation, création et archivage

## État à la fin de la recette

**Verdict : VALIDÉE.** Les 9 critères d'acceptation sont atteints, chacun vérifié par la recette elle-même (suite de tests rejouée + checklist déroulée contre un vrai serveur uvicorn + essais hors checklist), et non seulement par les tests du développeur. Aucun défaut trouvé, bloquant ou non. La suite rejouée dans un venv vierge passe : **242 tests, 0 échec** (Python 3.12.16, fastapi 0.168.4, pydantic 2.14.4, pytest 8.4.2, httpx 0.29.0, uvicorn 0.58.0 — versions constatées à l'installation). La CI est verte sur la tête de branche `2bf9c5097f3475e949a4ba8defb1b4e991c03dbb` (check-run « Tests Python 3.12 » : `completed`/`success`, run `51580596274`, artefact nommé `junit` listé pour ce run : 3990 octets, non expiré). Tous les risques déclarés N1 à N7 ont été éprouvés un par un ; N7 (artefact `junit`) est levé. Les essais de perte/corruption de données (concurrence, verrou prolongé, `kill -9` en pleine rafale, redémarrage sur la base existante) et d'entrées inattendues n'ont révélé aucun défaut.

Recette menée depuis le dépôt propre sur la branche `session/04-api-des-ressources-consultation-creation` (tête `2bf9c509`, PR #5 ouverte). Environnement rejoué comme la checklist l'indique : `python -m venv .venv`, `. .venv/bin/activate`, `python -m pip install -r requirements-dev.txt`. Aucun fichier de code modifié : seul ce rapport est poussé.

## Ce qui a été fait

- Installation rejouée dans un venv vierge du dépôt : aucune erreur ; `python -m pytest -q` → **242 passed** ; `tests/test_specification.py` vert ; `tests/test_resources.py` → 72 tests verts, dont `test_archiving_keeps_bookings_and_links` (critère 7).
- Checklist de `sessions/04-api-ressources.recette.md` déroulée intégralement contre un **vrai serveur uvicorn** (`ATELIER_DB_PATH=/tmp/recette04/atelier.db`, `httpx` sans proxy — le conteneur a un proxy de sortie qui intercepte sinon `127.0.0.1`) : `401 not_authenticated` sans session ; connexion `membre1` puis `GET /api/v1/resources?type=salle` → `200`, 3 salles `active` avec exactement les 7 champs publics ; `?include_archived=true` en membre → `403 forbidden` ; connexion `admin` puis `POST /api/v1/resources` (`{"type":"equipement","name":"Perceuse fictive","description":"Démonstration"}`) → `201`, `status` `active` ; même requête en membre avec `"role": "administrateur"` dans le corps → `403 forbidden` (idem avec les en-têtes inventés `X-Role` / `X-Admin`) ; `POST /resources/{id}/archive` deux fois → `200` `status=archivee` puis `409 resource_already_archived` ; `404 resource_not_found` sur id inconnu ; `403 csrf_invalid` sans `X-CSRF-Token`.
- CI lue par l'API GitHub : PR #5 ouverte sur la branche ; check-run `success` sur `2bf9c509` ; run `51580596274` (`completed`/`success`, event `pull_request`) ; endpoint `actions/runs/51580596274/artifacts` → artefact `junit`, 3990 octets, non expiré (N7 levé).
- Chaque critère vérifié à la main, pas seulement via les tests livrés (voir le tableau). Les risques déclarés N1 à N7 ont été éprouvés un par un, plus perte/corruption de données (8 archivages simultanés, 10 créations simultanées, verrou d'écriture de 6 s puis de 2 s, `kill -9` au milieu d'une rafale de 200 créations, redémarrage sur la base existante) et entrées inattendues (vides, très longues, accents/emoji, doublons, formats invalides, id de chemin exotiques, paramètres répétés). Voir « Essais hors checklist ».
- Journaux vérifiés en conditions réelles : aucun mot de passe, aucune valeur de cookie `atelier_session`, aucun jeton anti-CSRF dans les journaux uvicorn ; la ligne d'erreur interne ne contient que `correlation_id` + méthode + chemin.

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | Live : `GET /api/v1/resources` sans cookie → `401 {"erreur":{"code":"not_authenticated",…}}` ; en membre → `200 {"resources":[…6 ressources…]}` toutes `status=active`, chaque objet avec exactement `id, type, name, description, capacity, usage_info, status` ; après archivage, la ressource archivée disparaît de la liste membre. Tests : `test_list_requires_session`, `test_member_lists_active_resources_with_public_fields`, `test_member_list_hides_archived_resources` |
| 2 | oui | Live : `?type=salle` → 3 salles ; `?type=vehicule` et `?type=SALLE` → `400 invalid_request` (`details` `query.type`). Tests : `test_list_filters_by_type[salle/equipement]`, `test_list_rejects_unknown_type` (4 valeurs) |
| 3 | oui | Live : `?include_archived=true` en membre → `403 forbidden` ; en admin → `200` avec la ressource archivée `status=archivee` ; `?include_archived=false` en membre → `200`. Tests : `test_admin_lists_archived_resources_on_request`, `test_member_cannot_include_archived`, `test_include_archived_rejects_non_boolean` |
| 4 | oui | Live : création admin → `201` `active` ; nom vide, `usage_info` sur équipement, capacité `0`/`2.5`/`"4"`/`true`/`2^63`, champ inconnu `role`/`status`/`id`, JSON mal formé → `400` (tous couverts par les 23 cas de `test_creation_rejects_invalid_body` + `test_creation_rejects_malformed_body`, verts ; vérifications live ponctuelles) ; limites acceptées : nom 100, description 1000, `usage_info` 500 (`test_creation_accepts_limits`) |
| 5 | oui | Live : `POST /resources/{id}/archive` → `200` `status=archivee`, second appel → `409 resource_already_archived`, id `999` → `404 resource_not_found`. Tests : `test_admin_archives_resource`, `test_archiving_twice_returns_conflict`, `test_archiving_unknown_resource_returns_not_found` (999, 0, −1, 2^63, 10^30), `test_archiving_non_numeric_id_returns_bad_request` |
| 6 | oui | Live : membre + `"role":"administrateur"` dans le corps → `403 forbidden` ; membre + en-têtes `X-Role: administrateur`, `X-Admin: true` → `403 forbidden` ; membre sur `/archive` → `403` (même sur id inconnu). Tests : `test_member_cannot_create_resource` (6 cas), `test_member_cannot_create_with_malformed_body`, `test_member_cannot_archive_resource`, `test_member_gets_forbidden_before_not_found_or_validation` |
| 7 | oui | `test_archiving_keeps_bookings_and_links` vert : compte `booking` (2) et `booking_resource` (3) avant/après archivage, liaisons identiques ; **essai live** : réservation insérée en base avec liaison vers une salle, archivage de la salle → `200`, `booking` 1→1, `booking_resource` 1→1, liaison conservée |
| 8 | oui | Live : `400`, `401`, `403` (forbidden et csrf_invalid), `404`, `405`, `409`, `500` → tous au corps `{"erreur": {"code", "message"[, "details"/"correlation_id"]}}`, sans `traceback` ni SQL dans la réponse (vérifié à la main sur chaque code, y compris le `500` obtenu sous verrou) ; `docs/API.md` lu : section « Ressources » décrit les trois routes, leurs paramètres, corps et tableaux de codes |
| 9 | oui | `python -m pytest -q` → **242 passed** en local, `tests/test_specification.py` vert ; API GitHub : check-run « Tests Python 3.12 » `success` sur `2bf9c509` (PR #5), run `51580596274` `success`, artefact `junit` listé (3990 o, non expiré) ; rapport de développement `rapports/04-api-ressources.md` présent et poussé (commit `2bf9c50` sur la branche) |

## Essais hors checklist

| Essai | Résultat | Risque éprouvé |
| --- | --- | --- |
| N1 : forme de la liste et paramètre de requête inconnu | La liste est un objet `{"resources": [...]}` (confirmé en live) ; `?inconnu=1` → `400 invalid_request` avec `details: [{location: "query.inconnu", type: "extra_forbidden"}]`, conforme à § 5 (« entrées inconnues ou invalides → erreur explicite »). Choix de forme cohérent, documenté dans `docs/API.md`. | N1 |
| N2 : `archived_at` non renvoyé par l'API | Confirmé : aucune des trois réponses ne contient `archived_at` (clés exactes vérifiées), mais la valeur est bien stockée en base en UTC (`2026-12-24T12:09:00Z`). Conforme au critère 1 qui fixe la liste des champs ; à n'exposer que si la session 10 en a besoin (suite proposée par le développeur). | N2 |
| N3 : `description` vide après rognage | `description: ""` et `"   "` → `201`, stockée/rognée à `""`. Seul le nom vide est refusé (`400`), comme l'exige le critère 4. Hypothèse confirmée, conforme. | N3 |
| N4 : longueurs en caractères Unicode après rognage | Nom de 100 emoji 1 point de code (400 octets UTF-8) → `201` ; 101 → `400` ; « e » + 100 accents combinés (101 points de code) → `400` ; description de 1000 « é » → `201`, 1001 → `400` ; nom 100 emoji entouré d'espaces → `201` (rognage avant comptage). Hypothèse confirmée : comptage en points de code après rognage. | N4 |
| N5 : `usage_info` vide / sur équipement | `"   "` sur salle → `201`, stocké `null` ; `""` sur équipement → `400` ; `null` explicite sur équipement → `201`. Hypothèse confirmée. | N5 |
| N6 : `capacity` sur un équipement | `capacity: 3` sur `equipement` → `201`, renvoyée. Conforme à RG-01 (capacité facultative pour toute ressource). | N6 |
| N7 : présence de l'artefact `junit` de la CI | **Levée** : API GitHub, run `51580596274` sur `2bf9c509` → artefact `junit`, 3990 octets, non expiré. Le téléchargement (autre domaine) reste impossible depuis le conteneur, comme déclaré ; la présence est vérifiée par l'API. | N7 |
| Entrées inattendues sur `POST /resources` | Nom de 100 000 caractères → `400` (pas de crash) ; deux ressources de même nom → `201` toutes deux, ids distincts (l'identifiant stable est l'id, le nom n'est pas unique — conforme) ; `capacity` 2^63−1 → `201`, 2^63 → `400` ; corps avec `Content-Type: text/plain` → `400` ; JSON tronqué → `400` ; corps `null` → `400` ; description contenant `<script>` → `201`, renvoyée échappée en JSON (l'API ne produit pas de HTML). | — |
| Id de chemin exotiques sur `/archive` | `abc`, `1.5`, `1e2`, `0x10`, `١٢٣` (chiffres arabe-indic) → `400 invalid_request` ; `+1`, `%201`, `007` → parsés en entier 1 (réponse `409` car la ressource 1 était déjà archivée lors de l'essai) ; `1/2` → `404 not_found`. Aucun `500`. | — |
| Routes et méthodes voisines | `PUT /resources` → `405` au format `{"erreur":…}` ; `GET /resources/1` → `404` format erreur ; route inconnue → `404` format erreur ; `GET /resources/` → `307` (redirection de slash) ; `type=salle&type=equipement` (répété) → `200` ; `include_archived=1` en membre → `403`, `TRUE` en admin → `200` ; `type=SALLE` → `400`. | — |
| Concurrence : archivage simultané | 8 `POST /resources/{id}/archive` simultanés sur la même ressource → exactement un `200` et sept `409` ; `archived_at` fixé une fois ; ressource `archivee`. | — |
| Concurrence : créations simultanées | 10 `POST /resources` simultanés → dix `201`, ids tous distincts, les 10 lignes présentes en base. | — |
| Verrou d'écriture prolongé (écriture interrompue) | Verrou `BEGIN IMMEDIATE` détenu 6,5 s (> `BUSY_TIMEOUT` 5 s) pendant un archivage → `500 {"erreur":{"code":"internal_error","message":"Erreur interne du serveur.","correlation_id":"…"}}` après 5,0 s, sans trace ni SQL ; la ressource est toujours `active` (transaction annulée). Verrou de 2 s → la requête attend 2,0 s puis `200 archivee`. Aucune corruption. | — |
| `kill -9` en pleine rafale de créations | 200 créations simultanées, `kill -9` du serveur après 1,2 s : 5 × `201` reçus, le reste coupé (ConnectError/RemoteProtocolError). Après redémarrage : `PRAGMA integrity_check` = `ok`, `foreign_key_check` = 0 violation, les 5 ids des `201` sont tous présents en base, 6 lignes `Kill2-*` (une validée sans réponse reçue), aucune ligne incomplète. | — |
| Redémarrage sur la base existante | Serveur arrêté/redémarré sur le même fichier `atelier.db` : 35 ressources conservées (dont les archivées), `user` = 3 (pas de réensemencement), `user_version` = 1, réservation et liaison conservées, liste API = base (35). | — |
| RG-09 en live | Réservation + liaison insérées en base sur une salle active, archivage de la salle → `200` ; `booking` 1→1, `booking_resource` 1→1, liaison conservée ; la salle disparaît de la liste membre et apparaît `archivee` pour l'admin avec `include_archived=true`. | — |
| Confidentialité des journaux | grep des 3 mots de passe de démonstration, des valeurs de cookie et du jeton CSRF dans les journaux uvicorn (262 lignes) → 0 occurrence ; la ligne « Erreur interne » ne journalise que `correlation_id` + méthode + chemin. | — |

## Défauts

Aucun. Ni bloquant, ni majeur, ni mineur.

## Écarts par rapport au prompt de session

Aucun côté recette : la recette n'a modifié aucun fichier de code ; seul ce rapport est poussé. Les écarts/choix de forme déclarés par le développeur (objet `{"resources": [...]}`, `400` sur paramètre de requête inconnu, codes métier `resource_not_found` / `resource_already_archived`) ont été éprouvés et sont conformes à la spécification (§ 5) et aux critères.

## Non vérifié / hypothèses

- Le contenu XML de l'artefact `junit` n'a pas été téléchargé (domaine de téléchargement des artefacts non joignable depuis le conteneur) ; sa présence, sa taille (3990 o) et son état non expiré sont vérifiés par l'API GitHub, et les 242 tests ont été comptés en local.
- Les journaux détaillés des jobs de la CI n'ont pas été lus (domaine non joignable) ; seuls le check-run, le run et la liste des artefacts ont été consultés par l'API GitHub.
- L'essai `curl` de la checklist doit être lancé avec `--noproxy '*'` (ou via `httpx` sans proxy) à cause du proxy de sortie du conteneur ; c'est un artefact de l'environnement de recette, pas de l'application.

## Problèmes rencontrés

- Le conteneur de passe définit un proxy HTTP de sortie : `curl` vers `127.0.0.1` doit passer par `--noproxy '*'` (même constat que les recettes 02 et 03) ; les essais live ont été faits avec `httpx` (`trust_env=False`).
- Un avertissement de dépréciation starlette/httpx (`httpx2`) apparaît à chaque exécution des tests ; il ne fait échouer aucun test.

## Prochaine étape

La session 05 (créneaux et disponibilité) peut s'appuyer sur `GET /api/v1/resources` (forme `{"resources": [...]}`, filtre `type`, `include_archived` réservé à l'administrateur). Points d'attention éprouvés : les routes d'administration exigent le rôle lu dans la session (jamais dans le corps ni un en-tête), le jeton anti-CSRF reste obligatoire sur tout `POST`, et `archived_at` n'est pas exposé par l'API (à n'ajouter que si la session 10 en a besoin). Suites facultatives : désarchivage et modification d'une ressource.
