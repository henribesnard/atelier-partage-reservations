---
numero: "10"
titre: "Interface : parcours administrateur"
phase: "D"
depend_de:
  - "09"
jalons:
  - "H01"
environnement: "CLOUD"
precision_environnement: "rendu navigateur vérifié en recette"
complexite: 2
fichiers_declares:
  - "app/web.py"
  - "app/static/"
  - "README.md"
  - "tests/test_pages_administration.py"
  - "tests/test_pages_membre.py"
  - "tests/test_pages_connexion_disponibilite.py"
criteres:
  1: "`GET /administration` renvoie `200` en `text/html` avec `lang=\"fr\"`, la balise `viewport` et un `<label for>` pour chaque champ ; connecté en membre, la page affiche « Accès réservé aux administrateurs » et aucune donnée"
  2: "Le lien « Administration » de la navigation n'apparaît que si `GET /api/v1/auth/me` renvoie le rôle `administrateur` ; un membre qui appelle les routes d'administration reçoit toujours `403` de l'API (test API rappelé dans `tests/test_pages_administration.py`)"
  3: "La vue des réservations liste celles de tous les membres avec le nom affiché de l'auteur, filtre par ressource (archivées comprises), période (31 jours au plus) et état, et pagine par 100"
  4: "Chaque réservation `confirmee` propose « Annuler la réservation » avec confirmation ; le résultat de l'API (succès ou `409`) est affiché tel quel"
  5: "Le formulaire de création de ressource envoie `type`, `name`, `description`, `capacity` et, pour une salle, `usage_info`, avec `maxlength` 100, 1 000 et 500 ; une erreur `400` affiche le message de l'API à côté du formulaire"
  6: "« Archiver » ouvre une confirmation explicite qui nomme la ressource ; seul le bouton « Confirmer l'archivage » appelle `POST /api/v1/resources/{id}/archive`"
  7: "Aucun texte ni bouton « Supprimer » n'existe dans `app/static/` (test qui lit les fichiers)"
  8: "Les règles générales des pages (aucun `innerHTML`, aucune largeur CSS au-delà de `390px`, états chargement, vide, erreur et succès en français) s'appliquent à la page et les tests des sessions 06 et 09 restent verts"
  9: "Le README décrit le parcours administrateur"
  10: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/10-interface-administration.md` poussé"
recette: "sessions/10-interface-administration.recette.md"
---

# Session 10 — Interface : parcours administrateur

## Objectif

Assembler le parcours administrateur : vue et filtres de toutes les réservations, annulation, création et archivage de ressources, consultation de l'historique d'une ressource archivée (§ 4.5, AC-08, AC-09, AC-10, AC-12). Cette session attend la levée du jalon H01.

## Références

Spécification § 2, § 4.5, RG-01, RG-06, RG-08, RG-09, AC-08, AC-09, AC-10, AC-12.

## Décisions applicables

- Décisions du porteur (critique v1) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur annule n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. Chaque réservation dure exactement 30 minutes, début et fin alignés sur les demi-heures entre 08 h 00 et 22 h 00, heure de Paris ; pas de réservation de plusieurs créneaux.
- Hypothèses retenues (Q4 à Q9 de `sessions/critique.yaml`) : `404` quand un membre vise la réservation d'autrui ; limites nom 100, description 1 000, `usage_info` 500, note 500 caractères ; période consultable de 31 jours au plus ; 100 réservations par page ; un seul champ d'usage `usage_info` ; AC-12 vérifié par tests sur le HTML servi puis au jalon H01 ; pas de gestion de comptes en v1 ; `GET /resources?include_archived=true` réservé à l'administrateur.
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle).

## À faire

1. `app/static/administration.html` / `.js`, route `GET /administration` dans `app/web.py`.
2. Affichage conditionnel du lien de navigation selon le rôle, sans jamais s'y fier pour la sécurité : l'API refuse déjà (sessions 03, 04, 08).
3. Confirmation explicite par un élément `<dialog>` ou équivalent accessible au clavier (focus déplacé dans la boîte, Échap pour fermer).
4. Tenir compte des remarques du porteur consignées à la levée de H01, si elles relèvent de ce périmètre.

## Hors périmètre

Gestion des comptes (Q8, suite proposée), désarchivage, suppression définitive (exclue § 4.5 et § 10), nouvelle route d'API.

## Tests et documentation existants à adapter

- `tests/test_pages_membre.py` (session 09) et `tests/test_pages_connexion_disponibilite.py` (session 06) : s'ils figent la navigation, les adapter pour qu'ils vérifient toujours leurs écrans et les règles générales.
- README : section « Interface » à compléter.

## Critères d'acceptation

1. `GET /administration` renvoie `200` en `text/html` avec `lang="fr"`, la balise `viewport` et un `<label for>` pour chaque champ ; connecté en membre, la page affiche « Accès réservé aux administrateurs » et aucune donnée
2. Le lien « Administration » de la navigation n'apparaît que si `GET /api/v1/auth/me` renvoie le rôle `administrateur` ; un membre qui appelle les routes d'administration reçoit toujours `403` de l'API (test API rappelé dans `tests/test_pages_administration.py`)
3. La vue des réservations liste celles de tous les membres avec le nom affiché de l'auteur, filtre par ressource (archivées comprises), période (31 jours au plus) et état, et pagine par 100
4. Chaque réservation `confirmee` propose « Annuler la réservation » avec confirmation ; le résultat de l'API (succès ou `409`) est affiché tel quel
5. Le formulaire de création de ressource envoie `type`, `name`, `description`, `capacity` et, pour une salle, `usage_info`, avec `maxlength` 100, 1 000 et 500 ; une erreur `400` affiche le message de l'API à côté du formulaire
6. « Archiver » ouvre une confirmation explicite qui nomme la ressource ; seul le bouton « Confirmer l'archivage » appelle `POST /api/v1/resources/{id}/archive`
7. Aucun texte ni bouton « Supprimer » n'existe dans `app/static/` (test qui lit les fichiers)
8. Les règles générales des pages (aucun `innerHTML`, aucune largeur CSS au-delà de `390px`, états chargement, vide, erreur et succès en français) s'appliquent à la page et les tests des sessions 06 et 09 restent verts
9. Le README décrit le parcours administrateur
10. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/10-interface-administration.md` poussé

Le rapport de fin de session est `rapports/10-interface-administration.md`, d'après `rapports/MODELE.md`.
