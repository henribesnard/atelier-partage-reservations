# Recette — Session 19 : Traçabilité des retours et documentation de la livraison 2

## État à la fin de la session

**Recette terminée (passe n° 2). Verdict : VALIDÉE AVEC RÉSERVES.**

Les sept critères d'acceptation sont atteints, preuves rejouées par la recette. Aucun code applicatif n'est modifié. Un défaut **mineur** est relevé (réserve) : le test de contrôle de la section « Retours de la livraison 1 » laisse passer des lignes en double et ne vérifie pas dans quelle colonne la session et le test sont cités (voir « Défauts »).

Branche recettée : `session/19-tracabilite-des-retours-et-documentation` à `4f37bde` (pull request n° 21), partie de `main` à `48eeaee`.

## Ce qui a été fait

### Préparation (environnement propre)

Clone local neuf de la branche dans un dossier temporaire, puis venv Python 3.12.16, puis `python -m pip install -r requirements-dev.txt`. Versions installées : fastapi 0.169.1, uvicorn 0.58.0, pytest 8.4.2, httpx 0.29.0, starlette 1.11.2, pydantic 2.14.4, identiques à celles du rapport de développement.

```text
$ python -m pytest -q --junitxml=…
1014 passed, 1 warning in 61.50s (0:01:01)
junit : tests=1014 failures=0 errors=0 skipped=0
```

Aucun `skip` ni `xfail` dans `tests/`.

### Checklist `sessions/19-tracabilite-des-retours-et-livraison-2.recette.md`

| N° | Résultat |
| --- | --- |
| 1 | `docs/TRACABILITE.md` : section « Retours de la livraison 1 » avec les lignes R-01 à R-10, chacune avec une session de S-12 à S-18 et au moins un test `tests/test_….py::test_…`. Les associations correspondent aux fichiers `sessions/12…18` (critère 1 de chacune). |
| 2 | `python -m pytest tests/test_acceptance.py -v` : 14 réussis, dont `test_api_doc_lists_every_api_v1_route_of_the_app`, `test_ci_publishes_junit_artifact_named_junit`, `test_tracabilite_matrix_covers_every_ac_and_rg` et `test_tracabilite_retour_rows_cover_r01_to_r10_and_cited_tests_exist`. |
| 3 | Clone neuf depuis GitHub (`main` = `48eeaee`), puis les commandes du § 1 sans autre étape : venv, installation, `uvicorn` sur `127.0.0.1:8000` (`/api/v1/health` → 200 `{"status":"ok"}`, `/` → 303 vers `/connexion`, `/connexion` → 200), puis `python -m pytest -q` → `1013 passed, 1 warning in 63.61s`. |
| 4 | `grep -n '^## ' README.md` : Prérequis, Installation, Lancement, Comptes et ressources de démonstration, Interface, Tests, Limites de la v1, API et format d'erreur. L'ordre est conservé (seule une puce est ajoutée aux Limites). Les Limites citent « Durée de 30 minutes à 14 heures, le même jour » et « Refus d'une base qui n'est pas celle de l'atelier ». |
| 5 | `grep -c` dans `docs/API.md` : `invalid_text` 17, `name_empty` 2, `invalid_duration` 2. Les règles écrites ont été confrontées au comportement réel (essais ci-dessous). |
| 6 | `git diff --stat origin/main -- app/` → vide. Diff de la branche : `README.md`, `docs/TRACABILITE.md`, `tests/test_acceptance.py` et le rapport ; `.github/` inchangé. |
| 7 | API GitHub : check-run « Tests Python 3.12 » `completed/success` sur `4f37bde`. Le run CI `pull_request` de ce commit liste un artefact `junit` (13 639 octets, non expiré). Sa taille est cohérente avec le junit local de 1014 tests compressé (~14 Ko). Le rapport de développement est poussé. |

### Essais hors checklist

**Exactitude historique de la matrice (risque N1).** J'ai rejoué chacun des 13 tests cités sur le parent du commit de fusion de la session citée, c'est-à-dire sur le code d'avant le correctif avec les tests d'après :

| Retour | Test cité | Avant correctif |
| --- | --- | --- |
| R-01 | `test_text_rules.py::test_retour_1_note_with_nul_is_refused` | erreur d'import (`app.text_rules`). Une fois l'import neutralisé : **échec**, `201` au lieu de `400` |
| R-02 / R-08 | `test_database_guard.py::test_foreign_notes_database_is_refused_without_write` | **échec** |
| R-03 | `test_database_guard.py::test_uvicorn_refuses_invalid_database_without_traceback` | **3 échecs** |
| R-04 | `test_availability.py::test_response_gives_server_now_in_paris_time`, `test_pages_connexion_disponibilite.py::test_slot_state_is_past_before_any_busy_test` | **échec**, **échec** |
| R-05 | `test_booking_retry.py::test_network_failure_on_confirm_shows_unknown_result_not_generic_network` | **échec** |
| R-05 | `test_booking_retry.py::test_same_booking_sent_twice_gives_201_then_409_and_one_booking` | réussit déjà : c'est un test de non-régression, pas une reproduction |
| R-06 | `test_resources.py::test_retour_6_name_of_only_zero_width_spaces_is_refused` | **échec** |
| R-07 | `test_text_rules.py::test_retour_7_login_with_lone_surrogate_is_refused` | import neutralisé : **échec**, `500` au lieu de `400` |
| R-08 | `test_database.py::test_existing_foreign_database_is_not_reset` | test existant modifié par S-14 (attend `DatabaseRefusedError` au lieu de `OperationalError`). Erreur d'import sur le parent ; l'ancienne version y réussissait |
| R-09 | `test_errors.py::test_internal_error_log_excludes_message_and_locals`, `test_bookings_create.py::test_note_never_appears_in_logs` (modifié par S-15) | **échec**, **échec** |
| R-10 | `test_multi_slot_bookings.py::test_two_hour_booking_is_one_booking_row` | **échec** |

Conclusion sur N1 : chaque ligne R cite au moins un test qui échoue réellement avant le correctif de la session citée. Les sessions citées sont exactes. Le risque n'est pas confirmé ; il reste vrai que le test automatique ne vérifie pas cette exactitude (voir les mutations ci-dessous).

**Robustesse du test de contrôle.** J'ai altéré `docs/TRACABILITE.md` dans un clone jetable, puis lancé le nouveau test après chaque altération :

- ligne R-05 supprimée → échec (attendu) ;
- fonction citée inexistante → échec (attendu) ;
- fichier cité inexistant → échec (attendu) ;
- session S-11 → échec (attendu) ;
- ligne R-11 en trop → échec (attendu) ;
- `R-3` au lieu de `R-03` → échec (attendu) ;
- titre de section renommé → échec (attendu) ;
- deuxième test cité inexistant → échec (attendu) ;
- fins de ligne CRLF → réussit (attendu) ;
- référence vers une aide `_assert…` → ignorée (attendu) ;
- exécutions simultanées (deux `test_acceptance.py` et `test_specification.py` en parallèle) → 14, 14 et 3 réussis, aucune interférence (lecture seule).
- **ligne R-01 en double** → **réussit** (défaut) ;
- **R-01 cite la colonne Session vide et met « S-12 » dans la colonne Nature** → **réussit** (défaut) ;
- **colonne Test vide, test cité dans la colonne Nature** → **réussit** (défaut) ;
- **R-01 attribuée à S-18 au lieu de S-12** → réussit (limite déclarée N1 : la session est contrôlée par sa plage, pas par sa valeur) ;
- **fonction citée `test_…` définie imbriquée dans une aide, jamais collectée par pytest** → réussit (`ast.walk` parcourt aussi les fonctions imbriquées).

**Cohérence de `docs/API.md` avec le code.** J'ai envoyé des demandes réelles par le client de test, sur une base temporaire avec l'horloge injectée :

- 21:30 → 08:00 le lendemain, puis 10:00 → 10:00 le lendemain → `400 invalid_duration` (seul cas de ce code, conforme) ;
- 08:00 → 22:00 → `201` (14 h) ;
- 07:30 → 22:00 et 08:00 → 22:30 → `outside_opening_hours` ;
- fin ≤ début → `invalid_interval` ;
- 10:15 → `slot_not_aligned` ;
- créneau passé → `slot_in_past` ;
- noms de ressource `U+200B`, `" U+200B U+FEFF "`, `U+0301` seul, `U+2060` et chaîne vide → `400 invalid_request` avec `details` `body.name`/`name_empty` ; 101 caractères → `name_too_long` ; `É` et `東` sans erreur sur le nom. C'est exactement ce que décrivent les lignes 244 et 259 de `docs/API.md` (`name_empty` y est un type de `details`, pas le code de premier niveau) ;
- note `a\u0000b` → `400 invalid_text`, `details` `body.note`.

**Exactitude des Limites du README (refus d'une base étrangère).** J'ai lancé `uvicorn` avec `ATELIER_DB_PATH` sur 7 cibles :

- fichier de données JSON existant ;
- dossier ;
- base SQLite étrangère (`notes`, une ligne fictive) ;
- base de l'atelier en version plus récente (6) ;
- base de l'atelier sans `booking_resource` ;
- base tronquée à 4 Kio ;
- base étrangère dans un chemin accentué avec espace.

Pour les 7 : code de sortie 3, message en français qui nomme la cause, aucune `Traceback`, empreinte SHA-256 inchangée et aucun fichier `-journal`, `-wal` ou `-shm` créé. La nouvelle puce du README est exacte.

**Autres vérifications.**

- README, sections Interface et Limites : cohérentes avec S-16 (« Passé »), S-17 (« résultat inconnu ») et S-18 (de 30 minutes à 14 heures). La ligne RG-02 de la traçabilité est à jour.
- Rapport de développement : les sorties recopiées concordent, sauf la réponse de santé recopiée `{"status": "ok"}` (avec espace) alors que le serveur renvoie `{"status":"ok"}`. C'est une transcription retouchée sans incidence.

**Risque N2 (artefact `junit`).** Mieux vérifié que dans le rapport de développement : l'API GitHub (`actions/runs?head_sha=…`, puis `…/artifacts`) liste bien un artefact nommé `junit` pour le run CI de `4f37bde`. Son contenu n'a pas été téléchargé (domaine non joignable). Risque non confirmé.

**Risque N3 (versions).** Le clone neuf installe exactement les versions déclarées. Les bornes de `requirements*.txt` sont inchangées par la session. Une installation future pourra prendre des versions plus récentes dans ces bornes. Risque non confirmé, limite inhérente au choix de bornes.

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | Lecture de `docs/TRACABILITE.md` : R-01 à R-10, sessions de S-12 à S-18, tests `fichier::fonction`. Chaque ligne a au moins un test qui échoue avant le correctif (rejeu sur les commits parents) |
| 2 | oui | `test_tracabilite_retour_rows_cover_r01_to_r10_and_cited_tests_exist` et `test_tracabilite_matrix_covers_every_ac_and_rg` réussis ; le test échoue sur ligne absente, fonction ou fichier inexistant, session hors plage (réserve : doublons et colonnes non contrôlés) |
| 3 | oui | Clone GitHub neuf de `main` (`48eeaee`) : commandes du § 1, serveur 200/303, `1013 passed` ; le rapport recopie la sortie et le nombre de tests |
| 4 | oui | `grep -n '^## ' README.md` (ordre conservé) ; Limites : durée de 30 minutes à 14 heures et refus d'une base étrangère, comportement vérifié sur 7 cibles |
| 5 | oui | `test_api_doc_lists_every_api_v1_route_of_the_app` réussi ; `grep -c` 17 / 2 / 2 ; règles confrontées aux réponses réelles |
| 6 | oui | `git diff --stat origin/main -- app/` vide |
| 7 | oui | `1014 passed` ; `tests/test_specification.py` 3 réussis ; check-run « Tests Python 3.12 » `success` sur `4f37bde` ; artefact `junit` listé par l'API ; rapport poussé |

## Défauts

### D1 — Le test de contrôle accepte des lignes R en double et ne contrôle pas les colonnes (mineur)

- **Étapes** : dans `docs/TRACABILITE.md`, dupliquer la ligne `| R-01 |`, ou vider sa colonne Session et écrire « S-12 » dans la colonne Nature, ou vider sa colonne Test et citer le test dans la colonne Nature. Lancer ensuite `python -m pytest tests/test_acceptance.py::test_tracabilite_retour_rows_cover_r01_to_r10_and_cited_tests_exist`.
- **Attendu** : échec, car la matrice devient ambiguë (deux lignes R-01 possiblement contradictoires) ou mal formée.
- **Obtenu** : le test réussit. Il compare un ensemble d'identifiants (`set`), donc les doublons passent. Il cherche `S-NN` et `tests/…::test_…` n'importe où dans la ligne. Par ailleurs, une fonction `test_…` imbriquée (jamais collectée par pytest) est acceptée, car le test parcourt l'arbre avec `ast.walk`.
- **Gravité** : mineur. La matrice livrée est correcte et le critère 2 est atteint à la lettre ; seule la protection contre une régression future est incomplète.

## Écarts par rapport au prompt de session

Aucun. La recette n'a modifié aucun fichier de code ni de test. Les altérations ont été faites dans des clones jetables sous `/tmp` et n'ont jamais été poussées. Seul ce rapport est poussé.

## Non vérifié / hypothèses

- Contenu de l'artefact `junit` publié par la CI : seules sa présence, son nom et sa taille sont vérifiés par l'API GitHub. Le téléchargement est sur un domaine non joignable.
- Exactitude au-delà du rejeu automatisé : la reproduction des retours 4 et 5 côté écran repose sur des tests du code source JavaScript et de l'API, pas sur un navigateur réel.

## Problèmes rencontrés

- Le proxy du conteneur intercepte `curl` vers `127.0.0.1` ; contourné par `curl --noproxy '*'`.
- `pkill` est absent du conteneur ; le serveur de test a été arrêté par son PID.

## Prochaine étape

Suites proposées (hors périmètre de cette recette) : durcir `test_tracabilite_retour_rows_cover_r01_to_r10_and_cited_tests_exist` en analysant les colonnes du tableau (Session en 3e colonne, tests en 4e), en refusant les identifiants en double et en ne retenant que les fonctions de premier niveau ou de classe `Test…`.
