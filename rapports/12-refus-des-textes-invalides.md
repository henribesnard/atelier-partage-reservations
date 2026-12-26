# Rapport — Session 12 : Refus des textes invalides reçus par l'API

## État à la fin de la session

**Terminée** (passe n° 1). Les retours 1 et 7 de la livraison 1 sont corrigés : un texte reçu par l'API qui contient un caractère de contrôle, un demi-caractère de substitution isolé ou un octet UTF-8 invalide est refusé par `400 invalid_text`, jamais accepté tel quel ni transformé en `500`.

`python -m pytest -q` dans le conteneur (Python 3.12.16, FastAPI 0.168.5, Starlette 1.11.2, pydantic 2.14.4) : **874 réussis, 0 échec** (670 avant la session, 204 nouveaux dans `tests/test_text_rules.py`). `tests/test_specification.py` : 3 réussis.

## Ce qui a été fait

- `app/text_rules.py` (nouveau) : règle des hypothèses Q1 et Q8.
  - `is_valid_text(value, multiline=False)` : fonction pure ; refuse U+0000–U+001F, U+007F–U+009F (catégorie `Cc`) et U+D800–U+DFFF ; `multiline=True` admet U+000A, U+000D et U+0009.
  - `find_invalid_payload_text` / `check_payload_texts` : parcours d'un corps JSON décodé (clés comprises, listes comprises) ; le second sert de validateur pydantic `mode="before"` et lève l'erreur `invalid_text` avec le champ en contexte.
  - `find_invalid_body` (corps non UTF-8), `find_invalid_url_text` (chemin et chaîne de requête lus en octets, `%XX` décodés, UTF-8 strict), `invalid_text_error(location)` (`ApiError(400, "invalid_text", …)`).
  - `InvalidTextMiddleware` : intergiciel ASGI qui lit `raw_path` et `query_string` en octets et note l'emplacement fautif dans la portée de la requête.
- `app/errors.py` : `install_error_handlers` pose `InvalidTextMiddleware` (à l'intérieur d'`InternalErrorMiddleware`) ; le gestionnaire des erreurs de validation traduit les erreurs pydantic `invalid_text` (et `string_unicode`) en `400 invalid_text` avec `details` = `[{"location": "body.<champ>", "type": "invalid_text"}]`, prioritaire sur les autres erreurs du corps.
- `app/auth.py` :
  - `ProtectedRoute` refuse par `invalid_text` une requête marquée par l'intergiciel ou dont le corps n'est pas de l'UTF-8, **après** le contrôle d'accès (`401`, puis `403 csrf_invalid`, puis `403 forbidden`), ce qui garde l'ordre documenté dans `docs/API.md`. Les routes sans contrôle d'accès (connexion) passent aussi par ce contrôle.
  - `POST /auth/login` : corps décodé en UTF-8 strict (sinon `invalid_text`), puis contrôle de tous les textes du JSON **avant** toute autre validation et toute recherche du compte : réponse identique que le compte existe ou non, aucune session créée.
- `app/resources.py` (`ResourceCreate`) et `app/bookings.py` (`BookingCreate`) : validateur `model_validator(mode="before")` ; seuls `description` et `note` admettent saut de ligne, retour chariot et tabulation. Contrôle fait sur la valeur brute, avant le rognage : un caractère que `str.strip` enlèverait (U+0085, U+001C…) est refusé et non rogné en silence.
- `tests/test_text_rules.py` (nouveau, 204 tests) : fonctions pures, reproduction des retours 1 et 7, tous les champs texte des trois routes `POST` × 5 caractères, saut de ligne / retour chariot / tabulation, corps `0xFF`, paramètres de requête et segments de chemin, ordre des contrôles d'accès, aucun nettoyage silencieux, noms accentués et non latins, absence de `500`, intergiciel.
- `tests/test_auth.py` : **test existant adapté** (voir « Écarts »).
- `docs/API.md` : code `invalid_text` dans le tableau des codes, nouvelle section « Textes invalides (`invalid_text`) » (caractères refusés, champs et emplacements, exemple), lignes `invalid_text` dans les tableaux d'erreurs des routes concernées, règle des champs `note` et `description`.

### Test de reproduction : avant / après

Les deux tests de reproduction (critères 1 et 2), copiés à l'identique hors import du nouveau module, ont été exécutés sur `main` (`5d59d45`, arbre de travail séparé) puis sur la branche.

Sur `main` (échec) :

```
E       AssertionError: {"id":1,"start":"2030-01-20T10:00:00+01:00","end":"2030-01-20T10:30:00+01:00","status":"confirmee","note":"a\u0000b","resources":[{"id":1,"name":"Salle Démo Azur","type":"salle"}],"created_at":"2030-01-15T10:00:00+01:00"}
E       assert 201 == 400
E           AssertionError: {"erreur":{"code":"internal_error","message":"Erreur interne du serveur.","correlation_id":"…"}}
E           assert 500 == 400
2 failed, 1 warning in 0.29s
```

Sur la branche (succès) :

```
$ python -m pytest -q tests/test_text_rules.py -k retour
2 passed, 202 deselected, 1 warning in 0.37s
```

(`tests/test_text_rules.py` entier ne se charge pas sur `main` : `app.text_rules` n'y existe pas.)

## Critères d'acceptation

| Critère | Atteint | Preuve |
| --- | --- | --- |
| 1 | oui | `test_retour_1_note_with_nul_is_refused` : `400 invalid_text`, `details` `body.note`, nombre de lignes `booking` inchangé ; échec sur `main` (`201`), succès sur la branche |
| 2 | oui | `test_retour_7_login_with_lone_surrogate_is_refused` (corps identiques pour `membre1\ud800` et un compte inconnu, aucune ligne `user_session`, pas de cookie) et `test_login_is_checked_before_account_lookup` ; échec sur `main` (`500`) |
| 3 | oui | `test_login_fields_refuse_invalid_text` (2 champs × 5), `test_resource_fields_refuse_invalid_text` (4 × 5), `test_booking_fields_refuse_invalid_text` (3 × 5) : `400`, code `invalid_text`, message français ; `test_no_internal_error_on_any_invalid_text` avec `raise_server_exceptions=False` : aucun `500` |
| 4 | oui | `test_line_characters_accepted_in_note`, `test_line_characters_accepted_in_description` (`201`, relu par la réponse et par `GET`) ; `test_line_characters_refused_in_other_fields` (`login`, `password`, `type`, `name`, `usage_info`, `start`, `end`) |
| 5 | oui | `test_non_utf8_body_is_refused_on_login`, `…_on_resources` (3 corps), `…_on_bookings` ; vérifié aussi sous `uvicorn` réel (voir ci-dessous) |
| 6 | oui | `test_invalid_query_parameter_is_refused` (6 adresses × `%00`/`%FF`/`%ED%A0%80`, administrateur et membre, sur `/availability`, `/resources`, `/bookings`) ; `test_invalid_path_segment_is_refused` (`%FF`, `%00`, `%ED%A0%80` sur `/resources/{id}/archive` et `/bookings/{id}/cancel`) |
| 7 | oui | `test_valid_texts_are_read_back_as_sent` (nom, description, `usage_info`, note relus à l'identique, hors rognage), `test_refused_texts_add_no_row`, `test_strippable_control_character_at_edge_is_refused`, comptes de lignes vérifiés dans chaque test paramétré |
| 8 | oui | `test_accented_and_non_latin_names_are_accepted` : `Atelier vélo`, `Salle 東`, `Imprimante 3D 🖨` → `201`, relus par `GET /resources` |
| 9 | oui | `grep -c invalid_text docs/API.md` → 17 (section « Textes invalides », tableaux des routes) ; `tests/test_auth.py`, `tests/test_resources.py`, `tests/test_bookings_create.py` verts, aucune assertion retirée |
| 10 | oui (local) | `python -m pytest -q` : 874 réussis ; `tests/test_specification.py` vert ; rapport poussé ; CI GitHub lue par l'API des check-runs sur la pull request, artefact `junit` publié par la CI existante mais non consultable depuis le conteneur |

Vérification complémentaire sous `python -m uvicorn app.main:app --host 127.0.0.1 --port 8765` (base temporaire, client `http.client`) : `GET /resources?type=%ED%A0%80`, `GET /bookings?status=%00`, `GET /availability?start=%FF&end=x`, `POST /resources/%FF/archive`, `POST /bookings/%FF/cancel`, corps `0xFF` sur `POST /resources` et `\ud800` sur `POST /auth/login` → `400 invalid_text` ; `GET /resources?type=%FF` sans session → `401` ; aucune trace dans le journal du serveur.

## Écarts par rapport au prompt de session

- **Test existant adapté** : `tests/test_auth.py::test_login_rejects_non_json_or_malformed_body` attendait `invalid_request` pour le corps `b"\xff\xfe"` (non UTF-8). Le critère 5 impose `invalid_text` : la paramétrisation reçoit un troisième paramètre `code` (`invalid_text` pour ce seul cas, `invalid_request` pour les onze autres). Aucune assertion retirée (`400`, code, absence de cookie).
- Contrôle d'accès avant `invalid_text` : l'intergiciel se contente de marquer la requête ; le refus est prononcé par `ProtectedRoute` après la session, le jeton anti-CSRF et le rôle, pour respecter l'ordre déjà documenté (« un corps invalide ne change jamais un refus d'accès en `400` »). Le critère 6 est formulé avec une session valide et le jeton : il est atteint. Conséquence : un visiteur sans session reçoit `401`, un membre sur une route d'administrateur `403`.
- `GET /resources?include_archived=true%FF` par un membre renvoie `400 invalid_text` et non `403` : la valeur n'étant pas lisible, elle ne vaut pas `true`.

## Non vérifié / hypothèses

- Hypothèses Q1 et Q8 de `sessions/critique.yaml` appliquées (aucune décision plus récente dans `decisions/`).
- Une adresse `/api/v1/…` qui ne correspond à aucune route renvoie `404` même si elle contient `%FF` : la règle vise les routes existantes.
- Le contrôle porte sur le corps de toute route `ProtectedRoute`, quel que soit son `Content-Type` (un formulaire non UTF-8 envoyé à la connexion reçoit aussi `invalid_text`).
- Résultat de la CI GitHub et contenu de l'artefact `junit` : lus seulement par l'API des check-runs (journaux et artefacts non joignables depuis le conteneur).

## Problèmes rencontrés

- Les dépendances n'étaient pas installées dans le conteneur : `python -m pip install -r requirements-dev.txt` depuis PyPI.
- `curl` vers `127.0.0.1` passe par le mandataire de sortie du conteneur et est refusé : la vérification sous `uvicorn` a été faite avec `http.client` de Python.

## Prochaine étape

Recette de la session 12. La session 13 complètera `app/text_rules.py` par la règle du nom « visible » ; la session 15 traitera le contenu du journal d'erreur interne.
