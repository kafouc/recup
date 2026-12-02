"""Lire un email brut et en sortir ce dont on a besoin.

Un email transféré peut arriver de deux façons :

1. **Transfert manuel** : l'utilisateur clique « Transférer ». L'email reçu
   vient de lui (``From`` = son adresse) et l'original est **recopié dans le
   corps**, précédé d'un bloc du genre :

       ---------- Forwarded message ---------
       From: SNCF Connect <noreply@sncf-connect.com>
       Subject: Confirmation de votre voyage

   (ou « De : », « Objet : » en français). Certains logiciels joignent
   plutôt l'original en pièce jointe (``message/rfc822``) : on le lit aussi.

2. **Transfert automatique** (règle dans Gmail) : l'email garde son ``From``
   d'origine (la SNCF) ; c'est l'enveloppe (``Return-Path``) qui montre qu'il
   est passé par la boîte de l'utilisateur.

Ce module ne décide rien (ça, c'est ingest.py) : il lit et range.
"""

import re
from dataclasses import dataclass, field
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.parser import BytesHeaderParser
from email.utils import getaddresses, parseaddr
from html.parser import HTMLParser
from typing import ClassVar

# Ligne "From:" / "De :" d'un bloc transféré (avec d'éventuels astérisques
# de mise en forme, ex. Outlook : "*From:* SNCF <...>").
_FWD_FROM = re.compile(r"^[ \t>*]*(?:from|de)[ \t]*\*?[ \t]*:[ \t]*\*?(.+)$", re.IGNORECASE | re.MULTILINE)
_FWD_SUBJECT = re.compile(
    r"^[ \t>*]*(?:subject|objet)[ \t]*\*?[ \t]*:[ \t]*\*?(.+)$", re.IGNORECASE | re.MULTILINE
)
_FWD_MARKER = re.compile(
    r"forwarded message|message transf[ée]r[ée]|original message|message d'origine|"
    r"d[ée]but du message r[ée]exp[ée]di[ée]|begin forwarded message",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")


@dataclass(frozen=True)
class ParsedEmail:
    message_id: str | None
    from_address: str  # en minuscules, "" si absent
    subject: str
    delivered_to: list[str]  # en-têtes Delivered-To, du plus haut au plus bas
    other_recipients: list[str]  # To, Cc, X-Original-To, X-Forwarded-To
    first_auth_results: str | None  # premier en-tête Authentication-Results
    return_path: str | None  # adresse d'enveloppe (qui a vraiment envoyé)
    text: str  # corps en texte brut (HTML converti)
    # Expéditeur et sujet de l'email d'origine, s'il a été transféré à la main.
    original_from: str | None = None
    original_subject: str | None = None
    attachments: list[str] = field(default_factory=list)  # noms de fichiers


class _HtmlToText(HTMLParser):
    """Convertit du HTML en texte (sans dépendance externe)."""

    _BLOCKS: ClassVar[frozenset[str]] = frozenset(
        {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table", "blockquote"}
    )

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "head"):
            self._skip += 1
        elif tag in self._BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "head"):
            self._skip = max(0, self._skip - 1)
        elif tag in self._BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    parser = _HtmlToText()
    parser.feed(html)
    text = "".join(parser.parts)
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t\xa0]+", " ", text)).strip()


def _body_text(message: EmailMessage) -> str:
    part = message.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    try:
        content = part.get_content()
    except (LookupError, ValueError):  # jeu de caractères inconnu ou mal déclaré
        payload = part.get_payload(decode=True)
        content = payload.decode("utf-8", errors="replace") if isinstance(payload, bytes) else ""
    if not isinstance(content, str):
        return ""
    return html_to_text(content) if part.get_content_type() == "text/html" else content


def _addresses(message: EmailMessage, header: str) -> list[str]:
    values = [str(v) for v in message.get_all(header, [])]
    return [addr.lower() for _, addr in getaddresses(values) if addr]


def _first_email(text: str) -> str | None:
    match = _EMAIL.search(text)
    return match.group(0).lower() if match else None


def _attached_original(message: EmailMessage) -> EmailMessage | None:
    for part in message.walk():
        if part.get_content_type() == "message/rfc822":
            inner = part.get_payload()
            if isinstance(inner, list) and inner and isinstance(inner[0], EmailMessage):
                return inner[0]
    return None


def recipient_headers(raw: bytes) -> tuple[list[str], list[str]]:
    """(Delivered-To, autres destinataires), en ne lisant que les en-têtes.

    Sert à trouver l'utilisateur même pour un email trop gros pour être lu en entier.
    """
    headers = BytesHeaderParser(policy=policy.default).parsebytes(raw)
    if not isinstance(headers, EmailMessage):
        raise TypeError("message inattendu")
    others = [*_addresses(headers, "X-Original-To"), *_addresses(headers, "X-Forwarded-To")]
    others += [*_addresses(headers, "To"), *_addresses(headers, "Cc")]
    return _addresses(headers, "Delivered-To"), others


def parse_email(raw: bytes) -> ParsedEmail:
    message = message_from_bytes(raw, policy=policy.default)
    if not isinstance(message, EmailMessage):  # impossible avec policy.default
        raise TypeError("message inattendu")
    text = _body_text(message)
    from_address = parseaddr(str(message.get("From", "")))[1].lower()

    original_from: str | None = None
    original_subject: str | None = None
    attached = _attached_original(message)
    if attached is not None:
        original_from = parseaddr(str(attached.get("From", "")))[1].lower() or None
        original_subject = str(attached.get("Subject", "")) or None
        text = text + "\n\n" + _body_text(attached)
    else:
        marker = _FWD_MARKER.search(text)
        # On ne cherche la ligne "From:" qu'après le marqueur de transfert,
        # sinon un "De : ..." quelconque dans le texte serait pris à tort.
        block = text[marker.end() :] if marker else ""
        if (from_line := _FWD_FROM.search(block)) is not None:
            original_from = _first_email(from_line.group(1))
        if (subject_line := _FWD_SUBJECT.search(block)) is not None:
            original_subject = subject_line.group(1).strip()

    auth = message.get_all("Authentication-Results")
    return ParsedEmail(
        message_id=str(message.get("Message-ID", "")).strip() or None,
        from_address=from_address,
        subject=str(message.get("Subject", "")),
        delivered_to=_addresses(message, "Delivered-To"),
        other_recipients=[
            *_addresses(message, "X-Original-To"),
            *_addresses(message, "X-Forwarded-To"),
            *_addresses(message, "To"),
            *_addresses(message, "Cc"),
        ],
        first_auth_results=str(auth[0]) if auth else None,
        return_path=parseaddr(str(message.get("Return-Path", "")))[1].lower() or None,
        text=text,
        original_from=original_from,
        original_subject=original_subject,
        attachments=[p.get_filename() or "" for p in message.iter_attachments()],
    )
