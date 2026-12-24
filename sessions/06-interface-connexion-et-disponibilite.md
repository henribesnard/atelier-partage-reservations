---
numero: "06"
titre: "Interface : connexion et disponibilité (première tranche démontrable)"
phase: "B"
depend_de:
  - "05"
environnement: "CLOUD"
precision_environnement: "rendu navigateur vérifié par le porteur au jalon H01"
complexite: 2
fichiers_declares:
  - "app/web.py"
  - "app/static/"
  - "README.md"
  - "tests/test_pages_connexion_disponibilite.py"
criteres:
  1: "`GET /connexion` et `GET /disponibilite` renvoient `200` en `text/html` sans session et ne contiennent aucune donnée de réservation ; `GET /` redirige vers `/connexion`"
  2: "Chaque page servie contient `<html lang=\"fr\">` et `<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">`"
  3: "Chaque `input`, `select` et `textarea` des pages a un `<label for>` associé et aucun élément n'a de `tabindex` positif (test avec `html.parser`)"
  4: "Après connexion réussie, le script redirige vers `/disponibilite` ; un échec affiche le message neutre de l'API dans une zone `aria-live`"
  5: "La page Disponibilité filtre par type (`salle`, `equipement`, tous) et par période (dates de début et de fin, 31 jours au plus) et affiche pour chaque ressource les demi-heures de 08 h 00 à 22 h 00 avec le texte « Libre » ou « Occupé », sans nom de réservant"
  6: "Les états chargement, liste vide, erreur réseau et session expirée affichent chacun un texte français distinct présent dans le HTML ou le script ; une réponse `401` renvoie vers `/connexion`"
  7: "Aucun fichier `app/static/*.js` n'utilise `innerHTML`, `outerHTML`, `insertAdjacentHTML` ni `document.write` (test qui lit les fichiers)"
  8: "Aucune règle CSS de `app/static/` ne fixe `width` ou `min-width` au-delà de `390px`, et la disponibilité est rendue en liste, pas en tableau horizontal (test qui lit les fichiers)"
  9: "La déconnexion appelle `POST /api/v1/auth/logout` avec `X-CSRF-Token` puis affiche `/connexion` ; le README décrit ces deux écrans"
  10: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/06-interface-connexion-et-disponibilite.md` poussé"
recette: "sessions/06-interface-connexion-et-disponibilite.recette.md"
---

# Session 06 — Interface : connexion et disponibilité (première tranche démontrable)

## Objectif

Livrer la première tranche locale démontrable : l'écran de connexion et l'écran de disponibilité, en HTML/CSS/JavaScript servis par FastAPI sans compilation. Cette session précède le jalon H01, où le porteur vérifie le catalogue, les deux rôles et les limites de l'installation locale.

## Références

Spécification § 4.1, § 4.2, § 4 (états, français), § 7 (échappement), AC-03, AC-04, AC-12, § 9 (H01).

## Décisions applicables

- Décisions du porteur (critique v1) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur annule n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. Chaque réservation dure exactement 30 minutes, début et fin alignés sur les demi-heures entre 08 h 00 et 22 h 00, heure de Paris ; pas de réservation de plusieurs créneaux.
- Hypothèses retenues (Q4 à Q9 de `sessions/critique.yaml`) : `404` quand un membre vise la réservation d'autrui ; limites nom 100, description 1 000, `usage_info` 500, note 500 caractères ; période consultable de 31 jours au plus ; 100 réservations par page ; un seul champ d'usage `usage_info` ; AC-12 vérifié par tests sur le HTML servi puis au jalon H01 ; pas de gestion de comptes en v1 ; `GET /resources?include_archived=true` réservé à l'administrateur.
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle).

## À faire

1. `app/web.py` : routes `GET /` (redirection vers `/connexion`), `GET /connexion`, `GET /disponibilite`, et montage de `app/static/` sous `/static`. Tout passe par `register(app)`, créée vide en session 05 et déjà appelée par l'application : ne pas modifier `app/main.py`, la session 07 avance en parallèle.
2. `app/static/commun.js` : appel d'API (`fetch` avec `credentials: 'same-origin'`, en-tête `X-CSRF-Token` obtenu par `GET /api/v1/auth/me`), gestion `401` → `/connexion`, erreur réseau, formats de date et d'heure français en `Europe/Paris` (`Intl.DateTimeFormat`), écriture du texte uniquement par `textContent`.
3. `app/static/commun.css` : mise en page lisible à 390 px, focus visible au clavier.
4. `connexion.html` / `connexion.js` et `disponibilite.html` / `disponibilite.js` ; navigation commune avec un bouton de déconnexion.
5. Section README « Interface » (adresse `http://127.0.0.1:8000/`, écrans disponibles).

## Hors périmètre

Formulaire de réservation et « Mes réservations » (09), administration (10). Outil de navigateur automatisé ou Node : exclus (Q7) ; le rendu réel est vérifié au jalon H01.

## Tests et documentation existants à adapter

Aucun test existant ne fige ce comportement. `tests/test_pages_connexion_disponibilite.py` ne doit pas figer la liste complète des fichiers de `app/static/` ni le contenu exact de la navigation : les sessions 09 et 10 y ajoutent des pages et des liens.

## Critères d'acceptation

1. `GET /connexion` et `GET /disponibilite` renvoient `200` en `text/html` sans session et ne contiennent aucune donnée de réservation ; `GET /` redirige vers `/connexion`
2. Chaque page servie contient `<html lang="fr">` et `<meta name="viewport" content="width=device-width, initial-scale=1">`
3. Chaque `input`, `select` et `textarea` des pages a un `<label for>` associé et aucun élément n'a de `tabindex` positif (test avec `html.parser`)
4. Après connexion réussie, le script redirige vers `/disponibilite` ; un échec affiche le message neutre de l'API dans une zone `aria-live`
5. La page Disponibilité filtre par type (`salle`, `equipement`, tous) et par période (dates de début et de fin, 31 jours au plus) et affiche pour chaque ressource les demi-heures de 08 h 00 à 22 h 00 avec le texte « Libre » ou « Occupé », sans nom de réservant
6. Les états chargement, liste vide, erreur réseau et session expirée affichent chacun un texte français distinct présent dans le HTML ou le script ; une réponse `401` renvoie vers `/connexion`
7. Aucun fichier `app/static/*.js` n'utilise `innerHTML`, `outerHTML`, `insertAdjacentHTML` ni `document.write` (test qui lit les fichiers)
8. Aucune règle CSS de `app/static/` ne fixe `width` ou `min-width` au-delà de `390px`, et la disponibilité est rendue en liste, pas en tableau horizontal (test qui lit les fichiers)
9. La déconnexion appelle `POST /api/v1/auth/logout` avec `X-CSRF-Token` puis affiche `/connexion` ; le README décrit ces deux écrans
10. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/06-interface-connexion-et-disponibilite.md` poussé

Le rapport de fin de session est `rapports/06-interface-connexion-et-disponibilite.md`, d'après `rapports/MODELE.md`.
