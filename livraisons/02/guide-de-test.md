# Guide de test — livraison 2 (v0.2.0)

Version à essayer : tag `v0.2.0`, commit `7afb7f4`.

## T1 — Installer le produit et lancer la suite de tests

Sessions : 01, 11, 19

**Avant de commencer.** Python 3.12 installé. Travailler dans un dossier d'essai, par exemple un clone neuf.

**À faire**

1. Cloner le dépôt dans un dossier d'essai.
2. Créer l'environnement virtuel.
3. Installer les dépendances.
4. Lancer les tests.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest
```

**À constater**

Tous les tests passent : 1014 passed, environ une minute.

## T2 — Lancer le serveur local et vérifier sa santé

Sessions : 01, 02

**Avant de commencer.** Installation faite. Utiliser un chemin de base d'essai pour ne pas toucher aux vraies données.

**À faire**

1. Lancer le serveur sur 127.0.0.1.
2. Ouvrir la page de santé dans un autre terminal.

```sh
ATELIER_DB_PATH=/tmp/essai/atelier.db python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
curl --noproxy '*' http://127.0.0.1:8000/api/v1/health
```

**À constater**

La réponse est {"status":"ok"}. La base est créée avec 3 comptes et 6 ressources de démonstration.

## T3 — Se connecter, se déconnecter et protection des sessions

Sessions : 03, 06

**Avant de commencer.** Serveur lancé.

**À faire**

1. Ouvrir http://127.0.0.1:8000/ : la page redirige vers /connexion.
2. Se connecter avec membre1 / plume-orange-17.
3. Essayer un mauvais mot de passe.
4. Cliquer sur « Se déconnecter ».

**À constater**

La connexion mène à Disponibilité. Un mauvais mot de passe affiche « Identifiant ou mot de passe incorrect. ». La déconnexion revient à /connexion.

## T4 — Consulter les ressources et les disponibilités

Sessions : 04, 05, 06, 16

**Avant de commencer.** Connecté en membre1.

**À faire**

1. Ouvrir Disponibilité.
2. Changer le filtre de type (salles, équipements, tous) et la période.
3. Lire les mentions de chaque demi-heure.

**À constater**

Chaque ressource active liste les demi-heures de 08 h 00 à 22 h 00 avec « Libre », « Occupé » ou « Passé » (début strictement avant l'heure du serveur), sans nom de réservant. La période est limitée à 31 jours.

## T5 — Réserver une ou plusieurs ressources sur un ou plusieurs créneaux consécutifs

Sessions : 07, 09, 17, 18

**Avant de commencer.** Connecté en membre1.

**À faire**

1. Ouvrir Nouvelle réservation.
2. Cocher une ou plusieurs ressources.
3. Choisir une date future, un début et une fin (de 30 minutes à 14 heures le même jour).
4. Cliquer sur « Vérifier la réservation », lire le résumé, puis cliquer sur « Confirmer la réservation ».

**À constater**

Un message de succès apparaît avec le lien « Voir mes réservations ». Les heures passées du jour sont grisées. Un conflit nomme seulement les ressources indisponibles. Après une coupure réseau, l'écran affiche un résultat inconnu et invite à vérifier Mes réservations.

## T6 — Voir et annuler ses réservations

Sessions : 08, 09, 18

**Avant de commencer.** Une réservation future créée par membre1.

**À faire**

1. Ouvrir Mes réservations.
2. Repérer « À venir » et « Historique ».
3. Cliquer sur « Annuler la réservation » et confirmer.
4. Se connecter en membre2 et vérifier qu'il ne voit pas cette réservation.

**À constater**

L'état s'affiche en toutes lettres (Confirmée, En cours, Terminée, Annulée). Après annulation, « Réservation annulée » s'affiche et la réservation passe dans l'historique. membre2 ne la voit pas.

## T7 — Administration : réservations, création et archivage de ressources

Sessions : 10, 13

**Avant de commencer.** Se connecter avec admin / phare-vert-93.

**À faire**

1. Ouvrir Administration.
2. Filtrer les réservations par ressource, période ou état.
3. Créer une ressource avec un nom normal, puis essayer un nom composé d'espaces.
4. Cliquer sur « Archiver » et confirmer.
5. Se connecter en membre1 et ouvrir /administration.

**À constater**

Les réservations de tous les membres s'affichent. Le nom invisible est refusé avec un message de l'API. L'archivage demande une confirmation qui nomme la ressource. Le membre voit « Accès réservé aux administrateurs ».

## T8 — Textes invalides refusés par l'API

Sessions : 12, 13, 15

**Avant de commencer.** Serveur lancé, session membre1 ouverte. Les appels d'API nécessitent le cookie de session et l'en-tête X-CSRF-Token : le plus simple est d'utiliser un petit script Python avec httpx.

**À faire**

1. Envoyer POST /api/v1/bookings avec une note contenant le caractère NUL.
2. Envoyer un corps JSON contenant l'octet 0xFF.

**À constater**

Réponse 400 avec le code invalid_text et un message en français. Aucune ligne n'est ajoutée à la base.

## T9 — Refus d'une base qui n'est pas celle de l'atelier

Sessions : 14

**Avant de commencer.** Dossier d'essai. Créer une base étrangère : python -c "import sqlite3;c=sqlite3.connect('notes.db');c.execute('create table notes(x)');c.commit()"

**À faire**

1. Lancer le serveur avec ATELIER_DB_PATH sur ce fichier.
2. Relancer avec un fichier texte, puis avec un dossier.

```sh
ATELIER_DB_PATH=notes.db python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**À constater**

Le serveur s'arrête avec le message « Démarrage refusé : … Ce fichier n'a pas été modifié. », sans Traceback, avec un code de sortie non nul. Le fichier reste identique (même empreinte SHA-256).

## T10 — Traçabilité des exigences et documentation

Sessions : 11, 19

**À faire**

1. Ouvrir docs/TRACABILITE.md : sections AC, RG et « Retours de la livraison 1 » (R-01 à R-10).
2. Ouvrir docs/API.md et chercher invalid_text, name_empty et invalid_duration.

```sh
python -m pytest tests/test_acceptance.py -q
```

**À constater**

Chaque critère et chaque retour cite sa session et un test. Les tests d'acceptation passent.
