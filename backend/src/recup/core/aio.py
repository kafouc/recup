"""Lancer du code asynchrone depuis un script (migrations, outils en ligne de commande).

Pourquoi pas simplement ``asyncio.run`` ? Sous **Windows**, Python utilise par
défaut une boucle « Proactor », avec laquelle psycopg (le pilote PostgreSQL)
refuse de fonctionner en mode asynchrone :

    Psycopg cannot use the 'ProactorEventLoop' to run in async mode.

On demande donc explicitement une boucle « Selector », qui marche partout
(c'est déjà celle par défaut sous Linux et macOS).

L'API (uvicorn avec ``--reload``) et le worker (procrastinate) font déjà ce
choix eux-mêmes ; ce module sert à NOS points d'entrée : ``alembic/env.py``,
``recup.extraction.cli``, ``recup.inbound.cli``. Tout nouveau script qui touche
la base doit passer par :func:`run`.
"""

import asyncio
from collections.abc import Coroutine
from typing import Any


def run[T](coroutine: Coroutine[Any, Any, T]) -> T:
    """Comme ``asyncio.run``, avec une boucle compatible psycopg sous Windows."""
    return asyncio.run(coroutine, loop_factory=asyncio.SelectorEventLoop)
