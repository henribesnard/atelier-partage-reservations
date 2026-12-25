# Rapport — Session 11 (recette) : Tests de bout en bout, traçabilité et documentation de livraison

## État à la fin de la session

Recette terminée. Verdict : **VALIDÉE AVEC RÉSERVES**.

Les sept critères d'acceptation sont atteints. Trois défauts mineurs ont été trouvés : deux portent sur la documentation et un sur la portée d'un test de contrôle. Aucun ne bloque la livraison. Commit recetté : `d6aa5a5` (branche `session/11-tests-de-bout-en-bout-tracabilite-et-doc`, PR #12). Aucun fichier de code ni de documentation n'a été modifié par la recette : seul ce rapport est poussé.

## Ce qui a été fait

### Environnement propre

```bash
$ git clone -b session/11-tests-de-bout-en-bout-tracabilite-et-doc <dépôt> /tmp/r11 && cd /tmp/r11
$ git log -1 --oneline
d6aa5a5 [S-11] Rapport : vérification CI (check-run success, artefact junit publié)
$ python -m venv .venv && . .venv/bin/activate && python --version
Python 3.12.16
$ python -m pip install -r requirements-dev.txt        # sans erreur
$ python -m pytest
670 passed, 1 warning in 87.46s (0:01:27)
$ python -m uvicorn app.main:app --host 127.0.0.1 --port 8011
INFO:     Application startup complete.
GET /api/v1/health  -> 200 {"status":"ok"}
GET /               -> 303 /connexion
```

(Un port autre que 8000 a été utilisé pour ne pas entrer en conflit avec d'autres processus du conteneur. La commande est par ailleurs identique à celle du § 1.)

### Checklist `sessions/11-recette-de-bout-en-bout-et-livraison.recette.md`

| N° | Vérification | Résultat |
| --- | --- | --- |
| 1 | Clone neuf + commandes du § 1 | Conforme : installation sans erreur, serveur démarré, `/api/v1/health` renvoie 200, `python -m pytest` donne 670 passed. |
| 2 | `tests/test_acceptance.py` | 13 tests verts. La collecte montre exactement un test par critère, de `test_ac_02_…` à `test_ac_11_…`, plus trois tests de documentation. |
| 3 | `docs/TRACABILITE.md` | AC-01 à AC-13 et RG-01 à RG-10 sont tous présents, chacun avec au moins un fichier de test et une session ; la ligne AC-12 renvoie au jalon H01. Défaut mineur D1 : les tableaux n'ont pas de ligne d'en-tête. |
| 4 | README | L'ordre des sections est conforme : Installation, Lancement, Comptes et ressources de démonstration, Interface (Parcours membre puis Parcours administrateur), Tests, Limites de la v1 (`127.0.0.1`, 30 minutes, pas de gestion de comptes). |
| 5 | Routes de l'API | `test_api_doc_lists_every_api_v1_route_of_the_app` est vert. J'ai aussi listé moi-même les routes de `create_app()` : 11 routes sous `/api/v1`, aucune n'est en `include_in_schema=False`, et les 11 sont documentées. |
| 6 | Code inchangé | `git diff --stat origin/main -- app/` et `git diff --stat 9e108e4..HEAD -- app/ .github/` : sortie vide pour les deux. |
| 7 | CI | Check-runs du commit `d6aa5a5` (API GitHub) : `Tests Python 3.12`, `completed`, `success`, run 51634485901. Artefacts de cette run : `junit` (id 17788745152, 9 951 octets, non expiré). Le commit précédent `9fe7732` est également `success`. |

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | `pytest --collect-only tests/test_acceptance.py` montre `test_ac_02_…` à `test_ac_11_…`, et les 13 tests sont verts. Ils utilisent la fixture `db_path` (fichier temporaire) et `login_client`, avec les mots de passe de `tests/conftest.py`, identiques au tableau du README (`membre1`, `membre2`, `admin`). |
| 2 | oui | Lecture de `docs/TRACABILITE.md` et script de recoupement : les 16 fichiers de test cités existent, ainsi que les 29 tests nommés (`def test_…` trouvé pour chacun). Les sessions indiquées correspondent au commit qui a créé chaque fichier (`git log --diff-filter=A`). La ligne AC-12 mentionne la recette manuelle H01. |
| 3 | oui | Clone neuf `/tmp/r11` : venv, `pip install -r requirements-dev.txt`, uvicorn sur `127.0.0.1` (health 200), puis `python -m pytest` qui donne 670 passed, sans autre étape. La sortie est recopiée dans le rapport de développement et ci-dessus. |
| 4 | oui | `grep -n '^#' README.md` : sections dans l'ordre demandé, et les trois limites sont explicites dans « Limites de la v1 ». Le diff du README par rapport à `9e108e4` ne fait que déplacer des informations ou en reformuler une, sans rien retirer. |
| 5 | oui | `test_api_doc_lists_every_api_v1_route_of_the_app` est vert. Ma liste indépendante (`app.routes` de `create_app()`) trouve les 11 routes `/api/v1`, toutes documentées. La portée du test est limitée (défaut D2). |
| 6 | oui | `git diff --stat origin/main -- app/` donne une sortie vide. |
| 7 | oui | 670 passed en local ; `tests/test_specification.py` donne 3 passed. Les check-runs `d6aa5a5` sont `success`, l'artefact `junit` est publié et le rapport `rapports/11-recette-de-bout-en-bout-et-livraison.md` est présent sur la branche. |

## Essais hors checklist

| # | Essai | Résultat | Risque |
| --- | --- | --- | --- |
| E1 | J'ai retiré un titre de route de `docs/API.md` (`GET /api/v1/auth/me`) dans une copie jetable. | Le test de routes échoue, comme attendu. | N1 |
| E2 | J'ai ajouté dans la doc une route fantôme (`DELETE /api/v1/bookings/{id}`). | Le test échoue, comme attendu. | N1 |
| E3 | J'ai ajouté une route non documentée `GET /api/v1/bookings/export` (copie jetable). | Le test échoue, comme attendu. | N1 |
| E4 | J'ai ajouté la même route avec `include_in_schema=False`. | **Le test passe** alors que la route est servie et non documentée (défaut D2). | N1 |
| E5 | J'ai dupliqué le titre `GET /api/v1/health` dans `docs/API.md`. | **Le test passe** : la comparaison se fait par ensembles, le doublon n'est pas vu (défaut D2). | N1 |
| E6 | J'ai écrit un titre en minuscules (`get /api/v1/health`). | Le test échoue (titre non reconnu). C'est strict mais correct. | N1 |
| E7 | J'ai lancé `test_ac_07` 25 fois de suite. | 25 succès sur 25, entre 0,66 et 0,88 s : aucune instabilité observée. | N2 |
| E8 | Mutation dans une copie jetable : `BEGIN IMMEDIATE` remplacé par `BEGIN` et déclencheur `booking_resource_no_overlap` retiré. | `test_ac_07` échoue (`database is locked`, et pas exactement un 201 et un 409). Le test détecte bien la perte de sérialisation. | N2 |
| E9 | J'ai lu les check-runs et les artefacts du **dernier** commit `d6aa5a5`, alors que le rapport de développement ne citait que `9fe7732`. | Check-run `success`, run 51634485901, artefact `junit` de 9 951 octets non expiré. Le XML n'a pas été téléchargé (domaine non joignable). | N3 |
| E10 | J'ai lu `.github/workflows/ci.yml` et son historique. | `--junitxml=junit.xml`, `upload-artifact@v4`, `name: junit`, `if: always()`, `if-no-files-found: error`. Le fichier n'a pas été modifié par la session (diff vide sous `.github/`). | N3 |
| E11 | AC-12 : j'ai cherché `viewport`, `innerHTML` et la largeur de 390 px dans `app/static/`. | Les 5 pages HTML ont un `viewport`, aucun `innerHTML` n'apparaît, `commun.css` vise 390 px. La vérification au clavier et à 390 px dans un navigateur n'a pas été faite (aucun navigateur ici) : elle reste due au jalon H01. | N4 |
| E12 | Perte de données au redémarrage réel : réservation créée par l'API (note accentuée de 425 caractères), arrêt puis relance d'uvicorn sur la même base. | La réservation est conservée : 3 utilisateurs, 6 ressources, 1 réservation, 2 liaisons, rien de dupliqué. Une nouvelle demande sur le même créneau renvoie 409 `booking_conflict`. | null |
| E13 | Deux démarrages simultanés sur la même base (le second échoue à l'écoute, port déjà pris, après avoir exécuté l'initialisation). | Aucune duplication (3 / 6 / 1 / 2) et `user_version` = 1. | null |
| E14 | `ATELIER_DB_PATH` pointe vers un fichier texte existant (copie du README). | Le démarrage échoue (`file is not a database`) et le fichier n'est pas modifié (empreinte SHA-256 identique avant et après). | null |
| E15 | `ATELIER_DB_PATH` pointe vers un fichier vide, puis vers un dossier. | Le fichier vide est initialisé comme une base neuve (3 comptes). Pour le dossier, le démarrage échoue proprement. | null |
| E16 | `ATELIER_DB_PATH` pointe vers une base SQLite d'une autre application (table `carnet`, `user_version` 0). | Aucune perte : la ligne de `carnet` est conservée. En revanche, l'application **ajoute son schéma et ses données de démonstration** dans ce fichier étranger. Ce comportement relève de S-02 (code sous `app/`, hors périmètre de S-11) et figure en suite proposée. | null |
| E17 | Confidentialité du journal du serveur après connexion et réservation. | Aucune occurrence du mot de passe, de la note ni du cookie de session dans le journal uvicorn. | null |
| E18 | `tests/test_acceptance.py` sous les fuseaux `TZ=Pacific/Kiritimati` et `TZ=America/Adak` (`LANG=C`). | 13 passed dans les deux cas : aucune dépendance au fuseau de la machine. | null |
| E19 | Tests d'acceptation en ordre inverse, puis chacun isolément. | 13 passed en ordre inverse ; 13 exécutions isolées, toutes vertes. Pas de dépendance d'ordre. | null |
| E20 | Deux exécutions simultanées de `tests/test_acceptance.py`. | 13 passed pour chacune. Aucun dossier `data/` n'est créé et `git status` reste propre : les tests ne touchent pas la base réelle. | null |
| E21 | Existence réelle des fichiers et tests cités par `docs/TRACABILITE.md`. Le test automatique ne vérifie que la présence de la chaîne `tests/test_`. | Les 16 fichiers et les 29 tests nommés existent. | null |

## Défauts

### D1 — Les tableaux de `docs/TRACABILITE.md` n'ont ni ligne d'en-tête ni ligne de séparation (mineur)

- **Étapes** : ouvrir `docs/TRACABILITE.md` (sections « Critères d'acceptation » et « Règles de gestion »). La première ligne de chaque tableau est `| AC-01 | …` (ligne 23) et `| RG-01 | …` (ligne 39), sans ligne `| Critère | Exigence | Tests | Session |` ni `| --- | … |` avant elle.
- **Attendu** : de vrais tableaux Markdown, lisibles sur GitHub (l'objectif de la session est de « rendre la couverture de la spécification lisible »), comme le tableau « Sessions » du même fichier.
- **Obtenu** : sans ligne de séparation, le Markdown de GitHub ne reconnaît pas de tableau. Les 23 lignes s'affichent comme des paragraphes de texte avec des barres verticales, et les colonnes ne sont pas nommées. Le contenu reste juste et complet.
- **Gravité** : mineur.

### D2 — La vérification des routes documentées ignore les routes hors schéma OpenAPI et les doublons (mineur)

- **Étapes** : dans une copie jetable, ajouter à `app/bookings.py` `@router.get("/export", include_in_schema=False)`, puis lancer `python -m pytest tests/test_acceptance.py::test_api_doc_lists_every_api_v1_route_of_the_app`. Ou bien dupliquer un titre `###` de route dans `docs/API.md`.
- **Attendu** : le critère 5 demande que `docs/API.md` décrive toutes les routes **présentes** dans `app.main:app` sous `/api/v1`. Le test qui le garantit pour les sessions suivantes devrait échouer dans ces deux cas.
- **Obtenu** : le test passe dans les deux cas, car il lit `app.openapi()` et non `app.routes`, et compare des ensembles. Le critère est satisfait **aujourd'hui** (aucune route `/api/v1` n'est hors schéma, vérifié à la main), mais le garde-fou présenté comme exhaustif (« la liste ci-dessous est exhaustive ») ne l'est pas.
- **Gravité** : mineur.

### D3 — Commentaire trompeur dans `test_ac_11` (mineur)

- **Étapes** : lire la fin de `tests/test_acceptance.py::test_ac_11_invalid_inputs_unknown_ids_and_states_give_documented_errors`.
- **Attendu** : le commentaire « Connexion : corps non JSON (400) puis mauvais mot de passe (401) » décrit ce que le test vérifie.
- **Obtenu** : seul le cas 400 est vérifié dans ce test. Le cas 401 est vérifié dans `test_ac_03`, pas ici. Rien n'est faussé, mais le commentaire laisse croire à une vérification absente.
- **Gravité** : mineur.

## Avis sur les risques déclarés

- **N1** : confirmé en partie. La rigidité est voulue et fonctionne (E1, E2, E3 et E6 détectés). En revanche, le contrôle par OpenAPI laisse passer une route `include_in_schema=False` et un doublon (E4, E5) : c'est le défaut D2.
- **N2** : non confirmé comme risque. Le test est stable (25 sur 25) et discriminant : la mutation qui retire la sérialisation et le déclencheur le fait échouer (E8).
- **N3** : sans défaut. La publication de l'artefact est vérifiée par l'API GitHub, y compris pour le dernier commit `d6aa5a5` (E9). Le contenu XML reste non vérifié, faute d'accès au domaine des artefacts.
- **N4** : sans défaut pour cette session. Les indices statiques sont présents (E11), mais la vérification réelle au clavier et à 390 px reste due au jalon H01.

## Écarts par rapport au prompt de session

Aucun écart de la part de la recette. Ports d'écoute 8011 à 8015 utilisés à la place de 8000 pour les essais en local. Le rapport de développement ne citait que la CI de `9fe7732` ; celle du dernier commit `d6aa5a5` a été vérifiée ici (verte).

## Non vérifié / hypothèses

- Contenu XML de l'artefact `junit` (non téléchargé, domaine non joignable) : seules sa présence, son nom et sa taille ont été vus via l'API GitHub.
- AC-12 au clavier et à 390 px dans un vrai navigateur : aucun navigateur dans le conteneur, la vérification relève du jalon H01.
- Le rendu GitHub de D1 a été déduit des règles du Markdown de GitHub (un tableau exige une ligne d'en-tête et une ligne de séparation), et non observé dans un navigateur.

## Problèmes rencontrés

- `pkill` est absent du conteneur : les serveurs de test ont été arrêtés par `kill` après recherche du PID dans `/proc`. Une première relance a donc tourné en même temps qu'un serveur encore actif, ce qui a produit l'essai E13.
- Le proxy du conteneur refuse les requêtes HTTP vers une adresse IP directe : les appels locaux ont été faits avec un client `httpx` qui ignore le proxy (`trust_env=False`).

## Prochaine étape

Suites proposées, hors périmètre de cette recette :

1. D1 : ajouter une ligne d'en-tête et une ligne de séparation aux deux tableaux de `docs/TRACABILITE.md`.
2. D2 : faire porter `test_api_doc_lists_every_api_v1_route_of_the_app` sur `app.routes`, en dépliant les routeurs inclus, en plus du schéma OpenAPI, et refuser les titres de route en double.
3. D3 : corriger le commentaire de fin de `test_ac_11`, ou y ajouter la vérification du 401.
4. E16 (application, S-02) : au démarrage, refuser une base SQLite existante, non vide et dont `user_version` vaut 0 (base d'une autre application), au lieu d'y injecter le schéma et les données de démonstration. Cette décision revient au porteur de projet.
5. Recette manuelle du jalon H01 pour AC-12.
