"""Relève d'une boîte mail en IMAP (phase de test : une boîte Gmail).

IMAP est le protocole standard pour lire une boîte à distance. La
bibliothèque ``imaplib`` est fournie avec Python ; elle est **bloquante**,
on l'appelle donc dans un fil séparé (``asyncio.to_thread``) pour ne pas
geler le worker.

On travaille avec les **UID** (identifiants stables des messages) plutôt
qu'avec les numéros de séquence, qui changent quand on supprime un message.

Après traitement, le message est **supprimé** de la boîte : Récup ne doit
pas devenir une archive des emails des utilisateurs. Pour Gmail, il faut
régler la boîte pour que « supprimé » veuille dire « effacé
définitivement » (voir docs/etapes/etape-2-emails.md).
"""

import imaplib
from collections.abc import Callable
from dataclasses import dataclass

ImapFactory = Callable[[str, int], imaplib.IMAP4]


@dataclass(frozen=True)
class FetchedMessage:
    uid: bytes
    raw: bytes


class ImapMailbox:
    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        *,
        factory: ImapFactory = imaplib.IMAP4_SSL,
    ) -> None:
        self._host, self._port = host, port
        self._username, self._password = username, password
        self._factory = factory

    def _connect(self) -> imaplib.IMAP4:
        conn = self._factory(self._host, self._port)
        conn.login(self._username, self._password)
        conn.select("INBOX")
        return conn

    def fetch(self, limit: int = 50) -> list[FetchedMessage]:
        """Les ``limit`` plus anciens messages de la boîte de réception."""
        conn = self._connect()
        try:
            _, data = conn.uid("SEARCH", "ALL")
            uids = data[0].split()[:limit] if data and data[0] else []
            messages: list[FetchedMessage] = []
            for uid in uids:
                # BODY.PEEK[] : le message complet, sans le marquer comme lu.
                _, parts = conn.uid("FETCH", uid, "(BODY.PEEK[])")
                for part in parts:
                    if isinstance(part, tuple) and isinstance(part[1], bytes):
                        messages.append(FetchedMessage(uid, part[1]))
                        break
            return messages
        finally:
            conn.logout()

    def delete(self, uids: list[bytes]) -> None:
        if not uids:
            return
        conn = self._connect()
        try:
            conn.uid("STORE", b",".join(uids).decode(), "+FLAGS", "(\\Deleted)")
            conn.expunge()
        finally:
            conn.logout()
