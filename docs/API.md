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
| `401` | `unauthorized` | Session absente ou invalide. |
| `403` | `forbidden` | Rôle insuffisant. |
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
