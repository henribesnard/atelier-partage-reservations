# API — Atelier partagé

## Conventions

- **Préfixe** : toutes les routes sont sous `/api/v1`.
- **Format** : requêtes et réponses en JSON (UTF-8).
- **Dates** : ISO 8601. Les instants sont stockés en UTC et présentés dans le fuseau `Europe/Paris`.
- **Écoute** : le serveur écoute uniquement sur `127.0.0.1` (`python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`).
- La documentation interactive (`/docs`, `/redoc`, `/openapi.json`) est désactivée : elle chargerait des fichiers depuis un service externe.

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
| `401` | `unauthorized` | Session absente ou invalide. Les routes d'authentification et les routes protégées précisent ce code (voir « Authentification et sessions »). |
| `403` | `forbidden` | Rôle insuffisant. Voir aussi `csrf_invalid`. |
| `404` | `not_found` | Ressource, réservation ou route inconnue. |
| `405` | `method_not_allowed` | Méthode non prise en charge par la route (en-tête `Allow` fourni). |
| `409` | `conflict` | Conflit de disponibilité ou état incompatible. |
| `500` | `internal_error` | Erreur imprévue. |

Les routes métier peuvent renvoyer un `code` plus précis (par exemple pour un `409`) via l'exception `app.errors.ApiError(status_code, code, message, details=None)`.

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

La trace technique n'est écrite que dans le journal local (journaliseur `app.errors`), avec le même `correlation_id`, la méthode et le chemin. Ni en-têtes (donc ni cookie), ni chaîne de requête, ni corps n'y sont écrits.

## Routes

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

`role` vaut `membre` ou `administrateur`. Erreurs : `400 invalid_request`, `401 invalid_credentials`.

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
| `401` | `not_authenticated` | Session absente, expirée ou invalide. |
| `403` | `forbidden` | `include_archived=true` demandé par un membre. |

### `POST /api/v1/resources`

Accès : administrateur, en-tête `X-CSRF-Token`. Crée une ressource `active`.

Corps JSON (aucun autre champ n'est accepté) :

| Champ | Obligatoire | Règle |
| --- | --- | --- |
| `type` | oui | `salle` ou `equipement`. |
| `name` | oui | Texte, rogné ; 1 à 100 caractères après rognage. |
| `description` | oui | Texte, rogné ; 1 000 caractères au plus après rognage (peut être vide). |
| `capacity` | non | Entier JSON ≥ 1, ou `null`. Ni décimal (`2.0`), ni texte (`"4"`), ni booléen. |
| `usage_info` | non | Salle uniquement. Texte, rogné ; 500 caractères au plus ; vide après rognage, il est enregistré à `null`. Toute valeur non `null` sur un `equipement` est refusée. |

Exemple :

```json
{"type": "equipement", "name": "Perceuse fictive", "description": "Démonstration"}
```

Réponse `201` : la ressource créée (représentation ci-dessus, `status` `active`).

| HTTP | `code` | Cas |
| --- | --- | --- |
| `400` | `invalid_request` | JSON mal formé ou non objet, champ manquant, inconnu (`role`, `status`, `id`…) ou de mauvais type, nom vide ou trop long, description ou `usage_info` trop longue, `usage_info` sur un équipement, capacité non entière ou inférieure à 1. `details` indique le champ (`body.name`…) et le type d'erreur (`name_empty`, `name_too_long`, `description_too_long`, `usage_info_too_long`, `usage_info_not_allowed`, `capacity_out_of_range`, `int_type`, `extra_forbidden`, `missing`…). |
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
| `401` | `not_authenticated` | Session absente, expirée ou invalide. |
| `403` | `csrf_invalid` | En-tête `X-CSRF-Token` absent ou faux. |
| `403` | `forbidden` | Appel par un membre (avant tout contrôle d'existence). |
| `404` | `resource_not_found` | Aucune ressource avec cet identifiant. |
| `409` | `resource_already_archived` | Ressource déjà archivée ; `archived_at` n'est pas modifié. |

Le désarchivage et la modification d'une ressource ne font pas partie de la v1 actuelle.
