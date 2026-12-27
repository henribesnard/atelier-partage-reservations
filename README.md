# Atelier partagé – réservations

Application web **locale** de réservation de salles et de matériel pour une association fictive. Elle tourne sur un seul poste, n'appelle aucun service externe et ne contient aucune donnée réelle.

> **Usage local uniquement.** Le serveur écoute sur `127.0.0.1`. La version 1 n'est pas conçue pour être exposée sur Internet ni sur un réseau partagé : ne changez pas l'adresse d'écoute.

## Prérequis

- Python 3.12

## Installation

Depuis la racine du dépôt (clone neuf) :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` inclut `requirements.txt` (FastAPI, uvicorn) et ajoute les outils de test (pytest, httpx). Aucune clé, aucun compte tiers, aucun service payant : c'est la seule étape d'installation.

## Lancement

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Vérification : `http://127.0.0.1:8000/api/v1/health` renvoie `{"status": "ok"}`.

Une fois le serveur lancé, ouvrez `http://127.0.0.1:8000/` dans un navigateur du même poste : l'adresse redirige vers l'écran de connexion. L'interface est en HTML, CSS et JavaScript servis tels quels (dossier `app/static/`), sans compilation ni ressource externe. Les parcours sont décrits ci-dessous, après les comptes et ressources de démonstration.

## Comptes et ressources de démonstration

Au démarrage, l'application ouvre le fichier SQLite (`ATELIER_DB_PATH`, défaut `data/atelier.db`) et crée son dossier parent si besoin. Sur une base **neuve**, elle crée le schéma et insère les comptes et ressources de démonstration ci-dessous, une seule fois. Sur une base **existante**, elle n'applique que les migrations manquantes (`app/db/migrations/NNNN_nom.sql`, suivies par `PRAGMA user_version`), chacune dans une transaction : elle ne réinitialise jamais la base et ne réinsère jamais les données de démonstration.

**Repartir de zéro** : arrêtez le serveur et supprimez vous-même le fichier `data/atelier.db` (ou celui désigné par `ATELIER_DB_PATH`). Toutes les réservations enregistrées sont alors perdues ; aucune commande ne le fait à votre place.

### Configuration

| Variable | Rôle | Défaut |
| --- | --- | --- |
| `ATELIER_DB_PATH` | Chemin du fichier SQLite | `data/atelier.db` (depuis la racine du dépôt) |

Une valeur relative de `ATELIER_DB_PATH` s'entend depuis le répertoire courant. Le dossier `data/` est ignoré par git.

### Contrôle de la base au démarrage

Avant d'écrire quoi que ce soit, l'application examine en lecture seule le fichier désigné.

| Fichier désigné | Décision |
| --- | --- |
| absent, vide (0 octet), ou base SQLite sans aucune table, index, vue ni déclencheur et `user_version` 0 | **base neuve** acceptée : schéma et données de démonstration créés |
| base de l'atelier : `user_version` de 1 à la dernière migration connue, tables `user`, `user_session`, `resource`, `booking` et `booking_resource` présentes | **acceptée** : seules les migrations manquantes sont appliquées, les données sont conservées |
| dossier, fichier qui n'est pas une base SQLite, base d'une autre application (objets de schéma avec `user_version` 0), base de l'atelier incomplète (table manquante), base plus récente que le code, base en mode WAL avec des modifications en attente | **refusée** |

Un refus arrête le serveur avant qu'il n'écoute, avec un code de sortie non nul, sans trace Python et **sans modifier le fichier** (aucun fichier `-journal`, `-wal` ou `-shm` n'est créé à côté). La sortie d'erreur affiche un message qui nomme la cause, par exemple :

```text
Démarrage refusé : la base contient déjà 1 objet(s) de schéma (tables, index, vues…) d'une autre application et n'a pas de version de l'atelier (user_version 0). Fichier désigné : /chemin/vers/notes.db. Ce fichier n'a pas été modifié. Désignez une base de l'atelier, un fichier absent ou vide avec la variable ATELIER_DB_PATH (défaut : data/atelier.db).
ERROR:    Application startup failed. Exiting.
```

Les autres causes affichées : « le chemin désigne un dossier, pas un fichier de base », « le fichier n'est pas une base SQLite », « la base est en version N, plus récente que ce code », « la base est en version N mais il lui manque les tables de l'atelier : … », « le fichier a des modifications en attente dans son journal WAL ». L'application ne répare ni ne convertit une base refusée : désignez un autre fichier.

### Comptes de démonstration (fictifs)

Ces mots de passe sont fictifs et publics : ils ne servent qu'à la démonstration locale. La base ne stocke que leur empreinte `scrypt`.

| Identifiant | Nom affiché | Rôle | Mot de passe |
| --- | --- | --- | --- |
| `membre1` | Camille Démo | `membre` | `plume-orange-17` |
| `membre2` | Dominique Démo | `membre` | `galet-bleu-42` |
| `admin` | Alex Démo (administration) | `administrateur` | `phare-vert-93` |

### Ressources de démonstration (fictives)

| Type | Nom | Capacité | Informations d'usage |
| --- | --- | --- | --- |
| `salle` | Salle Démo Azur | 20 | Rez-de-chaussée fictif, accès de plain-pied, tableau blanc fixe. |
| `salle` | Salle Démo Bruyère | 6 | Premier étage fictif, clé à demander à l'accueil, écran mural. |
| `salle` | Salle Démo Cèdre | 10 | Sous-sol fictif, chaussures fermées obligatoires, aspiration fixe. |
| `equipement` | Perceuse Démo n° 1 | — | — |
| `equipement` | Vidéoprojecteur Démo | — | — |
| `equipement` | Machine à coudre Démo | — | — |

Toutes sont créées à l'état `active`.

## Interface

Cette section décrit les parcours membre et administrateur de l'interface web.

### Écrans disponibles

- **Connexion** (`/connexion`) : identifiant et mot de passe d'un compte de démonstration (voir ci-dessus). Après une connexion réussie, l'écran Disponibilité s'affiche. En cas d'échec, un message neutre (« Identifiant ou mot de passe incorrect. ») s'affiche sans préciser lequel des deux est faux. Si la session a expiré, l'écran l'indique.
- **Disponibilité** (`/disponibilite`) : filtre par type (toutes les ressources, salles ou équipements) et par période (date de début et date de fin, 31 jours au plus ; par défaut, la journée en cours). Pour chaque ressource active et chaque jour, la page liste les demi-heures de 08 h 00 à 22 h 00, heure de Paris, avec la mention « Libre », « Occupé » ou « Passé ». L'heure de référence est celle du serveur, présentée en heure de Paris sous la période affichée (« Heure de référence du serveur : … ») : un créneau dont le début lui est strictement antérieur, déjà commencé ou terminé, est indiqué « Passé », même s'il était occupé ; un créneau qui commence exactement à cette heure reste « Libre » ou « Occupé ». L'horloge de votre appareil ne sert qu'à proposer la journée en cours par défaut. Le nom du réservant et la note ne sont jamais affichés. Les états chargement, liste vide, erreur réseau et session expirée ont chacun leur message.
- **Nouvelle réservation** (`/nouvelle-reservation`) : voir « Parcours membre » ci-dessous.
- **Mes réservations** (`/mes-reservations`) : voir « Parcours membre » ci-dessous.
- **Administration** (`/administration`) : voir « Parcours administrateur » ci-dessous.

La barre de navigation des écrans connectés donne accès à **Disponibilité**, **Nouvelle réservation** et **Mes réservations** (plus **Administration** pour un compte administrateur), affiche le nom de l'utilisateur et un bouton **Se déconnecter**, qui ferme la session côté serveur (`POST /api/v1/auth/logout`) puis revient à l'écran de connexion. Sans session valide, ou si la session expire (8 heures sans activité), toute page connectée renvoie vers `/connexion`.

### Parcours membre

1. **Choisir** (`/nouvelle-reservation`) : cochez une à dix ressources actives (les ressources archivées ne sont pas proposées), choisissez la date, l'heure de début, de 08 h 00 à 21 h 30 par pas de 30 minutes, et l'heure de fin. Pour la date choisie, les heures de début déjà passées selon l'heure du serveur sont grisées et ne peuvent pas être choisies ; si le serveur refuse malgré tout un créneau passé, son message est affiché. La liste **Heure de fin** propose les fins de début + 30 minutes à 22 h 00 par pas de 30 minutes (début + 30 minutes par défaut, de nouveau à chaque changement de l'heure de début) et la durée est affichée : une réservation couvre une ou plusieurs demi-heures consécutives du même jour, de 30 minutes à 14 heures, heure de Paris. Elle reste une seule réservation : refusée en entier si une seule demi-heure est déjà prise pour l'une des ressources, annulée en une fois. Une note facultative de 500 caractères au plus peut être ajoutée ; elle n'est visible que par vous et l'administration.
2. **Vérifier** : le bouton **Vérifier la réservation** n'envoie rien ; il affiche un résumé (ressources, date, heures de début et de fin, durée, note). **Modifier** revient au formulaire ; tout changement de choix masque le résumé.
3. **Confirmer** : seul le bouton **Confirmer la réservation** du résumé enregistre la réservation (`POST /api/v1/bookings`). En cas de succès, un message le confirme avec un lien **Voir mes réservations**. Si une ressource est déjà prise sur ce créneau, la page cite seulement les ressources indisponibles, sans rien dire des autres réservations, et rien n'est enregistré (la demande porte sur toutes les ressources ou sur aucune). Si la réponse du serveur n'arrive pas (coupure réseau ou 15 secondes sans réponse), la page affiche un **résultat inconnu** : la réservation a pu être enregistrée malgré tout. Elle invite alors, avec un lien, à vérifier **Mes réservations** avant de recommencer ; le résumé est masqué et il faut vérifier de nouveau la réservation pour la renvoyer. Confirmer de nouveau la même demande ne crée jamais de doublon : le serveur la refuse comme un conflit de créneau.
4. **Consulter** (`/mes-reservations`) : vos réservations sont réparties entre **À venir** (réservations confirmées non terminées) et **Historique** (réservations terminées ou annulées, la plus récente d'abord). Chaque réservation indique son état en toutes lettres : **Confirmée**, **En cours**, **Terminée** ou **Annulée**. Un administrateur n'y voit que les réservations dont il est l'auteur.
5. **Annuler** : le bouton **Annuler la réservation** n'apparaît que pour une réservation confirmée qui n'a pas commencé. Il demande une confirmation, puis affiche soit « Réservation annulée », soit le message d'erreur renvoyé par l'API (par exemple si la réservation a commencé entre-temps). L'annulation conserve la réservation dans l'historique et libère le créneau.

### Parcours administrateur

Connectez-vous avec le compte fictif `admin` : le lien **Administration** apparaît alors dans la barre de navigation. Il n'est affiché que si `GET /api/v1/auth/me` renvoie le rôle `administrateur` ; ce n'est pas une protection : l'API refuse elle-même (`403`) à un membre la liste des ressources archivées, la création et l'archivage, même appelés sans l'interface. Un membre qui ouvre `/administration` voit seulement « Accès réservé aux administrateurs » : la page n'affiche ni ne demande aucune donnée.

1. **Consulter les réservations** : la section « Réservations de l'atelier » liste les réservations de tous les membres, avec le nom affiché de leur auteur, leurs ressources, leur note et leur état (**Confirmée**, **En cours**, **Terminée** ou **Annulée**, avec la date et l'auteur de l'annulation). Filtres : ressource (les ressources archivées sont proposées, avec la mention « archivée »), période (date de début et date de fin, 31 jours au plus ; laissez les deux dates vides pour tout afficher) et état (confirmées ou annulées), puis **Afficher**. Les réservations sont triées par début et présentées 100 par page, avec **Page précédente** et **Page suivante**.
2. **Annuler une réservation** : chaque réservation confirmée, commencée ou non, propose **Annuler la réservation**. Une boîte de confirmation rappelle l'auteur et le créneau ; seul **Confirmer l'annulation** envoie la demande, **Garder la réservation** ou la touche Échap referment la boîte sans rien changer. Le résultat de l'API est affiché tel quel : « Réservation annulée », ou « Annulation impossible : » suivi du message de l'API (par exemple si la réservation était déjà annulée, `409`). La réservation reste dans l'historique.
3. **Créer une ressource** : choisissez le type (salle ou équipement), le nom (obligatoire, 100 caractères au plus, et contenant au moins un caractère visible : lettre, chiffre, ponctuation ou symbole Unicode — un nom fait uniquement d'espaces ou de caractères invisibles comme U+200B est refusé par l'API avec `name_empty`), la description (1 000 caractères au plus), la capacité indicative facultative (nombre entier) et, pour une salle seulement, les informations d'usage (500 caractères au plus), puis **Créer la ressource**. Si l'API refuse la demande (`400`), son message s'affiche sous le formulaire avec les champs concernés.
4. **Archiver une ressource** : la section « Ressources » liste toutes les ressources, actives et archivées. **Archiver** ouvre une boîte de confirmation qui nomme la ressource ; seul **Confirmer l'archivage** l'archive (`POST /api/v1/resources/{id}/archive`), **Ne pas archiver** ou Échap referment la boîte. Une ressource archivée n'est plus proposée à la réservation ; l'archivage ne peut pas être défait dans cette version et l'interface ne propose aucun effacement définitif.
5. **Historique d'une ressource** : **Voir ses réservations**, sur chaque ressource (archivée ou non), applique le filtre de cette ressource à la liste des réservations.

Les boîtes de confirmation sont des éléments `<dialog>` : le focus y est placé à l'ouverture, Échap les ferme et le focus revient ensuite au bouton d'origine.

Chaque écran annonce ses états (chargement, liste vide, conflit, erreur réseau, succès) par un texte français dans une zone lue par les lecteurs d'écran. L'état « En cours » ou « Terminée » se déduit de l'heure de l'ordinateur ; c'est toujours le serveur qui décide si une annulation est encore possible.

Les pages sont servies sans session mais ne contiennent aucune donnée : c'est l'API qui contrôle la session, le rôle et le jeton anti-CSRF à chaque appel.

## Tests

```bash
python -m pytest
```

Les tests utilisent toujours une base temporaire et ne touchent jamais `data/`. `tests/test_startup.py` lance réellement uvicorn sur `127.0.0.1` et un port libre. Les tests d'acceptation de bout en bout (un par critère AC-02 à AC-11) sont dans `tests/test_acceptance.py`. La CI exécute `python -m pytest --junitxml=junit.xml` sous Python 3.12 et publie l'artefact `junit`. La matrice de traçabilité exigences → tests → sessions est dans [`docs/TRACABILITE.md`](docs/TRACABILITE.md).

## Limites de la v1

- **Usage local uniquement** : le serveur écoute sur `127.0.0.1` (`python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`) ; la v1 n'est pas conçue pour être exposée sur Internet ni sur un réseau partagé, ne changez pas l'adresse d'écoute.
- **Refus d'une base qui n'est pas celle de l'atelier** : au démarrage, l'application refuse de toucher un fichier qui n'est pas une base de l'atelier (base d'une autre application, fichier qui n'est pas une base SQLite, dossier, base plus récente que le code ou à laquelle il manque une table de l'atelier) : elle s'arrête avec un code de sortie non nul, un message en français sans trace Python, et ne modifie pas le fichier (voir « Contrôle de la base au démarrage »).
- **Durée de 30 minutes à 14 heures, le même jour** : une réservation couvre une ou plusieurs demi-heures consécutives, début et fin alignés sur les heures pleines et les demi-heures entre 08 h 00 et 22 h 00, heure de Paris, le même jour ; pas de réservation sur plusieurs jours ni de réservation récurrente, et une réservation existante ne se modifie pas (l'annuler puis en créer une autre).
- **Pas de gestion de comptes** : la v1 ne contient que les trois comptes de démonstration fictifs ci-dessus ; aucun compte ne peut être créé, modifié ni supprimé depuis l'application.

Les autres points hors périmètre de la v1 (réservations récurrentes, approbation par un tiers, notifications, calendrier externe, paiements, pièces jointes, déploiement public, application mobile native…) sont listés dans la spécification § 10.

## API et format d'erreur

Toutes les routes sont sous `/api/v1`. Toute erreur renvoie :

```json
{"erreur": {"code": "invalid_request", "message": "Requête invalide : …"}}
```

Le code machine est en anglais, le message en français. Une erreur interne (`500`) ne renvoie qu'un message générique et un `correlation_id`, que l'on retrouve dans le journal du serveur avec la trace. Le détail de chaque route est dans [`docs/API.md`](docs/API.md).
