"""Contrôle anti-invention : chaque information doit être écrite dans l'email.

Un modèle de langage peut « halluciner » : donner un numéro de train
plausible mais faux, deviner un prix... Ici, on vérifie chaque valeur
extraite contre le texte de l'email. Une valeur introuvable est remplacée
par ``None`` et comptée dans ``dropped`` (on préfère un trou à une erreur).

Comment on vérifie :
- texte (référence, gare, numéro) : présent dans l'email, sans tenir compte
  des majuscules, des accents ni des espaces. Une valeur très courte (code
  d'aéroport "CDG") doit être un mot entier ;
- montant ou nombre : présent parmi les nombres de l'email ("45,50 €",
  "45.50", "1 234,00"...). Un retard peut aussi être écrit "1 h 15" (= 75) ;
- date : le jour et le mois apparaissent ensemble ("12/12", "12 décembre",
  "Dec 12", "2026-12-12"...). L'année est souvent absente des emails : le
  modèle la choisit, on vérifie seulement qu'elle est à un an près de la
  date de réception ;
- heure : "10:12", "10h12" ou "10 h 12" ;
- "annulé" (true) : un mot comme annulé, supprimé, cancelled doit apparaître.

Les champs à choix fermé (état d'un colis, train/vol) sont une
interprétation, pas une recopie : ils ne sont pas contrôlés ici.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel

# Champs interprétés (pas recopiés) : pas de contrôle de présence.
_NOT_GROUNDED = {"mode", "status"}

_MONTHS = {
    1: ("janvier", "janv", "jan", "january"),
    2: ("fevrier", "fevr", "fev", "feb", "february"),
    3: ("mars", "mar", "march"),
    4: ("avril", "avr", "apr", "april"),
    5: ("mai", "may"),
    6: ("juin", "jun", "june"),
    7: ("juillet", "juil", "jul", "july"),
    8: ("aout", "aug", "august"),
    9: ("septembre", "sept", "sep", "september"),
    10: ("octobre", "oct", "october"),
    11: ("novembre", "nov", "november"),
    12: ("decembre", "dec", "december"),
}
_MONTH_BY_NAME = {name: number for number, names in _MONTHS.items() for name in names}
_MONTH_WORD = "|".join(sorted(_MONTH_BY_NAME, key=len, reverse=True))

_NUMBER = re.compile(r"(?<![\d])(\d{1,3}(?:[  .]\d{3})+|\d+)(?:[.,](\d{1,2}))?(?![\d])")
_DURATION = re.compile(r"(\d{1,2})\s*h(?:eures?)?\s*(\d{1,2})?(?!\d)")
_TIME = re.compile(r"(?<!\d)([01]?\d|2[0-3])\s*[:h]\s*([0-5]\d)(?!\d)")
_DATE_NUMERIC = re.compile(r"(?<!\d)(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?(?!\d)")
_DATE_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_DATE_DAY_MONTH = re.compile(rf"(?<!\d)(\d{{1,2}})(?:er)?\.?\s+({_MONTH_WORD})\b\.?")
_DATE_MONTH_DAY = re.compile(rf"\b({_MONTH_WORD})\.?\s+(\d{{1,2}})(?!\d)")
_CANCEL_WORDS = re.compile(r"annul|supprim|cancel")


def _normalize(text: str) -> str:
    """Minuscules, sans accents, espaces réduits."""
    decomposed = unicodedata.normalize("NFKD", text)
    no_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", no_accents.lower()).strip()


# Partagés avec normalize.py (même façon de lire un texte et ses mois).
normalize_text = _normalize
MONTH_BY_NAME = _MONTH_BY_NAME
MONTH_WORD = _MONTH_WORD


@dataclass
class _Evidence:
    """Ce que contient l'email, préparé une fois pour toutes les vérifications."""

    text: str
    compact: str
    numbers: set[Decimal] = field(default_factory=set)
    day_months: set[tuple[int, int]] = field(default_factory=set)
    times: set[tuple[int, int]] = field(default_factory=set)
    received_year: int | None = None

    @classmethod
    def from_text(cls, raw_text: str) -> "_Evidence":
        text = _normalize(raw_text)
        evidence = cls(text=text, compact=re.sub(r"[\s\-_./]", "", text))
        for match in _NUMBER.finditer(text):
            whole = re.sub(r"[  .]", "", match.group(1))
            cents = match.group(2)
            try:
                evidence.numbers.add(Decimal(f"{whole}.{cents}" if cents else whole))
            except InvalidOperation:  # pragma: no cover - l'expression ne laisse passer que des chiffres
                continue
        for match in _DURATION.finditer(text):
            evidence.numbers.add(Decimal(int(match.group(1)) * 60 + int(match.group(2) or 0)))
        for match in _TIME.finditer(text):
            evidence.times.add((int(match.group(1)), int(match.group(2))))
        for match in _DATE_ISO.finditer(text):
            evidence.day_months.add((int(match.group(3)), int(match.group(2))))
        for match in _DATE_NUMERIC.finditer(text):
            evidence.day_months.add((int(match.group(1)), int(match.group(2))))
        for match in _DATE_DAY_MONTH.finditer(text):
            evidence.day_months.add((int(match.group(1)), _MONTH_BY_NAME[match.group(2)]))
        for match in _DATE_MONTH_DAY.finditer(text):
            evidence.day_months.add((int(match.group(2)), _MONTH_BY_NAME[match.group(1)]))
        return evidence

    def has_text(self, value: str) -> bool:
        needle = _normalize(value)
        if not needle:
            return False
        if len(needle) <= 3:
            return re.search(rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])", self.text) is not None
        if needle in self.text:
            return True
        compact = re.sub(r"[\s\-_./]", "", needle)
        return len(compact) >= 4 and compact in self.compact

    def has_number(self, value: float | int) -> bool:
        return Decimal(str(value)).normalize() in {n.normalize() for n in self.numbers}

    def has_date(self, value: date) -> bool:
        if self.received_year is not None and abs(value.year - self.received_year) > 1:
            return False
        return (value.day, value.month) in self.day_months

    def has_datetime(self, value: datetime) -> bool:
        return self.has_date(value.date()) and (value.hour, value.minute) in self.times


@dataclass
class GroundingResult:
    fiche: BaseModel
    dropped: list[str]  # chemins des valeurs retirées, ex. "segments.0.train_number"


def ground(fiche: BaseModel, email_text: str, *, received_on: date | None = None) -> GroundingResult:
    """Retire de ``fiche`` toute valeur qui n'est pas écrite dans l'email."""
    evidence = _Evidence.from_text(email_text)
    evidence.received_year = received_on.year if received_on else None
    dropped: list[str] = []

    def check(value: Any, path: str, name: str) -> Any:
        if value is None or name in _NOT_GROUNDED:
            return value
        if isinstance(value, BaseModel):
            return clean(value, path)
        if isinstance(value, list):
            kept = []
            for index, item in enumerate(value):
                checked = check(item, f"{path}.{index}", name)
                if checked is not None and not _is_empty(checked):
                    kept.append(checked)
            return kept
        ok: bool
        if isinstance(value, bool):
            ok = (not value) or _CANCEL_WORDS.search(evidence.text) is not None
        elif isinstance(value, int | float):
            ok = evidence.has_number(value)
        elif isinstance(value, datetime):
            ok = evidence.has_datetime(value)
        elif isinstance(value, date):
            ok = evidence.has_date(value)
        else:
            ok = evidence.has_text(str(value))
        if not ok:
            dropped.append(path)
            return None
        return value

    def clean(model: BaseModel, prefix: str = "") -> BaseModel:
        updates = {
            name: check(getattr(model, name), f"{prefix}{name}" if not prefix else f"{prefix}.{name}", name)
            for name in type(model).model_fields
        }
        return model.model_copy(update=updates)

    return GroundingResult(fiche=clean(fiche), dropped=dropped)


def _is_empty(value: Any) -> bool:
    """Une sous-fiche dont tout est vide (après contrôle) ne sert à rien."""
    if isinstance(value, BaseModel):
        return all(_is_empty(getattr(value, name)) for name in type(value).model_fields)
    return value is None or value == []


def is_empty(fiche: BaseModel) -> bool:
    return _is_empty(fiche)
