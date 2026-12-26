# API — Atelier partagé

## Conventions

- **Préfixe** : toutes les routes sont sous `/api/v1`.
- **Format** : requêtes et réponses en JSON (UTF-8).
- **Dates** : ISO 8601. Les instants sont stockés en UTC et présentés dans le fuseau `Europe/Paris`.
- **Écoute** : le serveur écoute uniquement sur `127.0.0.1` (`python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`).
- La documentation interactive (`/docs`, `/redoc`, `/openapi.json`) est désactivée : elle chargerait des fichiers depuis un service externe.
- La matrice de traçabilité exigences → tests → sessions est dans [`TRACABILITE.md`](TRACABILITE.md).

## Format d'erreur

Toute erreur a le corps suivant :

```json
{
  "erreur": {
    "code": "invalid_request",
    "message": "Requête invalide : un paramètre ou le corps de la requête est incorrect.",
    "details": [{"location": "query.limit", "type": "int_parsing"}]
  }
}
```

- `code` : code machine stable, en anglais.
- `message` : message lisible, en français.
- `details` : facultatif. Pour une erreur de validation, la liste des champs fautifs (`location`) et du type d'erreur (`type`) ; la valeur reçue n'est jamais renvoyée.
- `correlation_id` : présent seulement pour une erreur interne.

### Codes HTTP (spécification § 7)

| HTTP | `code` par défaut | Cas |
| --- | --- | --- |
| `400` | `invalid_request` | Intervalle ou champ invalide, paramètre manquant, JSON mal formé. Jamais `422`. |
| `400` | `invalid_text` | Texte reçu contenant un caractère de contrôle, un caractère Unicode incomplet ou un octet qui n'est pas de l'UTF-8 (voir « Textes invalides »). |
| `401` | `unauthorized` | Session absente ou invalide. Les routes d'authentification et les routes protégées précisent ce code (voir « Authentification et sessions »). |
| `403` | `forbidden` | Rôle insuffisant. Voir aussi `csrf_invalid`. |
| `404` | `not_found` | Ressource, réservation ou route inconnue. |
| `405` | `method_not_allowed` | Méthode non prise en charge par la route (en-tête `Allow` fourni). |
| `409` | `conflict` | Conflit de disponibilité ou état incompatible. |
| `500` | `internal_error` | Erreur imprévue. |

Les routes métier peuvent renvoyer un `code` plus précis (par exemple pour un `409`) via l'exception `app.errors.ApiError(status_code, code, message, details=None)`.

### Textes invalides (`invalid_text`)

Tout texte reçu par l'API est contrôlé avant les autres validations. Est refusé par `400` et le code `invalid_text` :

- tout caractère de contrôle de la catégorie Unicode `Cc` : U+0000 à U+001F et U+007F à U+009F (NUL, échappement U+001B, suppression U+007F, passage à la ligne U+0085…) ;
- tout demi-caractère de substitution isolé, U+D800 à U+DFFF (par exemple l'échappement JSON `"\ud800"`) ;
- tout octet qui n'est pas de l'UTF-8 valide (`0xFF`, ou la suite `0xED 0xA0 0x80`), dans le corps ou dans l'adresse.

Seuls `note` (`POST /api/v1/bookings`) et `description` (`POST /api/v1/resources`) admettent le saut de ligne (U+000A), le retour chariot (U+000D) et la tabulation (U+0009). Partout ailleurs, ces trois caractères sont refusés comme les autres.

Champs concernés :

| Emplacement | Routes | `details[].location` |
| --- | --- | --- |
| Corps JSON : chaque champ texte, nom de champ compris, et le corps entier s'il n'est pas de l'UTF-8 | `POST /api/v1/auth/login` (`login`, `password`), `POST /api/v1/resources` (`type`, `name`, `description`, `usage_info`), `POST /api/v1/bookings` (`start`, `end`, `note`) | `body.<champ>` (par exemple `body.note`), `body.<champ>.<rang>` pour un élément de liste, `body` pour un nom de champ ou un corps non UTF-8 |
| Paramètres de requête, après décodage des `%XX` (nom ou valeur) | toutes les routes `/api/v1` (`GET /availability`, `GET /resources`, `GET /bookings`…) | `query.<paramètre>`, ou `query` si le nom du paramètre est lui-même invalide |
| Segments de chemin, après décodage des `%XX` | toutes les routes `/api/v1` (`POST /resources/{id}/archive`, `POST /bookings/{id}/cancel`…) | `path` |

```json
{
  "erreur": {
    "code": "invalid_text",
    "message": "Texte invalide : un champ contient un caractère de contrôle, un caractère Unicode incomplet ou un octet qui n'est pas de l'UTF-8.",
    "details": [{"location": "body.note", "type": "invalid_text"}]
  }
}
```

- Rien n'est nettoyé en silence : un texte accepté est enregistré et relu tel qu'envoyé, hors rognage des espaces de début et de fin des champs qui le prévoient. Un texte refusé n'ajoute aucune ligne en base.
- Le message ne recopie jamais la valeur reçue ; `details` ne cite que l'emplacement.
- L'ordre des contrôles d'accès est inchangé : session (`401`), jeton anti-CSRF et rôle (`403`), puis `400 invalid_text`. Sur `POST /api/v1/auth/login`, le contrôle a lieu avant toute recherche du compte : la réponse est la même que le compte existe ou non, et aucune session n'est créée.
- Lorsque le corps contient à la fois un texte invalide et une autre erreur, seule l'erreur `invalid_text` est renvoyée.
- Les lettres accentuées, les écritures non latines et les émojis restent acceptés (`Atelier vélo`, `Salle 東`, `Imprimante 3D 🖨`).

Pour les développeurs : la règle est dans `app/text_rules.py`. Un modèle de corps l'applique par un validateur `model_validator(mode="before")` qui appelle `check_payload_texts(data, multiline_fields=…)` ; l'intergiciel `InvalidTextMiddleware` (posé par `install_error_handlers`) lit `raw_path` et `query_string` en octets et `app.auth.ProtectedRoute` refuse la requête marquée, ou dont le corps n'est pas de l'UTF-8, après le contrôle d'accès.

### Erreur interne

```json
{
  "erreur": {
    "code": "internal_error",
    "message": "Erreur interne du serveur.",
    "correlation_id": "3f2b0c6e9d4a4f1e8b7a6c5d4e3f2a1b"
  }
}
```

Les détails techniques ne sont écrits que dans le journal local (journaliseur `app.errors`), en un seul enregistrement de niveau `ERROR` :

- **Contenu** : le même `correlation_id` que la réponse ; la méthode et le chemin de la requête, sans chaîne de requête ; le nom qualifié du type de l'exception, puis celui de chacune de ses causes chaînées (`raise … from …` ou exception levée pendant le traitement d'une autre) ; pour chacune, la pile réduite au fichier, au numéro de ligne et à la fonction de chaque cadre.
- **Exclu** : le message de toute exception (cause comprise), ses arguments, les variables locales, la ligne de code source (elle peut contenir une valeur littérale), les en-têtes (donc ni cookie), la chaîne de requête et le corps. L'enregistrement ne porte ni `exc_info` ni `stack_info` : aucune trace (`Traceback`) n'est formatée.

Exemple d'enregistrement (chemins abrégés, numéros de ligne indicatifs) :

```text
Erreur interne correlation_id=3f2b0c6e9d4a4f1e8b7a6c5d4e3f2a1b POST /api/v1/bookings
exception=RuntimeError
  …/app/errors.py:232 __call__
  …
  …/app/bookings.py:175 _insert_link
```

Si l'exception survient alors que la réponse a déjà commencé (réponse envoyée en flux), le code `500` ne peut plus être envoyé : l'enregistrement est le même, avec la mention « réponse déjà commencée, interrompue », l'exception n'est pas relancée et le serveur ferme la connexion de la réponse restée inachevée.

## Routes

La liste ci-dessous est exhaustive : ce sont exactement les routes servies sous `/api/v1` par `app.main:app` (les pages de l'interface et les fichiers statiques ne sont pas sous ce préfixe). Le test `tests/test_acceptance.py::test_api_doc_lists_every_api_v1_route_of_the_app` compare les routes réellement servies (schéma OpenAPI de l'application) aux titres `###` de cette section : toute route ajoutée ou retirée doit être documentée ici pour garder la suite verte.

### `GET /api/v1/health`

Accès : sans session. État de disponibilité, sans aucune donnée utilisateur.

Réponse `200` :

```json
{"status": "ok"}
```

## Authentification et sessions

### Cookie de session

- Nom : `atelier_session`. Attributs : `HttpOnly`, `SameSite=Strict`, `Path=/`, sans `Max-Age` (cookie de navigation).
- **L'attribut `Secure` n'est pas posé** : le service est local et servi en HTTP sur `127.0.0.1` ; un navigateur ignorerait un cookie `Secure` reçu en HTTP. La v1 n'est pas destinée à être exposée sur un réseau.
- La valeur est un jeton aléatoire (`secrets.token_urlsafe(32)`). La base (`user_session.token_hash`) ne stocke que son empreinte SHA-256 ; le jeton en clair n'est ni stocké ni journalisé.
- Une session expire après **8 heures sans activité**. Chaque requête authentifiée met à jour `user_session.last_seen_at`. Une session expirée est supprimée et reçoit `401`.

### Jeton anti-CSRF (`X-CSRF-Token`)

- La connexion renvoie un `csrf_token` propre à la session ; `GET /api/v1/auth/me` le renvoie aussi (utile après un rechargement de page, le cookie n'étant pas lisible en JavaScript).
- Toute requête authentifiée qui modifie l'état (`POST`, `PUT`, `PATCH`, `DELETE`) doit porter l'en-tête `X-CSRF-Token` avec cette valeur exacte ; sinon `403` code `csrf_invalid`. Le jeton n'est accepté ni dans le corps ni dans la chaîne de requête.
- La route de connexion n'exige pas ce jeton, mais n'accepte que le type `application/json`, qu'un formulaire d'un autre site ne peut pas envoyer sans autorisation préalable du navigateur.

### Codes d'erreur d'authentification

| HTTP | `code` | Cas |
| --- | --- | --- |
| `400` | `invalid_request` | Connexion : type de contenu autre que `application/json`, JSON mal formé, `login` ou `password` absent ou non textuel. |
| `401` | `invalid_credentials` | Connexion : identifiant inconnu ou mauvais mot de passe (même message dans les deux cas). |
| `401` | `not_authenticated` | Route protégée : cookie absent, inconnu, session expirée ou fermée. |
| `403` | `csrf_invalid` | Requête authentifiée modifiant l'état sans `X-CSRF-Token` valide. |
| `403` | `forbidden` | Route réservée à l'administrateur appelée par un membre. |

Ordre des contrôles d'une route protégée : session (`401`), puis jeton anti-CSRF (`403 csrf_invalid`), puis rôle (`403 forbidden`), puis validation des paramètres et du corps (`400`). Un corps invalide ou mal formé ne change donc jamais un refus d'accès en `400`.

### Pour les routes protégées (développeurs)

- Dépendances FastAPI de `app.auth` : `current_user` (renvoie un `CurrentUser` : `id`, `login`, `display_name`, `role`, `is_admin`) et `require_admin`. Chaque route protégée les déclare elle-même.
- Tout routeur qui porte des routes protégées est créé avec `APIRouter(..., route_class=app.auth.ProtectedRoute)` : c'est ce qui fait passer le contrôle d'accès avant la validation du corps.
- L'horloge des sessions est injectable : `create_app(clock=...)`, une fonction sans argument qui renvoie un instant UTC.

### `POST /api/v1/auth/login`

Accès : sans session. En-tête `Content-Type: application/json` obligatoire.

Corps :

```json
{"login": "membre1", "password": "…"}
```

Réponse `200`, avec l'en-tête `Set-Cookie: atelier_session=…; HttpOnly; Path=/; SameSite=strict` :

```json
{
  "user": {"id": 1, "login": "membre1", "display_name": "Camille Démo", "role": "membre"},
  "csrf_token": "…"
}
```

`role` vaut `membre` ou `administrateur`. Erreurs : `400 invalid_request`, `400 invalid_text` (caractère de contrôle, y compris saut de ligne et tabulation, ou caractère Unicode incomplet dans `login` ou `password`, corps non UTF-8 ; contrôlé avant toute recherche du compte), `401 invalid_credentials`.

### `GET /api/v1/auth/me`

Accès : session valide. Réponse `200` : même corps que la connexion (`user` et `csrf_token`). Erreur : `401 not_authenticated`.

### `POST /api/v1/auth/logout`

Accès : session valide et en-tête `X-CSRF-Token`. Supprime la session en base et efface le cookie (`Max-Age=0`). Réponse `204` sans corps ; l'ancien cookie reçoit ensuite `401`. Erreurs : `401 not_authenticated`, `403 csrf_invalid`.

## Ressources

Une ressource est une salle (`salle`) ou un équipement (`equipement`). Toutes les routes ci-dessous exigent une session valide ; les routes `POST` exigent en plus l'en-tête `X-CSRF-Token` et le rôle `administrateur`. Le rôle est toujours lu dans la session, jamais dans le corps ni dans un en-tête : un membre qui ajoute `"role": "administrateur"` au corps ou un en-tête inventé reçoit `403` (AC-09).

Représentation d'une ressource (identique dans les trois routes) :

```json
{
  "id": 1,
  "type": "salle",
  "name": "Salle Démo Azur",
  "description": "Grande salle fictive pour les réunions et ateliers collectifs.",
  "capacity": 20,
  "usage_info": "Rez-de-chaussée fictif, accès de plain-pied, tableau blanc fixe.",
  "status": "active"
}
```

- `capacity` : entier ≥ 1 ou `null` ; purement informative.
- `usage_info` : informations d'usage d'une salle, ou `null` (toujours `null` pour un équipement).
- `status` : `active` ou `archivee`. Une ressource archivée n'est jamais supprimée : ses réservations et leurs liaisons restent en base (RG-09).

### `GET /api/v1/resources`

Accès : session valide (membre ou administrateur). Pas de jeton anti-CSRF.

Paramètres de requête, tous facultatifs :

| Paramètre | Valeurs | Effet |
| --- | --- | --- |
| `type` | `salle` ou `equipement` | Ne renvoie que ce type. |
| `include_archived` | booléen (`true` / `false`) | `true` ajoute les ressources `archivee`. Réservé à l'administrateur. |

Tout autre paramètre est refusé (`400`).

Réponse `200` : ressources triées par type, puis nom, puis identifiant. Sans `include_archived=true`, seules les ressources `active` sont renvoyées.

```json
{"resources": [{"id": 1, "type": "salle", "name": "Salle Démo Azur", "…": "…", "status": "active"}]}
```

| HTTP | `code` | Cas |
| --- | --- | --- |
| `400` | `invalid_request` | `type` autre que `salle` ou `equipement`, `include_archived` non booléen, paramètre inconnu. |
| `400` | `invalid_text` | Paramètre de requête contenant un caractère de contrôle ou un octet non UTF-8 (`details` : `query.type`…). |
| `401` | `not_authenticated` | Session absente, expirée ou invalide. |
| `403` | `forbidden` | `include_archived=true` demandé par un membre. |

### `POST /api/v1/resources`

Accès : administrateur, en-tête `X-CSRF-Token`. Crée une ressource `active`.

Corps JSON (aucun autre champ n'est accepté) :

| Champ | Obligatoire | Règle |
| --- | --- | --- |
| `type` | oui | `salle` ou `equipement`. |
| `name` | oui | Texte, rogné ; 1 à 100 caractères après rognage ; au moins un caractère **visible** : lettre, chiffre, ponctuation ou symbole Unicode (catégories `L*`, `N*`, `P*`, `S*`). Un nom vide ou fait uniquement d'espaces, de caractères de format (U+200B à U+200D, U+2060, U+FEFF), de marques combinantes seules (U+0301) ou d'autres caractères sans glyphe est refusé (`name_empty`). |
| `description` | oui | Texte, rogné ; 1 000 caractères au plus après rognage (peut être vide). Saut de ligne, retour chariot et tabulation admis ; tout autre caractère de contrôle refusé (`invalid_text`). |
| `capacity` | non | Entier JSON ≥ 1, ou `null`. Ni décimal (`2.0`), ni texte (`"4"`), ni booléen. |
| `usage_info` | non | Salle uniquement. Texte, rogné ; 500 caractères au plus ; vide après rognage, il est enregistré à `null`. Toute valeur non `null` sur un `equipement` est refusée. |

Exemple :

```json
{"type": "equipement", "name": "Perceuse fictive", "description": "Démonstration"}
```

Réponse `201` : la ressource créée (représentation ci-dessus, `status` `active`).

| HTTP | `code` | Cas |
| --- | --- | --- |
| `400` | `invalid_request` | JSON mal formé ou non objet, champ manquant, inconnu (`role`, `status`, `id`…) ou de mauvais type, nom vide, sans caractère visible ou trop long, description ou `usage_info` trop longue, `usage_info` sur un équipement, capacité non entière ou inférieure à 1. `details` indique le champ (`body.name`…) et le type d'erreur (`name_empty`, `name_too_long`, `description_too_long`, `usage_info_too_long`, `usage_info_not_allowed`, `capacity_out_of_range`, `int_type`, `extra_forbidden`, `missing`…). |
| `400` | `invalid_text` | Caractère de contrôle ou caractère Unicode incomplet dans `type`, `name`, `usage_info` ou un nom de champ, caractère de contrôle autre que saut de ligne, retour chariot et tabulation dans `description`, corps non UTF-8 (voir « Textes invalides »). Passe avant toute autre erreur du corps. |
| `401` | `not_authenticated` | Session absente, expirée ou invalide. |
| `403` | `csrf_invalid` | En-tête `X-CSRF-Token` absent ou faux. |
| `403` | `forbidden` | Appel par un membre, quel que soit le corps envoyé. |

### `POST /api/v1/resources/{id}/archive`

Accès : administrateur, en-tête `X-CSRF-Token`. Sans corps.

Passe la ressource à `status` `archivee` et enregistre l'instant d'archivage (`archived_at`, UTC, non renvoyé). Rien n'est supprimé : les réservations qui la référencent et leurs liaisons restent en base.

Réponse `200` : la ressource archivée (représentation ci-dessus, `status` `archivee`).

| HTTP | `code` | Cas |
| --- | --- | --- |
| `400` | `invalid_request` | `id` non entier. |
| `400` | `invalid_text` | Segment de chemin contenant un caractère de contrôle ou un octet non UTF-8 (`/resources/%FF/archive`) ; `details` : `path`. |
| `401` | `not_authenticated` | Session absente, expirée ou invalide. |
| `403` | `csrf_invalid` | En-tête `X-CSRF-Token` absent ou faux. |
| `403` | `forbidden` | Appel par un membre (avant tout contrôle d'existence). |
| `404` | `resource_not_found` | Aucune ressource avec cet identifiant. |
| `409` | `resource_already_archived` | Ressource déjà archivée ; `archived_at` n'est pas modifié. |

Le désarchivage et la modification d'une ressource ne font pas partie de la v1 actuelle.

## Disponibilité

### Lecture des dates et heures

Les dates reçues en paramètre suivent l'ISO 8601 : `AAAA-MM-JJTHH:MM` ou `AAAA-MM-JJTHH:MM:SS`, suivi ou non d'un décalage (`Z`, `+02:00`, `-05:00`…).

- **Avec décalage**, l'instant est pris tel quel.
- **Sans décalage**, c'est une heure locale de Paris (`Europe/Paris`) : `2030-03-31T10:00` désigne `2030-03-31T08:00:00+00:00` (heure d'été).
- Une heure locale qui n'existe pas (heure sautée au passage à l'heure d'été, par exemple `2030-03-31T02:30`) est refusée. Une heure locale répétée au passage à l'heure d'hiver désigne sa première occurrence (en `+02:00`).
- Date seule, fractions de seconde, espace à la place du `T` et autres formes sont refusés : `400` code `invalid_datetime`, avec `details` qui indique le paramètre (`query.start` ou `query.end`). La valeur reçue n'est pas renvoyée.

Les instants renvoyés sont en ISO 8601 avec le décalage de Paris : `+01:00` en hiver, `+02:00` en été (`2030-06-03T08:00:00+02:00`).

### `GET /api/v1/availability`

Accès : session valide (membre ou administrateur). Pas de jeton anti-CSRF.

Renvoie les ressources `active` et, pour chacune, les intervalles occupés par des réservations `confirmee` qui chevauchent la période `[start, end)`. Les réservations annulées et les ressources archivées sont ignorées.

Paramètres de requête :

| Paramètre | Obligatoire | Valeurs | Effet |
| --- | --- | --- | --- |
| `start` | oui | date et heure (voir ci-dessus) | Début de la période, inclus. |
| `end` | oui | date et heure | Fin de la période, exclue. Postérieure à `start`, 31 jours au plus après lui (31 jours exactement acceptés). |
| `type` | non | `salle` ou `equipement` | Ne renvoie que ce type. |
| `resource_ids` | non | entiers séparés par des virgules (`1,2`) | Ne renvoie que ces ressources. Espaces autour des virgules et doublons tolérés. Chaque identifiant doit désigner une ressource `active`. |

`type` et `resource_ids` se combinent : seules les ressources qui satisfont les deux sont renvoyées. Tout autre paramètre est refusé (`400`).

Une période passée reste consultable. Les bornes sont semi-ouvertes (RG-03) : une réservation `[11:30, 12:00)` n'apparaît pas dans la période `[12:00, 14:00)`, ni une réservation `[14:00, 14:30)`. Une réservation qui chevauche une borne de la période est renvoyée avec ses bornes complètes.

Exemple : `GET /api/v1/availability?start=2030-06-03T08:00&end=2030-06-03T22:00&type=salle`

Réponse `200` :

```json
{
  "start": "2030-06-03T08:00:00+02:00",
  "end": "2030-06-03T22:00:00+02:00",
  "now": "2030-06-03T10:15:00+02:00",
  "resources": [
    {
      "id": 1,
      "name": "Salle Démo Azur",
      "type": "salle",
      "busy": [
        {"start": "2030-06-03T10:00:00+02:00", "end": "2030-06-03T10:30:00+02:00"}
      ]
    },
    {"id": 2, "name": "Salle Démo Bruyère", "type": "salle", "busy": []}
  ]
}
```

- `start`, `end` : la période demandée, en heure de Paris.
- `now` : l'instant courant selon l'horloge du serveur, au moment de la réponse, en ISO 8601 avec le décalage de Paris, à la seconde (fractions de seconde tronquées). Il est donné quelle que soit la période demandée, même passée ou future. C'est l'heure de référence de l'interface (session 16, retour 4) : un créneau dont le début est strictement antérieur à `now` est affiché « Passé », qu'il soit occupé ou non, et n'est pas proposé à la réservation ; un créneau qui commence exactement à `now` reste réservable, comme l'accepte `POST /api/v1/bookings` (`slot_in_past` seulement si le début est antérieur à l'instant du serveur).
- `resources` : triées comme `GET /resources` (type, puis nom, puis identifiant). Chaque ressource porte uniquement `id`, `name`, `type` et `busy`.
- `busy` : intervalles occupés, triés par début ; liste vide si la ressource est libre sur toute la période. Tout le reste de la période est libre.

La réponse ne révèle jamais qui a réservé ni la note de la réservation (RG-06) : aucune clé `user`, `user_id`, `login`, `display_name` ni `note`.

| HTTP | `code` | Cas |
| --- | --- | --- |
| `400` | `invalid_request` | `start` ou `end` absent, `type` autre que `salle` ou `equipement`, `resource_ids` mal formé (vide, non entier, négatif…) avec `details` sur `query.resource_ids`, paramètre inconnu. |
| `400` | `invalid_text` | Paramètre de requête contenant un caractère de contrôle ou un octet non UTF-8 (`details` : `query.start`…). |
| `400` | `invalid_datetime` | `start` ou `end` illisible ou heure locale inexistante. |
| `400` | `invalid_interval` | `end` antérieur ou égal à `start`. |
| `400` | `period_too_long` | Période de plus de 31 jours. |
| `401` | `not_authenticated` | Session absente, expirée ou invalide (avant tout contrôle des paramètres). |
| `404` | `resource_not_found` | Un identifiant de `resource_ids` est inconnu ou désigne une ressource archivée. |

### Règles de créneau (développeurs)

Le module `app.timeslots` centralise les règles horaires ; la création de réservation (session 07) les réutilise.

- `parse_instant(value, field)` : lit une date et heure selon les règles ci-dessus et la renvoie en UTC (`400 invalid_datetime` sinon).
- `validate_slot(start, end, now)` : vérifie un créneau de réservation et renvoie ses bornes en UTC. Toute durée de 30 minutes à 14 heures est acceptée, par pas de 30 minutes, début et fin le même jour civil de Paris (session 18, retour 10 : `08:00–22:00` est accepté). Contrôles, dans cet ordre, chacun avec `400` et son code :

  | `code` | Cas |
  | --- | --- |
  | `invalid_interval` | Fin antérieure ou égale au début. |
  | `invalid_duration` | Début et fin qui ne tombent pas le même jour civil, heure de Paris (par exemple 21:30 puis 08:00 le lendemain). C'est le seul cas de ce code (session 18, retour 10). |
  | `slot_not_aligned` | Une borne n'est pas sur une heure pile ou une demi-heure (secondes comprises). |
  | `outside_opening_hours` | Début avant 08 h 00 ou fin après 22 h 00, heure de Paris, le jour du début. `21:30–22:00` est accepté. |
  | `slot_in_past` | Début antérieur à `now` (un début égal à `now` est accepté). |

- `validate_period(start, end)` : période de consultation (`invalid_interval`, `period_too_long`).
- `get_now` : dépendance FastAPI qui renvoie l'instant courant en UTC selon l'horloge injectée (`create_app(clock=...)`) ; remplaçable en test par `app.dependency_overrides[get_now]`.
- `format_paris(moment)` : ISO 8601 en heure de Paris avec décalage.

## Réservations

### `POST /api/v1/bookings`

Accès : session valide (membre ou administrateur), en-tête `X-CSRF-Token`. Un administrateur réserve pour lui-même avec cette même route. L'auteur de la réservation est toujours l'utilisateur de la session, jamais une valeur du corps.

Crée une réservation `confirmee`, immédiatement, pour une à dix ressources sur un créneau d'une ou plusieurs demi-heures consécutives du même jour (RG-02 à RG-05). La demande est enregistrée pour toutes les ressources ou pour aucune.

Corps JSON (aucun autre champ n'est accepté) :

| Champ | Obligatoire | Règle |
| --- | --- | --- |
| `resource_ids` | oui | Liste de 1 à 10 entiers JSON distincts (ni texte, ni décimal, ni booléen). |
| `start` | oui | Date et heure du début (voir « Lecture des dates et heures »). |
| `end` | oui | Date et heure de la fin. |
| `note` | non | Texte ou `null`, rogné ; 500 caractères au plus après rognage ; vide après rognage, il est enregistré à `null`. Texte brut, jamais interprété comme HTML. Saut de ligne, retour chariot et tabulation admis ; tout autre caractère de contrôle refusé (`invalid_text`). |

Le créneau suit les règles de `validate_slot` (voir « Règles de créneau ») : une ou plusieurs demi-heures consécutives, de 30 minutes à 14 heures, début et fin le même jour civil de Paris, bornes sur `:00` ou `:30`, entre 08 h 00 et 22 h 00 heure de Paris, début non passé (un début égal à l'instant courant est accepté). Une réservation de plusieurs demi-heures reste une seule réservation (session 18, retour 10) : elle est refusée en entier (`409 booking_conflict`) si une seule de ses demi-heures est déjà prise pour l'une des ressources demandées, s'annule en une fois et apparaît comme un seul intervalle dans `busy` de `GET /api/v1/availability` et comme une seule entrée de `GET /api/v1/bookings`.

Exemple :

```json
{"resource_ids": [1, 4], "start": "2030-06-03T10:00", "end": "2030-06-03T10:30", "note": "Atelier fictif"}
```

Réponse `201` :

```json
{
  "id": 12,
  "start": "2030-06-03T10:00:00+02:00",
  "end": "2030-06-03T10:30:00+02:00",
  "status": "confirmee",
  "note": "Atelier fictif",
  "resources": [
    {"id": 4, "name": "Perceuse Démo n° 1", "type": "equipement"},
    {"id": 1, "name": "Salle Démo Azur", "type": "salle"}
  ],
  "created_at": "2030-06-01T09:15:00+02:00"
}
```

- `start`, `end`, `created_at` : ISO 8601 en heure de Paris avec décalage. En base, les instants sont en UTC.
- `resources` : les ressources réservées, triées par type, puis nom, puis identifiant.

Ordre des contrôles : session et jeton anti-CSRF ; corps ; dates et créneau ; puis, dans une seule transaction `BEGIN IMMEDIATE`, existence des ressources, état archivé, chevauchements et écriture. Les bornes sont semi-ouvertes `[début, fin)` : une réservation `[10:00, 10:30)` ne bloque pas `[10:30, 11:00)`. Seules les réservations `confirmee` bloquent ; une réservation annulée libère le créneau.

| HTTP | `code` | Cas |
| --- | --- | --- |
| `400` | `invalid_request` | JSON mal formé ou non objet, champ manquant, inconnu (`user_id`, `status`…) ou de mauvais type. `details` indique le champ (`body.resource_ids`…) et le type d'erreur : `resource_ids_empty` (liste vide), `resource_ids_duplicate` (identifiant en double), `resource_ids_too_many` (plus de 10), `note_too_long`, `extra_forbidden`, `missing`, `int_type`, `string_type`, `list_type`… La valeur reçue n'est jamais renvoyée. |
| `400` | `invalid_text` | Caractère de contrôle ou caractère Unicode incomplet dans `start`, `end` ou un nom de champ, caractère de contrôle autre que saut de ligne, retour chariot et tabulation dans `note` (retour 1), corps non UTF-8 (voir « Textes invalides »). Passe avant toute autre erreur du corps ; aucune réservation n'est créée. |
| `400` | `invalid_datetime` | `start` ou `end` illisible ou heure locale inexistante (`details` : `body.start` ou `body.end`). |
| `400` | `invalid_interval`, `invalid_duration`, `slot_not_aligned`, `outside_opening_hours`, `slot_in_past` | Règles de créneau (voir « Règles de créneau »). |
| `401` | `not_authenticated` | Session absente, expirée ou invalide (avant tout contrôle du corps). |
| `403` | `csrf_invalid` | En-tête `X-CSRF-Token` absent ou faux (avant tout contrôle du corps). |
| `404` | `resource_not_found` | Un ou plusieurs identifiants ne désignent aucune ressource ; `details` : `{"resource_ids": [...]}` (identifiants inconnus, triés). |
| `409` | `resource_archived` | Une ou plusieurs ressources sont archivées ; `details` : `{"resource_ids": [...]}` (identifiants archivés, triés). |
| `409` | `booking_conflict` | Une ou plusieurs ressources sont déjà réservées sur un créneau qui chevauche ; `details` : `{"resource_ids": [...]}` (identifiants en conflit, triés). Ni nom, ni auteur, ni note de l'autre réservation. |

Après une erreur, aucune réservation ni liaison n'est enregistrée.

### `GET /api/v1/bookings`

Accès : session valide (membre ou administrateur). Pas de jeton anti-CSRF.

Liste les réservations visibles (RG-06, AC-08) : un membre ne reçoit que les siennes ; un administrateur reçoit celles de tous les utilisateurs, y compris celles des ressources archivées (AC-10). Tri par début croissant, puis identifiant croissant. Pagination fixe de 100 réservations par page.

Paramètres de requête, tous facultatifs et combinables (tout autre paramètre est refusé, `400`) :

| Paramètre | Valeurs | Effet |
| --- | --- | --- |
| `resource_id` | entier ≥ 1 | Réservations qui portent sur cette ressource (active ou archivée). |
| `start`, `end` | date et heure (voir « Lecture des dates et heures ») | S'emploient ensemble. Réservations qui chevauchent la période `[start, end)` (bornes semi-ouvertes). `end` postérieur à `start`, 31 jours au plus après lui (31 jours exactement acceptés). |
| `status` | `confirmee` ou `annulee` | Réservations dans cet état. |
| `page` | entier ≥ 1, `1` par défaut | Page demandée. Une page au-delà de la dernière renvoie `items` vide. |

Pour un membre, les filtres ne portent que sur ses propres réservations : filtrer sur une ressource réservée par d'autres renvoie une liste vide.

Exemple : `GET /api/v1/bookings?status=confirmee&page=1`

Réponse `200` (administrateur) :

```json
{
  "items": [
    {
      "id": 12,
      "start": "2030-06-03T10:00:00+02:00",
      "end": "2030-06-03T10:30:00+02:00",
      "status": "confirmee",
      "note": "Atelier fictif",
      "resources": [{"id": 1, "name": "Salle Démo Azur", "type": "salle"}],
      "created_at": "2030-06-01T09:15:00+02:00",
      "cancelled_at": null,
      "user": {"id": 1, "display_name": "Camille Démo"},
      "cancelled_by": null
    }
  ],
  "page": 1,
  "page_size": 100,
  "total": 1
}
```

- `items` : réservations de la page ; `total` : nombre total de réservations correspondant aux filtres ; `page_size` : toujours `100`.
- `start`, `end`, `created_at`, `cancelled_at` : ISO 8601 en heure de Paris avec décalage ; `cancelled_at` vaut `null` pour une réservation `confirmee`.
- `resources` : triées par type, puis nom, puis identifiant.
- `user` (auteur) et `cancelled_by` (qui a annulé, ou `null`) : objets `{"id", "display_name"}`, renvoyés **à l'administrateur seulement**.

| HTTP | `code` | Cas |
| --- | --- | --- |
| `400` | `invalid_request` | Paramètre inconnu, `status` hors `confirmee`/`annulee`, `resource_id` ou `page` non entier ou inférieur à 1, `page` trop grande, `start` sans `end` ou l'inverse. `details` indique le paramètre (`query.status`…). |
| `400` | `invalid_text` | Paramètre de requête contenant un caractère de contrôle ou un octet non UTF-8 (`details` : `query.status`…). |
| `400` | `invalid_datetime`, `invalid_interval`, `period_too_long` | `start` ou `end` illisible, fin non postérieure au début, période de plus de 31 jours. |
| `401` | `not_authenticated` | Session absente, expirée ou invalide (avant tout contrôle des paramètres). |
| `404` | `resource_not_found` | `resource_id` ne désigne aucune ressource. |

### `POST /api/v1/bookings/{id}/cancel`

Accès : session valide (membre ou administrateur), en-tête `X-CSRF-Token`. Pas de corps.

Annule une réservation `confirmee` (RG-07 à RG-09, décisions Q1 et Q3) :

- un membre annule **ses propres** réservations tant qu'elles n'ont pas commencé (l'instant courant, selon l'horloge du serveur, est strictement antérieur au début) ;
- un administrateur annule n'importe quelle réservation, y compris déjà commencée ou terminée ;
- aucune approbation par un tiers.

L'annulation passe la réservation à `annulee` et renseigne `updated_at`, `cancelled_at` (instant de l'annulation) et `cancelled_by` (utilisateur de la session). Rien n'est supprimé : la réservation, son auteur et ses liaisons aux ressources sont conservés (RG-09). Le créneau est libéré : il peut être réservé de nouveau.

Réponse `200` : la réservation annulée, au même format qu'un élément de `items` de `GET /api/v1/bookings` (`user` et `cancelled_by` pour un administrateur seulement).

```json
{
  "id": 12,
  "start": "2030-06-03T10:00:00+02:00",
  "end": "2030-06-03T10:30:00+02:00",
  "status": "annulee",
  "note": "Atelier fictif",
  "resources": [{"id": 1, "name": "Salle Démo Azur", "type": "salle"}],
  "created_at": "2030-06-01T09:15:00+02:00",
  "cancelled_at": "2030-06-02T18:40:00+02:00"
}
```

Ordre des contrôles : session et jeton anti-CSRF ; identifiant ; puis, dans une transaction `BEGIN IMMEDIATE`, existence et visibilité, état, début.

| HTTP | `code` | Cas |
| --- | --- | --- |
| `400` | `invalid_request` | Identifiant non entier (`/bookings/abc/cancel`). |
| `400` | `invalid_text` | Segment de chemin contenant un caractère de contrôle ou un octet non UTF-8 (`/bookings/%FF/cancel`) ; `details` : `path`. |
| `401` | `not_authenticated` | Session absente, expirée ou invalide (avant tout autre contrôle). |
| `403` | `csrf_invalid` | En-tête `X-CSRF-Token` absent ou faux (avant tout autre contrôle). |
| `404` | `booking_not_found` | Identifiant inconnu, ou réservation d'un autre utilisateur visée par un membre : son existence et son état ne sont pas révélés. |
| `409` | `booking_not_confirmed` | Réservation déjà `annulee` (membre auteur ou administrateur). |
| `409` | `booking_started` | Membre : la réservation a commencé ou est terminée. Ne s'applique jamais à un administrateur. |

Seuls l'identifiant de la réservation et celui de l'utilisateur qui annule sont journalisés, jamais la note.

### Atomicité et concurrence (développeurs)

- La vérification et l'écriture se font dans une seule transaction `BEGIN IMMEDIATE` (`app.db.transaction`) : le verrou d'écriture est pris dès l'ouverture, donc deux demandes concurrentes sont sérialisées ; la seconde attend (jusqu'à 5 secondes) puis voit la réservation de la première et reçoit `409`.
- Le déclencheur `booking_resource_no_overlap` (migration 0001) reste le dernier rempart : son erreur `sqlite3.IntegrityError` (`booking_overlap`) est traduite en `409 booking_conflict`, jamais en `500`. Toute autre erreur annule la transaction entière et renvoie `500 internal_error`.
- La note n'est jamais journalisée. Seuls l'identifiant de la réservation, celui de l'auteur et le nombre de ressources le sont après une création.

### Points d'extension

`create_app` appelle, après avoir inclus les routeurs de l'API, `app.bookings.register(app)` puis `app.web.register(app)`. `app.bookings.register` enregistre `POST /api/v1/bookings` (session 07), `GET /api/v1/bookings` et `POST /api/v1/bookings/{id}/cancel` (session 08) ; `app.web.register` reçoit les pages de l'interface (session 06). Aucune des deux ne modifie `app/main.py`.
