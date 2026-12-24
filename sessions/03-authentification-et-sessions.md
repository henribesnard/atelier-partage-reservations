---
numero: "03"
titre: "Authentification, sessions et protection anti-CSRF"
phase: "A"
depend_de:
  - "02"
environnement: "CLOUD"
complexite: 3
fichiers_declares:
  - "app/auth.py"
  - "app/main.py"
  - "docs/API.md"
  - "tests/conftest.py"
  - "tests/test_auth.py"
  - "tests/test_csrf.py"
criteres:
  1: "`POST /api/v1/auth/login` avec un compte de démonstration renvoie `200`, l'utilisateur (`id`, `login`, `display_name`, `role`) et un `csrf_token`, et pose le cookie `atelier_session` avec `HttpOnly`, `SameSite=Strict` et `Path=/`"
  2: "Un identifiant inconnu et un mauvais mot de passe renvoient tous deux `401` avec le même code `invalid_credentials` et le même message"
  3: "Le jeton de session vient de `secrets.token_urlsafe` ; seule son empreinte SHA-256 est stockée dans `user_session` (test qui lit la table)"
  4: "`GET /api/v1/auth/me` renvoie `401` sans cookie, avec un cookie inconnu ou après 8 heures d'inactivité (horloge injectée), et `200` sinon"
  5: "`POST /api/v1/auth/logout` renvoie `204`, supprime la ligne `user_session` et l'ancien cookie reçoit ensuite `401`"
  6: "Toute requête `POST` authentifiée sans en-tête `X-CSRF-Token` ou avec une valeur fausse renvoie `403` code `csrf_invalid` (vérifié sur `logout`)"
  7: "Les dépendances `current_user` et `require_admin` existent ; `require_admin` renvoie `403` code `forbidden` à un membre, quel que soit le contenu du corps envoyé"
  8: "Avec `caplog`, aucun mot de passe ni valeur de cookie n'apparaît dans les journaux d'une connexion réussie ou échouée"
  9: "`tests/conftest.py` fournit `member_client`, `other_member_client` et `admin_client`, déjà connectés et envoyant `X-CSRF-Token`"
  10: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/03-authentification-et-sessions.md` poussé"
recette: "sessions/03-authentification-et-sessions.recette.md"
---

# Session 03 — Authentification, sessions et protection anti-CSRF

## Objectif

Permettre la connexion et la déconnexion des comptes de démonstration, avec des sessions imprévisibles, un cookie protégé et une protection contre les requêtes inter-sites ; fournir aux sessions suivantes les dépendances d'autorisation (AC-03, AC-09).

## Références

Spécification § 2 (acteurs), § 4.1 (messages neutres), § 6 (sessions, cookie, inter-sites), § 7 (`401`, `403`, journaux), AC-03, AC-09.

## Décisions applicables

- Décisions du porteur (critique v1) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur annule n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. Chaque réservation dure exactement 30 minutes, début et fin alignés sur les demi-heures entre 08 h 00 et 22 h 00, heure de Paris ; pas de réservation de plusieurs créneaux.
- Hypothèses retenues (Q4 à Q9 de `sessions/critique.yaml`) : `404` quand un membre vise la réservation d'autrui ; limites nom 100, description 1 000, `usage_info` 500, note 500 caractères ; période consultable de 31 jours au plus ; 100 réservations par page ; un seul champ d'usage `usage_info` ; AC-12 vérifié par tests sur le HTML servi puis au jalon H01 ; pas de gestion de comptes en v1 ; `GET /resources?include_archived=true` réservé à l'administrateur.
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle).

## À faire

1. `app/auth.py` : routes `POST /api/v1/auth/login` (corps JSON `login`, `password`), `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` ; création de session en base (jeton `secrets.token_urlsafe(32)`, empreinte SHA-256 stockée, `csrf_token` aléatoire), expiration après 8 heures sans activité, mise à jour de `last_seen_at`.
2. Cookie `atelier_session` : `HttpOnly`, `SameSite=Strict`, `Path=/`. L'attribut `Secure` n'est pas posé (service local en HTTP) : le noter dans `docs/API.md`.
3. Dépendances FastAPI `current_user` (`401` code `not_authenticated`) et `require_admin` (`403` code `forbidden`) ; vérification du jeton anti-CSRF (en-tête `X-CSRF-Token`) pour toute requête `POST` authentifiée, `403` code `csrf_invalid`. La route de connexion n'exige pas ce jeton mais n'accepte que `application/json` (`400` sinon).
4. Horloge injectable pour tester l'expiration sans attendre.
5. Fixtures de test : `member_client`, `other_member_client`, `admin_client` dans `tests/conftest.py`.
6. `docs/API.md` : les trois routes, le cookie, l'en-tête `X-CSRF-Token`, les codes `401`/`403`.

## Hors périmètre

Création ou modification de comptes (hors v1, Q8), écran de connexion (session 06), routes métier.

## Tests et documentation existants à adapter

`tests/conftest.py` (sessions 01 et 02) : les fixtures existantes gardent leur nom et leur comportement ; les nouvelles s'y ajoutent.

## Critères d'acceptation

1. `POST /api/v1/auth/login` avec un compte de démonstration renvoie `200`, l'utilisateur (`id`, `login`, `display_name`, `role`) et un `csrf_token`, et pose le cookie `atelier_session` avec `HttpOnly`, `SameSite=Strict` et `Path=/`
2. Un identifiant inconnu et un mauvais mot de passe renvoient tous deux `401` avec le même code `invalid_credentials` et le même message
3. Le jeton de session vient de `secrets.token_urlsafe` ; seule son empreinte SHA-256 est stockée dans `user_session` (test qui lit la table)
4. `GET /api/v1/auth/me` renvoie `401` sans cookie, avec un cookie inconnu ou après 8 heures d'inactivité (horloge injectée), et `200` sinon
5. `POST /api/v1/auth/logout` renvoie `204`, supprime la ligne `user_session` et l'ancien cookie reçoit ensuite `401`
6. Toute requête `POST` authentifiée sans en-tête `X-CSRF-Token` ou avec une valeur fausse renvoie `403` code `csrf_invalid` (vérifié sur `logout`)
7. Les dépendances `current_user` et `require_admin` existent ; `require_admin` renvoie `403` code `forbidden` à un membre, quel que soit le contenu du corps envoyé
8. Avec `caplog`, aucun mot de passe ni valeur de cookie n'apparaît dans les journaux d'une connexion réussie ou échouée
9. `tests/conftest.py` fournit `member_client`, `other_member_client` et `admin_client`, déjà connectés et envoyant `X-CSRF-Token`
10. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/03-authentification-et-sessions.md` poussé

Le rapport de fin de session est `rapports/03-authentification-et-sessions.md`, d'après `rapports/MODELE.md`.
