"""Remettre au même format des valeurs justes mais écrites autrement.

Le modèle recopie parfois un peu trop : « Rome Fiumicino (FCO) » au lieu de
« FCO », « TGV INOUI 6611 » au lieu de « 6611 ». La valeur est juste, mais
les règles des étapes suivantes (et la comparaison avec d'autres emails)
ont besoin d'une forme unique. On ne fait ici que **raccourcir** une valeur
vers un morceau qu'elle contient déjà, ou choisir une valeur **écrite dans
l'email** : le contrôle anti-invention, qui passe après, vérifie toujours
que le résultat est dans le texte.

Trois corrections ont besoin du texte de l'email (2e mesure, décembre 2026) :
- la **marque du train** : le modèle écrit « SNCF » quand l'email dit
  « TGV INOUI 6611 ». Or les règles d'indemnisation dépendent de la marque
  (TGV INOUI, OUIGO, TER...). On prend la marque écrite juste avant le
  numéro du train, sinon la seule marque citée dans l'email ;
- le **prix collé au nom d'un article** (« Câble USB-C 2 m   9,99 € ») ;
- la **date de livraison promise** : pour « Livraison estimée : 4 déc. -
  6 déc. », le modèle prend le 4 ; la date qui compte (celle après laquelle
  le colis est en retard) est la fin de la fourchette, le 6.
"""

import re
from datetime import date
from typing import Any

from pydantic import BaseModel

from recup.extraction.grounding import MONTH_BY_NAME, MONTH_WORD, normalize_text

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


# Marques de train (texte normalisé -> forme affichée). « SNCF » est
# l'entreprise, pas la marque : elle ne dit pas quelles règles s'appliquent.
_BRANDS = {
    "tgv inoui": "TGV INOUI",
    "tgv lyria": "TGV Lyria",
    "ouigo": "OUIGO",
    "intercites": "Intercités",
    "ter": "TER",
    "eurostar": "Eurostar",
    "thalys": "Thalys",
    "frecciarossa": "Frecciarossa",
    "renfe": "Renfe",
}
_BRAND_WORD = "|".join(sorted((re.escape(b) for b in _BRANDS), key=len, reverse=True))
_GENERIC_CARRIER = re.compile(r"^\s*sncf\b", re.IGNORECASE)


def _brand_for(number: str | None, text: str) -> str | None:
    """La marque écrite juste avant le numéro, sinon la seule marque de l'email."""
    if number:
        near = re.search(rf"\b({_BRAND_WORD})\b[^\n\d]{{0,15}}{re.escape(number.lower())}\b", text)
        if near is not None:
            return _BRANDS[near.group(1)]
    found = {match.group(1) for match in re.finditer(rf"\b({_BRAND_WORD})\b", text)}
    return _BRANDS[found.pop()] if len(found) == 1 else None


def _train_brand(carrier: str | None, number: str | None, text: str) -> str | None:
    if carrier is not None and _GENERIC_CARRIER.match(carrier) is None:
        return carrier  # une vraie marque, ou un autre transporteur : on garde
    return _brand_for(number, text) or carrier


# « Casque audio XB-500   54,99 € », « Mug - 12,50 EUR » -> sans le prix.
_TRAILING_PRICE = re.compile(
    r"[\s\-–:]*\d{1,3}(?:[ .\u202f\xa0]\d{3})*(?:[.,]\d{1,2})?\s*(?:€|eur|euros?)\s*$", re.IGNORECASE
)


def item_name(value: str) -> str:
    return _TRAILING_PRICE.sub("", value).strip() or value


# Fourchette de dates : « 4 déc. - 6 déc. », « 4 au 6 décembre », « 04/12 - 06/12 ».
_RANGE_WORDS = re.compile(
    rf"(?<!\d)(\d{{1,2}})(?:er)?\.?\s*(?:({MONTH_WORD})\b\.?)?\s*(?:-|–|au|a|et)\s*(?:le\s+)?"
    rf"(\d{{1,2}})(?:er)?\.?\s+({MONTH_WORD})\b"
)
_RANGE_NUMERIC = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})\s*(?:-|–|au|a|et)\s*(\d{1,2})/(\d{1,2})(?!\d)")


def _ranges(text: str) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """((jour, mois) de début, (jour, mois) de fin) de chaque fourchette."""
    found = []
    for m in _RANGE_WORDS.finditer(text):
        end_month = MONTH_BY_NAME[m.group(4)]
        start_month = MONTH_BY_NAME[m.group(2)] if m.group(2) else end_month
        found.append(((int(m.group(1)), start_month), (int(m.group(3)), end_month)))
    for m in _RANGE_NUMERIC.finditer(text):
        found.append(((int(m.group(1)), int(m.group(2))), (int(m.group(3)), int(m.group(4)))))
    return found


def promised_date(value: date, text: str) -> date:
    """Début d'une fourchette écrite -> fin de cette fourchette."""
    for (start_day, start_month), (end_day, end_month) in _ranges(text):
        if (value.day, value.month) == (start_day, start_month):
            year = value.year + 1 if end_month < start_month else value.year
            try:
                return date(year, end_month, end_day)
            except ValueError:
                continue
    return value


_BY_FIELD = {
    "train_number": train_number,
    "flight_number": flight_number,
    "origin_airport": airport,
    "destination_airport": airport,
}


def normalize[M: BaseModel](fiche: M, email_text: str = "") -> M:
    """Même format pour tous ; ``email_text`` (le texte masqué) sert aux
    corrections qui choisissent une valeur écrite dans l'email."""
    text = normalize_text(email_text)
    updates: dict[str, Any] = {}
    for name in type(fiche).model_fields:
        value = getattr(fiche, name)
        if isinstance(value, list):
            updates[name] = [
                normalize(item, email_text)
                if isinstance(item, BaseModel)
                else item_name(item)
                if name == "items" and isinstance(item, str)
                else item
                for item in value
            ]
        elif isinstance(value, str) and name in _BY_FIELD:
            updates[name] = _BY_FIELD[name](value)
        elif isinstance(value, str) and name == "service_number":
            # Retard ou annulation : la forme dépend du train ou de l'avion.
            mode = getattr(fiche, "mode", None)
            updates[name] = flight_number(value) if mode == "vol" else train_number(value)
        elif isinstance(value, date) and name in ("promised_delivery_by", "promised_date"):
            updates[name] = promised_date(value, text)
    fiche = fiche.model_copy(update=updates)

    # La marque du train, une fois le numéro remis en forme.
    if "train_number" in type(fiche).model_fields:
        brand = _train_brand(getattr(fiche, "carrier", None), getattr(fiche, "train_number", None), text)
        fiche = fiche.model_copy(update={"carrier": brand})
    elif "service_number" in type(fiche).model_fields and getattr(fiche, "mode", None) != "vol":
        brand = _train_brand(getattr(fiche, "carrier", None), getattr(fiche, "service_number", None), text)
        fiche = fiche.model_copy(update={"carrier": brand})
    return fiche
