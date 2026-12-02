# 0003. File de tâches dans PostgreSQL (procrastinate)

Date : 2026-12-02 · Statut : acceptée

## Contexte

Il faudra exécuter beaucoup de travail en arrière-plan : lecture des emails transférés, suivi des trains et des vols, rappels d'échéances, purges RGPD.

## Décision

[procrastinate](https://procrastinate.readthedocs.io/) : la file de tâches est faite de tables PostgreSQL. Les tâches planifiées (« tous les jours à 3 h 17 ») sont gérées par le même outil.

Le schéma de procrastinate est installé par une migration Alembic, à partir d'une **copie figée** du SQL (`backend/alembic/sql/procrastinate_3.12.0.sql`). Pour mettre à jour procrastinate :

1. Lire ses notes de version.
2. Ajouter une migration Alembic qui exécute les fichiers de migration SQL officiels entre l'ancienne et la nouvelle version (`SchemaManager.get_migrations_path()`).
3. Changer la version dans `pyproject.toml`.

## Alternatives écartées

- **Celery + Redis**, ou **RQ + Redis** : un service de plus à héberger, sauvegarder et surveiller.
- **Tâches de fond intégrées à FastAPI** (`BackgroundTasks`) : perdues si le serveur redémarre, pas de nouvelle tentative, pas de planification.

## Conséquences

- Une tâche peut être créée **dans la même transaction** que les données qu'elle concerne : pas de tâche orpheline si la transaction échoue.
- La base reçoit un peu plus de charge. À notre échelle (milliers d'utilisateurs), c'est négligeable.
- Les arguments des tâches sont stockés en clair : jamais de donnée personnelle dedans, seulement des identifiants.
