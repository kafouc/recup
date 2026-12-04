"""Remettre au même format des valeurs justes mais écrites autrement.

Le modèle recopie parfois un peu trop : « Rome Fiumicino (FCO) » au lieu de
« FCO », « TGV INOUI 6611 » au lieu de « 6611 ». La valeur est juste, mais
les règles des étapes suivantes (et la comparaison avec d'autres emails)
ont besoin d'une forme unique. On ne fait ici que **raccourcir** une valeur
vers un morceau qu'elle contient déjà : le contrôle anti-invention, qui
passe après, vérifie toujours que le résultat est écrit dans l'email.
"""

import re
from typing import Any

from pydantic import BaseModel

_WORDS = re.compile(r"[A-Za-z0-9]+")
# Mots qui précèdent un numéro sans en faire partie : « Vol 1234 », « N° 1234 ».
_NOT_A_CODE = {"VOL", "N", "NO", "NUM", "NR", "TRAIN"}


def train_number(value: str) -> str:
    """« TGV INOUI 6611 » -> « 6611 » : le dernier morceau qui contient un chiffre."""
    words: list[str] = _WORDS.findall(value)
    with_digits = [word for word in words if any(c.isdigit() for c in word)]
    return with_digits[-1] if with_digits else value


def flight_number(value: str) -> str:
    """« Vol AF 1234 » -> « AF1234 » ; « EZY4521 » ne change pas."""
    words: list[str] = _WORDS.findall(value.upper())
    indexes = [i for i, word in enumerate(words) if any(c.isdigit() for c in word)]
    if not indexes:
        return value
    last = indexes[-1]
    number = words[last]
    if number.isdigit() and last > 0:
        prefix = words[last - 1]
        if 2 <= len(prefix) <= 3 and prefix not in _NOT_A_CODE:
            return prefix + number
    return number


def airport(value: str) -> str:
    """« Rome Fiumicino (FCO) » -> « FCO ». Un nom sans code reste tel quel."""
    stripped = value.strip()
    if (code := re.search(r"\(([A-Za-z]{3})\)", stripped)) is not None:
        return code.group(1).upper()
    if re.fullmatch(r"[A-Za-z]{3}", stripped):
        return stripped.upper()
    if len(stripped.split()) > 1 and (code := re.search(r"\b([A-Z]{3})$", stripped)) is not None:
        return code.group(1)
    return value


_BY_FIELD = {
    "train_number": train_number,
    "flight_number": flight_number,
    "origin_airport": airport,
    "destination_airport": airport,
}


def normalize[M: BaseModel](fiche: M) -> M:
    updates: dict[str, Any] = {}
    for name in type(fiche).model_fields:
        value = getattr(fiche, name)
        if isinstance(value, list):
            updates[name] = [normalize(item) if isinstance(item, BaseModel) else item for item in value]
        elif isinstance(value, str) and name in _BY_FIELD:
            updates[name] = _BY_FIELD[name](value)
        elif isinstance(value, str) and name == "service_number":
            # Retard ou annulation : la forme dépend du train ou de l'avion.
            mode = getattr(fiche, "mode", None)
            updates[name] = flight_number(value) if mode == "vol" else train_number(value)
    return fiche.model_copy(update=updates)
