"""Envoi des emails sortants (pour l'instant : le code de connexion).

On passe par une petite interface ``EmailSender`` plutôt que d'appeler un
fournisseur directement. Avantages :
- en local, les emails arrivent dans Mailpit (http://localhost:8025) au lieu
  de partir chez de vrais gens ;
- dans les tests, ils sont gardés en mémoire pour vérifier leur contenu ;
- changer de fournisseur plus tard ne touche qu'à ce fichier.
"""

import logging
from dataclasses import dataclass, field
from email.message import EmailMessage
from typing import Protocol

import aiosmtplib

from recup.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OutgoingEmail:
    to: str
    subject: str
    text: str


class EmailSender(Protocol):
    async def send(self, email: OutgoingEmail) -> None: ...


class SmtpEmailSender:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def send(self, email: OutgoingEmail) -> None:
        message = EmailMessage()
        message["From"] = self._settings.email_from
        message["To"] = email.to
        message["Subject"] = email.subject
        message.set_content(email.text)
        await aiosmtplib.send(
            message,
            hostname=self._settings.smtp_host,
            port=self._settings.smtp_port,
            username=self._settings.smtp_username,
            password=self._settings.smtp_password,
            start_tls=self._settings.smtp_use_tls,
        )


class ConsoleEmailSender:
    """Développement seulement : écrit l'email dans les logs.

    C'est la seule exception à la règle "pas de données personnelles dans
    les logs" ; la configuration interdit ce mode hors dev.
    """

    async def send(self, email: OutgoingEmail) -> None:
        logger.warning("EMAIL (dev) à %s — %s\n%s", email.to, email.subject, email.text)


@dataclass
class MemoryEmailSender:
    """Tests seulement : garde les emails dans une liste."""

    outbox: list[OutgoingEmail] = field(default_factory=list)

    async def send(self, email: OutgoingEmail) -> None:
        self.outbox.append(email)


def make_email_sender(settings: Settings) -> EmailSender:
    match settings.email_backend:
        case "smtp":
            return SmtpEmailSender(settings)
        case "console":
            return ConsoleEmailSender()
        case "memory":
            return MemoryEmailSender()
