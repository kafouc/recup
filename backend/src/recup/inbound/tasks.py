"""Tâches de fond des emails transférés : relève de la boîte, purge du brut."""

import asyncio
import logging

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from recup.config import Settings, get_settings
from recup.core.crypto import FieldCipher
from recup.inbound.imap import ImapMailbox
from recup.inbound.ingest import ingest
from recup.inbound.service import purge_expired_raw
from recup.worker import app, get_worker_sessionmaker

logger = logging.getLogger(__name__)


async def poll_mailbox(
    mailbox: ImapMailbox,
    settings: Settings,
    sessionmaker: async_sessionmaker[AsyncSession],
) -> dict[str, int]:
    """Relève la boîte, enregistre chaque email, puis supprime ceux traités.

    Chaque email a sa propre transaction : un email qui fait planter le
    traitement n'empêche pas les autres. Il reste dans la boîte et sera
    retenté à la relève suivante (et l'erreur part dans Sentry).

    Si le worker s'arrête entre l'enregistrement et la suppression, l'email
    sera relu : l'empreinte de son Message-ID évite le doublon.
    """
    cipher = FieldCipher(settings.data_encryption_key)
    messages = await asyncio.to_thread(mailbox.fetch)
    done: list[bytes] = []
    counts: dict[str, int] = {}
    for message in messages:
        try:
            async with sessionmaker() as session, session.begin():
                result = await ingest(session, settings, cipher, message.raw)
        except Exception:
            logger.exception("Échec du traitement d'un email entrant (uid %s)", message.uid.decode())
            continue
        counts[result.outcome] = counts.get(result.outcome, 0) + 1
        done.append(message.uid)
    await asyncio.to_thread(mailbox.delete, done)
    return counts


def _configured_mailbox() -> ImapMailbox | None:
    s = get_settings()
    if not (s.inbound_imap_host and s.inbound_imap_username and s.inbound_imap_password):
        return None
    return ImapMailbox(
        s.inbound_imap_host, s.inbound_imap_port, s.inbound_imap_username, s.inbound_imap_password
    )


@app.periodic(cron="* * * * *", periodic_id="poll_inbound_mailbox")
@app.task(name="inbound.poll_mailbox", queueing_lock="poll_inbound_mailbox")
async def poll_mailbox_task(timestamp: int) -> None:
    """Toutes les minutes, si une boîte est configurée (sinon : rien)."""
    mailbox = _configured_mailbox()
    if mailbox is None:
        return
    counts = await poll_mailbox(mailbox, get_settings(), get_worker_sessionmaker())
    if counts:
        logger.info("Relève des emails entrants : %s", counts)


@app.periodic(cron="23 * * * *", periodic_id="purge_inbound_raw")
@app.task(name="inbound.purge_raw", queueing_lock="purge_inbound_raw")
async def purge_raw_task(timestamp: int) -> None:
    """Toutes les heures : efface le brut des emails de plus de 7 jours."""
    async with get_worker_sessionmaker()() as session, session.begin():
        count = await purge_expired_raw(session)
    if count:
        logger.info("Purge : contenu brut effacé pour %s emails", count)
