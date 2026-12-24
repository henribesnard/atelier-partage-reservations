# Atelier partagé — spécification fonctionnelle

## 1. Objectif et périmètre

Atelier partagé est une application web locale qui permet à une petite association fictive de consulter la disponibilité de salles et de matériel partagé, puis de demander leur réservation. Elle remplace le calendrier partagé et le cahier papier utilisés dans l'atelier de démonstration. La version 1 est destinée à une seule installation sur un poste : elle ne synchronise pas de données et n'appelle aucun service externe.

Le produit doit être utilisable après un clone propre, sans clé, compte tiers, service payant ou donnée réelle. Le catalogue et les comptes de démonstration sont fictifs et documentés. Les données saisies restent dans une base SQLite locale. Le serveur écoute uniquement sur l'interface locale par défaut.

Le dépôt utilise Python 3.12, FastAPI, SQLite de la bibliothèque standard et une interface HTML/CSS/JavaScript sans compilation Node. Les tests sont écrits avec pytest et peuvent utiliser le client de test FastAPI. Les commandes de référence sont :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
python -m pytest
```

Le démarrage initialise le schéma et les seules données de démonstration si la base est neuve. Il ne réinitialise jamais une base existante. Les choix de migration et de conservation doivent préserver les réservations déjà enregistrées.

## 2. Acteurs

| Acteur | Capacités |
| --- | --- |
| Membre | Consulter les ressources et disponibilités, créer une réservation, consulter ses réservations et demander leur annulation. |
| Administrateur | Toutes les capacités d'un membre, consulter les réservations de l'atelier, créer ou archiver une ressource et gérer les réservations. |
| Visiteur non connecté | Accéder à l'écran de connexion ; aucune donnée de réservation ne lui est montrée. |

L'installation de démonstration fournit des comptes fictifs pour les deux rôles, décrits dans le README. Aucun compte n'est créé à partir d'une adresse réelle. Les autorisations sont vérifiées par l'API pour chaque action, et pas seulement en masquant des boutons dans l'interface.

## 3. Règles de gestion

- **RG-01 — Ressources.** Une ressource est soit une salle, soit un équipement. Elle possède un identifiant stable, un nom, une description, une capacité facultative informative, un état actif ou archivé et, pour une salle, les informations nécessaires à son usage. La capacité n'est pas une gestion de participants. Une ressource archivée reste visible dans l'historique mais ne peut pas faire l'objet d'une nouvelle réservation.
- **RG-02 — Durée.** Une réservation utilise un début et une fin exprimés pour l'utilisateur dans le fuseau `Europe/Paris`. Les réservations suivent le créneau standard de l'atelier ; les deux bornes doivent respecter ce créneau.
- **RG-03 — Disponibilité.** Toute demande valide est confirmée immédiatement. Deux réservations confirmées ne peuvent pas occuper une même ressource pendant des intervalles qui se chevauchent. Les bornes suivent l'intervalle semi-ouvert `[début, fin)` : une réservation finissant à 12 h ne bloque pas celle qui commence à 12 h.
- **RG-04 — Demande atomique.** Une demande peut porter sur une ou plusieurs ressources. Elle est enregistrée pour toutes les ressources ou pour aucune ; si l'une d'elles est indisponible, aucune partie de la demande ne subsiste. La vérification et l'écriture doivent être sûres face à deux demandes concurrentes.
- **RG-05 — Horaires et saisie.** L'atelier ouvre tous les jours de 08 h à 22 h, heure `Europe/Paris`. Le début doit précéder la fin. Une réservation passée ou hors de ces horaires est refusée. Le serveur valide les dates, les identifiants, la disponibilité et les limites de texte, même si le navigateur a déjà validé le formulaire.
- **RG-06 — Consultation.** Un membre ne voit que ses propres réservations. Un administrateur peut consulter toutes les réservations et filtrer par ressource, période et état. La disponibilité publique aux membres ne révèle ni le nom du réservant ni sa note.
- **RG-07 — Annulation par le membre.** Un membre peut annuler une réservation qu'il a créée tant que celle-ci n'a pas commencé.
- **RG-08 — Annulation par l'administrateur.** Seul un administrateur peut annuler une réservation.
- **RG-09 — Historique.** L'annulation change l'état de la réservation ; elle ne supprime ni la réservation ni son auteur. L'archivage d'une ressource ne détruit pas les réservations qui la référencent.
- **RG-10 — Données de démonstration.** La première initialisation crée un petit catalogue et des comptes fictifs reproductibles. Une réouverture ne duplique pas ces données et ne remplace jamais la base existante.

## 4. Écrans et parcours

1. **Connexion** : formulaire accessible au clavier avec messages de validation neutres. Après connexion, l'utilisateur arrive sur la disponibilité.
2. **Disponibilité** : liste filtrable par type et période, avec état libre/occupé et indication des heures. La version mobile reste utilisable sans calendrier horizontal obligatoire.
3. **Nouvelle réservation** : choix d'une ou plusieurs ressources et d'un intervalle ; résumé des choix avant validation. Les conflits signalent les ressources concernées sans divulguer l'identité des autres réservants.
4. **Mes réservations** : historique et réservations à venir du membre, état clairement libellé et action d'annulation selon les droits applicables.
5. **Administration** : vue de toutes les réservations, filtres, formulaire de création de ressource et archivage avec confirmation explicite. L'interface ne propose pas de suppression définitive.

Les états de chargement, liste vide, erreur réseau, indisponibilité et succès sont distingués. Une action confirmée reçoit un retour visible ; un échec ne doit pas être présenté comme un succès. Les dates, heures et messages sont en français.

## 5. API

Toutes les routes sont sous `/api/v1`. Les réponses JSON utilisent des identifiants stables, des dates ISO 8601 et un code d'état HTTP adapté.

| Méthode et route | Accès | Comportement |
| --- | --- | --- |
| `GET /health` | local | État de disponibilité sans donnée utilisateur. |
| `GET /resources` | membre | Ressources actives, avec filtre de type. |
| `GET /availability` | membre | Disponibilité sur un intervalle et, facultativement, une liste de ressources. |
| `GET /bookings` | membre / administrateur | Réservations propres au membre ou toutes pour un administrateur ; filtres bornés. |
| `POST /bookings` | membre | Valide et crée atomiquement une réservation multi-ressources. |
| `POST /bookings/{id}/cancel` | membre / administrateur | Applique les règles d'annulation et conserve l'historique. |
| `POST /resources` | administrateur | Crée une ressource active avec des champs validés. |
| `POST /resources/{id}/archive` | administrateur | Archive la ressource sans effacer son historique. |

Les entrées inconnues ou invalides reçoivent une erreur explicite et stable. Les routes d'administration ne deviennent jamais accessibles en changeant seulement une valeur envoyée par le navigateur.

## 6. Données et intégrité

SQLite contient au minimum les tables `user`, `resource`, `booking` et `booking_resource`. Une réservation porte son auteur, ses bornes, son état et ses horodatages ; les instants sont conservés sans perte et présentés dans le fuseau `Europe/Paris`, la table de liaison représente une ou plusieurs ressources. Les clés étrangères sont activées sur chaque connexion. Les suppressions en cascade ne doivent pas effacer l'historique des réservations.

La création d'une demande multi-ressources se fait dans une transaction. La stratégie de verrouillage et les contraintes de base doivent empêcher deux requêtes simultanées d'obtenir la même ressource sur des périodes qui se chevauchent. Les tests utilisent une base temporaire isolée et vérifient son contenu après succès, conflit et échec intermédiaire.

Les comptes de démonstration stockent uniquement une empreinte de mot de passe ; aucun mot de passe en clair n'est écrit dans la base ou les journaux. Les sessions sont imprévisibles, protégées par un cookie `HttpOnly`, `SameSite=Strict`, et invalidées à la déconnexion. Les formulaires qui modifient l'état sont protégés contre les requêtes inter-sites.

## 7. Erreurs, sécurité et confidentialité

- `400` : intervalle ou champ invalide ; `401` : session absente ou invalide ; `403` : rôle insuffisant ; `404` : ressource ou réservation inconnue ; `409` : conflit de disponibilité ou état incompatible.
- Une erreur interne renvoie un message générique avec un identifiant de corrélation ; les détails techniques restent dans le journal local et ne contiennent ni mot de passe, ni cookie, ni note privée.
- Les requêtes SQL utilisent des paramètres. Les notes sont limitées en taille, échappées à l'affichage et ne sont jamais interprétées comme HTML.
- Le serveur écoute sur `127.0.0.1` par défaut. La v1 n'est pas destinée à être exposée sur Internet ou sur un réseau partagé.
- Le dépôt, les tests et les comptes d'exemple n'utilisent aucune donnée réelle. Il n'y a pas d'analytique, de courrier électronique, de paiement, d'authentification tierce ni de connexion sortante nécessaire au fonctionnement.

## 8. Critères d'acceptation

- **AC-01** — Depuis un clone propre sous Python 3.12, les commandes d'installation et de lancement documentées démarrent l'application sans clé ni service externe.
- **AC-02** — Une base neuve reçoit une seule fois les comptes et ressources fictifs ; un redémarrage ne duplique ni ne réinitialise les données.
- **AC-03** — Un visiteur non connecté ne peut lire aucune réservation ni appeler avec succès une route protégée.
- **AC-04** — Les ressources actives et leurs disponibilités sont consultables sur une période valide, sans révéler l'identité des réservants.
- **AC-05** — Une demande valide pour plusieurs ressources crée une seule réservation et toutes ses liaisons dans une transaction.
- **AC-06** — Une ressource occupée produit un conflit explicite ; une demande échouée ne laisse aucune réservation ni liaison partielle.
- **AC-07** — Deux demandes concurrentes incompatibles pour la même ressource ne peuvent pas toutes deux réussir.
- **AC-08** — Un membre ne consulte pas les réservations d'un autre membre ; l'administrateur peut consulter et filtrer l'ensemble.
- **AC-09** — Une action d'administration refusée par l'API reste refusée même si elle est envoyée sans utiliser l'interface.
- **AC-10** — Une ressource archivée ne peut être réservée à l'avenir et son historique reste consultable par un administrateur.
- **AC-11** — Les champs invalides, identifiants inconnus et états incompatibles produisent les codes d'erreur documentés sans détail interne.
- **AC-12** — Les écrans principaux fonctionnent au clavier et à 390 px de largeur ; les états vide, chargement, conflit et erreur ont un texte compréhensible.
- **AC-13** — Les tests s'exécutent depuis un clone propre et la CI publie un artefact JUnit nommé `junit`.

## 9. Jalons humains

**H01 — Revue du catalogue et des rôles.** Après la première tranche locale démontrable et avant que les parcours complets soient déclarés prêts, le porteur vérifie dans le navigateur les ressources fictives, les deux rôles et les limites de l'installation locale. Aucune donnée réelle n'est requise. Les sessions qui assemblent le parcours membre et le parcours administrateur attendent la levée de ce jalon.

## 10. Hors périmètre de la v1

Réservations récurrentes, approbation par un tiers, notifications, calendrier externe, paiements, pièces jointes, comptes d'une vraie association, déploiement public, plusieurs ateliers, synchronisation entre appareils, import de données réelles, suppression physique et application mobile native. Ils peuvent être proposés comme suites après la livraison, mais ne doivent pas retarder la version locale.
