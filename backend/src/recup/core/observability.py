"""Logs et Sentry, sans données personnelles.

Principe : **aucune donnée personnelle dans les logs ni dans Sentry**. Pas
d'email, pas de nom, pas de contenu d'email, pas de jeton. On logge des
identifiants techniques (UUID) et des événements ("code envoyé").

Pourquoi ? Les logs sont copiés partout (hébergeur, Sentry, ton
ordinateur), gardés longtemps et rarement protégés comme la base. Une fuite
de logs ne doit rien révéler sur les utilisateurs.
"""

import logging
from typing import Any

import sentry_sdk

from recup.config import Settings


def configure_logging(settings: Settings) -> None:
    logging.basicConfig(
        level=logging.DEBUG if settings.environment == "dev" else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _scrub_event(event: Any, _hint: Any) -> Any:
    """Retire de chaque événement Sentry ce qui pourrait contenir des données personnelles."""
    request = event.get("request")
    if isinstance(request, dict):
        # Le corps contient l'email, le code, les jetons : on ne l'envoie jamais.
        request.pop("data", None)
        request.pop("cookies", None)
        headers = request.get("headers")
        if isinstance(headers, dict):
            for name in list(headers):
                if name.lower() in ("authorization", "cookie"):
                    headers[name] = "[filtré]"
    event.pop("user", None)
    return event


def configure_sentry(settings: Settings) -> None:
    if not settings.sentry_dsn:
        return
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment,
        # Sentry 3 collecte beaucoup de choses par défaut (corps des requêtes,
        # variables locales des fonctions...). Une variable locale peut
        # contenir un email ou un code : on coupe tout ce qui n'est pas utile.
        data_collection={
            "user_info": False,  # ni IP ni identité de l'utilisateur
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "allowlist", "terms": ["content-type", "user-agent"]}},
            "http_bodies": [],  # jamais le corps des requêtes (email, code, jetons)
            "url_query_params": {"mode": "off"},
            "database_query_data": False,  # pas les valeurs passées aux requêtes SQL
            "stack_frame_variables": False,  # pas les variables locales
        },
        # Filet de sécurité supplémentaire, au cas où une intégration
        # ajouterait quand même quelque chose.
        before_send=_scrub_event,
        # Une petite part des requêtes est mesurée pour suivre les performances.
        traces_sample_rate=0.1,
    )


def mask_email(email: str) -> str:
    """Pour un message de debug exceptionnel : "jean.dupont@gmail.com" -> "j***@gmail.com"."""
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"
