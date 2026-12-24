# Rapport de recette — Session 06 : Interface : connexion et disponibilité (première tranche démontrable)

## État à la fin de la passe

**Verdict : VALIDÉE** (passe n° 3, branche `session/06-interface-connexion-et-disponibilite-pre`, tête `d30e6b3`, PR n° 7).

Recette menée depuis un environnement propre : `python -m venv .venv`, `python -m pip install -r requirements-dev.txt` (Python 3.12.16, FastAPI 0.168.4, pytest 8.4.2), puis `python -m pytest -q` rejoué par mes soins : **398 tests passés** (350 collectés sur `origin/main`, soit +48 ; `tests/test_extension_points.py` passe de 8 à 9 cas — aucun cas supprimé, un test ajouté). `tests/test_specification.py` : 3 tests passés. Serveur uvicorn réel lancé sur `127.0.0.1:8123` avec une base temporaire (`ATELIER_DB_PATH=/tmp/recette06/atelier.db`) pour les essais de bout en bout (requêtes en `urllib` sans proxy, le proxy du conteneur interceptant `curl` vers 127.0.0.1). CI lue par l'API GitHub : check-run « Tests Python 3.12 » du commit `d30e6b3` en `success`.

## Critères d'acceptation

| Critère | Atteint | Preuve (rejouée par la recette) |
| --- | --- | --- |
| 1 | oui | Tests `test_page_is_served_as_html_without_session`, `test_root_redirects_to_login`, `test_pages_contain_no_booking_data` rejoués (6 cas OK). Serveur réel : `GET /` → `303` `Location: /connexion` ; `/connexion` et `/disponibilite` → `200` `text/html; charset=utf-8`, sans `Set-Cookie`, `Cache-Control: no-store`. Une réservation fictive avec une note secrète insérée en base : ni la note, ni aucun nom d'utilisateur, ni aucune ressource n'apparaît dans les pages servies (vérifié aussi en brut sous `/static/*.html`). |
| 2 | oui | `test_page_language_and_viewport` (2 cas OK) + contrôle direct des pages servies : `<html lang="fr">` et `<meta name="viewport" content="width=device-width, initial-scale=1">` présents. |
| 3 | oui | `test_every_field_has_an_associated_label`, `test_no_positive_tabindex` rejoués (5 cas OK) + re-parse indépendant avec `html.parser` des pages servies : 2 champs sur `/connexion`, 3 sur `/disponibilite`, chacun avec un `<label for>` pointant vers un id existant, aucun `tabindex` positif. |
| 4 | oui | `test_login_script_redirects_and_shows_api_message`, `test_login_page_form_and_live_region`, `test_api_login_failure_message_is_neutral` rejoués (6 cas OK). API réelle : login inconnu et mauvais mot de passe renvoient le même `401` avec le même corps neutre « Identifiant ou mot de passe incorrect. » ; la zone `aria-live="assertive"` existe dans le HTML. Exécution navigateur non rejouable ici (voir non vérifié). |
| 5 | oui | `test_availability_page_filters`, `test_availability_script_period_and_slots`, `test_availability_api_used_by_page_hides_booker`, `test_availability_period_built_by_page_is_accepted_for_31_days` rejoués (5 cas OK). API réelle : `type=salle` → 3 salles uniquement, `type=equipement` → 3 équipements, sans `type` → 6 ressources ; 31 jours → `200`, 32 jours → `400 period_too_long` ; fin < début → `400 invalid_interval` ; avec une vraie réservation en base, l'intervalle occupé n'apparaît que sous forme de bornes `start`/`end` (`2030-03-10T10:00:00+01:00` → `10:30:00+01:00`), sans nom de réservant ni note. Créneaux 08 h 00–22 h 00, « Libre »/« Occupé » : lus dans `disponibilite.js` (`OPENING_HOUR = 8`, `CLOSING_HOUR = 22`, `SLOT_MINUTES = 30`, `FREE = 'Libre'`, `BUSY = 'Occupé'`). |
| 6 | oui | `test_state_texts_are_distinct_french_texts`, `test_401_redirects_to_login` rejoués (2 cas OK) : 4 textes français distincts (chargement, liste vide, erreur réseau, session expirée) présents dans le HTML ou les scripts ; `commun.js` redirige sur `401` vers `/connexion` (`?session=expiree` si expirée). API réelle : `/api/v1/availability` sans session → `401` JSON `not_authenticated`. |
| 7 | oui | `grep -rnE 'innerHTML\|outerHTML\|insertAdjacentHTML\|document\.write' app/static/` → aucune occurrence (checklist n° 7) ; tests paramétrés sur les 4 API × fichiers `.js` et `.html` rejoués (8 cas OK). Syntaxe des 3 fichiers JS validée avec l'analyseur `esprima` (installé hors du dépôt, pypi.org) : aucune erreur. |
| 8 | oui | `test_no_css_width_beyond_390px` + `test_css_width_checker_detects_violations` + `test_availability_rendered_as_list_not_table` rejoués (4 cas OK). Contrôle indépendant : `grep -E '(min-)?width\s*:' app/static/*.css` ne trouve **aucune** déclaration `width`/`min-width` (seuls des `max-width: 60rem / 28rem / 100%`) ; aucun `<table>` dans les pages, la disponibilité est rendue en `ul`/`li` par le script, pas de `overflow-x` ni `nowrap` dans le CSS. |
| 9 | oui | `test_logout_script_posts_with_csrf_then_shows_login`, `test_logout_api_requires_csrf_and_closes_session`, `test_readme_describes_interface` rejoués (4 cas OK). API réelle : `POST /api/v1/auth/logout` sans jeton → `403 csrf_invalid`, avec faux jeton → `403`, avec bon jeton → `204`, puis `GET /api/v1/auth/me` → `401` et `/connexion` toujours `200`. README : section « Interface » avec `http://127.0.0.1:8000/`, `/connexion`, `/disponibilite`, « Se déconnecter ». |
| 10 | oui | `python -m pytest -q` rejoué : `398 passed` ; `tests/test_specification.py` vert ; check-run GitHub du commit `d30e6b3` (tête de la PR n° 7) : « Tests Python 3.12 » `completed`/`success` (lu via `GET /commits/d30e6b3/check-runs`). `.github/workflows/ci.yml` lu : `pytest --junitxml=junit.xml` + `actions/upload-artifact` `name: junit` — l'artefact est publié par la config ; son téléchargement n'est pas joignable depuis ce conteneur (voir non vérifié). Rapport de développement `rapports/06-interface-connexion-et-disponibilite.md` présent et poussé. |

## Contrôle du fichier de test autorisé (`tests/test_extension_points.py`)

Diff `origin/main...HEAD` lu ligne à ligne, conforme à la décision du porteur (option A) :

- `test_default_register_adds_no_route` **garde son nom et ses deux cas** ; le cas `bookings` conserve exactement son assertion d'origine (`list(application.routes) == before`) ;
- le cas `web` exige désormais que `register` ajoute au moins `/`, `/connexion`, `/disponibilite`, `/static`, conserve les routes existantes dans l'ordre, et n'ajoute **rien** sous `/api` ni `/api/v1` ni de montage à la racine — c'est le comportement exigé, pas un affaiblissement ;
- un test **ajouté** (`test_web_register_does_not_mask_api_routes`) vérifie dans `create_app()` que les routes de l'interface viennent après celles de l'API et que `/api/v1/health` répond.
- Nombre de cas : 8 → 9 sur ce fichier, 350 → 398 sur le projet. Aucun test supprimé, ignoré, renommé ou affaibli (RG-08 respecté).

## Essais hors checklist (recette)

| Essai | Résultat |
| --- | --- |
| Traversée de chemin vers le code source : `/static/../app/web.py`, `/static/%2e%2e/app/main.py`, `/static/..%2f..%2fapp%2fmain.py` (socket brut) | `404` à chaque fois — `StaticFiles` refuse ; aucune fuite de code |
| `GET /static/` (dossier) | `404`, aucun listage de répertoire ; `GET /static` → `307` vers `/static/` puis `404` |
| Méthodes inattendues : `POST /` → `405`, `POST /connexion` → `405`, `OPTIONS /connexion` → `405` (`allow: GET`), `HEAD` → `405`, `GET /api/v1/auth/login` → `405` | aucun `500`, réponses propres |
| Chemins inattendus : `/Connexion` → `404`, `/disponibilite/` → `307` vers `/disponibilite`, `/connexion/` + 2000 caractères → `404` | propres |
| Réflexion d'entrée : `/connexion?x=<script>alert(1)</script>` et query de 5000 caractères accentués encodés | `200`, le script n'est jamais réfléchi dans la page (fichier statique) |
| Login négatif : corps vide → `400` corps `{"erreur":…}` stable ; JSON malformé → `400` ; mot de passe de 10 000 caractères → `401` (pas de `500`) ; login accentué/emoji → `401` neutre ; champ supplémentaire → `200` | aucun `500`, message neutre identique pour inconnu et mauvais mot de passe |
| Disponibilité négatif (connecté) : `type=bogus` → `400`, 32 jours → `400 period_too_long`, fin < début → `400 invalid_interval`, début = fin → `400`, date garbage → `400 invalid_datetime`, paramètres absents → `400` ; sans session → `401` (authentification vérifiée avant validation) | corps d'erreur stable à chaque fois |
| Deux sessions simultanées (membre1 + membre2) | indépendantes, chacune voit son propre utilisateur |
| Redémarrage du serveur sur la base existante (réservation avec note secrète insérée) | `PRAGMA user_version` inchangé (1), réservation persistée, base non réinitialisée ; les pages servies ne contiennent toujours ni la note ni le réservant |
| `create_app()` appelé deux fois (risque N2) | signatures de routes identiques — déterministe ; les 4 routes web (index 4 à 7) suivent tous les routeurs API |
| `grep innerHTML…` (checklist n° 7) | aucune occurrence |
| Syntaxe JS via `esprima` (risque N3) | `commun.js`, `connexion.js`, `disponibilite.js` : syntaxe OK |
| Risque N1 (conflit de fusion avec la session 07) | état actuel conforme : le cas `web` exige les routes de l'interface (session 06) et le cas `bookings` est intact ; la fusion avec la session 07 devra garder les deux — risque d'intégration signalé par le développeur, pas un défaut de cette branche |
| Risque N6 (artefact junit) | check-run lu en `success` par l'API ; le domaine des artefacts n'est pas joignable depuis le conteneur — présence de l'artefact non vérifiée directement, mais publiée par la config CI non modifiée |

## Non vérifié / hypothèses

- Exécution réelle de `commun.js`, `connexion.js`, `disponibilite.js` dans un navigateur (redirections, zone `aria-live`, rendu des créneaux) : aucun navigateur ni Node dans le conteneur (N3/N4, Q7) — confirmé (`which node` vide). Seuls le contenu des scripts, leur syntaxe (esprima) et l'API appelée sont vérifiés ici ; rendu prévu au jalon H01.
- Rendu à 390 px et parcours au clavier (N5) : non vérifiés visuellement ; seuls le HTML et les règles CSS sont contrôlés par les tests — vérification visuelle au jalon H01.
- Téléchargement de l'artefact `junit` de la CI (N6) : domaine non joignable ; seul l'état du check-run (`success`) a été lu par l'API GitHub.
- `HEAD` sur les pages renvoie `405` (`allow: GET`) : comportement FastAPI standard, hors critères (les navigateurs utilisent GET) — noté sans suite.
- Hypothèse reprise du rapport de développement : la période envoyée par la page va du jour de début 08 h 00 au jour de fin 22 h 00 (heure de Paris), 31 jours inclus au plus.

## Problèmes rencontrés

Aucun défaut bloquant, majeur ou mineur constaté lors de cette recette.

## Prochaine étape

Jalon H01 (rendu navigateur réel, 390 px, parcours clavier), puis intégration avec la session 07 en résolvant le conflit attendu sur `tests/test_extension_points.py` en gardant le cas `web` de la session 06 et le cas `bookings` de la session 07.
