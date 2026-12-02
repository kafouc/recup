"""Outils en ligne de commande pour le développement.

Injecter un email comme s'il avait été reçu (pas besoin de boîte Gmail) :

    uv run python -m recup.inbound.cli inject chemin/vers/email.eml --to inbox+k7f3q9x2mw@recup.local

Exporter le brut d'un email reçu, pour écrire un parseur à partir d'un vrai
email (à anonymiser AVANT tout commit ; le dossier tests/fixtures/emails/raw/
est ignoré par Git) :

    uv run python -m recup.inbound.cli export <id-de-l-email> sortie.eml
"""

import argparse
import asyncio
import uuid
from pathlib import Path

from recup.config import get_settings
from recup.core.crypto import FieldCipher
from recup.db.session import make_engine, make_sessionmaker
from recup.inbound.ingest import ingest, raw_aad
from recup.inbound.models import InboundEmail


async def _inject(raw: bytes, to: str | None) -> None:
    settings = get_settings()
    engine = make_engine(settings)
    try:
        async with make_sessionmaker(engine)() as session, session.begin():
            hints = (to,) if to else ()
            result = await ingest(
                session,
                settings,
                FieldCipher(settings.data_encryption_key),
                raw,
                recipient_hints=hints,
            )
        print(f"Résultat : {result.outcome} {result.email_id or ''}")
    finally:
        await engine.dispose()


async def _export(email_id: uuid.UUID) -> bytes:
    settings = get_settings()
    engine = make_engine(settings)
    try:
        async with make_sessionmaker(engine)() as session:
            email = await session.get(InboundEmail, email_id)
            if email is None or email.raw is None:
                raise SystemExit("Email introuvable, ou contenu brut déjà effacé.")
            raw = FieldCipher(settings.data_encryption_key).decrypt_bytes(
                email.raw, associated_data=raw_aad(email)
            )
        return raw
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="recup.inbound.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    inject = commands.add_parser("inject", help="injecter un fichier .eml comme email reçu")
    inject.add_argument("path", type=Path)
    inject.add_argument("--to", help="adresse de transfert destinataire (sinon lue dans l'email)")
    export = commands.add_parser("export", help="exporter le brut d'un email reçu")
    export.add_argument("email_id", type=uuid.UUID)
    export.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "inject":
        asyncio.run(_inject(args.path.read_bytes(), args.to))
    else:
        args.output.write_bytes(asyncio.run(_export(args.email_id)))
        print(f"Écrit dans {args.output}. Anonymise-le avant de t'en servir comme exemple de test.")


if __name__ == "__main__":
    main()
