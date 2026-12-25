# Guide de test — livraison 1 (v0.1.0)

Version à essayer : tag `v0.1.0`, commit `986ef48`.

## T1 — Installer et lancer l'application

Sessions : 01, 02

**Avant de commencer.** Python 3.12 installé. Travaillez dans un dossier d'essai, par exemple /tmp/essai.

**À faire**

1. Clonez le dépôt dans un dossier vide.
2. Créez l'environnement et installez les dépendances.
3. Lancez le serveur.
4. Dans un autre terminal, vérifiez la santé.

```sh
git clone https://github.com/henribesnard/atelier-partage-reservations.git atelier && cd atelier
python -m venv .venv && . .venv/bin/activate
python -m pip install -r requirements-dev.txt
ATELIER_DB_PATH=/tmp/essai/atelier.db python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
curl http://127.0.0.1:8000/api/v1/health
```

**À constater**

La santé renvoie {"status":"ok"}. Le fichier /tmp/essai/atelier.db est créé avec 3 comptes et 6 ressources. Si un proxy bloque curl, ajoutez NO_PROXY=127.0.0.1.

## T2 — Lancer la suite de tests

Sessions : 01, 11

**Avant de commencer.** Environnement installé (point précédent).

**À faire**

1. Lancez pytest depuis la racine du dépôt.

```sh
python -m pytest
```

**À constater**

670 tests réussis (un avertissement httpx sans gravité). Compter environ 45 secondes.

## T3 — Se connecter, voir sa session et se déconnecter

Sessions : 03, 06

**Avant de commencer.** Serveur lancé.

**À faire**

1. Ouvrez http://127.0.0.1:8000/ : vous êtes redirigé vers /connexion.
2. Connectez-vous avec membre1 / plume-orange-17.
3. Essayez un mauvais mot de passe.
4. Cliquez sur Se déconnecter.

```sh
curl -i -X POST -H 'content-type: application/json' -d '{"login":"membre1","password":"plume-orange-17"}' http://127.0.0.1:8000/api/v1/auth/login
```

**À constater**

La connexion renvoie 200, un csrf_token et un cookie atelier_session HttpOnly SameSite=strict. Un mauvais mot de passe renvoie 401 « Identifiant ou mot de passe incorrect. » ; après déconnexion, /api/v1/auth/me renvoie 401. Les pages dans le navigateur n'ont pas été essayées par la recette.

## T4 — Consulter les ressources et les disponibilités

Sessions : 04, 05, 06

**Avant de commencer.** Connecté en membre1.

**À faire**

1. Ouvrez /disponibilite et filtrez par type et par période (31 jours au plus).
2. Ou appelez l'API avec le cookie de session.

```sh
curl -b cookies.txt 'http://127.0.0.1:8000/api/v1/availability?start=2026-12-28T00:00&end=2026-12-29T00:00'
```

**À constater**

200 avec les 6 ressources et leurs intervalles busy, sans aucun nom de réservant ni note. Une période de plus de 31 jours renvoie 400.

## T5 — Réserver une ou plusieurs ressources

Sessions : 05, 07, 09

**Avant de commencer.** Connecté en membre1 ; utilisez une date future.

**À faire**

1. Ouvrez /nouvelle-reservation.
2. Cochez Salle Démo Azur et Perceuse Démo n° 1, choisissez la date et l'heure de début.
3. Cliquez sur Vérifier la réservation, puis sur Confirmer la réservation.
4. Reconnectez-vous en membre2 (galet-bleu-42) et réservez la perceuse au même créneau.

**À constater**

Message de succès avec lien vers Mes réservations pour membre1. Pour membre2, un conflit cite uniquement la ressource indisponible et rien n'est enregistré. Interface non essayée en navigateur : l'API équivalente donne 201 puis 409 booking_conflict.

## T6 — Consulter et annuler ses réservations

Sessions : 08, 09

**Avant de commencer.** Une réservation future existe.

**À faire**

1. Ouvrez /mes-reservations.
2. Cliquez sur Annuler la réservation et confirmez.
3. Vérifiez que le créneau peut être réservé de nouveau.

```sh
curl -b cookies.txt -X POST -H 'X-CSRF-Token: [valeur masquée] http://127.0.0.1:8000/api/v1/bookings/1/cancel
```

**À constater**

200 et statut annulee. Un autre membre qui vise cette réservation reçoit 404 booking_not_found. Sans X-CSRF-Token : 403 csrf_invalid.

## T7 — Administration : voir toutes les réservations, créer et archiver une ressource

Sessions : 04, 08, 10

**Avant de commencer.** Connecté en admin / phare-vert-93.

**À faire**

1. Ouvrez /administration (lien visible seulement pour l'administrateur).
2. Filtrez les réservations par ressource, période, état.
3. Créez une ressource.
4. Archivez-la via Archiver puis Confirmer l'archivage.

```sh
curl -b admin.txt -X POST -H 'X-CSRF-Token: [valeur masquée] http://127.0.0.1:8000/api/v1/resources/4/archive
```

**À constater**

Archivage : 200 et statut archivee. Réserver cette ressource renvoie ensuite 409 resource_archived. Ses anciennes réservations restent visibles pour l'admin. Un membre reçoit 403 sur ces routes.

## T8 — Repartir de zéro et redémarrer sans perte

Sessions : 02

**Avant de commencer.** Serveur arrêté.

**À faire**

1. Relancez le serveur sur le même fichier : les réservations sont conservées et les comptes ne sont pas dupliqués.
2. Pour repartir de zéro, supprimez vous-même le fichier de base.

```sh
rm /tmp/essai/atelier.db
```

**À constater**

Après redémarrage, les données sont conservées. Après suppression du fichier, une base neuve est recréée avec les données de démonstration.

## T9 — Traçabilité et documentation

Sessions : 11

**À faire**

1. Lisez docs/TRACABILITE.md et docs/API.md.

```sh
python -m pytest tests/test_acceptance.py -q
```

**À constater**

Les tests d'acceptation AC-02 à AC-11 passent ; la matrice relie chaque critère à des tests et à une session.
