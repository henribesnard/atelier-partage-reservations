# Traçabilité — exigences, tests et sessions

Ce document associe chaque critère d'acceptation (AC-01 à AC-13, spécification § 8) et chaque règle de gestion (RG-01 à RG-10, spécification § 3) aux fichiers de tests qui le vérifient et à la session qui l'a livré. Un test d'acceptation de bout en bout par critère AC-02 à AC-11 figure dans `tests/test_acceptance.py` (nommé `test_ac_02_…` à `test_ac_11_…`) ; il enchaîne les rôles réels avec les comptes de démonstration du README.

## Sessions

| Session | Titre |
| --- | --- |
| S-01 | Socle applicatif FastAPI, santé et format d'erreur |
| S-02 | Base de données et données de démonstration |
| S-03 | Authentification et sessions |
| S-04 | API ressources |
| S-05 | Créneaux et disponibilité |
| S-06 | Interface : connexion et disponibilité |
| S-07 | API de création de réservation |
| S-08 | API de consultation et d'annulation des réservations |
| S-09 | Interface : parcours membre |
| S-10 | Interface : parcours administrateur |
| S-11 | Tests de bout en bout, traçabilité et documentation de livraison (cette session) |

## Critères d'acceptation (spécification § 8)

| AC-01 | Depuis un clone propre sous Python 3.12, les commandes documentées (§ 1) démarrent l'application sans clé ni service externe. | `tests/test_startup.py` (démarre le vrai serveur uvicorn comme documenté et ne documente que `127.0.0.1`) ; rejoué depuis un clone neuf en S-11 (voir `rapports/11-recette-de-bout-en-bout-et-livraison.md`) | S-01 ; vérifié de bout en bout en S-11 |
| AC-02 | Une base neuve reçoit une seule fois les comptes et ressources fictifs ; un redémarrage ne duplique ni ne réinitialise rien. | `tests/test_seed.py`, `tests/test_database.py`, `tests/test_acceptance.py::test_ac_02_demo_data_seeded_once_and_kept_across_restarts` | S-02 ; test d'acceptation S-11 |
| AC-03 | Un visiteur non connecté ne peut lire aucune réservation ni appeler avec succès une route protégée. | `tests/test_auth.py`, `tests/test_csrf.py`, `tests/test_acceptance.py::test_ac_03_anonymous_cannot_read_bookings_nor_call_protected_routes` | S-03 ; test d'acceptation S-11 |
| AC-04 | Les ressources actives et leurs disponibilités sont consultables sur une période valide, sans révéler l'identité des réservants. | `tests/test_availability.py`, `tests/test_acceptance.py::test_ac_04_availability_on_valid_period_without_revealing_reservants` | S-05 ; test d'acceptation S-11 |
| AC-05 | Une demande valide pour plusieurs ressources crée une seule réservation et toutes ses liaisons dans une transaction. | `tests/test_bookings_create.py` (`test_multi_resource_booking_creates_one_booking_and_all_links`), `tests/test_acceptance.py::test_ac_05_multi_resource_booking_creates_one_booking_with_all_links` | S-07 ; test d'acceptation S-11 |
| AC-06 | Une ressource occupée produit un conflit explicite ; une demande échouée ne laisse aucune réservation ni liaison partielle. | `tests/test_bookings_create.py` (`test_conflict_on_one_resource_adds_no_row`), `tests/test_acceptance.py::test_ac_06_conflict_on_occupied_resource_leaves_no_partial_write` | S-07 ; test d'acceptation S-11 |
| AC-07 | Deux demandes concurrentes incompatibles pour la même ressource ne peuvent pas toutes deux réussir. | `tests/test_bookings_concurrency.py`, `tests/test_acceptance.py::test_ac_07_concurrent_incompatible_requests_cannot_both_succeed` | S-07 ; test d'acceptation S-11 |
| AC-08 | Un membre ne consulte pas les réservations d'un autre membre ; l'administrateur peut consulter et filtrer l'ensemble. | `tests/test_bookings_list_cancel.py` (`test_member_sees_only_own_bookings`, `test_admin_sees_all_bookings_with_user`), `tests/test_acceptance.py::test_ac_08_member_sees_only_own_bookings_admin_filters_everything` | S-08 ; test d'acceptation S-11 |
| AC-09 | Une action d'administration refusée par l'API reste refusée même envoyée sans passer par l'interface. | `tests/test_csrf.py`, `tests/test_resources.py` (`test_member_cannot_include_archived`), `tests/test_acceptance.py::test_ac_09_admin_actions_stay_refused_by_api_even_called_directly` | S-03, S-04 ; test d'acceptation S-11 |
| AC-10 | Une ressource archivée ne peut être réservée à l'avenir et son historique reste consultable par un administrateur. | `tests/test_resources.py`, `tests/test_bookings_list_cancel.py` (`test_admin_lists_bookings_of_archived_resource`), `tests/test_acceptance.py::test_ac_10_archived_resource_not_bookable_and_history_kept_for_admin` | S-04, S-08 ; test d'acceptation S-11 |
| AC-11 | Les champs invalides, identifiants inconnus et états incompatibles produisent les codes d'erreur documentés sans détail interne. | `tests/test_errors.py`, `tests/test_resources.py`, `tests/test_bookings_create.py`, `tests/test_bookings_list_cancel.py`, `tests/test_acceptance.py::test_ac_11_invalid_inputs_unknown_ids_and_states_give_documented_errors` | S-01, S-04, S-07, S-08 ; test d'acceptation S-11 |
| AC-12 | Les écrans principaux fonctionnent au clavier et à 390 px de largeur ; les états vide, chargement, conflit et erreur ont un texte compréhensible. | `tests/test_pages_connexion_disponibilite.py`, `tests/test_pages_membre.py`, `tests/test_pages_administration.py` (HTML servi : langue, `viewport`, libellés, absence d'`innerHTML`, largeur CSS) ; **recette manuelle du jalon H01** (spécification § 9 : vérification au clavier et à 390 px dans le navigateur par le porteur) | S-06, S-09, S-10 ; recette H01 |
| AC-13 | Les tests s'exécutent depuis un clone propre et la CI publie un artefact JUnit nommé `junit`. | Suite complète `python -m pytest` rejouée depuis un clone neuf en S-11 (voir le rapport) ; `tests/test_acceptance.py::test_ci_publishes_junit_artifact_named_junit` compare `.github/workflows/ci.yml` (artefact `junit`) | CI figée avant S-11 (voir hypothèses de `sessions/critique.yaml`) ; vérifiée en S-11 |

## Règles de gestion (spécification § 3)

| RG-01 | Ressource salle ou équipement, identifiant stable, état actif ou archivé ; l'archivage ne supprime rien. | `tests/test_resources.py`, `tests/test_seed.py` | S-04, S-02 |
| RG-02 | Durée : de 30 minutes à 14 heures, une ou plusieurs demi-heures consécutives le même jour civil de Paris, bornes alignées sur les demi-heures entre 08 h 00 et 22 h 00 (décision Q2, levée pour la seule durée par le retour 10) ; `invalid_duration` seulement pour un début et une fin de jours différents. | `tests/test_timeslots.py`, `tests/test_bookings_create.py` (`test_slot_rules_apply`), `tests/test_multi_slot_bookings.py` | S-05, S-07, S-18 |
| RG-03 | Disponibilité : pas de chevauchement entre réservations confirmées, bornes semi-ouvertes `[début, fin)`. | `tests/test_availability.py`, `tests/test_bookings_create.py` (`test_adjacent_slots_do_not_conflict`), `tests/test_bookings_concurrency.py`, `tests/test_database.py` (déclencheur `booking_resource_no_overlap`) | S-05, S-07, S-02 |
| RG-04 | Demande atomique multi-ressources, sûre face à deux demandes concurrentes. | `tests/test_bookings_create.py` (`test_failure_after_first_link_leaves_no_new_row`, `test_check_and_write_happen_in_one_begin_immediate_transaction`), `tests/test_bookings_concurrency.py` | S-07 |
| RG-05 | Horaires 08 h 00 – 22 h 00 (heure de Paris) et saisie validée par le serveur, même si le navigateur a validé. | `tests/test_timeslots.py`, `tests/test_bookings_create.py` | S-05, S-07 |
| RG-06 | Consultation : le membre ne voit que ses réservations ; la disponibilité publique ne révèle ni réservant ni note. | `tests/test_availability.py`, `tests/test_bookings_list_cancel.py` (`test_member_filter_never_reveals_other_bookings`) | S-05, S-08 |
| RG-07 | Annulation par le membre tant que la réservation n'a pas commencé (décision Q1). | `tests/test_bookings_list_cancel.py` (`test_author_cancels_before_start`, `test_author_cannot_cancel_once_started`) | S-08 |
| RG-08 | Annulation par l'administrateur, sans restriction d'horaire (décision Q1). | `tests/test_bookings_list_cancel.py` (`test_admin_cancels_any_booking_even_started_or_ended`) | S-08 |
| RG-09 | Historique : l'annulation change l'état, ne supprime ni la réservation ni son auteur ; l'archivage ne détruit pas les réservations référencées. | `tests/test_bookings_list_cancel.py` (`test_cancel_keeps_rows_and_frees_slot`), `tests/test_resources.py`, `tests/test_database.py` (`ON DELETE RESTRICT`) | S-08, S-04, S-02 |
| RG-10 | Données de démonstration fictives, reproductibles, insérées une seule fois sur une base neuve. | `tests/test_seed.py` (`test_second_startup_creates_no_row_and_keeps_booking`), `tests/test_database.py` | S-02 |

## Vérifications croisées automatisées (S-11)

- `tests/test_acceptance.py::test_api_doc_lists_every_api_v1_route_of_the_app` compare les routes servies sous `/api/v1` par `app.main:app` aux titres de route de `docs/API.md`.
- `tests/test_acceptance.py::test_ci_publishes_junit_artifact_named_junit` vérifie que `.github/workflows/ci.yml` publie l'artefact `junit`.
- `tests/test_acceptance.py::test_tracabilite_matrix_covers_every_ac_and_rg` vérifie que ce document couvre AC-01 à AC-13 et RG-01 à RG-10, chacun avec au moins un fichier de test.
