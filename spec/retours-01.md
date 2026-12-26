# Retours sur la livraison 1 (v0.1.0)

Constatés sur le commit `986ef48`, à traiter par de nouvelles sessions.

- Origine « porteur » : demande du porteur, qui complète la spécification et prime sur elle en cas d'écart.
- Origine « vérification finale » : constat d'un agent, transmis avec l'accord du porteur. Il signale un écart à la spécification et ne la modifie pas.

## Retour 1 — Note acceptant le caractère NUL

- Nature : Défaut
- Origine : vérification finale
- Attendu : 400 ou nettoyage du caractère de contrôle

Étapes : Connecté en membre, POST /api/v1/bookings avec note "a\u0000b" sur un créneau libre
Obtenu : 201 et la note est stockée avec le NUL
Gravité : mineur

## Retour 2 — Base étrangère complétée par le schéma de l'atelier

- Nature : Défaut
- Origine : vérification finale
- Attendu : Refus explicite de toucher une base qui n'est pas celle de l'atelier

Étapes : Créer une base SQLite avec une table notes et user_version 0, la désigner par ATELIER_DB_PATH, démarrer le serveur
Obtenu : Les tables de l'atelier et les comptes de démonstration sont ajoutés dans le même fichier ; la table existante reste intacte
Gravité : mineur

## Retour 3 — Trace brute au démarrage sur chemin de base invalide

- Nature : Défaut
- Origine : vérification finale
- Attendu : Message d'erreur clair en français

Étapes : ATELIER_DB_PATH=un fichier texte ou un dossier, lancer uvicorn
Obtenu : Trace Python (sqlite3.DatabaseError ou OperationalError) puis « Application startup failed » ; le fichier n'est pas modifié
Gravité : mineur

## Retour 4 — Des créneaux déjà passés sont affichés « Libre »

- Nature : Défaut
- Origine : porteur
- Attendu : Un créneau passé ou déjà commencé n'est jamais présenté comme libre : il est affiché « Passé » et ne peut pas être choisi. L'heure de référence est celle de Paris.

Sur l'écran Disponibilité, à la date du jour, les créneaux déjà commencés ou terminés apparaissent « Libre ». Si on tente d'en réserver un, la réservation est refusée.

## Retour 5 — Coupure réseau après « Confirmer » : une erreur s'affiche alors que la réservation est enregistrée

- Nature : Défaut
- Origine : porteur
- Attendu : Si la réponse n'arrive pas, l'écran dit que le résultat est inconnu et invite à vérifier « Mes réservations » avant de recommencer. Confirmer de nouveau ne crée jamais de doublon.

J'ai confirmé une réservation et le réseau a coupé avant la réponse. L'écran affiche « Impossible de joindre le serveur… puis réessayez », mais la réservation figure bien dans « Mes réservations ».

## Retour 6 — Une ressource peut être créée avec un nom invisible

- Nature : Défaut
- Origine : porteur
- Attendu : Un nom sans caractère visible est refusé avec un message clair, dans l'écran comme par l'API. Les noms normaux, accents compris, restent acceptés.

En administrateur, j'ai créé une ressource dont le nom ne contient que des caractères invisibles (espace de largeur nulle, U+200B). L'écran répond « Ressource créée » et la ressource apparaît sans nom.

## Retour 7 — Un texte Unicode invalide provoque une erreur interne 500

- Nature : Défaut
- Origine : porteur
- Attendu : Toute route qui reçoit du texte répond par une erreur de saisie (4xx) et un message clair, jamais par une erreur 500.

Une demande de connexion envoyée à l'API avec un identifiant contenant un caractère Unicode incomplet (\ud800) renvoie une erreur 500 « Erreur interne du serveur ».

## Retour 8 — L'application ajoute ses tables dans une base qui n'est pas la sienne

- Nature : Défaut
- Origine : porteur
- Attendu : Si le fichier contient déjà des données étrangères, l'application refuse de démarrer, explique pourquoi et ne modifie pas le fichier. Une base vide ou une base de l'application continue de fonctionner.

Au démarrage avec un fichier SQLite existant contenant une table d'une autre application, l'application y crée ses propres tables sans prévenir.

## Retour 9 — Ne pas écrire de donnée personnelle dans les journaux d'erreur

- Nature : Amélioration
- Origine : porteur
- Attendu : Le journal garde le type d'erreur, l'emplacement dans le code et l'identifiant de corrélation, sans aucune valeur saisie par l'utilisateur.

Lors d'une erreur interne, la trace complète est journalisée. Elle pourrait contenir une valeur saisie par un membre. Aucun cas réel n'a été constaté.

## Retour 10 — Réserver plusieurs créneaux consécutifs en une seule fois

- Nature : Amélioration
- Origine : porteur
- Attendu : Je choisis un début et une fin couvrant plusieurs créneaux qui se suivent, le même jour. La réservation est unique, s'annule en une fois, et est refusée en entier si un seul créneau est déjà pris.

Aujourd'hui une réservation dure exactement 30 minutes. Pour occuper l'atelier une demi-journée, il faut recommencer plusieurs fois.
