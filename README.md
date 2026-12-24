# Atelier partagé – réservations

Application web **locale** de réservation de salles et de matériel pour une association fictive. Elle tourne sur un seul poste, n'appelle aucun service externe et ne contient aucune donnée réelle.

> **Usage local uniquement.** Le serveur écoute sur `127.0.0.1`. La version 1 n'est pas conçue pour être exposée sur Internet ni sur un réseau partagé : ne changez pas l'adresse d'écoute.

## Prérequis

- Python 3.12

## Installation

Depuis la racine du dépôt :

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` inclut `requirements.txt` (FastAPI, uvicorn) et ajoute les outils de test (pytest, httpx).

## Lancement

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Vérification : `http://127.0.0.1:8000/api/v1/health` renvoie `{"status": "ok"}`.

## Interface

Une fois le serveur lancé, ouvrez `http://127.0.0.1:8000/` dans un navigateur du même poste : l'adresse redirige vers l'écran de connexion. L'interface est en HTML, CSS et JavaScript servis tels quels (dossier `app/static/`), sans compilation ni ressource externe.

### Écrans disponibles

- **Connexion** (`/connexion`) : identifiant et mot de passe d'un compte de démonstration (voir ci-dessous). Après une connexion réussie, l'écran Disponibilité s'affiche. En cas d'échec, un message neutre (« Identifiant ou mot de passe incorrect. ») s'affiche sans préciser lequel des deux est faux. Si la session a expiré, l'écran l'indique.
- **Disponibilité** (`/disponibilite`) : filtre par type (toutes les ressources, salles ou équipements) et par période (date de début et date de fin, 31 jours au plus ; par défaut, la journée en cours). Pour chaque ressource active et chaque jour, la page liste les demi-heures de 08 h 00 à 22 h 00, heure de Paris, avec la mention « Libre » ou « Occupé ». Le nom du réservant et la note ne sont jamais affichés. Les états chargement, liste vide, erreur réseau et session expirée ont chacun leur message.

- **Nouvelle réservation** (`/nouvelle-reservation`) : voir « Parcours membre » ci-dessous.
- **Mes réservations** (`/mes-reservations`) : voir « Parcours membre » ci-dessous.

La barre de navigation des écrans connectés donne accès à **Disponibilité**, **Nouvelle réservation** et **Mes réservations**, affiche le nom de l'utilisateur et un bouton **Se déconnecter**, qui ferme la session côté serveur (`POST /api/v1/auth/logout`) puis revient à l'écran de connexion. Sans session valide, ou si la session expire (8 heures sans activité), toute page connectée renvoie vers `/connexion`.

### Parcours membre

1. **Choisir** (`/nouvelle-reservation`) : cochez une à dix ressources actives (les ressources archivées ne sont pas proposées), choisissez la date et l'heure de début, de 08 h 00 à 21 h 30 par pas de 30 minutes. La fin, calculée automatiquement, est affichée (début + 30 minutes) : une réservation dure toujours une demi-heure, heure de Paris. Une note facultative de 500 caractères au plus peut être ajoutée ; elle n'est visible que par vous et l'administration.
2. **Vérifier** : le bouton **Vérifier la réservation** n'envoie rien ; il affiche un résumé (ressources, date, heures, note). **Modifier** revient au formulaire ; tout changement de choix masque le résumé.
3. **Confirmer** : seul le bouton **Confirmer la réservation** du résumé enregistre la réservation (`POST /api/v1/bookings`). En cas de succès, un message le confirme avec un lien **Voir mes réservations**. Si une ressource est déjà prise sur ce créneau, la page cite seulement les ressources indisponibles, sans rien dire des autres réservations, et rien n'est enregistré (la demande porte sur toutes les ressources ou sur aucune).
4. **Consulter** (`/mes-reservations`) : vos réservations sont réparties entre **À venir** (réservations confirmées non terminées) et **Historique** (réservations terminées ou annulées, la plus récente d'abord). Chaque réservation indique son état en toutes lettres : **Confirmée**, **En cours**, **Terminée** ou **Annulée**. Un administrateur n'y voit que les réservations dont il est l'auteur.
5. **Annuler** : le bouton **Annuler la réservation** n'apparaît que pour une réservation confirmée qui n'a pas commencé. Il demande une confirmation, puis affiche soit « Réservation annulée », soit le message d'erreur renvoyé par l'API (par exemple si la réservation a commencé entre-temps). L'annulation conserve la réservation dans l'historique et libère le créneau.

Chaque écran annonce ses états (chargement, liste vide, conflit, erreur réseau, succès) par un texte français dans une zone lue par les lecteurs d'écran. L'état « En cours » ou « Terminée » se déduit de l'heure de l'ordinateur ; c'est toujours le serveur qui décide si une annulation est encore possible.

Les pages sont servies sans session mais ne contiennent aucune donnée : c'est l'API qui contrôle la session, le rôle et le jeton anti-CSRF à chaque appel.

## Configuration

| Variable | Rôle | Défaut |
| --- | --- | --- |
| `ATELIER_DB_PATH` | Chemin du fichier SQLite | `data/atelier.db` (depuis la racine du dépôt) |

Une valeur relative de `ATELIER_DB_PATH` s'entend depuis le répertoire courant. Le dossier `data/` est ignoré par git.

## Base de données et données de démonstration

Au démarrage, l'application ouvre le fichier SQLite (`ATELIER_DB_PATH`, défaut `data/atelier.db`) et crée son dossier parent si besoin. Sur une base **neuve**, elle crée le schéma et insère les comptes et ressources de démonstration ci-dessous, une seule fois. Sur une base **existante**, elle n'applique que les migrations manquantes (`app/db/migrations/NNNN_nom.sql`, suivies par `PRAGMA user_version`), chacune dans une transaction : elle ne réinitialise jamais la base et ne réinsère jamais les données de démonstration.

**Repartir de zéro** : arrêtez le serveur et supprimez vous-même le fichier `data/atelier.db` (ou celui désigné par `ATELIER_DB_PATH`). Toutes les réservations enregistrées sont alors perdues ; aucune commande ne le fait à votre place.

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

## Tests

```bash
python -m pytest
```

Les tests utilisent toujours une base temporaire et ne touchent jamais `data/`. `tests/test_startup.py` lance réellement uvicorn sur `127.0.0.1` et un port libre. La CI exécute `python -m pytest --junitxml=junit.xml` sous Python 3.12 et publie l'artefact `junit`.

## API et format d'erreur

Toutes les routes sont sous `/api/v1`. Toute erreur renvoie :

```json
{"erreur": {"code": "invalid_request", "message": "Requête invalide : …"}}
```

Le code machine est en anglais, le message en français. Une erreur interne (`500`) ne renvoie qu'un message générique et un `correlation_id`, que l'on retrouve dans le journal du serveur avec la trace. Le détail est dans [`docs/API.md`](docs/API.md).
