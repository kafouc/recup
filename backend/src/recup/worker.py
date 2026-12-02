"""Worker : exécute les tâches de fond (envois différés, rappels, purges).

Lancement en local :

    uv run procrastinate --app=recup.worker.app worker

Comment ça marche ? procrastinate stocke les tâches à faire dans des tables
PostgreSQL (``procrastinate_jobs``...). L'API (ou une tâche planifiée) y
ajoute une ligne ; le worker la récupère, l'exécute, la marque terminée.
Avantage : pas de Redis ou RabbitMQ à installer et surveiller, et une tâche
peut être créée dans la même transaction que les données qu'elle concerne.

Chaque module métier déclare ses tâches dans un fichier ``tasks.py`` ; il
suffit de l'ajouter à ``import_paths`` ci-dessous.
"""

from functools import cache

import procrastinate
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from recup.config import get_settings
from recup.core.observability import configure_logging, configure_sentry
from recup.db.session import make_engine, make_sessionmaker

app = procrastinate.App(
    connector=procrastinate.PsycopgConnector(conninfo=get_settings().database_url),
    import_paths=["recup.auth.tasks", "recup.inbound.tasks", "recup.extraction.tasks"],
)


@cache
def get_worker_sessionmaker() -> async_sessionmaker[AsyncSession]:
    """Un seul pool de connexions SQLAlchemy par processus worker."""
    settings = get_settings()
    configure_logging(settings)
    configure_sentry(settings)
    return make_sessionmaker(make_engine(settings))
