"""Essayer la lecture par IA à la main.

Lire un email (fichier .eml reçu, ou simple texte) :

    uv run python -m recup.extraction.cli essai chemin/email.eml --type train
    uv run python -m recup.extraction.cli essai email.txt --type commande --brut

(--brut affiche aussi la réponse exacte du modèle, pour comprendre une erreur.)

Mesurer le modèle sur le corpus d'emails fictifs (ou un autre dossier) :

    uv run python -m recup.extraction.cli evaluer
    uv run python -m recup.extraction.cli evaluer --dossier tests/fixtures/emails/reels

Le modèle utilisé est celui de la configuration (RECUP_OLLAMA_MODEL...),
qu'on peut changer pour un essai : --modele mistral:7b
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from recup.config import get_settings
from recup.core import aio
from recup.extraction.evaluate import evaluate, format_report
from recup.extraction.pipeline import run
from recup.extraction.providers import OllamaExtractor
from recup.extraction.schemas import FICHES
from recup.inbound.parsing import parse_email

DEFAULT_CORPUS = Path("tests/fixtures/emails/synthetic")


def _extractor(model: str | None) -> OllamaExtractor:
    s = get_settings()
    return OllamaExtractor(
        s.ollama_url,
        model or s.ollama_model,
        timeout=s.extraction_timeout_seconds,
        context_tokens=s.extraction_context_tokens,
    )


async def _try(text: str, kind: str, model: str | None, raw: bool) -> str:
    extractor = _extractor(model)
    try:
        result = await run(extractor, kind, text, date.today(), max_chars=get_settings().extraction_max_chars)
    finally:
        await extractor.aclose()
    lines = [f"Statut : {result.status}" + (f" ({result.error})" if result.error else "")]
    if result.truncated:
        lines.append("Texte coupé (email trop long).")
    if result.status == "suspect":
        lines.append("L'email semble donner des ordres à l'IA : il n'a pas été lu.")
    if result.dropped:
        lines.append("Retiré par le contrôle anti-invention : " + ", ".join(result.dropped))
    if result.invalid:
        lines.append("Retiré (mauvais format) : " + ", ".join(result.invalid))
    if raw and result.raw_answer is not None:
        lines += ["Réponse brute du modèle :", result.raw_answer, "Après contrôle :"]
    lines.append(json.dumps(result.fields, ensure_ascii=False, indent=2))
    return "\n".join(lines)


async def _evaluate(corpus: Path, model: str | None) -> str:
    extractor = _extractor(model)
    try:
        report = await evaluate(extractor, corpus, max_chars=get_settings().extraction_max_chars)
    finally:
        await extractor.aclose()
    return format_report(report)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lecture des emails par IA (Ollama)")
    commands = parser.add_subparsers(dest="command", required=True)
    essai = commands.add_parser("essai", help="lire un email")
    essai.add_argument("fichier", type=Path)
    essai.add_argument("--type", required=True, choices=sorted(FICHES))
    essai.add_argument("--modele")
    essai.add_argument("--brut", action="store_true", help="afficher la réponse exacte du modèle")
    evaluer = commands.add_parser("evaluer", help="mesurer le modèle sur un corpus")
    evaluer.add_argument("--dossier", type=Path, default=DEFAULT_CORPUS)
    evaluer.add_argument("--modele")
    args = parser.parse_args()
    # Sous Windows, la sortie peut être en cp1252 (accents, « », € abîmés).
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if args.command == "essai":
        data = args.fichier.read_bytes()
        text = parse_email(data).text if args.fichier.suffix == ".eml" else data.decode("utf-8")
        print(aio.run(_try(text, args.type, args.modele, args.brut)))
    else:
        print(aio.run(_evaluate(args.dossier, args.modele)))


if __name__ == "__main__":
    main()
