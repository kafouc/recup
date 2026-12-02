"""Un email -> une fiche vérifiée. Sans base de données : facile à tester.

Étapes :
1. masquer les données personnelles inutiles (redact.py) ;
2. couper un texte trop long, en le signalant (``truncated``) ;
3. demander au modèle de remplir la fiche du type de l'email ;
4. vérifier le format (Pydantic) ;
5. retirer toute valeur qui n'est pas écrite dans l'email (grounding.py).
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from pydantic import ValidationError

from recup.extraction.grounding import ground, is_empty
from recup.extraction.prompt import user_message
from recup.extraction.providers import Extractor, ExtractorUnavailable
from recup.extraction.redact import redact
from recup.extraction.schemas import FICHES, json_schema

Status = Literal["extrait", "vide", "echec"]


@dataclass
class PipelineResult:
    status: Status
    fields: dict[str, Any] | None = None  # la fiche, en JSON (dates en texte)
    dropped: list[str] = field(default_factory=list)
    truncated: bool = False
    error: str | None = None  # code court, sans donnée personnelle


async def run(
    extractor: Extractor, kind: str, text: str, received_on: date, *, max_chars: int
) -> PipelineResult:
    redacted = redact(text)
    truncated = len(redacted) > max_chars
    if truncated:
        # Les informations utiles sont presque toujours en haut d'un email ;
        # on garde le début et on le note, pour le mesurer.
        redacted = redacted[:max_chars]

    try:
        answer = await extractor.extract(user_message(kind, received_on, redacted), json_schema(kind))
    except ExtractorUnavailable as exc:
        return PipelineResult("echec", truncated=truncated, error=exc.code)

    try:
        fiche = FICHES[kind].model_validate_json(answer)
    except ValidationError:
        return PipelineResult("echec", truncated=truncated, error="reponse_invalide")

    # On compare au texte MASQUÉ : une valeur qui n'y figure pas (par
    # exemple une adresse email) ne doit pas réapparaître.
    grounded = ground(fiche, redacted, received_on=received_on)
    if is_empty(grounded.fiche):
        return PipelineResult("vide", dropped=grounded.dropped, truncated=truncated)
    return PipelineResult(
        "extrait",
        fields=grounded.fiche.model_dump(mode="json"),
        dropped=grounded.dropped,
        truncated=truncated,
    )
