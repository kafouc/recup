"""Un email -> une fiche vérifiée. Sans base de données : facile à tester.

Étapes :
1. masquer les données personnelles inutiles (redact.py) ;
2. couper un texte trop long, en le signalant (``truncated``) ;
3. un email qui donne des ordres à l'IA n'est pas lu (suspicion.py) ;
4. demander au modèle de remplir la fiche du type de l'email ;
5. vérifier le format (Pydantic) ; un champ invalide est retiré, pas toute
   la fiche (``invalid``) ;
6. remettre au même format ("Rome Fiumicino (FCO)" -> "FCO", marque du
   train, fin d'une fourchette de livraison : normalize.py) ;
7. retirer toute valeur qui n'est pas écrite dans l'email (grounding.py).
"""

import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from recup.extraction.grounding import ground, is_empty
from recup.extraction.normalize import normalize
from recup.extraction.prompt import user_message
from recup.extraction.providers import Extractor, ExtractorUnavailable
from recup.extraction.redact import redact
from recup.extraction.schemas import FICHES, json_schema
from recup.extraction.suspicion import looks_like_injection

# extrait : fiche utile ; vide : rien de vérifiable ; suspect : l'email
# essaie de donner des ordres à l'IA, on ne l'a pas lu ; echec : à retenter.
Status = Literal["extrait", "vide", "suspect", "echec"]

# Plus de champs invalides que ça : la réponse ne vaut rien.
_MAX_REPAIRS = 40


@dataclass
class PipelineResult:
    status: Status
    fields: dict[str, Any] | None = None  # la fiche, en JSON (dates en texte)
    dropped: list[str] = field(default_factory=list)  # absents de l'email
    invalid: list[str] = field(default_factory=list)  # mauvais format
    truncated: bool = False
    error: str | None = None  # code court, sans donnée personnelle
    # Réponse brute du modèle : pour l'outil d'essai seulement, jamais
    # enregistrée ni journalisée (elle peut contenir des données personnelles).
    raw_answer: str | None = None


def _remove(data: Any, loc: tuple[int | str, ...]) -> str | None:
    """Retire de ``data`` l'élément le plus profond qui existe sur le chemin ``loc``."""
    parents: list[tuple[Any, int | str]] = []
    node = data
    for key in loc:
        if isinstance(node, dict) and key in node:
            parents.append((node, key))
            node = node[key]
        elif isinstance(node, list) and isinstance(key, int) and 0 <= key < len(node):
            parents.append((node, key))
            node = node[key]
        else:
            break  # Pydantic ajoute parfois un nom de type au chemin : on s'arrête là
    if not parents:
        return None
    container, key = parents[-1]
    if isinstance(container, dict):
        del container[key]  # chaque champ a une valeur par défaut (null ou [])
    elif isinstance(key, int):
        container.pop(key)
    return ".".join(str(k) for _, k in parents)


def validate_salvaging[M: BaseModel](model: type[M], answer: str) -> tuple[M | None, list[str]]:
    """Valide la réponse ; chaque champ invalide est retiré et noté.

    Renvoie (None, ...) si la réponse n'est pas un objet JSON du tout.
    """
    try:
        data = json.loads(answer)
    except json.JSONDecodeError:
        return None, []
    if not isinstance(data, dict):
        return None, []
    invalid: list[str] = []
    for _ in range(_MAX_REPAIRS):
        try:
            return model.model_validate(data), invalid
        except ValidationError as exc:
            # Une erreur à la fois : retirer un élément de liste décale les suivants.
            path = _remove(data, tuple(exc.errors()[0]["loc"]))
            if path is None:
                return None, invalid
            invalid.append(path)
    return None, invalid


async def run(
    extractor: Extractor, kind: str, text: str, received_on: date, *, max_chars: int
) -> PipelineResult:
    redacted = redact(text)
    truncated = len(redacted) > max_chars
    if truncated:
        # Les informations utiles sont presque toujours en haut d'un email ;
        # on garde le début et on le note, pour le mesurer.
        redacted = redacted[:max_chars]

    if looks_like_injection(redacted):
        return PipelineResult("suspect", truncated=truncated)

    try:
        answer = await extractor.extract(user_message(kind, received_on, redacted), json_schema(kind))
    except ExtractorUnavailable as exc:
        return PipelineResult("echec", truncated=truncated, error=exc.code)

    fiche, invalid = validate_salvaging(FICHES[kind], answer)
    if fiche is None:
        return PipelineResult(
            "echec", invalid=invalid, truncated=truncated, error="reponse_invalide", raw_answer=answer
        )

    # On compare au texte MASQUÉ : une valeur qui n'y figure pas (par
    # exemple une adresse email) ne doit pas réapparaître.
    grounded = ground(normalize(fiche, redacted), redacted, received_on=received_on)
    empty = is_empty(grounded.fiche)
    return PipelineResult(
        "vide" if empty else "extrait",
        fields=None if empty else grounded.fiche.model_dump(mode="json"),
        dropped=grounded.dropped,
        invalid=invalid,
        truncated=truncated,
        raw_answer=answer,
    )
