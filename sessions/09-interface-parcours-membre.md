---
numero: "09"
titre: "Interface : parcours membre (nouvelle réservation, mes réservations)"
phase: "D"
depend_de:
  - "06"
  - "08"
jalons:
  - "H01"
environnement: "CLOUD"
precision_environnement: "rendu navigateur vérifié en recette"
complexite: 2
fichiers_declares:
  - "app/web.py"
  - "app/static/"
  - "README.md"
  - "tests/test_pages_membre.py"
  - "tests/test_pages_connexion_disponibilite.py"
criteres:
  1: "`GET /nouvelle-reservation` et `GET /mes-reservations` renvoient `200` en `text/html`, avec `lang=\"fr\"`, la balise `viewport` et un `<label for>` pour chaque champ (test avec `html.parser`)"
  2: "Le formulaire propose les ressources actives en cases à cocher dans un `fieldset` avec `legend`, une date (`type=\"date\"`), une heure de début par pas de 30 minutes de 08:00 à 21:30, affiche la fin calculée (+30 minutes) et une note limitée par `maxlength=\"500\"`"
  3: "Avant l'envoi, un résumé liste les ressources, la date, les heures et la note ; seul le bouton « Confirmer la réservation » du résumé appelle `POST /api/v1/bookings`"
  4: "Un `409` `booking_conflict` affiche les noms des ressources indisponibles, sans autre information sur les autres réservations ; un `201` affiche un message de succès et un lien vers « Mes réservations »"
  5: "« Mes réservations » sépare « À venir » et « Historique » et libelle chaque état par un texte : « Confirmée », « En cours », « Terminée », « Annulée »"
  6: "Le bouton « Annuler la réservation » n'est proposé que pour une réservation confirmée non commencée ; il demande une confirmation, puis affiche le succès ou le message d'erreur de l'API (`409` compris), jamais un succès après un échec"
  7: "Les états chargement, liste vide, conflit, erreur réseau et succès ont chacun un texte français distinct dans une zone `aria-live`"
  8: "Les contrôles de `tests/test_pages_connexion_disponibilite.py` (aucun `innerHTML`, aucune largeur CSS au-delà de `390px`, libellés) s'appliquent aussi aux nouvelles pages et restent verts"
  9: "La navigation commune donne accès à Disponibilité, Nouvelle réservation et Mes réservations depuis chaque page ; le README décrit le parcours membre"
  10: "CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/09-interface-parcours-membre.md` poussé"
recette: "sessions/09-interface-parcours-membre.recette.md"
---

# Session 09 — Interface : parcours membre (nouvelle réservation, mes réservations)

## Objectif

Assembler le parcours membre complet dans le navigateur : choisir une ou plusieurs ressources et un créneau, vérifier un résumé, réserver, consulter ses réservations et annuler selon les droits (§ 4.3, § 4.4, AC-05, AC-06, AC-08, AC-12). Cette session attend la levée du jalon H01.

## Références

Spécification § 4.3, § 4.4, § 4 (états), RG-02, RG-05, RG-07, AC-12, § 9.

## Décisions applicables

- Décisions du porteur (critique v1) : un membre annule directement ses propres réservations tant qu'elles n'ont pas commencé ; un administrateur annule n'importe quelle réservation, sans restriction d'horaire ; aucune approbation par un tiers. Chaque réservation dure exactement 30 minutes, début et fin alignés sur les demi-heures entre 08 h 00 et 22 h 00, heure de Paris ; pas de réservation de plusieurs créneaux.
- Hypothèses retenues (Q4 à Q9 de `sessions/critique.yaml`) : `404` quand un membre vise la réservation d'autrui ; limites nom 100, description 1 000, `usage_info` 500, note 500 caractères ; période consultable de 31 jours au plus ; 100 réservations par page ; un seul champ d'usage `usage_info` ; AC-12 vérifié par tests sur le HTML servi puis au jalon H01 ; pas de gestion de comptes en v1 ; `GET /resources?include_archived=true` réservé à l'administrateur.
- Conventions transverses : voir « Règles propres au projet » dans `AGENTS.md` (format d'erreur, UTC en base, `Europe/Paris` à l'affichage, horloge injectée, aucune donnée réelle).

## À faire

1. Pages `nouvelle-reservation.html` / `.js` et `mes-reservations.html` / `.js` dans `app/static/`, routes dans `app/web.py`.
2. Réutiliser `commun.js` et `commun.css` (session 06) ; les adapter sans casser les écrans existants.
3. Lien « Réserver » depuis la disponibilité si utile, navigation commune mise à jour.
4. Tenir compte des remarques du porteur consignées à la levée de H01 (`decisions/` ou rapport de recette de la session 06), si elles relèvent de ce périmètre.

## Hors périmètre

Écran d'administration (10), réservation de plusieurs créneaux, modification d'une réservation, toute nouvelle route d'API : les routes des sessions 03 à 08 suffisent.

## Tests et documentation existants à adapter

- `tests/test_pages_connexion_disponibilite.py` (session 06) : s'il fige la navigation ou la liste des pages, l'adapter pour qu'il vérifie toujours les deux écrans de la session 06 et les règles générales (libellés, `viewport`, absence de `innerHTML`, largeur CSS).
- README : section « Interface » de la session 06 à compléter.

## Critères d'acceptation

1. `GET /nouvelle-reservation` et `GET /mes-reservations` renvoient `200` en `text/html`, avec `lang="fr"`, la balise `viewport` et un `<label for>` pour chaque champ (test avec `html.parser`)
2. Le formulaire propose les ressources actives en cases à cocher dans un `fieldset` avec `legend`, une date (`type="date"`), une heure de début par pas de 30 minutes de 08:00 à 21:30, affiche la fin calculée (+30 minutes) et une note limitée par `maxlength="500"`
3. Avant l'envoi, un résumé liste les ressources, la date, les heures et la note ; seul le bouton « Confirmer la réservation » du résumé appelle `POST /api/v1/bookings`
4. Un `409` `booking_conflict` affiche les noms des ressources indisponibles, sans autre information sur les autres réservations ; un `201` affiche un message de succès et un lien vers « Mes réservations »
5. « Mes réservations » sépare « À venir » et « Historique » et libelle chaque état par un texte : « Confirmée », « En cours », « Terminée », « Annulée »
6. Le bouton « Annuler la réservation » n'est proposé que pour une réservation confirmée non commencée ; il demande une confirmation, puis affiche le succès ou le message d'erreur de l'API (`409` compris), jamais un succès après un échec
7. Les états chargement, liste vide, conflit, erreur réseau et succès ont chacun un texte français distinct dans une zone `aria-live`
8. Les contrôles de `tests/test_pages_connexion_disponibilite.py` (aucun `innerHTML`, aucune largeur CSS au-delà de `390px`, libellés) s'appliquent aussi aux nouvelles pages et restent verts
9. La navigation commune donne accès à Disponibilité, Nouvelle réservation et Mes réservations depuis chaque page ; le README décrit le parcours membre
10. CI verte : `python -m pytest` passe, `tests/test_specification.py` reste vert et l'artefact `junit` est publié ; rapport `rapports/09-interface-parcours-membre.md` poussé

Le rapport de fin de session est `rapports/09-interface-parcours-membre.md`, d'après `rapports/MODELE.md`.
