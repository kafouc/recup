"""Configuration d'Alembic, l'outil de migrations de la base.

Une migration = un fichier Python dans ``alembic/versions/`` qui fait passer
la base d'une version à la suivante (créer une table, ajouter une colonne...).
Chaque fichier connaît son prédécesseur : Alembic sait donc exactement quoi
appliquer sur n'importe quelle base, du poste de dev à la production.

Commandes utiles (depuis ``backend/``) :

    uv run alembic upgrade head                           # appliquer tout
    uv run alembic revision --autogenerate -m "profils"   # générer depuis les modèles
    uv run alembic downgrade -1                           # annuler la dernière

Toujours relire une migration générée : l'outil ne devine pas tout (un
renommage de colonne apparaît comme "supprimer + créer", ce qui perd les données).
"""

from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from recup.config import get_settings
from recup.core.aio import run
from recup.db.models import Base

config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    # Les tests passent leur propre URL ; sinon on lit la configuration de l'app.
    url = config.attributes.get("sqlalchemy_url")
    return url if isinstance(url, str) else get_settings().sqlalchemy_url


def _include_object(obj: object, name: str | None, type_: str, reflected: bool, compare_to: object) -> bool:
    # Les tables de procrastinate sont gérées par leur propre schéma (voir la
    # première migration) : l'autogénération ne doit pas proposer de les supprimer.
    return not (type_ == "table" and name is not None and name.startswith("procrastinate_"))


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=_include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_object=_include_object,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    engine = create_async_engine(_database_url(), poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    # run() de recup.core.aio : sous Windows, psycopg refuse la boucle asyncio par défaut.
    run(run_async_migrations())
