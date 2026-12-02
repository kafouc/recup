"""Fabrique d'emails bruts pour les tests (aucun vrai email ici).

``build_email`` produit les octets d'un email tel qu'il arriverait dans la
boîte de réception, avec les en-têtes qu'ajoute Gmail à la réception
(Delivered-To, Authentication-Results).
"""

from email import message_from_bytes, policy
from email.message import EmailMessage

USER_EMAIL = "jean@example.com"


def auth_results(
    *,
    dkim: str | None = None,
    spf_mailfrom: str | None = None,
    dmarc_from: str | None = None,
    authserv: str = "mx.google.com",
) -> str:
    parts = [authserv]
    if dkim:
        parts.append(f"dkim=pass header.i=@{dkim} header.s=s1 header.b=AbC")
    if spf_mailfrom:
        parts.append(
            f"spf=pass (google.com: domain of {spf_mailfrom} designates 192.0.2.1 as permitted sender) "
            f'smtp.mailfrom="{spf_mailfrom}"'
        )
    if dmarc_from:
        parts.append(f"dmarc=pass (p=NONE sp=NONE dis=NONE) header.from={dmarc_from}")
    return "; ".join(parts)


def build_email(
    *,
    to: str,
    sender: str = USER_EMAIL,
    subject: str = "Tr: Confirmation de votre voyage",
    body: str = "",
    html: str | None = None,
    message_id: str = "<abc123@mail.example.com>",
    auth: str | None = None,
    return_path: str | None = None,
    delivered_to: list[str] | None = None,
    attach_original: bytes | None = None,
) -> bytes:
    message = EmailMessage()
    # Ordre des en-têtes : Gmail ajoute Delivered-To et Authentication-Results en haut.
    for address in delivered_to if delivered_to is not None else [to]:
        message["Delivered-To"] = address
    if auth:
        message["Authentication-Results"] = auth
    if return_path:
        message["Return-Path"] = f"<{return_path}>"
    message["From"] = sender
    message["To"] = to
    message["Subject"] = subject
    message["Message-ID"] = message_id
    message.set_content(body or "Bonjour")
    if html:
        message.add_alternative(html, subtype="html")
    if attach_original:
        # Un email joint comme pièce jointe "message/rfc822" (option « Transférer en
        # tant que pièce jointe » d'Outlook, par exemple).
        message.add_attachment(message_from_bytes(attach_original, policy=policy.default))
    return message.as_bytes()


FORWARDED_SNCF_BODY = """Pour Récup.

---------- Forwarded message ---------
From: SNCF Connect <noreply@sncf-connect.com>
Date: Mon, 30 Nov 2026 at 10:12
Subject: Confirmation de votre réservation
To: <jean@example.com>

Bonjour Jean, votre voyage Paris - Lyon du 12 décembre est confirmé.
"""

FORWARDED_FR_BODY = """
---------- Message transféré ---------
De : Amazon.fr <confirmation-commande@amazon.fr>
Date : lun. 30 nov. 2026 à 09:00
Objet : Votre commande de 2 articles
À : jean@example.com
"""

OUTLOOK_FORWARD_BODY = """
________________________________
*De :* Colissimo <noreply@notif-colissimo.colissimo.fr>
*Envoyé :* lundi 30 novembre 2026 10:00
*À :* jean@example.com
*Objet :* Votre colis a été livré
"""
