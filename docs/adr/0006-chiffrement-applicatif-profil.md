# 0006. Chiffrer le profil et les simulations dans l'application

Date : 2026-12-02 · Statut : acceptée

## Contexte

Le profil révèle des choses sensibles : revenus, situation familiale, durée du titre de séjour, revenus des parents. Le disque de la base est déjà chiffré par l'hébergeur, mais une copie de sauvegarde, une erreur de droits ou une requête SQL mal placée (dans un outil d'analyse, par exemple) suffirait à tout exposer.

## Décision

- Les réponses du profil (`profiles.answers`), les données envoyées à OpenFisca et les résultats (`aid_simulations.inputs` et `.results`) sont chiffrés **par l'API**, avant d'arriver en base : AES-256-GCM, via le paquet `cryptography`.
- Chaque valeur chiffrée est liée à son propriétaire par des « données associées » (`profile:<id utilisateur>`). Copier le profil chiffré d'Alice sur la ligne de Bob ne permet pas de le lire : le déchiffrement échoue.
- La clé (`RECUP_DATA_ENCRYPTION_KEY`, 32 octets) vit dans le gestionnaire de secrets, jamais dans la base. L'API refuse de démarrer en préproduction ou en production avec la clé de développement.
- Le format commence par une version de clé (`k1`) : on pourra changer de clé plus tard sans casser les anciennes données.

## Alternatives écartées

- **Chiffrement dans PostgreSQL (pgcrypto)** : la clé circulerait dans les requêtes SQL et risquerait de finir dans les logs de la base.
- **Ne rien chiffrer de plus que le disque** : ça ne protège pas contre une sauvegarde volée ou un accès SQL trop large.
- **Un chiffrement par utilisateur (clé dérivée d'un secret de l'utilisateur)** : plus protecteur, mais impossible de recalculer les aides en tâche de fond (par exemple après une revalorisation). À reconsidérer si on stocke un jour des documents d'identité.

## Conséquences

- On ne peut pas filtrer ni trier en SQL sur le contenu du profil (par exemple « tous les étudiants »). Les statistiques se feront sur des données agrégées et anonymisées, calculées par l'API.
- **Perdre la clé, c'est perdre ces données.** Elle doit être sauvegardée à part, hors de l'hébergeur.
- La suppression du compte efface tout, en cascade (`ON DELETE CASCADE`).
