"""Tâche de fond : chaque minute, lire quelques emails en attente."""

import logging

from recup.config import Settings, get_settings
from recup.extraction.providers import OllamaExtractor
from recup.extraction.service import extract_pending
from recup.worker import app, get_worker_sessionmaker

logger = logging.getLogger(__name__)


def make_extractor(settings: Settings) -> OllamaExtractor | None:
    """Le lecteur choisi dans la configuration, ou None s'il est désactivé."""
    if settings.extraction_provider == "ollama":
        return OllamaExtractor(
            settings.ollama_url,
            settings.ollama_model,
            timeout=settings.extraction_timeout_seconds,
            context_tokens=settings.extraction_context_tokens,
        )
    return None


@app.periodic(cron="* * * * *", periodic_id="extract_inbound_emails")
@app.task(name="extraction.extract_pending", queueing_lock="extract_inbound_emails")
async def extract_pending_task(timestamp: int) -> None:
    """Le verrou (queueing_lock) empêche deux lectures en même temps : si un
    lot dure plus d'une minute, le suivant attend."""
    settings = get_settings()
    extractor = make_extractor(settings)
    if extractor is None:
        return
    try:
        counts = await extract_pending(get_worker_sessionmaker(), settings, extractor)
    finally:
        await extractor.aclose()
    if counts:
        logger.info("Lecture des emails : %s", counts)
