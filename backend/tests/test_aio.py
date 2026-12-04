"""Les scripts qui touchent la base doivent marcher sous Windows (voir recup/core/aio.py)."""

import asyncio
import re
from pathlib import Path

from recup.core import aio

BACKEND = Path(__file__).resolve().parents[1]


def test_run_uses_a_selector_loop() -> None:
    async def loop_kind() -> type[asyncio.AbstractEventLoop]:
        return type(asyncio.get_running_loop())

    assert issubclass(aio.run(loop_kind()), asyncio.SelectorEventLoop)


def test_no_bare_asyncio_run_in_entry_points() -> None:
    """asyncio.run() casse psycopg sous Windows : passer par recup.core.aio.run()."""
    offenders = [
        str(path.relative_to(BACKEND))
        for folder in ("src", "alembic")
        for path in (BACKEND / folder).rglob("*.py")
        if path.name != "aio.py" and re.search(r"\basyncio\.run\(", path.read_text(encoding="utf-8"))
    ]
    assert offenders == []
