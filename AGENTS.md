# Règles pour tout agent travaillant sur Atelier partagé – réservations

Ce fichier est l'unique fichier de règles du dépôt. Tout agent, quel que soit l'outil ou le modèle, le lit en premier et le respecte. Le dépôt est piloté par un orchestrateur : chaque passe reçoit un ordre précis, et ce fichier en fixe le cadre commun.

## Avant de commencer

1. Synchronise la branche indiquée par l'ordre de passe.
2. Lis le fichier de session qu'on t'a confié (`sessions/NN-nom.md`, ou `sessions/NN-nom.recette.md` pour une recette). C'est ton seul périmètre. Les sections de la spécification (`spec/`) qu'il cite font foi pour le fond.
3. Lis les décisions du porteur de projet déjà prises (`decisions/`) qui concernent ta session.
4. S'il te manque une variable, un accès réseau ou une décision, arrête-toi et déclare-le dans ton compte rendu, sans rien inventer.

## Règles de travail

- **Périmètre** : ne fais que ce que décrit ta session. Le reste va dans « Suites proposées » de la pull request.
- **Langue** : documentation, messages de commit, pull requests et textes visibles en français. Identifiants de code en anglais, sauf les termes métier du projet.
- **Secrets** : jamais de valeur de secret dans le dépôt, les journaux, les pull requests ou les commentaires. Seuls les noms de variables apparaissent (`.env.example`).
- **Dépôt public** : aucun détail sensible d'infrastructure (nom d'hôte, adresse IP, configuration d'accès, faille constatée).
- **Ne rien inventer** : versions de bibliothèques, options de ligne de commande, champs d'API et conditions des fournisseurs se vérifient à la source. Ce qui n'a pas pu être vérifié est marqué `non vérifié` et listé dans la pull request et le compte rendu.
- **Tests** : tout code livré est couvert par des tests automatisés exécutés en intégration continue. On ne désactive, n'ignore ni ne supprime jamais un test pour obtenir une intégration continue verte.
- **Fichiers réservés** : le plan (`sessions/`, `ROADMAP.md`) et le journal sont tenus par l'orchestrateur. Une passe ne les modifie jamais, ni les fichiers d'une autre session.
- **Historique** : pas de réécriture d'historique ni de poussée forcée sur une branche partagée.
- **Intégration continue** : la CI du dépôt publie les rapports JUnit de tous ses tests dans un artefact nommé `junit` (par exemple `pytest --junitxml=junit/tests.xml`, puis l'action officielle `actions/upload-artifact` avec `name: junit`). L'orchestrateur compte les tests avant et après chaque passe à partir de cet artefact : sans lui, la passe est refusée (RG-08).
- **Fichiers de CI** : les identités des agents n'ont pas le droit d'écrire sous `.github/workflows/` (GitHub refuse la poussée sans la permission `workflows`). Si ta session exige de créer ou de modifier la CI, ne contourne pas le refus : déclare un besoin humain de catégorie `SECRET_OU_ACCES` qui dit quel fichier poser et pourquoi.

## Règles propres au projet

- **Pile imposée** (spécification § 1) : Python 3.12, FastAPI, `sqlite3` de la bibliothèque standard, interface HTML/CSS/JavaScript servie telle quelle, sans Node ni étape de compilation. Les tests sont écrits avec pytest et le client de test FastAPI. N'ajoute une dépendance que si la session le prévoit et après avoir vérifié sa version à la source.
- **Commandes de référence** : `python -m pip install -r requirements-dev.txt` installe tout (ce fichier inclut `requirements.txt`) ; `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` lance le serveur ; `python -m pytest` lance les tests. La CI existante (`.github/workflows/ci.yml`, Python 3.12, `python -m pytest --junitxml=junit.xml`, artefact `junit`) ne se modifie pas.
- **Aucune donnée réelle** : comptes, ressources, notes et dates des tests et de la démonstration sont fictifs. Aucune connexion sortante, analytique, courriel, paiement ni authentification tierce.
- **Écoute locale** : le serveur écoute sur `127.0.0.1` par défaut ; aucune documentation ne propose de l'exposer sur un réseau.
- **Base de données** : fichier SQLite `data/atelier.db` par défaut (ignoré par git), surchargé par la variable `ATELIER_DB_PATH`. Les tests utilisent toujours un fichier temporaire. Une base existante n'est jamais réinitialisée ; un changement de schéma passe par un nouveau script de migration numéroté (`PRAGMA user_version`), jamais par la modification d'une migration déjà livrée.
- **Requêtes SQL paramétrées** uniquement ; clés étrangères activées sur chaque connexion ; aucune suppression physique de réservation, de liaison, d'utilisateur ou de ressource.
- **Temps** : instants stockés en UTC (ISO 8601), présentés dans le fuseau `Europe/Paris`. Les tests ne dépendent jamais de l'heure réelle d'exécution : l'horloge est injectée.
- **Erreurs d'API** : corps stable `{"erreur": {"code": "…", "message": "…"}}`, code machine en anglais, message en français ; `400`, `401`, `403`, `404`, `409` comme au § 7 ; une erreur interne ne renvoie qu'un message générique et un identifiant de corrélation.
- **Confidentialité** : ni mot de passe, ni cookie, ni note de réservation dans les journaux. Les mots de passe en clair des comptes fictifs n'apparaissent que dans le README et les tests, jamais sous `app/` ni dans la base. L'interface n'insère jamais de donnée avec `innerHTML` : elle utilise `textContent`.
- **Autorisations** : chaque route vérifie elle-même la session, le rôle et le jeton anti-CSRF ; masquer un bouton n'est jamais une protection.

## Fin de passe

- **Rapport** : écris le rapport de la passe d'après `rapports/MODELE.md` (`rapports/NN-nom.md` pour un développement ou une correction, `rapports/NN-nom.recette.md` pour une recette) et pousse-le, même si la passe est bloquée.
- **Développement et correction** : pull request préfixée par `[S-NN]`, critères d'acceptation vérifiés un par un. Ne fusionne jamais.
- **Recette** : tu n'as pas développé la session et tu ne modifies pas son code ; tu ne pousses que ton rapport. Tu rends un verdict : `VALIDÉE`, `VALIDÉE AVEC RÉSERVES` ou `REFUSÉE`.
- **Compte rendu structuré** : chaque passe se termine par un bloc JSON entre les marqueurs `<!-- orchestrateur:compte-rendu -->` et `<!-- /orchestrateur:compte-rendu -->`, dans ta réponse finale et en commentaire de la pull request. Son format exact est rappelé dans l'ordre de passe. Un bloc absent ou invalide fait échouer la passe.
